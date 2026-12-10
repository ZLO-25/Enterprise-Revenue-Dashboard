"""tools/consensus.py：抓不到預估時的重試與「今天已有快照就不算失敗」（2026-12-10 Yahoo 擋 crumb 回 401 而亮紅燈）。"""
import datetime, io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import consensus as C

T = datetime.date(2026, 12, 10)
SNAP = {"date": "2026-12-10", "period": "1Q27", "epsAvg": 1.0, "epsLow": None, "epsHigh": None, "epsN": 1, "epsBasis": None,
        "revAvg": 2.0, "revLow": None, "revHigh": None, "revN": 1, "cur": "USD"}


class HasToday(unittest.TestCase):
    def test_match(self):
        self.assertTrue(C.has_today({"snapshots": [{"date": "2026-12-10", "period": "1Q27"}]}, "1Q27", T))

    def test_other_day_or_quarter(self):
        self.assertFalse(C.has_today({"snapshots": [{"date": "2026-12-09", "period": "1Q27"}]}, "1Q27", T))
        self.assertFalse(C.has_today({"snapshots": [{"date": "2026-12-10", "period": "2Q27"}]}, "1Q27", T))
        self.assertFalse(C.has_today(None, "1Q27", T))


class Main(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "data", "consensus"))
        self.w("companies.json", {"companies": [{"code": "mu", "enabled": True, "currency": "USD", "price": {"yahoo": "MU"}}]})
        self.w("data/mu.json", {"quarters": [{"q": "4Q26", "rd": "2026-09-23"}], "events": [{"date": "2026-12-17", "t": "1Q27 財報"}]})
        self.w("data/sec-feed.json", {"companies": {}})

    def w(self, p, obj):
        with open(os.path.join(self.d, p), "w", encoding="utf8") as fh:
            json.dump(obj, fh)

    def run_main(self, results):
        calls = iter(results)
        with mock.patch.object(C, "ROOT", self.d), mock.patch.object(C, "today", return_value=T), \
                mock.patch.object(C, "snap", side_effect=lambda *a: next(calls)), mock.patch.object(C.time, "sleep"), \
                mock.patch.object(sys, "argv", ["consensus.py"]), redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as e:
                C.main()
        return e.exception.code, out.getvalue()

    def saved(self):
        return json.load(open(os.path.join(self.d, "data", "consensus", "mu.json"), encoding="utf8"))["snapshots"]

    def test_empty_result_is_retried(self):
        code, _ = self.run_main([(None, "Yahoo 沒有當季（0q）預估"), (dict(SNAP), None)])
        self.assertEqual(code, 0)
        self.assertEqual(len(self.saved()), 1)

    def test_fail_without_today_snapshot_is_red(self):
        code, out = self.run_main([(None, "Yahoo 沒有當季（0q）預估")] * 3)
        self.assertEqual(code, 1)
        self.assertIn("拍照失敗", out)

    def test_fail_with_today_snapshot_is_ok_and_keeps_it(self):
        self.w("data/consensus/mu.json", {"code": "mu", "snapshots": [dict(SNAP)]})
        code, out = self.run_main([(None, "Yahoo 沒有當季（0q）預估")] * 3)
        self.assertEqual(code, 0)
        self.assertIn("今天稍早已有快照", out)
        self.assertEqual(self.saved(), [SNAP])

    def test_yesterday_snapshot_does_not_count(self):
        self.w("data/consensus/mu.json", {"code": "mu", "snapshots": [dict(SNAP, date="2026-12-09")]})
        code, _ = self.run_main([(None, "x")] * 3)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
