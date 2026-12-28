# boot-recovery 双文件前置检查（隔离副本）

- 来源：Codex 报告第2批1条指出 `C:\fudai\boot-recovery\boot_recovery.ps1:125-128、142-156`
  仍可自动连接并请求启动任务，未见双文件前置检查；runner 后检查太晚。
  原 ps1 未在隔离副本内，本目录不冒充其副本，只新增共用检查脚本。
- 接入要求（部署时，本文不部署）：boot-recovery 与任何旧定时恢复入口在
  连接 adb / 请求启动任务**之前**先运行
  `python boot_recovery_check.py --state-dir <state目录>`；
  退出码非 0（用户停令/维护暂停/停令损坏/检查模块缺失）一律不连接、不拉起并记录。
  时长停令与条件停令均由 stopguard.evaluate_stop_state 统一判定。
- `stop.lock` 零字节锁文件不是停令，检查不读它。
