"""Independent fictional course replay through the real Harmony CLI, then an offline exercise."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

from walkthrough import page

ROOT=Path(__file__).resolve().parents[1]
FIX=Path(__file__).resolve().parent/"fixtures"
PROJECT="paper-coast"
TEACHER_SENTINEL=b"PRIVATE_AUTHORED_TEACHER_PLACEHOLDER_73"
TEACHER_TITLE="纸岸实验室：教师备课版"
STUDENT_TITLE="纸岸实验室：学生练习版"
TITLES={"outline":"共用课纲","materials":"本方向的备课或练习材料","review":"本方向的最终复核"}


def check(ok,message):
    if not ok:
        raise ValueError(message)


def hx(data):
    return sha256(data).hexdigest()


def raw(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()


def put(path,data):
    with path.open("xb") as f:
        f.write(data)
    return path


def dump(path,obj):
    return put(path,raw(obj))


def files(root):
    return {p.relative_to(root).as_posix():hx(p.read_bytes()) for p in root.rglob("*") if p.is_file()}


def cli(*args,rc=0):
    env=dict(os.environ,PYTHONUTF8="1",PYTHONNOUSERSITE="1")
    env.pop("PYTHONPATH",None)
    cmd=[sys.executable,"-B","-m","harmony_handoff",*map(str,args)]
    p=subprocess.run(cmd,env=env,cwd=ROOT,timeout=25,capture_output=True,stdin=subprocess.DEVNULL)
    check(p.returncode==rc,"unexpected "+str(args[0])+": "+p.stderr.decode())
    if rc:
        check(not p.stdout and bool(p.stderr),"invalid operation had no refusal diagnostic")
        return None
    check(not p.stderr,"unexpected diagnostic: "+p.stderr.decode())
    return json.loads(p.stdout)


def goal(audience,label):
    return {"schema":"harmony.goal.v1","project":PROJECT,"course":"sample-signals",
            "audience":audience,"label":label}


def tasks(value):
    return {x["id"]:x for x in value["tasks"]}


def s(value,name):
    return tasks(value)[name]["status"]


def replay(out):
    evidence, public, private = (out/x for x in ("evidence","shareable-example","private-demo-data"))
    for p in (evidence,public,private):
        p.mkdir()
    teacher=dump(private/"teacher-goal.json",goal("teacher",TEACHER_TITLE))
    student=dump(private/"student-goal.json",goal("student",STUDENT_TITLE))
    outline_bytes=(FIX/"shared-outline.md").read_bytes()
    student_bytes=(FIX/"student-activity.md").read_bytes()
    outline=put(public/"shared-outline.md",outline_bytes)
    exercise=put(public/"student-activity.md",student_bytes)
    teacher_file=put(private/"teacher-placeholder.bin",TEACHER_SENTINEL+b"\n")
    original=private/"course-initial"
    receiving=private/"handoff-received"
    snapshot=private/"private-snapshot-before"

    def emit(name,obj):
        dump(evidence/(name+".json"),obj)
        return obj

    def call(op,*args,ws=receiving,rc=0):
        return cli(op,ws,PROJECT,*args,rc=rc)

    cli("init",teacher,original)
    call("capture","outline",outline,ws=original)
    call("confirm","outline",hx(outline_bytes),ws=original)
    call("capture","materials",teacher_file,ws=original)
    call("interrupt",ws=original)
    before=emit("01-interrupted",call("status",ws=original))
    check(before["signal"]=="DISCONNECTED_ACTIVITY_UNKNOWN" and s(before,"outline")=="CONFIRMED"
          and s(before,"materials")=="UNVERIFIED" and s(before,"review")=="PENDING",
          "interrupted handoff conflated confirmed and unknown work")
    call("recover",before["revision"],"materials",private/"cannot-export-unverified",ws=original,rc=2)
    prior=files(original)
    call("freeze",snapshot,ws=original)
    cli("restore",snapshot,"different-project",private/"wrong-scope",rc=2)
    emit("02-restore-receipt",cli("restore",snapshot,PROJECT,receiving))
    check(call("status")==before,"restoration did not preserve the interrupted status")
    call("resume")
    resumed=emit("03-resumed-still-unverified",call("status"))
    check(resumed["signal"]=="CONNECTED_WORKSPACE" and s(resumed,"materials")=="UNVERIFIED",
          "reopening unexpectedly accepted an unfinished file")
    call("confirm","materials","0"*64,rc=2)
    call("confirm","materials",hx(teacher_file.read_bytes()))
    audited=emit("04-old-direction-checked",call("status"))
    check(s(audited,"materials")=="CONFIRMED","the separately reviewed teacher placeholder was not confirmed")

    discarded_dir=private/"one-draft-withdrawn"
    abandoned=call("propose",student,discarded_dir)
    check(call("status")==audited,"a proposal advanced or changed the active workflow")
    call("apply",discarded_dir,"0"*64,rc=2)
    call("withdraw",discarded_dir,abandoned["sha256"])
    call("apply",discarded_dir,abandoned["sha256"],rc=2)
    discarded=emit("05-withdrawn-no-direction-change",call("status"))
    check(discarded["revision"]==audited["revision"] and discarded["goal"]==audited["goal"],
          "withdrawing a draft altered active direction")

    live_dir=private/"approved-draft"
    fixed=files(receiving)
    diff=emit("06-preview-only",call("propose",student,live_dir))
    check(diff["status"]=="PROPOSED_ONLY" and diff["base_seq"]==discarded["seq"]
          and set(diff["keep"])=={"outline"} and set(diff["redo"])=={"materials","review"}
          and files(receiving)==fixed and call("status")==discarded,
          "draft did not show correct preserve/rework or wrote active state")
    call("apply",live_dir,diff["sha256"])
    applied=emit("07-new-student-revision",call("status"))
    check(applied["revision"]!=audited["revision"] and applied["goal"]["audience"]=="student"
          and s(applied,"outline")=="CONFIRMED" and s(applied,"materials")=="PENDING"
          and tasks(applied)["outline"]["sha256"]==tasks(audited)["outline"]["sha256"],
          "the new revision failed to preserve shared bytes or exposed audience-specific work")
    call("recover",applied["revision"],"materials",private/"cannot-export-student-copy",rc=2)
    call("capture","materials",exercise)
    call("confirm","materials",hx(student_bytes))
    student_done=emit("08-student-separately-checked",call("status"))
    check(tasks(student_done)["materials"]["sha256"]==hx(student_bytes),
          "student content was not independently bound before rollback")
    call("undo",before["revision"],"--confirm-seq",student_done["seq"]-1,rc=2)
    call("undo",before["revision"],"--confirm-seq",student_done["seq"])
    undone=emit("09-reinstated-teacher-as-new-revision",call("status"))
    check(undone["revision"] not in (applied["revision"],before["revision"])
          and undone["goal"]["audience"]=="teacher" and s(undone,"outline")=="CONFIRMED"
          and s(undone,"materials")=="CONFIRMED"
          and tasks(undone)["materials"]["sha256"]==tasks(audited)["materials"]["sha256"],
          "undo did not preserve the earlier confirmed direction in a separate revision")
    past=emit("10-student-history-read-only",call("status","--revision",applied["revision"]))
    check(past["view"]=="HISTORICAL" and past["goal"]["audience"]=="student"
          and tasks(past)["materials"]["sha256"]==hx(student_bytes)
          and call("status")==undone and files(original)==prior,
          "old source was changed or discarded when undo created a new revision")
    recovered_dir=private/"verified-outline-recovered"
    recovered=emit("11-export-confirmed-outline",call("recover",undone["revision"],"outline",recovered_dir))
    check(recovered["status"]=="ARTIFACT_EXPORTED" and (recovered_dir/"artifact.bin").read_bytes()==outline_bytes,
          "confirmed shared outline did not recover in exact bytes")
    done=emit("12-verify-retained-history",call("verify"))
    check(done["status"]=="VERIFIED","local replay did not verify")
    for f in evidence.iterdir():
        check(TEACHER_SENTINEL not in f.read_bytes(),"teacher-only bytes leaked into report evidence")

    model=build_model(before,resumed,applied,undone,diff,past)
    html=page(model).encode()
    check(TEACHER_SENTINEL not in html and b"private-demo-data/" not in html,
          "public report links contained teacher material or a private location")
    put(out/"00-start.html",html)
    result={"fictional":True,"interactive_offline_replay":True,"page_changes_no_workspace":True,
            "before_revision":before["revision"],"resumed_signal":resumed["signal"],
            "old_unknown_preserved":s(resumed,"materials"),
            "draft_kept":diff["keep"],"draft_redo":diff["redo"],"draft_read_only":True,
            "new_revision":applied["revision"],"new_materials_initial":s(applied,"materials"),
            "undo_revision":undone["revision"],"old_path_unchanged":True,"teacher_bytes_omitted":True,
            "student_historical_view":past["view"],"shared_outline_sha256":recovered["sha256"],
            "source_receipts":files(evidence),"page_sha256":hx(html),"human_recovery_unmeasured":True}
    dump(out/"demo-evidence.json",result)
    return result


def format_state(status,kind,path):
    rows=[]
    task_hints={
        "outline":{"CONFIRMED":"原字节已与确认摘要核对，可继续使用。"},
        "materials":{
            "UNVERIFIED":"有保存记录，尚不能视为已经完成或直接发出。",
            "PENDING":"教师材料不会自动带到学生范围；要另做并核对。",
            "CONFIRMED":"有人工核对的记录；本页不链接教师限定内容。",
        },
        "review":{"PENDING":"等待当前方向的必要材料，不用把等待读成停滞或完成。"},
    }
    captions={
        "initial":("接手者核对已存回执；方向由负责人确定。","先查看已确认课纲。此刻的外部活动未知，不直接重试。"),
        "restored":("接手者核对材料；负责人决定是否改为学生版。","恢复只证明账可打开；先核对材料，或预览替代方向。"),
        "applied":("已模拟负责人确认新方向；材料需由维护者复核。","备一份学生范围材料；复用课纲，旧教师稿不进学生版本。"),
        "undone":("已模拟负责人同意恢复旧方向；旧证据仍保留。","继续核对教师方向下的复核；学生版仍在历史，未被删除。"),
    }
    for t in status["tasks"]:
        name,word=t["id"],t["status"]
        category={"CONFIRMED":"confirmed","UNVERIFIED":"unknown","PENDING":"pending"}[word]
        translated={"CONFIRMED":"已核对","UNVERIFIED":"未核对 / 状态未知","PENDING":"待处理"}[word]
        row={"name":TITLES[name],"kind":category,"status":translated,
             "hint":task_hints[name].get(word,"查看完整回执的已核内容。")}
        if name=="outline" and word=="CONFIRMED":
            row.update(path="shareable-example/shared-outline.md",link="查看共用课纲")
        rows.append(row)
    last=status.get("last_confirmed_at") or "未记录"
    owner,next_step=captions[kind]
    cost=("规划剩余 "+str(status["estimate"]["remaining"])+" 单位；仅估算，不是已花费用。")
    if status["signal"]=="DISCONNECTED_ACTIVITY_UNKNOWN":
        cost+=" 断线时的活动不判定。"
    return {"goal":status["goal"]["label"],"confirmed":f"{last} · 已记录事件 #{status['seq']}",
            "owner":owner,"next":next_step,"cost":cost,"tasks":rows,"receipt":path,
            "branch":f"当前展示修订 {status['revision']}，其他方向通过下方历史回执查看。"}


def build_model(before,resumed,applied,undone,draft,past):
    return {
        "states":{
            "initial":format_state(before,"initial","evidence/01-interrupted.json"),
            "restored":format_state(resumed,"restored","evidence/03-resumed-still-unverified.json"),
            "applied":format_state(applied,"applied","evidence/07-new-student-revision.json"),
            "undone":format_state(undone,"undone","evidence/09-reinstated-teacher-as-new-revision.json"),
        },
        "plans":{
            "change":{
                "title":"学生版：保留课纲，另做范围限定材料",
                "detail":"这份预览来自固定的本地演练。在终端实跑，先独立核对过旧材料，再绑定原修订与摘要；网页点击仅查看结果。",
                "keep":"共用课纲","change":"学生材料、学生范围的复核",
                "receipt":"evidence/06-preview-only.json","action":"在演练中确认改方向",
            },
            "undo":{
                "title":"回到教师方向，同时留着学生版历史",
                "detail":f"真实演练以当前事件序号确认恢复，生成单独修订 {undone['revision']}。不会删除学生修订 {past['revision']}。",
                "keep":"已核对的共用课纲与旧教师范围证据","change":"需进行当前方向的复核，旧证据不作为学生稿发送",
                "receipt":"evidence/10-student-history-read-only.json","action":"在演练中确认撤销",
            },
        },
        "evidence":[
            ("断线时已知的状态和待核项","evidence/01-interrupted.json"),
            ("从新目录接力后，待核仍是待核","evidence/03-resumed-still-unverified.json"),
            ("撤销一次未确认草案，不改变方向","evidence/05-withdrawn-no-direction-change.json"),
            ("新方向当时的保留项与重做项","evidence/06-preview-only.json"),
            ("教师方向恢复为单独修订","evidence/09-reinstated-teacher-as-new-revision.json"),
            ("学生修订历史只读状态","evidence/10-student-history-read-only.json"),
            ("共用课纲的逐字恢复证据","evidence/11-export-confirmed-outline.json"),
            ("重新核验所有修订","evidence/12-verify-retained-history.json"),
        ],
    }


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("new_directory",type=Path)
    args=parser.parse_args()
    try:
        out=args.new_directory.resolve()
        out.mkdir()
        replay(out)
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as error:
        parser.exit(2,f"Demo did not finish: {error}\n")
    print("Demo complete. Open 00-start.html in the new output directory.")


if __name__=="__main__":
    main()
