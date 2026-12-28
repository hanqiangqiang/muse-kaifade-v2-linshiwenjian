# -*- coding: utf-8 -*-
"""Batch4+5 wiring proof: same frame/input sequence run with switches
off (old behaviour verbatim) and on (entry.py/schedule.py path),
asserting the operation-sequence difference is exactly where
WIRING-MAP 3.2/4.2 + CALIBERS 1.4 say.

Method: AST-extract the real runner functions, inject ops-recording
stubs (tap/ocr/alert/exit/save) and a fake clock.  No phone, no
deployment.  Run: python3 tests/test_wired_b4b5.py
"""
import ast
import copy
import json
import os
import re
import sys
import tempfile
import threading
import uuid
from pathlib import Path
import unittest
from contextvars import ContextVar
import datetime as _dt_module
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import entry as en
import schedule as sc
import shadow as sh
import stopguard as sg

RUNNER = os.path.join(ROOT, "runner.py")
NOW = datetime(2026, 12, 28, 12, 0).timestamp()

WANT_FUNCS = {
    "_load_batch_module", "batch2_module", "batch3_module",
    "batch4_module", "batch5_module",
    "_probe_timer", "_probe_mark_first_jump", "_probe_mark_progress",
    "_probe_state_path", "_save_probe_timer", "_start_probe_thread",
    "_save_list_alias", "_load_list_aliases",
    "_probe_legit_begin", "_probe_legit_end",
    "_unconfirmed_tracker", "_save_unconfirmed_tracker",
    "_record_unconfirmed_round", "_record_panel_fail_b4",
    "_no_icon_key", "_no_icon_state", "_no_icon_reentry",
    "_save_no_icon_reentry", "_clear_no_icon_episode",
    "_no_icon_use_return_retry", "_LogicalReadScope",
    "_logical_read_scope", "_run_logical_read",
    "followed_status", "_identity_phase", "_queue_entry",
    "_known_rounds", "_same_prize_for_round",
    "_guard_snapshot", "_stop_snapshot", "_is_guarding",
    "_classify_frame", "_b2_decide", "_verify_fail_record",
    "_post_join_record", "texts", "find", "panel", "popup_kind",
    "ocr_fix", "room_key", "is_followed", "canon_room",
    "is_double_room", "dedupe_queue_entries", "save_queue",
    "import_user_queue", "load_queue", "_user_reminder_notify",
    "_after_draw_read_next",
    "prize_priority", "is_low_value_phone", "xiaomi_low_value_gate",
    "xiaomi_low_gate_block", "first_action_prize_gate",
    "effective_return_lead", "queue_patrol_eligibility",
    "pick_queue", "conflict_top",
    "_record_prize_seen", "clean_prize_name", "prize_category",
    "_rstate", "no_icon_cooldown_s", "non_target_cooldown_s",
    "record_no_icon", "record_icon_found", "record_non_target",
    "ocr", "ocr_safe", "_ocr_once", "ocr_region", "ocr_region_safe",
    "host_state", "same_host", "room_frame", "comment_composer_ok",
    "_entry_frame_state", "try_enter_room", "_try_enter_room_legacy",
    "_try_enter_room_b4", "icon_hits",
    "note_room_read_result", "probe_no_progress", "_check_room",
    "handle_panel", "coord_sync", "is_redpacket", "prize_period",
    "return_to",
}
WANT_ASSIGNS = {"POPUPS", "GEO_DEFAULT", "_READ_OK_RESULTS",
                "ROOM_ALIAS", "ROOM_PREFIX_ALIAS", "NON_TARGET_COOLDOWN",
                "REDPACKET", "_ACCESSORY_RE", "PRIZE_PERIODS"}


def L(text, x=360, y=800, score=0.99):
    return {"text": text, "x": x, "y": y, "score": score}


def frame(*lines):
    return {"lines": list(lines)}


LIST_FRAME = frame(L("正在直播", 100, 100), L("某主播", 180, 700))
ENTERED_FRAME = frame(L("某主播", 180, 92), L("说点什么", 200, 1400),
                      L("关注", 300, 92), L("粉丝", 300, 200),
                      L("直播", 300, 300), L("评论", 300, 400))
BLUR_FRAME = frame(L("12:00", 100, 24), L("X", 675, 102))
UNKNOWN_FRAME = frame(L("12:00", 100, 24), L("随机文字", 360, 800),
                      L("另一行", 360, 900))
LOADING_FRAME = frame(L("12:00", 100, 24), L("加载中", 360, 800))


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


class CoordStub:
    """Exact-name coord stand-in; peer_claimed configurable."""

    def __init__(self):
        self.claimed = set()  # (room, draw)
        self.shadow_calls = []

    def followed_known(self, room_key, name, followed):
        if not followed:
            return None
        return name in followed

    def core_match(self, a, b):
        return a == b

    def same_room_strict(self, a, b):
        return a == b

    def peer_claimed(self, room_key, room, draw, peer, now):
        return (room, draw) in self.claimed

    def decide(self, *a, **kw):
        return "join", "无协同冲突", None

    def try_join_claim(self, *a, **kw):
        return True, {"claim_key": "k", "claim_draw": a[3],
                      "claim_token": "t", "owner": "me",
                      "account": "me", "reason": "ok", "peer_age": 0}


def make_ns(b4=False, b5=False, b2=False, frames=(), now=NOW,
            followed=("某主播", "另一主播", "陈伯", "陈伯(全能王)")):
    ops = []
    clock = FakeTime(now)
    state = {"frames": list(frames), "req_calls": 0, "req_fail": 0,
             "wait_icon": [], "handle": [], "open_panel": [],
             "classify": "target", "secs": 100, "prize": "iPhone17"}
    coord = CoordStub()
    ns = {
        "re": re, "os": os, "sys": sys, "json": json,
        "threading": threading, "ContextVar": ContextVar,
        "uuid": uuid, "Path": Path, "datetime": _dt_module,
        "__file__": RUNNER,
        "CFG": {"batch2_enabled": b2, "batch3_enabled": False,
                "batch4_enabled": b4, "batch5_enabled": b5,
                "followed_rooms": list(followed),
                "low_value_gate": True, "join_at_s": 180,
                "return_lead_s": 300, "mode": "live",
                "icon_wait_s": 30, "device_id": "huawei"},
        "RUNNER_DIR": ROOT, "STATE_DIR": tempfile.mkdtemp(),
        "GUARD": None, "queue": [], "COORD_SHADOW": [],
        "COORD": coord, "COORD_ID": "huawei", "COORD_PEER": [None],
        "COORD_SEEN": set(), "COORD_RECENT": {},
        "stats": {"discovered": 0, "joined": 0, "join_remaining": [],
                  "stay_secs": [], "missed": [], "rounds": []},
        "visited_at": {}, "panelfail_streak": [0],
        "ui_unresolved_streak": [0], "_entry_fail_streak": [0],
        "_nav_fail_streak": [0], "_panel_last_force": [0.0],
        "_last_probe_restart": [0.0], "_last_probe_check": [0.0],
        "_last_business_progress": [now - 400],
        "_BATCH_MODS": {}, "_LAST_REOPEN": [None],
        "_LAST_FORCE_DECISION": [None], "_COUPON_CLOSE_FAILS": {},
        "_LAST_REOPEN_LOGGED": [None], "_B3_DEP_WARNED": [False],
        "_B5_DEP_WARNED": [False],
        "_PROBE_TIMER": [None], "_UNCONFIRMED_TRACKER": [None],
        "_NO_ICON_STATE": [None], "_LAST_ENTRY_DECISION": [None],
        "_LAST_ENTRY_COUNT": [None], "_LAST_IDENTITY_DECISION": [None],
        "_LAST_ENTRY_DEADLINE": [None], "_PROBE_THREAD": [None],
        "_PROBE_THREAD_DISABLED": True,
        "_LAST_OCR_FRAME": [None], "_LAST_UNREADABLE_FRAME": [None],
        "_SUPPRESS_UNREADABLE_COUNT": [False], "_ENTERED_AT": {},
        "_LAST_LIST_TITLE": {}, "_LAST_STAY_FRAME": [None],
        "_READ_SCOPE": ContextVar("logical_read_scope", default=None),
        "_DISPATCH_DEADLINE": ContextVar("dispatch_deadline", default=None),
        "_ENTRY_DEADLINE": ContextVar("entry_deadline", default=None),
        "_B1": {"shadow": None}, "_B1_CTX": {"round_id": "entry:x"}, "_B1_LAST_FRAME": [None],
        "_PATROL_CUTOFF": [None], "_PATROL_NEEDS_LIST": [False],
        "_ROUND": RoundStub(), "_round_scope": lambda fn: fn,
        "COUPON_SLOTS": set(), "LAST_PANEL_SLOT": (57, 255),
        "DOUBLE_ROOMS": {"贾乃亮"}, "YIELD_SUPPRESS": {},
        "YIELD_EVENTS": [], "room_state": {}, "nobag_until": {},
        "nobag_count": {}, "prize_skip_until": {},
        "_BIZ_ALERTED": {}, "_USER_QUEUE_IMPORT_LOCK": threading.Lock(),
        "_coord_pub_at": [0], "_ocr_seq": [0],
        "_ENTRY_FROM_FOLLOWED_LIST": [False],
        "time": clock,
        "geo": lambda k: {"exit_xy": (675, 100),
                          "popup_unresponsive_xy": (247, 1288),
                          "popup_coupon_xy": (360, 1159),
                          "popup_result_xy": (360, 1149),
                          "live_title_y": 150, "room_min_y": 500,
                          "icon_y": (240, 320),
                          "icon_fallback_xy": (45, 265)}[k],
        "_b1_on": lambda kind: False, "_b1_load": lambda: False,
        "_b1_observe_ocr": lambda d, rid=None: None,
        "_b1_frame_fields": lambda d: {},
        "batch1_set_context": lambda **kw: None,
        "batch1_record": lambda *a, **kw: None,
        "is_live_list": lambda d: bool(d) and any(
            l["text"] == "正在直播" for l in d.get("lines", [])),
        "is_drawer": lambda d: False,
        "is_lock_screen": lambda d: False,
        "is_login_page": lambda d: False,
        "page_stable": lambda d: bool(d) and any(
            "说点什么" in l["text"] for l in d.get("lines", [])),
        "iso": lambda t=None: datetime.fromtimestamp(
            t or clock.now).isoformat(timespec="seconds"),
        "load_possibly_joined": lambda: None,
        "guarding_future": lambda: bool(ns["GUARD"]),
        "_patrol_remaining": lambda: None,
        "_patrol_sleep": lambda s: (ops.append(("sleep", round(s, 2))),
                                    clock.sleep(s))[1],
        "tap": lambda x, y: ops.append(
            ("tap", x, y, round(clock.now - now, 2))) or {"ok": True},
        "key": lambda c: ops.append(("key", c)),
        "alog": lambda room, action, result, *a, **kw: ops.append(
            ("alog", room, action, str(result))),
        "_alert": lambda kind, **kw: ops.append(("alert", kind, kw)),
        "diag_shot": lambda room, tag, **kw: ops.append(("diag", tag)),
        "clog": lambda *a: ops.append(("clog",) + a),
        "_append": lambda *a, **kw: True,
        "navigate_to_list": lambda: ops.append(("navigate",)),
        "exit_room": lambda room: ops.append(("exit_room", room)),
        "recover_app": lambda room, decision=None: ops.append(
            ("recover", room)),
        "close_popup": lambda room, d, allow_back=False, context="x",
        entry_point=None: ops.append(("close_popup", context)) or frame(),
        "write_status": lambda *a: None,
        "coord_publish": lambda *a, **kw: None,
        "coord_sync": lambda: None,
        "refresh_patrol_peer": lambda now=None: None,
        "patrol_deadline": lambda *a, **kw: (False, None, None),
        "in_gap_window": lambda: False,
        "icon_wait_for": lambda room: 30,
        "save_room_state": lambda: ops.append(("save_room_state",)),
        "_atomic_json": lambda path, obj: (
            ops.append(("atomic", os.path.basename(path))),
            open(path, "w", encoding="utf-8").write(
                json.dumps(obj, ensure_ascii=False)), True)[-1],
        "normalize_prize_text": lambda t: t or "",
        "prize_segment": lambda txt: txt,
        "prize_of": lambda seg: state["prize"],
        "explicit_non_target_product": lambda seg: (
            "电瓶车" if "电瓶车" in (seg or "") else None),
        "classify_panel": lambda txt, seg="", room=None: state["classify"],
        "find_cd": lambda d: state["secs"],
        "join_decision": lambda secs, a=180, b=300: "join",
        "panel_pending_tasks": lambda txt, lines: False,
        "_join_confirmed_gate": lambda room, d: False,
        "record_target_prize": lambda room, prize: None,
        "queued_target_after": lambda *a: None,
        "record_uncertain_cooldown": lambda room, secs: 600,
        "stay": lambda room, draw, prize="", confirmed=False,
        passive=False: ops.append(("stay", room, confirmed)) or "res",
        "stay_unknown": lambda room, prize: ops.append(
            ("stay_unknown", room)),
        "join_panel": lambda room, d, secs, prize: ops.append(
            ("join_panel", room, secs)) or True,
        "_capture": lambda ok, detail: ok,
        "_is_trio_room": lambda room: any(
            x in str(room or "") for x in ("陈泽", "陈伯", "旭旭宝宝")),
    }

    def ocr_safe_stub():
        if state["frames"]:
            item = state["frames"].pop(0)
            if callable(item):
                return item()
            return copy.deepcopy(item)
        return None

    ns["ocr_safe"] = ocr_safe_stub

    def req_stub(path, data=None, timeout=15):
        state["req_calls"] += 1
        if state["req_fail"] > 0:
            state["req_fail"] -= 1
            raise RuntimeError("502")
        return copy.deepcopy(ENTERED_FRAME)

    ns["_req"] = req_stub
    ns["_ops"] = ops
    ns["_state"] = state
    ns["_clock"] = clock
    ns["_coord"] = coord
    src = open(RUNNER, encoding="utf-8").read()
    tree = ast.parse(src)
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) \
                and node.name in WANT_FUNCS:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets
                     if isinstance(t, ast.Name)]
            if any(n in WANT_ASSIGNS for n in names):
                nodes.append(node)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), RUNNER, "exec"),
         ns)
    # extracted ocr_safe would shadow the frame-sequence stub
    ns["ocr_safe"] = ocr_safe_stub
    return ns


def taps(ops):
    return [o for o in ops if o[0] == "tap"]


class TestLoaders(unittest.TestCase):
    def test_batch5_depends_on_batch4(self):
        dep = make_ns(b4=False, b5=True)
        self.assertIsNone(dep["batch5_module"]())
        self.assertTrue(any(o[0] == "alog" for o in dep["_ops"]))
        both = make_ns(b4=True, b5=True)
        self.assertIs(both["batch4_module"](), en)
        self.assertIs(both["batch5_module"](), sc)
        off = make_ns()
        self.assertIsNone(off["batch4_module"]())
        self.assertIsNone(off["batch5_module"]())


class TestEntrySessionWiring(unittest.TestCase):
    def test_list_rhythm_0_3_6_9_both(self):
        for on in (False, True):
            ns = make_ns(b4=on, frames=[LIST_FRAME] * 6)
            state, _d = ns["try_enter_room"]("某主播", 65, 700)
            self.assertEqual(state, "list")
            self.assertEqual([t[3] for t in taps(ns["_ops"])],
                             [0, 3, 6, 9])

    def test_unknown_reread_to_25_only_when_on(self):
        off = make_ns(frames=[UNKNOWN_FRAME] * 8)
        state, _ = off["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertLess(off["_clock"].now - NOW, 12)  # old: leaves early
        on = make_ns(b4=True, frames=[UNKNOWN_FRAME] * 30)
        state, _ = on["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertGreaterEqual(on["_clock"].now - NOW, 25)
        self.assertEqual(len(taps(on["_ops"])), 1)  # stop tapping, reread
        self.assertEqual(on["_LAST_ENTRY_COUNT"][0], 1)  # counted once

    def test_blur_dual_limit_min_first10_total25(self):
        # blur first seen at t=3 -> exit at 13, count once
        on = make_ns(b4=True, frames=[BLUR_FRAME] * 30)
        state, _ = on["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertAlmostEqual(on["_clock"].now - NOW, 13, delta=1.3)
        self.assertEqual(on["_LAST_ENTRY_COUNT"][0], 1)
        # blur first seen late (~19.8) -> total 25 cap wins, not +10
        late = make_ns(b4=True,
                       frames=[UNKNOWN_FRAME] * 15 + [BLUR_FRAME] * 20)
        state, _ = late["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "unknown")
        self.assertAlmostEqual(late["_clock"].now - NOW, 25, delta=1.3)
        self.assertEqual(late["_LAST_ENTRY_COUNT"][0], 1)

    def test_blur_then_entered_within_limit_no_count(self):
        on = make_ns(b4=True,
                     frames=[BLUR_FRAME, BLUR_FRAME, ENTERED_FRAME])
        state, _ = on["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "entered")
        self.assertEqual(on["_LAST_ENTRY_COUNT"][0], 0)

    def test_empty_frame_not_blur_loading_not_entered(self):
        ns = make_ns(b4=True)
        self.assertEqual(ns["_entry_frame_state"]("某主播", frame()),
                         "unknown")
        self.assertEqual(ns["_entry_frame_state"]("某主播", BLUR_FRAME),
                         "blur")
        self.assertEqual(
            ns["_entry_frame_state"]("某主播", LOADING_FRAME), "loading")
        # content line present -> not blur (threshold 0,宁漏不错)
        almost = frame(L("12:00", 100, 24), L("正文", 360, 800))
        self.assertEqual(ns["_entry_frame_state"]("某主播", almost),
                         "unknown")
        self.assertEqual(sh.classify(BLUR_FRAME)["category"],
                         "blur_loading")
        self.assertEqual(sh.classify(frame())["category"], "empty_frame")

    def test_missed_slot_no_catchup_tap_after_12(self):
        def slow_list():
            ns_on["_clock"].now += 10  # frame completes at t=13
            return copy.deepcopy(LIST_FRAME)

        ns_on = make_ns(b4=True, frames=[slow_list] + [LIST_FRAME] * 4)
        state, _ = ns_on["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "list")
        self.assertEqual(len(taps(ns_on["_ops"])), 1)  # no catch-up tap

        def slow_list_off():
            ns_off["_clock"].now += 10
            return copy.deepcopy(LIST_FRAME)

        ns_off = make_ns(frames=[slow_list_off] + [LIST_FRAME] * 6)
        ns_off["try_enter_room"]("某主播", 65, 700)
        self.assertTrue(any(t[3] >= 12 for t in taps(ns_off["_ops"])))

    def test_stale_entered_after_deadline_not_driven(self):
        on = make_ns(b4=True,
                     frames=[UNKNOWN_FRAME] * 19 + [ENTERED_FRAME])
        state, _ = on["try_enter_room"]("某主播", 65, 700)
        self.assertEqual(state, "unknown")  # late result not driven
        self.assertEqual(on["_LAST_ENTRY_COUNT"][0], 1)


class TestIdentityWiring(unittest.TestCase):
    def test_name_unclear_followed_list_trust_deleted(self):
        unclear = frame(L("说点什么", 200, 1400), L("关注", 300, 92))
        off = make_ns()
        off["_ENTRY_FROM_FOLLOWED_LIST"][0] = True
        self.assertEqual(off["host_state"]("某主播", unclear), "same")
        on = make_ns(b4=True)
        on["_ENTRY_FROM_FOLLOWED_LIST"][0] = True
        self.assertEqual(on["host_state"]("某主播", unclear), "unknown")
        self.assertEqual(on["_LAST_IDENTITY_DECISION"][0]["action"],
                         "reread_name")

    def test_continue_actual_accounting_no_inherit(self):
        other = frame(L("另一主播", 180, 92), L("说点什么", 200, 1400))
        off = make_ns()
        self.assertEqual(off["host_state"]("某主播", other), "other")
        on = make_ns(b4=True)
        self.assertEqual(on["host_state"]("某主播", other), "same")
        dec = on["_LAST_IDENTITY_DECISION"][0]
        self.assertEqual(dec["action"], "continue_actual")
        self.assertEqual(dec["accounting_room"], "另一主播")
        self.assertFalse(dec["inherit_claim"] or dec["inherit_pay"]
                         or dec["inherit_join"] or dec["inherit_draw"])

    def test_impostor_and_unfollowed_blocked(self):
        on = make_ns(b4=True)
        impostor = frame(L("某主播同款店", 180, 92),
                         L("说点什么", 200, 1400))
        self.assertEqual(on["host_state"]("某主播", impostor), "other")
        self.assertEqual(on["_LAST_IDENTITY_DECISION"][0]["action"],
                         "block_impostor")
        stranger = frame(L("陌生人", 180, 92), L("说点什么", 200, 1400))
        self.assertEqual(on["host_state"]("某主播", stranger), "other")
        self.assertEqual(on["_LAST_IDENTITY_DECISION"][0]["action"],
                         "block_unfollowed")

    def test_followed_status_three_state(self):
        on = make_ns(b4=True, followed=())
        self.assertIsNone(on["followed_status"]("某主播"))
        self.assertFalse(on["is_followed"]("某主播"))  # hold, not放行
        entered = frame(L("某主播", 180, 92), L("说点什么", 200, 1400))
        self.assertEqual(on["host_state"]("某主播", entered), "unknown")
        self.assertEqual(on["_LAST_IDENTITY_DECISION"][0]["action"],
                         "hold_followed_unknown")
        on2 = make_ns(b4=True)
        self.assertIs(on2["followed_status"]("某主播"), True)
        # return round with unknown eligibility holds, not missed
        hold = make_ns(b4=True, followed=())
        q = {"room": "某主播", "prize": "iPhone17", "draw": NOW + 100}
        self.assertEqual(hold["return_to"](dict(q)), "retain")
        self.assertEqual(hold["stats"]["missed"], [])
        off = make_ns(followed=())
        self.assertIsNone(off["return_to"](dict(q)))
        self.assertEqual(off["stats"]["missed"], ["某主播"])
        self.assertIs(on2["followed_status"]("陌生人"), False)


class TestLogicalReadBudget(unittest.TestCase):
    def test_ocr_total_2_not_3_and_502_no_count(self):
        off = make_ns()
        off["_state"]["req_fail"] = 99
        with self.assertRaises(RuntimeError):
            off["ocr"]()
        self.assertEqual(off["_state"]["req_calls"], 3)  # old range(3)
        on = make_ns(b4=True)
        on["_state"]["req_fail"] = 99
        with self.assertRaises(RuntimeError):
            on["ocr"]()
        self.assertEqual(on["_state"]["req_calls"], 2)  # total incl first

    def test_outer_reread_does_not_amplify(self):
        on = make_ns(b4=True)
        on["_state"]["req_fail"] = 99
        on["ocr_safe"] = lambda: on["ocr"]() if False else _safe(on)
        unclear = frame(L("说点什么", 200, 1400))
        with self.assertRaises(Exception):
            on["room_frame"]("某主播", unclear)
        self.assertEqual(on["_state"]["req_calls"], 2)
        off = make_ns()
        off["_state"]["req_fail"] = 99
        off["ocr_safe"] = lambda: _safe(off)
        with self.assertRaises(Exception):
            off["room_frame"]("某主播", unclear)
        self.assertEqual(off["_state"]["req_calls"], 6)  # 3 x outer 2

    def test_retry_once_then_success(self):
        on = make_ns(b4=True)
        on["_state"]["req_fail"] = 1
        d = on["ocr"]()
        self.assertTrue(d["lines"])
        self.assertEqual(on["_state"]["req_calls"], 2)
        self.assertIsNotNone(on["_LAST_OCR_FRAME"][0]["request_id"])


def _safe(ns):
    try:
        return ns["ocr"]()
    except Exception:
        return None


class TestProbeAndTrackers(unittest.TestCase):
    def test_probe_legit_wait_deducted_no_force(self):
        on = make_ns(b4=True, b2=True, frames=[LIST_FRAME])
        timer = on["_probe_timer"]()
        timer.mark_first_jump(NOW)
        timer.add_legit_interval(NOW, NOW + 400, "browse")
        self.assertFalse(on["probe_no_progress"](
            [("某主播", 65, 700)], now=NOW + 400, legit_wait=False))
        self.assertFalse(any(o[0] in ("recover", "close_popup")
                             for o in on["_ops"]))

    def test_probe_no_popup_check_only_vs_old_force(self):
        on = make_ns(b4=True, b2=True, frames=[LIST_FRAME])
        on["_probe_timer"]().mark_first_jump(NOW)
        self.assertFalse(on["probe_no_progress"](
            [("某主播", 65, 700)], now=NOW + 301))
        self.assertFalse(any(o[0] in ("recover", "close_popup")
                             for o in on["_ops"]))
        off = make_ns(frames=[LIST_FRAME])
        self.assertTrue(off["probe_no_progress"](
            [("某主播", 65, 700)], now=NOW + 301))
        self.assertTrue(any(o[0] == "recover" for o in off["_ops"]))

    def test_probe_unresponsive_guarding_record_only(self):
        unresp = frame(L("抖音无响应。是否将其关闭", 360, 700),
                       L("关闭应用", 247, 1288), L("等待", 216, 1383))
        on = make_ns(b4=True, b2=True, frames=[unresp])
        on["GUARD"] = {"room": "某主播", "draw_epoch": NOW + 600,
                       "state": "joined", "cleanup_done": False}
        on["_probe_timer"]().mark_first_jump(NOW)
        self.assertFalse(on["probe_no_progress"](
            [("某主播", 65, 700)], now=NOW + 301))
        self.assertFalse(any(o[0] == "close_popup" for o in on["_ops"]))
        # not guarding: close via unresponsive path
        on2 = make_ns(b4=True, b2=True, frames=[unresp, frame()])
        on2["_probe_timer"]().mark_first_jump(NOW)
        self.assertTrue(on2["probe_no_progress"](
            [("某主播", 65, 700)], now=NOW + 301))
        self.assertTrue(any(o[0] == "close_popup" for o in on2["_ops"]))

    def test_unconfirmed_two_rounds_alert_once(self):
        on = make_ns(b4=True)
        on["_record_unconfirmed_round"]("某主播", False, NOW + 100)
        self.assertFalse(any(o[0] == "alert" for o in on["_ops"]))
        on["_ROUND"].ctx["round_id"] = "r2"
        on["_record_unconfirmed_round"]("某主播", False, NOW + 200)
        alerts = [o for o in on["_ops"]
                  if o[0] == "alert" and o[1] == "UNCONFIRMED_2_ROUNDS"]
        self.assertEqual(len(alerts), 1)
        self.assertTrue(any(o[0] == "diag" for o in on["_ops"]))
        on["_ROUND"].ctx["round_id"] = "r3"
        on["_record_unconfirmed_round"]("某主播", False, NOW + 300)
        alerts = [o for o in on["_ops"]
                  if o[0] == "alert" and o[1] == "UNCONFIRMED_2_ROUNDS"]
        self.assertEqual(len(alerts), 1)  # same fault not repeated
        # persisted across tracker reload
        on["_UNCONFIRMED_TRACKER"][0] = None
        self.assertEqual(on["_unconfirmed_tracker"]().streak, 3)
        off = make_ns()
        self.assertIsNone(
            off["_record_unconfirmed_round"]("某主播", False, NOW))
        self.assertFalse(any(o[0] == "alert" for o in off["_ops"]))

    def test_verify_diagnostic_only_when_on(self):
        on = make_ns(b4=True)
        on["_verify_fail_record"]("某主播", "close_view=unknown")
        self.assertTrue(any(o[0] == "alog" and o[2] == "核验诊断"
                            for o in on["_ops"]))
        self.assertFalse(taps(on["_ops"]))
        off = make_ns()
        off["_verify_fail_record"]("某主播", "close_view=unknown")
        self.assertFalse(off["_ops"])

    def test_independent_failure_by_frame_request_id(self):
        for on_flag, want_recover in ((True, False), (False, True)):
            ns = make_ns(b4=on_flag, b2=True)
            ns["ui_unresolved_streak"][0] = 2
            ns["_LAST_OCR_FRAME"][0] = {"request_id": "f1", "ts": NOW}
            ns["_LAST_UNREADABLE_FRAME"][0] = ("某主播", "f1")
            ns["note_room_read_result"]("某主播", "ui_unresolved")
            self.assertEqual(
                any(o[0] == "recover" for o in ns["_ops"]), want_recover)
        # different frame = independent, third failure closes
        ns = make_ns(b4=True, b2=True)
        ns["ui_unresolved_streak"][0] = 2
        ns["_LAST_OCR_FRAME"][0] = {"request_id": "f2", "ts": NOW}
        ns["_LAST_UNREADABLE_FRAME"][0] = ("某主播", "f1")
        ns["note_room_read_result"]("某主播", "ui_unresolved")
        self.assertTrue(any(o[0] == "recover" for o in ns["_ops"]))


class TestScheduleGates(unittest.TestCase):
    def test_prize_priority_host_promotion_deleted(self):
        off = make_ns()
        self.assertEqual(off["prize_priority"]("iPad", "陈伯"), 0)
        on = make_ns(b4=True, b5=True)
        self.assertEqual(on["prize_priority"]("iPad", "陈伯"), 3)
        self.assertEqual(on["prize_priority"]("iPhone17", "陈伯"), 0)
        self.assertEqual(on["prize_priority"]("未知奖品", "陈伯"), 2)

    def test_redmi_peer_claimed_still_blocks(self):
        top = {"room": "顶级房", "prize": "iPhone17", "draw": NOW + 200,
               "eligible": True, "peer_claimed": True}
        on = make_ns(b4=True, b5=True)
        ok, _why, _near = on["xiaomi_low_value_gate"](
            "红米K80", 100, [top], NOW, room="红米房")
        self.assertFalse(ok)  # claimed top still blocks
        ok, _, _ = on["xiaomi_low_value_gate"](
            "红米K80", 100, [dict(top, eligible=False)], NOW,
            room="红米房")
        self.assertTrue(ok)  # explicitly ineligible does not block
        ok, _, _ = on["xiaomi_low_value_gate"](
            "红米K80", 100, [dict(top, eligible=None)], NOW,
            room="红米房")
        self.assertFalse(ok)  # unknown still blocks
        ok, _, _ = on["xiaomi_low_value_gate"](
            "红米K80", 121, [], NOW, room="红米房")
        self.assertFalse(ok)  # redmi itself >120
        # gate-block level: old filtered claimed top out, new does not
        for on_flag, want_block in ((False, False), (True, True)):
            ns = make_ns(b4=on_flag, b5=on_flag)
            ns["queue"][:] = [dict(top)]
            ns["_coord"].claimed = {("顶级房", NOW + 200)}
            ns["COORD_PEER"][0] = {"ts": NOW}
            # gate uses time.time() = fake clock NOW
            blocked = ns["xiaomi_low_gate_block"]("红米房", "红米K80", 100)
            self.assertEqual(blocked is not None, want_block)

    def test_conflict_top_peer_claimed_not_unblock(self):
        qs = [{"room": "顶级房", "prize": "iPhone17", "draw": NOW + 100,
               "eligible": True, "peer_claimed": True}]
        on = make_ns(b4=True, b5=True)
        on["_coord"].claimed = {("顶级房", NOW + 100)}
        self.assertIsNotNone(on["conflict_top"](
            qs, NOW + 120, "MacBook", room="本房", peer={"ts": NOW}))
        off = make_ns()
        off["_coord"].claimed = {("顶级房", NOW + 100)}
        self.assertIsNone(off["conflict_top"](
            qs, NOW + 120, "MacBook", room="本房", peer={"ts": NOW}))

    def test_pick_next_round_user_and_collision(self):
        user = {"room": "点名", "prize": "未知待核", "draw": NOW + 100,
                "shared_from": "user", "user_priority": True}
        iphone = {"room": "普通", "prize": "iPhone17", "draw": NOW + 60}
        on = make_ns(b4=True, b5=True)
        self.assertIs(on["pick_queue"]([iphone, user], NOW, lead=300),
                      user)
        off = make_ns()
        self.assertIs(off["pick_queue"]([iphone, user], NOW, lead=300),
                      iphone)
        mac = {"room": "甲", "prize": "MacBook", "draw": NOW + 100}
        iph = {"room": "乙", "prize": "iPhone17", "draw": NOW + 200}
        self.assertIs(on["pick_queue"]([mac, iph], NOW, lead=300), iph)
        mac2 = {"room": "甲", "prize": "MacBook", "draw": NOW + 60}
        iph2 = {"room": "乙", "prize": "iPhone17", "draw": NOW + 240}
        # gap 180: not collision-only-one, earlier first
        self.assertIs(on["pick_queue"]([mac2, iph2], NOW, lead=300), mac2)

    def test_known_rounds_eligible_supply(self):
        on = make_ns(b4=True, b5=True,
                     followed=("顶级房",))
        on["_coord"].claimed = {("顶级房", NOW + 200)}
        rounds = [{"room": "顶级房", "prize": "iPhone17",
                   "draw": NOW + 200},
                  {"room": "陌生房", "prize": "iPhone17",
                   "draw": NOW + 210, "followed_known": False}]
        known = on["_known_rounds"](rounds, peer={"ts": NOW})
        self.assertEqual(len(known), 2)  # annotated, never filtered
        self.assertIs(known[0]["eligible"], True)
        self.assertTrue(known[0]["peer_claimed"])
        self.assertIs(known[1]["eligible"], False)


class TestUserReminder(unittest.TestCase):
    def _import(self, ns, items):
        path = os.path.join(ns["STATE_DIR"], "user_queue.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(items, fh)
        return ns["import_user_queue"]()

    def test_unknown_prize_and_20s_not_void(self):
        on = make_ns(b4=True, b5=True)
        n = self._import(on, [{"room": "某主播", "draw": NOW + 10}])
        self.assertEqual(n, 1)  # within 20s kept
        self.assertEqual(on["queue"][0]["prize"], "未知待核")
        self.assertTrue(on["queue"][0]["prize_unknown"])
        off = make_ns()
        n = self._import(off, [{"room": "某主播", "draw": NOW + 10}])
        self.assertEqual(n, 0)  # old +20 void
        off2 = make_ns()
        self._import(off2, [{"room": "某主播", "draw": NOW + 100}])
        self.assertEqual(off2["queue"][0]["prize"], "iPhone")

    def test_expired_not_found_duplicate_remaining_min(self):
        on = make_ns(b4=True, b5=True)
        n = self._import(on, [
            {"room": "某主播", "draw": NOW - 1},
            {"room": "陌生房", "remaining_min": 3},
            {"room": "某主播", "remaining_min": 5},
            {"room": "某主播", "remaining_min": 5},
        ])
        rooms = [q["room"] for q in on["queue"]]
        self.assertEqual(rooms.count("某主播"), 1)  # one ticket
        self.assertIn("陌生房", rooms)  # ticket kept待确认
        stranger = [q for q in on["queue"] if q["room"] == "陌生房"][0]
        self.assertIs(stranger["followed_known"], False)
        self.assertTrue(any("关注列表找不到" in o[3]
                            for o in on["_ops"] if o[0] == "alog"))
        self.assertTrue(any("没赶上" in o[3]
                            for o in on["_ops"] if o[0] == "alog"))


class TestHandlePanelGates(unittest.TestCase):
    def _panel_ns(self, on, txt="福袋奖品 iPad 参与条件", secs=400,
                  prize="iPad"):
        ns = make_ns(b4=on, b5=on)
        ns["_state"]["secs"] = secs
        ns["_state"]["prize"] = prize
        ns["panel"] = lambda d: (txt, [])
        return ns

    def test_tablet_under5_vs_5_or_more(self):
        for count, want in ((4, "queued"), (5, "skip")):
            ns = self._panel_ns(True)
            ns["queue"][:] = [{"room": "房%d" % i, "prize": "iPhone17",
                               "draw": NOW + 900} for i in range(count)]
            self.assertEqual(
                ns["handle_panel"]("某主播", ENTERED_FRAME), want)
        off = self._panel_ns(False)
        off["queue"][:] = [{"room": "房%d" % i, "prize": "iPhone17",
                            "draw": NOW + 900} for i in range(6)]
        self.assertEqual(off["handle_panel"]("某主播", ENTERED_FRAME),
                         "queued")  # no tablet gate when off

    def test_watch_duration_unknown_vs_enough(self):
        txt = "福袋奖品 iPhone17 观看直播3分钟"
        on = self._panel_ns(True, txt=txt, secs=100, prize="iPhone17")
        self.assertEqual(on["handle_panel"]("某主播", ENTERED_FRAME),
                         "skip")  # watched unknown, never assumed
        on2 = self._panel_ns(True, txt=txt, secs=100, prize="iPhone17")
        on2["_ENTERED_AT"]["某主播"] = NOW - 200
        self.assertEqual(on2["handle_panel"]("某主播", ENTERED_FRAME),
                         "joined")
        off = self._panel_ns(False, txt=txt, secs=100, prize="iPhone17")
        off["_ENTERED_AT"]["某主播"] = NOW - 200
        self.assertEqual(off["handle_panel"]("某主播", ENTERED_FRAME),
                         "skip")  # old direct skip

    def test_same_round_diff8_vs_explicit_switch(self):
        txt = "福袋奖品 iPhone17 参与条件"
        expected = {"room": "某主播", "prize": "iPhone17",
                    "draw": NOW + 108}
        on = self._panel_ns(True, txt=txt, secs=100, prize="iPhone17")
        on["_ROUND"].ctx["claim"] = {"claim_draw": NOW + 108}
        self.assertEqual(
            on["handle_panel"]("某主播", ENTERED_FRAME,
                               expected=dict(expected)), "joined")
        off = self._panel_ns(False, txt=txt, secs=100, prize="iPhone17")
        self.assertEqual(
            off["handle_panel"]("某主播", ENTERED_FRAME,
                                expected=dict(expected)), "retry_queue")
        switch = self._panel_ns(True, txt=txt, secs=100, prize="iPhone17")
        self.assertEqual(
            switch["handle_panel"](
                "某主播", ENTERED_FRAME,
                expected={"room": "某主播", "prize": "MacBook",
                          "draw": NOW + 108}), "retry_queue")


class TestNoIconAndNextRound(unittest.TestCase):
    def _check_ns(self, on, wait_results, handle_result="skip"):
        ns = make_ns(b4=on, b5=on)
        ns["try_enter_room"] = lambda room, ax, ay: (
            "entered", ENTERED_FRAME)
        results = list(wait_results)
        ns["wait_icon"] = lambda room, wait, selected_return=False: (
            results.pop(0) if results else
            (None, ENTERED_FRAME, {"complete": True,
                                   "reason": "in_room_no_icon"}))
        ns["open_panel"] = lambda room, hit: ENTERED_FRAME
        ns["find_in_list"] = lambda room, deadline=None, record=None: (405, 700)
        ns["handle_panel"] = lambda room, d, expected=None: handle_result
        ns["record_no_icon"] = lambda room, complete=True, reason=None: (
            ns["_ops"].append(("record_no_icon", complete)) or (480, 1))
        return ns

    def test_no_icon_reenter_once_then_cooldown(self):
        no_hit = (None, ENTERED_FRAME,
                  {"complete": True, "reason": "in_room_no_icon"})
        hit = ([{"x": 60, "y": 265, "text": "01:00"}], ENTERED_FRAME,
               {"complete": True})
        on = self._check_ns(True, [no_hit, hit])
        self.assertEqual(on["_check_room"]("某主播", 65, 700), "skip")
        self.assertTrue(any(o[0] == "exit_room" for o in on["_ops"]))
        self.assertFalse(any(o[0] == "record_no_icon"
                             for o in on["_ops"]))  # no cooldown first
        on2 = self._check_ns(True, [no_hit, no_hit])
        self.assertEqual(on2["_check_room"]("某主播", 65, 700), "nobag")
        self.assertEqual(
            len([o for o in on2["_ops"] if o[0] == "record_no_icon"]), 1)
        off = self._check_ns(False, [no_hit])
        self.assertEqual(off["_check_room"]("某主播", 65, 700), "nobag")
        self.assertEqual(
            len([o for o in off["_ops"] if o[0] == "record_no_icon"]), 1)

    def test_shared_quota_return_retry(self):
        on = make_ns(b4=True, b5=True)
        q = {"room": "某主播", "draw": NOW + 300}
        self.assertTrue(on["_no_icon_use_return_retry"]("某主播", q))
        self.assertFalse(on["_no_icon_use_return_retry"]("某主播", q))
        off = make_ns()
        self.assertTrue(off["_no_icon_use_return_retry"]("某主播", q))
        self.assertTrue(off["_no_icon_use_return_retry"]("某主播", q))

    def test_next_round_180_stay_181_queue_no_240_no_30s(self):
        icon_frame = frame(L("某主播", 180, 92), L("02:00", 120, 270),
                           L("说点什么", 200, 1400))
        for secs, want_queue in ((181, True), (180, False)):
            ns = self._check_ns(True, [([{"x": 60, "y": 265,
                                          "text": "01:00"}],
                                        ENTERED_FRAME,
                                        {"complete": True})],
                                handle_result="joined")
            ns["_LAST_STAY_FRAME"][0] = icon_frame
            ns["_AFTER_DRAW_NEXT"] = [{"room": "某主播",
                "decision": {"action": "leave_queue_return" if secs > 180
                             else "stay_join", "record_queue": secs > 180},
                "secs": secs, "prize": "iPhone17", "read_at": NOW,
                "panel_frame": ENTERED_FRAME, "eligible": True}]
            ns["_state"]["secs"] = secs
            ns["_state"]["prize"] = "iPhone17"
            handle_calls = []
            ns["handle_panel"] = lambda room, d, expected=None: (
                handle_calls.append(secs) or "joined")
            _orig_wait = ns["wait_icon"]
            _wait_calls = [0]

            def _wait_once(*a, **kw):
                _wait_calls[0] += 1
                if _wait_calls[0] > 1:
                    raise AssertionError("30s icon wait must not run")
                return _orig_wait(*a, **kw)

            ns["wait_icon"] = _wait_once
            self.assertEqual(ns["_check_room"]("某主播", 65, 700),
                             "joined")
            self.assertEqual(bool(ns["queue"]), want_queue)
            self.assertFalse(any(o[0] == "sleep" and o[1] == 3
                                 for o in ns["_ops"]))


class TestNonTargetHour(unittest.TestCase):
    def test_clock_hour_cancel_queue_kept(self):
        t1440 = datetime(2026, 12, 28, 14, 40).timestamp()
        t1500 = datetime(2026, 12, 28, 15, 0).timestamp()
        on = make_ns(b4=True, b5=True, now=t1440)
        on["queue"][:] = [{"room": "某主播", "prize": "iPhone17",
                           "draw": t1440 + 600}]
        on["record_non_target"]("某主播", "电瓶车", product="电瓶车")
        st = on["room_state"][on["room_key"]("某主播")]
        self.assertEqual(st["period_skip_until"], t1500)
        self.assertEqual(st["next_scan_at"], t1500)
        self.assertEqual(len(on["queue"]), 1)  # queued round kept
        self.assertIn("board_note", st)
        off = make_ns(now=t1440)
        off["queue"][:] = [{"room": "某主播", "prize": "iPhone17",
                            "draw": t1440 + 600}]
        off["record_non_target"]("某主播", "电瓶车", product="电瓶车")
        st = off["room_state"][off["room_key"]("某主播")]
        self.assertEqual(st["period_skip_until"], t1440 + 3600)
        self.assertEqual(len(off["queue"]), 0)  # old queue deletion


class TestCoordSupply(unittest.TestCase):
    def test_shadow_eligible_args_only_when_on(self):
        for on_flag in (False, True):
            ns = make_ns(b4=on_flag, b5=on_flag)
            coord = ns["_coord"]
            peer = {"queue": [{"room": "顶级房", "prize": "iPhone17",
                               "draw": NOW + 200}]}
            coord.peer_of = lambda st, me: ("peer", peer)
            coord.read_state = lambda: {}
            coord.peer_alive = lambda p, now: True
            coord.import_peer_queue = lambda *a, **kw: []
            coord.takeover_min_s = lambda me: 40

            def shadow(p, now, followed_rooms=None, room_key=None):
                coord.shadow_calls.append((followed_rooms, room_key))
                return [dict(q, eligible=True, peer_claimed=True)
                        for q in p["queue"]]

            coord.shadow_peer_queue = shadow
            ns["coord_sync"]()
            followed_arg, rk_arg = coord.shadow_calls[0]
            if on_flag:
                self.assertIsNotNone(followed_arg)
                self.assertIsNotNone(rk_arg)
                self.assertTrue(ns["COORD_SHADOW"][0]["peer_claimed"])
            else:
                self.assertIsNone(followed_arg)
                self.assertIsNone(rk_arg)


if __name__ == "__main__":
    _suite = unittest.defaultTestLoader.loadTestsFromModule(
        sys.modules["__main__"])
    _result = unittest.TextTestRunner(verbosity=1).run(_suite)
    print("PASS %d/%d" % (_result.testsRun - len(_result.failures)
                          - len(_result.errors), _result.testsRun))
    sys.exit(0 if _result.wasSuccessful() else 1)
