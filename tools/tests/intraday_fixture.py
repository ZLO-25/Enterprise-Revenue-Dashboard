"""期貨盤中 K 頁瀏覽器測試用的「合成」資料（不是真實行情）。用法：python3 tools/tests/intraday_fixture.py <臨時資料夾>
產生 <臨時資料夾>/fut/{key,ym.enc}.json（解鎖用）與 <臨時資料夾>/intraday/{mym,mnq}.enc.json（用 tools/intraday_update.py 真的跑一次）。
最後一行輸出 JSON：{"password": …}"""
import base64, datetime as dt, json, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import alerts as A             # noqa: E402
import intraday_update as I    # noqa: E402

PASSWORD = "fixture-only-pass-2026"


def is_open(t):
    x = dt.datetime.fromtimestamp(t, I.FU.CT)
    return x.hour != 16 and x.weekday() != 5 and not (x.weekday() == 6 and x.hour < 17) and not (x.weekday() == 4 and x.hour >= 16)


def series(now, base, seed):
    """從 now 往回 200 天的 30 分 K（固定亂數）。"""
    rnd, px, out = random.Random(seed), base, []
    for t in range(now // 1800 * 1800 - 200 * 86400, now, 1800):
        if not is_open(t):
            continue
        o, c = px, px * (1 + rnd.gauss(0, 0.0012))
        out.append([t, o, max(o, c) * (1 + abs(rnd.gauss(0, 0.0005))), min(o, c) * (1 - abs(rnd.gauss(0, 0.0005))), c, rnd.randint(50, 900)])
        px = c
    return out


def build(outdir):
    now = int(time.time())
    paths = A.Paths(outdir)
    paths.fut = os.path.join(outdir, "fut")
    A.write_json(os.path.join(paths.fut, "key.json"), {"salt": base64.b64encode(b"fixture-salt-0123").decode(), "iter": 1000})
    A.write_json(os.path.join(paths.fut, "ym.enc.json"), A.enc({"bars": []}, A.derive_key(PASSWORD, paths)))
    data = {"MYM=F": series(now, 44000, 1), "MNQ=F": series(now, 21000, 2)}

    def fetch(sym, interval, period):
        b = data[sym]
        if interval == "30m":
            return [x for x in b if x[0] >= now - 60 * 86400]
        return [x for x in b if x[0] % 3600 == 0]

    rc = I.run(os.path.join(outdir, "intraday"), {"FUTURES_PASSWORD": PASSWORD}, now, fetch, paths, do_notify=False)
    if rc:
        sys.exit("合成資料產生失敗")
    return {"password": PASSWORD}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1])))
