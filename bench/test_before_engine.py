"""Exercise before_engine in separate processes with real Git and a small Lake stand-in."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class BeforeEngineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.a, self.b = self.root / "a", self.root / "b"
        self.a.mkdir()
        self.git("init", "-q")
        (self.a / "lean-toolchain").write_text("fixture\n")
        self.git("add", "lean-toolchain")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-qm", "fixture")
        self.git("worktree", "add", "-q", "--detach", str(self.b), "HEAD")
        self.initial = self.git("worktree", "list", "--porcelain")
        for folder in (self.a, self.b):
            (folder / "bench/oaei/proposals").mkdir(parents=True)
            (folder / "bench/data/work").mkdir(parents=True)
        self.log = self.root / "builds"
        lake = self.root / "lake"
        lake.write_text("""#!/bin/sh
set -eu
test "$*" = "build meta-ontology"
test "$(cat lean-toolchain)" = fixture
echo build >> "$LOG"
exe=.lake/build/bin/meta-ontology
mkdir -p .lake/build/bin
echo partial > "$exe"
chmod +x "$exe"
sleep 0.2
if [ "$FAIL" = yes ]; then exit 1; fi
printf '#!/bin/sh\\necho ready\\n' > "$exe"
""")
        lake.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.a, text=True)

    def start(self, folder, fail=False):
        script = """
import os, sys
sys.path.insert(0, sys.argv.pop())
commit = sys.argv.pop()
import run
run.BEFORE_ENGINE_COMMIT = commit
os.environ["PATH"] = os.environ["BIN"] + os.pathsep + os.environ["PATH"]
print(run.before_engine())
"""
        return subprocess.Popen(
            [sys.executable, "-c", script, str(folder), str(folder / "bench/data"), "java",
             self.git("rev-parse", "HEAD").strip(), str(Path(__file__).resolve().parent)],
            cwd=folder, env=dict(os.environ, LOG=str(self.log), BIN=str(self.root),
                                 FAIL="yes" if fail else "no"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def result(self, proc):
        out, err = proc.communicate(timeout=30)
        self.assertEqual(proc.returncode, 0, err)
        exe = out.strip()
        self.assertEqual(subprocess.check_output([exe], text=True), "ready\n")
        return exe

    def test_shared(self):
        first, second = self.start(self.a), self.start(self.b)
        paths = [self.result(first), self.result(second)]
        paths.extend(self.result(self.start(folder)) for folder in (self.a, self.b))
        self.assertEqual(self.git("worktree", "list", "--porcelain"), self.initial)
        self.assertEqual(self.log.read_text().splitlines(), ["build"])
        self.assertEqual(len(set(paths)), 1)

    def test_retry(self):
        failed = self.start(self.a, fail=True)
        failed.communicate(timeout=30)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(self.log.read_text().splitlines(), ["build"])
        self.result(self.start(self.a))
        self.result(self.start(self.b))
        self.assertEqual(self.log.read_text().splitlines(), ["build", "build"])
        self.assertEqual(self.git("worktree", "list", "--porcelain"), self.initial)


if __name__ == "__main__":
    unittest.main()
