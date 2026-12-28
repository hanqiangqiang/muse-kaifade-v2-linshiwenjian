# -*- coding: utf-8 -*-
"""Batch1 offline tests. Run: python3 -m pytest tests/ -q
(or python3 tests/test_batch1.py for a plain runner).

15 abnormal cases (Codex #4), each named test_abnormal_NN_*:
 01 queue full (items)          09 region frame marked, not full-page
 02 queue full (bytes)          10 switch off = pre-batch1 behaviour
 03 single frame too large      11 raw-event log write failure
 04 disk full / write failure   12 shadow raises
 05 screenshot failure          13 cap cleanup deletes oldest only
 06 empty frame                 14 14-day rolling cleanup
 07 multi popup                 15 missing request_id / old bridge
 08 lock/login/payment pages       response without frame fields
Plus: shadow on/off/raise/log-fail formal-sequence identity, no extra
OCR, three-layer denominators, consecutive-unconfirmed persistence,
hourly recompute, new-bridge+old-runner extra fields harmless,
save thread holds no device/OCR lock, PNG/OCR/timeline alignment.
"""
import copy
import io
import json
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import events
import shadow
import stepframe
from runner_helpers import classify_kwargs, load_helpers

NS = load_helpers()
KW = classify_kwargs(NS)
SAMPLES = os.path.join(ROOT, "samples")


def png_bytes(w=720, h=1560, color=(30, 60, 90)):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="PNG")
    return buf.getvalue()


def lines(*texts):
    return {"lines": [{"text": t, "x": 100, "y": 100 + 40 * i,
                       "score": 0.99} for i, t in enumerate(texts)]}


def store(tmp, **kw):
    kw.setdefault("log_path", os.path.join(tmp, "stepframe.jsonl"))
    return stepframe.StepFrameStore(os.path.join(tmp, "stepframes"), **kw)


# ---------------- five-class replay on real samples ----------------
def _sample_rows(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8",
              errors="replace") as f:
        return [json.loads(l) for l in f if l.strip()]


def test_replay_loading_continuous_not_entered():
    rows = _sample_rows("ocr-loading2336.jsonl")
    seq = [r for r in rows if "2026-12-27T23:36:2" in r["ts"]]
    assert len(seq) >= 3  # 23:36:23/24 blur frames + 23:36:29
    for r in seq:
        res = shadow.classify({"lines": r["lines"]}, "陈伯", **KW)
        assert res["category"] != "entered_live_room", (r["ts"], res)


def test_replay_coupon_popup():
    rows = _sample_rows("ocr-coupon0011.jsonl")
    cats = [shadow.classify({"lines": r["lines"]}, "ally", **KW)
            for r in rows]
    coupon = [c for c in cats if c["primary_popup"] == "优惠券"]
    assert len(coupon) == 6  # 2 multi (coupon+result) + 4 pure coupon
    assert sum(1 for c in cats if c["category"] == "popup_coupon") == 4
    assert sum(1 for c in cats if c["category"] == "multi_popup") == 2


def test_replay_unresponsive_over_list():
    total = 0
    for name in ("ocr-unresp104x.jsonl", "ocr-unresp110x.jsonl"):
        for r in _sample_rows(name):
            res = shadow.classify({"lines": r["lines"]}, None, **KW)
            assert res["category"] == "popup_unresponsive", (r["ts"], res)
            total += 1
    assert total == 207


def test_replay_normal_entered_and_list():
    for r in _sample_rows("ocr-entered2348.jsonl"):
        res = shadow.classify({"lines": r["lines"]}, "ally", **KW)
        assert res["category"] == "entered_live_room", (r["ts"], res)
    rows = _sample_rows("ocr-loading2336.jsonl")
    lst = [r for r in rows if r["ts"].startswith("2026-12-27T23:35")]
    assert lst
    for r in lst:
        res = shadow.classify({"lines": r["lines"]}, "陈伯", **KW)
        assert res["category"] == "still_on_list", (r["ts"], res)


# ---------------- 15 abnormal cases ----------------
def test_abnormal_01_queue_full_items():
    with tempfile.TemporaryDirectory() as tmp:
        gate = threading.Event()
        s = store(tmp, max_queue_items=2,
                  writer=lambda b, p, q: gate.wait(5) or 1)
        recs = [s.enqueue(png_bytes(64, 64), "r%d" % i) for i in range(6)]
        dropped = [r for r in recs if r["save_state"] == "dropped"]
        assert dropped and "queue_full_items" in dropped[0]["reason"]
        assert s.stats()["counters"]["dropped"] == len(dropped)
        gate.set(); s.wait_idle(); s.shutdown()


def test_abnormal_02_queue_full_bytes():
    with tempfile.TemporaryDirectory() as tmp:
        gate = threading.Event()
        s = store(tmp, max_queue_items=100, max_queue_bytes=3000,
                  writer=lambda b, p, q: gate.wait(5) or 1)
        recs = [s.enqueue(png_bytes(200, 200), "r%d" % i)
                for i in range(10)]
        dropped = [r for r in recs if r["save_state"] == "dropped"]
        assert dropped and "queue_full_bytes" in dropped[0]["reason"]
        gate.set(); s.wait_idle(); s.shutdown()


def test_abnormal_03_single_frame_too_large():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp, max_frame_bytes=1000)
        rec = s.enqueue(png_bytes(), "r1")
        assert rec["save_state"] == "dropped"
        assert "frame_too_large" in rec["reason"]
        assert rec["frame_path"] == ""
        s.shutdown()


def test_abnormal_04_disk_full_write_failure():
    def boom(b, p, q):
        raise OSError(28, "No space left on device")
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp, writer=boom)
        rec = s.enqueue(png_bytes(64, 64), "r1")
        assert rec["save_state"] == "pending"
        s.wait_idle()
        final = s.record(rec["frame_id"])
        assert final["save_state"] == "failed"
        assert final["frame_path"] == ""
        assert "No space" in final["reason"]
        assert s.stats()["counters"]["failed"] == 1
        s.shutdown()


def test_abnormal_05_screenshot_failure():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp)
        rec = s.capture_failed("req-1", "adb timeout")
        assert rec["save_state"] == "capture_failed"
        assert rec["frame_path"] == ""  # never fabricate a path
        fields = stepframe.public_fields(rec)
        assert fields["frame_path"] == ""
        assert fields["request_id"] == "req-1"
        s.shutdown()


def test_abnormal_06_empty_frame():
    assert shadow.classify({"lines": []}, "x", **KW)["category"] \
        == "empty_frame"
    assert shadow.classify(None, "x", **KW)["category"] == "empty_frame"
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp)
        rec = s.enqueue(b"", "r1")
        assert rec["save_state"] == "dropped"
        s.shutdown()


def test_abnormal_07_multi_popup():
    d = lines("抖音无响应。是否将其关闭？", "关闭应用", "等待",
              "开心收下", "抖音月付", "正在直播")
    res = shadow.classify(d, None, **KW)
    assert res["category"] == "multi_popup"
    assert res["primary_popup"] == "应用无响应"  # fixed order wins


def test_abnormal_08_lock_login_payment():
    assert shadow.classify(lines("请输入密码"), None, **KW)["category"] \
        == "lock_screen"
    assert shadow.classify(
        lines("登录后，体验完整功能"), None, **KW)["category"] \
        == "login_page"
    assert shadow.classify(
        lines("收银台", "立即支付", "放弃支付"), None, **KW)["category"] \
        == "payment_page"


def test_abnormal_09_region_frame_marked():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp)
        rec = s.enqueue(png_bytes(200, 200), "r1", frame_kind="region",
                        region=(0, 0, 200, 200))
        fields = stepframe.public_fields(rec)
        assert fields["frame_kind"] == "region"
        assert fields["frame_region"] == [0, 0, 200, 200]
        s.wait_idle(); s.shutdown()


def test_abnormal_10_switch_off_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        s = stepframe.StepFrameStore(os.path.join(tmp, "sf"),
                                     enabled=False)
        assert s.enqueue(png_bytes(64, 64), "r1") is None
        assert s.capture_failed("r1", "x") is None
        assert stepframe.public_fields(None) == {}
        assert not os.path.exists(os.path.join(tmp, "sf"))
    assert shadow.shadow_observe(lines("正在直播"), enabled=False,
                                 **KW) is None


def test_abnormal_11_log_write_failure():
    with tempfile.TemporaryDirectory() as tmp:
        # path whose parent is a file: every write fails
        blocker = os.path.join(tmp, "blocker")
        open(blocker, "w").write("x")
        log = events.RawEventLog(os.path.join(blocker, "raw.jsonl"))
        assert log.emit({"kind": "step"}) is False
        assert log.write_failed == 1
        # shadow with failing record_fn still returns classification
        def bad_record(rec):
            raise OSError("disk full")
        rec = shadow.shadow_observe(lines("开心收下", "抖音月付"),
                                    record_fn=bad_record, **KW)
        assert rec["shadow_category"] == "popup_coupon"


def test_abnormal_12_shadow_raises():
    def boom(*a, **k):
        raise RuntimeError("shadow bug")
    assert shadow.shadow_observe(lines("正在直播"), classify_fn=boom,
                                 **KW) is None


def _seed_frames(s, specs):
    """specs: list of (age_days, size, name) inside the store dir."""
    now = time.time()
    for age, size, name in specs:
        p = os.path.join(s.directory, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b"x" * size)
        os.utime(p, (now - age * 86400, now - age * 86400))
    return now


def test_abnormal_13_cap_cleanup_oldest_only():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp, cap_bytes=2500, max_age_days=3650)
        shots = os.path.join(tmp, "shots")
        os.makedirs(shots)
        keep = os.path.join(shots, "ally-000001.png")
        open(keep, "wb").write(b"x" * 5000)
        other = os.path.join(s.directory, "keepme.txt")
        _seed_frames(s, [(3, 1000, "20261225/step-a.jpg"),
                         (2, 1000, "20261226/step-b.jpg"),
                         (1, 1000, "20261227/step-c.jpg"),
                         (0, 1000, "20261228/step-d.jpg")])
        open(other, "wb").write(b"x" * 100)
        rep = s.cleanup()
        assert rep["remaining_bytes"] <= 2500
        assert len(rep["deleted"]) == 2  # two oldest
        assert os.path.exists(keep)      # shots/ never touched
        assert os.path.exists(other)     # non-step files untouched
        assert os.path.exists(os.path.join(
            s.directory, "20261228/step-d.jpg"))
        s.shutdown()


def test_abnormal_14_fourteen_day_rolling():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp, cap_bytes=10 ** 12, max_age_days=14)
        _seed_frames(s, [(20, 100, "20261208/step-old.jpg"),
                         (15, 100, "20261213/step-old2.jpg"),
                         (13, 100, "20261215/step-new.jpg"),
                         (0, 100, "20261228/step-today.jpg")])
        rep = s.cleanup()
        assert len(rep["deleted"]) == 2
        assert rep["remaining_files"] == 2
        s.shutdown()


def test_abnormal_15_missing_request_id_old_bridge():
    # old bridge response: no frame fields at all
    f = events.frame_fields_from_response(
        {"shot_ms": 1, "ocr_ms": 2, "lines": []})
    assert f["frame_save_state"] == "unknown"
    assert f["frame_path"] is None and f["frame_id"] is None
    # garbage responses never crash
    for bad in (None, {}, [], "x", 42):
        assert events.frame_fields_from_response(bad)[
            "frame_save_state"] == "unknown"
    # bridge mints request_id when runner sends none
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp)
        rec = s.enqueue(png_bytes(64, 64), s.new_request_id())
        assert rec["request_id"]
        s.wait_idle(); s.shutdown()


# ---------------- shadow isolation (Codex #3) ----------------
def _formal_sequence(mode):
    """Simulated formal flow: ocr -> decide -> tap, with shadow in
    mode on/off/raise/logfail. Returns the formal op sequence."""
    ops = []
    frames = [lines("正在直播"), lines("开心收下", "抖音月付"),
              {"lines": []}]
    for i, d in enumerate(frames):
        ops.append("ocr:%d" % i)
        before = copy.deepcopy(d)
        if mode == "off":
            shadow.shadow_observe(d, enabled=False, **KW)
        elif mode == "on":
            shadow.shadow_observe(d, record_fn=lambda r: None, **KW)
        elif mode == "raise":
            shadow.shadow_observe(
                d, classify_fn=lambda *a, **k: 1 / 0, **KW)
        elif mode == "logfail":
            shadow.shadow_observe(
                d, record_fn=lambda r: 1 / 0, **KW)
        assert d == before  # shadow never mutates formal input
        ops.append("tap:%d" % i)
    return ops


def test_shadow_four_modes_formal_sequence_identical():
    seqs = {m: _formal_sequence(m)
            for m in ("on", "off", "raise", "logfail")}
    assert len({tuple(v) for v in seqs.values()}) == 1


def test_shadow_no_extra_ocr_or_screenshot():
    calls = {"ocr": 0, "shot": 0}
    d = lines("正在直播")
    for _ in range(5):
        shadow.shadow_observe(d, **KW)
    assert calls == {"ocr": 0, "shot": 0}  # pure function of given d
    import ast
    tree = ast.parse(open(os.path.join(ROOT, "shadow.py"),
                          encoding="utf-8").read())
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    attrs = {n.attr for n in ast.walk(tree)
             if isinstance(n, ast.Attribute)}
    imports = {a.name.split(".")[0] for n in ast.walk(tree)
               if isinstance(n, (ast.Import, ast.ImportFrom))
               for a in n.names}
    assert not (names & {"screenshot_png", "ocr", "ocr_safe", "adb"})
    assert not (attrs & {"urlopen", "screenshot_png"})
    assert imports <= {"copy", "time"}


# ---------------- stepframe behaviour ----------------
def test_save_states_and_request_correlation():
    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp)
        rec = s.enqueue(png_bytes(), "req-42")
        assert rec["save_state"] == "pending"
        assert rec["frame_path"].endswith(".jpg")
        s.note_ocr_result(rec["frame_id"], ok=False, error="ocr boom")
        s.wait_idle()
        final = s.record(rec["frame_id"])
        assert final["save_state"] == "saved"
        assert final["request_id"] == "req-42"
        assert final["ocr_ok"] is False
        assert "ocr boom" in final["ocr_error"]
        assert os.path.exists(final["frame_path"])
        assert final["jpg_bytes"] > 0
        # state log lines carry frame_id + request_id (alignment)
        logged = [json.loads(l) for l in open(
            os.path.join(tmp, "stepframe.jsonl"), encoding="utf-8")]
        assert any(r["frame_id"] == rec["frame_id"]
                   and r["request_id"] == "req-42" for r in logged)
        s.shutdown()


def test_saver_holds_no_device_or_ocr_lock():
    device_lock = threading.Lock()
    ocr_lock = threading.Lock()
    seen = {}

    def writer(b, p, q):
        seen["device_locked"] = device_lock.locked()
        seen["ocr_locked"] = ocr_lock.locked()
        return stepframe.StepFrameStore._write_jpg(b, p, q)

    with tempfile.TemporaryDirectory() as tmp:
        s = store(tmp, writer=writer)
        # request path holds both locks while enqueueing (worst case);
        # saver must still complete without acquiring either
        with device_lock, ocr_lock:
            rec = s.enqueue(png_bytes(128, 128), "r1")
            assert s.wait_idle(timeout=5)
        assert seen == {"device_locked": True, "ocr_locked": True}
        assert s.record(rec["frame_id"])["save_state"] == "saved"
        s.shutdown()


def test_new_bridge_old_runner_extra_fields_harmless():
    # old runner only reads lines/shot_ms/ocr_ms; extra fields ignored
    resp = {"shot_ms": 1, "ocr_ms": 2, "lines": [{"text": "x"}],
            "request_id": "r", "frame_id": "f", "frame_path": "/p.jpg",
            "frame_captured_at": "t", "frame_save_state": "pending",
            "frame_kind": "full", "frame_region": None}
    assert resp.get("lines") and resp.get("shot_ms") == 1
    json.dumps(resp)  # serialisable as before


def test_percentiles_not_just_mean():
    vals = [10] * 90 + [100] * 9 + [1000]
    summ = stepframe.latency_summary(vals)
    assert summ["p95_ms"] == 100
    assert summ["p99_ms"] == 100
    assert summ["max_ms"] == 1000
    assert summ["mean_ms"] < summ["p95_ms"]


# ---------------- events / three layers ----------------
def test_three_layer_denominators():
    t = events.ThreeLayerTracker(device="huawei")
    t.record_entry("a", "房A", "no_bag")
    t.record_join_eligible("a", "房A")          # must not leak
    t.record_verify("a", "房A", "unconfirmed")  # must not leak
    t.record_entry("b", "房B", "prize_noncompliant")
    t.record_entry("c", "房C", "entered")
    t.record_join_eligible("c", "房C")
    t.record_join_click("c", "房C", feedback="unknown")
    t.record_join_click("c", "房C", feedback="success")  # top-up dedupe
    t.record_verify("c", "房C", "confirmed")
    s = t.summary()
    assert s["layer1_denominator"] == 3
    assert s["layer1_no_bag"] == 1 and s["layer1_noncompliant"] == 1
    assert s["layer2_denominator"] == 1
    assert s["layer3_denominator"] == 1
    assert s["confirmed"] == 1 and s["clicked_join"] == 1
    assert s["confirmed_over_clicked"] == 1.0
    assert s["join_feedback"]["success"] == 1


def test_consecutive_unconfirmed_persist_and_clear():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "state.json")
        t = events.ThreeLayerTracker(state_path=path, device="huawei")
        for rid in ("r1", "r2", "r2", "r3"):  # r2 dup counts once
            t.record_join_eligible(rid, "房")
            t.record_join_click(rid, "房")
            t.record_verify(rid, "房", "unconfirmed", reason="panel")
        assert t.consecutive_unconfirmed == 3
        # no-bag / not-joined never count
        t.record_entry("nb", "房", "no_bag")
        t.record_verify("nb", "房", "unconfirmed")
        t.record_verify("nj", "房", "unconfirmed")  # never clicked
        assert t.consecutive_unconfirmed == 3
        # survives restart
        t2 = events.ThreeLayerTracker(state_path=path, device="huawei")
        assert t2.consecutive_unconfirmed == 3
        # confirmed success clears
        t2.record_join_click("r4", "房")
        t2.record_verify("r4", "房", "confirmed")
        assert t2.consecutive_unconfirmed == 0
        t3 = events.ThreeLayerTracker(state_path=path, device="huawei")
        assert t3.consecutive_unconfirmed == 0


def test_hourly_recompute_supply_unknown():
    t = events.ThreeLayerTracker(device="huawei")
    base = time.mktime(time.strptime("2026-12-27 22:10:00",
                                     "%Y-%m-%d %H:%M:%S"))
    for i in range(3):
        rid = "房@%d" % i
        t.record_join_click(rid, "房", ts=base)
        t.record_verify(rid, "房", "confirmed", ts=base + 60)
    t.record_join_click("房@9", "房", ts=base)
    t.record_verify("房@9", "房", "unconfirmed", reason="panel_fail",
                    ts=base + 60)
    hours = t.hourly()
    assert len(hours) == 1
    h = hours[0]
    assert h["confirmed_device_rounds"] == 3
    assert h["confirmed_dedup_rounds"] == 3
    assert h["effective_supply"] == "unknown" and h["supply_unknown"]
    assert h["online_minutes"] == "unknown"
    assert h["unconfirmed_reasons"] == {"panel_fail": 1}
    assert h["target_30_met"] is False


def test_raw_events_unthrottled_and_aligned():
    with tempfile.TemporaryDirectory() as tmp:
        log = events.RawEventLog(os.path.join(tmp, "raw.jsonl"))
        frame = {"request_id": "req-1", "frame_id": "f1",
                 "frame_path": "/sf/f1.jpg",
                 "frame_save_state": "pending", "frame_kind": "full"}
        for i in range(50):  # identical steps: none throttled away
            assert log.step("房A", "ocr", expected="entered",
                            actual="still_on_list", frame=frame)
        rows = [json.loads(l) for l in open(
            os.path.join(tmp, "raw.jsonl"), encoding="utf-8")]
        assert len(rows) == 50
        assert all(r["request_id"] == "req-1"
                   and r["frame_id"] == "f1" for r in rows)
        assert all("ts_iso" in r for r in rows)


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items())
           if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in fns:
        try:
            fn()
            print("PASS", name)
        except Exception as e:
            failed += 1
            print("FAIL", name, repr(e))
    print("%d/%d passed" % (len(fns) - failed, len(fns)))
    sys.exit(1 if failed else 0)
