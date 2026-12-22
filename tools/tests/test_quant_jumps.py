"""回測股價檔：單日差 2.5 倍以上幾乎一定是分割沒還原好，不是真的漲跌（2026-12-22 掃過全部標的，真的漲跌最大約 2.1 倍）。
出現時：用 quant-prices 的 probe 對照另一個上市地點，查清楚後寫進 quant/config/price-fixes.json。
放在 tools/tests（CI 跑），不放 quant/tests：那邊會在 quant-prices 下載前先跑，舊資料有錯時會擋住修正。"""
import json, unittest
from pathlib import Path

PRICES = Path(__file__).resolve().parents[2] / "quant" / "data" / "prices"
LIMIT = 2.5


def big_jumps(dates, close, limit=LIMIT):
    return [(dates[i], round(close[i] / close[i - 1], 2)) for i in range(1, len(close)) if max(close[i] / close[i - 1], close[i - 1] / close[i]) >= limit]


class DataJumps(unittest.TestCase):
    def test_detects_split_like_jump(self):
        self.assertEqual(big_jumps(["1999-12-31", "2000-01-03"], [13.62, 42.44]), [("2000-01-03", 3.12)])
        self.assertEqual(big_jumps(["a", "b"], [100, 48]), [])

    def test_all_price_files(self):
        bad = {}
        for f in sorted(PRICES.glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            j = big_jumps(d["dates"], d["close"])
            if j:
                bad[f.name] = j
        self.assertEqual(bad, {}, "股價有像分割沒還原的跳動")


if __name__ == "__main__":
    unittest.main()
