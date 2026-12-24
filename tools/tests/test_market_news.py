"""首頁「市場大事」（tools/market_news.py）與系統健康那一列。"""
import copy, datetime as dt, io, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import market_news as M
import status as S

T = dt.date(2026, 12, 24)
CODES = {"asml", "nvda"}


def item(i="act", **k):
    return {**{"id": i, "d": "2026-12-21", "up": "2026-12-24", "t": "標題", "what": "事實", "why": "影響", "status": "等簽署", "open": True,
               "codes": ["asml"], "src": [{"n": "原文", "u": "https://x.gov/", "k": "w"}]}, **k}


def doc(*xs):
    return {"checked": "2026-12-24", "items": list(xs)}


class Check(unittest.TestCase):
    def test_real_file_passes(self):
        self.assertEqual(M.check(M.load(), M.codes_enabled()), [])

    def test_good(self):
        self.assertEqual(M.check(doc(item()), CODES), [])

    def test_bad_items_are_caught(self):
        for bad in (item(codes=["zzz"]), item(src=[]), item(src=[{"n": "a", "u": "http://x", "k": "w"}]), item(src=[{"n": "a", "u": "https://x", "k": "z"}]),
                    item(d="2026-12-25"), item(up="2026-12-25"), item(d="12/21"), item(t="長" * 41), item(what=" "), item(why="建議加碼"), item(open="yes"), item(i="Bad Id"),
                    item(extra=1)):
            self.assertTrue(M.check(doc(bad), CODES), bad)
        miss = item(); del miss["status"]
        self.assertTrue(M.check(doc(miss), CODES))
        self.assertTrue(M.check(doc(item(), item()), CODES))                         # id 重複
        self.assertTrue(M.check(doc(*[item(f"act-{n}") for n in range(6)]), CODES))   # 超過 5 則
        self.assertTrue(M.check({"checked": None, "items": []}, CODES))


class Apply(unittest.TestCase):
    def test_empty_change_only_marks_checked(self):
        old = doc(item(up="2026-12-23")); old["checked"] = "2026-12-23"
        new = M.apply(copy.deepcopy(old), {}, T)
        self.assertEqual(new["checked"], "2026-12-24")
        self.assertEqual(new["items"], old["items"])

    def test_replace_drop_and_default_up(self):
        x = item(status="已簽署"); del x["up"]
        new = M.apply(doc(item(up="2026-12-20"), item("old")), {"set": [x], "drop": ["old"]}, T)
        self.assertEqual([(i["id"], i["status"], i["up"]) for i in new["items"]], [("act", "已簽署", "2026-12-24")])

    def test_closed_items_expire_open_ones_stay(self):
        new = M.apply(doc(item("done", open=False, up="2026-12-02"), item("edge", open=False, up="2026-12-03"), item("wait", up="2026-10-01")), {}, T)
        self.assertEqual([i["id"] for i in new["items"]], ["wait", "edge"])

    def test_typos_refused(self):
        with self.assertRaises(ValueError):
            M.apply(doc(), {"add": []}, T)
        with self.assertRaises(ValueError):
            M.apply(doc(), {"drop": ["nope"]}, T)

    def test_invalid_save_does_not_touch_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "news.json")
            open(p, "w").write('{"checked": "2026-12-20", "items": []}')
            with mock.patch.object(M, "PATH", p), redirect_stdout(io.StringIO()):
                for bad in ('{"set": [{"id": "a"}]}', "{壞掉"):
                    with self.assertRaises(SystemExit):
                        M.main(T, ["save", bad])
                self.assertEqual(M.load()["checked"], "2026-12-20")
                M.main(T, ["save", "{}"])
                self.assertEqual(M.load()["checked"], "2026-12-24")

    def test_brief_flags_stale_open_item(self):
        lines = M.brief_lines(doc(item(up="2026-12-01"), item("b")), T)
        self.assertIn("今天查一下", lines[1])
        self.assertNotIn("今天查一下", lines[2])


class Health(unittest.TestCase):
    def test_lights(self):
        for d, light in (("2026-12-20", "green"), ("2026-12-19", "yellow"), ("2026-12-15", "yellow"), ("2026-12-14", "red")):
            self.assertEqual(S.market_news_row({"checked": d, "items": []}, T)["light"], light, d)
        self.assertEqual(S.market_news_row(None, T)["light"], "yellow")


if __name__ == "__main__":
    unittest.main()
