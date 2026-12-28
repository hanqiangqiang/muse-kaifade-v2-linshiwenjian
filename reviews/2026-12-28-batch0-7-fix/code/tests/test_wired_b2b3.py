# -*- coding: utf-8 -*-
"""Batch2+3 wiring proof: same frame sequence run with switches
off (old behaviour verbatim) and on (new module path), asserting the
operation-sequence difference is exactly where WIRING-MAP says.

Method (WIRING-MAP 1.5/2.3): AST-extract the real runner functions,
inject ops-recording stubs (tap/key/adb/ocr/alert/save/stay) and a
fake clock.  No phone, no deployment.
Run: python3 tests/test_wired_b2b3.py
"""
import ast
import copy
import os
import random
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import payconfirm as pc
import stopguard as sg

RUNNER = os.path.join(ROOT, "runner.py")
NOW = 1_800_000_000.0

WANT_FUNCS = {
    "_load_batch_module", "batch2_module", "batch3_module",
    "_guard_snapshot", "_stop_snapshot", "_is_guarding",
    "_classify_frame", "_b2_decide", "_b2_coupon_decide",
    "_verify_fail_record", "task_area_lines", "task_area_text",
    "_join_confirmed_gate", "_payment_ledger",
    "_annotate_payment_buttons", "_post_join_record",
    "payment_notification_entry", "save_possibly_joined",
    "_store_path", "_store_lock", "_store_unlock", "_store_load",
    "_payment_account", "_stable_round_id", "_ledger_store_get",
    "_ledger_store_reserve", "_ledger_store_transition",
    "_bag_tap_gate", "_bag_tap_bind", "_foreground_lines",
    "texts", "find", "panel", "popup_kind", "close_popup",
    "guarding_future", "recover_app", "navigate_to_list", "exit_room",
    "btn_kind", "join_button_kind", "panel_pending_tasks",
    "task_buttons", "choose_join_btn", "fan_paid_cta_decision",
    "fan_diamond_confirm", "diamond_fee", "coin_fee",
    "payment_decision", "join_confirmed", "_join_panel_inner",
    "note_room_read_result", "_check_room", "return_to",
    "probe_no_progress",
}
WANT_ASSIGNS = {"POPUPS", "JOIN_KEYS", "FAN_KEYS", "COMMENT_KEYS",
                "_READ_OK_RESULTS", "_PANEL_ANCHORS"}


def L(text, x=360, y=800):
    return {"text": text, "x": x, "y": y, "score": 0.99}


def frame(*lines):
    return {"lines": list(lines)}


LIST_FRAME = frame(L("正在直播", 100, 100), L("某主播", 180, 700))
UNRESP_FRAME = frame(L("抖音无响应。是否将其关闭", 360, 700),
                     L("关闭应用", 247, 1288), L("等待", 216, 1383))
COUPON_FRAME = frame(L("券福利", 360, 800), L("X", 360, 1159))


class FakeTime:
    def __init__(self, now=NOW):
        self.now = now

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s


class RoundStub:
    def __init__(self):
        self.ctx = {"round_id": "r1", "claim": None, "protected": False}

    def get(self):
        return self.ctx


def make_ns(on, guard=None, pj=None, ocr_frames=(), navigate_result=None,
            check_results=(), find_results=()):
    """Namespace with real extracted runner functions + ops stubs.
    `on` flips both batch2/batch3 switches (batch3 depends on 2)."""
    ops = []
    clock = FakeTime()
    state = {"pj": copy.deepcopy(pj), "ocr": list(ocr_frames),
             "check": list(check_results), "find": list(find_results),
             "saved": None}
    def _atomic_json_stub(path, obj):
        state["saved"] = copy.deepcopy(obj)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(__import__("json").dumps(obj))
        return True
    ns = {
        "re": re, "os": os, "sys": sys, "random": random,
        "json": __import__("json"),
        "__file__": RUNNER,
        "CFG": {"batch2_enabled": on, "batch3_enabled": on,
                "device": "dev", "join_at_s": 180, "return_lead_s": 300,
                "mode": "live"},
        "RUNNER_DIR": ROOT, "STATE_DIR": tempfile.mkdtemp(),
        "GUARD": copy.deepcopy(guard), "queue": [],
        "stats": {"joined": 0, "join_remaining": [], "stay_secs": [],
                  "missed": [], "rounds": []},
        "ui_unresolved_streak": [0], "_entry_fail_streak": [0],
        "panelfail_streak": [0], "_nav_fail_streak": [0],
        "_nav_last_force": [0.0], "_panel_last_force": [0.0],
        "_last_probe_restart": [0.0], "_last_probe_check": [0.0],
        "_last_business_progress": [NOW - 400],
        "_BATCH_MODS": {}, "_LAST_REOPEN": [None],
        "_LAST_FORCE_DECISION": [None], "_COUPON_CLOSE_FAILS": {},
        "_LAST_REOPEN_LOGGED": [None], "_B3_DEP_WARNED": [False],
        "_B1": {"shadow": None}, "_B1_CTX": {"round_id": "entry:x"}, "_PATROL_CUTOFF": [None],
        "_PATROL_NEEDS_LIST": [False], "_ROUND": RoundStub(),
        "_round_scope": lambda fn: fn,
        "COORD": None, "COORD_RECENT": {}, "COUPON_SLOTS": set(), "LAST_PANEL_SLOT": None, "time": clock,
        "geo": lambda k: {"exit_xy": (675, 100),
                          "popup_unresponsive_xy": (247, 1288),
                          "popup_coupon_xy": (360, 1159),
                          "popup_result_xy": (360, 1149),
                          "live_title_y": 150, "room_min_y": 500,
                          "icon_fallback_xy": (45, 265),
                          "icon_y": (240, 320)}[k],
        "_b1_load": lambda: False,
        "is_live_list": lambda d: bool(d) and any(
            l["text"] == "正在直播" for l in d.get("lines", [])),
        "is_lock_screen": lambda d: False,
        "is_login_page": lambda d: False,
        "page_stable": lambda d: bool(d) and any(
            "说点什么" in l["text"] for l in d.get("lines", [])),
        "_entry_frame_state": lambda room, d: "unknown",
        "is_followed": lambda name: True,
        "canon_room": lambda name: name,
        "room_key": lambda name: name,
        "iso": lambda t=None: "T",
        "load_possibly_joined": lambda: copy.deepcopy(state["pj"]),
        "_patrol_remaining": lambda: None,
        "_patrol_sleep": lambda s: clock.sleep(s),
        "tap": lambda x, y: ops.append(("tap", x, y)) or {"ok": True},
        "key": lambda c: ops.append(("key", c)),
        "_device_run": lambda args, **kw: ops.append(
            ("adb", " ".join(args))),
        "alog": lambda room, action, result, *a, **kw: ops.append(
            ("alog", room, action, str(result))),
        "_alert": lambda kind, **kw: ops.append(("alert", kind, kw)),
        "diag_shot": lambda room, tag, **kw: ops.append(("diag", tag)),
        "ocr_safe": lambda: state["ocr"].pop(0) if state["ocr"] else None,
        "ocr": lambda: state["ocr"].pop(0) if state["ocr"] else LIST_FRAME,
        "navigate_to_list": lambda: ops.append(("navigate",)) or navigate_result,
        "stay": lambda room, draw, prize="", confirmed=False, passive=False:
            ops.append(("stay", room, confirmed)) or "stay_res",
        "stay_unknown": lambda room, prize: ops.append(("stay_unknown", room)),
        "save_queue": lambda: ops.append(("save_queue",)),
        "room_frame": lambda room, d: d,
        "room_frame_after_comment_tap": lambda room, d: d,
        "first_action_prize_gate": lambda room, prize, draw: None,
        "find_cd": lambda d: 120,
        "join_decision": lambda secs, a=180, b=300: "join",
        "anchored_secs": lambda secs2, anchor, now: (120, False),
        "write_status": lambda *a: None,
        "coord_publish": lambda *a, **kw: None,
        "batch1_set_context": lambda **kw: None,
        "batch1_record": lambda *a, **kw: None,
        "refresh_patrol_peer": lambda now=None: None,
        "patrol_deadline": lambda *a, **kw: (False, None, None),
        "in_gap_window": lambda: False,
        "try_enter_room": lambda room, ax, ay: (
            "entered", frame(L("说点什么", 200, 1400))),
        "wait_icon": lambda room, wait, selected_return=False: (
            [{"x": 60, "y": 265, "text": "01:00"}],
            frame(L("说点什么", 200, 1400)), {"complete": True}),
        "same_host": lambda room, d: True,
        "record_icon_found": lambda room: None,
        "record_no_icon": lambda room, complete=True, reason=None: (60, 1),
        "open_panel": lambda room, hit: None,
        "exit_room_stub": None,
        "handle_panel": lambda room, d, expected=None: "joined",
        "icon_wait_for": lambda room: 30,
        "period_skip_active": lambda room: False,
        "_is_trio_room": lambda room: room in pc.TRIO_ROOMS,
        "check_room": lambda room, x, y, claimed=False, expected=None:
            ops.append(("check_room", room, x, y)) or state["check"].pop(0),
        "find_in_list": lambda room, deadline=None:
            ops.append(("find_in_list", room)) or state["find"].pop(0),
        "_navigate_once_safe": lambda: state["ocr"].pop(0) if state["ocr"] else None,
        "POSSIBLY_JOINED_PATH": os.path.join(tempfile.mkdtemp(), "pj.json"),
        "_guard_alert": lambda room, kind, ctx: ops.append(("guard_alert", kind)),
        "_atomic_json": _atomic_json_stub,
    }
    # save_possibly_joined stub for join flow (real one tested apart):
    # records ledger state at save time so ordering vs taps is visible.
    def save_pj(room, prize, draw, state="possibly_joined",
                paid_total=None, coin_paid_total=None, cleanup_done=None,
                payment_ledger=None):
        state_ = state
        state = ns_state
        ops.append(("save_pj", state_,
                    (payment_ledger or {}).get("state"),
                    paid_total, coin_paid_total))
        pj = dict(state["pj"] or {}, room=room, prize=prize,
                  draw_epoch=draw, state=state_, round_id="r1",
                  paid_total=max((state["pj"] or {}).get("paid_total", 0),
                                 paid_total or 0),
                  coin_paid_total=max(
                      (state["pj"] or {}).get("coin_paid_total", 0),
                      coin_paid_total or 0))
        if payment_ledger is not None:
            pj["payment_ledger"] = copy.deepcopy(payment_ledger)
        state["pj"] = pj
        return True
    ns_state = state
    ns["save_possibly_joined_stub"] = save_pj

    src = open(RUNNER, encoding="utf-8").read()
    tree = ast.parse(src)
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANT_FUNCS:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(n in WANT_ASSIGNS for n in names):
                nodes.append(node)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), RUNNER, "exec"), ns)
    # join-flow tests use the recording save stub; the real
    # save_possibly_joined is exercised in its own test via ns copy.
    ns["_real_save_possibly_joined"] = ns["save_possibly_joined"]
    ns["save_possibly_joined"] = save_pj
    ns["_ops"] = ops
    ns["_state"] = state
    ns["_clock"] = clock
    return ns


def adb_ops(ops):
    return [o for o in ops if o[0] == "adb"]


def tap_ops(ops):
    return [o for o in ops if o[0] == "tap"]


GUARDING = {"room": "某主播", "draw_epoch": NOW + 300, "state": "joined",
            "cleanup_done": False, "round_id": "r1", "prize": "iPhone"}


class TestLoaderAndSnapshots(unittest.TestCase):
    def test_loader_path_and_dependency(self):
        ns = make_ns(True)
        # RUNNER_DIR inserted on sys.path by the loader itself
        self.assertIs(ns["batch2_module"](), sg)
        self.assertIs(ns["batch3_module"](), pc)
        off = make_ns(False)
        self.assertIsNone(off["batch2_module"]())
        self.assertIsNone(off["batch3_module"]())
        dep = make_ns(True)
        dep["CFG"]["batch2_enabled"] = False
        self.assertIsNone(dep["batch3_module"]())   # b3 without b2 = off
        self.assertTrue(any(o[0] == "alog" for o in dep["_ops"]))

    def test_guard_corrupt_defaults_protected_only_when_on(self):
        for on, want in ((False, False), (True, True)):
            ns = make_ns(on)
            def boom():
                raise ValueError("corrupt")
            ns["load_possibly_joined"] = boom
            self.assertIs(ns["_is_guarding"](), want, on)

    def test_stop_snapshot_dual_files_and_corrupt(self):
        ns = make_ns(True)
        with open(os.path.join(ns["STATE_DIR"], "stop_user.json"), "w") as f:
            f.write('{"kind": "user"}')
        with open(os.path.join(ns["STATE_DIR"], "stop_maintenance.json"), "w") as f:
            f.write('{"kind": "maintenance", "task_id": "t1"}')
        st = ns["_stop_snapshot"](sg)
        self.assertFalse(st["can_launch"])
        self.assertEqual(st["blocking_kind"], "user")  # user priority
        # maintenance resume cannot lift the user stop
        dec = sg.decide_maintenance_resume(st, task_id="t1")
        self.assertFalse(dec["can_launch"])
        with open(os.path.join(ns["STATE_DIR"], "stop_user.json"), "w") as f:
            f.write("{broken")
        st = ns["_stop_snapshot"](sg)
        self.assertTrue(st["corrupt"])
        self.assertFalse(st["can_launch"])


class TestForceStopExits(unittest.TestCase):
    def test_unresponsive_guarding_off_silent_on_record_only(self):
        results = {}
        for on in (False, True):
            ns = make_ns(on, guard=GUARDING, pj=GUARDING,
                         ocr_frames=[LIST_FRAME])
            results[on] = (ns["close_popup"]("某主播", UNRESP_FRAME),
                           list(ns["_ops"]))
        self.assertIsNone(results[False][0])          # old: silent None
        self.assertIs(results[True][0], UNRESP_FRAME)  # on: frame back
        for on in (False, True):
            self.assertEqual(tap_ops(results[on][1]), [], on)
            self.assertEqual(adb_ops(results[on][1]), [], on)
        self.assertTrue(any(o[0] == "alog" and o[2] == "强停判定"
                            for o in results[True][1]))

    def test_unresponsive_after_cleanup_closes_both(self):
        guard = dict(GUARDING, draw_epoch=NOW - 60, cleanup_done=True)
        for on in (False, True):
            ns = make_ns(on, guard=guard, pj=guard,
                         ocr_frames=[LIST_FRAME])
            ns["close_popup"]("某主播", UNRESP_FRAME)
            self.assertIn(("tap", 247, 1288), tap_ops(ns["_ops"]), on)
            self.assertTrue(any("monkey" in o[1]
                                for o in adb_ops(ns["_ops"])), on)
            if on:
                self.assertTrue(ns["_LAST_REOPEN"][0]["success"])

    def test_list_three_times_old_force_new_go_next(self):
        for on in (False, True):
            ns = make_ns(on, ocr_frames=[LIST_FRAME],
                         navigate_result=LIST_FRAME)
            out = [ns["note_room_read_result"]("房%d" % i,
                                              "ui_unresolved_list")
                   for i in range(3)]
            if on:
                self.assertEqual(out, [False, False, False])
                self.assertEqual(adb_ops(ns["_ops"]), [])
                self.assertEqual(ns["ui_unresolved_streak"][0], 0)
                self.assertEqual(ns["_entry_fail_streak"][0], 0)
            else:
                self.assertEqual(out, [False, False, True])
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))

    def test_unreadable_three_return_round_30s_old_defer_new_close(self):
        expected = {"room": "某主播", "draw": NOW + 30}
        for on in (False, True):
            ns = make_ns(on, ocr_frames=[LIST_FRAME],
                         navigate_result=LIST_FRAME)
            out = [ns["note_room_read_result"]("某主播", "ui_unresolved",
                                              expected=expected)
                   for _ in range(3)]
            if on:
                self.assertEqual(out, [False, False, True])
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))
                self.assertEqual(ns["ui_unresolved_streak"][0], 0)
                self.assertIsNotNone(ns["_LAST_REOPEN"][0])
            else:
                self.assertEqual(out, [False, False, False])  # 60s defer
                self.assertEqual(adb_ops(ns["_ops"]), [])

    def test_unreadable_three_guarding_new_no_close(self):
        ns = make_ns(True, guard=GUARDING, pj=GUARDING)
        out = [ns["note_room_read_result"]("房%d" % i, "ui_unresolved")
               for i in range(3)]
        self.assertEqual(out, [False, False, False])
        self.assertEqual(adb_ops(ns["_ops"]), [])
        self.assertEqual(ns["ui_unresolved_streak"][0], 2)  # held, not reset

    def test_coupon_exit_fail_old_force_new_never(self):
        for on in (False, True):
            frames = [COUPON_FRAME] * 6
            ns = make_ns(on, ocr_frames=frames, navigate_result=LIST_FRAME)
            ns["exit_room"]("某主播")
            if on:
                self.assertEqual(adb_ops(ns["_ops"]), [])
                self.assertTrue(tap_ops(ns["_ops"]))  # coupon X taps only
            else:
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))

    def test_coupon_under_stop_record_only(self):
        ns = make_ns(True, ocr_frames=[LIST_FRAME])
        with open(os.path.join(ns["STATE_DIR"], "stop_user.json"), "w") as f:
            f.write('{"kind": "user"}')
        out = ns["close_popup"]("某主播", COUPON_FRAME, context="exit_room")
        self.assertIs(out, COUPON_FRAME)
        self.assertEqual(tap_ops(ns["_ops"]), [])

    def test_panelfail_old_force_new_alert_only(self):
        for on in (False, True):
            ns = make_ns(on, ocr_frames=[LIST_FRAME],
                         navigate_result=LIST_FRAME)
            ns["panelfail_streak"][0] = 1
            exits = []
            ns["exit_room"] = lambda room: exits.append(room)
            result = ns["_check_room"]("某主播", 65, 700)
            self.assertEqual(result, "panelfail", on)
            if on:
                self.assertEqual(adb_ops(ns["_ops"]), [])
                self.assertTrue(any(o[0] == "alert" and o[1] == "PANEL_FAIL_2"
                                    for o in ns["_ops"]))
                self.assertEqual(ns["panelfail_streak"][0], 2)  # not reset
                self.assertEqual(exits, ["某主播"])
            else:
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))

    def test_probe_no_popup_old_force_new_check_only(self):
        for on in (False, True):
            ns = make_ns(on, ocr_frames=[LIST_FRAME, LIST_FRAME],
                         navigate_result=LIST_FRAME)
            out = ns["probe_no_progress"]([("某主播", 0, 0)], now=NOW)
            if on:
                self.assertFalse(out)
                self.assertEqual(adb_ops(ns["_ops"]), [])
            else:
                self.assertTrue(out)
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))

    def test_probe_unresponsive_new_closes_path1(self):
        ns = make_ns(True, ocr_frames=[UNRESP_FRAME, LIST_FRAME],
                     navigate_result=LIST_FRAME)
        out = ns["probe_no_progress"]([("某主播", 0, 0)], now=NOW)
        self.assertTrue(out)
        self.assertIn(("tap", 247, 1288), tap_ops(ns["_ops"]))

    def test_navigate_three_fails_old_force_new_classify(self):
        for on in (False, True):
            frames = [None, None, None, LIST_FRAME]
            ns = make_ns(on, ocr_frames=frames)
            out = [ns["navigate_to_list"]() for _ in range(3)]
            if on:
                self.assertEqual(out, [None, None, None])
                self.assertEqual(adb_ops(ns["_ops"]), [])
            else:
                self.assertIs(out[2], LIST_FRAME)
                self.assertTrue(any("force-stop" in o[1]
                                    for o in adb_ops(ns["_ops"])))

    def test_recover_app_without_decision_new_blocked(self):
        ns = make_ns(True, ocr_frames=[LIST_FRAME])
        result = ns["recover_app"]("列表页")   # no decision passed
        self.assertFalse(result["success"])
        self.assertEqual(adb_ops(ns["_ops"]), [])

    def test_return_retry_old_coord_old_reuse_new_retain(self):
        q = {"room": "某主播", "draw": NOW + 200, "prize": "iPhone"}
        for on in (False, True):
            ns = make_ns(on, check_results=["ui_unresolved", "joined"],
                         find_results=[(65, 700), None])
            ns["_LAST_FORCE_DECISION"][0] = {"close_douyin": True}
            ns["_LAST_REOPEN"][0] = sg.make_reopen_result(True)
            out = ns["return_to"](dict(q))
            checks = [o for o in ns["_ops"] if o[0] == "check_room"]
            if on:
                self.assertEqual(out, "retain")
                self.assertEqual(len(checks), 1)   # old coord never re-tapped
            else:
                self.assertEqual(len(checks), 2)   # old fallback reuses coords
                self.assertEqual(checks[1][2:], (65, 700))


PANEL_FRAME = frame(
    L("超级福袋", 359, 707), L("福袋奖品 iPhone", 200, 846),
    L("福袋任务", 108, 1172),
    L("加入粉丝团", 130, 1227), L("未达成", 637, 1227),
    L("发送评论", 130, 1265), L("未达成", 637, 1265),
    L("加入粉丝团（1钻）", 359, 1357))
CONFIRM_DIALOG = frame(
    L("超级福袋", 359, 707), L("确认支付", 359, 900),
    L("确认一键支付1钻石加入粉丝团吗", 359, 1000),
    L("确认并不再提醒", 359, 1150))
PANEL_FAN_DONE = frame(
    L("超级福袋", 359, 707), L("福袋奖品 iPhone", 200, 846),
    L("福袋任务", 108, 1172),
    L("加入粉丝团", 130, 1227), L("已达成", 637, 1227),
    L("发送评论", 130, 1265), L("未达成", 637, 1265))
CONFIRMED_FRAME = frame(
    L("超级福袋", 359, 707), L("任务已完成等待开奖", 359, 1000),
    L("加入粉丝团", 130, 1227), L("已达成", 637, 1227),
    L("发送评论", 130, 1265), L("已达成", 637, 1265))


class TestPaymentWiring(unittest.TestCase):
    def _join_ns(self, on, post_frames, verify_frames):
        ns = make_ns(on, ocr_frames=list(post_frames))
        verify = list(verify_frames)
        ns["reopen_panel_verify"] = lambda room, d: verify.pop(0)
        return ns

    def test_fan_paid_full_flow_ledger_order_and_status(self):
        for on in (False, True):
            ns = self._join_ns(
                on,
                post_frames=[PANEL_FRAME, CONFIRM_DIALOG, CONFIRMED_FRAME,
                             CONFIRMED_FRAME],
                verify_frames=[PANEL_FRAME, PANEL_FAN_DONE,
                               CONFIRMED_FRAME])
            out = ns["_join_panel_inner"]("某主播", PANEL_FRAME, 120, "iPhone")
            self.assertTrue(out, on)
            ops = ns["_ops"]
            taps = tap_ops(ops)
            # fan task row, fan_paid CTA, confirm button, comment row
            self.assertEqual(taps, [("tap", 130, 1227), ("tap", 359, 1357),
                                    ("tap", 359, 1150), ("tap", 130, 1265)],
                             (on, ops))
            alerts = [o for o in ops if o[0] == "alert"
                      and o[1] == "payment_made"]
            self.assertEqual(len(alerts), 1, (on, ops))
            if on:
                self.assertEqual(alerts[0][2]["payment_status"],
                                 "submitted_pending_verify")
                self.assertIn("某主播", alerts[0][2]["notify_text"])
                self.assertIn("1钻石", alerts[0][2]["notify_text"])
                # reserve save -> CTA tap -> confirm tap -> submitted save
                kinds = [(o[0], o[2] if o[0] == "save_pj" else o[1:])
                         for o in ops]
                i_res = next(i for i, o in enumerate(ops)
                             if o[0] == "save_pj" and o[2] == "reserved")
                i_cta = ops.index(("tap", 359, 1357))
                i_conf = ops.index(("tap", 359, 1150))
                i_sub = next(i for i, o in enumerate(ops)
                             if o[0] == "save_pj"
                             and o[2] == "submitted_pending_verify")
                self.assertLess(i_res, i_cta)
                self.assertLess(i_conf, i_sub)
                self.assertEqual(
                    ns["_state"]["pj"]["payment_ledger"]["state"],
                    "submitted_pending_verify")
            else:
                self.assertEqual(alerts[0][2]["payment_status"], "confirmed")

    def test_balance_only_coin_old_pays_new_no_pay(self):
        balance = frame(L("超级福袋", 359, 707), L("余额1抖币", 200, 900),
                        L("立即支付", 359, 1150))
        panel_no_cta = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        for on in (False, True):
            ns = self._join_ns(on, post_frames=[balance, CONFIRMED_FRAME],
                               verify_frames=[CONFIRMED_FRAME])
            out = ns["_join_panel_inner"]("某主播", panel_no_cta, 120,
                                         "iPhone")
            taps = tap_ops(ns["_ops"])
            if on:
                self.assertFalse(out)
                self.assertNotIn(("tap", 359, 1150), taps)  # no pay tap
                self.assertTrue(any(o[0] == "alert" for o in ns["_ops"]))
                self.assertTrue(any(o[0] == "stay" and not o[2]
                                    for o in ns["_ops"]))  # guard unconfirmed
            else:
                self.assertIn(("tap", 359, 1150), taps)     # old coin_fee pays

    def test_recharge_screen_new_do_not_click(self):
        recharge = frame(L("超级福袋", 359, 707), L("充值并支付", 359, 900),
                         L("应付1抖币", 200, 1000), L("立即支付", 359, 1150))
        panel_no_cta = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        ns = self._join_ns(True, post_frames=[recharge],
                           verify_frames=[CONFIRMED_FRAME])
        out = ns["_join_panel_inner"]("某主播", panel_no_cta, 120, "iPhone")
        self.assertFalse(out)
        self.assertNotIn(("tap", 359, 1150), tap_ops(ns["_ops"]))
        self.assertTrue(any(o[0] == "alert"
                            and o[1] == "payment_do_not_click"
                            for o in ns["_ops"]))


class TestConfirmationAndShopping(unittest.TestCase):
    def test_chat_sentences_old_confirms_new_not(self):
        chat = frame(L("任务已完成等待开奖", 200, 1000),
                     L("说点什么", 200, 1400))
        for on, want in ((False, True), (True, False)):
            ns = make_ns(on)
            self.assertIs(ns["_join_confirmed_gate"]("某主播", chat), want, on)

    def test_task_area_anchor_and_y_gap(self):
        ns = make_ns(True)
        same = frame(L("超级福袋", 359, 707),
                     L("任务已完成等待开奖", 359, 1000))
        far = frame(L("超级福袋", 359, 707), L("任务已完成", 359, 800),
                    L("等待开奖", 359, 1000))
        neg = frame(L("超级福袋", 359, 707),
                    L("任务已完成等待开奖", 359, 1000),
                    L("加入粉丝团", 130, 1227), L("未达成", 637, 1227))
        assistant = frame(L("可前往通知消息-超级福袋助手查看", 360, 966),
                          L("任务已完成等待开奖", 359, 1100))
        self.assertTrue(ns["_join_confirmed_gate"]("某主播", same))
        self.assertFalse(ns["_join_confirmed_gate"]("某主播", far))
        self.assertFalse(ns["_join_confirmed_gate"]("某主播", neg))
        self.assertFalse(ns["_join_confirmed_gate"]("某主播", assistant))
        self.assertEqual(ns["task_area_lines"](assistant), [])

    def test_trio_substitute_old_confirms_new_not(self):
        trio = frame(L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
                     L("发送评论", 130, 1227), L("已达成", 637, 1227),
                     L("已加入粉丝团", 130, 1265))
        for on, want in ((False, True), (True, False)):
            ns = make_ns(on)
            self.assertIs(ns["_join_confirmed_gate"]("陈伯", trio), want, on)

    def test_shopping_annotation_only(self):
        ns = make_ns(True)
        row_only = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265))
        btn = ns["task_buttons"](row_only)
        self.assertIsNone(pc.decide_shopping_fan_click(btn))
        big = frame(
            L("超级福袋", 359, 707), L("福袋任务", 108, 1172),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("发送评论", 130, 1265), L("未达成", 637, 1265),
            L("加入购物粉丝团并关注主播", 359, 1357))
        btn = ns["task_buttons"](big)
        shop = [b for b in btn if b.get("_join_kind") == "fan_shop"]
        self.assertEqual(len(shop), 1)
        self.assertEqual(shop[0]["area"], "bottom_cta")
        self.assertIs(pc.decide_shopping_fan_click(btn), shop[0])
        # chat quoting the full label, unannotated: never tapped
        chat = frame(L("加入购物粉丝团并关注主播", 180, 1100),
                     L("发送评论", 130, 1265), L("未达成", 637, 1265))
        btn = ns["task_buttons"](chat)
        self.assertIsNone(pc.decide_shopping_fan_click(btn))
        self.assertIsNone(pc.decide_shopping_fan_click(
            [{"text": "加入购物粉丝团并关注主播", "x": 359, "y": 1357}]))
        # 并点亮 variant below the task row is annotated too
        variant = frame(
            L("超级福袋", 359, 707),
            L("加入购物粉丝团", 130, 1227), L("未达成", 637, 1227),
            L("加入购物粉丝团并点亮", 359, 1357))
        btn = ns["task_buttons"](variant)
        self.assertIsNotNone(pc.decide_shopping_fan_click(btn))


class TestSavePossiblyJoinedFields(unittest.TestCase):
    def test_fields_only_when_on_and_ledger_carried(self):
        for on in (False, True):
            ns = make_ns(on)
            save = ns["_real_save_possibly_joined"]
            # load returns the just-saved record for the equality check
            ns["load_possibly_joined"] = lambda: copy.deepcopy(
                ns["_state"]["saved"])
            ok = save("某主播", "iPhone", NOW + 300, state="joined",
                      cleanup_done=False)
            self.assertTrue(ok, on)
            rec = ns["_state"]["saved"]
            if on:
                self.assertIs(rec["cleanup_done"], False)
                self.assertEqual(rec["payment_ledger"]["state"], "none")
                ledger, reserved = pc.ledger_reserve(
                    rec["payment_ledger"], 1, "diamond")
                self.assertTrue(reserved)
                ok = save("某主播", "iPhone", NOW + 300, state="joined",
                          paid_total=1, cleanup_done=True,
                          payment_ledger=ledger)
                self.assertTrue(ok)
                rec = ns["_state"]["saved"]
                self.assertIs(rec["cleanup_done"], True)
                self.assertEqual(rec["payment_ledger"]["state"], "reserved")
            else:
                self.assertNotIn("cleanup_done", rec)
                self.assertNotIn("payment_ledger", rec)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules["__main__"])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("PASS %d/%d" % (result.testsRun - len(result.failures)
                          - len(result.errors), result.testsRun))
    sys.exit(0 if result.wasSuccessful() else 1)
