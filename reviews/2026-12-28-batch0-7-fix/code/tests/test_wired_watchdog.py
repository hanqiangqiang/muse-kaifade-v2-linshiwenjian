# -*- coding: utf-8 -*-
"""子任务H watchdog接线离线测试: stop_info共用evaluate_stop_state,
handle_stuck强停走decide_force_stop两条路径+守房保护, failure_rate结构化计数。
临时目录停令/守房文件 + 假时钟(now参数) + 桩(adb/req_safe/ocr/alert)。
Run: python3 -m unittest tests.test_wired_watchdog (from batch-wired/)
"""
import datetime
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import watchdog as wd

REAL_RESUME_TASK = wd.resume_task

NOW = 1_800_000_000.0
UNRESPONSIVE = "抖音无响应。是否将其关闭 关闭应用 等待"


class WdBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = os.path.join(self.tmp.name, "state")
        self.logs = os.path.join(self.tmp.name, "logs")
        os.makedirs(self.state); os.makedirs(self.logs)
        self.enabled = True
        self.alerts = []
        self.adb_calls = []
        self.req_calls = []
        self.ocr_text = ""
        patches = [
            mock.patch.object(wd, "STATE_DIR", self.state),
            mock.patch.object(wd, "LOG_DIR", self.logs),
            mock.patch.object(wd, "_batch_enabled",
                              lambda n: self.enabled and n == 2),
            mock.patch.object(wd, "DeviceLock", None),
            mock.patch.object(wd, "alert",
                              lambda *a, **k: self.alerts.append((a, k))),
            mock.patch.object(wd, "clog", lambda *a, **k: None),
            mock.patch.object(wd, "auto_attempt", lambda kind: True),
            mock.patch.object(wd, "auto_success", lambda kind: None),
            mock.patch.object(wd, "note_result", lambda kind, ok: False),
            mock.patch.object(wd, "adb",
                              lambda *a, **k: self.adb_calls.append(a) or ""),
            mock.patch.object(wd, "req_safe",
                              lambda *a, **k: self.req_calls.append(a) or {}),
            mock.patch.object(wd, "ocr_page",
                              lambda: ({}, [], self.ocr_text)),
            mock.patch.object(wd, "goto_target", lambda actions: "feed"),
            mock.patch.object(wd, "resume_task", lambda actions, now=None: True),
            mock.patch.object(wd.time, "sleep", lambda s: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        wd._last_rate_check[0] = 0

    def write(self, name, obj, where=None):
        path = os.path.join(where or self.state, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
        return path

    def exists(self, name):
        return os.path.exists(os.path.join(self.state, name))

    def force_events(self):
        out = []
        for name in os.listdir(self.logs):
            if name.startswith("force-stop-events-"):
                for line in open(os.path.join(self.logs, name), encoding="utf-8"):
                    out.append(json.loads(line))
        return out


class TestStopInfoOff(WdBase):
    def setUp(self):
        super().setUp()
        self.enabled = False

    def test_legacy_user_and_maintenance(self):
        self.write("stop", {"kind": "user"})
        self.assertEqual(wd.stop_info()["kind"], "user")
        self.assertTrue(wd.hands_off())
        self.write("stop", {"kind": "maintenance", "deadline": NOW + 600})
        self.assertTrue(wd.maintenance_stop_active(now=NOW))
        self.assertFalse(wd.maintenance_stop_active(now=NOW + 601))
        self.assertTrue(wd.stop_is_stale(now=NOW + 601))

    def test_empty_stop_is_user(self):
        self.write("stop", "")
        self.assertEqual(wd.stop_info()["kind"], "user")


class TestStopInfoDual(WdBase):
    def test_user_only(self):
        self.write("stop_user.json", {"kind": "user", "condition": "今晚不抽"})
        info = wd.stop_info(now=NOW)
        self.assertEqual(info["kind"], "user")
        self.assertFalse(info["can_launch"])
        self.assertTrue(wd.user_stop_active(now=NOW))
        self.assertTrue(wd.hands_off(now=NOW))
        self.assertFalse(wd.stop_is_stale(now=NOW))

    def test_maintenance_active_and_expired(self):
        self.write("stop_maintenance.json",
                   {"kind": "maintenance", "task_id": "m1", "deadline": NOW + 600})
        self.assertTrue(wd.maintenance_stop_active(now=NOW))
        self.assertTrue(wd.hands_off(now=NOW))
        self.assertFalse(wd.stop_is_stale(now=NOW))
        self.assertFalse(wd.maintenance_stop_active(now=NOW + 601))
        self.assertFalse(wd.hands_off(now=NOW + 601))
        self.assertTrue(wd.stop_is_stale(now=NOW + 601))

    def test_maintenance_no_deadline_still_active(self):
        self.write("stop_maintenance.json", {"kind": "maintenance", "task_id": "m1"})
        self.assertTrue(wd.maintenance_stop_active(now=NOW))
        self.assertFalse(wd.stop_is_stale(now=NOW + 99999))

    def test_both_user_priority(self):
        self.write("stop_user.json", {"kind": "user"})
        self.write("stop_maintenance.json",
                   {"kind": "maintenance", "deadline": NOW - 10})
        info = wd.stop_info(now=NOW)
        self.assertEqual(info["kind"], "user")
        self.assertFalse(wd.stop_is_stale(now=NOW))  # 用户停令在, 过期维护也不清拉起

    def test_corrupt_dual_no_launch(self):
        self.write("stop_maintenance.json", "{损坏")
        info = wd.stop_info(now=NOW)
        self.assertTrue(info["corrupt"])
        self.assertTrue(wd.hands_off(now=NOW))
        actions = []
        self.assertFalse(REAL_RESUME_TASK(actions, now=NOW))
        self.assertIn("corrupt_stop_no_resume", actions)
        self.assertTrue(self.exists("stop_maintenance.json"))

    def test_legacy_maintenance_read_compat(self):
        self.write("stop", {"kind": "maintenance", "task_id": "m1",
                            "deadline": NOW + 600})
        self.assertTrue(wd.maintenance_stop_active(now=NOW))
        self.assertTrue(wd.hands_off(now=NOW))

    def test_resume_blocked_by_user_and_maintenance(self):
        self.write("stop_user.json", {"kind": "user"})
        actions = []
        self.assertFalse(REAL_RESUME_TASK(actions, now=NOW))
        self.assertIn("user_stop_no_resume", actions)
        os.remove(os.path.join(self.state, "stop_user.json"))
        self.write("stop_maintenance.json",
                   {"kind": "maintenance", "deadline": NOW + 600})
        actions = []
        self.assertFalse(REAL_RESUME_TASK(actions, now=NOW))
        self.assertIn("maintenance_stop_no_resume", actions)

    def test_resume_expired_maintenance_clears_only_maintenance(self):
        self.write("stop_user.json", {"kind": "user", "deadline": NOW - 10})
        self.write("stop_maintenance.json",
                   {"kind": "maintenance", "deadline": NOW - 10})
        with mock.patch.object(wd, "organize_blocks_resume", lambda: False), \
             mock.patch.object(wd, "adb_device_ok", lambda: True), \
             mock.patch.object(wd, "task_state_active", lambda now=None: None), \
             mock.patch.object(wd, "cfg", lambda: {"runner_task": "FudaiRunner"}), \
             mock.patch.object(wd.subprocess, "run",
                               lambda *a, **k: mock.Mock(returncode=0)):
            actions = []
            self.assertTrue(REAL_RESUME_TASK(actions, now=NOW))
        # Codex返修: 维护文件无task_id, 过期清理按任务号复核拒绝删除
        # (旧断言期望删掉是错的); 已过期不挡拉起, 文件保留待人工核。
        self.assertTrue(self.exists("stop_maintenance.json"))
        self.assertTrue(self.exists("stop_user.json"))  # 永不删用户文件
        self.assertIn("expired_stop_kept_not_cleared", actions)


class TestHandleStuckOff(WdBase):
    def setUp(self):
        super().setUp()
        self.enabled = False

    def test_old_stuck_force_stops(self):
        self.ocr_text = "设置页面"
        self.assertTrue(wd.handle_stuck("t", "设置页面"))
        self.assertTrue(any("force-stop" in str(c) for c in self.adb_calls))


class TestHandleStuckDual(WdBase):
    def test_guarding_unresponsive_record_only(self):
        self.write("possibly_joined.json",
                   {"state": "joined", "room": "房A", "draw_epoch": NOW + 300})
        self.ocr_text = UNRESPONSIVE
        self.assertFalse(wd.handle_stuck("t", UNRESPONSIVE, now=NOW))
        self.assertEqual(self.adb_calls, [])
        self.assertEqual(self.req_calls, [])  # 守房不碰手机, 连返回键都不按
        events = self.force_events()
        self.assertEqual(len(events), 1)
        self.assertFalse(events[0]["close_douyin"])

    def test_post_draw_cleanup_unfinished_protected(self):
        self.write("possibly_joined.json",
                   {"state": "joined", "room": "房A", "draw_epoch": NOW - 5,
                    "cleanup_done": False})
        self.assertFalse(wd.handle_stuck("t", UNRESPONSIVE, now=NOW))
        self.assertEqual(self.adb_calls, [])

    def test_corrupt_guard_default_protected(self):
        self.write("possibly_joined.json", "{损坏")
        self.assertFalse(wd.handle_stuck("t", UNRESPONSIVE, now=NOW))
        self.assertEqual(self.adb_calls, [])
        self.assertEqual(self.req_calls, [])

    def test_stop_active_record_only(self):
        self.write("stop_user.json", {"kind": "user"})
        self.assertFalse(wd.handle_stuck("t", UNRESPONSIVE, now=NOW))
        self.assertEqual(self.adb_calls, [])
        self.assertEqual(self.req_calls, [])

    def test_unresponsive_no_guard_force_stops_path1(self):
        # Codex返修: 路径一是点"关闭应用", 不是adb force-stop(旧断言错);
        # 重开后须导航我→关注→直播中证明, feed/live不算。
        self.ocr_text = UNRESPONSIVE
        with mock.patch.object(wd, "_navigate_following_live",
                               lambda actions: True):
            self.assertTrue(wd.handle_stuck("t", UNRESPONSIVE, now=NOW))
        self.assertFalse(any("force-stop" in str(c) for c in self.adb_calls))
        self.assertTrue(any("/tap" in str(c) for c in self.req_calls))
        events = self.force_events()
        self.assertTrue(events[-1]["close_douyin"])
        self.assertEqual(events[-1]["path"], "unresponsive")

    def test_readable_unknown_page_no_close(self):
        self.ocr_text = "设置 通知 隐私"
        self.assertFalse(wd.handle_stuck("t", self.ocr_text, now=NOW))
        self.assertEqual(self.adb_calls, [])
        self.assertEqual(wd._load_unreadable_streak(), 0)

    def test_coupon_no_close(self):
        self.ocr_text = "优惠券 立即使用"
        self.assertFalse(wd.handle_stuck("t", self.ocr_text, now=NOW))
        self.assertEqual(self.adb_calls, [])

    def test_list_page_no_close_no_count(self):
        self.ocr_text = "首页 推荐 直播中"
        wd._save_unreadable_streak(2)
        wd.handle_stuck("t", self.ocr_text, now=NOW)
        self.assertEqual(self.adb_calls, [])
        self.assertEqual(wd._load_unreadable_streak(), 0)

    def test_unreadable_three_independent_failures_path2(self):
        # Codex返修: 空帧(无画面)不算真读不清(旧断言用空文本计数是错的);
        # 有画面认不出页面才累计。
        self.ocr_text = ""
        self.assertFalse(wd.handle_stuck("t", "", now=NOW))
        self.assertEqual(wd._load_unreadable_streak(), 0)
        self.ocr_text = "模糊字块 认不出页面"
        self.assertFalse(wd.handle_stuck("t", self.ocr_text, now=NOW))
        self.assertEqual(wd._load_unreadable_streak(), 1)
        self.assertFalse(wd.handle_stuck("t", self.ocr_text, now=NOW + 200))
        self.assertEqual(wd._load_unreadable_streak(), 2)
        self.assertEqual(self.adb_calls, [])
        with mock.patch.object(wd, "_navigate_following_live",
                               lambda actions: True):
            wd.handle_stuck("t", self.ocr_text, now=NOW + 400)
        self.assertTrue(any("force-stop" in str(c) for c in self.adb_calls))
        self.assertEqual(wd._load_unreadable_streak(), 0)
        self.assertEqual(self.force_events()[-1]["path"], "unreadable_3")

    def test_unreadable_guarding_never_closes(self):
        self.write("possibly_joined.json",
                   {"state": "unknown", "room": "房A", "draw_epoch": 0})
        wd._save_unreadable_streak(2)
        self.ocr_text = "模糊字块 认不出页面"
        self.assertFalse(wd.handle_stuck("t", self.ocr_text, now=NOW))
        self.assertEqual(self.adb_calls, [])


class TestFailureRate(WdBase):
    def _actions_file(self, rows):
        today = f"{datetime.datetime.now():%Y%m%d}"
        path = os.path.join(self.logs, f"actions-{today}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def test_batch2_counts_structured_events_not_text(self):
        now = datetime.datetime.now().timestamp()
        ts = datetime.datetime.fromtimestamp(now).astimezone().isoformat()
        # 结果文字含强停但结构化事件只有2次真关 -> forcestop=2不误数
        self._actions_file([
            {"ts_end": ts, "action": "退房", "result": "没有强停, 延后强停"},
            {"ts_end": ts, "action": "通道断恢复", "result": "守房不强停抖音"},
            {"ts_end": ts, "action": "退房", "result": "强停抖音升级"},
        ])
        today = f"{datetime.datetime.now():%Y%m%d}"
        with open(os.path.join(self.logs, f"force-stop-events-{today}.jsonl"), "w") as f:
            for i in range(2):
                # Codex返修: 只数实际执行(executed), 决定预记不计数。
                f.write(json.dumps({"ts_epoch": now, "close_douyin": True,
                                    "executed": True}) + "\n")
            f.write(json.dumps({"ts_epoch": now, "close_douyin": True,
                                "executed": False}) + "\n")
            f.write(json.dumps({"ts_epoch": now, "close_douyin": False}) + "\n")
        out = wd.failure_rate_check(now=now)
        self.assertEqual(out["forcestop"], 2)

    def test_off_counts_text_old_way(self):
        self.enabled = False
        now = datetime.datetime.now().timestamp()
        ts = datetime.datetime.fromtimestamp(now).astimezone().isoformat()
        self._actions_file([
            {"ts_end": ts, "action": "退房", "result": "强停抖音升级"},
        ])
        out = wd.failure_rate_check(now=now)
        self.assertEqual(out["forcestop"], 1)


if __name__ == "__main__":
    unittest.main()
