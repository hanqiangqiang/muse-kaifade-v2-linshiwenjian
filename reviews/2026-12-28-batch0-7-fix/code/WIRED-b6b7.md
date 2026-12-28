# 第6+7批 runner 侧接线报告（子任务I，最后一批接线）

日期：2026-12-28。依据 `batch-rework/WIRING-MAP.md` 第6、7批接线表+删除清单、
`batch-rework/CALIBERS.md` 6.2 全停口径（明确非 iPhone 即停本小时新巡，
MacBook/平板/其他手机都触发，队列保留返房，推翻 patrol 现行仅非可抽默认）、
规格 `windows-spec-20261228/spec-readback-blurfix.md` 6.1/6.2/6.3/7.1。
前置：runner 已接 2-5 批（WIRED-b2b3/b4b5）、coord 已接去重120+patrol_checks
（WIRED-maint）、看板/phone 已接（WIRED-board，brushboard 已小补）。

## 范围与开关语义

- 只改了：`runner.py`（7310→8343 行）、`patrol.py`（495→588 行）、
  `brushboard.py`（433→446 行，小补），新增
  `tests/test_wired_b6b7.py`（23 例）。未碰 maint/watchdog/coord/board/phone；
  未部署；未操作手机。
- 开关：`batch6_enabled`→patrol、`batch7_enabled`→brushboard
  （loader 原 468/472，热读 CFG）。开关关 = 旧行为逐字保留（旧段原样在关分支）；
  开关开 = 新行为，旧段在该分支内不执行（物理删除清单见下，待验收转默认开后删）。
  不留决策接口/待接入。
- 新增助手层在 runner.py:477 起（清单/门/去重/刷视频状态单例与落盘、
  选房、结果映射、对方同步、看板字段写入、刷视频计时/决策）。
  状态落盘：`patrol_checklist.json`、`non_iphone_gate.json`、
  `peer_dedup.json`、`brush_state.json`（STATE_DIR，`_atomic_json`）；
  读失败按模块默认（清单从空轮重建、门从 room_state 看板字段回导入、
  刷视频从旧 browse 计时种子迁移）。

## patrol.py 全停口径改动（CALIBERS 4.4）

- `prize_category(text, room=None)` 重写：只看奖品段、先剥配件段；
  iPhone=`iPhone|苹果(1[678]|Duo|Air|手机)`（苹果18 不漏、裸苹果判不出不触发）；
  三人房会员红包→iphone 不触发，但三人房明确具体产品（洗衣液等）照触发；
  MacBook/平板（含 N 英寸…平）/其他手机（品牌+型号或手机(?!壳)）/明确产品词表
  → 各类别触发；折扣满减页、没读清、判不出 → None 不触发（未知不冒充
  other_product，修旧版一切未知归 other_product 的误触发）。
- `NonIPhoneHourGate.record_prize`：删可抽豁免，明确非 iPhone 全触发，
  不看当下可抽性（红米被让位拦、平板供给≥5 跳过、MacBook 撞轮让位都触发）；
  同小时重复只刷新、until 恒下个整点。`drawable` 参数保留兼容但不再决定触发。
  新增 `record_stop`（对方共享导入）、`stop_record`、
  `note_iphone_after_stop`+`missed_iphone_count`（CALIBERS 4.5 代价计数）。
- `PatrolChecklist.apply_peer`：认领/暂缓带冷却到期（认领失效回待看）、
  漏点只被对方看清改写；`next_room` 暂缓无冷却 2 分钟后重试不打转；
  条目加 `peer_deferred_at`/`prize`（平板门 iPhone 房计数供给）。

## 第6批接线点（改后行号 / 原行号）

| 项 | 改后 | 原 | 开分支行为 |
|---|---|---|---|
| 主循环选房 | main:8171-8180 分支、`_patrol_main_b6`:1029、`_pick_patrol_candidate_b6`:974 | main 7148-7252 逐间过滤 | 开：清单选房替代扫一屏挑第一间；关：旧过滤/trio 翻屏/420/600 逐字。轮开始回顶部下拉刷新一次建清单，轮中回列表只 merge_screen 并入不刷新不重头；只入已关注（未关注不入清单）；下方房靠翻屏 merge 列全（每轮翻屏预算 12 屏，整遍完成/冷却等待前先翻屏并入再判定）；底行 ay>1380 翻屏后仍够不到记漏点 bottom_row_unreachable，不在屏记 not_on_screen |
| 待看/已看/暂缓/漏点 | `_patrol_mark_result`:901、check_room:6506 包装处映射 | check_room:5607 | joined/joined_unknown/queued/nobag/skip/fail/already/readonly/retry_queue→已看；skip_claimed/patrol_deadline/gap_pause/low_gate_deferred→暂缓（原因=result 必填+重试时刻）；ui_unresolved/ui_unresolved_list/wrong_room/room_blocked/panelfail/未知→漏点（原因必填）。每次标记落盘+alog 四数对账（应看=已看+暂缓+漏点+待看，reconciled 校验） |
| 暂缓原因/冷却后面 | `_patrol_defer_blockers`:838 | 主循环过滤 7165-7186 | 选房前逐间判阻断并记暂缓原因+到期：skip_room、yield_suppress、non_iphone_this_hour、cooldown（room_next_scan，封顶整点）、peer_cooldown、对方 prize_skip→non_iphone_this_hour、queued_far_round、peer_claimed_unseen；冷却房排其余待看之后，只剩冷却→wait_cooldown 合法等待（probe legit_wait+wait_for_patrol_queue，单次≤60 秒轮询并入新房）；只剩 >900 秒长暂缓→本轮收尾记四数，下轮刷新重查已看房不被一间冷却拖住 |
| 跨强停落盘续看 | `_patrol_checklist` 助手层、_save_patrol_state | 无 | 清单/门/去重每次状态变化落盘，启动 load 恢复续看不重头；清单损坏从空轮重建不阻塞；轮龄 >1 小时视为过期新轮刷新 |
| 守房中断续巡 | `_patrol_interrupt_for_guard`/`_patrol_resume_after_guard` 助手层；main 守房恢复/队列返房/patrol_deadline 处调用 | 无 | 巡中 joined 或队列到返房时刻→interrupt_for_guard 落盘，守完 resume 接着巡不重头；空扫原因 guard_interrupt |
| 对方认领/看清/暂缓/失效 | `_patrol_apply_peer`:672、coord_publish:2066、coord_sync:2111、_check_room:6815-6830 | coord_publish:1301、coord_sync:1311、try_scan_claim:5911 | coord_sync 后对方 patrol_checks 同步进清单+PeerDedup：认领未看清只暂缓、看清共享才算本台已看（source=peer）、对方暂缓不算已看、认领 120 秒失效回待看，四者分开记时。本台进房认领调 `mark_patrol_claimed`，结果分别调 `mark_patrol_seen_clear`/`mark_patrol_deferred`，漏点另调 `expire_patrol_claim` 释放认领。coord_publish 带 patrol_checks（本台已看/暂缓）+ prize_skips（门停巡记录 room_key→until 双台共享，对方导入门同样只停新巡） |
| within 300→120 两处 | _check_room:6815、_patrol_defer_blockers 内 peer_recently_checked(within=120)+PeerDedup.decision | 5911 `_within=300`、7179 within=300 | 开：两处都 120，认领/看清分开算龄，暂缓/失效不挡；关：两处 300 旧行为 |
| 空扫五原因 | _patrol_main_b6 + main 空列表/非列表分支 8136/8156 | 7125 空列表 trio 翻屏 | nobody_live（暂未开播等 60 秒，不翻屏找三人）、not_read_clear（刷新/翻屏后列表没读清、暂缓原因 not_read_clear）、guard_interrupt、round_complete、no_room_to_go（只剩冷却/暂缓）逐例 alog empty_reason+四数 |
| 删分档残留 | load_room_state:2359、no_icon_cooldown_s:2417、icon_wait_for:6347、main:7833 清配置键、eff 日志 7748 | load_room_state:1552 种子、no_icon:1580、icon_wait:5452 | 开：启动 clean_legacy_state 清配置分档名单键+已存状态（琦儿种子隔离条目整删、其余房只删分档字段保留正常冷却），不再种种子；琦儿无图标冷却 480/900 各房同（删 3600 限次）；等图标统一 30 秒延长 0（patrol 来源）；visited_at 只留记录不作过滤（删 420/600）；trio 晚间翻屏开分支不执行，下方房靠清单翻屏。关：种子/3600/420/600/trio 逐字 |
| 6.2 全停触发 | handle_panel:6048 奖品读清处、record_non_target:2473、record_target_prize:2456 | handle_panel:5175、record_non_target:1623 | 面板奖品段明确读清那一刻触发（列表标题不触发）：target 的 MacBook/其他手机/平板与 nontarget 明确产品都停本小时新巡；折扣/不确定不触发；已参加轮同样记录后守完。record_non_target 与 6.2 共用同一停巡记录：skip_until=下个整点（非 +3600）、next_scan 封顶整点、永不删已排队（旧删队列段开分支不执行）、三人房明确产品照触发。整点解除后仍查时段规则（can_new_patrol period）；用户点名房选房豁免、同间下一轮靠队列返房不受影响；其他冷却 cap_cooldown_until 不延过整点 |
| 队列保留返房 | return_to:7142 | return_to:6229 奖品跳过作废段 | 开：queue_action 判定已排队照常返房/已参加守完并 alog，period_skip 作废段不执行（batch5 或 batch6 任一开都不作废）；关且 batch5 关：旧作废逐字。董先生 iPad 回放（00:19 触发停巡+记队列、00:26 返房）测试覆盖 |
| 看板标注字段对齐 | `_write_non_iphone_board_fields` 助手层 | record_non_target period_skip_* | 与看板侧（WIRED-board 卡点4）对齐双写：`non_iphone_category`（MacBook/平板/其他手机/具体产品名）、`non_iphone_until`（ISO）、`non_iphone_prize`、`non_iphone_at`、`board_note`「本小时奖品X，停巡到HH:MM」，同时 `period_skip_until`（epoch）/`period_skip_product`/`period_skip_at` 同值兜底，prize_change 事件带 skip_until+board_note；停巡过期后 load/record_target 清理过期标注字段，看板不把上小时停巡当当前 |
| 平板门计数供给 | handle_panel 平板段 | WIRED-b4b5 卡点2 | iPhone 房计数 = queue+COORD_SHADOW+清单已看房（prize 供给），双台去重；平板供给≥5 跳过时停巡照触发（类别已读清） |

## 第7批 runner 侧接线点（改后 / 原）

| 项 | 改后 | 原 | 开分支行为 |
|---|---|---|---|
| 时段决策 | gap_browse_slot:178、gap_browse_due、_brush_decide:1232 | gap_browse_slot:178 含夜窗 | 开：刷视频决策只走 brushboard period_mode/decide_brush；01:30-03:00 night_standby 不刷（01:30/02:00/02:30 都不开始，夜窗槽=None 修凌晨实刷）、03:00 后 organize 不刷不拉起抽奖、15:00-20:00 afternoon、其余 golden。in_gap_window/gap_gate 抽奖时段门本身不变 |
| 下午刷 | main gap_wait 分支 7896 起、browse_gap_three:7464(count/deadline)、_browse_gap_three_inner:7381 | main 6952-6965 gap_browse_state、browse_gap_three:6527 固定 3 个 | 开：decide_brush 给 count=本槽剩余（3-已刷只补剩余），按 count 刷、槽截止 deadline 停（20:00 停、旧槽不堆积不记到新槽），刷成/失败回写 BrushState 落盘，失败 5 分钟后同槽只补剩余；仅华为（decide 内判定），CFG gap_browse 总开关保留。关：gap_browse_state.json last_slot/retry_at/last_count 旧写法逐字 |
| 黄金刷 | _brush_tick:1213、_brush_state:1166、main 黄金分支 8056 起、启动读回 7818 | main 7071-7092 next_browse_at 手工推进、COORD.browse_stagger | 开：黄金时段抽奖时长累计 add_golden_drawing_time（主循环每轮 tick，守房时长计入、单次间隔封顶 900 秒防进程间隔误计，夜/下午/整理不累计），满 1 小时挣 1 个；decide_brush brush_golden/defer_guard（守房不打断开奖后执行）、队列临近开奖延后、双台错开由 stagger_offset_s 确定性 600 秒写进 due_at（替代 COORD.browse_stagger）、刷成 record_golden_done 落盘、失败待刷保留 10 分钟后补；BrushState 跨重启落盘，首次迁移种子读旧 browse_state 逾期/已累计与 gap 槽已刷数不丢失；gap/organize 恢复不再重置计时。关：next_browse_at/browse_state.json/COORD 错开旧路径逐字 |
| brushboard 小补 | brushboard.py BrushState/下午槽截止 | 433 行 | golden_last_done_at 落盘字段、afternoon_slot_end_epoch 槽截止；decide_brush/period_mode 语义不变（test_b7 13/13 不变） |

## 删除清单（开分支已不执行，验收转默认开后物理删除）

1. 主循环逐间过滤挑第一间段（原 7165-7252：a_rooms 名单、420/600 visited
   冷却、within=300、底行跳过、无候选扫一屏翻屏等待）。
2. trio 特殊翻屏：trio_scan_due/scan_for_trio 两处调用（空列表+选房前）与函数体。
3. a_rooms 默认名单（原 77-80）与使用处；QIER_HOURLY_ROOMS（原 1379）、
   load_room_state 琦儿种子（原 1558-1566）、no_icon 琦儿 3600 段。
4. within=300 两处（原 5911、7179）。
5. record_non_target 删已排队队列段（原 1668-1673）与 +3600 段；
   return_to 奖品跳过作废已排队段（原 6252-6265，batch5/6 开均不执行）。
6. 刷视频旧路径：gap_browse_state 读写与 last_count/retry 写法
   （原 194-202、6952-6965）、next_browse_at 手工推进
   （原 6875、6983、7005、7088-7092）、COORD.browse_stagger 调用、
   gap_browse 夜窗返回槽/到期路径。
7. grep 残留核实：runner.py 中 find_residue 标记只剩关分支旧段
   （a_rooms:77/8179、QIER:2186/2397/2425、种子:2402、
   trio_scan_due:5368/8142/8183、scan_for_trio:7110/8144/8187、
   within=300:8210），开路径新代码无残留字面；转默认开时按上表物理删。

## 测试（实测数字，2026-12-28 本机运行）

新增 `tests/test_wired_b6b7.py`：AST 抽取真实 runner 函数、操作桩+假时钟，
开关关/开操作序列差异双跑，**PASS 23/23**。覆盖：刷新一次建清单/轮中
merge 不重头/翻屏并入下方房/只入已关注/四数对账；冷却房排后+合法等待+
到期再巡；守房中断落盘续巡不重头（重载清单）；结果映射已看/暂缓原因/
漏点+coord 三种标记分开；对方认领暂缓/看清已看/暂缓/失效回待看+
去重 120 边界；空扫五原因；全停四类别（MacBook/红米/iPad/电瓶车）
触发+队列保留+看板双字段+整点解除+时段规则+点名豁免；iPhone/苹果18/
三人会员红包/折扣/未知/裸苹果不触发；handle_panel MacBook 记队列+停巡+
选房暂缓、平板供给≥5 跳过仍停巡、折扣/不确定/iPhone 不停；
record_non_target 关删队列+3600 vs 开保留+整点；董先生 iPad 回放
关作废 vs 开返房；琦儿冷却关 3600 vs 开 480/900、等图标 30；
load_room_state 开清残留保冷却 vs 关种种子；scan claim within
关 300 vs 开 120、peer_recently_checked 开 120；coord_publish
patrol_checks+prize_skips；刷视频夜窗槽关有 vs 开无、01:30/02:00/02:30
不刷、下午只补剩余跨重启、20:00 停、小米下午不刷、黄金 tick 满
1 小时/守房 defer/跨重启待刷/双台错开 600/夜不累计、browse_gap
开 count=1 vs 关 3 个、夜内层拒绝、旧计时种子迁移。

全量回归（全部实测）：

| 测试 | 结果 |
|---|---|
| test_wired_b6b7.py | PASS 23/23 |
| test_b2.py / test_b3.py / test_b4.py / test_b5.py | PASS 23/23、21/21、41/41、34/34 |
| test_b6.py | 通过 18/19（1 例旧口径失效，见卡点1） |
| test_b7.py | 通过 13/13 |
| test_batch1.py | 29/29 passed |
| test_wired_b2b3.py / test_wired_b4b5.py | PASS 24/24、36/36 |
| test_wired_board.py / coord / maint / watchdog | Ran 9/19/16/23 OK |
| test_bridge_offline.py | ALL PASSED（须 PYTHONPATH=bridge-huawei，同前批 caveat） |
| unittest discover 全量 | Ran 302 tests，failures=1（test_b6 旧口径）+ errors=1（bridge 导入布局，既有） |

## 卡点 / 偏差说明

1. **test_b6.py 旧用例与全停口径冲突**：`test_drawable_categories_not_stopped`
   断言 MacBook/其他手机/平板不触发，正是 CALIBERS 4.4.3 要求反转的用例；
   本任务约束只许新增 test_wired_b6b7.py、不能改 test_b6.py，故该例
   按新口径必然失败（18/19）。新口径已在 test_wired_b6b7 全覆盖；
   请后续把 test_b6 该例反转（董先生回放例已兼容：drawable 参数保留忽略）。
2. **清单房名与主播名别名**：清单以列表卡片名为键、门以面板主播名为键，
   room_key 变体可对齐，标题别名与主播名差异大时停巡/暂缓可能对不上
   （与队列 list_alias 同一既有问题）；身份判定仍认名片主播名。
3. **轮次节奏**：清单整遍完成且翻屏列全后，短轮（<120 秒）合法等待
   补足再刷新新轮；只剩 >900 秒长暂缓时收尾开新轮重查已看房。
   真机一轮时长/翻屏屏数未验证，属上线前真机验收项。
4. **黄金计时口径**：主循环 tick 累计黄金时段墙钟（含守房/巡房/等待），
   单次间隔封顶 900 秒；进程停机期间不累计（重启 tick 锚重置），
   已挣待刷与已累计落盘不丢。与旧 browse_due 墙钟口径的差异如实记录。
5. **下午刷失败重试**：失败后 5 分钟同槽只补剩余（旧 retry_at 口径保留），
   槽截止后不补旧槽。
6. 未部署、未操作手机；真机刷新/翻屏节奏、双台 patrol_checks 互通、
   01:30 夜窗与 15:00 下午槽真机边界未验证，属上线前真机验收项。

## token

本 Muse 这边实际干活的 token 量看不到（无可见计量口径），不估算冒充实测。
