# -*- coding: utf-8 -*-
"""Codex batch0-7 review, batches 3+4 counterexamples.

Every counterexample from the review/task is a test here.  Samples
note: samples/ holds actions-20261227/28 only -- no ocr-raw for
12-26/27 -- so the 118/154 precheck replay and the raw 53 nameplate
frames cannot be re-run from samples; those are marked unknown and
never impersonated (see TestSamplesReplay).
"""
import ast
import copy
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import entry as en
import payconfirm as pc
from test_wired_b2b3 import make_ns as make_b3_ns, frame, L
from test_wired_b4b5 import make_ns as make_b4_ns

RUNNER = os.path.join(ROOT, "runner.py")
NOW = 1_800_000_000.0


def extract(ns, names):
    src = open(RUNNER, encoding="utf-8").read()
    tree = ast.parse(src)
    nodes = [n for n in tree.body
             if isinstance(n, (ast.FunctionDef, ast.ClassDef))
             and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), RUNNER,
                 "exec"), ns)
    return ns


PANEL = frame(
    L("超级福袋", 359, 707), L("福袋奖品 iPhone", 200, 846),
    L("福袋任务", 108, 1172),
    L("加入粉丝团", 130, 1227), L("未达成", 637, 1227),
    L("发送评论", 130, 1265), L("未达成", 637, 1265),
    L("加入粉丝团（1钻）", 359, 1357))
DIALOG = frame(
    L("超级福袋", 359, 707), L("确认支付", 359, 900),
    L("确认一键支付1钻石加入粉丝团吗", 359, 1000),
    L("确认并不再提醒", 359, 1150))
CONFIRMED = frame(
    L("超级福袋", 359, 707), L("任务已完成等待开奖", 359, 1000),
    L("加入粉丝团", 130, 1227), L("已达成", 637, 1227),
    L("发送评论", 130, 1265), L("已达成", 637, 1265))
FAN_DONE = frame(
    L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
    L("加入粉丝团", 130, 1227), L("已达成", 637, 1227),
    L("发送评论", 130, 1265), L("未达成", 637, 1265))


def join_ns(tap_results=None, post=(), verify=(), on=True):
    ns = make_b3_ns(on, ocr_frames=list(post))
    v = list(verify)
    ns["reopen_panel_verify"] = lambda room, d: v.pop(0)
    if tap_results is not None:
        results = list(tap_results)
        orig_ops = ns["_ops"]

        def tap(x, y):
            orig_ops.append(("tap", x, y))
            return results.pop(0) if results else {"ok": True}
        ns["tap"] = tap
    return ns


def alerts(ns, kind=None):
    return [o for o in ns["_ops"] if o[0] == "alert"
            and (kind is None or o[1] == kind)]


def taps(ns):
    return [o for o in ns["_ops"] if o[0] == "tap"]


class TestPaymentBinding(unittest.TestCase):
    def test_excluded_fragment_never_reused(self):
        for text in ("已支付1钻", "余额1钻 加入粉丝团",
                     "余额1钻加入粉丝团", "已付1钻石 点亮粉丝团"):
            d = pc.decide_payment(text, [{"text": "确认",
                                          "is_button": True}])
            self.assertEqual(d["action"], "no_pay", text)

    def test_payable_plus_unbound_five_no_pay(self):
        d = pc.decide_payment("应付1钻 另需支付5", ["立即支付"])
        self.assertEqual(d["action"], "no_pay")
        d = pc.decide_payment(
            "", ["立即支付"],
            lines=[{"text": "应付1钻"}, {"text": "另需支付5"}])
        self.assertEqual(d["action"], "no_pay")

    def test_button_not_generic_confirm(self):
        # bare 确认 unannotated, and annotated but wrong sentence kind
        self.assertEqual(pc.decide_payment(
            "需1钻", ["确认"])["action"], "no_pay")
        self.assertEqual(pc.decide_payment(
            "需1钻", [{"text": "确认", "is_button": True}])["action"],
            "no_pay")
        self.assertEqual(pc.decide_payment(
            "加入粉丝团需1钻", [{"text": "支付",
                                 "is_button": True}])["action"], "no_pay")
        # known pairings still pay
        self.assertEqual(pc.decide_payment(
            "应付1抖币", ["立即支付"])["action"], "pay")
        self.assertEqual(pc.decide_payment(
            "确认一键支付1钻石加入粉丝团吗",
            ["确认并不再提醒"])["action"], "pay")

    def test_foreground_prize_price_not_recharge(self):
        lines = [{"text": "超级福袋"}, {"text": "一键发表评论"},
                 {"text": "参考价值¥3799"}, {"text": "实付价¥678"}]
        d = pc.decide_payment("", [], lines=lines)
        self.assertNotEqual(d["action"], "do_not_click_alert")
        d = pc.decide_payment(
            "", ["立即支付"],
            lines=lines + [{"text": "应付1抖币"}])
        self.assertEqual(d["action"], "pay")
        # single ¥ alone never blocks
        self.assertNotEqual(pc.decide_payment(
            "¥3799", [])["action"], "do_not_click_alert")

    def test_zero_over_ambiguous_recharge_password_notify(self):
        for text, btn in (("应付0抖币", "立即支付"),
                          ("应付2抖币", "立即支付"),
                          ("应付1抖币 应付5抖币", "立即支付"),
                          ("充值购买抖币 应付1抖币", "立即支付"),
                          ("请输入支付密码 应付1抖币", "立即支付")):
            d = pc.decide_payment(text, [btn])
            self.assertNotEqual(d["action"], "pay", text)
            self.assertTrue(d["notify_user"], text)

    def test_chenze_bound_sample(self):
        # 12-27 22:28:20 panel + confirm dialog bind amount+button;
        # the old 已确认 wording is not a receipt.
        d = pc.decide_payment(
            "", [{"text": "加入粉丝团（1钻石）", "is_button": True}],
            lines=[{"text": "点亮粉丝团 未达成"},
                   {"text": "点亮粉丝团 (1钻石)"}])
        self.assertEqual((d["action"], d["amount"]), ("pay", 1))
        self.assertEqual(pc.normalize_payment_status("confirmed"),
                         "submitted_pending_verify")


class TestSamplesReplay(unittest.TestCase):
    def _actions(self, day):
        path = os.path.join(ROOT, "samples",
                            "actions-%s.jsonl" % day)
        return [json.loads(l) for l in open(path, encoding="utf-8")]

    def test_118_154_unknown_missing_ocr_raw(self):
        # samples/ has no ocr-raw-20261226/27 and no 12-26 actions:
        # the 118/154 replay is unknown, not impersonated.
        names = os.listdir(os.path.join(ROOT, "samples"))
        self.assertFalse(any("ocr-raw" in n for n in names), names)
        self.assertNotIn("actions-20261226.jsonl", names)
        rows = self._actions("20261227")
        delayed = [r for r in rows if r.get("action") == "参加"
                   and "延迟" in str(r.get("result", ""))]
        self.assertGreater(len(delayed), 0)  # partial record only

    def test_dong_ipad_chain_not_blocked(self):
        rows = self._actions("20261227")
        dong = [r for r in rows if "董先生" in str(r.get("room", ""))
                and r["ts_start"].startswith("2026-12-27T00:27:16")]
        self.assertTrue(dong)
        text = dong[0]["result"]
        self.assertIn("¥", text)
        d = pc.decide_payment(text, [])
        self.assertNotEqual(d["action"], "do_not_click_alert")

    def test_chenze_2228_record(self):
        rows = self._actions("20261227")
        chen = [r for r in rows if r.get("room") == "陈泽"
                and r["ts_start"].startswith("2026-12-27T22:28:20")]
        self.assertTrue(chen)
        self.assertIn("点亮粉丝团(1钻石)",
                      "".join(str(r["result"]) for r in chen))


class TestTapReturnAndLedger(unittest.TestCase):
    def _flow(self, tap_results):
        ns = join_ns(tap_results=tap_results,
                     post=[PANEL, DIALOG, CONFIRMED, CONFIRMED],
                     verify=[PANEL, FAN_DONE, CONFIRMED])
        out = ns["_join_panel_inner"]("某主播", PANEL, 120, "iPhone")
        return ns, out

    def test_confirm_gate_busy_not_sent_never_submitted(self):
        # fan row, CTA, confirm(gate_busy)
        ns, out = self._flow([{"ok": True}, {"ok": True},
                              {"ok": False, "dispatched": False,
                               "err": "gate_busy"}])
        self.assertFalse(out)
        self.assertEqual(alerts(ns, "payment_made"), [])
        self.assertEqual(len(alerts(ns, "payment_not_sent")), 1)
        led = ns["_ledger_store_get"](pc, "某主播", None)
        # store keyed by stable round; read file directly
        store = json.load(open(os.path.join(
            ns["STATE_DIR"], "payment_ledger.json"), encoding="utf-8"))
        states = [v["state"] for v in store.values()]
        self.assertEqual(states, ["not_sent"])

    def test_confirm_timeout_unknown_never_submitted(self):
        ns, out = self._flow([{"ok": True}, {"ok": True},
                              {"ok": False, "err": "timeout"}])
        self.assertFalse(out)
        self.assertEqual(alerts(ns, "payment_made"), [])
        self.assertEqual(len(alerts(ns, "payment_unknown")), 1)
        store = json.load(open(os.path.join(
            ns["STATE_DIR"], "payment_ledger.json"), encoding="utf-8"))
        self.assertEqual([v["state"] for v in store.values()],
                         ["unknown_result"])

    def test_cta_gate_busy_not_sent(self):
        ns, out = self._flow([{"ok": True},
                              {"ok": False, "dispatched": False,
                               "err": "gate_busy"}])
        self.assertFalse(out)
        self.assertEqual(alerts(ns, "payment_made"), [])
        self.assertEqual(len(alerts(ns, "payment_not_sent")), 1)

    def test_submitted_notifies_room_amount_immediately(self):
        ns, out = self._flow([{"ok": True}] * 4)
        self.assertTrue(out)
        made = alerts(ns, "payment_made")
        self.assertEqual(len(made), 1)
        self.assertIn("某主播", made[0][2]["notify_text"])
        self.assertIn("1钻石", made[0][2]["notify_text"])
        # notice before the next screen read: alert precedes the
        # post-confirm ocr frame consumption (stay/verify after)
        ops = ns["_ops"]
        i_alert = ops.index(made[0])
        i_tap_conf = ops.index(("tap", 359, 1150))
        self.assertLess(i_tap_conf, i_alert)

    def test_store_shared_quota_restart_reentry(self):
        ns = make_b3_ns(True)
        led, ok = ns["_ledger_store_reserve"](
            pc, "某主播", NOW + 120, 1, "diamond")
        self.assertTrue(ok)
        # coin shares the same slot
        _led, ok = ns["_ledger_store_reserve"](
            pc, "某主播", NOW + 120, 1, "coin")
        self.assertFalse(ok)
        ns["_ledger_store_transition"](pc, "某主播", NOW + 120,
                                       "unknown")
        # restart: fresh namespace, same STATE_DIR
        ns2 = make_b3_ns(True)
        ns2["STATE_DIR"] = ns["STATE_DIR"]
        led = ns2["_ledger_store_get"](pc, "某主播", NOW + 120)
        self.assertEqual(led["state"], "unknown_result")
        self.assertFalse(pc.ledger_can_pay(led))
        # balance movement is not evidence
        led2, changed = pc.ledger_apply_balance_change(led, -1)
        self.assertFalse(changed)
        self.assertEqual(led2["state"], "unknown_result")
        # notification determination preserves the original state
        led3, ok = ns2["_ledger_store_transition"](
            pc, "某主播", NOW + 120, "paid")
        self.assertTrue(ok)
        self.assertEqual(led3["prior_state"], "unknown_result")
        self.assertEqual(led3["history"][-1]["prior_state"],
                         "unknown_result")
        self.assertFalse(pc.ledger_can_pay(led3))


class TestConfirmationAndShopping(unittest.TestCase):
    def test_chenze_shared_achieved_false(self):
        rows = [{"text": "超级福袋", "x": 359, "y": 600},
                {"text": "发表评论", "x": 130, "y": 730},
                {"text": "加入粉丝团 已达成", "x": 130, "y": 839}]
        d = pc.decide_join_confirmation("陈泽", "", task_area_lines=rows)
        self.assertFalse(d["confirmed"])
        self.assertTrue(d["fan_done"])
        self.assertFalse(d["comment_done"])
        rows2 = rows + [{"text": "已达成", "x": 637, "y": 730}]
        self.assertTrue(pc.decide_join_confirmation(
            "陈泽", "", task_area_lines=rows2)["confirmed"])

    def test_complete_task_area_excludes_chat(self):
        ns = make_b3_ns(True)
        chat = frame(L("超级福袋", 359, 600),
                     L("某人加入了直播间 任务已完成等待开奖", 200, 900),
                     L("说点什么", 200, 1400))
        self.assertFalse(ns["_join_confirmed_gate"]("某主播", chat))

    def test_other_host_double_sentence_negation_veto(self):
        rows = [{"text": "任务已完成等待开奖", "x": 359, "y": 900},
                {"text": "未达成", "x": 637, "y": 1000}]
        self.assertFalse(pc.decide_join_confirmation(
            "某主播", "", task_area_lines=rows)["confirmed"])
        self.assertTrue(pc.decide_join_confirmation(
            "某主播", "任务已完成 等待开奖")["confirmed"])

    def test_shopping_upper_row_only_no_button(self):
        ns = make_b3_ns(True)
        row_only = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        btn = ns["task_buttons"](row_only, "某主播")
        self.assertFalse(any("加入购物粉丝团" in b["text"]
                             for b in btn), btn)
        self.assertIsNone(pc.decide_shopping_fan_click(btn))
        big = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265),
            L("加入购物粉丝团并关注主播", 359, 1357))
        btn = ns["task_buttons"](big, "某主播")
        shop = [b for b in btn if b.get("_join_kind") == "fan_shop"]
        self.assertEqual(len(shop), 1)
        self.assertIs(pc.decide_shopping_fan_click(btn), shop[0])

    def test_unconfirmed_after_reopen_no_rejoin_guard(self):
        panel = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        ns = join_ns(post=[panel], verify=[panel, panel, panel])
        out = ns["_join_panel_inner"]("某主播", panel, 120, "iPhone")
        self.assertFalse(out)
        self.assertEqual(len(taps(ns)), 1)  # never re-joined
        self.assertTrue(any(o[0] == "stay" for o in ns["_ops"]))


class TestBagTapLimit(unittest.TestCase):
    def _open_ns(self, frames):
        ns = make_b3_ns(True, ocr_frames=list(frames))
        ns["is_redpacket"] = lambda room: False
        ns["classify_panel"] = lambda txt: "target"
        ns["_is_guarding"] = lambda: False
        ns["LAST_PANEL_SLOT"] = None
        extract(ns, {"icon_candidates", "icon_hits", "open_panel",
                     "verification_view", "reopen_panel_verify",
                     "find_cd"})
        ns["find_cd"] = lambda d: 120
        ns["_verify_fail_record"] = lambda room, detail: None
        return ns

    def test_open_panel_total_six_refuses_seventh(self):
        room_frame = frame(L("说点什么", 200, 1400),
                           L("00:50", 142, 270))
        ns = self._open_ns([copy.deepcopy(room_frame)] * 40)
        hit = [{"x": 142, "y": 270, "text": "00:50"}]
        for _ in range(3):  # re-entry never resets the counter
            ns["open_panel"]("某主播", hit)
        self.assertLessEqual(len(taps(ns)), 6)
        before = len(taps(ns))
        ns["open_panel"]("某主播", hit)
        self.assertEqual(len(taps(ns)), before)  # 7th refused

    def test_reopen_shares_counter_coupon_comment_not_counted(self):
        ns = self._open_ns([])
        for _ in range(4):
            self.assertTrue(ns["_bag_tap_gate"]("某主播", NOW + 120))
        panel = frame(L("超级福袋", 359, 707), L("福袋奖品", 200, 846),
                      L("参与条件", 108, 1172), L("X", 660, 800))
        roomv = frame(L("说点什么", 200, 1400), L("00:50", 142, 270))
        ns["LAST_PANEL_SLOT"] = (57, 255)
        seq = [roomv, panel]
        ns["ocr_safe"] = lambda: seq.pop(0) if seq else panel
        out = ns["reopen_panel_verify"]("某主播", panel)
        self.assertIsNotNone(out)
        # close-panel tap did not count; reopen tap was the 5th
        store = json.load(open(os.path.join(
            ns["STATE_DIR"], "bag_tap_counter.json"), encoding="utf-8"))
        self.assertEqual(list(store.values())[0]["count"], 5)
        # comment/coupon taps are not bag taps
        ns["tap"](624, 1424)
        ns["tap"](360, 1159)
        store = json.load(open(os.path.join(
            ns["STATE_DIR"], "bag_tap_counter.json"), encoding="utf-8"))
        self.assertEqual(list(store.values())[0]["count"], 5)


class TestEntryBlurAndBudget(unittest.TestCase):
    def test_blur_then_list_at_6_next_room_no_failure(self):
        s = en.EntrySession(0)
        self.assertEqual(s.frame_decision("blur", 3)["action"], "reread")
        d = s.frame_decision("list", 6, card_present=True)
        self.assertEqual(d["action"], "exit_list_next")
        self.assertEqual(d["count_unreadable"], 0)

    def test_502_shared_budget_two_requests_timeout_bounded(self):
        ns = make_b4_ns(b4=True)
        calls = []

        def req(path, data=None, timeout=15):
            calls.append(timeout)
            raise RuntimeError("502")
        ns["_req"] = req
        extract(ns, {"ocr", "ocr_safe", "_ocr_once"})
        ns["ocr_safe"] = lambda: ns["ocr"]() if False else None
        # drive the real entry loop with the real ocr
        real_ocr_safe = None
        def ocr_safe():
            try:
                return ns["ocr"]()
            except Exception:
                return None
        ns["ocr_safe"] = ocr_safe
        state, _d = ns["_try_enter_room_b4"](en, "某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertEqual(len(calls), 2, calls)  # incl. first, no rebuild
        self.assertTrue(all(t <= 15 for t in calls))
        self.assertEqual(ns["_LAST_ENTRY_COUNT"][0], 0)

    def test_valid_unreadable_counts_once(self):
        unknown = frame(L("12:00", 100, 24), L("随机文字", 360, 800),
                        L("另一行", 360, 900))
        ns = make_b4_ns(b4=True, frames=[unknown] * 40)
        state, _d = ns["_try_enter_room_b4"](en, "某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertEqual(ns["_LAST_ENTRY_COUNT"][0], 1)

    def test_dispatch_deadline_inside_lock(self):
        ns = make_b4_ns(b4=True)
        extract(ns, {"_action_req", "tap", "_device_action"})
        ns["_GATE_GUARD"] = None
        clock = ns["_clock"]
        dispatched = []

        class Lock:
            def perform(self, func, *a, **kw):
                clock.sleep(20)  # gate-lock wait past the deadline
                return func(*a, **kw)
        ns["DEVICE_LOCK"] = Lock()
        ns["_req"] = lambda path, data=None, timeout=15: \
            dispatched.append(path) or {"ok": True}
        ns["GateBusy"] = type("GateBusy", (Exception,), {})
        ns["clog"] = lambda *a: None
        tok = ns["_DISPATCH_DEADLINE"].set(clock.now + 12)
        try:
            res = ns["tap"](180, 700)
        finally:
            ns["_DISPATCH_DEADLINE"].reset(tok)
        self.assertFalse(res["dispatched"])
        self.assertEqual(dispatched, [])


class TestIdentity(unittest.TestCase):
    def test_53_frames_unknown_no_nameplate_evidence(self):
        rows = [json.loads(l) for l in open(
            os.path.join(ROOT, "samples", "actions-20261227.jsonl"),
            encoding="utf-8")]
        sel = [r for r in rows if r.get("action") == "进房"
               and "状态=wrong" in str(r.get("result", ""))
               and "2026-12-27T08:00" <= r["ts_start"]
               < "2026-12-27T15:00"]
        self.assertEqual(len(sel), 53)
        # Raw nameplate frames are not in samples/: every one stays
        # unknown (reread), none is authorized by its list title.
        for r in sel:
            dec = en.identity_decision(
                en.IdentityContext(queue_target=r["room"],
                                   actual_host=None,
                                   list_alias=r["room"]),
                {"潮爸老刘": True, "小小101": True})
            self.assertEqual(dec["action"], "reread_name", r)
        # Truncated nameplate never exact-matches the followed list.
        dec = en.identity_decision(
            en.IdentityContext(queue_target="小小伞叶黄素专...1万",
                               actual_host="刘南希27号早8点小"),
            lambda name: name in ("刘南希", "潮爸老刘"))
        self.assertNotEqual(dec["action"], "continue_actual")
        # Title alias only finds the card.
        self.assertTrue(en.return_card_matches(
            "1227 潮爸老刘",
            {"room": "潮爸老刘", "list_alias": "1227 潮爸老刘"}))

    def test_first_discovery_saves_host_and_title(self):
        ns = make_b4_ns(b4=True, followed=("刘南希", "潮爸老刘"))
        entered = frame(L("刘南希", 180, 92), L("说点什么", 200, 1400),
                        L("关注", 300, 92), L("粉丝", 300, 200),
                        L("直播", 300, 300), L("评论", 300, 400))
        self.assertEqual(ns["host_state"]("小小伞标题", entered), "same")
        dec = ns["_LAST_IDENTITY_DECISION"][0]
        self.assertEqual(dec["action"], "continue_actual")
        self.assertTrue(dec["new_round_required"])
        self.assertEqual(ns["_LAST_LIST_TITLE"].get("刘南希"),
                         "小小伞标题")
        entry = ns["_queue_entry"]("刘南希", "iPhone", NOW + 300)
        self.assertEqual(entry.get("list_alias"), "小小伞标题")

    def test_comment_impostor_veto(self):
        ns = make_b4_ns(b4=True, followed=("国岳",))
        f = frame(L("国岳同款店", 180, 92), L("大家说", 200, 1200),
                  L("发送", 624, 1424))
        self.assertFalse(ns["comment_composer_ok"]("国岳", f))
        off = make_b4_ns(b4=False, followed=("国岳",))
        self.assertTrue(off["comment_composer_ok"]("国岳", f))

    def test_patrol_switch_new_round_original_separate(self):
        ns = make_b4_ns(b4=True, followed=("刘南希", "潮爸老刘"))
        ns["_LAST_IDENTITY_DECISION"][0] = {
            "action": "continue_actual", "accounting_room": "刘南希",
            "target_room": "潮爸老刘", "actual_host": "刘南希"}
        seen = {}
        ns["try_enter_room"] = lambda room, ax, ay: ("entered", frame())
        ns["wait_icon"] = lambda room, wait, selected_return=False: (
            seen.__setitem__("wait_room", room),
            ([{"x": 60, "y": 265, "text": "01:00"}], frame(),
             {"complete": True}))[1]
        ns["open_panel"] = lambda room, hit: frame()
        ns["handle_panel"] = lambda room, d, expected=None: \
            seen.__setitem__("handle_room", room) or "skip"
        ns["record_icon_found"] = lambda room: None
        old_round = ns["_ROUND"].ctx["round_id"]
        ns["_check_room"]("潮爸老刘", 65, 700)
        self.assertEqual(seen["wait_room"], "刘南希")
        self.assertEqual(seen["handle_room"], "刘南希")
        self.assertNotEqual(ns["_ROUND"].ctx["round_id"], old_round)
        self.assertIsNone(ns["_ROUND"].ctx["claim"])
        self.assertIn("潮爸老刘", ns["stats"]["missed"])


class TestProbeAndUnconfirmed(unittest.TestCase):
    def test_probe_timer_persist_legit_deducted(self):
        ns = make_b4_ns(b4=True)
        timer = ns["_probe_timer"]()
        t0 = ns["_clock"].now
        timer.mark_first_jump(t0)
        timer.add_legit_interval(t0 + 60, t0 + 240, "browse")
        timer.add_legit_interval(t0 + 240, t0 + 300, "cooldown")
        ns["_save_probe_timer"]()
        ns["_PROBE_TIMER"][0] = None
        timer2 = ns["_probe_timer"]()
        self.assertEqual(timer2.first_jump_at, t0)
        self.assertAlmostEqual(
            timer2.effective_no_progress_s(t0 + 540), 300.0)
        dec = en.probe_decision(timer2, t0 + 540,
                                unresponsive_popup=False)
        self.assertEqual(dec["action"], "check_only_no_popup")
        dec = en.probe_decision(timer2, t0 + 540,
                                unresponsive_popup=True, guarding=True)
        self.assertEqual(dec["action"], "record_only_guarding")

    def test_unconfirmed_two_rounds_alert_dedup_clear(self):
        ns = make_b4_ns(b4=True)
        rec = ns["_record_unconfirmed_round"]
        d1 = rec("某主播", False, NOW + 100)
        self.assertFalse(d1["alert"])
        # same round again: no double count
        d = rec("某主播", False, NOW + 100)
        self.assertEqual(d["action"], "duplicate_round")
        d2 = rec("另一主播", False, NOW + 700)
        self.assertTrue(d2["alert"])
        self.assertTrue(any(o[0] == "diag" for o in ns["_ops"]))
        # same fault: third round does not re-alert
        d3 = rec("某主播", False, NOW + 1300)
        self.assertFalse(d3["alert"])
        # panel fail is a separate counter
        pf = ns["_record_panel_fail_b4"]("某主播")
        self.assertEqual(pf["unconfirmed_streak"], 3)
        # success clears; cross-restart state persisted
        rec("某主播", True, NOW + 1900)
        ns["_UNCONFIRMED_TRACKER"][0] = None
        tracker = ns["_unconfirmed_tracker"]()
        self.assertEqual(tracker.streak, 0)


class TestSwitchOffDifferential(unittest.TestCase):
    """All switches off: changed files keep old behaviour verbatim
    on the same inputs (ops / returns / files)."""

    def test_b3_off_old_payment_and_shopping_row(self):
        ns = join_ns(on=False, post=[frame(
            L("超级福袋", 359, 707), L("余额1抖币", 200, 900),
            L("立即支付", 359, 1150)), CONFIRMED],
            verify=[CONFIRMED])
        panel_no_cta = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        ns["_join_panel_inner"]("某主播", panel_no_cta, 120, "iPhone")
        self.assertIn(("tap", 359, 1150), taps(ns))  # old coin_fee pays
        self.assertFalse(os.path.exists(os.path.join(
            ns["STATE_DIR"], "payment_ledger.json")))
        row_only = frame(
            L("超级福袋", 359, 707),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        btn = ns["task_buttons"](row_only)
        self.assertTrue(any("加入购物粉丝团" in b["text"]
                            for b in btn))
        self.assertTrue(ns["_bag_tap_gate"]("某主播"))
        self.assertFalse(os.path.exists(os.path.join(
            ns["STATE_DIR"], "bag_tap_counter.json")))

    def test_b4_off_old_entry_and_identity_trust(self):
        ns = make_b4_ns(b4=False, followed=("某主播",))
        ns["_ENTRY_FROM_FOLLOWED_LIST"][0] = True
        unclear = frame(L("说点什么", 200, 1400), L("关注", 300, 92),
                        L("粉丝", 300, 200), L("直播", 300, 300),
                        L("评论", 300, 400), L("购物", 300, 500))
        self.assertEqual(ns["host_state"]("某主播", unclear), "same")
        on = make_b4_ns(b4=True, followed=("某主播",))
        on["_ENTRY_FROM_FOLLOWED_LIST"][0] = True
        self.assertEqual(on["host_state"]("某主播", unclear), "unknown")


if __name__ == "__main__":
    unittest.main(verbosity=2)
