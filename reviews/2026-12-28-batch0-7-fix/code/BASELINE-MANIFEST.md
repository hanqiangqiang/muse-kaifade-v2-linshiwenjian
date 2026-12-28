# BASELINE MANIFEST — batch0 纠正版（隔离副本 work-a，未部署）

## prev 纠正与回滚点

- prev 实际：286516 字节 / `3d7bca6d`；252947 字节 / `4ad5e2d4`。
- 旧 MANIFEST 错记 506088/`3C04C831`、449200/`3A993D9F` 作废，不得用作回滚点。
- 回滚点：两台 runner 均 `cf09f21a`，不用 prev。
- 启动器：华为 `9100b62f`，小米 `a7efa1eb`。
- `browse.py`/`ocrpage.py` 按华为现场；`display_profile.py` 按小米现场；严禁整目录互拷。
- 凭证文件（config.json、token.txt 等）只留本机，不纳入包，不抄值。
- `stop.lock` 零字节锁不是停令；停令只认双文件，共锁文件为 `stop-files.lock`。
- 开关依赖：batch3 依赖 batch2，batch5 依赖 batch4。

## 逐文件清单（本地原件摘要与脱敏存档摘要分列）

| 文件 | 作用 | 依赖 | 测试 | 启动器/进程 | 设备 | 本地原件大小 | 本地原件 SHA256 | 脱敏存档 SHA256 |
|---|---|---|---|---|---|---:|---|---|
| runner.py | batch0/1/2 接线 | stopguard,shadow,events,config_check,batch012,coord | tests/test_wired_b2b3.py, tests/test_codex_a.py | launch_runner.py(华为9100b62f)/小米启动器(a7efa1eb) | 双台 | 462032 | `28eaec292470ffee568b8bcf41d4c7f102178e0283ba3d1fadfe676afc789b7d` | unknown |
| maint.py | batch2 停令写者 | stopguard,config_check | tests/test_wired_maint.py, tests/test_codex_a.py | maint CLI | 双台 | 21976 | `0cd6321f4ec809c504cf1f365f00eccc51f5368fee27c35435d204a767ba9db3` | unknown |
| watchdog.py | batch2 停令/守房/故障 | stopguard,config_check,batch012 | tests/test_wired_watchdog.py, tests/test_codex_a.py | watchdog 进程 | 双台 | 72487 | `b78977a7f6036f977965abe3298207889620decee04c898d9981181537f14d20` | unknown |
| coord.py | batch0 进程回报 | config_check | tests/test_wired_coord.py, tests/test_codex_a.py | runner import | 双台 | 44726 | `0a3ca6a4189f34a2663a7cdec21062d9c02708bb4441d780ae6c8973db066db0` | unknown |
| config_check.py | 开关严格布尔/依赖/预检/进程回报 | - | tests/test_codex_a.py | runner/maint/watchdog/coord/board 启动 | 双台 | 12270 | `dabf60eea04f69deaa1f767c4a9b6f6c269b26c2f843ae8ea6c75cea26f9ed19` | unknown |
| stopguard.py | batch2 停令双文件/守房/强停判定 | - | tests/test_b2.py, tests/test_codex_a.py | runner/maint/watchdog/boot-recovery | 双台 | 43367 | `473ba9f643cd800e25388905602dc28c4ff2f95966ca36a0999b82d9040da85b` | unknown |
| shadow.py | batch1 影子分类 | - | tests/test_batch1.py, tests/test_codex_a.py | runner | 双台 | 10357 | `05d59ae58d699911f83fb7f0bac7d5c65e38cabe850e7c9b64eeacc94219a96b` | unknown |
| events.py | batch1 三层分母独立事件 | - | tests/test_batch1.py, tests/test_codex_a.py | runner | 双台 | 21790 | `c0eba7a028e415e35b202c0399cbb15f16986a08ddb9f03d02929f8afe7d87ac` | unknown |
| stepframe.py | batch1 步帧队列/清理 | PIL(可选,失败保留原图) | tests/test_batch1.py, tests/test_codex_a.py | 双桥各自目录一份 | 双台分目录 | 20658 | `eefee0ea93943fe491da88eeeeb2660b755ef8902a4358ab8e7c57305336420f` | unknown |
| batch012.py | batch2 故障账本/券一次/重开导航判定 | - | tests/test_codex_a.py | runner/watchdog | 双台 | 9605 | `6cc199a975eaa295a4802f0d96e120a7ac29473e6cc987e959a22bdd5f8528b9` | unknown |
| bridge-huawei/bridge.py | batch1 华为桥整帧先入队 | stepframe(桥目录) | tests/test_bridge_offline.py, tests/test_codex_a.py | 华为桥进程 8765 | 华为 | 21043 | `aa34d3475e7f8aa54cee8ce475085bf76f0cbc3ccc9fcc4d648a38a7462a66c7` | unknown |
| bridge-xiaomi/bridge.py | batch1 小米桥整帧先入队 | stepframe(桥目录) | tests/test_bridge_offline.py, tests/test_codex_a.py | 小米桥进程 8766 | 小米 | 21043 | `a0eb3f4dffbe46ba489386baa9d5ee40ac8f691361abda5f9545c0d806436420` | unknown |
| boot-recovery/boot_recovery_check.py | batch2 boot/旧定时双文件前置检查 | stopguard | tests/test_codex_a.py | boot-recovery/旧定时入口前置 | 双台 | 1640 | `90187521b1dccf3cb4572132c02caf3ef3db505f979b78c2ca020115be929b39` | unknown |
| boot-recovery/README.md | boot-recovery 说明/来源标注 | - | tests/test_codex_a.py | - | 双台 | 835 | `93b574475825700835c2eed71e59218daf7de026b518c199562129349a07797c` | unknown |
| launch_runner.py | 华为启动器 | runner.py | - | 华为 9100b62f | 华为 | 1533 | `9100b62ff440e9e5f9def8b7ce68885e4c66efd5ce71ef4000c38f6305d606aa` | unknown |
| browse.py | 华为现场文件 | - | - | 华为 | 华为(严禁整目录互拷) | 7041 | `a94479b5079ded7088ac51ef570f8765122bd182fb1dced8b66a2c699a536e37` | unknown |
| ocrpage.py | 华为现场文件 | - | - | 华为 | 华为(严禁整目录互拷) | 370 | `f02ba59c99ad68a0fe39935423a5e0b258962ba26ee7fe9158d02d0293a20a79` | unknown |
| display_profile.py | 小米现场文件 | - | - | 小米 | 小米(严禁整目录互拷) | 22547 | `419ce7b19d4c854aa8d7986374b24564e0b555b7396726b6b3213e924b4a6d83` | unknown |
| tests/test_codex_a.py | Codex 反例测试(本组) | 上述模块 | - | unittest | 隔离副本 | 26715 | `71f4118fbacaf0b2f5b9944306444278e79d5191f74a0e76510a667d86169a0a` | unknown |

脱敏存档摘要无来源，一律标 `unknown`，不编造。双桥部署时各自目录放一份 `stepframe.py`，STEPFRAME_DIR 双台分目录、STEPFRAME_ENABLED 各自配置。
