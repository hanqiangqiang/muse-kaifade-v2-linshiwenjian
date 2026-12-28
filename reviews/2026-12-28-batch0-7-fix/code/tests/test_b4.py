# -*- coding: utf-8 -*-
"""第4批离线测试: 规格 4.1-4.5 证明栏逐条变可运行用例。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from entry import (  # noqa: E402
    EntrySession, simulate_entry, IdentityContext, identity_decision,
    exact_name_match, title_matches_card, queue_identity_record,
    return_card_matches, LogicalReadBudget, ReadRetryGate, run_logical_read,
    ProbeTimer, probe_decision, UnconfirmedTracker, verify_tap_diagnostic)

T0 = 1000.0


class Test41Entry(unittest.TestCase):
    def test_tap_offsets_0_3_6_9_max4(self):
        s = EntrySession(T0)
        for off in (0, 3, 6, 9):
            d = s.tap_decision(T0 + off)
            self.assertEqual(d["action"], "tap")
            self.assertTrue(s.can_emit_tap(T0 + off))
            s.consume_slot(tapped=True)
        self.assertEqual(s.taps_done, 4)
        self.assertEqual(s.tap_decision(T0 + 10)["action"], "no_slots_left")

    def test_no_tap_at_or_after_12_emit_check(self):
        # 读屏慢 13/18 秒仍点按的旧问题: 发出前检查到 12 不发
        s = EntrySession(T0)
        s.consume_slot(tapped=True)
        self.assertFalse(s.can_emit_tap(T0 + 12))
        self.assertFalse(s.can_emit_tap(T0 + 13))
        self.assertFalse(s.can_emit_tap(T0 + 18))
        self.assertTrue(s.can_emit_tap(T0 + 3))

    def test_missed_slot_no_catchup(self):
        s = EntrySession(T0)
        s.consume_slot(tapped=True)          # 0 秒格已点
        d = s.tap_decision(T0 + 6.5)         # 3 秒格已错过
        self.assertEqual(d["action"], "missed_no_catchup")
        s.consume_slot(tapped=False)
        self.assertEqual(s.tap_decision(T0 + 6.5)["action"], "tap")  # 6 秒格

    def test_slow_ocr_5s_frame_list_taps_within_12_max4(self):
        # 证明栏: 离线模拟识图 5 秒一帧全程列表, 点按不超 12 秒、总数不超 4
        frames = [(T0, "list"), (T0 + 5, "list"), (T0 + 10, "list"),
                  (T0 + 15, "list"), (T0 + 20, "list")]
        taps, decisions = simulate_entry(T0, frames)
        self.assertTrue(all(t - T0 < 12 for t in taps))
        self.assertLessEqual(len(taps), 4)
        self.assertEqual(decisions[-1]["action"], "exit_list_next")
        self.assertEqual(decisions[-1]["count_unreadable"], 0)

    def test_list_at_12_go_next_no_unreadable(self):
        s = EntrySession(T0)
        d = s.frame_decision("list", T0 + 12)
        self.assertEqual(d["action"], "exit_list_next")
        self.assertEqual(d["count_unreadable"], 0)

    def test_card_gone_no_old_coord(self):
        s = EntrySession(T0)
        d = s.frame_decision("list", T0 + 3, card_present=False)
        self.assertEqual(d["action"], "exit_list_next")
        self.assertEqual(d["reason"], "card_gone_no_old_coord")

    def test_unknown_reread_to_25_not_early_exit(self):
        # 陈伯 23:36 加载连续帧不提前退出 (抽象回放)
        s = EntrySession(T0)
        for t in (3, 6, 9, 12, 18, 24):
            d = s.frame_decision("unknown", T0 + t)
            self.assertEqual(d["action"], "reread")
            self.assertFalse(d["tap"])
            self.assertEqual(d["count_unreadable"], 0)
        d = s.frame_decision("unknown", T0 + 25)
        self.assertEqual(d["action"], "exit_unreadable")
        self.assertEqual(d["count_unreadable"], 1)

    def test_unreadable_counted_once_per_entry(self):
        s = EntrySession(T0)
        d1 = s.frame_decision("unknown", T0 + 25)
        d2 = s.frame_decision("unknown", T0 + 26)
        self.assertEqual(d1["count_unreadable"] + d2["count_unreadable"], 1)

    def test_entered_during_reread_continues(self):
        s = EntrySession(T0)
        self.assertEqual(s.frame_decision("loading", T0 + 13)["action"],
                         "reread")
        self.assertEqual(s.frame_decision("entered", T0 + 20)["action"],
                         "continue_entered")

    def test_late_result_after_25_no_old_action(self):
        # 25.564 秒样本: 迟到结果不得驱动旧动作
        s = EntrySession(T0)
        self.assertTrue(s.is_stale_result(T0 + 25.564))
        d = s.frame_decision("entered", T0 + 25.564)
        self.assertEqual(d["action"], "stale_no_action")

    def test_blur_10s_from_first_seen(self):
        s = EntrySession(T0)
        d = s.frame_decision("blur", T0 + 2)
        self.assertEqual(d["action"], "reread")
        self.assertEqual(d["deadline"], T0 + 12)   # 2+10 < 25
        self.assertEqual(s.frame_decision("blur", T0 + 11)["action"],
                         "reread")
        d = s.frame_decision("blur", T0 + 12)
        self.assertEqual(d["action"], "exit_unreadable")
        self.assertEqual(d["count_unreadable"], 1)

    def test_blur_total_25_cap_whichever_first(self):
        s = EntrySession(T0)
        s.frame_decision("blur", T0 + 20)          # 20+10=30 > 25
        self.assertEqual(s.blur_deadline(), T0 + 25)
        self.assertEqual(s.frame_decision("blur", T0 + 24)["action"],
                         "reread")
        self.assertEqual(s.frame_decision("blur", T0 + 25)["action"],
                         "exit_unreadable")

    def test_blur_first_seen_not_reset_by_later_frames(self):
        s = EntrySession(T0)
        s.frame_decision("blur", T0 + 1)
        s.frame_decision("blur", T0 + 5)
        self.assertEqual(s.blur_deadline(), T0 + 11)

    def test_blur_clears_to_entered_or_list_within_limit(self):
        s = EntrySession(T0)
        s.frame_decision("blur", T0 + 2)
        self.assertEqual(s.frame_decision("entered", T0 + 8)["action"],
                         "continue_entered")
        s2 = EntrySession(T0)
        s2.frame_decision("blur", T0 + 2)
        d = s2.frame_decision("list", T0 + 13)     # 上限内明确列表去下一间
        # 13>=12 停点去下一间; 模糊截止 12 已过则记读不清 —— 此处 2+10=12
        self.assertIn(d["action"], ("exit_list_next", "exit_unreadable"))
        s3 = EntrySession(T0)
        s3.frame_decision("blur", T0 + 5)          # 截止 15
        d = s3.frame_decision("list", T0 + 13)     # 上限内列表不计真读不清
        self.assertEqual(d["action"], "exit_list_next")
        self.assertEqual(d["count_unreadable"], 0)

    def test_remaining_budget_for_ocr(self):
        s = EntrySession(T0)
        self.assertEqual(s.remaining_budget(T0 + 20), 5)
        s.frame_decision("blur", T0 + 2)
        self.assertEqual(s.remaining_budget(T0 + 10), 2)
        self.assertEqual(s.remaining_budget(T0 + 99), 0)

    def test_wrong_stops_no_unreadable(self):
        s = EntrySession(T0)
        d = s.frame_decision("wrong", T0 + 3)
        self.assertEqual(d["action"], "exit_wrong")
        self.assertEqual(d["count_unreadable"], 0)


class Test42Identity(unittest.TestCase):
    def test_liunanxi_title_card_actual_followed(self):
        # 找潮爸老刘点进刘南希: 实际已关注按实际记账, 原轮错过/再找, 不继承
        ctx = IdentityContext(queue_target="潮爸老刘", actual_host="刘南希",
                              list_alias="刘南希标题")
        d = identity_decision(ctx, {"刘南希": True, "潮爸老刘": True})
        self.assertEqual(d["action"], "continue_actual")
        self.assertEqual(d["accounting_room"], "刘南希")
        self.assertEqual(d["original_disposition"], "missed_or_refind")
        self.assertFalse(d["inherit_draw"] or d["inherit_claim"]
                         or d["inherit_join"] or d["inherit_pay"])

    def test_date_prefix_alias_finds_card_actual_same(self):
        rec = queue_identity_record("潮爸老刘", alias="12月15日潮爸老刘")
        self.assertTrue(return_card_matches("12月15日潮爸老刘", rec))
        self.assertTrue(return_card_matches("潮爸老刘", rec))
        ctx = IdentityContext(queue_target="潮爸老刘", actual_host="潮爸老刘",
                              list_alias="12月15日潮爸老刘")
        d = identity_decision(ctx, {"潮爸老刘": True})
        self.assertEqual(d["action"], "continue_same")

    def test_impostor_with_keyword_blocked_before_hit(self):
        ctx = IdentityContext(queue_target="潮爸老刘",
                              actual_host="潮爸老刘同款旗舰店")
        d = identity_decision(ctx, {"潮爸老刘同款旗舰店": True,
                                    "潮爸老刘": True})
        self.assertEqual(d["action"], "block_impostor")
        self.assertTrue(d["exit_room"])

    def test_unfollowed_actual_blocked_shared_no_return(self):
        ctx = IdentityContext(queue_target="潮爸老刘", actual_host="刘南希")
        d = identity_decision(ctx, {"刘南希": False}, shared_queue=True)
        self.assertEqual(d["action"], "block_unfollowed")
        self.assertFalse(d["return_to_queue"])

    def test_xiaoxiao101_not_simplified(self):
        self.assertFalse(title_matches_card("小小伞叶黄素专场", "小小101"))
        self.assertFalse(exact_name_match("小小", "小小101"))
        self.assertTrue(title_matches_card("小小101", "小小101"))

    def test_name_unread_no_old_identity_no_force_stop(self):
        ctx = IdentityContext(queue_target="潮爸老刘", actual_host=None,
                              joined_identity="潮爸老刘")
        d = identity_decision(ctx, {"潮爸老刘": True}, in_live_room=True)
        self.assertEqual(d["action"], "reread_name")
        self.assertFalse(d["use_old_identity"])
        self.assertEqual(d["count_unreadable"], 0)
        self.assertFalse(d["force_stop"])

    def test_followed_unknown_not_continue_to_bag(self):
        ctx = IdentityContext(queue_target="甲", actual_host="乙")
        d = identity_decision(ctx, {"乙": None})
        self.assertEqual(d["action"], "hold_followed_unknown")
        self.assertFalse(d["continue_to_bag"])

    def test_no_transfer_during_join_pay_recover(self):
        for phase in ("joining", "paying", "recovering_guard"):
            ctx = IdentityContext(queue_target="甲", actual_host="乙",
                                  joined_identity="甲", paid_identity="甲")
            d = identity_decision(ctx, {"乙": True, "甲": True}, phase=phase)
            self.assertEqual(d["action"], "block_no_transfer", phase)
            self.assertTrue(d["keep_current_round"])
            self.assertFalse(d["inherit_pay"])


class Test43ReadRetry(unittest.TestCase):
    def test_total_two_attempts_including_first(self):
        calls = [0]

        def fail():
            calls[0] += 1
            raise RuntimeError("502")

        r = run_logical_read(fail, LogicalReadBudget("r1"))
        self.assertEqual(calls[0], 2)
        self.assertEqual(r["attempts"], 2)
        self.assertEqual(r["status"], "unknown")
        self.assertFalse(r["blind_tap"])
        self.assertEqual(r["count_unreadable_delta"], 0)  # 502 不增真读不清

    def test_success_on_retry(self):
        calls = [0]

        def flaky():
            calls[0] += 1
            if calls[0] == 1:
                raise TimeoutError()
            return {"lines": []}

        r = run_logical_read(flaky, LogicalReadBudget("r2"))
        self.assertTrue(r["ok"])
        self.assertEqual(r["attempts"], 2)

    def test_outer_repeat_calls_not_amplified(self):
        # 证明栏: 外层连调总请求不超 2 次 (同一 logical_id 共用预算)
        gate = ReadRetryGate()
        calls = [0]

        def fail():
            calls[0] += 1
            raise RuntimeError("timeout")

        for _ in range(3):
            run_logical_read(fail, gate.budget_for("same-read"))
        self.assertEqual(calls[0], 2)

    def test_deadline_budget_blocks_retry(self):
        b = LogicalReadBudget("r3", deadline=T0 + 25)
        self.assertEqual(b.acquire(T0 + 24), 1)
        self.assertIsNone(b.acquire(T0 + 25))


class Test44ProbeAndAlarm(unittest.TestCase):
    def test_timer_from_first_jump_not_process_start(self):
        t = ProbeTimer(process_start_at=T0)
        # 未首次跳转: 进程启动再久也不触发
        self.assertEqual(probe_decision(t, T0 + 3600)["action"],
                         "no_trigger")
        t.mark_first_jump(T0 + 3600)
        self.assertEqual(probe_decision(t, T0 + 3600 + 299)["action"],
                         "no_trigger")
        d = probe_decision(t, T0 + 3600 + 300)
        self.assertTrue(d["probe_check_event"])
        self.assertFalse(d["close_app_event"])   # 检查事件 != 关应用事件

    def test_first_entry_stuck_detectable(self):
        # 首次进房本身卡死也要能探测 (不等首次成功)
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0 + 10)
        d = probe_decision(t, T0 + 310, unresponsive_popup=True)
        self.assertEqual(d["action"], "close_app_unresponsive")
        self.assertTrue(d["close_app_event"])

    def test_legit_wait_deducted(self):
        # 12-27 白天误重启口径: 合法等待扣除后不触发
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0)
        t.add_legit_interval(T0 + 60, T0 + 360, "cooldown")  # 300 秒合法
        self.assertEqual(t.effective_no_progress_s(T0 + 360), 60)
        self.assertEqual(probe_decision(t, T0 + 360)["action"], "no_trigger")
        self.assertEqual(probe_decision(t, T0 + 600)["action"],
                         "check_only_no_popup")

    def test_legit_wait_check_only_no_close(self):
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0)
        d = probe_decision(t, T0 + 300, legit_wait_now=True)
        self.assertEqual(d["action"], "check_only_legit_wait")
        self.assertFalse(d["close_app_event"])

    def test_stuck_54min_triggers_check_within_5min(self):
        # 12-26 卡死 54 分钟回放 (抽象): 无合法等待 5 分钟触发检查
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0)
        self.assertTrue(probe_decision(t, T0 + 300)["probe_check_event"])

    def test_guarding_unresponsive_record_only(self):
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0)
        d = probe_decision(t, T0 + 300, unresponsive_popup=True,
                           guarding=True)
        self.assertEqual(d["action"], "record_only_guarding")
        self.assertFalse(d["close_app_event"])

    def test_progress_resets_timer(self):
        t = ProbeTimer(process_start_at=T0)
        t.mark_first_jump(T0)
        t.mark_progress(T0 + 290)
        self.assertEqual(probe_decision(t, T0 + 300)["action"], "no_trigger")

    def test_two_unconfirmed_alert_no_close_no_interrupt(self):
        tr = UnconfirmedTracker()
        r1 = tr.record_round("甲@1", joined=True, confirmed=False,
                             fault_key="verify_tap")
        self.assertFalse(r1["alert"])
        r2 = tr.record_round("乙@2", joined=True, confirmed=False,
                             fault_key="verify_tap")
        self.assertTrue(r2["alert"])
        self.assertTrue(r2["screenshot_and_analyse"])
        self.assertFalse(r2["close_app"])
        self.assertFalse(r2["interrupt_guard"])

    def test_unconfirmed_same_fault_no_repeat_and_success_clears(self):
        tr = UnconfirmedTracker()
        tr.record_round("a", True, False, fault_key="f")
        self.assertTrue(tr.record_round("b", True, False,
                                        fault_key="f")["alert"])
        self.assertFalse(tr.record_round("c", True, False,
                                         fault_key="f")["alert"])
        tr.record_round("d", True, True)
        self.assertEqual(tr.streak, 0)
        self.assertFalse(tr.record_round("e", True, False,
                                         fault_key="f")["alert"])

    def test_unconfirmed_distinct_valid_rounds_only(self):
        tr = UnconfirmedTracker()
        tr.record_round("a", joined=False, confirmed=False)          # 没参加
        tr.record_round("b", joined=True, confirmed=False,
                        eligible=False)                              # 不合规
        tr.record_round("c", joined=True, confirmed=False)
        tr.record_round("c", joined=True, confirmed=False)           # 同轮重复
        self.assertEqual(tr.streak, 1)

    def test_unconfirmed_across_restart(self):
        tr = UnconfirmedTracker()
        tr.record_round("a", True, False, fault_key="f")
        tr2 = UnconfirmedTracker.from_dict(tr.to_dict())             # 重启恢复
        self.assertTrue(tr2.record_round("b", True, False,
                                         fault_key="f")["alert"])
        # 同故障已报警状态也跨重启不重复
        tr3 = UnconfirmedTracker.from_dict(tr2.to_dict())
        self.assertFalse(tr3.record_round("c", True, False,
                                          fault_key="f")["alert"])

    def test_panelfail_separate_from_unconfirmed(self):
        tr = UnconfirmedTracker()
        tr.record_panel_fail()
        r = tr.record_panel_fail()
        self.assertEqual(r["action"], "check_and_alert")
        self.assertFalse(r["close_app"])       # 开袋失败两次不关抖音
        self.assertEqual(tr.streak, 0)         # 不共用计数


class Test45Diagnostic(unittest.TestCase):
    def test_diagnostic_only_no_move_no_close(self):
        d = verify_tap_diagnostic("甲", slot=(140, 235), tap_xy=(140, 235),
                                  icon_bounds=(100, 200, 180, 270),
                                  frame_path="step/1.jpg",
                                  view="room_visible", attempts=2)
        self.assertEqual(d["action"], "diagnose_only")
        self.assertFalse(d["move_coordinate"])
        self.assertFalse(d["close_app"])
        self.assertTrue(d["tap_inside_icon"])
        self.assertIsNone(d["claimed_root_cause"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(f"PASS {result.testsRun - len(result.failures) - len(result.errors)}"
          f"/{result.testsRun}")
    sys.exit(0 if result.wasSuccessful() else 1)
