"""股價試算（assets/whatif.js）和 tools/daily_calc.py 用同一份案例：這裡確認案例＝daily_calc 現在的公式，whatif.test.js 確認前端也算出一樣的數字。"""
import json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import daily_calc as DC

PATH = os.path.join(HERE, "whatif_cases.json")


def compute(T, price, eps=None):
    Q = [dict(q, eps=e) for q, e in zip(T["quarters"], eps)] if eps else T["quarters"]
    return DC.latest(Q, Q, [["2026-01-05", price]], valuation={"stats": {"med5": T["med5"]}, "currency": "USD"}, thesis=T["thesis"])


class SharedCases(unittest.TestCase):
    def setUp(self):
        with open(PATH, encoding="utf8") as f:
            self.T = json.load(f)

    def test_cases_match_daily_calc(self):
        for p, want in self.T["prices"].items():
            L = compute(self.T, float(p))
            self.assertEqual({k: L[k] for k in want}, want, p)

    def test_loss(self):
        L = compute(self.T, self.T["base"], self.T["lossEps"])
        self.assertEqual({k: L[k] for k in self.T["loss"]}, self.T["loss"])

    def test_inputs_for_page(self):
        self.assertEqual(compute(self.T, 40.0)["inp"], {"sh": 10.0, "rev": 425.0, "debt": 50.0, "cash": 150.0, "fcf": 89.0})


if __name__ == "__main__":
    if "--write" in sys.argv:
        with open(PATH, encoding="utf8") as f:
            T = json.load(f)
        T["prices"] = {p: {k: compute(T, float(p))[k] for k in w} for p, w in T["prices"].items()}
        T["loss"] = {k: compute(T, T["base"], T["lossEps"])[k] for k in T["loss"]}
        with open(PATH, "w", encoding="utf8") as f:
            json.dump(T, f, ensure_ascii=False, indent=1); f.write("\n")
        print("已重產", PATH)
    else:
        unittest.main()
