# -*- coding: utf-8 -*-
"""第5批离线测试: 规格 5.1-5.6 证明栏逐条变可运行用例。"""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from schedule import (  # noqa: E402
    prize_tier, redmi_yield_decision, count_iphone_rooms, tablet_decision,
    parse_watch_minutes, watch_duration_decision, normalize_user_reminder,
    dedupe_user_reminders, sort_rounds, pick_next_round, next_round_decision,
    icon_wait_s, same_round_decision, dedupe_same_batch, NoIconReentry,
    non_target_skip_decision, next_clock_hour)

NOW = 100000.0


def top(remaining, eligible=True, peer_claimed=False, prize="iPhone17"):
    return {"room": "顶级房", "prize": prize, "draw": NOW + remaining,
            "eligible": eligible, "peer_claimed": peer_claimed}


class Test51Redmi(unittest.TestCase):
    def test_iphone_300_blocks_301_not(self):
        d = redmi_yield_decision("红米K80", 100, [top(300)], NOW)
        self.assertFalse(d["allow"])
        d = redmi_yield_decision("红米K80", 100, [top(301)], NOW)
        self.assertTrue(d["allow"])

    def test_peer_claimed_still_blocks_if_eligible(self):
        d = redmi_yield_decision("红米K80", 100,
                                 [top(200, eligible=True, peer_claimed=True)],
                                 NOW)
        self.assertFalse(d["allow"])

    def test_explicitly_ineligible_not_block(self):
        d = redmi_yield_decision("红米K80", 100,
                                 [top(200, eligible=False)], NOW)
        self.assertTrue(d["allow"])

    def test_eligibility_unknown_not_treated_unfollowed(self):
        d = redmi_yield_decision("红米K80", 100,
                                 [top(200, eligible=None)], NOW)
        self.assertFalse(d["allow"])

    def test_redmi_self_121_not_join_120_join(self):
        self.assertFalse(redmi_yield_decision("红米K80", 121, [], NOW)["allow"])
        self.assertTrue(redmi_yield_decision("红米K80", 120, [], NOW)["allow"])

    def test_user_named_not_blocked(self):
        d = redmi_yield_decision("红米K80", 200, [top(100)], NOW,
                                 user_named=True)
        self.assertTrue(d["allow"])

    def test_guarding_and_tablet_not_affected(self):
        self.assertTrue(redmi_yield_decision(
            "红米K80", 200, [top(100)], NOW, already_guarding=True)["allow"])
        self.assertTrue(redmi_yield_decision(
            "iPad", 200, [top(100)], NOW)["allow"])

    def test_macbook_blocks_and_host_name_no_promotion(self):
        # 陈伯 iPad 剩 240 秒挡红米剩 100 秒的反例消除: iPad 不是顶级轮
        chenbo_ipad = {"room": "陈伯", "prize": "iPad", "draw": NOW + 240,
                       "eligible": True}
        self.assertTrue(redmi_yield_decision(
            "红米K80", 100, [chenbo_ipad], NOW)["allow"])
        self.assertEqual(prize_tier("iPad"), 3)
        self.assertFalse(redmi_yield_decision(
            "红米K80", 100, [top(240, prize="MacBook Air")], NOW)["allow"])


class Test52TabletWatch(unittest.TestCase):
    def test_tablet_4_rooms_allow_5_skip(self):
        self.assertTrue(tablet_decision("iPad", 4)["allow"])
        d = tablet_decision("iPad", 5)
        self.assertFalse(d["allow"])
        self.assertIn("5", d["reason"])

    def test_count_iphone_rooms_dedupe_no_confirm_needed(self):
        rounds = [{"room": "甲", "prize": "iPhone17"},
                  {"room": "甲", "prize": "iPhone17"},   # 双台重复同房
                  {"room": "乙", "prize": "iPhone17"},
                  {"room": "丙", "prize": "红米K80"},
                  {"room": "丁", "prize": "iPad"}]
        self.assertEqual(count_iphone_rooms(rounds), 2)

    def test_watch_enough_and_not_enough(self):
        # 需看 5 分钟, 已看 240 秒, 操作 10 秒, 剩 100 秒: 需 70 够
        self.assertTrue(watch_duration_decision(5, 240, 100, 10)["allow"])
        # 已看 0, 剩 100: 需 310 不够跳过记原因
        d = watch_duration_decision(5, 0, 100, 10)
        self.assertFalse(d["allow"])
        self.assertEqual(d["reason"], "watch_time_not_enough_skip")
        self.assertEqual(parse_watch_minutes("观看直播5分钟 已达成"), 5)
        self.assertIsNone(parse_watch_minutes("发送评论"))


class Test53UserReminder(unittest.TestCase):
    def test_unknown_prize_not_default_iphone_priority_kept(self):
        r = normalize_user_reminder({"room": "甲", "remaining_min": 5}, NOW,
                                    found_in_followed=True)
        self.assertEqual(r["action"], "queue_user_reminder")
        self.assertIsNone(r["ticket"]["prize"])
        self.assertTrue(r["ticket"]["prize_unknown"])
        self.assertTrue(r["ticket"]["user_priority"])
        self.assertEqual(r["ticket"]["label"], "用户提醒")
        self.assertEqual(r["ticket"]["draw"], NOW + 300)

    def test_expired_delete_and_notify_not_20s_early_void(self):
        r = normalize_user_reminder({"room": "甲", "draw": NOW - 1}, NOW,
                                    found_in_followed=True)
        self.assertEqual(r["action"], "expired_delete_ticket")
        self.assertTrue(r["notify_user"])
        self.assertIsNone(r["ticket"])
        # 剩 20/10 秒不得提前作废
        for remain in (20, 10):
            r = normalize_user_reminder({"room": "甲", "draw": NOW + remain},
                                        NOW, found_in_followed=True)
            self.assertEqual(r["action"], "queue_user_reminder")

    def test_not_found_notify_no_self_search_follow(self):
        r = normalize_user_reminder({"room": "甲", "remaining_min": 3}, NOW,
                                    found_in_followed=False)
        self.assertEqual(r["action"], "notify_not_found")
        self.assertTrue(r["notify_user"])
        self.assertFalse(r["self_search"] or r["self_follow"])

    def test_user_beats_ordinary_iphone_60_vs_100(self):
        ordinary = {"room": "普通", "prize": "iPhone17", "draw": NOW + 60}
        user = {"room": "点名", "prize": None, "draw": NOW + 100,
                "shared_from": "user"}
        self.assertIs(pick_next_round([ordinary, user], NOW,
                                      only_one=True), user)
        self.assertIs(sort_rounds([ordinary, user])[0], user)

    def test_guarding_reminder_does_not_tear_guard(self):
        r = normalize_user_reminder({"room": "甲", "remaining_min": 3}, NOW,
                                    found_in_followed=True, guarding=True)
        self.assertEqual(r["action"], "queue_do_not_interrupt_guard")
        self.assertFalse(r["interrupt_guard"])

    def test_repeat_reminder_one_ticket(self):
        t = {"room": "甲", "draw": NOW + 300, "shared_from": "user"}
        self.assertEqual(len(dedupe_user_reminders([t, dict(t)])), 1)


class Test54NextCollisionDiff8(unittest.TestCase):
    def test_next_round_180_stay_181_leave_queue(self):
        draw = NOW
        d = next_round_decision(draw, draw + 5, next_secs=180,
                                prize_eligible=True, read_clear=True)
        self.assertEqual(d["action"], "stay_join")
        d = next_round_decision(draw, draw + 5, next_secs=181,
                                prize_eligible=True, read_clear=True)
        self.assertEqual(d["action"], "leave_queue_return")
        self.assertTrue(d["record_queue"])

    def test_after_draw_10s_unread_leave_no_extra_30(self):
        draw = NOW
        d = next_round_decision(draw, draw + 9, read_clear=False)
        self.assertEqual(d["action"], "wait_until_deadline")
        d = next_round_decision(draw, draw + 10, read_clear=False)
        self.assertEqual(d["action"], "leave_at_deadline")
        self.assertEqual(d["extra_icon_wait_s"], 0)
        self.assertFalse(d["record_queue"])     # 不推算
        self.assertEqual(icon_wait_s("first_entry"), 30)
        self.assertEqual(icon_wait_s("after_draw_next"), 0)

    def test_next_read_clear_record_queue_xiaomi_121_180_181(self):
        for secs, action in ((121, "stay_join"), (180, "stay_join"),
                             (181, "leave_queue_return")):
            d = next_round_decision(NOW, NOW + 3, next_secs=secs,
                                    prize_eligible=True, read_clear=True,
                                    queue_near_within_240=True)
            self.assertEqual(d["action"], action, secs)
            self.assertTrue(d["record_queue"])

    def test_collision_both_feasible_earliest_first(self):
        mac = {"room": "M", "prize": "MacBook", "draw": NOW + 100}
        iphone = {"room": "I", "prize": "iPhone17", "draw": NOW + 250}
        # 时间够两轮: 不为等 iPhone 放掉 MacBook
        self.assertIs(pick_next_round([iphone, mac], NOW, only_one=False),
                      mac)

    def test_collision_only_one_tier_order(self):
        other = {"room": "O", "prize": "红米K80", "draw": NOW + 60}
        mac = {"room": "M", "prize": "MacBook", "draw": NOW + 100}
        iphone = {"room": "I", "prize": "iPhone17", "draw": NOW + 150}
        self.assertIs(pick_next_round([other, mac, iphone], NOW,
                                      only_one=True), iphone)
        self.assertIs(pick_next_round([other, mac], NOW, only_one=True), mac)

    def test_collision_180_boundary_earliest(self):
        other = {"room": "O", "prize": "红米K80", "draw": NOW + 60}
        iphone = {"room": "I", "prize": "iPhone17", "draw": NOW + 240}
        # 差恰 180 不在 <180 撞窗内, 按开奖先后
        self.assertIs(pick_next_round([iphone, other], NOW, only_one=True),
                      other)

    def test_diff_8s_join_by_page_no_inherit(self):
        # 真实记录: 队列剩 217 秒 (00:03:37) 对页面 209 秒 (00:03:29)
        d = same_round_decision(NOW + 217, 209, NOW)
        self.assertEqual(d["action"], "join_by_page_countdown")
        self.assertEqual(d["diff_s"], 8)
        self.assertEqual(d["page_draw"], NOW + 209)
        self.assertFalse(d["inherit_paid"] or d["inherit_joined"])

    def test_no_90s_cap_and_dedupe_unchanged(self):
        d = same_round_decision(NOW + 400, 200, NOW)   # 差 200 >90 不放弃
        self.assertEqual(d["action"], "join_by_page_countdown")
        self.assertFalse(d["cap_90s_applied"])
        self.assertTrue(dedupe_same_batch(NOW, NOW + 89))
        self.assertFalse(dedupe_same_batch(NOW, NOW + 90))

    def test_explicit_switch_reevaluate_no_inherit(self):
        d = same_round_decision(NOW + 217, 209, NOW, explicit_switch=True)
        self.assertEqual(d["action"], "treat_as_new_round_reevaluate")
        self.assertFalse(d["inherit_paid"])


class Test55NoIcon(unittest.TestCase):
    def test_reenter_once_then_icon_found(self):
        s = NoIconReentry()
        d = s.observe_no_icon(complete_30s=True)
        self.assertEqual(d["action"], "exit_reenter_once")
        self.assertFalse(d["record_cooldown"])       # 不提前记冷却
        self.assertFalse(d["count_seen_again"])      # 不重复计清单已看
        self.assertEqual(s.observe_icon_found()["action"],
                         "proceed_with_icon")

    def test_second_no_icon_cooldown(self):
        s = NoIconReentry()
        s.observe_no_icon(True)
        d = s.observe_no_icon(True)
        self.assertEqual(d["action"], "record_cooldown")
        self.assertTrue(d["record_cooldown"])

    def test_shared_quota_with_return_retry(self):
        s = NoIconReentry()
        self.assertTrue(s.use_return_retry())        # 返房重试先用额度
        d = s.observe_no_icon(True)
        self.assertEqual(d["action"], "record_cooldown")  # 共用额度已用完
        s2 = NoIconReentry.from_dict(s.to_dict())    # 跨重启保留
        self.assertEqual(s2.observe_no_icon(True)["action"],
                         "record_cooldown")

    def test_incomplete_observation_no_count(self):
        s = NoIconReentry()
        d = s.observe_no_icon(complete_30s=False)
        self.assertFalse(d["record_cooldown"])
        self.assertEqual(s.no_icon_observations, 0)


class Test56PrizeHour(unittest.TestCase):
    def _ts(self, h, m):
        return datetime(2026, 12, 28, h, m).timestamp()

    def test_1440_cancel_to_1500(self):
        d = non_target_skip_decision(self._ts(14, 40), True, room="甲",
                                     old_prize="iPhone17", new_prize="电瓶车")
        self.assertEqual(d["skip_until"], self._ts(15, 0))
        self.assertEqual(d["next_scan_at"], self._ts(15, 0))
        self.assertEqual(d["shared_skip_until"], self._ts(15, 0))
        self.assertIn("甲", d["board_note"])
        self.assertIn("电瓶车", d["board_note"])

    def test_1459_other_cooldown_not_past_hour(self):
        for other in (self._ts(15, 14), self._ts(15, 29), self._ts(15, 44)):
            d = non_target_skip_decision(self._ts(14, 59), True,
                                         other_cooldown_until=other)
            self.assertEqual(d["next_scan_at"], self._ts(15, 0))

    def test_unclear_prize_no_trigger(self):
        other = self._ts(15, 14)
        d = non_target_skip_decision(self._ts(14, 59), False,
                                     other_cooldown_until=other)
        self.assertFalse(d["triggered"])
        self.assertEqual(d["next_scan_at"], other)

    def test_next_hour_period_rule_and_exact_hour(self):
        self.assertEqual(next_clock_hour(self._ts(15, 0)), self._ts(16, 0))
        d = non_target_skip_decision(self._ts(14, 40), True,
                                     next_hour_in_draw_period=False)
        self.assertEqual(d["skip_until"], self._ts(15, 0))
        self.assertFalse(d["patrol_at_next_hour"])  # 15 点后不抽时段不巡


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(f"PASS {result.testsRun - len(result.failures) - len(result.errors)}"
          f"/{result.testsRun}")
    sys.exit(0 if result.wasSuccessful() else 1)
