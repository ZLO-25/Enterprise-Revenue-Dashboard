"""重大申報監看：財報以外、會動搖投資理由的 SEC 公告（GitHub Actions 跑，不經過 Claude、不花 token）。

為什麼有這支：原本的 SEC 監看只看「財報新聞稿（8-K 2.02）」與「季報、年報」。輝達 2026-11-12 換執行長（8-K 5.02）
因此晚了 8 天才上站，季報裡「內部控制無效」的結論也沒人看到。這支補上這一塊。

  看哪些（label 是頁面上的說法）：
    8-K 5.02   高階主管異動   ← 只有提到執行長／財務長的離任、任命或復職才算重要（一般董事改選、薪酬不算）
    8-K 4.01   更換會計師
    8-K 4.02   先前的財報不可再依賴
    8-K 1.03   破產或接管      8-K 3.01  不符上市規定或下市通知
    NT 10-Q／NT 10-K  季報、年報延後申報
    10-Q／10-K 內文   公司自己說「揭露控制無效」（Item 4／9A）
  限制：只有向 SEC 交 8-K 的公司看得到。台股、韓股、ASML（交 6-K）不在內，頁面與文件都這樣寫。

  資料流：sec_feed.py 呼叫 scan() → data/sec-feed.json 的 companies[代號].major[]
           ├─ 首頁「今天該看什麼」、個股頁「重大申報」（assets/major.js 直接讀，不必重建網站）
           └─ 每日摘要 ⑫（daily_brief.py）：還沒寫進 milestones 的列出來，Claude 讀原文後補上
  「處理完」的定義：該公司 milestones 有一筆的 src 含這份申報的編號，或 calendar.json 的 majorDone 有它
  （python3 tools/daily.py major-done <申報編號> --note "為什麼不用寫"）。
"""
import datetime as dt
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOW_DAYS = 120      # 只留最近這麼多天的申報
MAX_DOCS = 14          # 一次執行最多新開幾份原文（其餘下次再看；開過的結果會沿用，不重抓）
ITEMS = {"4.02": ("nonreliance", "先前的財報不可再依賴"), "4.01": ("auditor", "更換會計師"), "1.03": ("bankruptcy", "破產或接管"),
         "3.01": ("listing", "不符上市規定或下市通知"), "5.02": ("exec", "高階主管或董事異動")}

ROLE = r"(chief executive officer|chief financial officer|\bCEO\b|\bCFO\b|principal financial officer|principal executive officer)"
LEAVE = r"(resign\w*|retire\w*|step(?:s|ped|ping)? down|depart\w*|terminat\w*|separat\w*|cease[sd]? to (?:be|serve)|removed)"
STAY = r"\b(?:remain\w*|continu\w*)\b.{0,60}?" + ROLE
JOIN = r"(?:(?:re)?appoint\w*|reinstat\w*|named?|names|elect\w*|promot\w*|succeed\w*|assum\w*)"


def acc_key(acc):
    return (acc or "").replace("-", "")


def doc_url(cik, acc, doc):
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_key(acc)}/{doc}"


def sentences(text):
    t = re.sub(r"\s+", " ", text or "")
    # 縮寫的句點不斷句（Mr. / Inc. / No. / 單一大寫字母）
    return [s.strip() for s in re.split(r"(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\bMrs)(?<!\bInc)(?<!\bCorp)(?<!\bNo)(?<!\b[A-Z])\.\s+(?=[A-Z“\"(])", t) if s.strip()]


def item_text(text, item):
    """8-K 裡某個 Item 的內文（到下一個 Item 或簽名為止）；找不到標題就回傳全文。內文裡也會提到「Item 5.02」這幾個字，所以取最長的那一段。"""
    t = re.sub(r"\s+", " ", text or "")
    bodies = []
    for m in re.finditer(r"item\s*" + re.escape(item) + r"\b", t, re.I):
        body = t[m.end():]
        end = re.search(r"item\s*\d\.\d\d\b|signatures?\s+pursuant", body, re.I)
        bodies.append(body[:end.start()] if end else body)
    return max(bodies, key=len) if bodies else t


def exec_change(text):
    """5.02 內文有沒有執行長／財務長的離任或任命。回傳 (who, 那一句) 或 None。"""
    for full in sentences(item_text(text, "5.02")):
        # 「卸任總裁，但繼續擔任執行長」不是換執行長：先拿掉「繼續擔任…」那一段再判斷
        s = re.sub(STAY, " ", full, flags=re.I)
        roles = [m.group(1).lower() for m in re.finditer(ROLE, s, re.I)]
        if not roles:
            continue
        leave = re.search(LEAVE, s, re.I) and not re.search(r"\b(upon|if|in the event of|following any)\b[^.]{0,40}" + LEAVE, s, re.I)
        join = re.search(JOIN + r".{0,160}?\b(?:as|to|become|role of|position of)\b.{0,80}?" + ROLE, s, re.I)
        if leave or join:
            who = [w for w, k in (("執行長", ("chief executive", "ceo", "principal executive")), ("財務長", ("chief financial", "cfo", "principal financial")))
                   if any(any(x in r for x in k) for r in roles)]
            return "、".join(who), full[:400]
    return None


def controls(text):
    """10-Q／10-K 的「揭露控制與程序」結論：(True 有效／False 無效／None 讀不到, 那一句)。只看公司自己「concluded」的句子，不看風險因素的假設語氣。"""
    good = None
    for s in sentences(text):
        if not re.search(r"disclosure controls", s, re.I) or not re.search(r"conclu", s, re.I):
            continue
        if re.search(r"\b(if|could|may|might)\b[^.]{0,80}conclu", s, re.I):
            continue
        if re.search(r"(were|are|was|is)\s+not\s+(?:\w+\s+){0,2}effective|ineffective", s, re.I):
            return False, s[:400]
        if re.search(r"effective", s, re.I) and good is None:
            good = s[:400]
    return (True, good) if good else (None, None)


def candidates(recent, today):
    """submissions 的 filings.recent → 時間窗內要看的申報（還沒讀原文）。"""
    cut = (today - dt.timedelta(days=WINDOW_DAYS)).isoformat()
    out = []
    for i, form in enumerate(recent["form"]):
        date = recent["filingDate"][i]
        if date < cut:
            continue
        row = {"date": date, "form": form, "acc": recent["accessionNumber"][i], "doc": recent["primaryDocument"][i]}
        items = [x.strip() for x in (recent["items"][i] or "").split(",")]
        if form in ("8-K", "8-K/A"):
            for it, (kind, label) in ITEMS.items():
                if it in items:
                    out.append(dict(row, item=it, kind=kind, label=label))
        elif form in ("NT 10-Q", "NT 10-K"):
            out.append(dict(row, kind="late", label=("季報" if form == "NT 10-Q" else "年報") + "延後申報"))
        elif form in ("10-Q", "10-K"):
            out.append(dict(row, kind="controls", label="公司說內部控制（揭露控制）無效"))
    return out


def judge(c, text):
    """讀過原文後的結果：high＝要放首頁；note＝給人看的一句補充；quote＝原文那一句（英文，方便查證）。"""
    if c["kind"] == "exec":
        if c["form"].endswith("/A"):      # 更正版（多半補充薪酬）：原始那一份已經看過，不再當成新事件
            return {"high": False}
        r = exec_change(text)
        # 沒判成換執行長／財務長的，也留 5.02 開頭一小段：判錯時看清單就抓得到（頁面不顯示）
        return {"high": bool(r), "who": r[0] if r else None, "quote": r[1] if r else item_text(text, "5.02").strip()[:300]}
    if c["kind"] == "controls":
        ok, q = controls(text)
        return {"high": ok is False, "ok": ok, "quote": q if ok is False else None}
    return {"high": True}


def scan(cik, recent, old, fetch_text, today, budget):
    """回傳 major[]。old：上次的 major[]（同一份申報沿用結果，不重抓）；fetch_text(url)→文字或 None；budget：{'n': 還能開幾份原文}。
    controls 讀過而且沒問題的也留一筆 high:false（下次才知道不必重抓），頁面不顯示。"""
    done = {(x["acc"], x["kind"]): x for x in old or [] if not x.get("unread")}
    out = []
    for c in candidates(recent, today):
        prev = done.get((c["acc"], c["kind"]))
        if prev:
            out.append(prev)
            continue
        e = dict(c, url=doc_url(cik, c["acc"], c["doc"]))
        if c["kind"] in ("exec", "controls"):
            text = None
            if budget["n"] > 0:
                budget["n"] -= 1
                text = fetch_text(e["url"])
            if not text:
                out.append(dict(e, high=False, unread=True))   # 這次沒讀到：不猜，下次再試
                continue
            e.update(judge(c, text))
        else:
            e["high"] = True
        out.append({k: v for k, v in e.items() if v is not None})
    return out


# ---------- 給每日摘要、網站用 ----------

def title(e):
    return e["label"] if not e.get("who") else f"{e['who']}異動"


def pending(feed, milestones_of, done, today, days=45):
    """還沒處理的重要申報：[(代號, 申報)]，新的在前。milestones_of(代號) → milestones[]。"""
    cut = (today - dt.timedelta(days=days)).isoformat()
    out = []
    for code, f in (feed.get("companies") or {}).items():
        todo = [e for e in f.get("major") or [] if e.get("high") and e["date"] >= cut and e["acc"] not in done]
        if not todo:
            continue
        src = " ".join((m.get("src") or "") + " " + (m.get("note") or "") for m in milestones_of(code))
        out += [(code, e) for e in todo if acc_key(e["acc"]) not in src]
    return sorted(out, key=lambda x: x[1]["date"], reverse=True)


def for_page(feed, code):
    """個股頁建置時的備援（頁面打開後會另外讀最新的 sec-feed.json）。"""
    keep = ("date", "form", "kind", "label", "who", "url", "acc", "quote")
    return [{k: e[k] for k in keep if e.get(k)} for e in ((feed.get("companies") or {}).get(code) or {}).get("major") or [] if e.get("high")]


def load(*p, default=None):
    path = os.path.join(ROOT, *p)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf8") as f:
        return json.load(f)


def brief_lines(today):
    """每日摘要 ⑫ 的內容（只讀檔）。"""
    feed = load("data", "sec-feed.json", default={}) or {}
    done = set((load("data", "calendar.json", default={}) or {}).get("majorDone") or {})
    ms = lambda code: (load("data", code + ".json", default={}) or {}).get("milestones") or []
    return [f"{code} {e['date']} {e['form']}：{title(e)}　{e['url']}　編號 {e['acc']}" for code, e in pending(feed, ms, done, today)]
