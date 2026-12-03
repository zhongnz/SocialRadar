import os
import tempfile
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "weekly_app.py"

class DashboardTests(unittest.TestCase):
    def test_offline_weekly_dashboard(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                app = AppTest.from_file(str(APP)).run(timeout=30)
                self.assertFalse(app.exception)
                next(b for b in app.button if b.label == "生成周报").click().run(timeout=30)
                self.assertFalse(app.exception)
                self.assertEqual(len(list(Path("data/reports/demo").glob("*.json"))), 1)
                self.assertEqual(app.metric[0].value, "3")
            finally:
                os.chdir(previous)

if __name__ == "__main__":
    unittest.main()
