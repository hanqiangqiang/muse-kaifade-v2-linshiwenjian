#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Codex返修第5/6/7批反例测试(隔离副本, 不部署不操作手机)。"""
import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "board"))

import brushboard
import coord
import patrol
import schedule

NOW = datetime(2026, 12, 28, 14, 40).timestamp()


class TestBatch5Collision(unittest.TestCase):
    def test_macbook30_iphone180_both_feasible(self):
        rounds = [{"room": "M", "prize": "MacBook", "draw": NOW + 30},
                  {"room": "I", "prize": "iPhone17", "draw": NOW + 180}]
        self.assertEqual(schedule.pick_next_round(rounds, NOW)["room"], "M")
        self.assertEqual(
            schedule.pick_next_round(rounds, NOW, only_one=True)["room"], "M")
        # 只能选一才奖品排序
        rounds[1]["draw"] = NOW + 100
        self.assertEqual(schedule.pick_next_round(rounds, NOW)["room"], "I")

    def test_redmi_boundaries(self):
        def allow(secs, top_draw, eligible=True, claimed=False, prize="iPhone17"):
            known = [{"room": "顶", "prize": prize, "draw": top_draw,
                      "eligible": eligible, "peer_claimed": claimed}]
            return schedule.redmi_yield_decision(
                "红米K80", secs, known, NOW)["allow"]
        self.assertTrue(allow(120, NOW + 301))
        self.assertFalse(allow(121, NOW + 301))       # 红米>120不参加
        self.assertFalse(allow(100, NOW + 300))       # iPhone300挡
        self.assertTrue(allow(100, NOW + 301))        # 301不挡
        self.assertFalse(allow(100, NOW + 200, claimed=True))   # 已认领挡
        self.assertTrue(allow(100, NOW + 200, eligible=False))  # 明确未关注不挡
        self.assertFalse(allow(100, NOW + 200, eligible=None))  # 未知挡
        self.assertTrue(allow(100, NOW + 200, prize="iPad"))    # 陈伯iPad不挡

    def test_unified_claim_guard_only(self):
        peer_claims = [{"room": "认领房", "prize": "iPhone17",
                        "draw": NOW + 200}]
        guard = {"room": "守房房", "prize": "iPhone17",
                 "draw_epoch": NOW + 250}
        out = schedule.unified_known_rounds([], peer_claims, guard, NOW)
        self.assertEqual([q["room"] for q in out], ["认领房", "守房房"])
        self.assertTrue(all(q["peer_claimed"] for q in out))
        # 剩余20秒内有效轮不滤
        out = schedule.unified_known_rounds(
            [{"room": "近", "prize": "iPhone17", "draw": NOW + 10}], [], None, NOW)
        self.assertEqual(len(out), 1)

    def test_tablet_proven_host_validity(self):
        rounds = [
            {"room": "潮爸老刘", "host": "潮爸老刘", "prize": "iPhone17",
             "draw": NOW + 600},
            {"room": "潮爸老刘12月28日", "prize": "iPhone17",
             "draw": NOW + 600},
            {"room": "乙", "host": "乙", "prize": "iPhone17", "draw": NOW + 600},
            {"room": "丙", "host": "丙", "prize": "iPhone17", "draw": NOW + 600},
            {"room": "丁", "host": "丁", "prize": "iPhone17", "draw": NOW + 600},
            {"room": "标题房", "prize": "iPhone17"},               # 无开奖不算
            {"room": "过期房", "host": "过期房", "prize": "iPhone17",
             "draw": NOW - 1},                                     # 过期不算
        ]
        self.assertEqual(schedule.count_iphone_rooms(rounds, now=NOW), 4)
        self.assertTrue(schedule.tablet_decision("iPad", 4)["allow"])
        rounds.append({"room": "戊", "host": "戊", "prize": "iPhone17",
                       "draw": NOW + 600})
        self.assertEqual(schedule.count_iphone_rooms(rounds, now=NOW), 5)
        self.assertFalse(schedule.tablet_decision("iPad", 5)["allow"])

    def test_watch_own_progress_only(self):
        t = schedule.parse_watch_task("观看直播3分钟 发表评论 已达成")
        self.assertEqual(t["required_min"], 3)
        self.assertIsNone(t["watched_s"])  # 评论已达成不填观看
        dec = schedule.watch_duration_decision(3, t["watched_s"], 100,
                                               operation_s=30)
        self.assertFalse(dec["allow"])     # 余100秒反例跳过
        t2 = schedule.parse_watch_task("观看直播3分钟 已达成")
        self.assertEqual(t2["watched_s"], 180)
        self.assertTrue(schedule.watch_duration_decision(
            3, t2["watched_s"], 100, operation_s=30)["allow"])

    def test_reminder_freeze_and_find_deadline(self):
        existing = {"room": "甲", "prize": "iPhone17", "draw": NOW + 600,
                    "shared_from": "user"}
        dec = schedule.normalize_user_reminder(
            {"room": "甲", "remaining_min": 30}, NOW, existing=existing)
        self.assertEqual(dec["action"], "duplicate_keep_first_draw")
        self.assertEqual(dec["ticket"]["draw"], NOW + 600)  # 不顺延
        # 找房不用开奖-40: 剩余20秒仍尝试
        self.assertGreater(schedule.find_card_deadline(NOW + 20, NOW), NOW)
        self.assertLessEqual(schedule.find_card_deadline(NOW + 20, NOW),
                             NOW + 20)

    def test_same_round_evidence(self):
        base = dict(same_host=True, same_prize=True)
        d = schedule.same_round_decision(
            NOW + 108, 100, NOW, expected_prize="iPhone17",
            page_prize="iPhone18", **base)
        self.assertEqual(d["action"], "treat_as_new_round_reevaluate")
        d = schedule.same_round_decision(
            NOW + 108, 100, NOW, expected_prize="iPhone17",
            page_prize="iPhone17",
            frames=[{"secs": 200, "at": NOW - 10, "prize": "iPhone17"},
                    {"secs": 300, "at": NOW, "prize": "iPhone17"}], **base)
        self.assertEqual(d["action"], "treat_as_new_round_reevaluate")
        d = schedule.same_round_decision(
            NOW + 108, 100, NOW, expected_prize="iPhone17",
            page_prize=None, **base)
        self.assertTrue(d["ambiguous"])
        self.assertFalse(d["inherit_eligible"])
        d = schedule.same_round_decision(
            NOW + 108, 100, NOW, expected_prize="iPhone17",
            page_prize="iPhone17",
            frames=[{"secs": 110, "at": NOW - 10, "prize": "iPhone17"},
                    {"secs": 100, "at": NOW, "prize": "iPhone17"}], **base)
        self.assertEqual(d["action"], "join_by_page_countdown")

    def test_real_panel_xiaomi_121_180_181(self):
        sys.path.insert(0, os.path.dirname(__file__))
        from test_wired_b4b5 import make_ns, ENTERED_FRAME
        for secs, want in ((121, "joined"), (180, "joined"),
                           (181, "queued")):
            ns = make_ns(b4=True, b5=True)
            ns["CFG"]["return_lead_s"] = 120  # 小米返房提前量
            ns["CFG"]["join_at_s"] = 120
            ns["_state"]["secs"] = secs
            ns["_state"]["prize"] = "iPhone17"
            ns["panel"] = lambda d: ("福袋奖品 iPhone17 参与条件", [])
            ns["_SAME_ROOM_NEXT"] = [secs <= 180]
            self.assertEqual(ns["handle_panel"]("某主播", ENTERED_FRAME),
                             want, secs)

    def test_next_round_121_180_181(self):
        for secs, want in ((121, "stay_join"), (180, "stay_join"),
                           (181, "leave_queue_return")):
            d = schedule.next_round_decision(
                NOW, NOW + 5, next_secs=secs, prize_eligible=True,
                read_clear=True)
            self.assertEqual(d["action"], want, secs)
        d = schedule.next_round_decision(NOW, NOW + 11, next_secs=100,
                                         prize_eligible=True, read_clear=True)
        self.assertNotEqual(d["action"], "stay_join")  # 窗口外未清离开


class TestBatch6Patrol(unittest.TestCase):
    def test_missed_not_complete(self):
        cl = patrol.PatrolChecklist()
        cl.begin_round(["甲"], "r", NOW, refresh_done=True)
        cl.mark_missed("甲", NOW, "ui_unresolved")
        c = cl.counts()
        self.assertEqual((c["should"], c["seen"], c["missed"]), (1, 0, 1))
        self.assertFalse(c["complete"])
        self.assertTrue(c["reconciled"])
        self.assertEqual(c["missed_reasons"]["甲"]["reason"], "ui_unresolved")
        self.assertGreater(c["missed_reasons"]["甲"]["next_retry_at"], NOW)
        self.assertEqual(cl.next_room(NOW)["action"], "temporarily_unable")
        self.assertEqual(cl.next_room(NOW + 121)["action"], "visit")
        cl.mark_seen("甲", NOW + 121, result="queued")
        self.assertTrue(cl.counts()["complete"])
        self.assertTrue(cl.counts()["all_seen"])

    def test_not_read_clear_not_seen(self):
        cl = patrol.PatrolChecklist()
        cl.begin_round(["甲", "乙", "丙"], "r", NOW, refresh_done=True)
        cl.mark_seen("甲", NOW, result="fail", read_clear=False)
        cl.mark_deferred("乙", NOW, reason="retry_queue",
                         cooldown_until=NOW + 60)
        cl.mark_seen("丙", NOW, result="skip", read_clear=True)
        c = cl.counts()
        self.assertEqual((c["seen"], c["missed"], c["deferred"]), (1, 1, 1))
        self.assertFalse(c["complete"])

    def test_900_wait_not_round_done(self):
        cl = patrol.PatrolChecklist()
        cl.begin_round(["甲"], "r", NOW, refresh_done=True)
        cl.mark_deferred("甲", NOW, reason="cooldown",
                         cooldown_until=NOW + 1000)
        dec = cl.next_room(NOW)
        self.assertNotEqual(dec["action"], "round_done")
        self.assertEqual(dec["wait_until"], NOW + 1000)

    def test_dedup_120_stale_seen(self):
        cl = patrol.PatrolChecklist()
        cl.begin_round(["甲"], "r", NOW, refresh_done=True)
        cl.apply_peer("甲", "seen_clear", NOW - 300, current_now=NOW)
        self.assertEqual(cl.get("甲").state, patrol.PENDING)  # 300秒前不算已看
        cl.apply_peer("甲", "seen_clear", NOW - 119, current_now=NOW)
        self.assertEqual(cl.get("甲").state, patrol.SEEN)
        dedup = patrol.PeerDedup()
        dedup.mark_seen_clear("乙", "peer", NOW - 300)
        self.assertFalse(dedup.decision("乙", "me", NOW)["blocked"])
        dedup.claim("丙", "peer", NOW - 119)
        self.assertTrue(dedup.decision("丙", "me", NOW)["blocked"])
        self.assertFalse(dedup.decision("丙", "me", NOW + 2)["blocked"])  # 过期重回待看
        # 重启读回时间戳仍按各自时刻
        dedup2 = patrol.PeerDedup.from_dict(dedup.to_dict())
        self.assertFalse(dedup2.decision("乙", "me", NOW)["blocked"])

    def test_gate_hour_and_cap(self):
        gate = patrol.NonIPhoneHourGate()
        trig, rec = gate.record_discovery("甲", "MacBook Pro", NOW,
                                          source="after_draw_next")
        self.assertTrue(trig)
        until = datetime(2026, 12, 28, 15, 0).timestamp()
        self.assertEqual(rec["until"], until)  # 14:40停到15:00
        self.assertEqual(gate.cap_cooldown_until("甲", until + 3600, NOW),
                         until)  # 冷却不跨整点max
        self.assertFalse(gate.can_new_patrol("甲", NOW)["allowed"])
        # 已排执行不受影响, 奖品不清不触发
        self.assertEqual(gate.queue_action(
            {"room": "甲", "draw": NOW + 600}, NOW), "return_as_planned")
        trig2, _ = gate.record_discovery("乙", "随便什么", NOW)
        self.assertFalse(trig2)

    def test_ipad_0019_chain_queue_kept(self):
        # 董先生iPad 00:19发现剩余611秒开奖00:29: 停巡记到01:00,
        # 已排轮00:26返房/00:27参加不受停巡影响
        t = datetime(2026, 12, 27, 0, 19, 14).timestamp()
        gate = patrol.NonIPhoneHourGate()
        trig, rec = gate.record_discovery("董先生", "iPad", t)
        self.assertTrue(trig)
        self.assertEqual(rec["until"],
                         datetime(2026, 12, 27, 1, 0).timestamp())
        q = {"room": "董先生", "prize": "iPad", "draw": t + 611}
        self.assertEqual(gate.queue_action(q, t + 407),
                         "return_as_planned")  # 00:26返房
        self.assertFalse(gate.can_new_patrol("董先生", t + 407)["allowed"])

    def test_legacy_clean_qier_row_kept(self):
        cfg, rooms, removed = patrol.clean_legacy_state(
            {"a_rooms": ["甲"]},
            {"琦儿": {"seeded": "qier-x", "next_scan_at": NOW + 3600,
                      "last_prize_type": "iPhone17"},
             "甲": {"a_tier": 1, "next_scan_at": NOW + 480},
             "乙": {"visited_cd": 420, "next_scan_at": NOW + 420}})
        self.assertNotIn("a_rooms", cfg)
        self.assertIn("琦儿", rooms)
        self.assertNotIn("seeded", rooms["琦儿"])
        self.assertNotIn("next_scan_at", rooms["琦儿"])
        self.assertEqual(rooms["琦儿"]["last_prize_type"], "iPhone17")
        self.assertNotIn("a_tier", rooms["甲"])
        self.assertEqual(rooms["甲"]["next_scan_at"], NOW + 480)
        self.assertEqual(rooms["乙"]["next_scan_at"], 0)
        self.assertEqual(patrol.icon_wait_s(), 30)


class TestBatch7Brush(unittest.TestCase):
    def test_interval_split_long_guard(self):
        st = brushboard.BrushState("xiaomi")
        t0 = datetime(2026, 12, 28, 14, 0).timestamp()
        got = st.add_golden_interval(t0, t0 + 7200)  # 14-16, 只计14-15
        self.assertEqual(got, 3600)
        st2 = brushboard.BrushState("huawei")
        t1 = datetime(2026, 12, 28, 9, 0).timestamp()
        self.assertEqual(st2.add_golden_interval(t1, t1 + 7200), 7200)  # 不封顶900
        night = datetime(2026, 12, 28, 1, 30).timestamp()
        self.assertEqual(st2.add_golden_interval(night, night + 5400), 0)
        org = datetime(2026, 12, 28, 3, 0).timestamp()
        self.assertEqual(st2.add_golden_interval(org, org + 3600), 0)

    def test_decide_peer_and_periods(self):
        st = brushboard.BrushState("huawei")
        st.golden_pending = 1
        dt = datetime(2026, 12, 28, 10, 0)
        d = brushboard.decide_brush(dt, st, dt.timestamp(), peer_browsing=True)
        self.assertEqual(d["action"], "defer_peer")
        d = brushboard.decide_brush(dt, st, dt.timestamp(), guarding=True)
        self.assertEqual(d["action"], "defer_guard")
        for hh, mm in ((1, 30), (2, 0), (2, 30)):
            dt = datetime(2026, 12, 28, hh, mm)
            self.assertNotEqual(
                brushboard.decide_brush(dt, st, dt.timestamp())["action"],
                "brush_afternoon")
        dt = datetime(2026, 12, 28, 16, 0)
        xm = brushboard.BrushState("xiaomi")
        self.assertNotEqual(
            brushboard.decide_brush(dt, xm, dt.timestamp())["action"],
            "brush_afternoon")  # 下午仅华为

    def test_afternoon_per_item_persist_crash(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "brush.json")
            st = brushboard.BrushState("huawei")
            slot = datetime(2026, 12, 28, 16, 0)
            for _ in range(2):  # 逐条落盘后崩溃
                st.record_afternoon_done(slot, 1)
                with open(path, "w") as f:
                    json.dump(st.to_dict(), f)
            st2 = brushboard.BrushState.from_dict(json.load(open(path)))
            d = brushboard.decide_brush(slot, st2, slot.timestamp())
            self.assertEqual(d["count"], 1)  # 只补剩余1, 不重复已刷2


class TestBatch7Board(unittest.TestCase):
    def test_confirmed_exclude_consistent(self):
        rounds = brushboard.merge_rounds([
            {"device": "huawei", "room": "甲", "draw_at": "2026-12-28T10:00:00",
             "kind": "confirmed", "prize": "iPhone17"},
            {"device": "huawei", "room": "甲", "draw_at": "2026-12-28T10:00:00",
             "kind": "excluded", "prize": "iPhone17"}])
        s = brushboard.summarize(rounds)
        self.assertEqual((s["confirmed_raw"], s["confirmed"]), (1, 0))
        sets = brushboard.three_number_sets(rounds)
        self.assertEqual(sets["total"]["confirmed"], 0)
        self.assertEqual(sets["by_device"]["huawei"]["confirmed"], 0)
        self.assertTrue(sets["reconciled"])

    def test_guard_not_confirmed_or_joined(self):
        rounds = brushboard.merge_rounds([
            {"device": "huawei", "room": "甲", "draw_at": "2026-12-28T10:00:00",
             "kind": "guard", "prize": "iPhone17"}])
        s = brushboard.summarize(rounds)
        self.assertEqual((s["guard"], s["confirmed_raw"], s["joined_raw"]),
                         (1, 0, 0))

    def test_cross_day_liuyuanyuan(self):
        rounds = brushboard.merge_rounds([
            {"device": "huawei", "room": "刘媛媛·媛之有物",
             "draw_at": "2026-12-18T00:00:13", "kind": "confirmed",
             "prize": "iPhone17"},
            {"device": "huawei", "room": "刘媛媛",
             "draw_at": "2026-12-18T00:00:13", "kind": "guard",
             "prize": "iPhone17"},
            {"device": "huawei", "room": "刘媛媛",
             "draw_at": "2026-12-18T00:00:13", "kind": "draw",
             "prize": "iPhone17"}])
        self.assertEqual(len(rounds), 1)
        s = brushboard.summarize(rounds)
        self.assertEqual((s["confirmed"], s["guard"], s["draw_done"]), (1, 1, 1))

    def test_overrides_key_no_action_conflict(self):
        local = [{"device": "huawei", "room_contains": "甲",
                  "draw_minute": "2026-12-28T10:00", "action": "exclude"}]
        incoming = [{"device": "huawei", "room_contains": "甲",
                     "draw_minute": "2026-12-28T10:00", "action": "lost"}]
        merged, conflicts = brushboard.protect_overrides_detailed(local, incoming)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["action"], "exclude")  # 本地优先
        self.assertEqual(len(conflicts), 1)

    def test_overrides_sync_writer(self):
        with tempfile.TemporaryDirectory() as td:
            local_path = os.path.join(td, "result_overrides.json")
            local = [{"device": "huawei", "room_contains": "甲",
                      "draw_minute": "2026-12-28T10:00", "action": "exclude"}]
            with open(local_path, "w") as f:
                json.dump(local, f)
            with open(local_path + ".incoming", "w") as f:
                json.dump([{"device": "huawei", "room_contains": "乙",
                            "draw_minute": "2026-12-28T11:00",
                            "action": "lost"}], f)
            res = brushboard.sync_overrides_file(local_path)
            self.assertEqual(res["merged"], 2)
            self.assertTrue(res["written"])
            self.assertTrue(os.path.exists(res["backup"]))
            self.assertEqual(len(json.load(open(local_path))), 2)
            # 损坏incoming中止, 原件不动
            before = open(local_path, "rb").read()
            with open(local_path + ".incoming", "w") as f:
                f.write("{broken")
            with self.assertRaises(ValueError):
                brushboard.sync_overrides_file(local_path)
            self.assertEqual(open(local_path, "rb").read(), before)
            # 并发写者: 锁文件存在时中止
            with open(local_path + ".sync.lock", "w") as f:
                f.write("x")
            with self.assertRaises(ValueError):
                brushboard.sync_overrides_file(local_path)
            os.remove(local_path + ".sync.lock")

    def test_phone_unknown_offline(self):
        self.assertEqual(brushboard.format_phone_log_fields(),
                         "fg_app=unknown storage_free_mb=unknown")


class TestSwitchOffDifferential(unittest.TestCase):
    def test_coord_shadow_off_old_filter(self):
        peer = {"ts": NOW, "queue": [
            {"room": "近", "prize": "iPhone17", "draw": NOW + 10},
            {"room": "远", "prize": "iPhone17", "draw": NOW + 600,
             "eligible": True}],
            "claims": [{"room": "认领", "prize": "iPhone17",
                        "draw": NOW + 300}]}
        orig = coord._batch_enabled
        try:
            coord._batch_enabled = lambda n: False
            out = coord.shadow_peer_queue(peer, NOW, room_key=lambda x: x)
            self.assertEqual([q["room"] for q in out], ["远"])  # 旧+20/只队列
            self.assertNotIn("peer_claimed", out[0])
            coord._batch_enabled = lambda n: True
            out = coord.shadow_peer_queue(peer, NOW, room_key=lambda x: x)
            rooms = {q["room"] for q in out}
            self.assertEqual(rooms, {"近", "远", "认领"})
        finally:
            coord._batch_enabled = orig

    def test_board_preprocess_tuple_off_on(self):
        import board_preprocess as pre
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, "dev")
            os.makedirs(os.path.join(root, "logs"))
            with open(os.path.join(root, "logs", "actions-20261228.jsonl"),
                      "w") as f:
                f.write(json.dumps({"action": "轮次汇总", "room": "甲",
                                    "prize": "iPhone17",
                                    "draw_at": "2026-12-28T10:00:00",
                                    "result": "未中奖"}, ensure_ascii=False) + "\n")
            cfg = os.path.join(td, "config.json")
            os.environ["FUDAI_BOARD_CONFIG"] = cfg
            try:
                json.dump({"batch7_enabled": False}, open(cfg, "w"))
                self.assertEqual(len(pre.parse_actions(root, "huawei",
                                                       "20261228")), 5)
                json.dump({"batch7_enabled": "false"}, open(cfg, "w"))
                self.assertEqual(len(pre.parse_actions(root, "huawei",
                                                       "20261228")), 5)
                json.dump({"batch7_enabled": True}, open(cfg, "w"))
                self.assertEqual(len(pre.parse_actions(root, "huawei",
                                                       "20261228")), 6)
            finally:
                os.environ.pop("FUDAI_BOARD_CONFIG", None)

    def test_cross_day_parse_adjacent(self):
        import board_preprocess as pre
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, "dev")
            os.makedirs(os.path.join(root, "logs"))
            with open(os.path.join(root, "logs", "actions-20261217.jsonl"),
                      "w") as f:
                f.write(json.dumps(
                    {"action": "确认", "room": "刘媛媛",
                     "result": "参加成功 iPhone17，真实开奖"
                               "2026-12-18T00:00:13，等待开奖"},
                    ensure_ascii=False) + "\n")
            with open(os.path.join(root, "logs", "actions-20261218.jsonl"),
                      "w") as f:
                f.write(json.dumps(
                    {"action": "守房/开奖", "room": "刘媛媛",
                     "prize": "iPhone17",
                     "draw_at": "2026-12-18T00:00:13",
                     "result": "未中奖"}, ensure_ascii=False) + "\n")
            cfg = os.path.join(td, "config.json")
            json.dump({"batch7_enabled": True}, open(cfg, "w"))
            os.environ["FUDAI_BOARD_CONFIG"] = cfg
            try:
                parsed = pre.parse_actions(root, "huawei", "20261218")
                self.assertEqual(len(parsed[5]), 1)  # 前日确认拼入
                self.assertEqual(len(parsed[4]), 1)  # 当日守房
            finally:
                os.environ.pop("FUDAI_BOARD_CONFIG", None)


if __name__ == "__main__":
    unittest.main()
