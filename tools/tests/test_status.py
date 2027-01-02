import datetime as dt, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import status as S

UTC = dt.timezone.utc


def t(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


class RunAge(unittest.TestCase):
    def test_fresh_green(self):
        now = t("2026-11-18T01:00:00")   # 台北週三 09:00
        self.assertEqual(S.eval_run_age("daily", t("2026-11-17T20:00:00"), None, now)[0], "green")

    def test_stale_midweek_red(self):
        now = t("2026-11-19T01:00:00")   # 台北週四
        self.assertEqual(S.eval_run_age("daily", t("2026-11-17T01:00:00"), None, now)[0], "red")   # 48h > 36h

    def test_weekend_allowance(self):
        now = t("2026-11-23T01:00:00")   # 台北週一 09:00，週六早上成功 → 約 50h
        self.assertEqual(S.eval_run_age("daily", t("2026-11-21T01:00:00"), None, now)[0], "green")
        # 週三仍沒跑就紅燈
        self.assertEqual(S.eval_run_age("daily", t("2026-11-21T01:00:00"), None, t("2026-11-25T01:00:00"))[0], "red")

    def test_failure_after_success_red(self):
        now = t("2026-11-18T01:00:00")
        done = {"conclusion": "failure", "at": t("2026-11-18T00:30:00")}
        self.assertEqual(S.eval_run_age("daily", t("2026-11-17T20:00:00"), done, now)[0], "red")

    def test_weekly_limit(self):
        now = t("2026-11-18T01:00:00")
        self.assertEqual(S.eval_run_age("weekly", t("2026-11-10T01:00:00"), None, now)[0], "green")   # 8 天
        self.assertEqual(S.eval_run_age("weekly", t("2026-11-09T01:00:00"), None, now)[0], "red")     # 9 天

    def test_no_success_yellow(self):
        self.assertEqual(S.eval_run_age("daily", None, None, t("2026-11-18T01:00:00"))[0], "yellow")


class Stalled(unittest.TestCase):
    """卡住被取消：GitHub 記成 cancelled，不是 failure，以前健康頁看不出來（2026-12-19～20 總經連續 6 次）。"""
    OK = t("2026-12-18T00:00:00")

    def run_(self, con, start, end):
        return {"conclusion": con, "run_started_at": start, "created_at": start, "updated_at": end}

    def test_counts_long_cancelled_after_success(self):
        runs = [self.run_("cancelled", "2026-12-20T01:00:00Z", "2026-12-20T01:20:10Z"), self.run_("cancelled", "2026-12-19T01:00:00Z", "2026-12-19T01:20:10Z"),
                self.run_("cancelled", "2026-12-19T02:00:00Z", "2026-12-19T02:00:20Z"),          # 排隊時被取代，不算
                self.run_("cancelled", "2026-12-17T01:00:00Z", "2026-12-17T01:20:10Z")]          # 成功之前的，不算
        self.assertEqual(S.stalled_runs(runs, self.OK), 2)
        light, note = S.eval_run_age("weekly", self.OK, None, t("2026-12-20T02:00:00"), 2)
        self.assertEqual(light, "yellow")
        self.assertIn("2 次卡住", note)


class McapRow(unittest.TestCase):
    NOW = t("2026-12-22T01:00:00")

    def doc(self, **kw):
        return dict({"runDate": "2026-12-19", "fetchedAt": "2026-12-19T00:00:00Z", "assetsAsOf": None, "lists": {"global": [1], "us": [1], "assets": [1]}}, **kw)

    def test_empty_list_is_red_even_if_job_succeeded(self):
        r = S.mcap_row(self.doc(lists={"global": [1], "us": [1], "assets": []}), self.NOW)
        self.assertEqual(r["light"], "red")
        self.assertIn("全球資產", r["note"])

    def test_fallback_yellow_old_red_ok_green(self):
        self.assertEqual(S.mcap_row(self.doc(assetsAsOf="2026-12-05"), self.NOW)["light"], "yellow")
        self.assertEqual(S.mcap_row(self.doc(runDate="2026-12-01"), self.NOW)["light"], "red")
        self.assertEqual(S.mcap_row(self.doc(), self.NOW)["light"], "green")
        self.assertEqual(S.mcap_row(None, self.NOW)["light"], "yellow")


class ChannelsAndIssues(unittest.TestCase):
    def test_no_channel_yellow_only_when_known(self):
        row = lambda: {"light": "green", "note": "ok"}
        self.assertEqual(S.no_channel(row(), "false")["light"], "yellow")
        self.assertEqual(S.no_channel(row(), "true")["light"], "green")
        self.assertEqual(S.no_channel(row(), None)["light"], "green")
        self.assertEqual(S.no_channel({"light": "red", "note": "x"}, "false")["note"], "x")

    def test_pick_issues(self):
        R = [{"number": 110, "title": "市值排名檢查：有問題", "html_url": "u", "created_at": "2026-12-13T00:00:00Z"},
             {"number": 111, "title": "PR", "html_url": "u", "created_at": "2026-12-13T00:00:00Z", "pull_request": {}},
             {"number": 112, "title": S.HEALTH_ISSUE, "html_url": "u", "created_at": "2026-12-13T00:00:00Z"}]
        self.assertEqual([(x["no"], x["days"]) for x in S.pick_issues(R, t("2026-12-22T01:00:00"))], [(110, 9)])


class MacroRowTest(unittest.TestCase):
    """總經資料的內容檢查：壞掉要看得到，但不要因為一條序列晚公布就寄信。"""
    NOW = S.parse("2026-11-21T18:00:00Z")

    def doc(self, **kw):
        d = {"updated": "2026-11-20 18:00 UTC", "series": {str(i): {} for i in range(60)}, "unavailable": [], "health": {"stale": []}, "links": {"dead": []}}
        d.update(kw)
        return d

    def test_green(self):
        r = S.macro_row(self.doc(), self.NOW)
        self.assertEqual(r["light"], "green")
        self.assertIn("60 條", r["note"])

    def test_missing_file_yellow(self):
        self.assertEqual(S.macro_row(None, self.NOW)["light"], "yellow")

    def test_stale_series_yellow_not_red(self):
        r = S.macro_row(self.doc(health={"stale": [{"key": "a", "name": "甲", "days": 200}]}, links={"dead": ["https://x/"]}), self.NOW)
        self.assertEqual(r["light"], "yellow")
        self.assertIn("甲", r["note"])
        self.assertIn("404", r["note"])

    def test_five_days_yellow(self):
        self.assertEqual(S.macro_row(self.doc(updated="2026-11-16 18:00 UTC"), self.NOW)["light"], "yellow")

    def test_old_file_red(self):
        r = S.macro_row(self.doc(updated="2026-11-09 00:00 UTC"), self.NOW)
        self.assertEqual(r["light"], "red")

    def test_most_series_failed_red(self):
        r = S.macro_row(self.doc(unavailable=["待確認：x"] * 31), self.NOW)
        self.assertEqual(r["light"], "red")


class FetchRunsRetry(unittest.TestCase):
    def setUp(self):
        self.sleeps = []
        self._sl, S.time.sleep = S.time.sleep, self.sleeps.append
        self._hj = S.http_json

    def tearDown(self):
        S.time.sleep = self._sl
        S.http_json = self._hj

    def test_retries_then_succeeds(self):
        calls = []

        def fake(url, token):
            calls.append(url)
            if len(calls) < 3:
                raise OSError("boom")
            return {"workflow_runs": [{"conclusion": "success"}]}
        S.http_json = fake
        self.assertEqual(S.fetch_runs("o/r", "x.yml", "t"), [{"conclusion": "success"}])
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.sleeps, [2, 4])

    def test_gives_up_after_three(self):
        def fake(url, token):
            raise OSError("boom")
        S.http_json = fake
        with self.assertRaises(OSError):
            S.fetch_runs("o/r", "x.yml", "t")
        self.assertEqual(self.sleeps, [2, 4])

    def test_branch_param(self):
        urls = []
        S.http_json = lambda url, token: urls.append(url) or {"workflow_runs": []}
        S.fetch_runs("o/r", "sec-raw.yml", "t", branch="sec-raw")
        S.fetch_runs("o/r", "ci.yml", "t")
        self.assertTrue(urls[0].endswith("&branch=sec-raw"))
        self.assertNotIn("branch=", urls[1])


class JudgeRuns(unittest.TestCase):
    """GitHub 回傳舊紀錄不可以誤亮紅燈；真的失敗、真的太久沒成功仍要亮紅燈。"""
    NOW = S.parse("2027-01-02T08:00:00Z")   # 台北週六
    PREV = {"lastOk": "2027-01-02T03:33Z"}   # 舊格式（沒有 lastDone）也要能用

    @staticmethod
    def run_(t, c="success"):
        return {"id": t, "conclusion": c, "updated_at": t, "created_at": t}

    def judge(self, runs, prev, again):
        calls = []

        def requery():
            calls.append(1)
            if isinstance(again, Exception):
                raise again
            return again
        return S.judge_runs("daily", runs, prev, self.NOW, requery), len(calls)

    def test_stale_list_recovers_by_requery(self):
        old, new = self.run_("2026-12-26T07:32:10Z"), self.run_("2027-01-02T03:33:40Z")
        r, n = self.judge([old], self.PREV, [new, old])
        self.assertEqual((r["light"], r["lastOk"], n), ("green", "2027-01-02T03:33Z", 1))

    def test_stale_twice_keeps_known_time_as_yellow(self):
        old = self.run_("2026-12-26T07:32:10Z")
        for again in ([old], [], OSError("boom")):
            r, _ = self.judge([old], self.PREV, again)
            self.assertEqual((r["light"], r["lastOk"]), ("yellow", "2027-01-02T03:33Z"))
            self.assertIn("舊紀錄", r["note"])

    def test_stale_without_previous_file_recovers(self):
        r, _ = self.judge([self.run_("2026-12-26T07:32:10Z")], None, [self.run_("2027-01-02T03:33:40Z")])
        self.assertEqual(r["light"], "green")

    def test_real_failure_stays_red(self):
        rs = [self.run_("2027-01-02T07:00:00Z", "failure"), self.run_("2027-01-02T03:33:40Z")]
        r, _ = self.judge(rs, self.PREV, rs)
        self.assertEqual((r["light"], r["lastResult"]), ("red", "failure"))

    def test_known_failure_not_hidden_by_stale_list(self):
        prev = {"lastOk": "2027-01-01T15:47Z", "lastDone": "2027-01-01T22:20Z", "lastResult": "failure"}
        old = [self.run_("2027-01-01T15:47:56Z")]
        r, _ = self.judge(old, prev, old)
        self.assertEqual(r["light"], "red")

    def test_really_too_old_stays_red(self):
        old = [self.run_("2026-12-26T07:32:10Z")]
        r, n = self.judge(old, {"lastOk": "2026-12-26T07:32Z"}, old)
        self.assertEqual((r["light"], n), ("red", 1))
        r, _ = self.judge(old, {"lastOk": "2026-12-30T07:32Z"}, old)   # 沿用上次的時間，但上次也已經超過 36 小時
        self.assertEqual(r["light"], "red")

    def test_normal_case_asks_once(self):
        r, n = self.judge([self.run_("2027-01-02T07:59:00Z")], self.PREV, [])
        self.assertEqual((r["light"], n), ("green", 0))


class CmeOpenHours(unittest.TestCase):
    def test_new_year_evening_is_next_years_holiday(self):
        # 2026-12-31 芝加哥 15:30 的最後半小時算開盤；17:00 起屬於 2027-01-01（假日）不算，之後是週末
        self.assertEqual(S.cme_open_hours(S.parse("2026-12-31T21:30:00Z"), S.parse("2027-01-02T08:00:00Z")), 0.5)

    def test_normal_weekday_evening_counts(self):
        self.assertEqual(S.cme_open_hours(S.parse("2026-12-02T23:00:00Z"), S.parse("2026-12-03T03:00:00Z")), 4)


class OndemandAndMcap(unittest.TestCase):
    NOW = S.parse("2026-11-23T03:00:00Z")

    def setUp(self):
        self._fr, self._env = S.fetch_runs, dict(os.environ)
        os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"] = "o/r", "t"

    def tearDown(self):
        S.fetch_runs = self._fr
        os.environ.clear(); os.environ.update(self._env)

    def test_ondemand_gray_never_alerts(self):
        S.fetch_runs = lambda repo, wf, tok, branch=None, tries=3: [{"conclusion": "failure", "updated_at": "2026-11-20T00:00:00Z"}]
        rows = S.ondemand_block(self.NOW, True)
        self.assertEqual({r["id"] for r in rows}, {"ci", "bs-fetch", "rd-twse", "sec-raw", "tw-raw", "alerts-worker-deploy"})
        self.assertTrue(all(r["light"] == "gray" and r["group"] == "ondemand" and r["freq"] and r["retry"] for r in rows))
        self.assertIn("11/20 08:00 失敗", rows[0]["note"])
        ci = next(r for r in rows if r["id"] == "ci")
        self.assertIn("失敗不一定是問題", ci["note"])
        self.assertNotIn("失敗不一定是問題", next(r for r in rows if r["id"] == "bs-fetch")["note"])
        S.fetch_runs = lambda *a, **k: []
        self.assertTrue(all(r["note"] == "查不到紀錄" for r in S.ondemand_block(self.NOW, True)))
        S.fetch_runs = lambda repo, wf, tok, branch=None, tries=3: [{"conclusion": "failure", "updated_at": "2026-11-20T00:00:00Z"}]
        out = S.build(self.NOW, True)
        self.assertFalse([a for a in out["alerts"] if "PR 自動檢查" in a or "SEC 原始資料" in a or "資產負債表" in a])
        self.assertEqual(out["version"], 2)
        self.assertIn("ondemand", out)

    def test_every_row_has_info(self):
        out = S.build(self.NOW, False)
        for r in out["actions"] + out["routines"] + out["ondemand"]:
            for k in ("group", "freq", "method", "retry"):
                self.assertTrue(r.get(k), f"{r['id']} 缺 {k}")

    def test_mcap_row(self):
        rows = S.routines_block(dt.date(2026, 11, 23))
        m = next(r for r in rows if r["id"] == "mcap")
        self.assertNotEqual(m["light"], "red")
        self.assertEqual(m["group"], "routine")
        self.assertEqual(m["light"], "gray")          # 2026-11-27 起停用：固定灰燈
        far = S.routines_block(dt.date(2027, 6, 1))   # 很久沒有紀錄也不變黃、不紅
        self.assertEqual(next(r for r in far if r["id"] == "mcap")["light"], "gray")


class CapexLag(unittest.TestCase):
    NOW = t("2026-11-28T00:00:00")

    def test_lagging_listed(self):
        ents = [
            ("甲", [{"q": "2Q26", "rev": 1, "capex": 5, "rd": "2026-07-01"}, {"q": "3Q26", "rev": 2, "capex": None, "rd": "2026-10-20"}]),   # 39 天、缺
            ("乙", [{"q": "3Q26", "rev": 2, "capex": 7, "rd": "2026-10-20"}]),                                                                # 有值
            ("丙", [{"q": "3Q26", "rev": 2, "capex": None, "rd": "2026-11-20"}]),                                                              # 才 8 天
            ("丁", [{"q": "3Q26", "rev": 2, "capex": None, "rd": None}]),                                                                      # rd 未知不判
            ("戊", [{"q": "2Q26", "rev": 2, "capex": None, "rd": "2026-07-20"}, {"q": "3Q26", "rev": None, "capex": None, "rd": None}]),      # 最新有營收季是 2Q26
        ]
        self.assertEqual(S.capex_lagging(ents, self.NOW), ["甲 3Q26", "戊 2Q26"])

    def test_boundary_21_days(self):
        q = lambda rd: [("甲", [{"q": "3Q26", "rev": 1, "capex": None, "rd": rd}])]
        self.assertEqual(S.capex_lagging(q("2026-11-07"), self.NOW), [])          # 剛好 21 天
        self.assertEqual(S.capex_lagging(q("2026-11-06"), self.NOW), ["甲 3Q26"])  # 22 天

    def test_row_never_red(self):
        r = S.capex_row(self.NOW)
        self.assertIn(r["light"], ("green", "yellow"))
        self.assertEqual(r["id"], "capex-chain")


class Intraday(unittest.TestCase):
    def row(self, last, now):
        return S.intraday_row([{"lastBar": last}, {"lastBar": last}], t(now))["light"]

    def test_lights(self):
        self.assertEqual(self.row("2026-12-28T15:00Z", "2026-12-28T16:12:00"), "green")
        self.assertEqual(self.row("2026-12-28T15:00Z", "2026-12-29T01:00:00"), "yellow")
        self.assertEqual(self.row("2026-12-28T15:00Z", "2026-12-30T01:00:00"), "red")

    def test_weekend_and_holiday_do_not_count(self):
        self.assertEqual(self.row("2026-12-18T21:30Z", "2026-12-21T01:00:00"), "green")   # 週五收盤 → 台北週一早上
        self.assertEqual(self.row("2026-12-24T18:00Z", "2026-12-28T01:00:00"), "green")   # 聖誕節長週末

    def test_no_data_is_yellow(self):
        self.assertEqual(S.intraday_row(None, t("2026-12-28T16:12:00"))["light"], "yellow")


if __name__ == "__main__":
    unittest.main()
