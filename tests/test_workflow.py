"""Original CLI/console fixtures for technical testing only."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class HandoffTest(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(prefix="Harmony exercise ")
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.ws=self.root/"workbook"
        self.project="foundations"
        self.goal={"schema":"harmony.goal.v1","project":self.project,
                   "course":"signals","audience":"teacher","label":"Fictional instructor pack"}
        self.old=self.doc("old",self.goal)
        self.new=self.doc("new",{**self.goal,"audience":"student","label":"Fictional learner pack"})
        self.cli("init",self.old,self.ws)

    def doc(self,name,data):
        p=self.root/(name+".json")
        p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        return p

    def shell(self,*args,stdin=None):
        return subprocess.run([sys.executable,"-B","-S","-m","harmony_handoff",*map(str,args)],
                              cwd=ROOT,capture_output=True,input=stdin)
    def cli(self,*args,rc=0):
        p=self.shell(*args)
        self.assertEqual(p.returncode,rc,(args,p.stdout,p.stderr))
        if rc==0:
            return json.loads(p.stdout)
        self.assertEqual(p.stdout,b"")

    def call(self,action,*args,**kwargs):
        return self.cli(action,self.ws,self.project,*args,**kwargs)

    def capture(self,task,content):
        p=self.root/(task+".source")
        p.write_bytes(content)
        record=self.call("capture",task,p)
        self.assertEqual((record["status"],record["sha256"]),("UNVERIFIED",sha256(content).hexdigest()))
        return record["sha256"]

    def accept(self,task,b):
        d=self.capture(task,b)
        self.call("confirm",task,d)
        return d

    def test_interruption_preview_console_apply_undo_recover(self):
        self.accept("outline",b"Fictional shared outline\r\n")
        unknown_content=b"Fictional instructor answers only"
        unknown=self.capture("materials",unknown_content)
        self.call("interrupt")
        lost=self.call("status")
        self.assertEqual(lost["signal"],"DISCONNECTED_ACTIVITY_UNKNOWN")
        self.assertEqual(lost["tasks"][1]["status"],"UNVERIFIED")
        self.assertTrue(lost["last_confirmed_at"].endswith("+00:00"))
        self.call("confirm","materials",unknown,rc=2)
        self.call("resume")
        self.assertEqual(self.call("status")["tasks"][1]["status"],"UNVERIFIED")
        self.call("confirm","materials","0"*64,rc=2)
        self.call("confirm","materials",unknown)
        before=self.call("status")
        abandoned=self.root/"first draft"
        preview=self.call("propose",self.new,abandoned)
        self.assertEqual(self.call("status"),before)
        self.assertEqual(preview["keep"],["outline"])
        self.assertEqual(preview["redo"],["materials","review"])
        self.assertEqual(preview["estimate"],{"kind":"PLANNING_UNITS_NOT_SPENT","remaining":4})
        self.call("withdraw",abandoned,preview["sha256"])
        self.call("apply",abandoned,preview["sha256"],rc=2)
        stale=self.root/"will go stale"
        draft=self.call("propose",self.new,stale)
        peer=self.root/"evidence interim"
        self.capture("review",b"Unverified note")
        self.call("apply",stale,draft["sha256"],rc=2)
        finish=self.root/"current draft"
        draft=self.call("propose",self.new,finish)
        self.call("apply",finish,"0"*64,rc=2)
        p=self.shell("console",self.ws,self.project,stdin=f'4\n{finish}\n{draft["sha256"]}\n0\n'.encode())
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertIn(b"DIRECTION_APPLIED",p.stdout)
        after=self.call("status")
        self.assertEqual(after["goal"]["audience"],"student")
        self.assertEqual([v["status"] for v in after["tasks"]],["CONFIRMED","PENDING","PENDING"])
        self.assertIsNone(after["tasks"][1]["sha256"])
        self.assertEqual(self.call("status","--revision",1)["view"],"HISTORICAL")
        self.call("apply",finish,draft["sha256"],rc=2)
        self.call("undo",1,"--confirm-seq",after["seq"]-1,rc=2)
        self.assertEqual(self.call("undo",1,"--confirm-seq",after["seq"])["revision"],3)
        revived=self.call("status")
        self.assertEqual(revived["goal"]["audience"],"teacher")
        restored=self.root/"answers"
        self.call("recover",1,"materials",restored)
        self.assertEqual((restored/"artifact.bin").read_bytes(),unknown_content)
        self.call("recover",2,"materials",self.root/"not saved",rc=2)
        self.assertEqual(self.call("verify")["revisions"],3)
        snap=self.root/"private snapshot"
        self.call("freeze",snap)
        incoming=self.root/"fresh cold copy"
        self.cli("restore",snap,"another-project",incoming,rc=2)
        self.assertFalse(incoming.exists())
        self.cli("restore",snap,self.project,incoming)
        self.assertEqual(self.cli("status",incoming,self.project),revived)
        self.cli("restore",snap,self.project,incoming,rc=2)
        (snap/"SHA256").write_text("0"*64+"\n")
        self.cli("restore",snap,self.project,self.root/"bad snapshot",rc=2)

    def test_scope_dependencies_and_digest_replay(self):
        queued=self.capture("materials",b"Fictional instructor")
        self.call("confirm","materials",queued,rc=2)
        self.cli("status",self.ws,"outside-workshop",rc=2)
        self.accept("outline",b"Shared")
        self.call("confirm","materials",queued)
        path=self.root/"proposal"
        self.call("propose",self.new,path)
        (path/"draft.json").write_bytes(b"{}\n")
        self.call("apply",path,sha256(b"{}\n").hexdigest(),rc=2)
        self.call("verify")
        p=self.shell("console",self.ws,self.project,stdin=b"6\nnot-an-int\n0\n0\n")
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertIn(b"No action taken",p.stdout)


if __name__=="__main__":
    unittest.main()
