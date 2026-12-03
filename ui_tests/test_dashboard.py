import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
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

    def test_domain_report(self):
        previous=Path.cwd()
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                app=AppTest.from_file(str(APP)).run(timeout=30)
                app.sidebar.selectbox[0].select("memes").run(timeout=30)
                self.assertFalse(app.exception)
                next(b for b in app.button if b.label=="生成周报").click().run(timeout=30)
                self.assertFalse(app.exception)
                self.assertEqual(len(list(Path("data/reports/demo/memes").glob("*.json"))),1)
            finally:
                os.chdir(previous)

    def test_trend_import(self):
        fixture={"period":{"start":"2026-01-01","end":"2026-01-07"},"missing_dates":[],
                 "latest":[],"daily_keywords":[],"candidates":[{"keyword":"事件A"}],
                 "summary":"","unavailable":[]}
        previous=Path.cwd()
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                with patch("xhscrawler.discovery.discover",return_value=fixture):
                    app=AppTest.from_file(str(APP)).run(timeout=30)
                    next(b for b in app.button if "读取近7天热点" in b.label).click().run(timeout=30)
                    self.assertFalse(app.exception)
                    next(b for b in app.button if b.label=="使用前3个候选").click().run(timeout=30)
                    self.assertFalse(app.exception)
                    self.assertEqual(app.text_area[0].value,"事件A")
            finally:
                os.chdir(previous)

if __name__ == "__main__":
    unittest.main()
