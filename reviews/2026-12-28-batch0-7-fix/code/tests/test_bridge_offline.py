# -*- coding: utf-8 -*-
"""Offline bridge integration: local HTTP server, fake screenshot/OCR.
No phone, no adb. Run: python3 tests/test_bridge_offline.py"""
import io
import json
import os
import sys
import tempfile
import threading
import urllib.request
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bridge-huawei"))

TMP = tempfile.mkdtemp(prefix="batch1-bridge-")
os.environ["STEPFRAME_ENABLED"] = "1"
os.environ["STEPFRAME_DIR"] = os.path.join(TMP, "stepframes")
os.environ["STEPFRAME_LOG"] = os.path.join(TMP, "stepframe.jsonl")
os.environ["BRIDGE_LOG"] = os.path.join(TMP, "bridge.jsonl")
os.environ["BRIDGE_TOKEN"] = "offline-test-token"

import bridge  # noqa: E402
from PIL import Image  # noqa: E402


def fake_png():
    buf = io.BytesIO()
    Image.new("RGB", (720, 1560), (40, 80, 120)).save(buf, format="PNG")
    return buf.getvalue()


STATE = {"mode": "ok"}


def fake_screenshot():
    if STATE["mode"] == "capture_fail":
        raise bridge.AdbError("screencap failed", rc=1)
    return fake_png()


def fake_ocr(img, full_png=None):
    if STATE["mode"] == "ocr_fail":
        raise RuntimeError("ocr engine boom")
    return [{"text": "正在直播", "x": 100, "y": 80, "score": 0.99}]


bridge.screenshot_png = fake_screenshot
bridge.ocr_lines = fake_ocr

server = bridge.BridgeServer(("127.0.0.1", 0), bridge.Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()


def get(path, request_id=None):
    headers = {"X-Token": bridge.TOKEN}
    if request_id:
        headers["X-Request-Id"] = request_id
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def main():
    assert bridge.STEPFRAMES is not None and bridge.STEPFRAMES.enabled
    # 1. full frame: fields present, request_id shared, file saved
    code, body = get("/ocr", request_id="req-full-1")
    assert code == 200, body
    assert body["request_id"] == "req-full-1"
    assert body["frame_kind"] == "full"
    assert body["frame_save_state"] in ("pending", "saved")
    assert body["frame_path"].endswith(".jpg")
    assert body["frame_captured_at"]
    bridge.STEPFRAMES.wait_idle()
    rec = bridge.STEPFRAMES.record(body["frame_id"])
    assert rec["save_state"] == "saved" and os.path.exists(
        rec["frame_path"]), rec
    print("PASS full frame fields + saved jpg", rec["jpg_bytes"], "bytes")

    # 2. region frame marked region
    code, body = get("/ocr?region=0,0,200,200")
    assert code == 200 and body["frame_kind"] == "region", body
    assert body["frame_region"] == [0, 0, 200, 200]
    assert body["request_id"]  # bridge minted one
    bridge.STEPFRAMES.wait_idle()
    print("PASS region frame marked")

    # 3. capture failure: capture_failed, empty path, ids in error body
    STATE["mode"] = "capture_fail"
    code, body = get("/ocr", request_id="req-cap-fail")
    assert code == 502, body
    assert body["frame_save_state"] == "capture_failed"
    assert body["frame_path"] == ""
    assert body["request_id"] == "req-cap-fail"
    print("PASS capture_failed, no fake path")

    # 4. OCR failure: frame kept, failure associated
    STATE["mode"] = "ocr_fail"
    code, body = get("/ocr", request_id="req-ocr-fail")
    assert code == 500, body
    assert body["frame_id"] and body["frame_path"]
    bridge.STEPFRAMES.wait_idle()
    rec = bridge.STEPFRAMES.record(body["frame_id"])
    assert rec["save_state"] == "saved"
    assert rec["ocr_ok"] is False and "boom" in rec["ocr_error"]
    assert os.path.exists(rec["frame_path"])
    print("PASS ocr failure keeps frame + reason")

    # 5. health exposes stepframe stats when enabled
    STATE["mode"] = "ok"
    bridge.adb = lambda *a, **k: type("R", (), {"stdout": b"ok"})()
    code, body = get("/health")
    assert code == 200 and "stepframe" in body, body
    print("PASS health stepframe stats",
          body["stepframe"]["counters"])

    # 6. disabled store: public fields empty (response shape unchanged)
    import stepframe
    off = stepframe.StepFrameStore(os.path.join(TMP, "off"),
                                   enabled=False)
    assert off.enqueue(fake_png(), "r") is None
    assert stepframe.public_fields(None) == {}
    print("PASS disabled = pre-batch1 shape")

    server.shutdown()
    bridge.STEPFRAMES.shutdown()
    print("ALL BRIDGE OFFLINE TESTS PASSED")


if __name__ == "__main__":
    main()
