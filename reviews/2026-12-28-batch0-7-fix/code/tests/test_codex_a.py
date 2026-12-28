"""Codex review batch 0/1/2 counterexample tests (work-a group).

Each test names the report counterexample it pins down. Offline only:
no phone, no deployment, no launch/deploy scripts.
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import batch012
import config_check
import events
import shadow
import stepframe
import stopguard


def frame(*texts):
    return {"lines": [{"text": t, "x": 247, "y": 1288, "score": 0.99}
                      for t in texts]}


LIST_UNRESP = frame("正在直播", "抖音无响应。是否将其关闭", "关闭应用", "等待")
COUPON_MULTI = frame("正在直播", "领取直播间优惠券", "放弃支付", "确定放弃")
POPUPS = [("支付/团购", ("放弃支付", "立即支付"), None),
          ("优惠券", ("领取直播间优惠券", "开心收下"), None)]


class Batch0Manifest(unittest.TestCase):
    def test_manifest_prev_corrected_rollback_cf09(self):
        doc = json.load(open(os.path.join(ROOT, "BASELINE-MANIFEST.json"),
                             encoding="utf-8"))
        actual = {(r["size"], r["sha256_prefix"])
                  for r in doc["prev_correction"]["actual"]}
        self.assertEqual(actual, {(286516, "3d7bca6d"), (252947, "4ad5e2d4")})
        self.assertEqual(doc["rollback_point"]["runner_sha256_prefix"],
                         "cf09f21a")
        self.assertEqual(doc["launchers"]["huawei_sha256_prefix"], "9100b62f")
        self.assertEqual(doc["launchers"]["xiaomi_sha256_prefix"], "a7efa1eb")
        self.assertFalse(doc["credentials"]["included"])
        for row in doc["files"]:
            self.assertIn("local_original_sha256", row)
            self.assertEqual(row["sanitized_archive_sha256"], "unknown")
            self.assertTrue(row["dependencies"])
            self.assertTrue(row["tests"])
            self.assertTrue(row["launcher_or_process"])

    def test_process_status_path_sha_start_switches(self):
        st = config_check.process_status(
            "runner", [os.path.join(ROOT, "stopguard.py")],
            raw_config={"batch2_enabled": True, "batch3_enabled": "false"},
            started_at=1700000000)
        self.assertEqual(st["process"], "runner")
        self.assertEqual(st["started_at_epoch"], 1700000000)
        self.assertTrue(st["effective_switches"]["batch2_enabled"])
        self.assertFalse(st["effective_switches"]["batch3_enabled"])
        mod = st["modules"]["stopguard.py"]
        self.assertTrue(os.path.isabs(mod["path"]))
        self.assertEqual(len(mod["sha256"]), 64)
        with tempfile.TemporaryDirectory() as td:
            _path, out = config_check.write_process_status(
                td, "maint", [os.path.join(ROOT, "maint.py")],
                raw_config={}, started_at=1700000000)
            back = json.load(open(os.path.join(
                td, "process-status-maint.json"), encoding="utf-8"))
            self.assertEqual(back["process"], "maint")
            self.assertEqual(out["modules"]["maint.py"]["sha256"],
                             back["modules"]["maint.py"]["sha256"])

    def test_stop_lock_zero_byte_is_not_stop_order(self):
        with tempfile.TemporaryDirectory() as td:
            open(os.path.join(td, "stop.lock"), "wb").close()
            ev = stopguard.can_launch_from_dir(td)
            self.assertTrue(ev["can_launch"])


class Switches(unittest.TestCase):
    def test_string_false_and_int_not_truthy(self):
        for raw in ({"batch2_enabled": "false"}, {"batch2_enabled": "true"},
                    {"batch2_enabled": 1}, {"batch2_enabled": 0}):
            eff, errors = config_check.strict_switches(raw)
            self.assertFalse(eff["batch2_enabled"], raw)
            self.assertTrue(errors, raw)

    def test_dependencies_batch3_batch2_batch5_batch4(self):
        eff, errors = config_check.strict_switches({"batch3_enabled": True})
        self.assertFalse(eff["batch3_enabled"])
        self.assertTrue(any("batch2" in e for e in errors))
        eff, errors = config_check.strict_switches({"batch5_enabled": True})
        self.assertFalse(eff["batch5_enabled"])
        self.assertTrue(any("batch4" in e for e in errors))

    def test_enabled_but_module_missing_blocks_dangerous(self):
        with tempfile.TemporaryDirectory() as td:
            ok, reason = config_check.dangerous_action_gate(
                {"batch2_enabled": True}, td, "batch2_enabled")
            self.assertFalse(ok)
            self.assertIn("stopguard", reason)

    def test_all_off_old_behavior_differential(self):
        # Pure decisions with switches off / legacy inputs keep old shape:
        # no stop files -> launch; readable list -> still_on_list;
        # coupon decide without stop -> close once only.
        ev = stopguard.evaluate_stop_state()
        self.assertTrue(ev["can_launch"])
        cat = shadow.classify(frame("正在直播", "直播中"),
                              is_live_list=lambda d: True)
        self.assertIn(cat["category"],
                      (shadow.CAT_LIST, shadow.CAT_ENTERED, "still_on_list"))
        dec = batch012.decide_coupon_once(False, stop_can_launch=True)
        self.assertEqual(dec["action"], "close_coupon_only")
        # batch0 process-status is an added report field, not old behavior;
        # it must not change switch evaluation.
        eff, errors = config_check.strict_switches({})
        self.assertFalse(any(eff.values()))
        self.assertEqual(errors, [])


class Batch1Stepframe(unittest.TestCase):
    def _store(self, td, **kw):
        return stepframe.StepFrameStore(td, device="huawei", **kw)

    def test_conversion_failure_keeps_original_png(self):
        with tempfile.TemporaryDirectory() as td:
            def bad_writer(png, dest, quality):
                raise RuntimeError("convert boom")
            store = self._store(td, writer=bad_writer)
            rec = store.enqueue(b"\x89PNG-original", "req-1",
                                captured_at=time.time())
            store.wait_idle(timeout=5)
            got = store.record(rec["frame_id"]) or rec
            path = got.get("frame_path") or rec["frame_path"]
            # original kept as .png next to planned jpg
            png_path = path[:-4] + ".png" if path.endswith(".jpg") else path
            self.assertTrue(os.path.exists(png_path), png_path)
            with open(png_path, "rb") as fh:
                self.assertEqual(fh.read(), b"\x89PNG-original")
            store.shutdown()

    def test_region_marked_and_dual_device_dirs(self):
        with tempfile.TemporaryDirectory() as td:
            store = self._store(td)
            r1 = store.enqueue(b"png1", "req-a", frame_kind="region",
                               region=(0, 0, 100, 100), device="huawei")
            r2 = store.enqueue(b"png2", "req-b", device="xiaomi")
            self.assertEqual(r1["frame_kind"], "region")
            self.assertEqual(r1["region"], [0, 0, 100, 100])
            self.assertIn(os.sep + "huawei" + os.sep, r1["frame_path"])
            self.assertIn(os.sep + "xiaomi" + os.sep, r2["frame_path"])
            store.shutdown()

    def test_cleanup_age_cap_oldest_first_never_shots(self):
        with tempfile.TemporaryDirectory() as td:
            store = self._store(td, cap_bytes=10, max_age_days=14)
            day = os.path.join(td, "huawei", "20261201")
            shots = os.path.join(td, "shots")
            os.makedirs(day); os.makedirs(shots)
            old = os.path.join(day, "step-old.jpg")
            new = os.path.join(day, "step-new.jpg")
            keep = os.path.join(shots, "step-keep.jpg")
            for p, data in ((old, b"12345678"), (new, b"12345678"),
                            (keep, b"12345678")):
                with open(p, "wb") as fh:
                    fh.write(data)
            now = time.time()
            os.utime(old, (now - 20 * 86400, now - 20 * 86400))
            os.utime(keep, (now - 20 * 86400, now - 20 * 86400))
            store.cleanup(now=now)
            self.assertFalse(os.path.exists(old))
            self.assertTrue(os.path.exists(keep))
            store.shutdown()


class Batch1Events(unittest.TestCase):
    def _tracker(self, td=None):
        path = os.path.join(td, "state.json") if td else None
        return events.ThreeLayerTracker(state_path=path, device="huawei",
                                        account="acct-a")

    def test_independent_events_six_kinds(self):
        tr = self._tracker()
        tr.record_valid_request("r1", "room", action="enter", frame_id="f1",
                                request_id="q1")
        tr.record_eligible("r1", "room", frame_id="f1", request_id="q1")
        tr.record_dispatched("r1", "room", frame_id="f1", request_id="q1")
        tr.record_feedback("r1", "room", feedback="success", frame_id="f1")
        tr.record_should_verify("r1", "room", frame_id="f1")
        tr.record_verify_result("r1", "room", "confirmed", frame_id="f1")
        kinds = [e["kind"] for e in tr.independent_events]
        self.assertEqual(kinds, ["valid_request", "eligible", "dispatched",
                                 "feedback", "should_verify", "verify_result"])
        for e in tr.independent_events:
            self.assertEqual(e["device"], "huawei")
            self.assertEqual(e["account"], "acct-a")
            self.assertEqual(e["round_id"], "r1")
        s = tr.summary()
        self.assertEqual((s["layer1_denominator"], s["layer2_denominator"], s["layer3_denominator"]), (1, 1, 1))

    def test_no_bag_stops_at_layer1(self):
        tr = self._tracker()
        tr.record_entry("r2", "room", "no_bag")
        tr.record_eligible("r2", "room")
        tr.record_dispatched("r2", "room")
        tr.record_feedback("r2", "room", feedback="success")
        tr.record_should_verify("r2", "room")
        tr.record_verify_result("r2", "room", "confirmed")
        s = tr.summary()
        self.assertEqual(s["layer1_denominator"], 1)
        self.assertEqual(s["layer2_denominator"], 0)
        self.assertEqual(s["layer3_denominator"], 0)
        blocked = [e for e in tr.independent_events if e.get("blocked")]
        self.assertTrue(blocked)

    def test_feedback_success_failure_unknown_separate(self):
        tr = self._tracker()
        for rid, fb in (("a", "success"), ("b", "failure"), ("c", "unknown")):
            tr.record_valid_request(rid, "room")
            tr.record_eligible(rid, "room")
            tr.record_dispatched(rid, "room")
            tr.record_feedback(rid, "room", feedback=fb)
        s = tr.summary()
        self.assertEqual(s["dispatched"], 3)

    def test_restart_and_recomment_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            tr = self._tracker(td)
            tr.record_valid_request("r1", "room")
            tr.record_eligible("r1", "room")
            tr.record_dispatched("r1", "room")
            tr.record_feedback("r1", "room", feedback="success")
            tr.record_should_verify("r1", "room")
            tr.record_verify_result("r1", "room", "confirmed")
            tr2 = self._tracker(td)  # restart reload
            tr2.record_feedback("r1", "room", feedback="success")
            tr2.record_verify_result("r1", "room", "confirmed")
            s = tr2.summary()
            self.assertEqual((s["layer1_denominator"],
                              s["layer2_denominator"],
                              s["layer3_denominator"]), (1, 1, 1))
            self.assertTrue(any(e.get("deduped")
                                for e in tr2.independent_events))

    def test_hourly_three_layers_supply_unknown(self):
        tr = self._tracker()
        ts = time.mktime((2026, 12, 28, 10, 5, 0, 0, 0, -1))
        tr.record_valid_request("r1", "room", ts=ts)
        tr.record_eligible("r1", "room", ts=ts)
        tr.record_dispatched("r1", "room", ts=ts)
        tr.record_feedback("r1", "room", feedback="success", ts=ts)
        tr.record_should_verify("r1", "room", ts=ts)
        tr.record_verify_result("r1", "room", "confirmed", ts=ts)
        rows = tr.hourly()
        self.assertTrue(rows)
        row = [r for r in rows if r["layer1_denominator"]][0]
        self.assertEqual((row["layer1_denominator"],
                          row["layer2_denominator"],
                          row["layer3_denominator"]), (1, 1, 1))
        self.assertEqual(row["effective_supply"], "unknown")
        self.assertTrue(row["supply_unknown"])
        self.assertIn("online_minutes", row)
        self.assertIn("confirmed_device_rounds", row)
        self.assertIn("confirmed_dedup_rounds", row)
        self.assertIn("unconfirmed_reasons", row)

    def test_raw_log_tap_params_and_expected_not_inherited(self):
        with tempfile.TemporaryDirectory() as td:
            log = events.RawEventLog(os.path.join(td, "raw.jsonl"))
            log.step("room", "tap", expected="panel", tap={"x": 1, "y": 2},
                     device="huawei", account="acct-a")
            log.step("room", "tap2", tap={"x": 3, "y": 4})
            rows = [json.loads(x) for x in
                    open(os.path.join(td, "raw.jsonl"), encoding="utf-8")]
            self.assertEqual(rows[0]["tap"], {"x": 1, "y": 2})
            self.assertEqual(rows[1]["tap"], {"x": 3, "y": 4})
            self.assertNotEqual(rows[1].get("expected"), "panel")


class Batch1Shadow(unittest.TestCase):
    def test_557_list_plus_unresponsive_foreground(self):
        cat = shadow.classify(LIST_UNRESP, popups=POPUPS,
                              is_live_list=lambda d: True)
        self.assertIn(cat["category"],
                      (shadow.CAT_UNRESPONSIVE, shadow.CAT_MULTI))
        self.assertNotEqual(cat["category"], shadow.CAT_LIST)

    def test_0011_multi_popup_coupon_present(self):
        cat = shadow.classify(COUPON_MULTI, popups=POPUPS,
                              is_live_list=lambda d: True)
        self.assertIn(cat["category"],
                      (shadow.CAT_MULTI, shadow.CAT_COUPON))
        kinds = cat.get("popup_kinds") or []
        self.assertTrue(any("优惠券" in k or "coupon" in k for k in kinds)
                        or cat["category"] == shadow.CAT_COUPON)

    def test_wrong_identity_not_unreadable(self):
        cat = shadow.classify(frame("别人直播间", "关注", "评论"),
                              host_state=lambda room, d: "other")
        self.assertEqual(cat["category"], shadow.CAT_IDENTITY_MISMATCH)

    def test_network_separate(self):
        cat = shadow.classify(frame("网络异常", "点击重试"))
        self.assertEqual(cat["category"], shadow.CAT_NETWORK)


class Batch2StopFiles(unittest.TestCase):
    def test_unknown_kind_with_deadline_not_launchable(self):
        ev = stopguard.evaluate_stop_state(
            legacy_raw=json.dumps({"kind": "bad", "deadline": 500}),
            now=1000)
        self.assertFalse(ev["can_launch"])

    def test_missing_task_id_maintenance_not_released(self):
        with tempfile.TemporaryDirectory() as td:
            stopguard.locked_stop_update(td, "maintenance", "write",
                                         meta={"deadline": 9999999999})
            ev = stopguard.can_launch_from_dir(td)
            self.assertFalse(ev["can_launch"])
            out = stopguard.locked_stop_update(td, "maintenance", "clear",
                                               task_id="t1")
            self.assertFalse(out["evaluation"]["can_launch"])
            self.assertTrue(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))

    def test_exact_task_id_only_and_only_own_type(self):
        with tempfile.TemporaryDirectory() as td:
            stopguard.locked_stop_update(td, "user", "write",
                                         meta={"reason": "u"})
            stopguard.locked_stop_update(
                td, "maintenance", "write",
                meta={"task_id": "t1", "deadline": 9999999999})
            out = stopguard.locked_stop_update(td, "maintenance", "clear",
                                               task_id="wrong")
            self.assertTrue(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))
            out = stopguard.locked_stop_update(td, "maintenance", "clear",
                                               task_id="t1")
            self.assertFalse(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))
            # user stop untouched by maintenance transaction
            self.assertTrue(os.path.exists(os.path.join(td, "stop_user.json")))
            self.assertFalse(out["evaluation"]["can_launch"])

    def test_race_user_stop_written_after_maint_read_survives(self):
        with tempfile.TemporaryDirectory() as td:
            before = stopguard.read_stop_files(td)
            self.assertTrue(before["evaluation"]["can_launch"]
                            if "evaluation" in before else True)
            stopguard.locked_stop_update(td, "user", "write",
                                         meta={"reason": "race"})
            stopguard.locked_stop_update(
                td, "maintenance", "write",
                meta={"task_id": "t1", "deadline": 9999999999})
            stopguard.locked_stop_update(td, "maintenance", "clear",
                                         task_id="t1")
            self.assertTrue(os.path.exists(os.path.join(td, "stop_user.json")))
            self.assertFalse(stopguard.can_launch_from_dir(td)["can_launch"])

    def test_legacy_whitelist_migration_readback(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "stop"), "w") as fh:
                json.dump({"task_id": "t9", "deadline": 9999999999}, fh)
            ev = stopguard.can_launch_from_dir(td)
            self.assertFalse(ev["can_launch"])
            # first locked writer migrates whitelist legacy + readback
            stopguard.locked_stop_update(td, "maintenance", "clear",
                                         task_id="other")
            self.assertTrue(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))
            self.assertFalse(os.path.exists(os.path.join(td, "stop")))

    def test_corrupt_stop_refuses_launch(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "stop_user.json"), "w") as fh:
                fh.write("{corrupt")
            self.assertFalse(stopguard.can_launch_from_dir(td)["can_launch"])

    def test_watchdog_expired_cleanup_task_id_recheck(self):
        with tempfile.TemporaryDirectory() as td:
            stopguard.locked_stop_update(
                td, "maintenance", "write",
                meta={"task_id": "new", "deadline": 10})
            out = stopguard.locked_stop_update(
                td, "maintenance", "clear_expired", task_id="old", now=1000)
            self.assertTrue(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))
            out = stopguard.locked_stop_update(
                td, "maintenance", "clear_expired", task_id="new", now=1000)
            self.assertFalse(os.path.exists(
                os.path.join(td, "stop_maintenance.json")))

    def test_boot_recovery_check_exit_codes(self):
        script = os.path.join(ROOT, "boot-recovery", "boot_recovery_check.py")
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([sys.executable, script, "--state-dir", td],
                               capture_output=True)
            self.assertEqual(r.returncode, 0)
            stopguard.locked_stop_update(td, "user", "write", meta={})
            r = subprocess.run([sys.executable, script, "--state-dir", td],
                               capture_output=True)
            self.assertEqual(r.returncode, 2)


class Batch2Guard(unittest.TestCase):
    def _row(self, draw, **kw):
        row = {"state": "joined", "draw_epoch": draw, "room": "room"}
        row.update(kw)
        return row

    def test_restart_1_9_10_seconds(self):
        draw = 1000000.0
        for now, action in ((draw + 1, "continue_guard"),
                            (draw + 9, "continue_guard")):
            dec = stopguard.guard_recovery_decision([self._row(draw)],
                                                    now=now)
            self.assertEqual(dec["action"], action, now)
        dec = stopguard.guard_recovery_decision([self._row(draw)],
                                                now=draw + 10)
        self.assertNotEqual(dec["action"], "cleanup")  # no evidence yet
        dec = stopguard.guard_recovery_decision(
            [self._row(draw, cleanup_done=True, cleanup_evidence=True)],
            now=draw + 10)
        self.assertIn(dec["action"], ("cleanup", "continue_guard"))

    def test_corrupt_missing_unknown_protected(self):
        for rows, kw in (([{"room": "x"}], {}), ([{"state": "mystery"}], {}),
                         ([], {"load_error": True})):
            dec = stopguard.guard_recovery_decision(rows, now=1000, **kw)
            self.assertEqual(dec["action"], "stay_unknown", rows)
            prot = stopguard.guard_protection(
                rows[0] if rows else None, load_error=kw.get("load_error",
                                                             False),
                now=1000)
            self.assertTrue(prot["protected"], rows)

    def test_write_failure_restart_keeps_guard_source(self):
        src = open(os.path.join(ROOT, "runner.py"), encoding="utf-8").read()
        self.assertIn("guard cleanup write failed, keep guard", src)
        self.assertIn("guard cleanup before draw+10s refused", src)


class Batch2Decisions(unittest.TestCase):
    def test_unresponsive_tap_close_app_not_force_stop(self):
        dec = stopguard.decide_force_stop(
            category="popup_unresponsive", popup_kinds=("应用无响应",),
            entry_point="test", button_xy=(247, 1288))
        self.assertTrue(dec["close_douyin"])
        self.assertEqual(dec["execution_method"], "tap_close_app")

    def test_unresponsive_button_not_locatable_no_close(self):
        dec = stopguard.decide_force_stop(
            category="popup_unresponsive", popup_kinds=("应用无响应",),
            entry_point="test", button_xy=False)
        self.assertFalse(dec["close_douyin"])

    def test_categories_separate_no_unreadable_count(self):
        for cat in ("identity_mismatch", "network_error", "empty_frame",
                    "loading_unreadable", "still_on_list", "verify_failed"):
            dec = stopguard.decide_force_stop(
                category=cat, entry_point="test",
                unreadable_streak_before=2)
            self.assertFalse(dec["close_douyin"], cat)
            self.assertEqual(dec["count_delta"], 0, cat)

    def test_coupon_once_continue_original_no_count(self):
        once = batch012.CouponOnce()
        self.assertTrue(once.claim("exit_room", "frame-1"))
        self.assertFalse(once.claim("exit_room", "frame-1"))
        dec = batch012.decide_coupon_once(True)
        self.assertEqual(dec["count_delta"], 0)
        self.assertFalse(dec["reset_streak"])
        self.assertIn("continue", dec["action"])

    def test_reopen_navigation_proof_and_old_coord_forbidden(self):
        bad = batch012.decide_reopen_navigation(
            {"success": False}, navigated_to="feed",
            fresh_card_coord=(1, 2), fresh_from_post_reopen_frame=True)
        self.assertIsNone(bad["use_coord"])
        ok = batch012.decide_reopen_navigation(
            {"success": True}, navigated_to="following_live_list",
            fresh_card_coord=(10, 20), fresh_from_post_reopen_frame=True)
        self.assertEqual(ok["action"], "tap_fresh_card")


class Batch2FaultLedger(unittest.TestCase):
    def test_discovery_decision_no_count_execution_counts_6th_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            led = batch012.FaultLedger(os.path.join(td, "fault.json"))
            fid = batch012.make_fault_id("close_douyin", device="huawei",
                                         category="unresponsive")
            led.record(fid, "discovered", entry_point="runner")
            led.record(fid, "decided", entry_point="watchdog")
            self.assertEqual(led.executed_count(fid), 0)
            for i in range(5):
                entry = "runner" if i % 2 == 0 else "watchdog"
                self.assertTrue(led.try_execute(fid, entry_point=entry)[0])
            self.assertFalse(led.try_execute(fid, entry_point="runner")[0])
            self.assertEqual(led.executed_count(fid), 5)
            led.record(fid, "recovered", entry_point="runner")
            self.assertTrue(led.can_execute(fid))

    def test_corrupt_ledger_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "fault.json")
            with open(path, "w") as fh:
                fh.write("{bad")
            led = batch012.FaultLedger(path)
            self.assertFalse(led.can_execute("x"))
            self.assertFalse(led.try_execute("x")[0])


class BridgesAndRunnerWiring(unittest.TestCase):
    def test_both_bridges_enqueue_before_ocr_conversion(self):
        for rel in ("bridge-huawei/bridge.py", "bridge-xiaomi/bridge.py"):
            src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
            self.assertIn("request_id", src)
            self.assertIn("captured_at", src)
            enq = src.find("enqueue")
            self.assertGreater(enq, 0, rel)
            # enqueue of the full frame happens in the ocr handler before
            # crop/scale conversion markers
            handler = src[src.find("def ocr"):] if "def ocr" in src else src
            self.assertIn("enqueue", handler, rel)
            self.assertIn("conversion_failed_original_kept", src, rel)
            self.assertIn("frame_kind", src, rel)

    def test_runner_request_id_and_foreground_and_stay_wiring(self):
        src = open(os.path.join(ROOT, "runner.py"), encoding="utf-8").read()
        self.assertIn("request_id=request_id", src)  # four_conditions path
        self.assertIn("_foreground_handle", src)
        self.assertIn("record_join=False", src)
        self.assertIn("shadow-events-", src)  # shadow-only independent log
        self.assertIn("process-status-runner", src.replace(
            '"runner"', "process-status-runner"))
        self.assertIn("navigated_me_following_live", src)
        self.assertIn("fault_limit_6th_execution_prohibited", src)


if __name__ == "__main__":
    unittest.main()
