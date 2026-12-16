"""Inspect, approve and recover a fictional course handoff locally."""
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from pathlib import Path
import sqlite3
import sys
from . import __version__
from . import core as c


def put(p,b):
    with p.open("xb") as f:
        f.write(b)


def write_bundle(folder,name,data):
    b=c.enc(data)
    folder.mkdir(mode=0o700)
    put(folder/name,b)
    digest=c.h(b)
    put(folder/"SHA256",(digest+"\n").encode())
    return digest


def read_bundle(folder,name,limit):
    b=c.raw(folder/name,limit)
    digest=c.h(b)
    c.must(c.raw(folder/"SHA256",65)==(digest+"\n").encode(),"local seal mismatch")
    d=c.dec(b)
    c.must(c.enc(d)==b,"bundle is not in canonical form")
    return d,digest


def console(ws,project):
    def invoke(name,*args):
        try:
            return main([name,str(ws),project,*map(str,args)])
        except SystemExit:
            print("No action taken. Check the field values and try again.")
            return 2
    while True:
        try:
            with c.connection(ws,project) as (db,g,s):
                view=c.info(s,c.head(db)[0])
            print(f'\n{view["goal"]["label"]} | revision {view["revision"]}, event {view["seq"]}')
            print("Status:",view["signal"])
            for t in view["tasks"]:
                print(" ",t["id"],t["status"],"SHA-256:"+(t["sha256"] or "none"))
            print("Last confirmed:",view["last_confirmed_at"] or "no evidence")
            print("Planning units remaining (not spent):",view["estimate"]["remaining"])
            print("1 Save file for review  2 Confirm saved bytes  3 Preview direction")
            print("4 Apply approved draft  5 Withdraw draft  6 Restore prior direction")
            print("7 Record interruption  8 Verify and resume  9 Export confirmed artifact")
            print("0 Close (no automatic changes)")
            ch=input("Choose: ").strip()
            if ch=="0":
                return 0
            if ch=="1":
                invoke("capture",input("Task: "),input("Local file: "))
            elif ch=="2":
                invoke("confirm",input("Task: "),input("Exact SHA-256: "))
            elif ch=="3":
                invoke("propose",input("New goal JSON: "),input("New draft directory: "))
            elif ch=="4":
                invoke("apply",input("Draft directory: "),input("Approved SHA-256: "))
            elif ch=="5":
                invoke("withdraw",input("Draft directory: "),input("Draft SHA-256: "))
            elif ch=="6":
                invoke("undo",input("Prior revision: "),"--confirm-seq",input("Confirm current event sequence: "))
            elif ch in ("7","8"):
                invoke("interrupt" if ch=="7" else "resume")
            elif ch=="9":
                invoke("recover",input("Revision: "),input("Task: "),input("New export directory: "))
            else:
                print("No action taken.")
        except (EOFError,KeyboardInterrupt):
            return 0


def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="action",required=True)
    for name,args in (
        ("init",("goal","destination")),("status",("ws","project")),
        ("capture",("ws","project","task","file")),("confirm",("ws","project","task","sha256")),
        ("interrupt",("ws","project")),("resume",("ws","project")),
        ("propose",("ws","project","goal","destination")),("apply",("ws","project","draft","sha256")),
        ("withdraw",("ws","project","draft","sha256")),("undo",("ws","project","revision")),
        ("recover",("ws","project","revision","task","destination")),("verify",("ws","project")),
        ("freeze",("ws","project","destination")),("restore",("snapshot","project","destination")),
        ("console",("ws","project")),
    ):
        a=sub.add_parser(name)
        for field in args:
            a.add_argument(field,type=Path if field in ("goal","destination","ws","file","draft","snapshot")
                           else int if field=="revision" else str)
        if name=="status":
            a.add_argument("--revision",type=int)
        if name=="undo":
            a.add_argument("--confirm-seq",type=int,required=True)
    a=p.parse_args(argv)
    try:
        if a.action=="console":
            return console(a.ws,a.project)
        if a.action=="init":
            goal=c.validate(c.dec(c.raw(a.goal,64*1024)))
            with c.connection(a.destination,goal["project"],goal) as (db,g,s):
                result=c.info(s,c.head(db)[0])
        elif a.action=="restore":
            obj,_=read_bundle(a.snapshot,"snapshot.json",24*1024*1024)
            c.must(obj["project"]==a.project and obj["seed"]["project"]==a.project,"snapshot project mismatch")
            probe=sqlite3.connect(":memory:")
            try:
                c.setup(probe,obj["seed"])
                c.replay(probe,obj,a.project)
            finally:
                probe.close()
            with c.connection(a.destination,a.project,obj["seed"]) as (db,g,s):
                result=c.verify(db,g,c.replay(db,obj,a.project))
        else:
            with c.connection(a.ws,a.project) as (db,g,s):
                if a.action=="status":
                    result=c.info(s,c.head(db)[0],a.revision)
                elif a.action=="verify":
                    result=c.verify(db,g,s)
                elif a.action=="capture":
                    data={"task":a.task,"payload":b64encode(c.raw(a.file)).decode("ascii")}
                    result=c.record(db,s,a.action,data,c.timestamp())
                elif a.action=="confirm":
                    result=c.record(db,s,a.action,{"task":a.task,"sha256":a.sha256},c.timestamp())
                elif a.action in ("interrupt","resume"):
                    if a.action=="resume":
                        c.verify(db,g,s)
                    result=c.record(db,s,a.action,None,c.timestamp())
                elif a.action=="propose":
                    d=c.plan(s,c.dec(c.raw(a.goal,64*1024)),c.head(db)[0])
                    digest=write_bundle(a.destination,"draft.json",d)
                    result={**d,"status":"PROPOSED_ONLY","sha256":digest}
                elif a.action in ("apply","withdraw"):
                    draft,x=read_bundle(a.draft,"draft.json",64*1024)
                    c.must(a.sha256==x,"explicit approval did not match the draft digest")
                    result=c.record(db,s,a.action,{"draft":draft,"sha256":x},c.timestamp())
                elif a.action=="undo":
                    result=c.record(db,s,a.action,{"revision":a.revision,"confirm_seq":a.confirm_seq},c.timestamp())
                elif a.action=="recover":
                    c.must(str(a.revision) in s["revisions"],"unknown revision")
                    v=s["revisions"][str(a.revision)]["items"].get(a.task)
                    c.must(v is not None and v["status"]=="CONFIRMED","only confirmed artifacts can be recovered")
                    b=b64decode(v["payload"],validate=True)
                    c.must(c.h(b)==v["sha256"],"saved artifact integrity mismatch")
                    a.destination.mkdir(mode=0o700)
                    put(a.destination/"artifact.bin",b)
                    result={"status":"ARTIFACT_EXPORTED","revision":a.revision,"task":a.task,"sha256":v["sha256"]}
                else:
                    c.verify(db,g,s)
                    sealed=write_bundle(a.destination,"snapshot.json",c.snapshot(db,g))
                    result={"status":"FROZEN_PRIVATE_HISTORY","sha256":sealed}
    except c.Blocked as exc:
        print(str(exc),file=sys.stderr)
        return 2
    except (OSError,ValueError,TypeError,KeyError,RecursionError,sqlite3.Error):
        print("Local handoff operation did not complete.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(c.enc(result))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
