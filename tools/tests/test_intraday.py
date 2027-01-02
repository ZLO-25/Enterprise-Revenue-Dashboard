"""盤中 K（tools/intraday_update.py）：檢查、合併、加密存檔、碰價通知。全部用合成資料與臨時資料夾，不碰網路與 data/。"""
import base64, contextlib, datetime as dt, io, json, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import alerts as A
import intraday_update as I

PW = "fixture-only-pass-2026"
UTC = dt.timezone.utc


def ts(s):
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())


def bars(start, n, step=1800, px=100.0, f=lambda i: 0.0):
    out = []
    for i in range(n):
        c = px + f(i)
        out.append([ts(start) + i * step, c, c + 1, c - 1, c, 10])
    return out


class Clean(unittest.TestCase):
    def test_rejects_bad_rows(self):
        t = ts("2026-12-21T15:00:00")
        good = [t, 10, 12, 9, 11, 5]
        rows = [good, [t + 1800, 10, 9, 8, 11, 5], [t + 61, 10, 12, 9, 11, 5], [t + 3600, float("nan")] + [1] * 4, [t + 9e6, 10, 12, 9, 11, 5]]
        out, bad = I.clean(rows, 1800, t + 7200)
        self.assertEqual([b[0] for b in out], [t])
        self.assertEqual(bad, 3)   # 高低顛倒、時間不在格子上、未來；空值不算錯

    def test_zero_volume_is_unknown(self):
        t = ts("2026-12-21T15:00:00")
        self.assertIsNone(I.clean([[t, 10, 12, 9, 11, 0]], 1800, t)[0][0][5])


class Merge(unittest.TestCase):
    def test_trade_date_rolls_at_1700_chicago(self):
        self.assertEqual(I.trade_date(ts("2026-12-21T22:30:00")), "2026-12-21")
        self.assertEqual(I.trade_date(ts("2026-12-21T23:00:00")), "2026-12-22")   # 冬令 17:00 CT
        self.assertEqual(I.trade_date(ts("2026-07-06T22:00:00")), "2026-07-07")   # 夏令

    def test_first_run_uses_hourly_for_older_days(self):
        b30 = bars("2026-12-21T15:00:00", 30)                       # 12/21 只有半天
        b60 = bars("2026-12-17T23:00:00", 110, 3600)
        m = I.merge(None, b30, b60)
        self.assertEqual(m["days"][-1][0], "2026-12-21")            # 不完整的第一天改用 60 分 K
        self.assertTrue(all(I.trade_date(b[0]) > "2026-12-21" for b in m["b30"]))

    def test_new_wins_old_kept(self):
        old = {"b30": bars("2026-12-21T15:00:00", 4), "days": [["2026-12-18", 1, 2, 0.5, 1, 1]]}
        new = bars("2026-12-21T16:30:00", 3, px=200)
        m = I.merge(old, new)
        self.assertEqual(len(m["b30"]), 6)
        self.assertEqual(m["b30"][3][4], 200)
        self.assertEqual(m["b30"][0], old["b30"][0])
        self.assertEqual(m["days"], old["days"])

    def test_refetch_does_not_reopen_closed_days(self):
        old = {"b30": bars("2026-12-22T15:00:00", 2), "days": [["2026-12-21", 1, 2, 0.5, 1, 1]]}
        m = I.merge(old, bars("2026-12-21T15:00:00", 4) + bars("2026-12-22T15:00:00", 3))
        self.assertEqual({I.trade_date(b[0]) for b in m["b30"]}, {"2026-12-22"})

    def test_trim_turns_old_bars_into_days(self):
        old = {"b30": bars("2025-06-02T15:00:00", 4), "days": []}
        m = I.merge(old, bars("2026-12-21T15:00:00", 2))
        self.assertEqual([d[0] for d in m["days"]], ["2025-06-02"])
        self.assertEqual(len(m["b30"]), 2)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.paths = A.Paths(self.tmp)
        os.makedirs(self.paths.fut)
        A.write_json(os.path.join(self.paths.fut, "key.json"), {"salt": base64.b64encode(b"fixture-salt-0123").decode(), "iter": 1000})
        self.out = os.path.join(self.tmp, "o")
        self.now = ts("2026-12-22T16:12:00")
        self.key = A.derive_key(PW, self.paths)
        self.calls = []

    def fetch(self, sym, interval, period):
        self.calls.append((interval, period))
        step = 1800 if interval == "30m" else 3600
        start = "2026-12-13T23:00:00" if interval == "30m" else "2026-12-06T23:00:00"
        rows = []
        for b in bars(start, 2000, step, 1000, lambda i: (i % 7)):
            if b[0] > self.now or not self.open(b[0]):
                continue
            rows.append(b)
        return rows

    @staticmethod
    def open(t):
        x = dt.datetime.fromtimestamp(t, I.FU.CT)
        return x.hour != 16 and x.weekday() != 5 and not (x.weekday() == 6 and x.hour < 17) and not (x.weekday() == 4 and x.hour > 16)

    def run_it(self, env=None, **kw):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = I.run(self.out, {"FUTURES_PASSWORD": PW} if env is None else env, kw.pop("now", self.now), kw.pop("fetch", self.fetch), self.paths, **kw)
        self.log = buf.getvalue()
        return rc

    def load(self, code="mym"):
        return A.dec(A.jload(os.path.join(self.out, code + ".enc.json")), self.key)

    def raw(self):
        with open(os.path.join(self.out, "mym.enc.json"), encoding="utf8") as f:
            return f.read()

    def test_no_password_writes_nothing(self):
        self.assertEqual(self.run_it({}), 1)
        self.assertFalse(os.path.exists(self.out))

    def test_first_then_incremental(self):
        self.assertEqual(self.run_it(), 0)
        self.assertEqual(self.calls[:2], [("30m", "60d"), ("60m", "730d")])
        a = self.load()
        self.assertEqual(a["dp"], 0)
        raw = self.raw()
        self.assertEqual(set(json.loads(raw)), {"code", "lastBar", "fetchedAt", "v", "iv", "ct"})   # 外層不可有價格
        self.calls.clear()
        self.assertEqual(self.run_it(), 0)
        self.assertEqual(self.calls, [("30m", "1mo")] * 2)
        self.assertEqual(self.raw(), raw)   # 沒有新 K 棒：不重寫

    def test_long_gap_refetches_60_days(self):
        self.run_it()
        self.calls.clear()
        self.now += 5 * 86400
        self.run_it(now=self.now)
        self.assertEqual(self.calls[0], ("30m", "60d"))

    def test_empty_fetch_is_failure_and_keeps_old(self):
        self.run_it()
        raw = self.raw()
        self.assertEqual(self.run_it(fetch=lambda *a: []), 1)
        self.assertEqual(self.raw(), raw)

    def test_wrong_password_does_not_overwrite(self):
        self.run_it()
        raw = self.raw()
        self.assertEqual(self.run_it({"FUTURES_PASSWORD": "another-pass-2026"}), 1)
        self.assertEqual(self.raw(), raw)

    def test_log_has_no_symbols(self):
        self.run_it()
        self.run_it(fetch=lambda *a: [])
        for x in ("MYM", "MNQ", "mym", "mnq", "1000", "1,000"):
            self.assertNotIn(x, self.log)

    @unittest.skipUnless(shutil.which("node"), "需要 node")
    def test_touch_notifies_once(self):
        def fetch(sym, interval, period):
            rows = self.fetch(sym, interval, period)
            if interval == "30m":
                for r in rows:
                    if I.trade_date(r[0]) == "2026-12-22":
                        r[1:5] = [x - 10 for x in r[1:5]]      # 今天整天在昨高下面
                rows[-1][2] += 50                              # 最新一根才往上穿過昨高
            return rows
        got = []
        send = lambda plan, env, state: got.append(plan) or {"ntfy": True}
        env = {"FUTURES_PASSWORD": PW, "NTFY_TOPIC": "x"}
        self.assertEqual(self.run_it(env, fetch=fetch, send=send), 0)
        self.assertEqual(len(got), 1)
        self.assertIn("往上碰到昨高", got[0]["ntfy"][1])
        self.assertNotRegex(got[0]["ntfy"][1], r"\d{3}")       # ntfy 不寫價格
        self.assertIn("1,007", got[0]["Telegram"])
        self.assertNotIn("Gmail", got[0])
        self.run_it(env, fetch=fetch, send=send)
        self.assertEqual(len(got), 1)                          # 同一天同一價位不重發


class Notify(unittest.TestCase):
    S = I.SYMBOLS[0]

    def ev(self, t, p=100):
        return [(self.S, {"date": "2026-12-22", "events": [{"t": t, "n": "昨高", "p": p, "dir": "up", "with": []}]})]

    def go(self, *a, **k):
        with contextlib.redirect_stdout(io.StringIO()):
            return I.notify(*a, **k)

    def test_old_touch_is_silent(self):
        now = ts("2026-12-22T20:00:00")
        self.assertEqual(self.go(self.ev(now - 3 * 3600), {}, {"NTFY_TOPIC": "x"}, now, lambda *a: self.fail("不該發")), 0)

    def test_failure_retries_next_time(self):
        now, st = ts("2026-12-22T20:00:00"), {}
        self.assertEqual(self.go(self.ev(now), st, {"NTFY_TOPIC": "x"}, now, lambda *a: {"ntfy": False}), 0)
        self.assertEqual(self.go(self.ev(now), st, {"NTFY_TOPIC": "x"}, now, lambda *a: {"ntfy": True}), 1)

    def test_gmail_only_without_push(self):
        now, got = ts("2026-12-22T20:00:00"), []
        env = {"GMAIL_USER": "a", "GMAIL_APP_PASSWORD": "b"}
        self.go(self.ev(now), {}, env, now, lambda plan, *a: got.append(plan) or {"Gmail": True})
        self.assertIn("Gmail", got[0])


if __name__ == "__main__":
    unittest.main()
