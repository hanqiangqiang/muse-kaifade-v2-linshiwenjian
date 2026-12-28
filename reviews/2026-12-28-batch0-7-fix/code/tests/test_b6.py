# -*- coding: utf-8 -*-
"""第6批离线用例: 规格6.1/6.2/6.3证明栏逐条变测试。运行: python3 tests/test_b6.py"""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from patrol import (  # noqa: E402
    PatrolChecklist, NonIPhoneHourGate, PeerDedup, patrol_mode,
    find_residue, clean_legacy_state, visited_cooldown_s,
    no_icon_cooldown_s, icon_wait_s, icon_wait_extension_s, return_lead_s,
    next_hour_boundary, ENTRY_PATH,
    EMPTY_NOBODY_LIVE, EMPTY_NOT_READ_CLEAR, EMPTY_GUARD_INTERRUPT,
    EMPTY_ROUND_COMPLETE, EMPTY_NO_ROOM,
)

T0 = datetime(2026, 12, 27, 0, 0).timestamp()


def mk(rooms=("甲", "乙", "丙"), now=T0):
    c = PatrolChecklist()
    c.begin_round(list(rooms), "r1", now, refresh_done=True)
    return c


class Test61Checklist(unittest.TestCase):
    def test_begin_requires_refresh_and_only_followed(self):
        c = PatrolChecklist()
        with self.assertRaises(ValueError):
            c.begin_round(["甲"], "r", T0, refresh_done=False)
        c.begin_round([("甲", True), ("乙", False), ("丙", True)], "r", T0,
                      refresh_done=True)
        self.assertEqual([e.room for e in c.entries], ["甲", "丙"])
        self.assertEqual(ENTRY_PATH, ("我", "关注", "直播中"))

    def test_merge_screen_no_reset(self):
        c = mk()
        c.mark_seen("甲", T0 + 10, result="无福袋")
        added = c.merge_screen(["甲", "丁"], T0 + 20)
        self.assertEqual(added, 1)
        self.assertEqual(c.get("甲").state, "seen")  # 轮中读屏不重头
        self.assertEqual(c.get("丁").state, "pending")

    def test_four_counts_reconcile(self):
        c = mk(("甲", "乙", "丙", "丁"))
        c.mark_seen("甲", T0)
        c.mark_deferred("乙", T0, reason="cooldown")
        c.mark_missed("丙", T0, reason="bottom_row_unreachable")
        n = c.counts()
        self.assertEqual((n["should"], n["seen"], n["deferred"],
                          n["missed"], n["pending"]), (4, 1, 1, 1, 1))
        self.assertTrue(n["reconciled"])
        with self.assertRaises(ValueError):
            c.mark_deferred("丁", T0, reason="")  # 暂缓必须有原因

    def test_cooldown_room_goes_last_and_legit_wait(self):
        c = mk()
        c.set_cooldown("甲", T0 + 600)
        self.assertEqual(c.next_room(T0)["room"], "乙")  # 冷却放后面
        c.mark_seen("乙", T0)
        c.mark_seen("丙", T0)
        d = c.next_room(T0 + 60)
        self.assertEqual(d["action"], "wait_cooldown")
        self.assertTrue(d["legit_wait"])
        self.assertEqual(d["wait_until"], T0 + 600)
        self.assertEqual(c.next_room(T0 + 600)["room"], "甲")  # 到期再巡

    def test_serialize_resume_after_force_stop(self):
        c = mk()
        c.mark_seen("甲", T0, result="queued")
        c.mark_deferred("乙", T0, reason="peer_claimed_unseen")
        c2 = PatrolChecklist.from_json(c.to_json())  # 强停/重启续看
        self.assertEqual(c2.counts(), c.counts())
        self.assertEqual(c2.next_room(T0)["room"], "丙")  # 不重头

    def test_guard_interrupt_resume_same_round(self):
        c = mk()
        c.mark_seen("甲", T0)
        c.interrupt_for_guard()  # 巡中要开奖先守房
        self.assertEqual(c.next_room(T0)["action"], "guard_first")
        self.assertEqual(c.empty_scan_reason(T0), EMPTY_GUARD_INTERRUPT)
        c2 = PatrolChecklist.from_json(c.to_json())
        c2.resume_after_guard()  # 守完接着巡
        self.assertEqual(c2.next_room(T0)["room"], "乙")

    def test_peer_claim_seen_deferred_expired_separate(self):
        c = mk()
        c.apply_peer("甲", "claimed", T0)  # 对方认领未看清只能暂缓
        self.assertEqual(c.get("甲").state, "deferred")
        self.assertEqual(c.counts()["seen"], 0)
        c.apply_peer("乙", "seen_clear", T0 + 5, result="无福袋")  # 看清共享才算已看
        self.assertEqual(c.get("乙").state, "seen")
        self.assertEqual(c.get("乙").seen_source, "peer")
        c.apply_peer("丙", "deferred", T0)  # 对方暂缓不算已看
        self.assertEqual(c.get("丙").state, "deferred")
        # 认领失效回待看
        self.assertEqual(c.expire_peer_claims(T0 + 121), ["甲"])
        self.assertEqual(c.get("甲").state, "pending")
        self.assertNotEqual(c.get("甲").peer_claim_at, c.get("乙").peer_seen_at)

    def test_empty_scan_reasons(self):
        self.assertEqual(mk(()).empty_scan_reason(T0), EMPTY_NOBODY_LIVE)
        c = mk(("甲",))
        c.mark_seen("甲", T0)
        self.assertEqual(c.empty_scan_reason(T0), EMPTY_ROUND_COMPLETE)
        c2 = mk(("甲",))
        self.assertEqual(c2.empty_scan_reason(T0, read_clear=False),
                         EMPTY_NOT_READ_CLEAR)
        c2.mark_deferred("甲", T0, reason="cooldown", cooldown_until=T0 + 300)
        self.assertEqual(c2.empty_scan_reason(T0), EMPTY_NO_ROOM)

    def test_switch_rollback(self):
        self.assertEqual(patrol_mode(True), "checklist")
        self.assertEqual(patrol_mode(False), "legacy_scan_one_screen")
        c = PatrolChecklist(enabled=False)
        self.assertEqual(c.next_room(T0)["action"], "legacy_scan_one_screen")


class Test62NonIPhoneHour(unittest.TestCase):
    def test_dong_ipad_replay_queue_not_cancelled(self):
        """董先生iPad回放: 00:19:14剩611秒记队列, 00:26返房不得取消。
        00:19:14+611s=00:29:25开奖; 00:27参加、00:29守房结束(规格6.2)。"""
        t_found = datetime(2026, 12, 27, 0, 19, 14).timestamp()
        draw = t_found + 611
        self.assertEqual(datetime.fromtimestamp(draw).strftime("%H:%M:%S"),
                         "00:29:25")
        queue = [{"room": "董先生", "prize": "iPad", "draw": draw}]
        gate = NonIPhoneHourGate()
        # 即使本小时停新巡被触发(drawable=False强制), 已排队不删
        gate.record_prize("董先生", "iPad", t_found, drawable=False)
        self.assertEqual(gate.apply_to_queue(queue, "董先生", t_found), queue)
        t_return = datetime(2026, 12, 27, 0, 26).timestamp()
        self.assertEqual(gate.queue_action(queue[0], t_return),
                         "return_as_planned")
        # 新巡查本小时停, 整点解除
        self.assertFalse(gate.can_new_patrol("董先生", t_return)["allowed"])
        t_hour = datetime(2026, 12, 27, 1, 0).timestamp()
        self.assertTrue(gate.can_new_patrol("董先生", t_hour)["allowed"])

    def test_four_cases(self):
        gate = NonIPhoneHourGate()
        t = datetime(2026, 12, 27, 14, 40).timestamp()
        # 1 新巡查停: 明确不抽产品取消到15:00整点
        self.assertTrue(gate.record_prize("甲", "电瓶车", t))
        d = gate.can_new_patrol("甲", t + 60)
        self.assertFalse(d["allowed"])
        self.assertEqual(d["until"], next_hour_boundary(t))
        self.assertEqual(datetime.fromtimestamp(d["until"]).hour, 15)
        # 2 已排队返房 / 3 已参加守完
        self.assertEqual(gate.queue_action({"room": "甲"}, t),
                         "return_as_planned")
        self.assertEqual(gate.queue_action({"room": "甲", "joined": True}, t),
                         "guard_to_finish")
        self.assertEqual(
            gate.queue_action({"room": "甲", "possibly_joined": True}, t),
            "guard_to_finish")
        # 4 没读清不触发
        self.assertFalse(gate.record_prize("乙", "电瓶车", t, read_clear=False))
        self.assertFalse(gate.record_prize("乙", "未知", t))
        self.assertTrue(gate.can_new_patrol("乙", t)["allowed"])

    def test_drawable_categories_not_stopped(self):
        # CALIBERS 4.2 全停口径: 明确非iPhone类别读清即停本小时新巡,
        # MacBook/其他手机/平板都触发(可抽轮次靠队列保留); iPhone不触发。
        gate = NonIPhoneHourGate()
        t = datetime(2026, 12, 27, 10, 5).timestamp()
        self.assertFalse(gate.record_prize("甲", "iPhone17", t))
        self.assertTrue(gate.can_new_patrol("甲", t)["allowed"])
        for prize in ("MacBook Pro", "华为手机", "iPad平板"):
            gate2 = NonIPhoneHourGate()
            self.assertTrue(gate2.record_prize("甲", prize, t), prize)
            self.assertFalse(gate2.can_new_patrol("甲", t)["allowed"], prize)

    def test_exemptions_and_period_and_cooldown_cap(self):
        gate = NonIPhoneHourGate()
        t = datetime(2026, 12, 27, 14, 59).timestamp()
        gate.record_prize("甲", "拍立得", t)
        self.assertTrue(gate.can_new_patrol("甲", t, user_named=True)["allowed"])
        self.assertTrue(gate.can_new_patrol(
            "甲", t, same_room_next_round=True)["allowed"])
        # 其他冷却不得延过整点(14:59发现不延到15:14/15:29/15:44)
        self.assertEqual(gate.cap_cooldown_until("甲", t + 2700, t),
                         next_hour_boundary(t))
        # 整点解除遵守时段规则: 15:00后停抽时段不因解除就巡
        t15 = datetime(2026, 12, 27, 15, 0).timestamp()
        d = gate.can_new_patrol("甲", t15, period_allows_patrol=False)
        self.assertFalse(d["allowed"])
        self.assertEqual(d["reason"], "period")

    def test_gate_serialize(self):
        gate = NonIPhoneHourGate()
        gate.record_prize("甲", "电瓶车", T0 + 600)
        g2 = NonIPhoneHourGate.from_dict(gate.to_dict())
        self.assertFalse(g2.can_new_patrol("甲", T0 + 700)["allowed"])
        self.assertTrue(g2.can_new_patrol("甲", T0 + 3600)["allowed"])


class Test63ResidueAndDedup(unittest.TestCase):
    def test_find_residue_grep(self):
        old = 'A=CFG["a_rooms"]; within=300; trio_scan_due(...); seeded=1'
        self.assertIn("a_rooms", find_residue(old))
        self.assertIn("within=300", find_residue(old))
        self.assertEqual(find_residue("checklist within=120"), [])

    def test_clean_legacy_state(self):
        cfg, rooms, removed = clean_legacy_state(
            {"a_rooms": ["甲"], "gap_browse": True},
            {"琦儿": {"seeded": "qier-78entries-0joined-direct-60min",
                      "next_scan_at": T0 + 3600},
             "甲": {"a_tier": 1, "next_scan_at": T0 + 480}})
        self.assertNotIn("a_rooms", cfg)
        self.assertIn("琦儿", rooms)             # 带qier整行不丢
        self.assertNotIn("seeded", rooms["琦儿"])
        self.assertNotIn("next_scan_at", rooms["琦儿"])
        self.assertNotIn("a_tier", rooms["甲"])  # 分档字段删
        self.assertEqual(rooms["甲"]["next_scan_at"], T0 + 480)  # 正常冷却保留
        self.assertTrue(removed)

    def test_uniform_waits(self):
        # 各房同等待: 无420/600、无琦儿3600
        self.assertEqual(visited_cooldown_s("琦儿"), visited_cooldown_s("甲"))
        self.assertEqual(no_icon_cooldown_s(1), 480)
        self.assertEqual(no_icon_cooldown_s(2), 900)
        self.assertEqual((icon_wait_s(), icon_wait_extension_s()), (30, 0))
        self.assertEqual((return_lead_s("huawei"), return_lead_s("xiaomi")),
                         (180, 120))

    def test_dedup_120_claim_vs_seen_separate(self):
        d = PeerDedup()
        d.claim("甲", "xiaomi", T0)
        self.assertTrue(d.peer_blocks("甲", "huawei", T0 + 119))
        self.assertFalse(d.peer_blocks("甲", "huawei", T0 + 120))
        self.assertFalse(d.peer_blocks("甲", "huawei", T0 + 300))
        # 看清时间单独算: 认领已过120, 看清后重新挡120
        d.mark_seen_clear("甲", "xiaomi", T0 + 200, result="无福袋")
        dec = d.decision("甲", "huawei", T0 + 250)
        self.assertTrue(dec["blocked"])
        self.assertEqual(dec["reason"], "peer_seen_clear")
        self.assertEqual(dec["claim_age_s"], 250)
        self.assertEqual(dec["seen_age_s"], 50)
        self.assertFalse(d.peer_blocks("甲", "huawei", T0 + 320))
        # 自己不挡自己
        self.assertFalse(d.peer_blocks("甲", "xiaomi", T0 + 210))

    def test_dedup_deferred_and_expired_not_block(self):
        d = PeerDedup()
        d.mark_deferred("乙", "xiaomi", T0)  # 对方暂缓没看清, 不算查过
        self.assertFalse(d.peer_blocks("乙", "huawei", T0 + 10))
        d.claim("丙", "xiaomi", T0)
        d.expire_claim("丙")                 # 认领失效不挡
        self.assertFalse(d.peer_blocks("丙", "huawei", T0 + 10))
        d2 = PeerDedup.from_dict(d.to_dict())
        self.assertEqual(d2.within_s, 120)


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    print(f"通过 {result.testsRun - len(result.failures) - len(result.errors)}"
          f"/{result.testsRun}")
    sys.exit(0 if result.wasSuccessful() else 1)
