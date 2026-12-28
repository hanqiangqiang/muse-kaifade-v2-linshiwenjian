# -*- coding: utf-8 -*-
"""真回放: 原始 actions/ocr-raw 12-26/27 (华为) 对合并后隔离副本.
1) 118/154 预检: 参加含第1次延迟, ts_start同秒首帧, task_buttons非空,
   新 decide_payment(前景行+按钮标注) 判定分布; 旧预检口径(全屏¥拦截)
   对照复算.
2) 53 wrong: 末帧名片行提取 + host_state/身份链逐条.
3) 79进房/误重启10/557前景 复跑数字.
"""
import json, os, sys, collections, statistics
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "merge")
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rawlogs")
import payconfirm as pc
from test_wired_b2b3 import make_ns as make_b3_ns
from runner_helpers import load_helpers

def load(day, kind):
    p = os.path.join(RAW, f"{kind}-202612{day}.jsonl")
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

out = {}
ns = make_b3_ns(True)
task_buttons = ns["task_buttons"]; task_area_lines = ns.get("task_area_lines")

for day in ("26", "27"):
    actions = load(day, "actions"); ocr = load(day, "ocr-raw")
    by_ts = {}
    for f in ocr:
        by_ts.setdefault(f["ts"], f)
    cand = [a for a in actions if "参加" in a.get("action","")
            and "第1次延迟" in a.get("result","")]
    rows = []
    for a in cand:
        f = by_ts.get(a["ts_start"])
        if f is None:
            rows.append((a, None, None)); continue
        d = {"lines": f["lines"]}
        try:
            btns = task_buttons(d, a.get("room"))
        except Exception as e:
            btns = []
        rows.append((a, f, btns))
    denom = [(a,f,b) for a,f,b in rows if b]
    decisions = collections.Counter(); reasons = collections.Counter()
    old_block = 0; ref_value = 0
    for a, f, btns in denom:
        d = {"lines": f["lines"]}
        area = task_area_lines(d) if task_area_lines else []
        fg = pc.foreground_transaction_lines(f["lines"], area)
        text = " ".join(l["text"] for l in fg)
        ann = ns["_annotate_payment_buttons"](btns) if "_annotate_payment_buttons" in ns else btns
        dec = pc.decide_payment(text, ann, room=a.get("room"), lines=fg)
        bound0 = bool(pc.extract_bound_amounts(text, lines=fg)) or any(
            pc.extract_bound_amounts(b.get("text","")) for b in btns)
        fan_paid = any(ns.get("join_button_kind", lambda b: "")(b) == "fan_paid" for b in btns)
        blocked = dec["action"] == "do_not_click_alert" or (
            dec["action"] != "pay" and (bound0 or fan_paid)
            and not dec["reason"].startswith("round_already"))
        decisions["blocked" if blocked else "pass_or_pay"] += 1
        decisions[dec["action"]] += 1; reasons[dec["reason"]] += 1
        full = " ".join(l["text"] for l in f["lines"])
        if "¥" in full or "￥" in full:
            old_block += 1
            if "参考价值" in full: ref_value += 1
    out[f"precheck_{day}"] = {
        "candidate_actions": len(cand), "denom_task_buttons_nonempty": len(denom),
        "new_decisions": dict(decisions), "new_reasons": dict(reasons),
        "old_fullscreen_yen_block": old_block, "of_which_ref_value": ref_value}
    print(day, out[f"precheck_{day}"])

# 53 wrong 12-27 08-15
actions = load("27", "actions"); ocr = load("27", "ocr-raw")
wrong = [a for a in actions if "状态=wrong" in a.get("result","")
         and "2026-12-27T08" <= a["ts_start"] < "2026-12-27T15"]
print("wrong 08-15:", len(wrong), "all day:", sum(1 for a in actions if "状态=wrong" in a.get("result","")))
helpers = load_helpers(); host_state = helpers["host_state"]
res = collections.Counter(); detail = []
for a in wrong:
    frames = [f for f in ocr if a["ts_start"] <= f["ts"] <= a["ts_end"]]
    last = frames[-1] if frames else None
    if last is None:
        res["no_frame_unknown"] += 1; detail.append((a["ts_start"], a["room"], "unknown_no_frame")); continue
    d = {"lines": last["lines"]}
    try:
        st = host_state(a["room"], d)
    except Exception as e:
        st = "error:"+type(e).__name__
    res[st] += 1
    # 名片行: y<350 的行文本
    plate = [l["text"] for l in last["lines"] if l.get("y",9999) < 350]
    detail.append((a["ts_start"], a["room"], st, plate[:6]))
print("53 host_state:", dict(res))
for x in detail: print(x)
out["wrong53"] = {"n": len(wrong), "host_state": dict(res),
                  "detail": [list(map(str,x)) for x in detail]}

# 79进房 12-26 08-15 已进房
a26 = load("26", "actions")
ent = [a for a in a26 if "已进房" in a.get("result","")
       and "2026-12-26T08" <= a["ts_start"] < "2026-12-26T15"]
durs = [a["dur_ms"]/1000 for a in ent]
print("79:", len(ent), "mean", round(statistics.mean(durs),3),
      "median", round(statistics.median(durs),3),
      ">12", sum(1 for x in durs if x>12), "max", max(durs))
out["entry79"] = {"n": len(ent), "mean": round(statistics.mean(durs),3),
                  "median": round(statistics.median(durs),3),
                  "gt12": sum(1 for x in durs if x>12), "max": max(durs)}

# 误重启10 + 557前景
import shadow, stopguard
probe = [a for a in actions if "关闭抖音进程" in a.get("result","")]
print("probe close:", len(probe), [a["ts_start"] for a in probe])
by_ts = {}
for f in ocr: by_ts.setdefault(f["ts"], f)
close_new = 0
for a in probe:
    f = by_ts.get(a["ts_start"]) or by_ts.get(a["ts_end"])
    if f is None: continue
    cls = shadow.classify({"lines": f["lines"]}, popup_kind=helpers.get("popup_kind"), entry_frame_state=helpers.get("_entry_frame_state"), is_live_list=helpers.get("is_live_list"), is_lock_screen=helpers.get("is_lock_screen"), is_login_page=helpers.get("is_login_page"), host_state=helpers.get("host_state"))
    print(" probe", a["ts_start"], cls)
o26 = load("26", "ocr-raw")
win = [f for f in o26 if "2026-12-26T10:33" <= f["ts"] <= "2026-12-26T11:27:59"]
both = [f for f in win if any("关闭应用" in l["text"] for l in f["lines"])
        and any("无响应" in l["text"] for l in f["lines"])]
cls557 = collections.Counter()
for f in both:
    c = shadow.classify({"lines": f["lines"]}, popup_kind=helpers.get("popup_kind"), entry_frame_state=helpers.get("_entry_frame_state"), is_live_list=helpers.get("is_live_list"), is_lock_screen=helpers.get("is_lock_screen"), is_login_page=helpers.get("is_login_page"), host_state=helpers.get("host_state"))
    cls557[str(c.get("category") if isinstance(c,dict) else c)] += 1
print("557 window frames", len(win), "both", len(both), dict(cls557))
out["foreground557"] = {"window": len(win), "both": len(both), "classify": dict(cls557)}

json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
          "replay-real-results.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved replay-real-results.json")
