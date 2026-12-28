# -*- coding: utf-8 -*-
"""Batch-3 offline proof cases, one test per spec proof item.

Run: python3 tests/test_b3.py   (from ~/workspace/batch-work/b3)
Spec: 3.1 seven cases; 3.2 seven cases; plus ledger / shopping-button /
recharge-password rules from the 改法 text.  Real paid round and real
confirmation screenshot are NOT covered here (see CHANGES.md 未验证项).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import payconfirm as pc


class Test31SevenCases(unittest.TestCase):
    """3.1 证明七例."""

    def test1_only_balance_1_coin_no_pay(self):
        d = pc.decide_payment("余额1抖币", buttons=["立即支付"])
        self.assertEqual(d["action"], "no_pay")

    def test2_payable_zero_no_pay(self):
        for text, btn in [("应付0抖币", "立即支付"),
                          ("加入粉丝团（0钻）", "加入粉丝团（0钻）"),
                          ("一键支付0钻石加入粉丝团吗", "确认并不再提醒")]:
            self.assertEqual(pc.decide_payment(text, [btn])["action"],
                             "no_pay", text)

    def test3_payable_two_no_pay(self):
        self.assertEqual(pc.decide_payment(
            "应付2抖币", ["立即支付"])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "一键支付2钻石加入粉丝团吗", ["确认并不再提醒"])["action"],
            "no_pay")

    def test4_one_and_five_same_screen_no_pay(self):
        d = pc.decide_payment("一键支付1钻石加入粉丝团吗 需5钻",
                              ["确认并不再提醒"])
        self.assertEqual(d["action"], "no_pay")
        d = pc.decide_payment("应付1抖币 支付5抖币", ["立即支付"])
        self.assertEqual(d["action"], "no_pay")

    def test5_amount_and_button_different_charge_no_pay(self):
        d = pc.decide_payment("应付1抖币", ["支付5抖币"])
        self.assertEqual(d["action"], "no_pay")
        self.assertIn("different_charge", d["reason"])
        d = pc.decide_payment("一键支付1钻石加入粉丝团吗", ["支付1抖币"])
        self.assertEqual(d["action"], "no_pay")

    def test6_unique_clear_one_diamond_matching_button_pays(self):
        d = pc.decide_payment("确认支付 确认一键支付1钻石加入粉丝团吗",
                              ["确认并不再提醒"], room="陈伯")
        self.assertEqual(d["action"], "pay")
        self.assertEqual((d["amount"], d["currency"]), (1, "diamond"))
        self.assertIn("陈伯", d["notify_text"])
        self.assertIn("1钻石", d["notify_text"])
        # coin and CTA forms of the same rule
        self.assertEqual(pc.decide_payment(
            "应付1抖币 余额9抖币", ["立即支付"])["action"], "pay")
        self.assertEqual(pc.decide_payment(
            "加入粉丝团（1钻）", ["加入粉丝团（1钻）"])["action"], "pay")
        # prize-pool total on screen is not the payable amount
        self.assertEqual(pc.decide_payment(
            "总10000钻石 应付1抖币", ["立即支付"])["action"], "pay")

    def test7_submitted_unknown_no_repeat_pay(self):
        led = pc.new_ledger("r1", "陈伯")
        led, ok = pc.ledger_reserve(led, 1, "diamond")
        self.assertTrue(ok)
        led, ok = pc.ledger_mark_submitted(led)
        self.assertTrue(ok)
        self.assertEqual(led["state"], "submitted_pending_verify")
        led, ok = pc.ledger_mark_unknown(led)
        self.assertTrue(ok)
        self.assertFalse(pc.ledger_can_pay(led))
        self.assertEqual(pc.decide_payment(
            "一键支付1钻石加入粉丝团吗", ["确认并不再提醒"],
            ledger=led)["action"], "no_pay")
        # second reserve in either currency refused
        self.assertFalse(pc.ledger_reserve(led, 1, "coin")[1])


class Test31LedgerAndGuards(unittest.TestCase):
    def test_currency_unclear_and_no_button_no_pay(self):
        self.assertEqual(pc.decide_payment(
            "应付1", ["立即支付"])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "应付1抖币", [])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "应付1抖币", ["立即支付", "继续支付"])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "1抖币", ["立即支付"])["action"], "no_pay")   # unbound amount

    def test_confirm_pay_title_is_not_a_button(self):
        self.assertEqual(pc.decide_payment(
            "确认支付 应付1抖币", ["确认支付"])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "应付1抖币",
            [{"text": "确认支付", "is_button": True}])["action"], "pay")

    def test_recharge_and_password_never_click(self):
        for text in ("充值并支付 应付1抖币", "购买抖币 应付1抖币",
                     "请输入支付密码 应付1抖币"):
            d = pc.decide_payment(text, ["立即支付"])
            self.assertEqual(d["action"], "do_not_click_alert", text)
            self.assertTrue(d["notify_user"])

    def test_ledger_states_and_notification(self):
        led = pc.new_ledger("r1", "旭旭宝宝")
        led, _ = pc.ledger_reserve(led, 1, "coin")
        self.assertEqual(led["state"], "reserved")          # 已预留
        # balance drop is not evidence, changes nothing
        led2, changed = pc.ledger_apply_balance_change(led, -1)
        self.assertFalse(changed)
        self.assertEqual(led2["state"], "reserved")
        led, _ = pc.ledger_mark_submitted(led)              # 已提交待核
        led, ok = pc.ledger_apply_notification(led, "paid")  # 通知定性
        self.assertTrue(ok)
        self.assertEqual(led["state"], "notification_determined")
        self.assertFalse(pc.ledger_can_pay(led))            # still no repeat
        # explicitly-not-sent is separate and only reusable with evidence
        led = pc.new_ledger("r2")
        led, _ = pc.ledger_reserve(led, 1, "diamond")
        led, _ = pc.ledger_mark_not_sent(led, explicit_evidence=False)
        self.assertEqual(led["state"], "unknown_result")
        led = pc.new_ledger("r3")
        led, _ = pc.ledger_reserve(led, 1, "diamond")
        led, _ = pc.ledger_mark_not_sent(led, explicit_evidence=True)
        self.assertEqual(led["state"], "not_sent")
        self.assertTrue(pc.ledger_can_pay(led))

    def test_legacy_confirmed_becomes_submitted_pending(self):
        self.assertEqual(pc.normalize_payment_status("confirmed"),
                         "submitted_pending_verify")
        self.assertEqual(pc.normalize_payment_status("submitted_by_fan_cta"),
                         "submitted_pending_verify")


class Test32SevenCases(unittest.TestCase):
    """3.2 证明七例."""

    def test1_chenze_both_achieved_confirmed(self):
        d = pc.decide_join_confirmation(
            "陈泽", "发送评论 已达成 点亮粉丝团 已达成")
        self.assertTrue(d["confirmed"])

    def test2_chenbo_comment_plus_joined_fan_not_confirmed(self):
        d = pc.decide_join_confirmation(
            "陈伯", "发送评论 已达成 已加入粉丝团")
        self.assertFalse(d["confirmed"])
        d = pc.decide_join_confirmation(
            "陈伯", "发表评论 已达成 粉丝团任务已完成")
        self.assertFalse(d["confirmed"])

    def test3_xuxu_only_one_item_not_confirmed(self):
        self.assertFalse(pc.decide_join_confirmation(
            "旭旭宝宝", "加入粉丝团 已达成")["confirmed"])
        self.assertFalse(pc.decide_join_confirmation(
            "旭旭宝宝", "发送评论 已达成 加入粉丝团 未达成")["confirmed"])

    def test4_other_host_both_sentences_confirmed(self):
        self.assertTrue(pc.decide_join_confirmation(
            "某主播", "任务已完成 等待开奖")["confirmed"])

    def test5_only_waiting_draw_not_confirmed(self):
        self.assertFalse(pc.decide_join_confirmation(
            "某主播", "等待开奖")["confirmed"])
        self.assertFalse(pc.decide_join_confirmation(
            "某主播", "任务已完成")["confirmed"])

    def test6_not_participated_successfully_not_confirmed(self):
        self.assertFalse(pc.decide_join_confirmation(
            "某主播", "未参与成功 任务已完成 等待开奖")["confirmed"])
        self.assertFalse(pc.decide_join_confirmation(
            "某主播", "参与成功")["confirmed"])     # old shortcut deleted
        self.assertFalse(pc.decide_join_confirmation(
            "陈泽", "发送评论 已达成 点亮粉丝团 已达成 未完成")["confirmed"])

    def test7_chat_participation_success_does_not_count(self):
        d = pc.decide_join_confirmation(
            "某主播", "参与条件 发送评论 未达成",
            chat_text="参与成功 已参与 任务已完成 等待开奖",
            full_text="参与成功 任务已完成 等待开奖")
        self.assertFalse(d["confirmed"])
        # trio substitutes in chat/full-screen do not count either
        d = pc.decide_join_confirmation(
            "陈泽", "发送评论 已达成",
            chat_text="点亮粉丝团 已达成",
            full_text="点亮粉丝团 已达成")
        self.assertFalse(d["confirmed"])


class Test32ShoppingAndPostJoin(unittest.TestCase):
    def test_shopping_fan_big_button_only(self):
        big = {"text": "加入购物粉丝团并关注主播", "area": "bottom_cta"}
        row = {"text": "加入购物粉丝团", "area": "task_row"}
        self.assertIs(pc.decide_shopping_fan_click([row, big]), big)
        self.assertIsNone(pc.decide_shopping_fan_click([row]))
        # even matching wording on the upper task row does not count
        fake = {"text": "加入购物粉丝团并关注主播", "area": "task_row"}
        self.assertIsNone(pc.decide_shopping_fan_click([fake]))

    def test_post_join_unconfirmed_guards_no_repeat(self):
        for confirmed, readable in [(True, True), (False, True),
                                    (False, False)]:
            d = pc.decide_post_join_action(confirmed, readable=readable)
            self.assertTrue(d["verify_required"])
            self.assertFalse(d["rejoin"] or d["repay"] or d["leave_early"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules["__main__"])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("PASS %d/%d" % (result.testsRun - len(result.failures)
                          - len(result.errors), result.testsRun))
    sys.exit(0 if result.wasSuccessful() else 1)
