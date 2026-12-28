"""Exercise the trilogy watch command without running the workflow."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROBE = Path(__file__).with_name("trilogy_probe.sh")
OA = "ontology-anything"
AOM = "auto-ontology-mcp"
workflow = None


class ProbeTests(unittest.TestCase):
    def fixtures(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.results = root / "saved results"
        self.env = dict(os.environ, TRILOGY_RESULTS=str(self.results))
        for key in ("OA_REPO", "AOM_REPO"):
            repo = root / key
            self.env[key] = str(repo)
            subprocess.run(["git", "init", "-q", repo], check=True)
            subprocess.run(["git", "-C", repo, "-c", "user.name=Test",
                            "-c", "user.email=test@example.org", "commit", "-q",
                            "--no-gpg-sign", "--allow-empty", "-m", key], check=True)
        self.oa, self.aom = [
            subprocess.check_output(["git", "-C", self.env[key], "rev-parse", "HEAD"],
                                    text=True).strip()[:8]
            for key in ("OA_REPO", "AOM_REPO")
        ]

    def record(self, oa, aom, meta="acca817f"):
        self.results.write_text(f"commits: {OA} {oa} meta-ontology-lean {meta} {AOM} {aom}\n"
                                "PASS contracts\n")

    def check_probe(self, code, expected):
        result = subprocess.run(["sh", PROBE], env=self.env, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, expected, ""))

    def test_single(self):
        self.fixtures()
        self.record("47ffd5b8", self.aom)
        self.check_probe(1, f"{OA} 47ffd5b8 -> {self.oa}\n")
        self.record(self.oa, "b190decd")
        self.check_probe(1, f"{AOM} b190decd -> {self.aom}\n")

    def test_both(self):
        self.fixtures()
        self.record("47ffd5b8", "b190decd")
        self.check_probe(1, f"{OA} 47ffd5b8 -> {self.oa}, {AOM} b190decd -> {self.aom}\n")

    def test_unchanged(self):
        self.fixtures()
        for meta in ("acca817f", "00000000"):
            self.record(self.oa, self.aom, meta)
            self.check_probe(0, "")
        self.results.write_text(f"commits: {AOM} {self.aom} {OA} {self.oa}\n")
        self.check_probe(0, "")

    def test_unavailable(self):
        self.fixtures()
        self.check_probe(1, "results.txt missing or unreadable\n")
        self.results.write_text("broken\n")
        self.check_probe(1, "results.txt invalid commits header\n")
        self.results.write_text(f"commits: {OA} {self.oa}\n{AOM} {self.aom}\n")
        self.check_probe(1, f"{AOM} missing recorded commit\n")
        self.results.write_text(f"commits: {OA} {self.oa} {OA} {self.oa} {AOM} {self.aom}\n")
        self.check_probe(1, f"{OA} invalid recorded commit\n")
        self.record("unknown", self.aom)
        self.check_probe(1, f"{OA} invalid recorded commit\n")
        self.record(self.oa, self.aom)
        self.env["AOM_REPO"] += "/missing"
        self.check_probe(1, f"{AOM} cannot read HEAD\n")

    def test_installed(self):
        if workflow is None:
            self.skipTest("pass --workflow to check the installed watch")
        config = json.loads(workflow.read_text())
        self.assertEqual(config["id"], 4)
        self.assertEqual(config["name"], "트릴로지 이어 돌리기 결과 갱신")
        root = Path.home() / "preconquer" / "worktrees"
        paths = (f"TRILOGY_RESULTS={root}/meta-ontology-lean/preconquer-gogoymh/demo/trilogy/results.txt\n"
                 f"OA_REPO={root}/{OA}/preconquer-gogoymh\n"
                 f"AOM_REPO={root}/{AOM}/preconquer-gogoymh\n")
        self.assertEqual(config["trigger"]["probe"].rstrip(), paths + PROBE.read_text().rstrip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--workflow", type=Path)
    args, remaining = parser.parse_known_args()
    workflow = args.workflow
    unittest.main(argv=[__file__, *remaining])
