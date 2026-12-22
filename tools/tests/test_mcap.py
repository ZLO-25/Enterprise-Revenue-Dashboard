"""市值排名：資產頁解析（來源網站 2026-12 改版把名次放進代號欄）、讀不到時沿用最近一次有資料的榜。"""
import json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mcap_fetch as M


def row(rank, name, code, cap, new=True):
    inner = f'<span class="rank">{rank}</span>{code}' if new else code
    return (f'<tr> <td class="rank-td td-right" data-sort="{rank}"> {rank}</td> <td class="name-td"> <div class="name-div"> <a href="/x/">'
            f'<div class="company-name">{name}</div> <div class="company-code">{inner}</div> </a></div></td>'
            f' <td class="td-right" data-sort="{cap}">$</td> <td class="td-right" data-sort="360480"></td></tr>')


def page(new=True, code=lambda i: f"C{i}"):
    rows = [row(1, "Gold", "GOLD", 25063885114800, new)] + [row(i, f"Co {i}", code(i), int(5e12) - i * 10**10, new) for i in range(2, 60)]
    return "<table>" + "".join(rows) + "</table>"


class CmcAssets(unittest.TestCase):
    def test_new_layout_symbol_is_not_rank(self):
        rows = M.cmc_assets(page())
        self.assertEqual((rows[0]["name"], rows[0]["symbol"], rows[0]["cap"]), ("Gold", "GOLD", 25063885114800.0))
        self.assertEqual(rows[1]["symbol"], "C2")

    def test_old_layout_still_works(self):
        self.assertEqual(M.cmc_assets(page(new=False))[0]["symbol"], "GOLD")

    def test_numeric_ticker_with_suffix_ok(self):
        self.assertEqual(M.cmc_assets(page(code=lambda i: f"{2000 + i}.SR"))[1]["symbol"], "2002.SR")

    def test_symbols_unreadable_raises(self):
        with self.assertRaises(RuntimeError):
            M.cmc_assets(page(code=lambda i: ""))


class LastAssets(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.old = (M.DIR, M.LATEST)
        M.DIR, M.LATEST = self.t.name, os.path.join(self.t.name, "latest.json")
        os.makedirs(os.path.join(self.t.name, "history"))

    def tearDown(self):
        M.DIR, M.LATEST = self.old
        self.t.cleanup()

    def write(self, p, run, rows, asof=None):
        with open(os.path.join(self.t.name, p), "w", encoding="utf8") as f:
            json.dump({"runDate": run, "assetsAsOf": asof, "lists": {"assets": rows}}, f)

    def test_skips_empty_and_uses_history(self):
        self.write("latest.json", "2026-12-19", [])
        self.write("history/2026-12-12.json", "2026-12-12", [])
        self.write("history/2026-12-05.json", "2026-12-05", [{"name": "Gold"}])
        self.assertEqual(M.last_assets(), ([{"name": "Gold"}], "2026-12-05"))

    def test_keeps_original_date_when_reused_again(self):
        self.write("latest.json", "2026-12-19", [{"name": "Gold"}], asof="2026-12-05")
        self.assertEqual(M.last_assets()[1], "2026-12-05")

    def test_nothing(self):
        self.assertEqual(M.last_assets(), ([], None))


if __name__ == "__main__":
    unittest.main()
