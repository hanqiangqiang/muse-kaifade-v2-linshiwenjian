# 审查 brief：第 0–7 批返修版（2026-12-28）

说明：本 brief 只陈述事实和材料位置，不含提问方的看法、原因判断或修法。请独立审查，可质疑架构和规则本身。讨论材料不是正式项目，不能直接部署。

## 1. 审核对象与材料位置

- 返修版代码目录（Windows）：`C:\fudai\batch-wired\`，其中 `runner.py` 506240 字节、9724 行（本地副本计数）。
- 规格：`C:\Users\18501\Documents\ChatGPT\Muse与GPT沟通\完整实施规格-合并版-20261228.md`（1211 行）。
- Codex 审查报告：`C:\fudai\batch-wired\CODEX-REVIEW-batch0-7.md`（34626 字节），结论为不通过，列有阻断项。
- 返修报告：`C:\fudai\batch-wired\CODEX-FIX-REPORT.md`，逐项对照阻断项记录改动位置。
- 本地同版副本：`~/workspace/batch-codex-fix/merge/`。
- 材料拟放临时仓 `hanqiangqiang/muse-kaifade-v2-linshiwenjian` 的 `reviews/2026-12-28-batch0-7-fix/` 下，给 GitHub 链接阅读，不上传附件。正式仓 `hanqiangqiang/muse-kaifade-v2` 不放讨论材料。
- 拟放材料清单：返修版全部代码真原文（runner.py 及各模块、bridge-huawei、bridge-xiaomi、board、phone、tests）、规格全文、CODEX-REVIEW-batch0-7.md、CODEX-FIX-REPORT.md、REPORT-wired.md、SOURCES-live.md、WIRED-*.md、BASELINE-MANIFEST.md/json、packages/ 每批封存包清单、旧日志真回放脚本与结果（replay_real.py、replay-real-results.json）、samples/ 原始样本（动作记录、OCR 记录、截图）。
- 含凭据字段的文件不外发；拟推送前逐文件做脱敏核查：扫描 token/password/secret/cookie/账号字段，命中文件不推送或脱敏后推送并在清单标注，config 类文件只给键名不给值。

## 2. 当前状态事实

- 第 0–7 批未部署，双台运行版 runner.py 仍为 cf09f21a；小米磁盘文件已换 cf09f21a 但进程未加载。
- 返修版离线测试记录：`PYTHONPATH=bridge-huawei:. python3 -m unittest discover -s tests`，Ran 402 tests OK。
- 真实一轮、真实停抽监控、真实付 1 钻与通知、真实确认/守房/返房/撞轮/提醒/平板/连轮、黄金时段影子抽查、小米加载均未验证。
- 2026-12-28 21:13 只读核对：Windows `C:\fudai\batch-wired\` 共 186 个文件；与本地 merge 副本共有文件 89 个，SHA256 逐个相同 89/89、不同 0；runner.py 两边同为 506240 字节。Windows 另有 97 个本地副本没有的文件（CODEX-REVIEW-batch0-7.md、batch-wired.tgz、batchio.py、roundbook.py、startup_gate.py、tests/test_review_fixes.py、offline_*.py、sealed/、offline-fix-594b9vz6/ 等）；本地副本另有 173 个未同步到该目录的文件（packages 封存包等）。tests 目录 Windows 20 个文件、本地 19 个。

## 3. 阅读要求

- 请读完全部材料再下结论：代码真原文、规格、两份报告、原始日志与样本。
- 结论中须证明真看过在跑代码和原始记录：引用具体文件与行号、记录的具体时间、实际读了哪些文件各多少行。
- 没读完的材料请明说读到哪里；没读完得出的结论不采用，须重开新 session 重读全文后再给结论。
- 思考模式开启。

## 4. 请逐项对照核查的阻断项（出自 Codex 报告，返修报告称已修）

1. 付款预检误拦：旧预检在 154 条样本中拦 118 条，返修称新预检拦 0/154。请复跑样本核对分母与分子。
2. 未发出报已提交：付款未发出时状态记录是否仍写已提交。
3. 停令双文件互删：stop_user 与 stop_maintenance 是否共锁、互不删除。
4. 重启提前解除守房：重启恢复时守房记录是否被提前释放。
5. 53 帧身份误判：53 帧 wrong 样本是否逐条 unknown、不授权、不继续。
6. 读屏预算重建：读屏次数预算是否共享而非每步重建（样本总计 2 次）。
7. 169 条人工修订覆盖：看板 result_overrides.json 169 条人工修订是否只读保护、不被覆盖。
8. 开关全关差分：全部开关关闭时行为与旧版逐字差分是否一致。
9. 每批独立回滚：packages/batch0..7 封存包与清单是否可独立回滚、依赖顺序是否成立。
10. 步帧双桥 request_id 贯穿、三层分母独立事件。
11. 前景优先分类（557 帧 popup_unresponsive）、无响应点关闭应用、故障共用计数第 6 次禁止。
12. 付款绑定句排他、两项已达成分别绑定、点福袋合计 6 次持久计数第 7 次拒绝。
13. 模糊页到列表去下一间不计失败、身份名片精确匹配、探活独立到期。
14. 撞轮统一资格、平板计数、提醒绝对时间、开奖后窗口、小米 121–180 秒同房、差 8 秒证据、无图标重找。
15. 巡房漏点不算完成、120 秒过期、6.2 旁路闭合、旧分档清除。
16. 刷视频逐条落盘、看板三入口同源、跨日去重。

## 5. 请给出的结论形式

- 每个阻断项逐项：已修/未修/部分修，附代码文件行号与记录时间证据。
- Codex 每个反例请复跑，旧日志请真回放（79 次进房、53 次串房、误重启 10 次、557 前景帧、预检 154 条），给出复算数字与原记录是否对得上。
- 总体结论三选一：通过；改哪几处（逐处写文件与问题事实）；不通过。
- 建议当前可用旧日志验证的项目清单，以及必须等真实一轮才能验证的项目清单。
- 材料缺口：哪些文件没读完、哪些记录缺失，结论因此降权到什么程度。
