"""每日摘要的排班：財報季只做快報、週日補跑檢查、分析寫完後又有重大申報要更新。"""
import datetime as dt, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import daily
import daily_brief as B

SUN = dt.date(2026, 12, 27)


def need(**k):
    return dict({"flash": [], "complete": [], "verify": [], "est": [], "stuck": [], "analysis": []}, **k)


class Caps(unittest.TestCase):
    def test_normal_and_season(self):
        self.assertEqual(B.caps_for(need(flash=["a", "b"])), (B.CAPS, False))
        self.assertEqual(B.caps_for(need(flash=["a", "b", "c"])), (B.SEASON_CAPS, True))

    def test_season_plan_text(self):
        n = need(flash=list("abcde"), complete=["x"], verify=["y"])
        with mock.patch.object(daily, "load_cal", return_value={"lastSuccess": "2027-01-29", "companies": {}, "fired": {"news": "2027-01-24"}}), \
             mock.patch.object(B, "missed_detail", return_value=[]):
            txt = "\n".join(B.plan_part(dt.date(2027, 1, 30), n))
        self.assertIn("財報季模式：5 家", txt)
        self.assertIn("快報：今天做 a、b、c、d；留到下一次 e", txt)
        self.assertIn("補完：今天不做，留到之後 x", txt)


class Catchup(unittest.TestCase):
    def run_(self, cal, n):
        with mock.patch.object(daily, "load_cal", return_value=cal), mock.patch.object(B, "stages", return_value=n):
            return B.catchup(SUN)

    def test_nothing(self):
        self.assertIn("不用補", self.run_({"lastSuccess": "2026-12-26"}, need(verify=["nvda"])))   # 只剩核對（等年報）不算積壓

    def test_missed_days_fire_once(self):
        r = self.run_({"lastSuccess": "2026-12-23"}, need())
        self.assertIn("缺跑 3 天（12-24、12-25、12-26）", r)
        self.assertIn(B.TRIGGERS["daily"], r)
        again = self.run_({"lastSuccess": "2026-12-23", "fired": {"extra": "2026-12-27"}}, need())
        self.assertNotIn("fire_trigger", again)

    def test_backlog(self):
        self.assertIn("待快報 1 家", self.run_({"lastSuccess": "2026-12-26"}, need(flash=["mu"])))


class Redo(unittest.TestCase):
    def test_only_filings_after_analysis(self):
        feed = {"companies": {"nvda": {"major": [{"date": "2026-11-12", "high": True}, {"date": "2026-11-23", "high": True}, {"date": "2026-12-09", "high": False}]},
                              "gd": {"major": [{"date": "2026-10-08", "high": True}]}}}
        an = {"nvda.json": {"date": "2026-11-20"}, "gd.json": {"date": "2026-10-30"}}

        def fake(*p, default=None):
            return feed if p[-1] == "sec-feed.json" else an.get(p[-1], default)
        with mock.patch.object(B, "jload", side_effect=fake), mock.patch.object(daily, "enabled", return_value=[{"code": "nvda"}, {"code": "gd"}, {"code": "tsmc"}]):
            self.assertEqual(B.redo_analysis(dt.date(2026, 12, 22)), [("nvda", "2026-11-20", 1)])


if __name__ == "__main__":
    unittest.main()
