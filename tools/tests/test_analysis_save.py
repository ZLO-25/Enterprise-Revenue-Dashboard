"""tools/analysis_save.py：歷次結論用「季度＋日期」認，同一季重寫（重大申報後更新）不可丟掉舊結論。"""
import contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import analysis_save as S


class HistoryTest(unittest.TestCase):
    def save(self, root, q, date, conclusion):
        src = os.path.join(root, "new.json")
        with open(src, "w", encoding="utf8") as f:
            json.dump({"q": q, "date": date, "verdict": "觀察", "conclusion": conclusion}, f)
        with mock.patch.object(S, "ROOT", root), mock.patch.object(S.V, "load", return_value={}), \
                mock.patch.object(S.V, "check_analysis"), mock.patch.object(sys, "argv", ["x", "demo", src]), \
                contextlib.redirect_stdout(io.StringIO()):
            S.main()
        with open(os.path.join(root, "data", "analysis", "demo.json"), encoding="utf8") as f:
            return [(h["q"], h["date"], h["conclusion"]) for h in json.load(f)["history"]]

    def test_same_quarter_new_date_keeps_old(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(self.save(t, "2Q27", "2026-08-28", "a"), [])
            self.save(t, "3Q27", "2026-11-20", "b")
            self.assertEqual(self.save(t, "3Q27", "2026-12-23", "c"),
                             [("2Q27", "2026-08-28", "a"), ("3Q27", "2026-11-20", "b")])

    def test_same_day_rewrite_does_not_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            self.save(t, "3Q27", "2026-11-20", "a")
            self.save(t, "3Q27", "2026-12-23", "b")
            self.assertEqual(self.save(t, "3Q27", "2026-12-23", "c"), [("3Q27", "2026-11-20", "a")])


if __name__ == "__main__":
    unittest.main()
