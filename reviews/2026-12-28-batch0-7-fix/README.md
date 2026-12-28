非正式讨论材料，不能直接部署。讨论材料不是正式项目，不能直接部署。

# 第 0–7 批返修版审查材料（2026-12-28）

- `brief-gpt-review-20261228.md`：审查 brief，只陈述事实和材料位置。
- `CODEX-REVIEW-batch0-7.md`：Codex 审查报告原文。
- `code/`：返修版全部代码真原文（runner.py 及各模块、bridge-huawei、bridge-xiaomi、board、phone、tests），含 CODEX-FIX-REPORT.md、REPORT-wired.md、SOURCES-live.md、WIRED-*.md、BASELINE-MANIFEST.md/json、packages/ 每批封存包清单、samples/ 原始样本（动作记录、OCR 记录）。
- `spec/spec-full-20261228.md`（完整实施规格-合并版-20261228 全文）：规格全文。
- `replay/`：旧日志真回放脚本与结果（replay_real.py、replay-real-results.json）。
- `MANIFEST.md`：每文件行数、字节、SHA256 清单（MANIFEST.md 本身除外）。
- `DESENSITIZATION.md`：推送前脱敏核查记录。

状态事实：第 0–7 批未部署；真实一轮等现场验证未做。材料仅供审查讨论。

二进制项：code/packages/batch0..7.tar.gz 封存包本体与 code/samples/ 三张截图 png 已随本次推送；字节数与 SHA256 见 MANIFEST.md，封存包内容清单见 code/packages/*-manifest.json 与 packages-summary.json。
