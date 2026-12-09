"""Feed multiple requests to a running console before EOF."""
import json
from pathlib import Path
import selectors
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent


class ConsoleIntegration(unittest.TestCase):
    def test_fresh_queries_and_recovery_after_invalid_input(self):
        with subprocess.Popen([sys.executable, ROOT / 'quorum_console.py', ROOT / 'roster.json'],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as process, selectors.DefaultSelector() as readable:
            readable.register(process.stdout, selectors.EVENT_READ)
            try:
                def send(raw):
                    process.stdin.write(raw + "\n")
                    process.stdin.flush()
                    self.assertTrue(readable.select(timeout=4), "no response while stdin is still open")
                    return json.loads(process.stdout.readline())

                first = send(json.dumps({'at': '2026-12-08T11:30Z', 'without_teams': [], 'without_roles': []}))
                self.assertIn("error", send("{invalid"))
                self.assertIn("error", send("x" * 8200))
                second = send(json.dumps({'at': '2026-12-08T11:30Z', 'without_teams': ['green'], 'without_roles': []}))
                self.assertEqual(first, send(json.dumps({'at': '2026-12-08T11:30Z', 'without_teams': [], 'without_roles': []})))
                self.assertTrue(process.poll() is None)
                self.assertEqual(first["quorum"], "met")
                self.assertEqual(first["single_contact_failures_break_quorum"]["night-controller"], {"coordinator": 1, "response": 1})
                self.assertEqual(second["quorum"], "gap")
                self.assertEqual(second["single_contact_failures_break_quorum"], {})
                process.stdin.close()
                self.assertEqual(process.wait(timeout=4), 0)
            finally:
                if process.poll() is None:
                    process.kill()
