# -*- coding: utf-8 -*-
"""Batch6+7 runner wiring proof: same inputs run with switches off
(old behaviour verbatim) and on (patrol.py checklist/full-stop gate,
brushboard.py decide_brush), asserting the operation-sequence
difference at the real call points (WIRING-MAP 5.2/6.2, CALIBERS 4).

Method: AST-extract the real runner functions, inject ops-recording
stubs and a fake clock.  No phone, no deployment.
Run: python3 tests/test_wired_b6b7.py
"""
import ast
import copy
import datetime as _dt_module
import json
import os
import re
import sys
import tempfile
import threading
import traceback
import unittest
from contextvars import ContextVar
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import brushboard as bb
import patrol as pt
import schedule as sc

RUNNER = os.path.join(ROOT, "runner.py")
NOW = datetime(2026, 12, 28, 14, 40).timestamp()  # local naive epoch

WANT_FUNCS = {
    "_load_batch_module", "batch6_module", "batch7_module",
    "_b6_mod", "_b7_mod", "_state_path", "_load_state_json",
    "_patrol_checklist", "_non_iphone_gate", "_peer_dedup",
    "_save_patrol_state", "_patrol_counts_text", "_patrol_entry_for",
    "_patrol_followed_marks", "_patrol_begin_round",
    "_patrol_merge_screen", "_patrol_apply_peer", "_gate_stop_until",
    "_write_non_iphone_board_fields", "_record_non_iphone_gate",
    "_patrol_defer_blockers", "_patrol_mark_result",
    "_patrol_interrupt_for_guard", "_patrol_resume_after_guard",
    "_pick_patrol_candidate_b6", "_patrol_main_b6",
    "_brush_device", "_brush_state", "_save_brush_state",
    "_brush_tick", "_brush_decide",
    "gap_browse_slot", "gap_browse_due", "in_gap_window", "_in_window",
    "_hhmm_min", "coord_publish", "_atomic_json",
    "load_room_state", "_merge_room_state", "_sync_nobag_until",
    "no_icon_cooldown_s", "non_target_cooldown_s",
    "record_non_target", "record_target_prize", "save_room_state",
    "_rstate", "_record_prize_seen", "clean_prize_name",
    "prize_category", "explicit_non_target_product",
    "normalize_prize_text", "classify_panel", "is_target_prize",
    "prize_period", "period_skip_active", "icon_wait_for",
    "check_room", "_check_room", "handle_panel", "return_to",
    "known_far_round", "room_key", "canon_room", "room_next_scan",
    "join_decision",
    "browse_gap_three", "_browse_gap_three_inner",
    "load_last_browse_at", "save_last_browse_at",
    "load_gap_browse_state", "save_gap_browse_state",
    "texts",
}
WANT_ASSIGNS = {"ROOM_ALIAS", "ROOM_PREFIX_ALIAS", "_ACCESSORY_RE",
                "EXPLICIT_NON_TARGET_PRODUCTS", "PRIZE_PERIODS",
                "NON_TARGET_COOLDOWN", "QIER_HOURLY_ROOMS",
                "PAY_KEYS", "_PATROL_SEEN_RESULTS",
                "_PATROL_DEFERRED_RESULTS", "_PATROL_MISSED_RESULTS"}


def L(text, x=360, y=800):
    return {"text": text, "x": x, "y": y, "score": 0.99}


def frame(*lines):
    return {"lines": list(lines)}


LIST_FRAME = frame(L("正在直播", 100, 100))
BOTTOM_FRAME = frame(L("正在直播", 100, 100), L("暂时没有更多", 360, 1400))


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
    def __init__(self, ops):
        self.ops = ops
        self.within_seen = []
        self.peer_blocked = False
        self.scan_ok = False

    def publish(self, *a, **kw):
        self.ops.append(("coord_publish", kw))
        return True

    def mark_patrol_claimed(self, *a, **kw):
        self.ops.append(("mark_claimed", a[2]))

    def mark_patrol_seen_clear(self, *a, **kw):
        self.ops.append(("mark_seen_clear", a[2], kw.get("result")))

    def mark_patrol_deferred(self, *a, **kw):
        self.ops.append(("mark_deferred", a[2], kw.get("result")))

    def expire_patrol_claim(self, *a, **kw):
        self.ops.append(("expire_claim", a[2]))

    def peer_patrol_state(self, room_key, room, peer, now):
        base = {"kind": None, "claimed_at": 0, "seen_clear_at": 0,
                "deferred_at": 0, "result": "", "claim_expires_at": 0}
        rec = (peer or {}).get("patrol_checks", {}).get(room)
        if not rec:
            return base
        out = dict(base, claimed_at=rec.get("claimed_at") or 0,
                   seen_clear_at=rec.get("seen_clear_at") or 0,
                   deferred_at=rec.get("deferred_at") or 0,
                   result=rec.get("result") or "")
        if out["seen_clear_at"]:
            out["kind"] = "seen_clear"
        elif rec.get("expired"):
            out["kind"] = "expired"
        elif out["deferred_at"] > out["claimed_at"]:
            out["kind"] = "deferred"
        elif out["claimed_at"]:
            out["kind"] = ("expired" if now >= out["claimed_at"] + 120
                           else "claimed")
        return out

    def peer_nobag_until(self, *a):
        return 0

    def peer_prize_skip_until(self, *a):
        return 0

    def peer_recently_checked(self, room_key, name, peer, now, within=120):
        self.within_seen.append(within)
        return self.peer_blocked

    def try_scan_claim(self, device, room_key, room, within, **kw):
        self.within_seen.append(within)
        return self.scan_ok, {"reason": "peer" if not self.scan_ok
                              else "ok", "owner": "peer",
                              "peer_age": 10, "within_used": within}

    def try_join_claim(self, *a, **kw):
        self.ops.append(("join_claim", a[2]))
        return True, {"claim_key": "k", "claim_draw": a[3],
                      "claim_token": "t", "owner": "me",
                      "account": "me", "reason": "ok", "peer_age": 0}

    def decide(self, *a, **kw):
        return "join", "无协同冲突", None


class LockStub:
    held = True
    lost = False


def make_ns(b6=False, b7=False, b5=False, now=NOW, dt=None,
            followed=("甲房", "乙房", "丙房", "董先生", "陈伯")):
    ops = []
    clock = FakeTime(now)
    state = {"dt": dt or datetime.fromtimestamp(now),
             "panel_txt": "福袋奖品 iPhone17", "secs": 600,
             "prize": "iPhone17", "screens": [], "check_results": {},
             "find_coords": (180, 700)}
    coord = CoordStub(ops)
    tmp = tempfile.mkdtemp()
    ns = {
        "re": re, "os": os, "sys": sys, "json": json,
        "threading": threading, "ContextVar": ContextVar,
        "traceback": traceback, "datetime": _dt_module,
        "__file__": RUNNER,
        "CFG": {"batch2_enabled": False, "batch3_enabled": False,
                "batch4_enabled": False, "batch5_enabled": b5,
                "batch6_enabled": b6, "batch7_enabled": b7,
                "followed_rooms": list(followed),
                "a_rooms": ["甲房", "琦儿"], "skip_rooms": [],
                "device_id": "huawei", "gap_browse": True,
                "join_at_s": 180, "return_lead_s": 300,
                "mode": "live", "icon_wait_s": 30,
                "browse_interval_s": 3600,
                "gap_start": "15:00", "gap_end": "20:00",
                "night_gap_start": "01:30", "night_gap_end": "03:00"},
        "RUNNER_DIR": ROOT, "STATE_DIR": tmp,
        "ROOM_STATE_PATH": os.path.join(tmp, "room_state.json"),
        "BROWSE_STATE_PATH": os.path.join(tmp, "browse_state.json"),
        "GAP_BROWSE_STATE_PATH": os.path.join(
            tmp, "gap_browse_state.json"),
        "GUARD": None, "queue": [], "COORD_SHADOW": [],
        "COORD": coord, "COORD_ID": "huawei", "COORD_PEER": [None],
        "COORD_RECENT": {}, "COORD_BROWSE_DUE": [0],
        "DEVICE_LOCK": LockStub(),
        "stats": {"discovered": 0, "joined": 0, "join_remaining": [],
                  "stay_secs": [], "missed": [], "rounds": []},
        "visited_at": {}, "room_state": {}, "nobag_until": {},
        "nobag_count": {}, "prize_skip_until": {}, "skip_set": set(),
        "YIELD_SUPPRESS": {}, "YIELD_EVENTS": [],
        "DOUBLE_ROOMS": set(), "_coord_pub_at": [0],
        "_BATCH_MODS": {}, "_B1_CTX": {"round_id": "entry:x"},
        "_ROUND": RoundStub(), "_round_scope": lambda fn: fn,
        "_PATROL_CUTOFF": [None], "_PATROL_NEEDS_LIST": [False],
        "_ENTRY_FROM_FOLLOWED_LIST": [False],
        "_PATROL_CHECKLIST": [None], "_NON_IPHONE_GATE": [None],
        "_PEER_DEDUP": [None], "_PATROL_NEEDS_REFRESH": [True],
        "_PATROL_ROUND_SEQ": [0], "_PATROL_FLIP_BUDGET": [0],
        "_BRUSH_STATE": [None], "_BRUSH_LAST_TICK": [None],
        "_BRUSH_FAIL_UNTIL": [0.0], "_BRUSH_NIGHT_LOGGED": [None],
        "_LAST_REOPEN": [None], "_LAST_REOPEN_LOGGED": [None],
        "COUPON_SLOTS": set(), "LAST_PANEL_SLOT": None,
        "time": clock,
        "now_dt": lambda: state["dt"],
        "iso": lambda t=None: datetime.fromtimestamp(
            t or clock.now).isoformat(timespec="seconds"),
        "alog": lambda room, action, result, *a, **kw: ops.append(
            ("alog", room, action, str(result))),
        "_alert": lambda kind, **kw: ops.append(("alert", kind)),
        "batch1_record": lambda *a, **kw: None,
        "batch1_set_context": lambda **kw: None,
        "batch2_module": lambda: None,
        "batch3_module": lambda: None,
        "batch4_module": lambda: None,
        "batch5_module": lambda: sc if b5 else None,
        "is_followed": lambda name: name in followed,
        "followed_status": lambda name: name in followed,
        "is_pseudo_room": lambda name: False,
        "is_double_room": lambda name: False,
        "is_live_list": lambda d: bool(d) and any(
            l["text"] == "正在直播" for l in d.get("lines", [])),
        "is_drawer": lambda d: False,
        "is_login_page": lambda d: False,
        "is_douyin_page": lambda d: True,
        "is_douyin_recommend_page": lambda d: True,
        "popup_kind": lambda txt: None,
        "ocr_fix": lambda t: t or "",
        "prize_segment": lambda txt: txt,
        "prize_of": lambda seg: state["prize"],
        "panel": lambda d: (state["panel_txt"], []),
        "find": lambda d, keys: [],
        "find_cd": lambda d: state["secs"],
        "panel_pending_tasks": lambda txt, lines: False,
        "_join_confirmed_gate": lambda room, d: False,
        "_post_join_record": lambda *a: None,
        "record_uncertain_cooldown": lambda room, secs: 600,
        "queued_target_after": lambda *a: None,
        "xiaomi_low_gate_block": lambda *a: None,
        "conflict_top": lambda *a, **kw: None,
        "join_panel": lambda room, d, secs, prize: ops.append(
            ("join_panel", room)) or True,
        "stay": lambda room, draw, prize="", confirmed=False,
        passive=False: ops.append(("stay", room)) or "res",
        "stay_unknown": lambda room, prize: ops.append(
            ("stay_unknown", room)),
        "same_host": lambda room, d: True,
        "is_redpacket": lambda room: room in ("陈伯", "陈泽", "旭旭宝宝"),
        "_is_trio_room": lambda room: room in ("陈伯", "陈泽", "旭旭宝宝"),
        "_queue_entry": lambda room, prize, draw, **kw: {
            "room": room, "prize": prize, "draw": draw, **kw},
        "save_queue": lambda: ops.append(("save_queue",)),
        "_capture": lambda ok, detail: ok,
        "effective_return_lead": lambda q, lead: lead,
        "patrol_deadline": lambda *a, **kw: (False, None, None),
        "refresh_patrol_peer": lambda now=None: ns["COORD_PEER"][0],
        "probe_no_progress": lambda rooms, legit_wait=False: (
            ops.append(("probe", legit_wait)) or False),
        "wait_for_patrol_queue": lambda s: (
            ops.append(("wait_queue", round(s))), clock.sleep(s))[1],
        "scroll_to_top": lambda deadline=None: ops.append(
            ("scroll_top",)),
        "swipe": lambda *a: ops.append(("swipe",) + a),
        "tap": lambda x, y: ops.append(("tap", x, y)),
        "key": lambda c: ops.append(("key", c)),
        "navigate_to_list": lambda: ops.append(("navigate",)),
        "write_status": lambda *a: None,
        "load_possibly_joined": lambda: None,
        "note_room_read_result": lambda room, result, expected=None: None,
        "ensure_douyin_foreground": lambda room="x": True,
        "foreground_pkg": lambda: "com.ss.android.ugc.aweme",
        "close_popup": lambda room, d, allow_back=False,
        context="x": frame(),
        "ocr": lambda: frame(L("推荐", 100, 100), L("首页", 100, 1400)),
        "ocr_safe": lambda: frame(L("评论", 100, 800)),
        "random": type("R", (), {"uniform": staticmethod(
            lambda a, b: a), "random": staticmethod(lambda: 0.9)})(),
        "_probe_legit_begin": lambda kind: None,
        "_probe_legit_end": lambda: None,
        "find_in_list": lambda room, deadline=None, record=None: (
            ops.append(("find_in_list", room))
            or state["find_coords"]),
    }

    def list_rooms_stub():
        if state["screens"]:
            rooms, d = state["screens"].pop(0)
            return list(rooms), copy.deepcopy(d)
        return [], copy.deepcopy(BOTTOM_FRAME)

    def check_room_stub(room, ax, ay, claimed=False, expected=None):
        ops.append(("check_room", room, ax, ay))
        result = state["check_results"].get(room, "nobag")
        if expected is None and ns.get("_patrol_mark_result"):
            ns["_patrol_mark_result"](room, result)
        return result

    ns["list_rooms"] = list_rooms_stub
    ns["check_room"] = check_room_stub
    ns["_ops"] = ops
    ns["_state"] = state
    ns["_clock"] = clock
    ns["_coord"] = coord
    ns["_tmp"] = tmp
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
    exec(compile(ast.Module(body=nodes, type_ignores=[]), RUNNER,
                 "exec"), ns)
    # stubs that extracted functions would shadow
    ns["check_room"] = check_room_stub
    ns["list_rooms"] = list_rooms_stub
    return ns


def ops_of(ns, kind):
    return [o for o in ns["_ops"] if o[0] == kind]


class TestChecklistMain(unittest.TestCase):
    def test_refresh_once_merge_flip_only_followed_counts(self):
        ns = make_ns(b6=True)
        rooms1 = [("甲房", 65, 700), ("乙房", 405, 700), ("丁房", 65, 900)]
        rooms2 = [("丙房", 65, 700)]
        # refresh read, then flip read (丙 below fold), then bottom
        ns["_state"]["screens"] = [(rooms1, LIST_FRAME),
                                   (rooms2, LIST_FRAME),
                                   ([], BOTTOM_FRAME)]
        ns["_patrol_main_b6"](rooms1, LIST_FRAME)
        # first visit after one refresh; 丁 unfollowed never enters
        self.assertEqual([o[1] for o in ops_of(ns, "check_room")],
                         ["甲房"])
        self.assertEqual(len(ops_of(ns, "scroll_top")), 1)
        cl = ns["_patrol_checklist"]()
        self.assertEqual([e.room for e in cl.entries], ["甲房", "乙房"])
        self.assertTrue(cl.counts()["reconciled"])
        # second step: 乙, no second refresh
        ns["_state"]["screens"] = [(rooms1, LIST_FRAME)]
        ns["_patrol_main_b6"](rooms1, LIST_FRAME)
        self.assertEqual([o[1] for o in ops_of(ns, "check_room")],
                         ["甲房", "乙房"])
        self.assertEqual(len(ops_of(ns, "scroll_top")), 1)
        # third: round would complete -> flip merges 丙, visits it
        ns["_state"]["screens"] = [(rooms2, LIST_FRAME),
                                   ([], BOTTOM_FRAME)]
        ns["_patrol_main_b6"](rooms1, LIST_FRAME)
        self.assertEqual([o[1] for o in ops_of(ns, "check_room")],
                         ["甲房", "乙房", "丙房"])
        c = cl.counts()
        self.assertEqual((c["should"], c["seen"], c["pending"]),
                         (3, 3, 0))
        self.assertTrue(c["reconciled"] and c["complete"])
        # coord seen-clear marks separate from claims
        self.assertEqual(len(ops_of(ns, "mark_seen_clear")), 3)

    def test_cooldown_behind_then_revisit_and_wait_legit(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round([("甲房", True), ("乙房", True)], "r", NOW,
                       refresh_done=True)
        ns["_PATROL_NEEDS_REFRESH"][0] = False
        ns["room_state"][ns["room_key"]("甲房")] = {
            "name": "甲房", "next_scan_at": NOW + 300}
        rooms = [("甲房", 65, 700), ("乙房", 405, 700)]
        sel = ns["_pick_patrol_candidate_b6"](rooms, NOW)
        self.assertEqual(sel["cand"][0], "乙房")  # cooldown goes last
        self.assertEqual(cl.get("甲房").state, "deferred")
        self.assertEqual(cl.get("甲房").reason, "cooldown")
        cl.mark_seen("乙房", NOW, result="nobag")
        sel = ns["_pick_patrol_candidate_b6"](rooms, NOW + 10)
        self.assertEqual(sel["action"], "wait_cooldown")
        self.assertEqual(sel["empty_reason"], pt.EMPTY_NO_ROOM)
        sel = ns["_pick_patrol_candidate_b6"](rooms, NOW + 301)
        self.assertEqual(sel["cand"][0], "甲房")  # revisit after cooldown

    def test_guard_interrupt_resume_and_persist_reload(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round(["甲房", "乙房", "丙房"], "r", NOW, refresh_done=True)
        ns["_patrol_mark_result"]("甲房", "joined")
        self.assertTrue(cl.guard_interrupted)
        self.assertEqual(cl.next_room(NOW)["action"], "guard_first")
        self.assertEqual(cl.empty_scan_reason(NOW),
                         pt.EMPTY_GUARD_INTERRUPT)
        # persisted across force-stop/restart: reload from disk
        ns["_PATROL_CHECKLIST"][0] = None
        cl2 = ns["_patrol_checklist"]()
        self.assertEqual(cl2.counts()["seen"], 1)
        ns["_patrol_resume_after_guard"]()
        self.assertEqual(cl2.next_room(NOW)["room"], "乙房")  # no restart

    def test_result_mapping_deferred_reason_missed_counts(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round(["甲房", "乙房", "丙房", "董先生"], "r", NOW,
                       refresh_done=True)
        ns["_patrol_mark_result"]("甲房", "skip_claimed")
        ns["_patrol_mark_result"]("乙房", "ui_unresolved")
        ns["_patrol_mark_result"]("丙房", "queued")
        c = cl.counts()
        self.assertEqual((c["should"], c["seen"], c["deferred"],
                          c["missed"], c["pending"]), (4, 1, 1, 1, 1))
        self.assertTrue(cl.get("甲房").reason)  # deferred reason required
        self.assertEqual(cl.get("乙房").reason, "ui_unresolved")
        # coord marks: deferred and missed(expire) separate from seen
        kinds = [o[0] for o in ns["_ops"]
                 if o[0].startswith("mark_") or o[0] == "expire_claim"]
        self.assertEqual(kinds, ["mark_deferred", "mark_deferred",
                                 "expire_claim", "mark_seen_clear"])

    def test_peer_claim_seen_deferred_expired_separate(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round(["甲房", "乙房", "丙房"], "r", NOW, refresh_done=True)
        ns["COORD_PEER"][0] = {"device": "xiaomi", "patrol_checks": {
            "甲房": {"claimed_at": NOW - 10},
            "乙房": {"seen_clear_at": NOW - 5, "result": "nobag"},
            "丙房": {"deferred_at": NOW - 5, "result": "cooldown"}}}
        ns["_patrol_apply_peer"](NOW)
        self.assertEqual(cl.get("甲房").state, "deferred")
        self.assertEqual(cl.get("甲房").reason, "peer_claimed_unseen")
        self.assertEqual(cl.get("乙房").state, "seen")
        self.assertEqual(cl.get("乙房").seen_source, "peer")
        self.assertEqual(cl.get("丙房").state, "deferred")
        self.assertNotEqual(cl.get("甲房").peer_claim_at,
                            cl.get("乙房").peer_seen_at)
        # claim expires after 120s -> back to pending, not seen
        ns["_patrol_apply_peer"](NOW + 121)
        self.assertEqual(cl.get("甲房").state, "pending")
        # dedup 120: peer seen-clear 121s ago no longer blocks
        dedup = ns["_peer_dedup"]()
        self.assertTrue(dedup.peer_blocks("乙房", "huawei", NOW + 100))
        self.assertFalse(dedup.peer_blocks("乙房", "huawei", NOW + 121))

    def test_empty_scan_five_reasons(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round([], "r", NOW, refresh_done=True)
        self.assertEqual(cl.empty_scan_reason(NOW),
                         pt.EMPTY_NOBODY_LIVE)
        cl.begin_round(["甲房"], "r", NOW, refresh_done=True)
        self.assertEqual(cl.empty_scan_reason(NOW, read_clear=False),
                         pt.EMPTY_NOT_READ_CLEAR)
        cl.mark_deferred("甲房", NOW, reason="not_read_clear",
                         cooldown_until=NOW + 60)
        self.assertEqual(cl.empty_scan_reason(NOW),
                         pt.EMPTY_NOT_READ_CLEAR)
        cl2 = pt.PatrolChecklist()
        cl2.begin_round(["甲房"], "r", NOW, refresh_done=True)
        cl2.mark_seen("甲房", NOW)
        self.assertEqual(cl2.empty_scan_reason(NOW),
                         pt.EMPTY_ROUND_COMPLETE)
        cl2.interrupt_for_guard()
        self.assertEqual(cl2.empty_scan_reason(NOW),
                         pt.EMPTY_GUARD_INTERRUPT)
        cl3 = pt.PatrolChecklist()
        cl3.begin_round(["甲房"], "r", NOW, refresh_done=True)
        cl3.mark_deferred("甲房", NOW, reason="cooldown",
                          cooldown_until=NOW + 300)
        self.assertEqual(cl3.empty_scan_reason(NOW), pt.EMPTY_NO_ROOM)


class TestFullStopGate(unittest.TestCase):
    def test_all_non_iphone_categories_trigger_queue_kept(self):
        ns = make_ns(b6=True)
        gate = ns["_non_iphone_gate"]()
        for room, prize in (("甲房", "MacBook Pro"), ("乙房", "红米Note"),
                            ("丙房", "iPad"), ("董先生", "电瓶车")):
            ns["queue"].append({"room": room, "prize": prize,
                                "draw": NOW + 611})
            self.assertTrue(
                ns["_record_non_iphone_gate"](room, prize, prize),
                prize)
            self.assertFalse(
                gate.can_new_patrol(room, NOW + 60)["allowed"], prize)
            # queued round retained, returns as planned
            self.assertEqual(len(ns["queue"]), 1 if room == "甲房"
                             else len(ns["queue"]))
            self.assertEqual(
                gate.queue_action(ns["queue"][-1], NOW + 60),
                "return_as_planned")
            # board fields both sets, until = next clock hour 15:00
            st = ns["room_state"][ns["room_key"](room)]
            self.assertIn("non_iphone_category", st)
            self.assertTrue(st["non_iphone_until"].endswith("15:00:00"))
            self.assertEqual(st["period_skip_until"],
                             pt.next_hour_boundary(NOW))
            self.assertIn("停巡到15:00", st["board_note"])
            self.assertIn("prize_change", st)
        self.assertEqual(len(ns["queue"]), 4)  # never deleted
        # hour boundary releases; period rule still applies after
        t15 = pt.next_hour_boundary(NOW)
        self.assertTrue(gate.can_new_patrol("甲房", t15)["allowed"])
        d = gate.can_new_patrol("甲房", t15, period_allows_patrol=False)
        self.assertEqual(d["reason"], "period")
        # exemptions
        self.assertTrue(gate.can_new_patrol(
            "甲房", NOW, user_named=True)["allowed"])
        self.assertTrue(gate.can_new_patrol(
            "甲房", NOW, same_room_next_round=True)["allowed"])

    def test_iphone_trio_discount_uncertain_no_trigger(self):
        ns = make_ns(b6=True)
        for room, prize in (("甲房", "iPhone17"), ("甲房", "苹果18Pro"),
                            ("陈伯", "会员红包"), ("乙房", "满100钻减10钻"),
                            ("乙房", "未知"), ("乙房", "苹果")):
            self.assertFalse(
                ns["_record_non_iphone_gate"](room, prize, prize),
                (room, prize))
        self.assertEqual(ns["_non_iphone_gate"]().stops, {})

    def test_handle_panel_macbook_queues_and_stops_patrol(self):
        ns = make_ns(b6=True)
        ns["_state"].update(panel_txt="福袋奖品 MacBook Pro",
                            prize="MacBook Pro", secs=600)
        r = ns["handle_panel"]("甲房", frame())
        self.assertEqual(r, "queued")
        self.assertEqual(len(ns["queue"]), 1)  # drawable round kept
        gate = ns["_non_iphone_gate"]()
        self.assertFalse(gate.can_new_patrol("甲房", NOW)["allowed"])
        # next patrol selection defers it with the stop reason
        cl = ns["_patrol_checklist"]()
        cl.begin_round([("甲房", True), ("乙房", True)], "r", NOW,
                       refresh_done=True)
        sel = ns["_pick_patrol_candidate_b6"](
            [("甲房", 65, 700), ("乙房", 405, 700)], NOW)
        self.assertEqual(sel["cand"][0], "乙房")
        self.assertEqual(cl.get("甲房").reason, "non_iphone_this_hour")

    def test_handle_panel_tablet_supply_skip_still_stops(self):
        ns = make_ns(b6=True, b5=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round([(f"房{i}", True) for i in range(5)], "r", NOW,
                       refresh_done=True)
        for i in range(5):
            cl.mark_seen(f"房{i}", NOW, result="queued",
                         prize="iPhone17")
        ns["_state"].update(panel_txt="福袋奖品 iPad", prize="iPad",
                            secs=600)
        r = ns["handle_panel"]("甲房", frame())
        self.assertEqual(r, "skip")  # >=5 iPhone rooms: tablet skip
        # category read clear still triggers the hour stop
        self.assertFalse(ns["_non_iphone_gate"]()
                         .can_new_patrol("甲房", NOW)["allowed"])

    def test_handle_panel_discount_uncertain_iphone_no_stop(self):
        for txt, prize in (("满100钻减10钻", "满减"),
                           ("福袋奖品 随便什么", "随便"),
                           ("福袋奖品 iPhone17", "iPhone17")):
            ns = make_ns(b6=True)
            ns["_state"].update(panel_txt=txt, prize=prize, secs=600)
            ns["handle_panel"]("甲房", frame())
            self.assertEqual(ns["_non_iphone_gate"]().stops, {}, txt)

    def test_record_non_target_off_deletes_on_keeps(self):
        off = make_ns(b6=False)
        off["queue"].append({"room": "甲房", "prize": "iPhone17",
                             "draw": NOW + 600})
        off["record_non_target"]("甲房", "电瓶车", product="电瓶车")
        self.assertEqual(off["queue"], [])  # legacy deletes queued
        st = off["room_state"][off["room_key"]("甲房")]
        self.assertEqual(st["period_skip_until"], NOW + 3600)
        on = make_ns(b6=True)
        on["queue"].append({"room": "甲房", "prize": "iPhone17",
                            "draw": NOW + 600})
        on["record_non_target"]("甲房", "电瓶车", product="电瓶车")
        self.assertEqual(len(on["queue"]), 1)  # never deleted
        st = on["room_state"][on["room_key"]("甲房")]
        self.assertEqual(st["period_skip_until"],
                         pt.next_hour_boundary(NOW))  # 15:00 not +3600
        self.assertEqual(st["non_iphone_category"], "电瓶车")

    def test_return_to_off_voids_on_returns_dong_replay(self):
        t_found = datetime(2026, 12, 27, 0, 19, 14).timestamp()
        q = {"room": "董先生", "prize": "iPad", "draw": t_found + 611}
        for b6, want_find in ((False, False), (True, True)):
            ns = make_ns(b6=b6, now=t_found + 407,
                         dt=datetime(2026, 12, 27, 0, 26))
            ns["CFG"]["return_lead_s"] = 300
            rk = ns["room_key"]("董先生")
            ns["room_state"][rk] = {
                "name": "董先生",
                "period_skip_until": pt.next_hour_boundary(t_found)}
            ns["prize_skip_until"][rk] = pt.next_hour_boundary(t_found)
            if b6:
                ns["_record_non_iphone_gate"]("董先生", "iPad", "iPad")
            ns["queue"].append(dict(q))
            # real check_room would guard; stub returns joined
            ns["_state"]["check_results"]["董先生"] = "joined"
            r = ns["return_to"](dict(q))
            self.assertEqual(bool(ops_of(ns, "find_in_list")),
                             want_find, b6)
            if b6:
                self.assertEqual(len(ns["queue"]), 1)


class TestResidueAndDedup(unittest.TestCase):
    def test_no_icon_and_icon_wait_off_on(self):
        off, on = make_ns(b6=False), make_ns(b6=True)
        self.assertEqual(off["no_icon_cooldown_s"]("琦儿", 1), 3600)
        self.assertEqual(on["no_icon_cooldown_s"]("琦儿", 1), 480)
        self.assertEqual(on["no_icon_cooldown_s"]("琦儿", 2), 900)
        self.assertEqual(on["no_icon_cooldown_s"]("甲房", 1), 480)
        on["CFG"]["icon_wait_s"] = 42
        self.assertEqual(on["icon_wait_for"]("甲房"), 30)
        self.assertEqual(off["icon_wait_for"]("甲房"), 30)

    def test_load_room_state_cleans_residue_on_seeds_off(self):
        for b6 in (False, True):
            ns = make_ns(b6=b6)
            data = {"琦儿": {"name": "琦儿",
                             "seeded": "qier-78entries-x",
                             "next_scan_at": NOW + 3600},
                    "甲房": {"name": "甲房", "a_tier": 1,
                           "next_scan_at": NOW + 480}}
            with open(ns["ROOM_STATE_PATH"], "w",
                      encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            ns["load_room_state"]()
            if b6:
                self.assertNotIn("a_rooms", ns["CFG"])
                self.assertIn(ns["room_key"]("琦儿"),
                              ns["room_state"])  # 整行不丢
                self.assertNotIn(
                    "seeded", ns["room_state"][ns["room_key"]("琦儿")])
                self.assertNotIn(
                    "next_scan_at",
                    ns["room_state"][ns["room_key"]("琦儿")])
                self.assertNotIn(
                    "a_tier", ns["room_state"][ns["room_key"]("甲房")])
                self.assertEqual(
                    ns["room_state"][ns["room_key"]("甲房")]
                    ["next_scan_at"], NOW + 480)  # cooldown kept
            else:
                self.assertIn("a_rooms", ns["CFG"])
                self.assertIn(ns["room_key"]("琦儿"), ns["room_state"])

    def test_scan_claim_within_300_off_120_on(self):
        for b6, want in ((False, 300), (True, 120)):
            ns = make_ns(b6=b6)
            ns["_coord"].scan_ok = False
            r = ns["_check_room"]("甲房", 65, 700)
            self.assertEqual(r, "skip_claimed")
            self.assertEqual(ns["_coord"].within_seen, [want])

    def test_peer_recently_checked_within_120_on(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round([("甲房", True), ("乙房", True)], "r", NOW,
                       refresh_done=True)
        ns["_coord"].peer_blocked = True
        sel = ns["_pick_patrol_candidate_b6"](
            [("甲房", 65, 700), ("乙房", 405, 700)], NOW)
        self.assertIn(120, ns["_coord"].within_seen)
        self.assertNotIn(300, ns["_coord"].within_seen)

    def test_coord_publish_patrol_checks_and_skips_on(self):
        ns = make_ns(b6=True)
        cl = ns["_patrol_checklist"]()
        cl.begin_round(["甲房", "乙房"], "r", NOW, refresh_done=True)
        cl.mark_seen("甲房", NOW, result="nobag")
        cl.mark_deferred("乙房", NOW, reason="cooldown",
                         cooldown_until=NOW + 300)
        ns["_record_non_iphone_gate"]("丙房", "MacBook", "MacBook")
        ns["_ops"].clear()
        ns["_coord_pub_at"][0] = 0
        ns["coord_publish"]("巡房", force=True)
        kw = ops_of(ns, "coord_publish")[0][1]
        self.assertIn("patrol_checks", kw)
        self.assertIn("seen_clear_at", kw["patrol_checks"]["甲房"])
        self.assertIn("deferred_at", kw["patrol_checks"]["乙房"])
        self.assertEqual(kw["prize_skips"][ns["room_key"]("丙房")],
                         pt.next_hour_boundary(NOW))
        off = make_ns(b6=False)
        off["coord_publish"]("巡房", force=True)
        kw = ops_of(off, "coord_publish")[0][1]
        self.assertNotIn("patrol_checks", kw)


class TestBrush(unittest.TestCase):
    def test_night_slot_off_exists_on_none(self):
        night = datetime(2026, 12, 28, 2, 0)
        off = make_ns(b7=False, dt=night, now=night.timestamp())
        on = make_ns(b7=True, dt=night, now=night.timestamp())
        self.assertIsNotNone(off["gap_browse_slot"](night))
        self.assertIsNone(on["gap_browse_slot"](night))
        self.assertTrue(off["gap_browse_due"]({}, dt=night,
                                              now_epoch=night.timestamp()))
        self.assertFalse(on["gap_browse_due"]({}, dt=night,
                                              now_epoch=night.timestamp()))
        for h, m in ((1, 30), (2, 0), (2, 30)):
            dt = datetime(2026, 12, 28, h, m)
            ns = make_ns(b7=True, dt=dt, now=dt.timestamp())
            self.assertEqual(ns["_brush_decide"]()["action"], "none")

    def test_afternoon_fill_remaining_restart_stop_2000(self):
        dt = datetime(2026, 12, 28, 15, 0)
        ns = make_ns(b7=True, dt=dt, now=dt.timestamp())
        dec = ns["_brush_decide"]()
        self.assertEqual((dec["action"], dec["count"]),
                         ("brush_afternoon", 3))
        st = ns["_brush_state"]()
        st.record_afternoon_done(dt, 2)
        ns["_save_brush_state"]()
        ns["_BRUSH_STATE"][0] = None  # restart: reload persisted
        ns["_state"]["dt"] = datetime(2026, 12, 28, 15, 10)
        dec = ns["_brush_decide"](now=ns["_state"]["dt"].timestamp())
        self.assertEqual(dec["count"], 1)  # only the remainder
        ns["_state"]["dt"] = datetime(2026, 12, 28, 20, 0)
        dec = ns["_brush_decide"](now=ns["_state"]["dt"].timestamp())
        self.assertNotEqual(dec["action"], "brush_afternoon")
        # xiaomi never brushes in the afternoon
        ns["CFG"]["device_id"] = "xiaomi"
        ns["_BRUSH_STATE"][0] = None
        ns["_state"]["dt"] = datetime(2026, 12, 28, 16, 0)
        dec = ns["_brush_decide"](now=ns["_state"]["dt"].timestamp())
        self.assertEqual(dec["action"], "none")

    def test_golden_tick_guard_defer_stagger_persist(self):
        dt = datetime(2026, 12, 28, 10, 0)
        ns = make_ns(b7=True, dt=dt, now=dt.timestamp())
        ns["_brush_tick"](dt.timestamp())
        for i in range(1, 5):  # 4 x 900s of golden drawing = 1 hour
            ns["_clock"].now = dt.timestamp() + i * 900
            ns["_brush_tick"](ns["_clock"].now)
        dec = ns["_brush_decide"](guarding=True)
        self.assertEqual(dec["action"], "defer_guard")
        ns["_BRUSH_STATE"][0] = None  # restart keeps pending brush
        dec = ns["_brush_decide"](guarding=False)
        self.assertEqual((dec["action"], dec["count"]),
                         ("brush_golden", 1))
        st = ns["_brush_state"]()
        st.record_golden_done(ns["_clock"].now)
        ns["_save_brush_state"]()
        self.assertEqual(ns["_brush_decide"]()["action"], "none")
        # dual-device stagger: xiaomi due 600s after huawei
        self.assertEqual(bb.stagger_offset_s("xiaomi")
                         - bb.stagger_offset_s("huawei"), 600)
        # night time never accrues golden credit
        night = datetime(2026, 12, 28, 2, 0)
        ns2 = make_ns(b7=True, dt=night, now=night.timestamp())
        ns2["_brush_tick"](night.timestamp())
        ns2["_brush_tick"](night.timestamp() + 3600)
        self.assertEqual(ns2["_brush_state"]().golden_pending, 0)

    def test_browse_gap_count_on_vs_three_off(self):
        dt = datetime(2026, 12, 28, 15, 0)
        on = make_ns(b7=True, dt=dt, now=dt.timestamp())
        self.assertEqual(on["browse_gap_three"](count=1), 1)
        off = make_ns(b7=False, dt=dt, now=dt.timestamp())
        self.assertEqual(off["browse_gap_three"](), 3)
        # night: batch7 inner refuses to start even if called
        night = datetime(2026, 12, 28, 2, 0)
        ns = make_ns(b7=True, dt=night, now=night.timestamp())
        self.assertEqual(ns["browse_gap_three"](count=3), 0)

    def test_brush_state_seed_from_legacy(self):
        dt = datetime(2026, 12, 28, 10, 0)
        ns = make_ns(b7=True, dt=dt, now=dt.timestamp())
        with open(ns["BROWSE_STATE_PATH"], "w", encoding="utf-8") as f:
            json.dump({"last_browse_at": dt.timestamp() - 3700}, f)
        st = ns["_brush_state"]()
        self.assertEqual(st.golden_pending, 1)  # overdue not lost
        self.assertTrue(os.path.exists(
            os.path.join(ns["_tmp"], "brush_state.json")))


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    print(f"PASS {result.testsRun - len(result.failures) - len(result.errors)}"
          f"/{result.testsRun}")
    sys.exit(0 if result.wasSuccessful() else 1)
