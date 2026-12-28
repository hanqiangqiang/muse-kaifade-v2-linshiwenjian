# -*- coding: utf-8 -*-
"""子任务H maint接线离线测试: 2.1停令双文件写入侧。
临时目录写停令文件 + 假时钟(now参数) + 桩(controller/runner_pids/schtasks/launch)。
开关关=旧单文件行为, 开=stop_user.json/stop_maintenance.json互不覆盖。
Run: python3 -m unittest tests.test_wired_maint (from batch-wired/)
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import maint

REAL_BATCH_ENABLED = maint._batch_enabled

NOW = 1_800_000_000.0


class MaintBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = self.tmp.name
        self.enabled = True
        self.launched = []
        patches = [
            mock.patch.object(maint, "STATE", self.state),
            mock.patch.object(maint, "_batch_enabled",
                              lambda n: self.enabled and n == 2),
            mock.patch.object(maint, "controller_available", lambda: True),
            mock.patch.object(maint, "runner_pids", lambda: []),
            mock.patch.object(maint, "_launch_runner",
                              lambda task_id=None: self.launched.append(task_id) or 0),
            mock.patch.object(maint.subprocess, "run",
                              lambda *a, **k: mock.Mock(returncode=0, stderr=b"")),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, obj):
        path = os.path.join(self.state, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
        return path

    def read(self, name):
        with open(os.path.join(self.state, name), encoding="utf-8") as f:
            return json.load(f)

    def exists(self, name):
        return os.path.exists(os.path.join(self.state, name))


class TestSwitchOffOldBehavior(MaintBase):
    def setUp(self):
        super().setUp()
        self.enabled = False

    def test_pause_writes_legacy_stop_only(self):
        self.assertEqual(maint.pause(600, now=NOW), 0)
        self.assertTrue(self.exists("stop"))
        self.assertEqual(self.read("stop")["kind"], "maintenance")
        self.assertFalse(self.exists("stop_maintenance.json"))
        self.assertFalse(self.exists("stop_user.json"))

    def test_user_stop_overwrites_legacy_and_resume_user(self):
        maint.pause(600, now=NOW)
        self.assertEqual(maint.user_stop("停", now=NOW), 0)
        self.assertEqual(self.read("stop")["kind"], "user")  # 旧行为覆盖
        self.assertEqual(maint.resume(now=NOW), 2)            # 普通resume不解除
        self.assertEqual(maint.resume(user=True, now=NOW), 0)
        self.assertFalse(self.exists("stop"))
        self.assertEqual(len(self.launched), 1)


class TestDualFiles(MaintBase):
    def test_pause_writes_maintenance_only(self):
        self.assertEqual(maint.pause(600, now=NOW), 0)
        self.assertTrue(self.exists("stop_maintenance.json"))
        self.assertFalse(self.exists("stop"))
        self.assertFalse(self.exists("stop_user.json"))
        meta = self.read("stop_maintenance.json")
        self.assertEqual(meta["kind"], "maintenance")
        self.assertTrue(meta["task_id"])

    def test_user_then_pause_maintenance_resume_keeps_user_stop(self):
        self.assertEqual(maint.user_stop("停今晚", condition="今晚不抽", now=NOW), 0)
        user_before = self.read("stop_user.json")
        self.assertEqual(maint.pause(600, now=NOW), 0)
        self.assertEqual(self.read("stop_user.json"), user_before)  # 不覆盖
        task_id = self.read("stop_maintenance.json")["task_id"]
        # 维护解除不解除用户停令, 不拉起
        self.assertEqual(maint.resume(task_id=task_id, now=NOW + 10), 2)
        self.assertFalse(self.exists("stop_maintenance.json"))
        self.assertEqual(self.read("stop_user.json"), user_before)
        self.assertEqual(self.launched, [])
        # 用户解除后才拉起
        self.assertEqual(maint.resume(user=True, now=NOW + 20), 0)
        self.assertFalse(self.exists("stop_user.json"))
        self.assertEqual(len(self.launched), 1)

    def test_pause_then_user_stop_user_resume_keeps_maintenance(self):
        maint.pause(600, now=NOW)
        maint_before = self.read("stop_maintenance.json")
        self.assertEqual(maint.user_stop("停1小时", duration_s=3600, now=NOW), 0)
        self.assertEqual(self.read("stop_maintenance.json"), maint_before)
        self.assertEqual(maint.resume(user=True, now=NOW + 10), 2)  # 维护还在不拉起
        self.assertFalse(self.exists("stop_user.json"))
        self.assertTrue(self.exists("stop_maintenance.json"))
        self.assertEqual(self.launched, [])
        task_id = maint_before["task_id"]
        self.assertEqual(maint.resume(task_id=task_id, now=NOW + 20), 0)
        self.assertEqual(len(self.launched), 1)

    def test_stale_resume_task_refused(self):
        maint.pause(600, now=NOW)
        self.assertEqual(maint.resume(task_id="old-task", now=NOW), 2)
        self.assertTrue(self.exists("stop_maintenance.json"))
        self.assertEqual(self.launched, [])

    def test_user_stop_scope_unclear_asks_no_file(self):
        self.assertEqual(maint.user_stop("暂停抽奖", now=NOW), 2)
        self.assertFalse(self.exists("stop_user.json"))
        self.assertFalse(self.exists("stop"))

    def test_user_stop_scopes(self):
        maint.user_stop("停", duration_s=1800, now=NOW)
        meta = self.read("stop_user.json")
        self.assertEqual(meta["scope"], "stop_until")
        self.assertIn("deadline", meta)
        maint.user_stop("停", generic_pause=True, phone_clear=True,
                        next_golden_epoch=NOW + 7200, now=NOW)
        self.assertEqual(self.read("stop_user.json")["scope_reason"],
                         "generic_pause_phone_clear_until_next_golden")
        maint.user_stop("停", condition="explicit_user_resume", now=NOW)
        meta = self.read("stop_user.json")
        self.assertEqual(meta["condition"], "explicit_user_resume")
        self.assertNotIn("deadline", meta)

    def test_user_stop_deadline_expired_maintenance_resume_launches(self):
        maint.user_stop("停10分钟", duration_s=600, now=NOW)
        maint.pause(600, now=NOW)
        task_id = self.read("stop_maintenance.json")["task_id"]
        self.assertEqual(maint.resume(task_id=task_id, now=NOW + 601), 0)
        self.assertEqual(len(self.launched), 1)


class TestLegacyMigration(MaintBase):
    def test_legacy_user_migrates_on_pause(self):
        self.write("stop", {"kind": "user", "reason": "旧停令"})
        maint.pause(600, now=NOW)
        self.assertFalse(self.exists("stop"))
        self.assertEqual(self.read("stop_user.json")["reason"], "旧停令")
        self.assertTrue(self.exists("stop_maintenance.json"))
        # 维护解除后用户停令仍在
        task_id = self.read("stop_maintenance.json")["task_id"]
        self.assertEqual(maint.resume(task_id=task_id, now=NOW), 2)
        self.assertTrue(self.exists("stop_user.json"))

    def test_legacy_maintenance_migrates_on_user_stop(self):
        self.write("stop", {"kind": "maintenance", "task_id": "m1",
                            "deadline": NOW + 600})
        maint.user_stop("停", condition="今晚不抽", now=NOW)
        self.assertFalse(self.exists("stop"))
        self.assertEqual(self.read("stop_maintenance.json")["task_id"], "m1")
        self.assertTrue(self.exists("stop_user.json"))

    def test_legacy_maintenance_resume(self):
        self.write("stop", {"kind": "maintenance", "task_id": "m1",
                            "deadline": NOW + 600})
        self.assertEqual(maint.resume(task_id="m1", now=NOW), 0)
        self.assertFalse(self.exists("stop"))
        self.assertFalse(self.exists("stop_maintenance.json"))
        self.assertEqual(len(self.launched), 1)

    def test_corrupt_legacy_resume_refused_and_kept(self):
        self.write("stop", "{损坏")
        self.assertEqual(maint.resume(now=NOW), 2)
        self.assertTrue(self.exists("stop"))
        self.assertEqual(self.launched, [])

    def test_corrupt_legacy_not_deleted_by_pause(self):
        self.write("stop", "{损坏")
        maint.pause(600, now=NOW)
        self.assertTrue(self.exists("stop"))  # 损坏证据保留, 默认不拉起
        self.assertTrue(self.exists("stop_maintenance.json"))

    def test_corrupt_dual_resume_refused(self):
        self.write("stop_user.json", "{损坏")
        self.assertEqual(maint.resume(user=True, now=NOW), 2)
        self.assertTrue(self.exists("stop_user.json"))
        self.assertEqual(self.launched, [])


class TestConfigReading(MaintBase):
    def test_batch_enabled_reads_same_config_as_runner(self):
        cfg_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(cfg_dir, ignore_errors=True))
        with mock.patch.object(maint, "HERE", cfg_dir):
            self.assertFalse(REAL_BATCH_ENABLED(2))  # 无config=关(与runner默认False一致)
            with open(os.path.join(cfg_dir, "config.json"), "w") as f:
                json.dump({"batch2_enabled": True}, f)
            self.assertTrue(REAL_BATCH_ENABLED(2))
            with open(os.path.join(cfg_dir, "config.json"), "w") as f:
                json.dump({"batch2_enabled": False}, f)
            self.assertFalse(REAL_BATCH_ENABLED(2))
            with open(os.path.join(cfg_dir, "config.json"), "w") as f:
                f.write("{损坏")
            self.assertFalse(REAL_BATCH_ENABLED(2))  # 读失败=关=旧行为


if __name__ == "__main__":
    unittest.main()
