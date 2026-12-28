# -*- coding: utf-8 -*-
"""batch7 看板+phone-state 接线离线测试。

真数据: ~/workspace/batch-rework/raw-logs/ 12-26 双台 actions +
board/result_overrides.json(169条) + history-cache.json 对账。
开关 batch7_enabled 经 FUDAI_BOARD_CONFIG 指向临时 config 现读;
关=旧行为, 开=新行为。未部署、未操作手机。
"""
import datetime
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WIRED = os.path.dirname(HERE)
RAW = os.path.expanduser("~/workspace/batch-rework/raw-logs")
sys.path.insert(0, WIRED)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class BoardBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wired-board-")
        self.cfg = os.path.join(self.tmp, "config.json")
        os.environ["FUDAI_BOARD_CONFIG"] = self.cfg
        self.set_switch(False)
        self.pre = load_mod("board_preprocess_wired",
                            os.path.join(WIRED, "board", "board_preprocess.py"))
        self.srv = load_mod("board_server_wired",
                            os.path.join(WIRED, "board", "board_server.py"))
        self.guard = load_mod("board_guard_wired",
                              os.path.join(WIRED, "board", "board_guard.py"))
        # raw-logs 布局 -> 看板 root/logs/actions-*.jsonl + state/
        self.roots = {}
        for dev in ("huawei", "xiaomi"):
            root = os.path.join(self.tmp, dev)
            os.makedirs(os.path.join(root, "state"))
            os.symlink(os.path.join(RAW, dev), os.path.join(root, "logs"))
            self.roots[dev] = root
        self.pre.OVERRIDES = os.path.join(self.tmp, "result_overrides.json")
        shutil.copy(os.path.join(RAW, "board", "result_overrides.json"),
                    self.pre.OVERRIDES)
        self.pre.HISTORY_CACHE = os.path.join(self.tmp, "history-cache.json")
        self.srv.OVERRIDES_PATH = self.pre.OVERRIDES
        self.srv._ACTIONS_CACHE.clear()

    def tearDown(self):
        os.environ.pop("FUDAI_BOARD_CONFIG", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def set_switch(self, on):
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"batch7_enabled": bool(on)}, f)

    def parse_merge(self, dev, ymd="20261226"):
        parsed = self.pre.parse_actions(self.roots[dev], dev, ymd)
        rounds, missed, shots, ush, guard, *conf = parsed
        conf = conf[0] if conf else []  # 开关关五元组旧行为
        merged, score = self.pre.merge_and_score(
            rounds, [], {}, guard, device=dev, confirmed_rounds=conf)
        return parsed, merged, score


class TestRealData1226(BoardBase):
    def test_b7_merge_dedup_reconcile(self):
        self.set_switch(True)
        # 规格证明: 华为确认16/守房98/合并98; 小米确认23/守房25/合并26
        _, merged, score = self.parse_merge("huawei")
        self.assertEqual((len(merged), score["confirmed"], score["guard"]),
                         (98, 16, 98))
        # iPhone 0 共12轮(确认中4轮)未知单列不扔, 旧口径把确认4轮过滤掉
        self.assertEqual(score["unknown_prize"], 12)
        self.assertEqual(score["by_prize"].get("未知"), 12)
        self.assertEqual(sum(1 for r in merged
                             if r["confirmed"] and r["unknown_prize"]), 4)
        _, merged_x, score_x = self.parse_merge("xiaomi")
        self.assertEqual((len(merged_x), score_x["confirmed"],
                          score_x["guard"]), (26, 23, 25))
        solo = [r for r in merged_x if r["draw_at"].endswith("14:50:36+08:00")]
        self.assertEqual(len(solo), 1)  # 单独确认轮不丢
        self.assertTrue(solo[0]["confirmed"])
        self.assertFalse(solo[0]["guard"])  # 守房不自动算确认, 反之亦然
        # 三套数字同源对账
        import brushboard
        browns = [{"device": "huawei", "room": r["room"],
                   "draw_at": r["draw_at"], "joined": True,
                   "program_confirmed": r["confirmed"],
                   "guard": r["guard"], "won": False,
                   "excluded": r["excluded"],
                   "prize_display": r["prize_display"],
                   "unknown_prize": r["unknown_prize"],
                   "manual_label": r["manual_label"]} for r in merged]
        sets = brushboard.three_number_sets(browns)
        self.assertTrue(sets["reconciled"])
        self.assertEqual(sets["total"]["confirmed"], 16)
        self.assertEqual(sum(s["confirmed"]
                             for s in sets["by_device"].values()), 16)
        self.assertEqual(sum(s["confirmed"]
                             for s in sets["by_prize"].values()), 16)

    def test_old_path_keeps_old_numbers(self):
        self.set_switch(False)
        _, merged, score = self.parse_merge("huawei")
        confirmed, prizes = self.pre._confirmed_summary(merged)
        self.assertEqual(confirmed, 12)  # 旧: 未知奖品过滤, 看板记12
        _, merged_x, _ = self.parse_merge("xiaomi")
        self.assertEqual(len(merged_x), 25)  # 旧: 单独确认轮被丢
        self.assertEqual(self.pre._confirmed_summary(merged_x)[0], 20)

    def test_history_b7_vs_cache(self):
        self.set_switch(True)
        self.pre.DEVICES = [("huawei", "华为", self.roots["huawei"]),
                            ("xiaomi", "小米", self.roots["xiaomi"])]
        hc = self.pre.history_calendar("20261228", {}, {})
        day = hc["days"]["2026-12-26"]
        self.assertEqual(day["confirmed"], 39)  # 16+23
        self.assertEqual(day["devices"], {"huawei": 16, "xiaomi": 23})
        self.assertEqual(day["prizes"].get("未知"), 4)
        self.assertEqual(day["detail"]["guard"], 98 + 25)
        # 旧 history-cache 对账: 12+20=32
        old = json.load(open(os.path.join(RAW, "board",
                                          "history-cache.json")))
        self.assertEqual(old["huawei|20261226"]["confirmed"]
                         + old["xiaomi|20261226"]["confirmed"], 32)


class TestOverrides(BoardBase):
    def test_169_union_and_digest(self):
        self.set_switch(True)
        data = json.load(open(self.pre.OVERRIDES))
        self.assertEqual(len(data), 169)
        self.assertEqual(
            hashlib.sha256(open(self.pre.OVERRIDES, "rb").read()).hexdigest(),
            "eaf42b997643b9e5467159e52a29ed13dbcd182d4811af48517630bd53b0c5d7")
        # 同步来更少的 59 条不得覆盖本地 169 条
        with open(self.pre.OVERRIDES + ".incoming", "w",
                  encoding="utf-8") as f:
            json.dump(data[:59], f, ensure_ascii=False)
        merged = self.pre._overrides_union(self.pre._brushboard())
        self.assertEqual(len(merged), 169)
        self.assertEqual(len(json.load(open(self.pre.OVERRIDES))), 169)

    def test_manual_separate_and_cache_invalidate(self):
        self.set_switch(True)
        _, merged, score = self.parse_merge("huawei")
        rate_before = score["confirm_rate"]
        # 人工 lost 一轮未确认 + exclude 一轮已确认
        unconf = next(r for r in merged if not r["confirmed"])
        conf = next(r for r in merged if r["confirmed"])
        ov = [{"device": "huawei", "room_contains": unconf["room"],
               "draw_minute": unconf["draw_at"][:16], "action": "lost"},
              {"device": "huawei", "room_contains": conf["room"],
               "draw_minute": conf["draw_at"][:16], "action": "exclude"}]
        with open(self.pre.OVERRIDES, "w", encoding="utf-8") as f:
            json.dump(ov, f, ensure_ascii=False)
        out, score2 = self.pre.apply_overrides("huawei", merged, {})
        lost = [r for r in out if r["manual_label"] == "lost"]
        self.assertEqual(len(lost), 1)
        self.assertFalse(lost[0]["confirmed"])  # lost 不置 confirmed
        self.assertEqual(score2["manual_lost"], 1)
        self.assertEqual(score2["excluded"], 1)  # exclude 单列不删轮
        self.assertEqual(len(out), len(merged))
        self.assertEqual(score2["confirmed"], 15)  # 排除轮不计确认数
        # guard b7 校验通过; 未确认贴图被拦
        data = {"generated_at": "2026-12-26T15:00:00+08:00",
                "batch7_enabled": True,
                "devices": {"huawei": {"status": {"ts": "2026-12-26T14:59:00+08:00"},
                                       "merged_rounds": out,
                                       "score": score2}}}
        errors, _ = self.guard.validate_board(data, overrides=ov, batch7=True)
        self.assertEqual(errors, [])
        bad = [dict(r) for r in out]
        next(r for r in bad if not r["confirmed"])["shot"] = {
            "id": "huawei-20261226-100000-deadbeef",
            "ts": bad[0]["draw_at"]}
        data["devices"]["huawei"]["merged_rounds"] = bad
        errors, _ = self.guard.validate_board(data, overrides=ov, batch7=True)
        self.assertTrue(any("未确认轮贴了成功截图" in e for e in errors))
        # 缓存随修订失效: 改修订后 history 重算数字变
        self.pre.DEVICES = [("huawei", "华为", self.roots["huawei"])]
        hc1 = self.pre.history_calendar("20261228", {}, {})
        with open(self.pre.OVERRIDES, "w", encoding="utf-8") as f:
            json.dump([], f)
        hc2 = self.pre.history_calendar("20261228", {}, {})
        self.assertEqual(hc1["days"]["2026-12-26"]["confirmed"], 15)
        self.assertEqual(hc2["days"]["2026-12-26"]["confirmed"], 16)

    def test_old_lost_sets_confirmed(self):
        self.set_switch(False)
        _, merged, _ = self.parse_merge("huawei")
        unconf = next(r for r in merged if not r["confirmed"])
        with open(self.pre.OVERRIDES, "w", encoding="utf-8") as f:
            json.dump([{"device": "huawei",
                        "room_contains": unconf["room"],
                        "draw_minute": unconf["draw_at"][:16],
                        "action": "lost"}], f, ensure_ascii=False)
        out, _ = self.pre.apply_overrides("huawei", merged, {})
        hit = [r for r in out if r["room"] == unconf["room"]
               and r["draw_at"] == unconf["draw_at"]][0]
        self.assertTrue(hit["confirmed"])  # 旧行为原样


class TestServer(BoardBase):
    def _device(self, now):
        root = os.path.join(self.tmp, "srv-xiaomi")
        os.makedirs(os.path.join(root, "state"), exist_ok=True)
        if not os.path.islink(os.path.join(root, "logs")):
            os.symlink(os.path.join(RAW, "xiaomi"),
                       os.path.join(root, "logs"))
        status = {"ts": "2026-12-26T14:50:49+08:00", "room": None,
                  "doing": "", "guard": None, "stats": {"rounds": []},
                  "queue": [{"room": "甲", "prize": "iPhone 17",
                             "draw": now.timestamp() + 600},
                            {"room": "乙", "prize": "iPhone 17",
                             "draw": now.timestamp() + 900}]}
        with open(os.path.join(root, "state", "status-now.json"), "w",
                  encoding="utf-8") as f:
            json.dump(status, f)
        return self.srv.device_board("xiaomi", "小米", root, now)

    def test_server_b7_today_next_stale(self):
        self.set_switch(True)
        tz = datetime.timezone(datetime.timedelta(hours=8))
        now = datetime.datetime(2026, 12, 26, 14, 51, 0, tzinfo=tz)
        # device_board 读"今天" actions: 把 now 定在 12-26
        dev = self._device(now)
        self.assertTrue(dev["batch7Enabled"])
        self.assertEqual(len(dev["todayRounds"]), 26)
        self.assertEqual(dev["numbers"]["total"]["confirmed"], 23)
        self.assertEqual(dev["numbers"]["total"]["guard"], 25)
        self.assertTrue(dev["numbers"]["reconciled"])
        self.assertEqual(dev["todayJoined"],
                         dev["numbers"]["total"]["joined"])
        self.assertTrue(dev["nextRounds"]["insufficient"])  # 不足4如实标
        self.assertEqual(dev["nextRounds"]["count"], 2)
        self.assertFalse(dev["staleness"]["stale"])
        for r in dev["todayRounds"]:
            if not r["confirmed"]:
                self.assertIsNone(r["shot"])  # 未确认不放图
        # 停更 >180 秒红字
        self.srv._ACTIONS_CACHE.clear()
        dev2 = self._device(now + datetime.timedelta(seconds=200))
        self.assertTrue(dev2["staleness"]["stale"])
        self.assertEqual(dev2["staleness"]["color"], "red")
        # 页面: 今日全列/接下来/未确认不放图 分支存在
        page = self.srv.PAGE
        self.assertIn("visible=B7()?rows.length", page)
        self.assertIn("nextSection", page)
        self.assertIn("未确认不放图", page)
        self.assertIn("停更超3分钟", page)

    def test_server_old_truncation_kept(self):
        self.set_switch(False)
        self.assertIn("var sharedCap=4,todayCap=4", self.srv.PAGE)
        self.assertFalse(self.srv._batch7_enabled())


class TestPhone(unittest.TestCase):
    def _run_fields(self, script, stub_dir, env_extra):
        with tempfile.TemporaryDirectory() as td:
            funcs = os.path.join(td, "funcs.sh")
            src = open(os.path.join(WIRED, "phone", script)).read()
            begin = src.index("# batch7-fields-begin")
            end = src.index("# batch7-fields-end") + len("# batch7-fields-end")
            open(funcs, "w").write(src[begin:end])
            env = dict(os.environ)
            env["PATH"] = stub_dir + ":/usr/bin:/bin"
            env.update(env_extra)
            out = subprocess.run(
                ["sh", "-c", '. "%s"; phone_extra_fields' % funcs],
                capture_output=True, text=True, env=env, timeout=30)
            return out.stdout

    def _stubs(self, td, ok=True):
        if ok:
            open(os.path.join(td, "dumpsys"), "w").write(
                "#!/bin/sh\necho 'topResumedActivity=ActivityRecord{abc u0 "
                "com.ss.android.ugc.aweme/.main.MainActivity t1}'\n")
            open(os.path.join(td, "df"), "w").write(
                "#!/bin/sh\necho 'Filesystem 1K-blocks Used Available'\n"
                "echo '/dev/fuse 100000000 90000000 10485760 90% /sdcard'\n")
        else:
            for n in ("dumpsys", "df"):
                open(os.path.join(td, n), "w").write("#!/bin/sh\nexit 1\n")
        for n in ("dumpsys", "df"):
            os.chmod(os.path.join(td, n), 0o755)

    def test_phone_fields(self):
        for script in ("phone-state.sh", "heartbeat-phone.sh"):
            path = os.path.join(WIRED, "phone", script)
            r = subprocess.run(["sh", "-n", path],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            src = open(path).read()
            self.assertIn("phone_extra_fields", src)
            with tempfile.TemporaryDirectory() as td:
                self._stubs(td, ok=True)
                out = self._run_fields(script, td,
                                       {"BATCH7_ENABLED": "1"})
                self.assertIn("fg_app=com.ss.android.ugc.aweme", out)
                self.assertIn("storage_free_mb=10240", out)
                out = self._run_fields(script, td, {})
                self.assertEqual(out, "")  # 关=旧行原样不加字段
            with tempfile.TemporaryDirectory() as td:
                self._stubs(td, ok=False)
                out = self._run_fields(script, td,
                                       {"BATCH7_ENABLED": "true"})
                self.assertIn("fg_app=unknown", out)  # 失败写 unknown
                self.assertIn("storage_free_mb=unknown", out)
        # 旧字段不丢
        src = open(os.path.join(WIRED, "phone", "phone-state.sh")).read()
        for f in ("uptime_s=", "boot_id=", "batt=", "wlan0=", "adb5555=",
                  "ping_gateway=", "mem_avail_kb=", "load="):
            self.assertIn(f, src)


if __name__ == "__main__":
    unittest.main()
