# 监控告警链路与送达现状（2026-12-22 采集）

链路：Windows 侧 watchdog.py/runner.py 写 logs/alerts-YYYYMMDD.jsonl、channel-*.jsonl，并写 state/escalation.json（delivery 字段标记待送达）、state/adb_outage.json、state/auto_handle.json；云端 AI 读这些文件再转告用户。Windows 侧本身没有直达用户的通道证据。
另有云端定时任务：黄金时段业务监控（每 60 秒只读增量查双台动作日志）、脚本探活（每 2 分钟查存活，异常叫醒 AI）、03:00 查结果、07:30 收尾、优化思考 15:10/01:35、四家复盘每 2 天 01:40、session 每日 02:15 同步。已知缺陷：黄金监控不读用户停令，用户有意停抽期间反复误报。

实证：华为 escalation.json（2026-12-21 21:08）kind=adb_outage, escalate=true, delivery=pending_muse，仍待送达。12-20 有告警联调备份文件，但未见真人收件回执。
结论：断连/付费超限告警真人送达仍未证明，证据只到写入日志与 escalation 文件。
