"""Transactional local direction changes with explicit evidence."""
from base64 import b64encode,b64decode
from contextlib import contextmanager
from datetime import datetime,timezone
from hashlib import sha256
import json
import re
import sqlite3
import stat

ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
HEX=re.compile(r"[a-f0-9]{64}")
CAP=256*1024
MAX_EVENTS=256
MAX_REVISIONS=32
TOTAL=8*1024*1024
ZERO="0"*64
GOAL="harmony.goal.v1"
DRAFT="harmony.direction-draft.v1"
SNAP="harmony.snapshot.v1"
DEPS={"outline":(),"materials":("outline",),"review":("outline","materials")}
ESTIMATE={"outline":2,"materials":3,"review":1}


class Blocked(ValueError):
    pass


def must(c,m):
    if not c:
        raise Blocked(m)


def h(b):
    return sha256(b).hexdigest()


def enc(o):
    return (json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def dec(b):
    def object_(p):
        result=dict(p)
        must(len(result)==len(p),"duplicate JSON key")
        return result
    def bad(_):
        raise Blocked("invalid number")
    return json.loads(b.decode("utf-8-sig"),object_pairs_hook=object_,parse_constant=bad)


def raw(path,limit=CAP):
    s=path.lstat()
    must(stat.S_ISREG(s.st_mode) and not getattr(s,"st_file_attributes",0)&0x400 and s.st_size<=limit,
         "unsafe file or size")
    with path.open("rb") as f:
        b=f.read(limit+1)
    must(len(b)==s.st_size,"file changed while reading")
    return b


def id_(x):
    must(isinstance(x,str) and ID.fullmatch(x),"invalid local identifier")
    return x


def fields(d,keys):
    must(isinstance(d,dict) and set(d)==set(keys),"invalid input fields")


def validate(goal,p=None):
    fields(goal,("schema","project","course","audience","label"))
    must(goal["schema"]==GOAL and (p is None or p==goal["project"]),"wrong goal scope or schema")
    for k in ("project","course"):
        id_(goal[k])
    must(goal["audience"] in ("teacher","student") and isinstance(goal["label"],str)
         and 1<=len(goal["label"])<=256 and "\0" not in goal["label"],"invalid direction")
    enc(goal)
    return goal


def timestamp(now=None):
    return (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")


def pending():
    return {t:{"status":"PENDING"} for t in DEPS}


def fresh(goal):
    return {"project":goal["project"],"current":1,"connected":True,"artifact_bytes":0,"withdrawn":[],
            "revisions":{"1":{"goal":goal,"items":pending(),"origin":None}}}


def active(s):
    return s["revisions"][str(s["current"])]


def compatible(previous,g,t):
    return previous["course"]==g["course"] and (t=="outline" or previous["audience"]==g["audience"])


def rebase(origin,g,origin_rev):
    out=pending()
    for t in DEPS:
        v=origin["items"][t]
        if v["status"]=="CONFIRMED" and compatible(origin["goal"],g,t) and all(
                out[i]["status"]=="CONFIRMED" for i in DEPS[t]):
            out[t]={**v,"reused_from":origin_rev}
    return out


def plan(s,g,n):
    validate(g,s["project"])
    rev=active(s)
    must(g!=rev["goal"],"direction is unchanged")
    patched=rebase(rev,g,s["current"])
    keep=[t for t,v in patched.items() if v["status"]=="CONFIRMED"]
    redo=[t for t in DEPS if t not in keep]
    return {"schema":DRAFT,"project":s["project"],"base_revision":s["current"],"base_seq":n,
            "base_sha256":h(enc(s)),"goal":g,"keep":keep,"redo":redo,
            "estimate":{"kind":"PLANNING_UNITS_NOT_SPENT","remaining":sum(ESTIMATE[t] for t in redo)}}


def info(s,n,rev=None):
    version=s["current"] if rev is None else rev
    must(type(version) is int and str(version) in s["revisions"],"unknown revision")
    item=s["revisions"][str(version)]
    tasks=[{"id":t,"status":v["status"],"depends_on":DEPS[t],"sha256":v.get("sha256"),
            "last_confirmed_at":v.get("confirmed_at"),"reused_from":v.get("reused_from")}
           for t in DEPS if (v:=item["items"][t])]
    confirmed=[r["last_confirmed_at"] for r in tasks if r["last_confirmed_at"]]
    done={t for t,v in item["items"].items() if v["status"]=="CONFIRMED"}
    if rev is not None:
        signal="HISTORICAL"
    else:
        signal="CONNECTED_WORKSPACE" if s["connected"] else "DISCONNECTED_ACTIVITY_UNKNOWN"
    actionable=[t for t,d in DEPS.items() if t not in done and all(x in done for x in d)]
    return {"project":s["project"],"revision":version,"current_revision":s["current"],"seq":n,
            "view":"CURRENT" if rev is None else "HISTORICAL","signal":signal,
            "goal":item["goal"],"tasks":tasks,"last_confirmed_at":max(confirmed) if confirmed else None,
            "next_review":actionable if s["connected"] and rev is None else [],
            "estimate":{"kind":"PLANNING_UNITS_NOT_SPENT","remaining":sum(ESTIMATE[t] for t in DEPS if t not in done)}}


def transition(s,action,data,n,at):
    must(isinstance(at,str) and datetime.fromisoformat(at).utcoffset()==timezone.utc.utcoffset(None),
         "invalid recorded event time")
    rev=active(s)
    items=rev["items"]
    if action=="capture":
        fields(data,("task","payload"))
        t=data["task"]
        must(s["connected"] and t in items and items[t]["status"]!="CONFIRMED",
             "cannot capture in this state")
        b=b64decode(data["payload"],validate=True)
        must(0<len(b)<=CAP and s["artifact_bytes"]+len(b)<=TOTAL,"artifact/cumulative size cap")
        s["artifact_bytes"]+=len(b)
        items[t]={"status":"UNVERIFIED","payload":data["payload"],"sha256":h(b),"captured_at":at}
        return {"status":"UNVERIFIED","task":t,"sha256":h(b)}
    if action=="confirm":
        fields(data,("task","sha256"))
        t=data["task"]
        must(s["connected"] and t in items and items[t]["status"]=="UNVERIFIED"
             and all(items[i]["status"]=="CONFIRMED" for i in DEPS[t]),"confirmation prerequisites not met")
        queued=items[t]
        must(type(data["sha256"]) is str and HEX.fullmatch(data["sha256"])
             and h(b64decode(queued["payload"],validate=True))==queued["sha256"]==data["sha256"],
             "artifact approval does not match saved bytes")
        queued.update(status="CONFIRMED",confirmed_at=at)
        return {"status":"CONFIRMED","task":t,"sha256":queued["sha256"],"confirmed_at":at}
    if action in ("interrupt","resume"):
        must(data is None and s["connected"]==(action=="interrupt"),"connection state already set")
        s["connected"]=action=="resume"
        return {"status":"RESUMED" if s["connected"] else "DISCONNECTED_ACTIVITY_UNKNOWN"}
    if action in ("apply","withdraw"):
        fields(data,("draft","sha256"))
        draft=data["draft"]
        digest=data["sha256"]
        must(type(digest) is str and h(enc(draft))==digest and digest not in s["withdrawn"]
             and plan(s,draft["goal"],n)==draft,"stale, withdrawn or mismatched draft")
        if action=="withdraw":
            s["withdrawn"].append(digest)
            return {"status":"DRAFT_WITHDRAWN","revision":s["current"]}
        must(s["connected"],"resume before applying a direction")
        new_goal=draft["goal"]
        reuse=rebase(rev,new_goal,s["current"])
        from_revision=s["current"]
    elif action=="undo":
        fields(data,("revision","confirm_seq"))
        origin=data["revision"]
        must(s["connected"] and type(origin) is int and origin<s["current"]
             and str(origin) in s["revisions"] and type(data["confirm_seq"]) is int
             and data["confirm_seq"]==n,"stale or invalid rollback confirmation")
        prior=s["revisions"][str(origin)]
        new_goal=prior["goal"]
        reuse=rebase(prior,new_goal,origin)
        from_revision=origin
    else:
        raise Blocked("unsupported event")
    must(s["current"]<MAX_REVISIONS,"revision cap")
    s["current"]+=1
    s["revisions"][str(s["current"])]={"goal":new_goal,"items":reuse,"origin":from_revision}
    return {"status":"DIRECTION_APPLIED" if action=="apply" else "PRIOR_DIRECTION_RESTORED",
            "revision":s["current"],"origin":from_revision,
            "reused":[t for t,v in reuse.items() if v["status"]=="CONFIRMED"]}


def setup(db,g):
    validate(g)
    db.execute("CREATE TABLE workspace (seed BLOB,state BLOB)")
    db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY,action TEXT,at TEXT,payload BLOB,checksum TEXT)")
    db.execute("INSERT INTO workspace VALUES (?,?)",(enc(g),enc(fresh(g))))


def read(db):
    g,s=db.execute("SELECT seed,state FROM workspace").fetchone()
    return dec(g),dec(s)


@contextmanager
def connection(ws,project,new=None):
    path=ws/"harmony.sqlite"
    if new is not None:
        ws.mkdir(mode=0o700)
        db=sqlite3.connect(path,timeout=5)
    else:
        m=path.lstat()
        must(stat.S_ISREG(m.st_mode) and not getattr(m,"st_file_attributes",0)&0x400,"bad workspace file")
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True,timeout=5)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if new is not None:
                setup(db,new)
            g,s=read(db)
            must(g["project"]==id_(project),"wrong workspace project")
            yield db,g,s
    finally:
        db.close()


def head(db):
    row=db.execute("SELECT seq,checksum FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    return row if row else (0,ZERO)


def record(db,s,action,data,at):
    n,previous=head(db)
    must(n<MAX_EVENTS,"event cap")
    result=transition(s,action,data,n,at)
    state=enc(s)
    b=enc(data)
    checksum=h(enc([n+1,action,at,previous,h(b),h(state)]))
    db.execute("INSERT INTO events VALUES (?,?,?,?,?)",(n+1,action,at,b,checksum))
    db.execute("UPDATE workspace SET state=?",(state,))
    return {**result,"seq":n+1}


def snapshot(db,g):
    return {"schema":SNAP,"project":g["project"],"seed":g,
            "events":[{"seq":n,"action":a,"at":at,"data":dec(b),"sha256":x}
                      for n,a,at,b,x in db.execute("SELECT * FROM events ORDER BY seq")]}


def replay(db,obj,p):
    fields(obj,("schema","project","seed","events"))
    seed,s=read(db)
    must(obj["schema"]==SNAP and obj["project"]==p and obj["seed"]==seed
         and isinstance(obj["events"],list) and len(obj["events"])<=MAX_EVENTS,"invalid snapshot")
    for n,e in enumerate(obj["events"],1):
        fields(e,("seq","action","at","data","sha256"))
        must(type(e["seq"]) is int and e["seq"]==n,"invalid replay sequence")
        record(db,s,e["action"],e["data"],e["at"])
        must(head(db)==(n,e["sha256"]),"event digest mismatch")
    return s


def verify(db,g,s):
    copy=sqlite3.connect(":memory:")
    try:
        setup(copy,g)
        must(replay(copy,snapshot(db,g),g["project"])==s,"state differs from replay")
    finally:
        copy.close()
    return {"status":"VERIFIED","seq":head(db)[0],"revisions":len(s["revisions"])}
