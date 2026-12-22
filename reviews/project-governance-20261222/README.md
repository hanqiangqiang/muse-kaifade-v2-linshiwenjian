# 项目治理具体设计材料包（2026-12-22）

**这是讨论材料，不是正式项目内容，不能直接部署。** 正式代码在正式仓 hanqiangqiang/muse-kaifade-v2 各分支，本包只给链接和清单，不复制整仓。

项目：抖音直播福袋自动化。家里 Windows 执行（识图、点按、进直播间、开福袋、参加、核验、守房、记录、看板），云端 AI Muse 大脑（策略、调度、监控、复盘、写代码、部署、汇报），其他 AI 审查。用户定规矩，运行方式改动须用户同意，紧急故障先修后报。
目标：效率和参加成功率第一，正确率底线，不搞门禁堆。黄金时段 08:00-15:00、20:00-01:30 真实运行，漏一轮是真损失；部署测试避开时段和守房轮次。用户不要日常汇报，只在中奖、出问题、需本人处理时通知。

## 文件清单（每个文件看什么）
- `01-rules-status.md`：规矩现状。**尚无正式规则表**这一事实、现有规则文档位置、2026-12-22 当天定下的十件+四批+小问题、已知规矩与代码不一致例子。
- `02-inventory.md`：分支信息、本地 git status、运行目录清单、执行器/看门/桥接/启动脚本位置、部署回滚与计划任务。采集时间 2026-12-22 09:45-09:46 Asia/Shanghai，只读采集。
- `03-structures.md`：脱敏配置与状态/队列文件结构（只字段名+类型）、停令付费核验代码及测试位置。
- `04-change-template-draft.md`：变更单模板草案，请改成可用版。
- `05-alert-chain.md`：监控告警链路与送达测试结果（真人送达未证明，如实写）。
- `06-log-ledger-sample.md`：一小段原始日志样本（脱敏）与台账/看板对应关系。

## 正式仓链接
- 正式仓 https://github.com/hanqiangqiang/muse-kaifade-v2
- main（文档/规则/台账）https://github.com/hanqiangqiang/muse-kaifade-v2/tree/main ，最新 05565ff 2026-12-22 08:56
- windows-runner-live（华为在跑代码）https://github.com/hanqiangqiang/muse-kaifade-v2/tree/windows-runner-live ，最新 9a8df56 2026-12-21 20:28
- xiaomi-runner https://github.com/hanqiangqiang/muse-kaifade-v2/tree/xiaomi-runner ，最新 d0e17ea 2026-12-22 08:56
- board https://github.com/hanqiangqiang/muse-kaifade-v2/tree/board ，最新 81a3a97 2026-12-22 08:55
- iphone https://github.com/hanqiangqiang/muse-kaifade-v2/tree/iphone ，最新 2a668f9 2026-12-19
- windows-runner-baseline（2026-12-15 基线）https://github.com/hanqiangqiang/muse-kaifade-v2/tree/windows-runner-baseline
- 统一规则 https://github.com/hanqiangqiang/muse-kaifade-v2/blob/main/docs/unified-rules-20261218.md
- 规则文档 https://github.com/hanqiangqiang/muse-kaifade-v2/blob/main/docs/RULES.md

脱敏：密钥口令 token 不进包，配置日志去账号标识与敏感字段。
