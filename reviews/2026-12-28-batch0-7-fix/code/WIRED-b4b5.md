# 第4+5批接线报告（子任务E）

日期：2026-12-28。依据 `batch-rework/WIRING-MAP.md` 第4、5批接线表+总则+删除清单、
`batch-rework/CALIBERS.md`（模糊口径定死）、
`windows-spec-20261228/spec-readback-blurfix.md`。
前置：第2+3批见 `WIRED-b2b3.md`，maint/watchdog/coord 见 `WIRED-maint.md`。

## 范围与开关语义

- 只改了：`runner.py`（6050→7310 行）、`entry.py`（524→540 行）、
  `shadow.py`（189→213 行，加 blur 类别）、新增
  `tests/test_wired_b4b5.py`（918 行）。
  `schedule.py` 未改（399 行，现有 API 已够用：prize_tier / redmi_yield_decision /
  normalize_user_reminder / pick_next_round / next_round_decision /
  same_round_decision / NoIconReentry / non_target_skip_decision /
  is_tablet_prize / count_iphone_rooms / parse_watch_minutes /
  watch_duration_decision 均已存在）。
- 未碰 maint / watchdog / coord / board / phone；未部署；未操作手机。
- 开关：`BATCH4_WIRED`、`BATCH5_WIRED`（batch4_module:445、batch5_module:449；
  原 444/448）。batch5 依赖 batch4：batch5 开而 batch4 关时按 batch5 关处理并
  alog 警告一次（与 batch3 依赖 batch2 同型）。
- 开关关 = 旧行为逐字保留（旧段原样保留在关分支）；开关开 = 新行为，
  旧段在该分支内不执行（物理删除清单见下，待验收转默认开后删）。
- 新增共享状态/工具在 runner.py:660 起（`_LogicalReadScope`、ProbeTimer /
  UnconfirmedTracker / NoIconReentry 单例与持久化、followed_status:725、
  _known_rounds:769、_queue_entry、_identity_phase 等）。

## 第4批接线点（改后行号 / 原行号）

| 项 | 改后 | 原 | 开分支行为 |
|---|---|---|---|
| 模糊判定 entry.is_blur_loading_frame | entry.py:24 | 新增 | 状态栏行（y≤60）存在 + 正文区零可读行（y>60 且文本非 X/x/×）；空帧不算模糊（OCR 故障/息屏）；右上 X 非必需；不用置信度均值、不用「加载中」文本；阈值恰为零行，不放宽 ≤2/≤3 |
| 模糊判定 shadow | shadow.py:46 CAT_BLUR、:62 is_blur_loading_frame | classify 原约 60 | 类别 `blur_loading`；判定顺序：弹窗/锁屏/登录/支付/其他弹窗/wrong/entered/list 在前，blur 次之，loading/通用不可读最后；entry_state 的 blur/loading 直通 |
| EntrySession 进房 | _entry_frame_state:5654、_try_enter_room_legacy:5683（旧环原样）、_try_enter_room_b4:5749、try_enter_room:5884 | try_enter_room:4809、_entry_frame_state:4792 | 开：entry.EntrySession 驱动，0/3/6/9 秒最多 4 点、点前 can_emit_tap、12 秒截止不点、错过时隙不补点、卡片中心/名字命中交替坐标不变；unknown/loading 补读至 25 秒；模糊双上限 min(首次模糊+10, t0+25) 只记一次；明确 list 换下一间不计数、wrong 不计数；截止后迟到 entered 不驱动、记 unknown 一次；502/OCR 故障致截止且未见模糊时 count=0。关：旧手写环逐字 |
| 身份判定 host_state | host_state:3538 | 2871 | 签名不变（same/other/unknown）。开：名牌提取不变（一行、几何内、score≥0.85），构 IdentityContext（队列目标/实际主播/列表别名/已加入身份/已付费身份）调 identity_decision：continue_same/continue_actual→same，reread_name/hold_followed_unknown→unknown，block_impostor/block_unfollowed/block_no_transfer→other。删：关注名单「信任是主播」放行、core_match/canon_room 简化兜底。comment_composer_ok:3640（原2919）开时精确名阻断他播 |
| continue_actual 记账 | handle_panel:5175 内 | 4422 | 实际主播记账、不继承抽奖/认领/加入/付费；有 expected 队列轮次 return retry_queue 保留原轮次不转移；巡逻轮次改记实际主播重新认领 |
| 身份阶段供给 | _identity_phase（660 区）、return_to:6229、_join_panel_inner | return_to:5081 | return / joining / recovering_guard / patrol 四阶段经 _ROUND 上下文供给 identity_decision |
| is_followed 三态 | followed_status:725、is_followed:1940 | is_followed:1505 | followed_status：名单空/缺失→None 未知；coord followed_known 直通；否则精确名匹配。is_followed 开时 `is True` 才算关注，未知既非关注也非明确未关注；关时旧 fail-closed 逐字。return_to 资格未知 hold 保留队列不记错过（开分支） |
| LogicalReadBudget | _ocr_once:2720、ocr:2737、ocr_region:2761、room_frame:3607、reopen_panel_verify:4354、_req request_id:2713 | ocr:2093、ocr_region:2112、room_frame:2904、reopen:3622 | 开：一次逻辑读总共 ≤2 次请求（含首次），entry.run_logical_read 驱动，旧 range(3) 不执行；ocr_region 共用同一预算；同 scope 外层即时重读共用预算，失败后同 scope 再读零请求抛预算耗尽（外层不放大 502）；成功后下一计划帧新预算；重试间隔 2 秒；EntrySession 帧读 scope 截止=补读截止；/ocr 请求在 batch4 开时也铸 request_id。entry.run_logical_read 附加返回 exception |
| 502 不增计数 / independent_failure 细化 | note_room_read_result:5467 | 4630 | 接第2批遗留：以帧 request_id 细化 independent_failure——同房同 request_id 重复失败不独立、不同帧独立；EntrySession 报 count=0（502/截止）时抑制计数。仅 batch4 开时细化，关时旧独立判定逐字。读清重置并记 ProbeTimer 进展 |
| ProbeTimer 探活 | probe_no_progress:6600；合法等待包装 wait_for_patrol_queue:2600、browse_one:6519、browse_gap_three:6527 | probe:5406、wait:1981、browse:5213/5278 | 开：首次跳变（_check_room/EntrySession）起算，合法等待扣除，无进展 ≥300 秒才查；进程启动锚点不用；读帧判无响应弹窗，守卫中只记录，entry.probe_decision 仅 close_app_unresponsive 可关；batch2 同开时还须过 _b2_decide；check-only/record-only 只记日志；复查节流 300 秒。关：batch2/旧探活路径不变 |
| UnconfirmedTracker | _post_join_record:1025、_check_room 面板失败段 | _post_join_record:651 | 持久化 `STATE_DIR/unconfirmed_tracker.json`；连续 2 轮加入未确认 → diag_shot + _alert(UNCONFIRMED_2_ROUNDS) + alog 告知，不关抖音不打断守卫，同故障不重复告警；面板打不开 streak≥2（batch4 开 batch2 关）同样诊断告警退出房间，绝不强关。关：旧强关路径不变 |
| verify_tap_diagnostic | _verify_fail_record:926 | 569 | 开：调 entry.verify_tap_diagnostic（slot/tap_xy/弹窗视图/帧路径），只诊断不移坐标不关应用；batch2 告警路径保留；双关 no-op 如旧 |
| 队列别名 / 返房卡匹配 | _queue_entry（660 区）、find_in_list:6143、return_to:6229 | find_in_list:5010、return_to:5081 | 开：列表别名≠房名时 queue_identity_record 合并入队（保留 found_at）；返房卡 return_card_matches 精确主播名或已存别名，无简化/子串，房名键兜底不用。关：旧 coord strict/房名键匹配逐字 |

## 第5批接线点（改后行号 / 原行号）

| 项 | 改后 | 原 | 开分支行为 |
|---|---|---|---|
| prize_priority 提级删除 | prize_priority:2198、is_low_value_phone:2215 | 1675 / 1685 | 开：schedule.prize_tier，未知→2（旧调用方兼容）；陈伯/陈泽/旭旭宝宝主播名提级删除（陈伯 iPad 为 tier 3 非 0）。关：旧提级/正则逐字 |
| 已知轮次供给 | _known_rounds:769 | 新增 | 标注 id/eligible/peer_claimed，永不剔除；eligible 取既有值（显式 None=未知保持未知不重算），缺键才由 followed_known/followed_status 供给；peer_claimed 取既有或 coord/注入函数 |
| 红米让位 | xiaomi_low_value_gate:2225、xiaomi_low_gate_block:2271 | 1692 / 1711 | 开：schedule.redmi_yield_decision；对方已认领的顶轮仍阻断、eligible=False 不阻断、eligible=None 仍阻断、红米自身 >120 秒不参加、同房同批当前轮排除、守卫中标记传入；认领剔除①（gate_block）仅关分支保留 |
| 认领剔除②③④删除 | first_action_prize_gate:2290、queue_patrol_eligibility:2372、conflict_top:2509 | 1728 / 1798 / 1913 | 开：三处均标注已知轮次不剔除已认领顶轮；conflict_top 已认领高档仍阻断、明确 ineligible 不阻断、未知阻断，pick_next_round(only_one) 判定；queue_patrol 过期 draw≤now（删 +20）；共享读失败仍阻断。关：旧剔除逐字 |
| 用户提醒 normalize | import_user_queue:2013、load_queue:2182 | 1569 / 1663 | 开：每条先 schedule.normalize_user_reminder；found_in_followed 三态；未知奖品存「未知待核」+prize_unknown，默认 iPhone 删除；draw>now 保留（+20 作废删除，含 load_queue 与主环 prune）；已过期 alog 告知不导入；无时间 invalid 保留快照；未在关注名单 alog 告知、票保留待确认（eligible=False），不自搜自关注；守卫中排队不打断；dedupe_user_reminders 同房同 draw 一票；已有队列升级用户来源；remaining_min 支持。关：旧环逐字（含 +20 作废与默认 iPhone） |
| pick_next_round | pick_queue:2477、主环标注 | 1897 | 开：到期过滤（有效返房提前量/认领重试/未明确未关注）保留，recover-guard 轮优先；用户提醒最高优先；only_one = 最早两到期轮间隔 <180 秒且第二轮 draw-now < join_at_s+60 操作时间，碰撞时奖品档决定，否则早开奖先行（不为等 iPhone 丢 MacBook/其他手机）；主环原地标注 eligible/peer_claimed 保对象身份。coord pick_divided 已由前置接线 schedule 化，runner prio 回调开时自然回 tier |
| 平板门 / 观看门 | handle_panel:5175 内 | 4422 | 平板：开且 is_tablet_prize 时 count_iphone_rooms(queue+COORD_SHADOW)，<5 继续、≥5 skip 记因、无整期冷却。观看：parse_watch_minutes + watch_duration_decision(required, watched, secs, operation_s=30)；面板「已达成」视为完成；watched=now−进房时刻，未知永不假设足够→skip 记因。关：旧直接 skip 逐字 |
| 差8秒 / 同轮判定 | _same_prize_for_round、handle_panel expected 不符段 | 4422 | 开：same_round_decision——同主播同奖品连续无明确换奖→join_by_page_countdown 按页面倒计时参加（差 8 秒及以上亦然），认领不继承（draw 不符清 claim 后可新建）；明确换奖/换主播/换奖品→treat_as_new_round_reevaluate return retry_queue 原队列保留；未知奖品不算明确换奖。关：旧 >5 秒一刀切 retry_queue |
| 同批去重 | dedupe_queue_entries:1984 | 1544 | 开：schedule.dedupe_same_batch（90 秒），用途分离保留 |
| 开奖后下一轮 | _check_room:5894 joined 段、stay 末帧 _LAST_STAY_FRAME | _check_room:4874 | 开：next_round_decision，删 240 秒队列限制、删新 30 秒 wait_icon（after_draw_next 等图标 0 秒）；读 stay 末帧图标否则即时 ocr_safe 一次；draw+10 无图标/信息到点离开不外推；开面板读 secs/奖品，classify_panel=target 为 eligible；next_secs≤180 且 eligible→stay_join 调 handle_panel；181+ eligible→leave_queue_return 入队离开；ineligible 离开、明确非目标记非目标；最多连开两轮。关：旧环逐字（240 限制、sleep 3、wait_icon 30） |
| NoIconReentry 共用额度 | 660 区状态/助手、_check_room 无图标段、return_to 重试段 | _check_room:4874、return_to:5081 | 持久化 `STATE_DIR/no_icon_reentry.json`，按房/轮 episode 计；首次完整 30 秒无图标→exit_reenter_once 退出重进一次（无冷却、不双计 seen）；第二次完整无图标→record_cooldown 走旧冷却；不完整观察不计；返房重试与无图标重进共用同一额度；图标找到/冷却记录后清 episode |
| 整点取消 | record_non_target:1623、handle_panel 非目标日志、return_to 期跳过段 | record_non_target:1218 | 开：non_target_skip_decision，skip_until=下一整点（非 now+3600），共享跳过/下次扫描/日志同值，其他冷却封顶整点；已排队轮次不删（队列删除段仅关分支）；board_note 入房状态与奖品变化事件；coord 发布原因写整点取消；返房已排队轮不因奖品跳过作废。关：旧 +3600/删队列/下次扫描 max 逐字 |
| coord eligible 三态供给 | coord_sync:1311、first_action_prize_gate:2290、主环 pick 标注 | coord_sync:929 | 开：shadow_peer_queue 传 followed_rooms + room_key（TypeError 回退旧调用+_known_rounds 标注）；影子未认领生成队列项带 eligible/peer_claimed；coord 本体未碰 |

## 删除清单（开分支已不执行，验收转默认开后物理删除）

1. try_enter_room 旧手写环 `_try_enter_room_legacy`（5683）及 _entry_frame_state 旧 loading 口径。
2. host_state 关注名单信任放行、core_match/canon_room 简化兜底；comment_composer_ok 旧阻断口径。
3. is_followed 旧 fail-closed 段；return_to 未知即错过段。
4. ocr 旧 range(3) 重试环；ocr_region/room_frame/reopen 旧外层重读放大段。
5. probe 旧进程启动锚点与旧强关段（batch2 关时）；面板失败旧强关段。
6. find_in_list 旧简化/子串与房名键兜底匹配；队列入队无别名记录段。
7. prize_priority 主播名提级与旧正则；is_low_value_phone 旧口径。
8. 四处认领剔除：xiaomi_low_gate_block、first_action_prize_gate、
   queue_patrol_eligibility、conflict_top 的已认领剔除段。
9. import_user_queue 旧环：+20 作废、默认 iPhone、未关注丢弃；
   load_queue 与主环 prune 的 +20 段。
10. pick_queue 旧排序段。
11. handle_panel 平板无门段、观看直接 skip 段、expected 不符 >5 秒一刀切段、
    非目标 +3600 日志段。
12. _check_room 下一轮旧环：240 秒限制、sleep 3、30 秒 wait_icon。
13. record_non_target 旧 +3600、删已排队队列、下次扫描 max 段；
    return_to 期跳过作废已排队轮段。
14. NoIcon 旧即时冷却段（开分支首次改为重进）；return_to 旧无额度重试段。

## 测试（实测数字，2026-12-28 本机运行）

新增 `tests/test_wired_b4b5.py`：AST 抽取真实 runner 函数、操作桩+假时钟，
开关关/开操作序列差异双跑，**PASS 36/36**。覆盖：batch5 依赖 batch4；
进房 0/3/6/9 节奏、unknown 补读 25、模糊双上限（首次 3 秒→约 13 退出、
迟模糊→25 封顶、模糊后 entered 计数 0）、空帧非模糊/loading 非 entered/
一行正文非模糊/shadow blur 类别、错过时隙 12 秒后不补点、迟到 entered 不驱动；
身份（名单信任删除、continue_actual 记账不继承、冒充/未关注阻断、三态 hold）；
逻辑读（总共 2 vs 3、外层不放大 2 vs 6、重试一次成功记 request_id）；
探活（合法等待扣除、无弹窗只记录 vs 旧强关、守卫中只记录、无响应非守卫关闭）；
Unconfirmed 两轮告警一次/同故障不重复/持久化重载/关不告警；
verify 只诊断无点击；independent_failure 帧 request_id；
调度门（提级删除、红米认领仍阻断/eligible False 放行/未知阻断/>120 阻断、
gate_block 关开差异、conflict_top 认领不解阻、pick 用户优先与 180 碰撞边界、
已知轮次供给不剔除）；用户提醒（未知奖品、20 秒不作废、过期、未找到留票、
重复一票、remaining_min）；handle_panel（平板 4 vs 5、观看未知 skip vs 足够参加、
差 8 秒参加 vs 旧 retry、明确换奖 retry）；NoIcon（重进一次后见图标、
第二次冷却一次、关即时冷却、共用额度）；下一轮 180 留/181 排队且
wait_icon 不调用、无 sleep 3；整点取消 14:40→15:00 队列保留 board_note
vs 关 +3600 删队列；coord shadow eligible 参数仅开时传。

全量回归（全部实测通过）：

| 测试 | 结果 |
|---|---|
| test_wired_b4b5.py | PASS 36/36 |
| test_b2.py | PASS 23/23 |
| test_b3.py | PASS 21/21 |
| test_b4.py | PASS 41/41 |
| test_b5.py | PASS 34/34 |
| test_b6.py | 通过 19/19 |
| test_b7.py | 通过 13/13 |
| test_batch1.py | 29/29 passed |
| test_wired_b2b3.py | PASS 24/24 |
| test_wired_coord.py | Ran 19 tests OK |
| test_wired_maint.py | Ran 16 tests OK |
| test_wired_watchdog.py | Ran 23 tests OK |
| test_bridge_offline.py | ALL BRIDGE OFFLINE TESTS PASSED（须 `PYTHONPATH=bridge-huawei`，与 WIRED-b2b3 记录的布局 caveat 一致） |

## 卡点 / 偏差说明

1. **schedule.py 未改**：现有 API 已满足接线需要，任务允许改但无必要改。
2. **平板门 iPhone 房计数来源**：queue + COORD_SHADOW。巡逻清单 seen 房供给
   未在 runner 内接线（无现成清单数据源传入 handle_panel），计数可能偏低，
   偏向放行平板；如需巡逻清单口径须另行供给。
3. **开奖后 draw 时刻近似**：stay 在 draw+10 返回且守卫/pj 可能已清，
   下一轮分支以 `time.time() - AFTER_DRAW_READ_S` 近似 draw 时刻算 10 秒截止。
4. **NoIcon 额度按 episode**：同房同轮（或巡逻）一次额度，图标找到或冷却
   记录后清 episode；非终身一次。
5. **逻辑读 scope 语义**：失败的 scope 内即时外层重读零请求（防 502 放大）；
   成功后的下一计划帧（wait_icon 轮询、EntrySession 下一帧）是新逻辑读、
   新预算。wait_icon 每轮询帧各 ≤2 次请求。
6. **coord 侧 +20 过滤**：shadow_peer_queue 内部若仍有 +20 过滤属 coord
   本体，本任务约束不碰 coord，runner 侧已传三态参数并标注供给。
7. 旧 AST 抽取型测试（test_batch1 / test_wired_b2b3）命名空间无新助手时，
   相关函数以 `globals().get(...)` 守卫回退旧行为；真实 runner 内助手齐全。
8. 未部署、未操作手机；真机节奏（0/3/6/9 点按、模糊帧实拍、502 注入）
   未验证，属上线前真机验收项。

## token

本 Muse 这边实际干活的 token 量看不到（无可见计量口径），不估算冒充实测。
