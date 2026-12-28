# -*- coding: utf-8 -*-
"""Batch-2 offline proof cases, one test per spec proof item.

Run: python3 tests/test_b2.py   (from ~/workspace/batch-work/b2)
Spec: 2.1 seven cross cases; 2.2 seven exits guard/no-guard, coupon;
2.3 three cases; 2.4 coupon two paths.  Real-round / screenshot-sample
items are NOT covered here (see CHANGES.md 未验证项).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import stopguard as sg

NOW = 1_800_000_000.0
GUARD = {"state": "joined", "draw_epoch": NOW + 300}
POSSIBLY = {"state": "possibly_joined", "draw_epoch": NOW + 300}


def ev(state, now=NOW):
    return sg.evaluate_stop_state(state.get("user"), state.get("maint"),
                                  state.get("legacy"), now=now)


class Test21SevenCrossCases(unittest.TestCase):
    """2.1 证明: 交叉验证七例."""

    def test1_user_then_maintenance(self):
        s = sg.apply_user_stop({}, {"reason": "user"})
        s = sg.apply_maintenance_pause(
            s, {"task_id": "m1", "deadline": NOW + 600})
        self.assertFalse(ev(s)["can_launch"])
        s, dec = sg.apply_maintenance_resume(s, task_id="m1", now=NOW)
        self.assertTrue(dec["resume_maintenance"])
        self.assertFalse(dec["can_launch"])          # user stop survives
        self.assertFalse(ev(s)["can_launch"])
        self.assertEqual(ev(s)["blocking_kind"], "user")

    def test2_maintenance_then_user(self):
        s = sg.apply_maintenance_pause(
            {}, {"task_id": "m1", "deadline": NOW + 600})
        s = sg.apply_user_stop(s, {"reason": "user"})
        # maintenance expiry must not relaunch over the user stop
        self.assertFalse(ev(s, now=NOW + 601)["can_launch"])
        self.assertEqual(ev(s, now=NOW + 601)["blocking_kind"], "user")

    def test3_maintenance_lifted_user_still_present(self):
        s = sg.apply_maintenance_pause(
            sg.apply_user_stop({}, {}),
            {"task_id": "m1", "deadline": NOW + 60})
        s, dec = sg.apply_maintenance_resume(s, task_id="m1", now=NOW + 61)
        self.assertFalse(dec["can_launch"])
        # only explicit user resume lifts it; maintenance file untouched
        s = sg.apply_user_resume(s)
        self.assertTrue(ev(s, now=NOW + 61)["can_launch"])

    def test4_stale_resume_task_late(self):
        s = sg.apply_maintenance_pause(
            {}, {"task_id": "new-task", "deadline": NOW + 600})
        s2, dec = sg.apply_maintenance_resume(s, task_id="old-task", now=NOW)
        self.assertFalse(dec["resume_maintenance"])
        self.assertFalse(ev(s2)["can_launch"])       # new pause not lifted
        # stale resume also cannot lift a user stop added meanwhile
        s = sg.apply_user_stop(s, {})
        s2, dec = sg.apply_maintenance_resume(s, task_id="old-task", now=NOW)
        self.assertFalse(ev(s2)["can_launch"])

    def test5_user_extends_pause(self):
        s = sg.apply_user_stop({}, {"deadline": NOW + 600})
        s = sg.apply_maintenance_pause(
            s, {"task_id": "m1", "deadline": NOW + 300})
        s = sg.extend_user_stop(s, new_deadline=NOW + 3600, now=NOW)
        s, dec = sg.apply_maintenance_resume(s, task_id="m1", now=NOW + 301)
        self.assertFalse(dec["can_launch"])
        self.assertFalse(ev(s, now=NOW + 601)["can_launch"])   # extended
        self.assertTrue(ev(s, now=NOW + 3601)["can_launch"])   # then expires

    def test6_computer_restart(self):
        for state, can in [
                (sg.apply_user_stop({}, {}), False),
                (sg.apply_maintenance_pause(
                    {}, {"task_id": "m", "deadline": NOW + 60}), False),
                ({}, True)]:
            self.assertEqual(sg.simulate_restart(state, now=NOW)["can_launch"],
                             can)

    def test7_corrupt_stop_file(self):
        for raw in ("{not json", "", "[]", '{"kind": "weird"}'):
            state = {"legacy": raw}
            r = ev(state)
            self.assertFalse(r["can_launch"], raw)
            self.assertTrue(r["corrupt"] and r["record"], raw)
        # corrupt dual file blocks even with the other file clean
        r = sg.evaluate_stop_state(user_raw="{broken", maint_raw=None, now=NOW)
        self.assertFalse(r["can_launch"])
        # corrupt file: maintenance resume must not relaunch
        dec = sg.decide_maintenance_resume(r, task_id="m1", now=NOW)
        self.assertFalse(dec["can_launch"])

    def test_legacy_migration_compat(self):
        # old single-file formats still read the watchdog way
        self.assertEqual(ev({"legacy": {"kind": "user"}})["blocking_kind"],
                         "user")
        r = ev({"legacy": {"kind": "maintenance", "task_id": "m",
                           "deadline": NOW + 60}})
        self.assertEqual(r["blocking_kind"], "maintenance")
        self.assertTrue(ev({"legacy": {"kind": "maintenance",
                                       "deadline": NOW - 1}})["can_launch"])
        # deadline/task_id without kind = maintenance (old watchdog rule)
        self.assertEqual(ev({"legacy": {"task_id": "m",
                                        "deadline": NOW + 60}}
                            )["blocking_kind"], "maintenance")
        # dual file wins for its kind; writes plan migrates legacy away
        plan = sg.plan_stop_file_writes(
            {"user": {"kind": "user"}, "legacy": {"kind": "user"}})
        self.assertIn("delete_after_dual_write_confirmed",
                      [p["action"] for p in plan])

    def test_user_stop_scope(self):
        self.assertEqual(sg.decide_user_stop_scope(
            duration_s=1800, now=NOW)["deadline"], NOW + 1800)
        self.assertEqual(sg.decide_user_stop_scope(
            condition="tonight")["action"], "stop_until_condition")
        self.assertEqual(sg.decide_user_stop_scope(
            generic_pause=True, phone_clear=True,
            next_golden_epoch=NOW + 7200, now=NOW)["deadline"], NOW + 7200)
        self.assertEqual(sg.decide_user_stop_scope(
            generic_pause=True, phone_clear=False)["action"], "ask_user")
        self.assertEqual(sg.decide_user_stop_scope()["action"], "ask_user")


class Test22TwoPathsAndGuard(unittest.TestCase):
    """2.2 证明: 七出口守房不关 / 非守房无响应关 / 真读不清三次关 / 券不关."""

    EXITS = sg.FORCE_STOP_ENTRY_POINTS

    def test_seven_exits_never_close_while_guarding(self):
        for entry in self.EXITS:
            for cat, kw in [("popup_unresponsive", {}),
                            ("unreadable", {"unreadable_streak_before": 2})]:
                d = sg.decide_force_stop(cat, entry_point=entry,
                                         guard=GUARD, now=NOW, **kw)
                self.assertFalse(d["close_douyin"], (entry, cat))
                self.assertEqual(d["action"], "record_only_no_close")

    def test_unresponsive_closes_when_not_guarding(self):
        d = sg.decide_force_stop("popup_unresponsive", now=NOW)
        self.assertTrue(d["close_douyin"])
        self.assertEqual(d["path"], "unresponsive")
        self.assertIn("tap_close_app_never_wait", d["next_steps"])
        # foreground popup wins over a background list (1.2 order)
        d = sg.decide_force_stop("still_on_list",
                                 popup_kinds=["应用无响应"], now=NOW)
        self.assertTrue(d["close_douyin"])

    def test_true_unreadable_three_closes_two_does_not(self):
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=1,
                                 now=NOW)
        self.assertFalse(d["close_douyin"])
        self.assertEqual(d["unreadable_streak"], 2)
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 now=NOW)
        self.assertTrue(d["close_douyin"])
        self.assertEqual(d["path"], "unreadable_3")
        # same failure re-read is not an independent failure
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 independent_failure=False, now=NOW)
        self.assertFalse(d["close_douyin"])

    def test_coupon_never_closes(self):
        d = sg.decide_force_stop("popup_coupon", coupon_close_fails=5,
                                 now=NOW)
        self.assertEqual(d["action"], "close_coupon_only")
        self.assertFalse(d["close_douyin"])

    def test_list_entered_verify_panel_wait_never_close(self):
        # clearly on list: next room, no count, old list-3 exit cancelled
        d = sg.decide_force_stop("ui_unresolved_list",
                                 entry_point="list_entry_fail_3", now=NOW)
        self.assertEqual(d["action"], "go_next_room")
        self.assertTrue(d["reset_streak"])
        for cat, kw in [("entered_live_room", {}),
                         ("lock_screen", {}), ("login_page", {}),
                         ("payment_page", {}),
                         (None, {"verify_click_fails": 3}),
                         (None, {"panel_fail_streak": 2}),
                         (None, {"legit_wait": True}),
                         ("other_popup", {}), (None, {})]:
            d = sg.decide_force_stop(cat, now=NOW, **kw)
            self.assertFalse(d["close_douyin"], (cat, kw))

    def test_guard_protection_window_and_corrupt(self):
        # possibly-joined and unknown are protected too
        for g in (POSSIBLY, {"state": "unknown", "draw_epoch": 0}):
            self.assertTrue(sg.guard_protection(g, now=NOW)["protected"])
        # draw+10s cleanup: protected at +9s, free after cleanup done
        g = {"state": "joined", "draw_epoch": NOW - 9}
        self.assertTrue(sg.guard_protection(g, now=NOW)["protected"])
        g = {"state": "joined", "draw_epoch": NOW - 11,
             "cleanup_done": True}
        self.assertFalse(sg.guard_protection(g, now=NOW)["protected"])
        # cleanup explicitly unfinished past +10s: still protected
        g = {"state": "joined", "draw_epoch": NOW - 60,
             "cleanup_done": False}
        self.assertTrue(sg.guard_protection(g, now=NOW)["protected"])
        # corrupt / unreadable guard state: default do-not-close + record
        for kw in ({"load_error": True},):
            r = sg.guard_protection(now=NOW, **kw)
            self.assertTrue(r["protected"] and r["record"] and r["screenshot"])
        d = sg.decide_force_stop("popup_unresponsive",
                                 guard_load_error=True, now=NOW)
        self.assertFalse(d["close_douyin"])
        # queued (not joined) round is not guard protection
        self.assertFalse(sg.guard_protection(
            {"state": "queued", "draw_epoch": NOW + 60},
            now=NOW)["protected"])

    def test_stop_order_blocks_close_and_relaunch(self):
        stop = sg.evaluate_stop_state(user_raw={"kind": "user"}, now=NOW)
        d = sg.decide_force_stop("popup_unresponsive", stop_state=stop,
                                 now=NOW)
        self.assertFalse(d["close_douyin"])
        self.assertIn("stop_order", d["reason"])


class Test23NoSixtySecondProtection(unittest.TestCase):
    """2.3 证明三例."""

    def test1_return_round_30s_left_unreadable3_restarts(self):
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 is_return_round=True,
                                 expected_draw=NOW + 30, now=NOW)
        self.assertTrue(d["close_douyin"])

    def test2_guarding_unreadable3_no_restart(self):
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 guard=GUARD, expected_draw=NOW + 30,
                                 now=NOW)
        self.assertFalse(d["close_douyin"])

    def test3_near_round_is_the_return_round_no_defer(self):
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 is_return_round=True,
                                 expected_draw=NOW + 120,
                                 queue_draws=[NOW + 120], now=NOW)
        self.assertTrue(d["close_douyin"])
        # other near queue rounds do not block either (only joined guard does)
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 queue_draws=[NOW + 60], now=NOW)
        self.assertTrue(d["close_douyin"])
        d = sg.decide_force_stop("unreadable", unreadable_streak_before=2,
                                 guards=[GUARD], queue_draws=[NOW + 60],
                                 now=NOW)
        self.assertFalse(d["close_douyin"])   # other joined round protects

    def test_reopen_result_and_no_old_coord(self):
        self.assertIsNone(sg.decide_after_reopen(
            None, old_coord=(10, 20))["use_coord"])
        self.assertIsNone(sg.decide_after_reopen(
            sg.make_reopen_result(False), old_coord=(10, 20))["use_coord"])
        ok = sg.make_reopen_result(True, category_after="still_on_list")
        self.assertIsNone(sg.decide_after_reopen(
            ok, old_coord=(10, 20))["use_coord"])          # no fresh coord
        self.assertIsNone(sg.decide_after_reopen(
            ok, old_coord=(10, 20), fresh_coord=(10, 20),
            fresh_coord_from_post_reopen_frame=False)["use_coord"])
        r = sg.decide_after_reopen(
            ok, old_coord=(10, 20), fresh_coord=(30, 40),
            fresh_coord_from_post_reopen_frame=True)
        self.assertEqual(r["use_coord"], (30, 40))
        # return retry: kept, but never blocks restart / reuses old coord
        close = sg.decide_force_stop("unreadable",
                                     unreadable_streak_before=2, now=NOW)
        r = sg.decide_return_retry(True, force_stop_decision=close,
                                   reopen_result=ok, old_coord=(10, 20))
        self.assertEqual(r["action"],
                         "restart_first_then_retry_with_fresh_read")
        self.assertIsNone(r["after_reopen"]["use_coord"])
        self.assertEqual(sg.decide_return_retry(False)["action"], "no_retry")


class Test24CouponUnified(unittest.TestCase):
    """2.4 证明: 券弹窗两路径离线判对 (退房/返房), 其余场景同判."""

    def test_exit_and_return_paths(self):
        for ctx in ("exit_room", "return_room", "enter_room", "open_panel",
                    "verify", "navigate", "probe"):
            d = sg.decide_coupon_handling(ctx, coupon_close_fails=2,
                                          unreadable_streak_before=1,
                                          now=NOW)
            self.assertEqual(d["action"], "close_coupon_only", ctx)
            self.assertFalse(d["close_douyin"], ctx)
            self.assertEqual(d["count_delta"], 0, ctx)      # 不计数
            self.assertFalse(d["reset_streak"], ctx)        # 不清零
            self.assertEqual(d["unreadable_streak"], 1, ctx)
            self.assertIn("continue_original_action", d["next_steps"])

    def test_coupon_under_stop_order_not_operated(self):
        stop = sg.evaluate_stop_state(user_raw={"kind": "user"}, now=NOW)
        d = sg.decide_coupon_handling("exit_room", stop_state=stop, now=NOW)
        self.assertEqual(d["action"], "record_only_no_close")
        self.assertFalse(d["close_douyin"])

    def test_coupon_while_guarding_closes_coupon_only(self):
        d = sg.decide_coupon_handling("exit_room", guard=GUARD, now=NOW)
        self.assertEqual(d["action"], "close_coupon_only")
        self.assertFalse(d["close_douyin"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules["__main__"])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("PASS %d/%d" % (result.testsRun - len(result.failures)
                          - len(result.errors), result.testsRun))
    sys.exit(0 if result.wasSuccessful() else 1)
