"""日期待辦（data/watchlist.json）與合併版瘦身（build.share_out）的檢查：待辦的日期寫錯，排程就永遠不會看到它。"""
import datetime, json, os, re, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(HERE, ".."))
import build


class Watchlist(unittest.TestCase):
    def test_items_are_complete(self):
        with open(os.path.join(ROOT, "data", "watchlist.json"), encoding="utf8") as f:
            items = json.load(f)["items"]
        self.assertEqual(len({w["id"] for w in items}), len(items), "id 重複")
        for w in items:
            a = datetime.date.fromisoformat(w["from"])
            if w.get("until"):
                self.assertLessEqual(a, datetime.date.fromisoformat(w["until"]), w["id"])
            for k in ("what", "how"):
                self.assertTrue(w[k].strip(), w["id"])
            for path in re.findall(r"docs/[A-Za-z_/]+\.md", w["how"]):   # 做法裡提到的文件要真的存在，排程才讀得到
                self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"{w['id']} 提到不存在的 {path}")


class ShareOut(unittest.TestCase):
    def test_shared_text_is_stored_once_and_restores_exactly(self):
        big, css = "const A = 1;\n" * 9, ".x { color: red; }"
        src = [{"html": f"<style>{css}</style>{i}", "code": f"{big}run({i});"} for i in range(3)]
        out = build.share_out([dict(v) for v in src], [big, css])
        for v, o in zip(out, src):
            self.assertNotIn(big, v["code"])
            for k in ("html", "code"):
                back = re.sub(r"/\*@@S(\d+)@@\*/", lambda m: [big, css][int(m.group(1))], v[k])
                self.assertEqual(back, o[k])


if __name__ == "__main__":
    unittest.main()
