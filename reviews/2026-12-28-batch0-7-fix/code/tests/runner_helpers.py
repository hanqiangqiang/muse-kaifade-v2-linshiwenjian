# -*- coding: utf-8 -*-
"""Extract the real classification helpers from runner.py by AST so
offline tests exercise the formal logic without importing runner.py
(which needs config/token/device state)."""
import ast
import os
import re

RUNNER = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "runner.py")

WANT_FUNCS = {"texts", "popup_kind", "is_live_list", "is_drawer",
              "is_login_page", "is_lock_screen", "page_stable",
              "host_state", "_entry_frame_state", "canon_room",
              "is_followed", "room_key", "ocr_fix"}
WANT_ASSIGNS = {"POPUPS", "GEO_DEFAULT", "_ENTRY_FROM_FOLLOWED_LIST",
                "COORD"}


def load_helpers():
    src = open(RUNNER, encoding="utf-8").read()
    tree = ast.parse(src)
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANT_FUNCS:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets
                     if isinstance(t, ast.Name)]
            if any(n in WANT_ASSIGNS for n in names):
                nodes.append(node)
    # a_rooms default list, lifted from load_config's literal dict
    a_rooms = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value == "a_rooms":
                    a_rooms = ast.literal_eval(v)
    class _CoordStub:
        """Offline stand-in for coord.py identity checks: exact-name
        followed/core match against the default room list + sample
        rooms. Labelled substitute; formal code path unchanged."""
        def followed_known(self, room_key, name, followed):
            return name in followed
        def core_match(self, a, b):
            return a == b
    followed = a_rooms + ["ally", "陈伯", "陈伯(全能王)"]
    ns = {"re": re, "COORD": _CoordStub(),
          "_ENTRY_FROM_FOLLOWED_LIST": [False],
          "CFG": {"a_rooms": a_rooms, "followed_rooms": followed},
          "geo": lambda k: {"live_title_y": 150, "exit_xy": (675, 100),
                            "popup_unresponsive_xy": (247, 1288),
                            "popup_coupon_xy": (360, 1159),
                            "popup_result_xy": (360, 1149)}[k]}
    # POPUPS references geo(); GEO_DEFAULT is a plain dict
    mod = ast.Module(body=nodes, type_ignores=[])
    exec(compile(mod, RUNNER, "exec"), ns)
    return ns


def classify_kwargs(ns):
    return dict(popup_kind=ns["popup_kind"], popups=ns["POPUPS"],
                entry_frame_state=ns["_entry_frame_state"],
                is_live_list=ns["is_live_list"],
                is_lock_screen=ns["is_lock_screen"],
                is_login_page=ns["is_login_page"])
