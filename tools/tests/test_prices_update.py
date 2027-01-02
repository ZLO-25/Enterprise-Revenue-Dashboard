"""月底股價存早一天要能自己改正（2026-11、2026-12 的 ASML）；分析師預估年度剛結束與待確認重試（2026-12 的 27 家）。"""
import datetime as dt, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import prices_update as PU  # noqa: E402


def row(m, d, c, **k):
    return {"m": m, "d": d, "c": c, **k}


class MonthEnd(unittest.TestCase):
    OLD = {"monthly": [row("2026-11", "2026-11-30", 1222.0), row("2026-12", "2026-12-30", 1294.6, x="twse")]}

    def test_small_gap_corrected(self):
        """差 0.34%（小於 0.5%）也要改正，而且要重新核對（x 拿掉）。"""
        new = [row("2026-11", "2026-11-30", 1222.0), row("2026-12", "2026-12-31", 1290.2)]
        got = PU.merge(self.OLD, new, "asml", False, {"2026-11-30": 1222.0, "2026-12-30": 1294.6, "2026-12-31": 1290.2})
        self.assertEqual(got[1], row("2026-12", "2026-12-31", 1290.2))

    def test_big_gap_corrected_without_accept(self):
        old = {"monthly": [row("2026-11", "2026-11-27", 1198.0)]}
        got = PU.merge(old, [row("2026-11", "2026-11-30", 1222.0)], "asml", False, {"2026-11-27": 1198.0, "2026-11-30": 1222.0})
        self.assertEqual(got[0]["c"], 1222.0)

    def test_split_still_blocked(self):
        """同一天的收盤價也變了＝分割，照舊擋下。"""
        new = [row("2026-11", "2026-11-30", 611.0), row("2026-12", "2026-12-31", 645.1)]
        self.assertIsNone(PU.merge(self.OLD, new, "asml", False, {"2026-11-30": 611.0, "2026-12-30": 647.3, "2026-12-31": 645.1}))

    def test_same_day_keeps_old(self):
        got = PU.merge(self.OLD, [row("2026-12", "2026-12-30", 1294.7)], "asml", False, {"2026-12-30": 1294.7})
        self.assertEqual((got[0]["c"], got[0]["x"]), (1294.6, "twse"))

    def test_stale_when_daily_is_later(self):
        self.assertTrue(PU.price_stale(self.OLD, "2026-12", "2026-12-31"))
        self.assertFalse(PU.price_stale(self.OLD, "2026-12", "2026-12-30"))
        self.assertFalse(PU.price_stale(self.OLD, "2026-12", None))
        self.assertTrue(PU.price_stale(self.OLD, "2027-01", None))


class Forward(unittest.TestCase):
    A, B = (110.7, 35), (149.96, 36)

    def f(self, fy0, m):
        return PU.forward_fields(dt.date.fromisoformat(fy0), self.A, self.B, m)

    def test_normal(self):
        r = self.f("2026-12-31", "2026-11")
        self.assertEqual((r["fy1End"], r["eps1"], r["eps2"]), ("2026-12-31", 110.7, 149.96))

    def test_year_just_ended_uses_next_year(self):
        for fy0 in ("2026-12-31", "2026-12-27"):       # 曆年制、AMD 的 52／53 週制
            r = self.f(fy0, "2026-12")
            self.assertEqual((r["fy1End"][:4], r["eps1"], r["eps2"], r["n1"], r["n2"]), ("2027", 149.96, None, 36, None))

    def test_ended_long_ago_pending(self):
        self.assertTrue(self.f("2026-12-31", "2027-01")["why"].startswith("待確認："))
        self.assertTrue(self.f("2026-11-01", "2026-11")["why"].startswith("待確認："))

    def test_pending_retried_until_window_closes(self):
        why, ok = {"forward": [{"m": "2026-12", "why": "待確認：x"}]}, {"forward": [{"m": "2026-12", "eps1": 1}]}
        with mock.patch.object(PU, "today", return_value=dt.date(2027, 1, 2)):
            self.assertTrue(PU.forward_pending(why, "2026-12"))
            self.assertTrue(PU.forward_pending({"forward": []}, "2026-12"))
            self.assertFalse(PU.forward_pending(ok, "2026-12"))
        with mock.patch.object(PU, "today", return_value=dt.date(2027, 1, 11)):
            self.assertFalse(PU.forward_pending(why, "2026-12"))

    def test_retry_only_touches_forward(self):
        """股價已最新：不重抓歷史；抓到才換掉待確認，沒抓到不寫檔。"""
        comp = {"code": "t", "price": {"yahoo": "T", "currency": "USD", "from": "2020-01"}}
        for snap, writes in (({"m": "2026-12", "eps1": 1.0}, 1), ({"m": "2026-12", "why": "待確認：y"}, 0)):
            p = {"monthly": [row("2026-12", "2026-12-31", 10.0)], "forward": [{"m": "2026-11", "eps1": 9}, {"m": "2026-12", "why": "待確認：x"}]}
            with mock.patch.multiple(PU, today=lambda: dt.date(2027, 1, 2), cfg_companies=lambda *_: [comp], load_prices=lambda *_: p,
                                     daily_last=lambda *_: "2026-12-31", fetch_monthly=mock.Mock(side_effect=AssertionError),
                                     fetch_forward=lambda *_: snap, save_prices=mock.DEFAULT) as M, mock.patch.object(sys, "argv", ["x"]):
                self.assertEqual(PU.main(), 0)
            self.assertEqual(M["save_prices"].call_count, writes)
            self.assertEqual([f["m"] for f in p["forward"]], ["2026-11", "2026-12"])


if __name__ == "__main__":
    unittest.main()
