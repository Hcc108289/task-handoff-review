"""Build, install and use a real local course handoff outside the source."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Portable(unittest.TestCase):
    def test_installed_recovery_and_uninstall(self):
        with TemporaryDirectory(prefix="fictional course 中文 ") as td:
            p=Path(td)
            def run(*args,rc=0):
                a=subprocess.run([sys.executable,"-B",*map(str,args)],cwd=p,
                                 capture_output=True,check=False,timeout=35)
                self.assertEqual(a.returncode,rc,a.stderr.decode(errors="replace"))
                return a.stdout
            tool=ROOT/"tools/portable.py"
            first=p/"verified.pyz"; second=p/"repeat.pyz"
            dg=run(tool,"build",ROOT,first).decode().strip()
            self.assertEqual(run(tool,"build",ROOT,second).decode().strip(),dg)
            self.assertEqual(first.read_bytes(),second.read_bytes())
            d=p/"dedicated program"; w=p/"private course"; restored=p/"reopened"
            run(tool,"install",first,"0"*64,d,rc=2)
            self.assertFalse(d.exists())
            run(tool,"install",first,dg,d)
            run(tool,"install",first,dg,d,rc=2)
            app=d/"Harmony.pyz"
            def call(*args,rc=0):
                raw=run(app,*args,rc=rc)
                return json.loads(raw) if rc==0 and raw.strip() else None
            goal=p/"teacher goal.json"
            target=p/"student goal.json"
            pid="example"
            fixed={"schema":"harmony.goal.v1","project":pid,"course":"signals","label":"Practical reading"}
            goal.write_text(json.dumps({**fixed,"audience":"teacher"}),encoding="utf-8")
            target.write_text(json.dumps({**fixed,"audience":"student"}),encoding="utf-8")
            outline=p/"source.md"
            outline.write_bytes(b"# Fictional lesson\r\n")
            h=hashlib.sha256(outline.read_bytes()).hexdigest()
            call("init",goal,w)
            call("capture",w,pid,"outline",outline)
            call("confirm",w,pid,"outline","0"*64,rc=2)
            call("confirm",w,pid,"outline",h)
            call("interrupt",w,pid)
            call("resume",w,pid)
            proposal=p/"new direction"
            handoff=call("status",w,pid)
            call("propose",w,pid,target,proposal)
            self.assertEqual(handoff,call("status",w,pid))
            frozen=p/"sealed workspace"
            call("freeze",w,pid,frozen)
            call("restore",frozen,pid,restored)
            call("verify",restored,pid)
            self.assertEqual(handoff,call("status",restored,pid))
            output=p/"recovered outline"
            call("recover",restored,pid,1,"outline",output)
            self.assertIn(outline.read_bytes(),[f.read_bytes() for f in output.rglob("*") if f.is_file()])
            note=d/"keep.txt"
            note.write_bytes(b"keep")
            run(tool,"uninstall",d,dg,rc=2)
            self.assertEqual(note.read_bytes(),b"keep")
            note.unlink()
            run(tool,"uninstall",d,dg)
            self.assertFalse(d.exists())
            self.assertTrue(w.is_dir() and restored.is_dir() and output.is_dir())
