"""重大申報監看：分類、讀原文的判斷、沿用舊結果、哪些還沒處理。"""
import datetime as dt, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import major as M

TODAY = dt.date(2026, 12, 22)
CEO = ("Item 5.02 Departure of Directors or Certain Officers. On November 11, 2026, the Board of the Company accepted the resignation of Jen-Hsun Huang "
       "as President and Chief Executive Officer. The Board appointed Colette M. Kress as interim Chief Executive Officer. Item 9.01 Exhibits.")


def recent(*rows):
    k = ("form", "filingDate", "accessionNumber", "primaryDocument", "items")
    return {n: [r[i] for r in rows] for i, n in enumerate(k)}


class Judge(unittest.TestCase):
    def test_ceo_resigns(self):
        who, q = M.exec_change(CEO)
        self.assertEqual(who, "執行長")
        self.assertIn("resignation", q)

    def test_cfo_appointed(self):
        self.assertEqual(M.exec_change("Item 5.02 The Company appointed Jane A. Doe as Chief Financial Officer, effective January 1, 2027.")[0], "財務長")

    def test_director_election_is_not_high(self):
        t = "Item 5.02 On May 1, 2026, the Board elected John Roe to serve as a director. Mr. Roe will receive the standard director compensation."
        self.assertIsNone(M.exec_change(t))

    def test_pay_plan_is_not_high(self):
        t = "Item 5.02 The Committee approved a bonus plan for the Chief Executive Officer. Upon termination of employment, the Chief Executive Officer forfeits the award."
        self.assertIsNone(M.exec_change(t))

    def test_president_leaves_but_stays_ceo(self):
        t = ("Item 5.02 In connection with this appointment, Joseph Dominguez will resign as Constellation’s President, effective January 1, 2027, "
             "and will remain as Chief Executive Officer and Chair of the Board of Directors.")
        self.assertIsNone(M.exec_change(t))

    def test_amendment_is_followup(self):
        self.assertFalse(M.judge({"kind": "exec", "form": "8-K/A"}, CEO)["high"])
        self.assertTrue(M.judge({"kind": "exec", "form": "8-K"}, CEO)["high"])

    def test_controls_not_effective(self):
        t = ("Our Chief Executive Officer and Chief Financial Officer concluded that our disclosure controls and procedures were not effective as of October 25, 2026 "
             "because of the material weaknesses described below. Other text.")
        self.assertEqual(M.controls(t)[0], False)

    def test_controls_effective_and_risk_factor_ignored(self):
        t = ("If we were to conclude that our disclosure controls are not effective, investors could lose confidence. "
             "Based on that evaluation, management concluded that our disclosure controls and procedures were effective at the reasonable assurance level.")
        self.assertEqual(M.controls(t)[0], True)

    def test_controls_unreadable(self):
        self.assertEqual(M.controls("Nothing here."), (None, None))


class Scan(unittest.TestCase):
    R = recent(("8-K", "2026-11-12", "0001-26-82", "a.htm", "5.02,9.01"), ("NT 10-Q", "2026-12-04", "0001-26-95", "b.htm", ""),
               ("10-Q", "2026-12-09", "0001-26-101", "c.htm", ""), ("8-K", "2026-11-17", "0001-26-88", "d.htm", "2.02,9.01"),
               ("8-K", "2025-01-01", "0001-25-1", "e.htm", "4.01"))

    def scan(self, texts, old=None, n=9):
        self.opened = []

        def fetch(u):
            self.opened.append(u)
            return texts.get(u.rsplit("/", 1)[1])
        return M.scan("1045810", self.R, old, fetch, TODAY, {"n": n})

    def test_kinds_and_window(self):
        out = self.scan({"a.htm": CEO, "c.htm": "Management concluded that disclosure controls were not effective."})
        self.assertEqual([(x["kind"], x["high"]) for x in out], [("exec", True), ("late", True), ("controls", True)])   # 財報 2.02 與 120 天前的不算
        self.assertEqual(out[0]["url"], "https://www.sec.gov/Archives/edgar/data/1045810/00012682/a.htm")

    def test_unread_retried_and_read_reused(self):
        first = self.scan({"a.htm": CEO})                       # c.htm 讀不到
        self.assertTrue(first[2]["unread"])
        self.assertFalse(first[2]["high"])
        again = self.scan({"c.htm": "We concluded our disclosure controls were effective."}, old=first)
        self.assertEqual([u.rsplit("/", 1)[1] for u in self.opened], ["c.htm"])   # a.htm 沿用，不重抓
        self.assertFalse(again[2]["high"])
        self.assertNotIn("unread", again[2])

    def test_budget(self):
        out = self.scan({"a.htm": CEO}, n=0)
        self.assertEqual(self.opened, [])
        self.assertTrue(out[0]["unread"])


class Pending(unittest.TestCase):
    F = {"companies": {"nvda": {"major": [{"acc": "0001045810-26-000082", "date": "2026-11-12", "form": "8-K", "kind": "exec", "label": "x", "high": True, "url": "u"},
                                          {"acc": "0001045810-26-000095", "date": "2026-12-04", "form": "NT 10-Q", "kind": "late", "label": "季報延後申報", "high": True, "url": "u"},
                                          {"acc": "0001045810-26-000101", "date": "2026-12-09", "form": "10-Q", "kind": "controls", "label": "c", "high": False, "url": "u"}]}}}

    def test_milestone_src_closes_it(self):
        ms = lambda c: [{"src": "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000095/q3.htm"}]
        self.assertEqual([e["acc"] for _, e in M.pending(self.F, ms, set(), TODAY)], ["0001045810-26-000082"])

    def test_done_list_and_age(self):
        ms = lambda c: []
        self.assertEqual(len(M.pending(self.F, ms, {"0001045810-26-000082"}, TODAY)), 1)
        self.assertEqual(M.pending(self.F, ms, set(), dt.date(2027, 3, 1)), [])

    def test_for_page_only_high(self):
        self.assertEqual([e["form"] for e in M.for_page(self.F, "nvda")], ["8-K", "NT 10-Q"])
        self.assertEqual(M.for_page(self.F, "tsmc"), [])


if __name__ == "__main__":
    unittest.main()
