# 子任务H接线产出：maint / watchdog / coord 现行代码接线

依据：`~/workspace/batch-rework/WIRING-MAP.md`（总则+§1.4/§5/§6.4/§9）、
规格 `~/workspace/windows-spec-20261228/spec-readback-blurfix.md` §2.1–2.4/5/6。
只改了 `maint.py`、`watchdog.py`、`coord.py`，新增 `tests/test_wired_maint.py`、
`tests/test_wired_watchdog.py`、`tests/test_wired_coord.py`。未碰 runner/board/phone，
未部署、未操作手机、未重启。改前三文件 SHA256 与 `SOURCES-live.md` 一致
（maint 920ee923…/228行、watchdog 103d0f08…/979行、coord 6f0e9e5c…/534行）；
改后 maint 405行、watchdog 1260行、coord 816行。

## 开关读法（与 runner 一致）

runner 现行读法：`load_config` 默认 `batch2_enabled..batch7_enabled=False`，
同目录 `config.json` 覆盖，调用点 `CFG.get("batchN_enabled")` 现读。
maint/watchdog/coord 是独立进程/被 import 模块，每次调用现读同目录
`config.json` 的同名键（maint.py:37、watchdog.py:161、coord.py:29），
读失败/无文件 = 关 = 旧行为；模块 import 失败也回旧行为（loader 语义同总则2）。
开关对应：maint/watchdog 停令双文件+强停 = `batch2_enabled`；
coord 身份三态/精确匹配 = `batch4_enabled`，调度排序/共享资格 = `batch5_enabled`，
巡房共享字段/去重120 = `batch6_enabled`。开关关走旧段原样，开走新段，
旧段在开分支内不执行；不留决策接口/待接入。

## 接线点（改后行号）

### maint.py（2.1 停令双文件写入侧）
- `maint.py:37-58` `_batch_enabled/_stopguard`：开关+同目录 import stopguard。
- `maint.py:59-67` `_read_stop_state`：`read_stop_files` 返回键 user/maint/legacy
  与 `evaluate_stop_state(user_raw/maint_raw/legacy_raw)` 不一致，在此显式映射（见卡点1）。
- `maint.py:69-115` `_migrate_legacy/_execute_stop_plan`：旧单文件 `stop` 按 kind
  物化进双文件状态，执行 `plan_stop_file_writes`（原子写+读回核对），
  确认后才删旧文件；损坏 legacy 永不删。
- `maint.py:184` `pause`：开时 `apply_maintenance_pause` 只写
  `stop_maintenance.json`，不碰用户停令（旧覆盖写 `stop` 只在关分支）。
- `maint.py:260` `user_stop`：开时先 `decide_user_stop_scope`，`ask_user`
  不写文件返回 2 先问用户；否则只写 `stop_user.json`（含 deadline/condition）。
  CLI 新增 `--duration-s/--condition/--explicit-resume/--generic-pause
  --phone-clear/--next-golden-epoch`。
- `maint.py:307` `resume`：开时 `decide_maintenance_resume/apply_maintenance_resume`
  只解本任务维护暂停，用户停令还在不拉起返回 2；`resume --user`
  `apply_user_resume` 只解用户停令，维护还在不拉起；损坏默认不拉起不删；
  旧任务迟到恢复被拒。拉起尾段抽 `_launch_runner`（292）关/开共用旧逻辑。
- status 输出开时打印 evaluate 结果（can_launch/blocking/双 active/corrupt）。

### watchdog.py（2.1 共用判断 + 2.2 强停 E12）
- `watchdog.py:161-232` 开关/loader、`stop_state`（共用
  `evaluate_stop_state(**read_stop_files 映射)`）、`_guard_snapshot`
  （possibly_joined+.bak+status-now guard，损坏=load_error）、
  `_stop_present_for_log`（双文件口径替换全部单文件 exists 判断）。
- `watchdog.py:380` `guarding`：开时 `guard_protection`（开奖后10秒收尾/
  unknown/读错默认保护）与旧判定取或，只加强不削弱。
- `watchdog.py:408/444/449/467/522` `stop_info/user_stop_active/
  maintenance_stop_active/hands_off/stop_is_stale`：开时全走 evaluate，
  返回形状 `{kind,meta,deadline}` 不变并附 state/can_launch/corrupt；
  维护无 deadline 仍生效；损坏=用户停令侧不拉起。
- `watchdog.py:604` `resume_task`：开时损坏/用户/维护分别拒拉起，
  过期只清 `stop_maintenance.json`+旧维护单文件，永不删 `stop_user.json`。
- `watchdog.py:679-899` `handle_stuck`：开时守房/停令在先只记不碰手机
  （连返回键不按）；文本分类 `_stuck_category`（无响应弹窗/优惠券/列表/
  直播间/支付/空帧真读不清/认不出=None 不关）；`decide_force_stop
  (entry_point="watchdog_stuck")` 两条路径才 adb force-stop，
  执行前复查守房+停令；真读不清 streak 落盘 `state/watchdog_unreadable.json`
  跨巡检累计，读清清零；每次决策写结构化事件
  `logs/force-stop-events-YYYYMMDD.jsonl`（close_douyin/path/category/reason/ts_epoch）。
- `watchdog.py:962` `failure_rate_check`：开时强停计数读结构化事件
  `close_douyin=True`，不搜结果文字；关走旧文字计数。

### coord.py（4/5/6 批共享侧）
- `coord.py:29-56` 开关/loader（patrol=batch6、schedule=batch5）、
  `_dedup_within`：batch6 开固定 `patrol.DEDUP_WITHIN_S=120`，
  runner 传 300 也压回 120；关尊重调用方 within。
- `coord.py:102-259` 共享字段：`publish(..., patrol_checks=None, now=None)`
  写 `patrol_checks={房名:{claimed_at,seen_clear_at,deferred_at,expired,
  expired_at,result,device}}`，认领/看清/暂缓/失效分开；旧 `recent_checks`
  只映射 claimed_at 不冒充看清；普通 publish 不冲掉已有看清记录。
  新增 `mark_patrol_claimed/seen_clear/deferred`、`expire_patrol_claim`
  （batch6 开才写，关返回 False 不写）、`peer_patrol_state`（给 runner
  `PatrolChecklist.apply_peer` 的 kind/各时刻/claim_expires_at）。
- `coord.py:130` publish 队列标注（batch5）：条目带 `eligible` 三态
  （未知 None）+`peer_claimed`。
- `coord.py:341/360` `shadow_peer_queue(peer,now,followed_rooms=None,room_key=None)`
  与 `import_peer_queue`：batch5 带 eligible+peer_claimed；
  eligible 三态需 batch4 同开（见卡点3）。
- `coord.py:387` `peer_recently_checked`：默认 within 已是 120；
  batch6 开强制 120 并用 `patrol.PeerDedup` 分开算龄，暂缓/失效不挡，
  认领后暂缓不挡；无新字段旧对方 recent_checks 按认领挡 120。
- `coord.py:472-549` batch4：`followed_known` 三态（名单空=None 未知，
  精确命中 True，精确不命中 False，含仿冒/变体/截断）；`core_match/
  same_room_strict` 精确相等+用户确认精确别名表，不简化。
  `strict_room_key` 本身不改（它是双台一致的键归一，不是匹配判定，见卡点4）。
- `coord.py:554` `try_scan_claim`：batch6 开 within 固定 120
  （detail.within_used=120、scan_claims 到期 now+120），对方认领/看清
  共享字段挡 120，本台认领同步写 patrol_checks.claimed_at。
- `coord.py:744` `pick_divided`：batch5 开排序改 schedule 口径
  （用户提醒最高优先、撞<180 只能选一按 `prize_tier` 档序、够两轮先早开奖），
  prio 回调不再用（删主播名提级）；对方已认领顶级轮仍挡低档轮出发，
  eligible=False 不挡、None 仍挡；分工让对方认领轮保留。

## 删除清单（开路径删除，验收转默认开后物理删）

- maint：pause/user_stop 覆盖写单文件 `stop`（110-113/161-162 旧行号）、
  resume 无条件删 stop 拉起（166-189 旧行号）。
- watchdog：stop_info 单文件 kind 判断（324-339 旧行号）、
  handle_stuck 卡住即 force-stop（536-551 旧行号）、
  failure_rate_check 搜「强停」文字计数（724 旧行号）、
  各处 `os.path.exists(state/stop)` 单文件判断。
- coord：within=300 放大（peer_recently_checked 传参/try_scan_claim 传参）、
  认领解除顶级阻挡口径、名称简化匹配（core_match 变体后缀/截断放行、
  followed_known 空名单=False 与前缀放行）。
- grep 核实：三文件 `patrol.find_residue` 均返回 []（无 within=300 等残留字面）。

## 测试数字

新增离线测试 58 个（临时目录停令/共享文件 + 假时钟 now 参数 + 桩 adb/launch）：
- `tests/test_wired_maint.py` 16 个：关旧单文件、开双文件互不覆盖、
  维护解除不解除用户停令、用户解除不解除维护、旧任务迟到、ask_user 不写、
  三种期限口径、用户停令到期、旧单文件双向迁移、损坏不删不拉起、config 读法。
- `tests/test_wired_watchdog.py` 23 个：关旧判断、开双文件/优先级/损坏/
  维护无 deadline/过期只清维护侧、守房/收尾未完/守房损坏/停令在只记不碰、
  无响应路径一、真读不清三次路径二、列表/券/可读未知页不关、
  failure_rate 结构化计数不误数文字。
- `tests/test_wired_coord.py` 19 个：关 within 旧行为、开 119/121 秒边界、
  认领看清分开算龄、暂缓失效不挡、scan claim 120+共享认领、
  publish 合并保看清、三态资格/精确匹配、shadow/publish 标注、
  pick_divided 用户优先/撞窗档序/认领仍挡/eligible 三态。
全跑 `python3 -m unittest discover -s tests`：210 个
（改前基线 152 + 新增 58），仅 1 个既有错误
`test_bridge_offline` 导入 `bridge` 模块缺失（改前基线同样失败，非本次引入）。
其余 209 通过。

## 卡点 / 需 runner 侧配合（不属本子任务文件）

1. stopguard 接口不一致：`read_stop_files` 返回键 user/maint/legacy，
   `evaluate_stop_state` 要 user_raw/maint_raw/legacy_raw，
   WIRING-MAP 总则6 的 `evaluate_stop_state(**read_stop_files(...))` 直传会 TypeError。
   本子任务三处都显式映射；runner 侧接线同样要映射，或改 stopguard 键名统一。
2. runner 强停结构化事件：watchdog failure_rate 开时读
   `logs/force-stop-events-YYYYMMDD.jsonl` 的 close_douyin/ts_epoch 字段；
   runner 侧 decide_force_stop 落盘请写同一文件同字段，否则只数到 watchdog 的。
3. batch5 eligible 三态依赖 batch4 同开：batch5 单开时 followed_known
   仍旧口径（空名单 False、变体放行），shadow eligible 不是真三态。
   建议 loader 层同 batch3 依赖 batch2 的写法校验。
4. strict_room_key 未改精确：双台 scan_claims/冷却键靠它一致，
   一台开 batch4 一台关时键仍一致；身份判定已精确。标题别名找卡靠
   runner list_alias 完整相等（coord same_room_strict 开时只认精确/别名表）。
5. maint user-stop 开 batch2 后无期限口径会拒绝写文件（ask_user）：
   操作方须带 --duration-s/--condition/--explicit-resume 等参数，
   旧无参调用在开关开时返回 2，这是规格「没说清先问」的写死行为。
6. watchdog import 时 makedirs ../logs、../state（现行既有副作用，未改）；
   离线测试导入会在 batch-wired 上级建空目录，已清理。
7. coord publish 的 patrol_checks 需 runner 在看清/暂缓时调用
   mark_patrol_seen_clear/deferred 或 publish(patrol_checks=...)；
   只靠 recent_checks 时对方只能看到 claimed（暂缓），看不到 seen_clear。

token 量：本 Muse 这边看不到实际 token 计数，明说看不到，不估算。
