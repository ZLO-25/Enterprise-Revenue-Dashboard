"""首頁「市場大事」：data/market/news.json 的檢查、存檔與摘要。Claude 維護內容（每日檢查、每週新聞排程），這支程式把關格式。

只收會同時影響多家公司、或整個市場的事（法案、央行利率、關稅、出口管制、戰爭與能源）；單一公司的事寫進那家的 milestones[]，股價漲跌本身不算。
首頁打開時直接讀這個檔，所以更新內容只要 push 這個檔，不必重建網站。

  {"checked": "最後一次搜尋的日期", "items": [
     {"id": "chip-export-act", "d": "事件日", "up": "這一則最後更新日", "t": "標題", "what": "發生什麼（來源有寫的事實）",
      "why": "怎麼影響（本站觀點，頁面會標「觀點」）", "status": "目前進度", "open": true＝還沒有結果,
      "codes": ["可能受影響的公司代號"], "src": [{"n": "來源名稱", "u": "https://…", "k": "w 書面（政府、央行、公司原文）｜m 媒體"}]}]}

規則：最多 5 則；一個書面來源都沒有的，頁面自動標「待確定：只讀到媒體報導」；已有結果（open=false）的，最後更新超過 21 天自動拿掉。
用法（走 daily.py 是因為排程的權限白名單已允許它）：
  python3 tools/daily.py market                印目前有哪幾則（便宜，不開網頁）
  python3 tools/daily.py market save '<JSON>'  存檔。JSON＝{"set": [新增或整則取代（同 id）], "drop": ["不再重要的 id"]}；沒有變動就給 {}，只記「今天看過了」
"""
import datetime as dt
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "market", "news.json")
MAX_ITEMS, KEEP_DAYS, QUIET_DAYS = 5, 21, 14
LIMITS = {"t": 40, "what": 140, "why": 120, "status": 80}
KEYS = {"id", "d", "up", "t", "what", "why", "status", "open", "codes", "src"}
ADVICE = re.compile(r"買進|賣出|加碼|減碼|該買|該賣|進場|出場")


def load(path=None):
    path = path or PATH
    if not os.path.exists(path):
        return {"checked": None, "items": []}
    with open(path, encoding="utf8") as f:
        return json.load(f)


def codes_enabled():
    with open(os.path.join(ROOT, "companies.json"), encoding="utf8") as f:
        return {c["code"] for c in json.load(f)["companies"] if c.get("enabled")}


def _day(v):
    try:
        return dt.date.fromisoformat(v) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v or "") else None
    except (TypeError, ValueError):
        return None


def check(doc, codes):
    """回傳錯誤清單（空的＝通過）。validate.py 與 save 共用。"""
    err, seen = [], set()
    ck = _day(doc.get("checked"))
    if not ck:
        err.append("checked（最後一次搜尋的日期）格式錯誤")
    items = doc.get("items")
    if not isinstance(items, list):
        return err + ["items 要是陣列"]
    if len(items) > MAX_ITEMS:
        err.append(f"有 {len(items)} 則，最多 {MAX_ITEMS} 則：先拿掉最不重要的")
    for x in items:
        i = x.get("id") or "?"
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,40}", i):
            err.append(f"{i}：id 只能用小寫英文、數字、連字號")
        if i in seen:
            err.append(f"{i}：id 重複")
        seen.add(i)
        if set(x) != KEYS:
            err.append(f"{i}：欄位不對（缺 {sorted(KEYS - set(x))}、多 {sorted(set(x) - KEYS)}）")
            continue
        d, up = _day(x["d"]), _day(x["up"])
        if not d or not up or d > up or (ck and up > ck):
            err.append(f"{i}：日期要符合 事件日 d ≤ 更新日 up ≤ 搜尋日 checked")
        for k, n in LIMITS.items():
            if not isinstance(x[k], str) or not x[k].strip() or len(x[k]) > n:
                err.append(f"{i}：{k} 要有內容，而且最多 {n} 字")
            elif ADVICE.search(x[k]):
                err.append(f"{i}：{k} 不可以寫買賣建議")
        if not isinstance(x["open"], bool):
            err.append(f"{i}：open 要是 true 或 false")
        bad = [c for c in x["codes"] if c not in codes]
        if bad:
            err.append(f"{i}：沒有這些公司代號 {bad}")
        if not x["src"]:
            err.append(f"{i}：至少要有一個來源")
        for s in x["src"]:
            if not s.get("n") or not str(s.get("u", "")).startswith("https://") or s.get("k") not in ("w", "m"):
                err.append(f"{i}：來源要有名稱 n、https 網址 u、種類 k（w 書面／m 媒體）")
    return err


def apply(doc, change, today):
    """套用變更，不寫檔。同 id 整則取代；已有結果又超過 KEEP_DAYS 天沒更新的自動拿掉；還沒有結果的在前，再來新的在前。"""
    extra = set(change) - {"set", "drop"}
    if extra:
        raise ValueError(f"只認得 set 和 drop，不認得 {sorted(extra)}")
    by = {x["id"]: x for x in doc.get("items", [])}
    for i in change.get("drop", []):
        if i not in by:
            raise ValueError(f"drop 的 {i} 不存在")
        del by[i]
    for x in change.get("set", []):
        by[x.get("id")] = {**x, "up": x.get("up") or today.isoformat()}
    cut = (today - dt.timedelta(days=KEEP_DAYS)).isoformat()
    items = [x for x in by.values() if x.get("open") or str(x.get("up")) >= cut]
    items.sort(key=lambda x: (bool(x.get("open")), str(x.get("up")), str(x.get("d"))), reverse=True)
    return {**doc, "checked": today.isoformat(), "items": items}


def brief_lines(doc, today):
    """每日摘要 ⑬ 與 `daily.py market` 用：一則一行。"""
    out = [f"上次搜尋 {doc.get('checked') or '無紀錄'}，目前 {len(doc.get('items', []))} 則（最多 {MAX_ITEMS}）："]
    for x in doc.get("items", []):
        age = (today - dt.date.fromisoformat(x["up"])).days
        out.append(f"{x['id']}｜{x['d']}｜{x['t']}｜進度：{x['status']}" + (f"｜還沒有結果，{age} 天沒更新 → 今天查一下" if x["open"] and age >= QUIET_DAYS else ""))
    return out


def main(today, a):
    doc = load()
    if not a:
        return print("\n  ".join(brief_lines(doc, today)))
    if a[0] != "save" or len(a) != 2:
        raise SystemExit(__doc__)
    try:
        new = apply(doc, json.loads(a[1]), today)
    except ValueError as e:   # json.JSONDecodeError 也是 ValueError
        raise SystemExit(f"沒有存檔：{e}")
    err = check(new, codes_enabled())
    if err:
        raise SystemExit("沒有存檔：\n  " + "\n  ".join(err))
    with open(PATH, "w", encoding="utf8") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("已存檔。" + "\n  ".join(brief_lines(new, today)))
