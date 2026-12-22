# 分支、本地 git、运行目录清单（采集 2026-12-22 09:45-09:46 Asia/Shanghai，只读）

## 正式仓分支（hanqiangqiang/muse-kaifade-v2）
| 分支 | 最新提交 | 时间 | 说明 |
|---|---|---|---|
| main | 05565ff | 12-22 08:56 | 华为桥在跑版+去口令模板+开机恢复存档 |
| windows-runner-live | 9a8df56 | 12-21 20:28 | 福袋图标落点改左下 |
| xiaomi-runner | d0e17ea | 12-22 08:56 | 小米桥去口令启动模板 |
| board | 81a3a97 | 12-22 08:55 | 看板 mktasks.ps1 存档 |
| iphone | 2a668f9 | 12-19 16:29 | iPhone 清理 |
| windows-runner-baseline | dee3d61 | 12-15 11:23 | 基线 |

各分支顶层关键文件见 README 链接。main 含 docs/（规则/架构/运维/changelog）、ledger/、runner-git/（runner 快照）、windows-bridge/、windows/boot-recovery/、tasks/（定时任务说明）、scripts/、tests/。
windows-runner-live 顶层：runner.py config.json watchdog.py browse.py coord.py ocrpage.py device_lock.py launch_runner.py log_throttle.py maint.py deploy_*.py/ps1 ROLLBACK.md RULES-NOTE.md 及 test_*.py 一组。
xiaomi-runner 顶层只有 bridge/ runner/（与华为基本同名，另 display_profile.py，无 browse.py/ocrpage.py）。
board：board_server.py board_preprocess.py board_guard.py qwen_suggest.py mktasks.ps1 result_overrides.json。
iphone：runner/iphone_runner.py config.json watchdog.py test_organize_window.py。

## Windows 运行目录与本地 git（全部工作区干净，0 未提交）
| 目录 | 分支/提交 | 说明 |
|---|---|---|
| C:\fudai\runner | main/9a8df56 | 华为执行器；根 C:\fudai 无 git，含 logs/state/shots/boot-recovery/github-repo/github-temp-repo 及大量一次性脚本截图 |
| C:\fudai-xiaomi | master/d0e17ea | 小米根，含 runner/bridge/logs/state/shots |
| C:\fudai-board | board/81a3a97 | 看板 |
| C:\fudai-iphone | master/2a668f9 | iPhone 11（先不搞，0 轮未跑通） |
| C:\fudai\github-repo | main/05565ff | 正式仓克隆 |
| C:\fudai\github-temp-repo | main/09d9dc7 | 临时仓克隆 |
| C:\fudai-bridge / C:\fudai-shared | 无 git | 华为桥 / 双台共享状态 |
另有一次性候选目录多个（deploy-*/dot-*/fudai-astra-*/merged-fixes-* 等）。
注：华为 runner.py 哈希前缀 5f0274a0（日志 code_ver 同），与 git HEAD 9a8df56 不是同一标识口径。
双台核心文件哈希一致：runner.py 5f0274a0f3b9、coord.py 6f0e9e5c6973、watchdog.py 103d0f08fab9、maint.py 920ee92347c9、device_lock.py e976e080433a、test_rules.py e67efdafe105；config.json 双台不同。
在跑进程：双台 bridge、board_server、board_preprocess、双台 watchdog；双台 runner 无进程（用户停令）；iPhone 无进程。

## 执行器/看门/桥接/启动脚本
华为 runner/：runner.py coord.py watchdog.py maint.py device_lock.py log_throttle.py config_check.py browse.py launch_runner.py start-runner-0800.ps1；桥 C:\fudai-bridge\bridge.py+start-bridge.ps1（含 token 不进包），另 bridge_v6.py/bridge-v2.1.py/shadow.py。
小米 runner/ 同构另 display_profile.py；桥 bridge/bridge.py+start-bridge.ps1（含 token）+start-bridge.example.ps1（脱敏模板）。
看板 board_server.py board_preprocess.py board_guard.py qwen_suggest.py mktasks.ps1。开机恢复 boot-recovery/boot_recovery.ps1+README.txt。

## 部署/回滚/计划任务
部署同步脚本散落：C:\fudai\deploy_merge.ps1 sync1219.ps1 sync_merge.ps1 deploy_wait.py deploy_wake.py；双台 runner/deploy_final.py deploy_v7.py（旧）；回滚说明 runner/ROLLBACK.md，历史备份为各目录 *.bak-* 文件。无统一部署入口。
计划任务：FudaiRunner/FudaiXiaomiRunner（开机+登录，Ready）、FudaiWatchdog/FudaiXiaomiWatchdog（Running）、FudaiBridge/FudaiXiaomiBridge（Running）、FudaiBoard/FudaiBoardPreprocess（Running）、FudaiBoardQwenSuggest（每 6 小时）、FudaiBootRecovery、FudaiIphoneWatchdog、FudaiBrowse（Disabled）；残留一次性任务约 37 个 FudaiMaintResume-* 及若干旧任务（触发时点已过，Ready）。
