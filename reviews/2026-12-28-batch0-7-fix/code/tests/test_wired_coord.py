# -*- coding: utf-8 -*-
"""子任务H coord接线离线测试: 认领/看清去重120秒, 共享字段与第5/6批调度巡房对接,
batch4三态资格/精确匹配, batch5 pick_divided排序。
临时共享目录 + 假时钟(now参数)。
Run: python3 -m unittest tests.test_wired_coord (from batch-wired/)
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import coord

NOW = 1_800_000_000.0
RK = lambda r: r  # noqa: E731


class CoordBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.enabled = set()
        patches = [
            mock.patch.object(coord, "SHARED_DIR", self.tmp.name),
            mock.patch.object(coord, "STATE_PATH",
                              os.path.join(self.tmp.name, "state.json")),
            mock.patch.object(coord, "LOCK_PATH",
                              os.path.join(self.tmp.name, "state.lock")),
            mock.patch.object(coord, "_batch_enabled",
                              lambda n: n in self.enabled),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def peer(self, **kw):
        base = {"ts": NOW, "queue": [], "guard": None, "claims": [],
                "recent_checks": {}}
        base.update(kw)
        return base


class TestDedupOff(CoordBase):
    def test_old_within_respected(self):
        peer = self.peer(recent_checks={"房A": NOW - 200})
        self.assertTrue(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=120))

    def test_old_scan_claim_within_300(self):
        ok, detail = coord.try_scan_claim("huawei", RK, "房A", 300, now=NOW)
        self.assertTrue(ok)
        self.assertEqual(detail["within_used"], 300)
        st = coord.read_state()
        self.assertEqual(st["scan_claims"]["房A"]["expires"], NOW + 300)
        self.assertNotIn("patrol_checks", st.get("huawei") or {})


class TestDedup120(CoordBase):
    def setUp(self):
        super().setUp()
        self.enabled = {6}

    def test_runner_within_300_clamped_to_120(self):
        peer = self.peer(recent_checks={"房A": NOW - 121})
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        peer = self.peer(recent_checks={"房A": NOW - 119})
        self.assertTrue(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))

    def test_claimed_and_seen_clear_separate_ages(self):
        peer = self.peer(patrol_checks={"房A": {"claimed_at": NOW - 200,
                                                "seen_clear_at": NOW - 119}})
        self.assertTrue(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        peer = self.peer(patrol_checks={"房A": {"claimed_at": NOW - 119,
                                                "seen_clear_at": NOW - 200}})
        self.assertTrue(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        peer = self.peer(patrol_checks={"房A": {"claimed_at": NOW - 121,
                                                "seen_clear_at": NOW - 121}})
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))

    def test_deferred_and_expired_do_not_block(self):
        peer = self.peer(patrol_checks={"房A": {"deferred_at": NOW - 10}})
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        peer = self.peer(patrol_checks={"房A": {"claimed_at": NOW - 100,
                                                "deferred_at": NOW - 10}})
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))
        peer = self.peer(patrol_checks={"房A": {"claimed_at": NOW - 10,
                                                "expired": True}})
        self.assertFalse(coord.peer_recently_checked(RK, "房A", peer, NOW, within=300))

    def test_scan_claim_120_and_shared_claim(self):
        ok, detail = coord.try_scan_claim("huawei", RK, "房A", 300, now=NOW)
        self.assertTrue(ok)
        self.assertEqual(detail["within_used"], 120)
        st = coord.read_state()
        self.assertEqual(st["scan_claims"]["房A"]["expires"], NOW + 120)
        self.assertEqual(st["huawei"]["patrol_checks"]["房A"]["claimed_at"], NOW)
        # 对方121秒后可认领同房(120去重过期)
        ok2, detail2 = coord.try_scan_claim("xiaomi", RK, "房A", 300, now=NOW + 121)
        self.assertTrue(ok2, detail2)

    def test_peer_claim_blocks_scan_within_120(self):
        coord.publish("xiaomi", [], None, {}, None,
                      patrol_checks={"房A": {"claimed_at": NOW - 100}}, now=NOW)
        ok, detail = coord.try_scan_claim("huawei", RK, "房A", 300, now=NOW)
        self.assertFalse(ok)
        self.assertEqual(detail["within_used"], 120)
        ok2, _ = coord.try_scan_claim("huawei", RK, "房A", 300, now=NOW + 21)
        self.assertTrue(ok2)

    def test_mark_seen_deferred_expire_and_peer_state(self):
        self.assertTrue(coord.mark_patrol_claimed("huawei", RK, "房A", now=NOW))
        self.assertTrue(coord.mark_patrol_seen_clear(
            "huawei", RK, "房A", result="queued", now=NOW + 30))
        peer = coord.read_state()["huawei"]
        st = coord.peer_patrol_state(RK, "房A", peer, NOW + 40)
        self.assertEqual(st["kind"], "seen_clear")
        self.assertEqual(st["claimed_at"], NOW)
        self.assertEqual(st["seen_clear_at"], NOW + 30)
        self.assertEqual(st["result"], "queued")
        coord.mark_patrol_deferred("huawei", RK, "房B", result="cooldown", now=NOW)
        peer = coord.read_state()["huawei"]
        self.assertEqual(coord.peer_patrol_state(RK, "房B", peer, NOW)["kind"],
                         "deferred")
        coord.expire_patrol_claim("huawei", RK, "房A", now=NOW + 50)
        peer = coord.read_state()["huawei"]
        # 看清后失效标记不改已看结论(kind仍seen_clear, 看清时间最晚有效)
        self.assertEqual(coord.peer_patrol_state(RK, "房A", peer, NOW + 60)["kind"],
                         "seen_clear")

    def test_publish_merges_patrol_checks_recent_is_claim_not_seen(self):
        coord.publish("huawei", [], None, {"房A": NOW}, None, now=NOW)
        rec = coord.read_state()["huawei"]["patrol_checks"]["房A"]
        self.assertEqual(rec["claimed_at"], NOW)
        self.assertNotIn("seen_clear_at", rec)
        coord.mark_patrol_seen_clear("huawei", RK, "房A", result="nobag", now=NOW + 10)
        # 后续普通publish不冲掉看清记录
        coord.publish("huawei", [], None, {}, None, now=NOW + 20)
        rec = coord.read_state()["huawei"]["patrol_checks"]["房A"]
        self.assertEqual(rec["seen_clear_at"], NOW + 10)
        self.assertEqual(rec["result"], "nobag")

    def test_mark_functions_off_no_write(self):
        self.enabled = set()
        self.assertFalse(coord.mark_patrol_seen_clear("huawei", RK, "房A", now=NOW))
        self.assertEqual(coord.read_state(), {})


class TestFollowedKnownBatch4(CoordBase):
    def test_off_old_behavior(self):
        self.assertFalse(coord.followed_known(RK, "刘媛媛", []))
        self.assertTrue(coord.followed_known(RK, "刘媛媛海参", ["刘媛媛"]))
        self.assertTrue(coord.core_match("刘媛媛海参", "刘媛媛"))

    def test_on_three_state_exact(self):
        self.enabled = {4}
        self.assertIsNone(coord.followed_known(RK, "刘媛媛", []))
        self.assertIsNone(coord.followed_known(RK, "刘媛媛", None))
        self.assertTrue(coord.followed_known(RK, "刘媛媛", ["刘媛媛"]))
        self.assertFalse(coord.followed_known(RK, "刘媛媛海参", ["刘媛媛"]))
        self.assertFalse(coord.followed_known(RK, "国岳同款店", ["国岳"]))
        self.assertFalse(coord.followed_known(RK, "刘媛媛", ["刘媛媛海参"]))
        # 用户确认精确别名全称仍认
        self.assertTrue(coord.followed_known(RK, "陈伯全能王", ["陈伯"]))

    def test_on_core_and_same_room_exact(self):
        self.enabled = {4}
        self.assertTrue(coord.core_match("刘媛媛", "刘媛媛"))
        self.assertFalse(coord.core_match("刘媛媛海参", "刘媛媛"))
        self.assertFalse(coord.same_room_strict("国岳同款店", "国岳"))
        self.assertTrue(coord.same_room_strict("陈伯全能王", "陈伯"))


class TestScheduleSharedBatch5(CoordBase):
    def setUp(self):
        super().setUp()
        self.enabled = {4, 5}  # 5批eligible三态依赖4批

    def test_shadow_eligible_peer_claimed(self):
        peer = self.peer(
            queue=[{"room": "房A", "prize": "iPhone", "draw": NOW + 300},
                   {"room": "房B", "prize": "红米", "draw": NOW + 200}],
            claims=[{"room": "房A", "draw": NOW + 300, "protected": False}])
        out = coord.shadow_peer_queue(peer, NOW, followed_rooms=["房A"], room_key=RK)
        by_room = {q["room"]: q for q in out}
        self.assertTrue(by_room["房A"]["eligible"])
        self.assertTrue(by_room["房A"]["peer_claimed"])
        self.assertFalse(by_room["房B"]["eligible"])
        self.assertFalse(by_room["房B"]["peer_claimed"])
        # 不传名单: eligible未知None不当未关注
        out2 = coord.shadow_peer_queue(peer, NOW)
        self.assertIsNone(out2[0]["eligible"])

    def test_publish_queue_annotated(self):
        coord.publish("xiaomi", [], None, {}, None, now=NOW)
        st = coord.read_state()
        st["xiaomi"]["claims"] = [{"room": "房A", "draw": NOW + 300}]
        with open(coord.STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(st, f)
        coord.publish("huawei",
                      [{"room": "房A", "prize": "iPhone", "draw": NOW + 300}],
                      None, {}, None, now=NOW)
        q = coord.read_state()["huawei"]["queue"][0]
        self.assertTrue(q["peer_claimed"])
        self.assertIsNone(q["eligible"])

    def test_pick_user_priority(self):
        qs = [{"room": "房A", "prize": "iPhone", "draw": NOW + 100},
              {"room": "房B", "prize": "红米", "draw": NOW + 200,
               "shared_from": "user"}]
        picked = coord.pick_divided(RK, qs, self.peer(), NOW, lead=300)
        self.assertEqual(picked["room"], "房B")

    def test_pick_collision_tier_and_no_collision_earliest(self):
        qs = [{"room": "房A", "prize": "MacBook", "draw": NOW + 100},
              {"room": "房B", "prize": "iPhone", "draw": NOW + 200}]
        picked = coord.pick_divided(RK, qs, self.peer(), NOW, lead=300)
        self.assertEqual(picked["room"], "房B")  # 差100<180只能选一按档序
        qs = [{"room": "房A", "prize": "MacBook", "draw": NOW + 50},
              {"room": "房B", "prize": "iPhone", "draw": NOW + 250}]
        picked = coord.pick_divided(RK, qs, self.peer(), NOW, lead=300)
        self.assertEqual(picked["room"], "房A")  # 差200够两轮先早开奖

    def test_claimed_top_still_blocks_low(self):
        qs = [{"room": "房A", "prize": "iPhone", "draw": NOW + 200},
              {"room": "房B", "prize": "红米", "draw": NOW + 100}]
        peer = self.peer(claims=[{"room": "房A", "draw": NOW + 200,
                                  "protected": False}])
        # 对方已认领顶级轮仍挡红米出发, 顶级轮本身让对方 -> 无可出发轮
        self.assertIsNone(coord.pick_divided(RK, qs, peer, NOW, lead=300))
        # 关: 认领解除阻挡, 红米出发(旧行为)
        self.enabled = set()
        picked = coord.pick_divided(RK, qs, peer, NOW, lead=300)
        self.assertEqual(picked["room"], "房B")

    def test_ineligible_top_does_not_block_unknown_blocks(self):
        peer = self.peer(claims=[{"room": "房A", "draw": NOW + 200,
                                  "protected": False}])
        qs = [{"room": "房A", "prize": "iPhone", "draw": NOW + 200,
               "eligible": False},
              {"room": "房B", "prize": "红米", "draw": NOW + 100}]
        picked = coord.pick_divided(RK, qs, peer, NOW, lead=300)
        self.assertEqual(picked["room"], "房B")
        qs[0]["eligible"] = None
        self.assertIsNone(coord.pick_divided(RK, qs, peer, NOW, lead=300))


if __name__ == "__main__":
    unittest.main()
