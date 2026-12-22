"""SEC 新申報清單（GitHub Actions 每天跑，不經過 Claude）。

讀 companies.json 每家有 `cik` 的公司（`enabled:true`，或還沒上架但 `ipoWatch:true` 的公司），從 data.sec.gov/submissions 取最近的 8-K（含 Item 2.02＝財報新聞稿）與 10-Q／10-K，
寫入 data/sec-feed.json。每日排程用它判斷「公司是不是已經公布財報」，不必開網頁搜尋。
同一趟也看「重大申報」（換執行長／財務長、換會計師、財報不可依賴、延後申報、內控無效）→ major[]，規則在 tools/major.py。
用法：python3 tools/sec_feed.py        （--check 只印結果、不寫檔）
"""
import datetime, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import major  # noqa: E402
UA = "Enterprise-Revenue-Dashboard research contact@example.com"  # SEC 要求 User-Agent 含聯絡方式；探測時用這個格式讀得到


def get(url):
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
                return json.load(r)
        except Exception as e:  # noqa
            print("  重試", url, e)
            time.sleep(3 * (i + 1))
    return None


def fetch_text(url):
    """申報原文 → 純文字。讀不到回傳 None（那一筆標 unread，下次再試）。"""
    from sec_inbox import html_text
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
            t = html_text(r.read())
        time.sleep(0.2)
        return t
    except Exception as e:  # noqa
        print("  讀不到原文", url, type(e).__name__)
        return None


def main():
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()
    prev = (major.load("data", "sec-feed.json", default={}) or {}).get("companies") or {}
    cap = int(os.environ.get("MAJOR_MAX_DOCS") or major.MAX_DOCS)   # 一次最多讀幾份原文
    budget = {"n": cap}
    cfg = json.load(open(os.path.join(ROOT, "companies.json"), encoding="utf8"))
    out = {"fetched": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "source": "SEC EDGAR submissions API", "companies": {}}
    bad = 0
    for c in cfg["companies"]:
        watch = not c.get("enabled") and c.get("ipoWatch")
        if not c.get("cik") or not (c.get("enabled") or watch):
            continue
        d = get(f"https://data.sec.gov/submissions/CIK{c['cik']}.json")
        if not d:
            print(c["code"], "讀取失敗"); bad += 1
            if c["code"] in prev:   # 這次讀不到就沿用上次的清單（結束碼仍是失敗，會重試、會亮燈）
                out["companies"][c["code"]] = prev[c["code"]]
            continue
        r = d["filings"]["recent"]
        e = {"earnings8k": [], "periodic": []}
        if watch:  # 上市觀察：S-1／S-1/A／424B4（424B4＝最終公開說明書＝已定價上市）
            e["ipoWatch"] = True
            e["ipo"] = [{"date": r["filingDate"][i], "form": f, "acc": r["accessionNumber"][i], "doc": r["primaryDocument"][i]}
                        for i, f in enumerate(r["form"]) if f in ("S-1", "S-1/A", "424B4", "424B1", "EFFECT")][:6]
        for i, form in enumerate(r["form"]):
            items = r["items"][i] or ""
            acc = r["accessionNumber"][i]
            row = {"date": r["filingDate"][i], "acc": acc, "doc": r["primaryDocument"][i]}
            if form == "8-K" and "2.02" in items and len(e["earnings8k"]) < 3:
                e["earnings8k"].append(row)
            elif form in ("10-Q", "10-K") and len(e["periodic"]) < 3:
                e["periodic"].append(dict(row, form=form, period=r["reportDate"][i]))
            if len(e["earnings8k"]) >= 3 and len(e["periodic"]) >= 3 and not watch:
                break
        if c.get("enabled"):
            e["major"] = major.scan(c["cik"], r, (prev.get(c["code"]) or {}).get("major"), fetch_text, today, budget)
            for x in e["major"]:
                if x.get("high") or "--check" in sys.argv:
                    print("  重大申報" if x.get("high") else "  不顯示", x["date"], x["form"], x["kind"], major.title(x) if x.get("high") else ("沒讀到" if x.get("unread") else x.get("ok", "")),
                          x["url"], x.get("quote") or "")
        out["companies"][c["code"]] = e
        print(c["code"], "8-K 2.02:", [x["date"] for x in e["earnings8k"]], "10-Q/K:", [x["date"] for x in e["periodic"]])
        time.sleep(0.3)
    left = sum(1 for e in out["companies"].values() for x in e.get("major") or [] if x.get("unread"))
    if left:
        print(f"還有 {left} 份原文這次沒讀（這次上限 {cap} 份），下次再讀")
    if "--check" not in sys.argv:
        with open(os.path.join(ROOT, "data", "sec-feed.json"), "w", encoding="utf8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1); f.write("\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
