from pathlib import Path
import subprocess
import sys
import json
import unittest

HERE=Path(__file__).resolve().parent


def run(*args):
    return subprocess.run([sys.executable,"lab.py","roster.json",*args],cwd=HERE,capture_output=True,text=True)


class LabTests(unittest.TestCase):
    def test_handover_has_no_gap(self):
        r=run("--from","2026-12-08T11:29Z","--until","2026-12-08T11:32Z","--gate")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["scenarios"][0]["gap_samples"],0)

    def test_exact_handover_counterexample(self):
        r=run("--from","2026-12-08T11:29Z","--until","2026-12-08T11:32Z",
              "--without-team","green","--gate")
        self.assertEqual(r.returncode,1,r.stderr)
        outage=json.loads(r.stdout)["scenarios"][1]
        self.assertEqual(outage["gap_samples"],2)
        first=outage["first_counterexample"]
        self.assertEqual(first["at_utc"],"2026-12-08T11:30:00+00:00")
        self.assertEqual(first["missing_quorum"],{"coordinator":1,"response":1})

    def test_overnight_and_role_loss(self):
        r=run("--from","2026-12-09T03:29Z","--until","2026-12-09T03:31Z",
              "--without-role","response","--single-team-loss","--gate")
        self.assertEqual(r.returncode,1,r.stderr)
        report=json.loads(r.stdout)["scenarios"]
        self.assertEqual(report[0]["gap_samples"],0)
        first=report[1]["first_counterexample"]
        self.assertEqual(first["missing_quorum"],{"response":1})
        self.assertEqual(first["reached"]["night-controller"]["path"],["night-controller"])

    def test_invalid_clock_and_unknown_team(self):
        self.assertEqual(run("--from","2026-12-08T11:29","--until","2026-12-08T11:32Z").returncode,2)
        self.assertEqual(run("--from","2026-12-08T11:29Z","--until","2026-12-08T11:32Z",
                             "--without-team","unused").returncode,2)
