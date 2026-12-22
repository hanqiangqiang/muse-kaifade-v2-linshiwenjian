# 原始日志样本与台账/看板对应（脱敏）

日志位置：每台 logs/actions-YYYYMMDD.jsonl（动作主记录）、ocr-raw-*.jsonl、channel-*.jsonl、alerts-*.jsonl、env-*.jsonl、runner-stdout-*.log；桥日志 bridge.jsonl。华为最新 actions-20261221.jsonl（12-21 21:07 后无新动作，用户停令），小米最新动作 12-19 14:34。

样本（华为 actions 末 3 行，账号地址已去）：
- 21:07:24 通道/通道断恢复/runner启动 effective_config={...} code_ver=5f0274a0
- 21:07:24 通道/触发检查/本机无两条标准门禁
- 21:07:24 通道/跳过/手机识图不通不启动，暂留抽奖配置等通道恢复

台账：正式仓 main ledger/2026-12-14/15/16/18/19.md（无 17、20、21 日文件）+ 根 ledger.md。2026-12-22 已从原始记录补齐台账逐轮表并重新生成 Excel（汇总 12-13 至 12-21、全部逐轮 622 台次）；台账补记推 GitHub 时被安全检查拦下，尚未同步，如实标注。
看板：Windows board-data.json（schema/generated_at/devices 每台 status/today_rounds/score/prize_situation/history_calendar），云端看板兜底；已知历史日历未套事实验证导致 12-21 华为确认显示 0 应为 4。
成功率三层：进直播间、福袋参与、确认参与，分开算；进房无福袋/奖品不合只到第一层。
待查：华为 1 轮（12-21 琦儿红米 17C）、小米 16 轮，手机连上查通知前保持待查。
