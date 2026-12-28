# SOURCES — 现行一线代码隔离副本

拉取时间：2026-12-28 17:53–17:56（Windows 本地时间，CST）。通道：`python3 ~/workspace/win-ssh.py`（SSH 经 tunnel 登录 pc-home 用户 18501），PowerShell 只读读文件、gzip+base64 回传，本地解码后逐文件校验 SHA256 与 Windows 侧一致（verify=True）。未部署、未操作手机、未重启、未写运行目录、未运行任何 deploy/launch 脚本（deploy_spin.ps1 未运行）。

运行版复核：`C:\fudai\runner\runner.py` SHA256 前16 = `cf09f21aa5d43e00`，仍以 `cf09f21a` 开头（286643 字节，4961 行，mtime 2026-12-27 21:56:22）。小米磁盘 `C:\fudai-xiaomi\runner\runner.py` 同哈希同大小（未核是否已加载）。

| 隔离副本 | Windows 来源路径 | 大小(B) | 行数 | mtime | SHA256 |
|---|---|---:|---:|---|---|
| live-code/runner/runner.py | `C:\fudai\runner\runner.py` | 286643 | 4961 | 2026-12-27 21:56:22 | `cf09f21aa5d43e00e02b379bcce250edab434c4d5ff2657c688ee6a34ad9b923` |
| live-code/runner/maint.py | `C:\fudai\runner\maint.py` | 10762 | 228 | 2026-12-21 15:49:40 | `920ee92347c95f437d919883a8ef77ded985773b12576c26f9b546a538fdd379` |
| live-code/runner/watchdog.py | `C:\fudai\runner\watchdog.py` | 50118 | 979 | 2026-12-21 17:44:12 | `103d0f08fab95342821aed3c20825b35d25a62cb8785b2f8ea0212d2784ea82e` |
| live-code/runner/coord.py | `C:\fudai\runner\coord.py` | 30551 | 534 | 2026-12-21 17:45:09 | `6f0e9e5c6973abf1ab5c7d67c047ea0ad1ad33e187c4358a422afc879bef625c` |
| live-code/runner/config_check.py | `C:\fudai\runner\config_check.py` | 4506 | 88 | 2026-12-21 15:49:39 | `093000fc453207fe4c201afe8f0f9236b4f84c01b7984dfa50bbaabbf70e8bfd` |
| live-code/runner/device_lock.py | `C:\fudai\runner\device_lock.py` | 16842 | 404 | 2026-12-21 09:45:30 | `e976e080433adb9913f76c9342c6626c1c6ccc22fbf7dac4d714df5df111c036` |
| live-code/runner/log_throttle.py | `C:\fudai\runner\log_throttle.py` | 4962 | 113 | 2026-12-20 09:19:40 | `15694d9aa1b60f123e8893aca4f4f69b38ce0ad2f252cc8345044a2592a9e77f` |
| live-code/runner/browse.py | `C:\fudai\runner\browse.py` | 7041 | 165 | 2026-12-21 09:45:30 | `a94479b5079ded7088ac51ef570f8765122bd182fb1dced8b66a2c699a536e37` |
| live-code/runner/ocrpage.py | `C:\fudai\runner\ocrpage.py` | 370 | 6 | 2026-12-15 22:45:43 | `f02ba59c99ad68a0fe39935423a5e0b258962ba26ee7fe9158d02d0293a20a79` |
| live-code/runner/launch_runner.py | `C:\fudai\runner\launch_runner.py` | 1533 | 27 | 2026-12-15 22:45:43 | `9100b62ff440e9e5f9def8b7ce68885e4c66efd5ce71ef4000c38f6305d606aa` |
| live-code/runner/display_profile.py | `C:\fudai-xiaomi\runner\display_profile.py` | 22547 | 599 | 2026-12-23 15:08:31 | `419ce7b19d4c854aa8d7986374b24564e0b555b7396726b6b3213e924b4a6d83` |
| live-code/bridge-huawei/bridge.py | `C:\fudai\github-repo\windows-bridge\bridge.py` | 15762 | 443 | 2026-12-18 17:51:27 | `670788448799dda0ec59476593b5082d42ea7b7886906439e6aa3c3a0aa953e7` |
| live-code/bridge-xiaomi/bridge.py | `C:\fudai-xiaomi\bridge\bridge.py` | 15762 | 443 | 2026-12-18 15:48:42 | `b2782a8de127335062b04f66f4297a5b3e797b08650bea18dd3a3ca1c43ca37e` |
| live-code/board/board_preprocess.py | `C:\fudai-board\board_preprocess.py` | 36013 | 780 | 2026-12-20 14:32:56 | `491a2511e5702be62775b226343963a42b374423670618dae818ac3ef02c00be` |
| live-code/board/board_server.py | `C:\fudai-board\board_server.py` | 79857 | 1379 | 2026-12-25 11:27:17 | `027f9b5e24bee5bc677aa1f8272b32f832efde8ab13725cd470decb43e07385b` |
| live-code/board/board_guard.py | `C:\fudai-board\board_guard.py` | 7695 | 162 | 2026-12-20 14:35:02 | `dde752f588f044b067fb0d3c92544487cfb853a377f7783dbc7ccf9f15550a34` |
| live-code/board/qwen_suggest.py | `C:\fudai-board\qwen_suggest.py` | 3108 | 72 | 2026-12-18 13:24:46 | `ee6f86b9de8f44217a56c8a1a5b537eeebb0a9afa161cbcaddd258dc02d473a4` |
| live-code/phone/phone-state.sh | `C:\fudai\state\phone-state.sh` | 1794 | 34 | 2026-12-25 21:52:57 | `4e9c8347b11b920323b61948fa2a0aa07819094793a0a582d5c05e893c0f48c7` |
| live-code/phone/heartbeat-phone.sh | `C:\fudai\state\heartbeat-phone.sh` | 2355 | 57 | 2026-12-25 21:51:23 | `c5ef6bfd9f369931d0df1619b9d9f77ec50b158e3253b62b564ef3b9ac67cf6f` |

## 齐全套核对
- runner.py ✓（华为/小米磁盘同哈希，拉华为版）
- bridge.py ✓ 双份：华为 `C:\fudai\github-repo\windows-bridge\bridge.py`（67078844…，与规格一致；C:\fudai 三层内无其他 bridge.py）、小米 `C:\fudai-xiaomi\bridge\bridge.py`（b2782a8d…）。两份仅第 43、45 行不同（默认端口/设备序列号行，只报行号不抄值）。
- maint.py / watchdog.py / coord.py ✓ 均在 `C:\fudai\runner\`，小米 `C:\fudai-xiaomi\runner\` 三份与华为逐字节同哈希。
- 看板 ✓ `C:\fudai-board\board_preprocess.py`（491a2511…）、`board_server.py`（027f9b5e…）、`board_guard.py`（board_preprocess 第23行 import）、`qwen_suggest.py`（生成 qwen_suggestions.json 的独立任务脚本）。
- phone-state ✓ `C:\fudai\state\phone-state.sh` + 同类 `heartbeat-phone.sh`。手机端日志 `/sdcard/huawei-log/phone-state.log` 在手机上，Windows 侧无副本（查过 C:\fudai\logs、state、runner、fudai-board、fudai-xiaomi\logs、state），未操作手机故未拉，记 unknown。
- 依赖一并拉：config_check.py、device_lock.py、log_throttle.py、browse.py、ocrpage.py、launch_runner.py（只拉未运行）。
- display_profile.py：华为 `C:\fudai\runner\` 无此文件（runner.py:326-329、watchdog.py:35-38 均为 try/import 失败置 None）；仅小米 `C:\fudai-xiaomi\runner\display_profile.py` 存在，拉入 runner/ 并在此注明来源为小米。华为现行是否靠别处 sys.path 加载 unknown。
- 凭证文件未拉未读原文：config.json（双台）、token.txt（小米 runner 目录内，仅见文件名）等均未拉。代码内含凭证/标识行（只报行号不抄值）：bridge 双份第 42、45 行（43 行为端口默认值）、runner/browse.py 第 19 行、phone/heartbeat-phone.sh 第 46 行（含 IP 字面量）。runner.py:215 为 load_token() 读配置，配置本身未拉。
- github-repo 内 maint/watchdog/coord/board 均为旧同步副本（sync-20261217/19、reviews 等，哈希与现行不同），未拉；现行以 runner/fudai-board/fudai-xiaomi 上表为准。
