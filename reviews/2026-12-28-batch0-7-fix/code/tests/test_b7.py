# -*- coding: utf-8 -*-
"""第7批离线用例: 规格7.1/7.2/7.3证明栏逐条变测试。运行: python3 tests/test_b7.py"""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from brushboard import (  # noqa: E402
    BrushState, decide_brush, period_mode, afternoon_slot, stagger_offset_s,
    merge_rounds, summarize, three_number_sets, apply_manual_overrides,
    protect_overrides_on_sync, overrides_digest, BoardCache, today_rows,
    next_rounds, staleness, shot_label, confirm_rate,
    format_phone_log_fields, append_phone_log_fields,
    parse_foreground_pkg, parse_df_free_kb,
)


def dt(h, m=0, s=0):
    return datetime(2026, 12, 28, h, m, s)


class Test71Brush(unittest.TestCase):
    def test_night_boundaries_no_brush(self):
        st = BrushState("huawei")
        st.add_golden_drawing_time(3600, dt(1, 0).timestamp())
        for h, m in ((1, 30), (2, 0), (2, 30), (1, 37), (2, 59)):
            d = decide_brush(dt(h, m), st, dt(h, m).timestamp())
            self.assertEqual(d["action"], "none", f"{h}:{m:02d}")
            self.assertFalse(d["start_lottery"])
        self.assertEqual(period_mode(dt(3, 0)), "organize")
        self.assertEqual(decide_brush(dt(3, 0), st,
                                      dt(3, 0).timestamp())["action"], "none")

    def test_afternoon_start_fill_remaining_stop_2000(self):
        st = BrushState("huawei")
        d = decide_brush(dt(15, 0), st, dt(15, 0).timestamp())
        self.assertEqual((d["action"], d["count"]), ("brush_afternoon", 3))
        st.record_afternoon_done(dt(15, 0), 2)  # 已刷2只补1
        d = decide_brush(dt(15, 10), st, dt(15, 10).timestamp())
        self.assertEqual(d["count"], 1)
        st.record_afternoon_done(dt(15, 10), 1)
        self.assertEqual(decide_brush(dt(15, 20), st,
                                      dt(15, 20).timestamp())["action"],
                         "none")
        # 下一半小时按新时段算
        self.assertEqual(decide_brush(dt(15, 30), st,
                                      dt(15, 30).timestamp())["count"], 3)
        # 19:30槽未刷满, 20:00停不补
        st2 = BrushState("huawei")
        st2.record_afternoon_done(dt(19, 30), 1)
        self.assertEqual(afternoon_slot(dt(20, 0)), None)
        self.assertNotEqual(decide_brush(dt(20, 0), st2,
                                         dt(20, 0).timestamp())["action"],
                            "brush_afternoon")

    def test_afternoon_restart_and_failure_only_remaining(self):
        st = BrushState("huawei")
        st.record_afternoon_done(dt(16, 0), 1)
        st.record_afternoon_failure(dt(16, 5))  # 失败不抹已刷
        st2 = BrushState.from_json(st.to_json())  # 重启已刷1只补2
        self.assertEqual(decide_brush(dt(16, 10), st2,
                                      dt(16, 10).timestamp())["count"], 2)
        # 小米下午不刷
        xm = BrushState("xiaomi")
        self.assertEqual(decide_brush(dt(16, 0), xm,
                                      dt(16, 0).timestamp())["action"], "none")

    def test_golden_hour_guard_defer_restart_stagger(self):
        st = BrushState("huawei")
        st.add_golden_drawing_time(3599, dt(10, 0).timestamp())
        self.assertEqual(decide_brush(dt(10, 0), st,
                                      dt(10, 0).timestamp())["action"], "none")
        st.add_golden_drawing_time(1, dt(10, 0).timestamp())  # 满1小时挣1个
        d = decide_brush(dt(10, 1), st, dt(10, 1).timestamp(), guarding=True)
        self.assertEqual(d["action"], "defer_guard")  # 守房不打断
        st2 = BrushState.from_json(st.to_json())      # 计时跨重启落盘
        d = decide_brush(dt(10, 5), st2, dt(10, 5).timestamp(), guarding=False)
        self.assertEqual((d["action"], d["count"]), ("brush_golden", 1))
        self.assertIn("不点赞", d["constraints"])
        # 双台错开: 小米比华为晚10分钟到期
        self.assertEqual(stagger_offset_s("xiaomi") - stagger_offset_s("huawei"),
                         600)
        xm = BrushState("xiaomi")
        xm.add_golden_drawing_time(3600, dt(10, 0).timestamp())
        self.assertEqual(decide_brush(dt(10, 5), xm,
                                      dt(10, 5).timestamp())["action"], "none")
        self.assertEqual(decide_brush(dt(10, 11), xm,
                                      dt(10, 11).timestamp())["action"],
                         "brush_golden")


def rec(device, room, draw, kind, prize="iPhone17", **kw):
    return {"device": device, "room": room, "draw_at": draw,
            "kind": kind, "prize": prize, **kw}


class Test72Board(unittest.TestCase):
    def test_1226_style_merge_confirm_guard_separate(self):
        """12-26口径构造复算: 确认与守房分别保留, 守房不自动算确认;
        单独确认轮(确认后电源失效无守房记录)不丢。"""
        records = []
        # 华为式: 3轮确认+守房同键合并; 1轮只有守房(未确认); 1轮奖品未识别
        for i in range(3):
            records += [rec("huawei", f"房{i}", f"10:0{i}:00", "confirmed"),
                        rec("huawei", f"房{i}", f"10:0{i}:00", "guard")]
        records.append(rec("huawei", "房3", "10:03:00", "guard"))
        records += [rec("huawei", "房4", "10:04:00", "confirmed", prize=""),
                    rec("huawei", "房4", "10:04:00", "guard", prize="")]
        # 小米式: 陈三废姐弟单独确认(14:49:05确认/14:50:36预计开奖后失效)
        records.append(rec("xiaomi", "陈三废姐弟", "14:50:36", "confirmed"))
        records += [rec("xiaomi", "房A", "11:00:00", "confirmed"),
                    rec("xiaomi", "房A", "11:00:00", "guard")]
        rounds = merge_rounds(records)
        hw = summarize([r for r in rounds if r["device"] == "huawei"])
        xm = summarize([r for r in rounds if r["device"] == "xiaomi"])
        self.assertEqual((hw["rounds"], hw["confirmed"], hw["guard"]),
                         (5, 4, 5))   # 守房5不自动算确认5
        self.assertEqual(hw["unknown_prize"], 1)  # 未知奖品单列不扔
        self.assertEqual((xm["rounds"], xm["confirmed"], xm["guard"]),
                         (2, 2, 1))   # 单独确认轮保留, 合并键多于守房
        solo = [r for r in rounds if r["room"] == "陈三废姐弟"][0]
        self.assertTrue(solo["program_confirmed"])
        self.assertFalse(solo["guard"])

    def test_dedup_and_three_sets_same_source(self):
        records = [rec("huawei", "甲", "10:00:00", "joined"),
                   rec("huawei", "甲", "10:00:00", "confirmed"),
                   rec("huawei", "甲", "10:00:00", "guard"),
                   rec("huawei", "甲", "10:00:00", "draw", won=True),
                   rec("xiaomi", "乙", "10:05:00", "guard", prize="iPad"),
                   rec("xiaomi", "丙", "10:10:00", "excluded", prize="电瓶车")]
        rounds = merge_rounds(records)
        self.assertEqual(len(rounds), 3)  # 同轮四条原始记录合并去重为1
        sets = three_number_sets(rounds)
        t = sets["total"]
        self.assertEqual((t["joined"], t["confirmed"], t["won"],
                          t["excluded"]), (1, 1, 1, 1))  # 守房不推定参加
        self.assertTrue(sets["reconciled"])  # 三套同源对账

    def test_manual_label_separate_from_program_confirm(self):
        rounds = merge_rounds([rec("huawei", "甲", "10:00:00", "guard"),
                               rec("huawei", "乙", "10:05:00", "confirmed"),
                               rec("huawei", "乙", "10:05:00", "guard")])
        rate_before = confirm_rate(rounds)
        apply_manual_overrides(rounds, {("huawei", "甲", "10:00:00"): "lost"})
        jia = [r for r in rounds if r["room"] == "甲"][0]
        self.assertEqual(jia["manual_label"], "lost")
        self.assertFalse(jia["program_confirmed"])  # 人工lost不置确认
        self.assertEqual(confirm_rate(rounds), rate_before)
        self.assertEqual(summarize(rounds)["manual_lost"], 1)

    def test_overrides_protect_and_cache_invalidate(self):
        local = [{"device": "huawei", "room": f"房{i}",
                  "draw_at": "10:00:00", "label": "lost"} for i in range(3)]
        incoming = local[:1]  # 同步来的更少, 不得覆盖本地
        merged, n, digest = protect_overrides_on_sync(local, incoming)
        self.assertEqual(n, 3)
        self.assertEqual(digest, overrides_digest(merged))
        cache = BoardCache()
        records = [rec("huawei", "甲", "10:00:00", "guard")]
        cache.put(records, local, "旧汇总")
        self.assertEqual(cache.get(records, local), "旧汇总")
        revised = local + [{"device": "huawei", "room": "新房",
                            "draw_at": "11:00:00", "label": "lost"}]
        self.assertIsNone(cache.get(records, revised))  # 修订后缓存失效

    def test_today_full_list_and_next_rounds(self):
        records = [rec("huawei", f"房{i}", f"10:{i:02d}:00", "guard")
                   for i in range(9)]
        rows = today_rows(merge_rounds(records))
        self.assertEqual(len(rows), 9)  # 全列不截前4
        nxt = next_rounds([{"room": "甲", "draw_at": 2},
                           {"room": "乙", "draw_at": 1}])
        self.assertEqual(nxt["count"], 2)
        self.assertTrue(nxt["insufficient"])  # 不足如实标不编造

    def test_staleness_red_and_shot_label(self):
        now = dt(12, 0).timestamp()
        s = staleness({"huawei": now - 181, "xiaomi": now - 60,
                       "redmi": now - 180}, now)
        self.assertEqual(s["huawei"]["color"], "red")   # >3分钟红字
        self.assertTrue(s["huawei"]["stale"])
        self.assertEqual(s["xiaomi"]["color"], "normal")
        self.assertFalse(s["redmi"]["stale"])           # 正好180不算超
        rounds = merge_rounds([rec("huawei", "甲", "10:00:00", "guard"),
                               rec("huawei", "乙", "10:05:00", "confirmed",
                                   result="未中奖")])
        self.assertIsNone(shot_label(rounds[0]))        # 未确认不放图
        lab = shot_label(rounds[1])
        self.assertEqual(lab["shot_label"], "参与成功")
        self.assertEqual(lab["draw_result"], "未中奖")  # 与开奖结果分开


class Test73PhoneLog(unittest.TestCase):
    OLD = ("2026-12-28T12:00:00 uptime_s=3600 boot_id=abc batt=80 "
           "btemp_x10=310 wlan0=192.168.31.5/24 adb5555=open "
           "ping_gateway=ok mem_avail_kb=123456 load=0.10")

    def test_append_two_fields_old_kept(self):
        line = append_phone_log_fields(
            self.OLD, "com.ss.android.ugc.aweme",
            storage_free_kb=10 * 1024 * 1024)
        self.assertTrue(line.startswith(self.OLD))  # 旧字段不丢
        self.assertIn("fg_app=com.ss.android.ugc.aweme", line)
        self.assertIn("storage_free_mb=10240", line)  # 单位写清MB

    def test_failure_writes_unknown(self):
        fields = format_phone_log_fields(None, storage_free_kb=None)
        self.assertEqual(fields, "fg_app=unknown storage_free_mb=unknown")
        fields = format_phone_log_fields("", storage_free_bytes=5 * 1024 ** 3)
        self.assertIn("fg_app=unknown", fields)
        self.assertIn("storage_free_mb=5120", fields)

    def test_parse_candidates_output(self):
        fg = parse_foreground_pkg(
            "topResumedActivity=ActivityRecord{abc u0 "
            "com.ss.android.ugc.aweme/.main.MainActivity t1}")
        self.assertEqual(fg, "com.ss.android.ugc.aweme")  # 只记包名
        self.assertIsNone(parse_foreground_pkg("无输出"))
        kb = parse_df_free_kb(
            "Filesystem 1K-blocks Used Available Use% Mounted on\n"
            "/dev/fuse 100000000 50000000 50000000 50% /sdcard")
        self.assertEqual(kb, 50000000)
        self.assertIsNone(parse_df_free_kb(""))


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    print(f"通过 {result.testsRun - len(result.failures) - len(result.errors)}"
          f"/{result.testsRun}")
    sys.exit(0 if result.wasSuccessful() else 1)
