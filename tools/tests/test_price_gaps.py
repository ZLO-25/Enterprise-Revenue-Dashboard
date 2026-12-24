"""來源漏掉已存過的日期要沿用存檔；缺交易日要查得出來（2026-12-22 事件）。"""
import datetime as dt, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kbar_update as KB
import prices_daily as PD

OLD = [["2026-12-18", 100.0], ["2026-12-21", 102.0], ["2026-12-22", 99.0]]


class KeepSaved(unittest.TestCase):
    def test_missing_day_kept(self):
        rows, kept = PD.keep_saved(OLD, [["2026-12-18", 100.0], ["2026-12-21", 102.0], ["2026-12-23", 101.0]])
        self.assertEqual(kept, ["2026-12-22"])
        self.assertEqual([r[0] for r in rows], ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"])
        self.assertEqual(rows[2][1], 99.0)

    def test_missing_last_day_kept(self):
        self.assertEqual(PD.keep_saved(OLD, OLD[:2])[0], OLD)

    def test_source_value_wins(self):
        new = OLD[:2] + [["2026-12-22", 99.5]]
        self.assertEqual(PD.keep_saved(OLD, new), (new, []))

    def test_split_rebase_not_mixed(self):
        new = [["2026-12-18", 50.0], ["2026-12-21", 51.0], ["2026-12-23", 50.5]]
        self.assertEqual(PD.keep_saved(OLD, new), (new, []))

    def test_null_and_out_of_window(self):
        old = [["2021-01-04", 10.0]] + OLD[:2] + [["2026-12-22", None]]
        self.assertEqual(PD.keep_saved(old, OLD[:2]), (OLD[:2], []))

    def test_first_run(self):
        self.assertEqual(PD.keep_saved(None, OLD), (OLD, []))

    def test_kbar(self):
        bar = lambda d, c: [d, c, c + 1, c - 1, c, 10]
        old = [bar(d, c) for d, c in OLD]
        got = KB.merge_saved([bar("2026-12-21", 102.0), bar("2026-12-23", 101.0)], [old])
        self.assertEqual([b[0] for b in got], ["2026-12-21", "2026-12-22", "2026-12-23"])
        self.assertEqual(got[1], old[2])


class Gaps(unittest.TestCase):
    T = dt.date(2026, 12, 24)

    def test_us_all_missing_found_by_vix(self):
        ds = ["2026-12-18", "2026-12-21", "2026-12-23"]
        self.assertEqual(PD.find_gaps({"US": {"a": ds, "b": ds}}, ["2026-12-21", "2026-12-22", "2026-12-23"], self.T),
                         [("a", ["2026-12-22"]), ("b", ["2026-12-22"])])

    def test_holiday_not_gap(self):
        ds = ["2026-11-25", "2026-11-27"]
        self.assertEqual(PD.find_gaps({"US": {"a": ds}}, ["2026-11-25", "2026-11-26", "2026-11-27"], dt.date(2026, 11, 28)), [])

    def test_peer_market(self):
        g = {"TW": {"a": ["2026-12-18", "2026-12-22"], "b": ["2026-12-18", "2026-12-21", "2026-12-22"]}}
        self.assertEqual(PD.find_gaps(g, [], self.T), [("a", ["2026-12-21"])])

    def test_holidays(self):
        h = PD.us_holidays(2026)
        self.assertTrue({"2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25"} <= h)
        self.assertNotIn("2021-12-31", PD.us_holidays(2022))


if __name__ == "__main__":
    unittest.main()
