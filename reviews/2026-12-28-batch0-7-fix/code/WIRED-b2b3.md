# 第 2+3 批接线产出（batch-wired 隔离副本）

范围：只改 `runner.py`、`payconfirm.py`、新增 `tests/test_wired_b2b3.py`；
`stopguard.py` 未改（公开 API 已够用，见卡点 1）；未碰 maint/watchdog/coord/board/phone；
未部署、未操作手机。开关关 = 旧代码段原样执行；开关开 = 新模块路径，旧段在分支内不执行。
batch3 开而 batch2 关时按 batch3 关处理并 alog 报警（未确认守房依赖守房判定）。

文件行数：runner.py 5231 → 6050；payconfirm.py 410 → 451；stopguard.py 612（未改）；
tests/test_wired_b2b3.py 新增 661 行。

## 1. 总则接线

| 项 | 改后行 | 原行 | 说明 |
|---|---|---|---|
| loader 区（batch2–7 六个） | runner.py:388–458（batch2_module 420、batch3_module 425） | 5137–5231（文件尾、__main__ 之后） | 前移到 batch1 钩子区之后、alog 之前；尾部整段删除；import 前把 RUNNER_DIR 与 runner.py 所在目录插入 sys.path（修裸 import 静默 None）；每次调用现读 CFG，热切换即回滚 |
| 守房快照 `_guard_snapshot` | 460 | 新增 | (GUARD, [pj], load_error)，pj 损坏 → load_error=True → guard_protection 默认保护（反转旧 guarding_future 异常返回 False） |
| 停令快照 `_stop_snapshot` | 473 | 新增 | read_stop_files 键 user/maint/legacy 显式映射 *_raw 后 evaluate_stop_state（与 maint/watchdog 同映射） |
| 守房判定 `_is_guarding` | 479 | 新增 | 关 = guarding_future() 原样；开 = guard_protection(快照) |
| 页面分类 `_classify_frame` | 491 | 新增 | 直接调 shadow.classify（不依赖 batch1 影子开关）；抛错/无帧 → category=None 只记录；shadow 缺失时回落正式弹窗/列表/房内判定，其余 unknown |
| 强停 funnel `_b2_decide` | 528 | 新增 | 全部强停出口统一附守房+停令快照调 decide_force_stop，存 _LAST_FORCE_DECISION 并 alog 结构化判定 |
| 关券 funnel `_b2_coupon_decide` | 551 | 新增 | decide_coupon_handling + 上下文失败计数（只记录） |
| 核验失败记录 `_verify_fail_record` | 568 | 新增 | entry=verify，check_and_alert_only + _alert |
| 任务区 `task_area_lines/text` | 586/600 | 新增 | CALIBERS 锚点行口径：y>350 内找超级福袋/福袋奖品/福袋任务/参与条件锚点（排除超级福袋助手），锚点 y−20 以下；无锚点 = 无任务区 = 未确认；不用 panel y>350 作任务区 |
| 确认门 `_join_confirmed_gate` | 606 | 新增 | 关 = join_confirmed(panel, 全屏, lines) 原样；开 = join_confirmed_new(room, 任务区文本, task_area_lines=锚点行) |
| 账本供给 `_payment_ledger` | 618 | 新增 | pj 有账本用账本；旧行无账本但 paid_total/coin_paid_total>0 → 构造 submitted_pending_verify 账本防第二笔 |
| 按钮标注 `_annotate_payment_buttons` | 634 | 新增 | 真按钮行标 is_button；裸「确认支付」不标（标题） |
| 参加后判定 `_post_join_record` | 651 | 新增 | decide_post_join_action 后再 stay，未确认如实记 |
| 通知定性入口 `payment_notification_entry` | 668 | 新增 | ledger_apply_notification 回写 pj 账本终态；余额变化不接 |

## 2. 第 2 批接线点（2-1…2-15 / E1–E11；E12 watchdog 为另一 agent）

| # | 接线点 | 改后行 | 原行 | 开路径行为 |
|---|---|---|---|---|
| 2-1 | main 启动查停令 | 5517 | 4633 | evaluate 双文件，用户优先；can_launch=False 不启动；corrupt 另 _alert STOP_FILE_CORRUPT |
| 2-2 | main 主循环停令 | 5638–5656 | 4722/4734 | while 条件开路径去掉 stop_file exists；每轮 load_config 后停令快照，can_launch=False → _exit_reason=deadline_or_stop_file break |
| 2-3 | guarding_future 全部调用 | restore 2366、open_panel 3186 经 _is_guarding；close_popup/note/probe 旧调用只在关分支 | 1865/1991/2714/3869/3907/4562 | 开路径全换 guard_protection 快照，异常默认保护 |
| 2-4 | stay/stay_unknown cleanup_done | stay 3315、stay_unknown 4372、_finish_guard 1385 | 2843/3605/1061 | GUARD 加 cleanup_done=False；_finish_guard 证据成立后置 True 回写 pj 再清守房 |
| 2-5/3-7 | save_possibly_joined 字段 | 1312 | 1005 | 开：cleanup_done（同轮沿用、收尾回写 True）+ payment_ledger（同轮沿用/新轮 new_ledger/显式传入优先）；关：记录形状与旧版逐字相同 |
| 2-6/E1 | close_popup 无响应+关券 | 2194 | 1858 | 无响应先 decide_force_stop，close_douyin 才点关闭应用+monkey，reopen_result 存 _LAST_REOPEN，不关返回原帧不冒充无弹窗；优惠券先 decide_coupon_handling，只关券继续，失败计数只记录；13 个调用点全带 context（navigate/exit_room/enter_room/open_panel/stay/verify/stay_unknown/probe/browse） |
| 2-7/E2 | recover_app | 2397 | 2022 | 改签名 recover_app(room, decision=None)；开：无 decision/close_douyin 非 True 直接返回失败 reopen_result 零 adb；执行前复查守房+停令；删 PatrolYield 预算段；成功/异常都返回 make_reopen_result 并存 _LAST_REOPEN（重开读屏被 PatrolYield 打断也先存再上抛） |
| 2-8/E3 | navigate_to_list 连败 | 2653 | 2219–2233 | 计数保留记录；分类当前帧过 decide(entry=navigate)，命中才 recover；删 600 秒限频 |
| 2-9/E4/E5 | exit_room 关券/兜底 | 2796/2820 | 2348–2358/2366–2370 | 关券只关券继续退房循环永不强停；兜底分类过 decide(entry=exit_fallback)，不命中 alog+return ocr() |
| 2-10/E6/E7 | note_room_read_result | 4643 | 3862–3923 | 明确列表 go_next_room 不计数不关（_entry_fail_streak 清零不用）；真读不清用 dec streak 回写，满 3 独立失败关（剩 30 秒返房照关、守房中不关且计数停在 2）；check_room 后 _LAST_REOPEN 附结果日志（4758） |
| 2-11 | 关券统一 | close_popup 内 + 13 调用点 context | 各调用点 | 见 2-6；open_panel 内关券与 COUPON_SLOTS 记录保留，外层判定只决定关不关、只关一次 |
| 2-12/E9/E10 | probe_no_progress | 5417 | 4553–4596 | 5 分钟只触发检查；无响应走路径一关；无弹窗/合法等待/守房/停令只检查记录；删近轮不触发与 600 秒限频 |
| 2-13 | return_to 返房重试 | 5163 | 4323–4327 | 重试前 decide_return_retry(force 决策+_LAST_REOPEN+新旧坐标)；无新坐标绝不沿用旧 coords，remaining>120 retain 否则记错过 |
| 2-14/E8 | 开袋失败 panelfail | 4945 | 4115–4127 | decide(entry=panel_fail_2) → diag_shot（原有）+_alert PANEL_FAIL_2+exit_room，永不 recover；计数不清零、成功才清 |
| 2-15 | reopen_panel_verify 失败出口 ×3 | 3622 起三处 return None 前 | 3121/3157/3183 | _verify_fail_record 记录 check_and_alert_only，仍 return None |

## 3. 第 3 批接线点（3-1…3-11）

| # | 接线点 | 改后行 | 原行 | 开路径行为 |
|---|---|---|---|---|
| 3-1/3-2/3-3 | 参加前预检+chosen 门 | 3825/3904 | 3296–3364 | 点任何任务行前全文+task_buttons 行一次 decide_payment；do_not_click（充值/人民币/密码）绝不点报警；同屏应付额判不清不点；唯一 1 钻/1 抖币对应按钮记 pending_pay；fan_paid chosen 必须是待付同一按钮 |
| 3-4/3-5 | 点后支付段（抖币+钻石+一键支付合并） | 4029 | 3418–3507 | 一次 decide_payment；pay 才 reserve→落盘→tap 对应按钮→mark_submitted→回写账本+_alert(payment_made, submitted_pending_verify, notify_text)+alog 告诉用户房名金额；tap 抛错 mark_unknown 回写再上抛；已 reserve 同一笔直接点确认不重复 reserve，金额/币种不对应不点；无二次确认按钮 mark_submitted（CTA 即提交）；确认弹窗只读到标题不点标题；面板仍显示 CTA 应付额但无支付按钮不误停（继续核验/下一 attempt） |
| 3-6 | 额度预落盘三处 | CTA 3982、支付页 4126 | 3389/3438/3491 | ledger_reserve 先落盘（payment_ledger 随 pj），落盘失败不点；paid_total/paid_coin 同步旧字段供回滚读 |
| 3-7 | 账本落盘/读回 | save 1312、_payment_ledger 618 | 1005–1042 | 见上；旧行无账本以 paid totals 构造已提交账本 |
| 3-8 | 确认判定两处+handle_panel | 3870/4285/4444 | 3311/3529/3672/3675 | 全走 _join_confirmed_gate 任务区锚点口径；full2 只作日志；未确认日志换 decide reason+任务区文本，panel_pending_tasks 否决不叠加；handle_panel 单句已参加捷径开路径删除 |
| 3-9 | 购物粉丝团大按钮 | task_buttons 3402（标注 3427 起）、chosen 门 3907 | 2957–3025 | task_buttons 给任务行标 area=task_row、底部 CTA 标 area=bottom_cta+is_button；CALIBERS 标注规则：全标签（含并关注/并点亮）+无同行状态标记+（任务行下方>15px 或居中底部 \|x−360\|≤0.17×720 且 y≥0.80×1560，同行碎片先合并）才标；点 fan_shop 前过 decide_shopping_fan_click，只认标注，无标注不点记未确认守房 |
| 3-10 | 参加后核验守房 | _post_join_record 651，调用 3798/3877/3913/4273/4298/4320/4455 | 3102–3188/3508–3557/2843 | 核验结果过 decide_post_join_action 再 stay；未确认 confirmed=False 如实报、守到 draw+10（stay 原有）；reopen 失败 readable=False 记录 |
| 3-11 | 通知定性入口 | 668 | 无 | payment_notification_entry(outcome, room) 回写账本终态；无通知停 submitted_pending_verify/unknown；余额不接 |
| payconfirm | 两句 y 差 | payconfirm.py:334 _both_sentences_close、346 decide_join_confirmation 新增 task_area_lines 参数 | 334 | 任务区两句须同行或相邻行 \|Δy\|≤60，远距离拼凑不算；不传 lines 时旧文本判定不变（test_b3 不回归） |
| payconfirm | 购物只认标注 | payconfirm.py:396 decide_shopping_fan_click | 374 | 候选须 area=bottom_cta 或 _join_kind=fan_shop 且全标签（并关注/并点亮）；无标注纯文本返回 None；多候选 y 差≤15 去重后取 y 最大（底部大按钮） |

## 4. 旧路径删除清单（开路径不执行；验收后开关转默认开时物理删除）

第 2 批：
- 文件尾 loader 整段（原 5137–5231）已物理删除并前移。
- main 单文件 stop exists 启动判断（原 4633）与主循环 stop_file exists 条件（原 4722/4734）。
- guarding_future 全部调用（原 1865/1991/2714/3869/3907/4562）及异常返回 False 口径；函数体保留给关路径。
- recover_app PatrolYield 预算段（原 2023–2025）与无返回值。
- navigate 600 秒限频（原 2226–2229）与无条件强停。
- exit_room 关券失败计数强停整段（原 2349–2356）、退房兜底无条件 recover（原 2366）。
- note 明确列表计数强停整段（原 3867–3894）、60 秒/近轮延后两段（原 3872–3881、3911–3917）、_entry_fail_streak 计数口径。
- probe 近轮不触发（原 4564）、5 分钟无弹窗强停段（原 4586–4596）、两处 600 秒限频。
- return_to 沿用旧 coords 回落（原 4326）。
- panelfail 强停段与 _panel_last_force 限频（原 4119–4126、2179）。

第 3 批：
- diamond_fee/coin_fee/payment_decision 在付款路径的全部调用（原 3046/3049、3343–3357、3419/3429、3456/3485）；函数体保留给关路径。
- fan_paid_cta_decision 判定逻辑（原 3042–3052）与 chosen 分段门（原 3347–3364）；fan_diamond_confirm 金额判定（原 3054–3065，开路径按钮定位直接用支付按钮行）。
- 抖币段取额/双额/门判断（原 3419–3436）、钻石段取额/门/同笔手工核对（原 3456–3490）。
- 旧 confirmed 记法两处（原 3481/3499）、submitted 记法（原 3446）、submitted_by_fan_cta（原 3504–3505）：开路径统一 submitted_pending_verify + notify_text。
- 以 paid_total 累加代替账本状态的记法（原 3389–3397/3438–3443/3491–3496）：开路径账本状态为准，旧字段只同步供回滚读。
- join_confirmed 全部旧口径（原 3190–3219：三人替代说法、全屏已参与/参与成功捷径、单句确认、会员形态）与 panel_pending_tasks 否决叠加（原 3200/3208/3211/3217/3548 调用）；handle_panel 单句已参加捷径（原 3672/3675）；task_buttons 单句吞按钮（原 2950「任务已完成或等待开奖即返回 []」开路径改任务区两句齐全才无按钮）。

## 5. 测试（实际数字）

新增 `tests/test_wired_b2b3.py`：AST 抽取真实 runner 函数 + ops 桩
（tap/key/adb/ocr/alert/save/stay 记录序列）+ 假时钟，同一帧序列关/开双跑断言差异只在预期处。
24 个用例全过：loader 路径与 b3 依赖 b2、守房损坏默认保护、双停令文件与损坏、
无响应守房关静默/开只记录、清理后双开都关、列表 3 次旧强停/新去下一间、
真读不清 3 次返房剩 30 秒旧延后/新关、守房中不关、关券失败旧强停/新永不、
停令下关券只记录、panelfail 旧强停/新只报警、probe 无弹窗旧强停/新只检查、
probe 无响应路径一、navigate 3 败旧强停/新分类不关、recover 无 decision 拦截、
return_to 旧坐标旧复用/新 retain、fan_paid 全流程账本顺序
（reserve 落盘→CTA tap→确认 tap→submitted 落盘）与状态记法差异、
只有余额旧付/新不付、充值页不点、聊天两句旧确认/新不确认、任务区锚点与 y 差与否定词与超级福袋助手排除、
三人替代说法旧确认/新不确认、购物大按钮只认标注、save 字段只在开时出现且账本携带。

全量回归（本机实际跑）：
- test_wired_b2b3.py：PASS 24/24
- test_b2.py：PASS 23/23；test_b3.py：PASS 21/21；test_b4.py：PASS 41/41；
  test_b5.py：PASS 34/34；test_b6.py：PASS 19/19；test_b7.py：PASS 13/13
- test_batch1.py：29/29 passed
- test_bridge_offline.py：根目录布局下直接跑 ModuleNotFoundError: bridge（既有路径问题，
  bridge.py 在 bridge-huawei/ 下）；PYTHONPATH=bridge-huawei 跑 ALL BRIDGE OFFLINE TESTS PASSED。
  未改该测试（不在本子任务范围）。
- 交叉：test_wired_coord.py 19 OK、test_wired_watchdog.py 23 OK（另一 agent 的测试，未受影响）。

测试中抓到并已修的真 bug：read_stop_files 返回键 user/maint/legacy 与
evaluate_stop_state 参数 *_raw 不匹配，WIRING-MAP 写的 `evaluate(**read_stop_files(...))`
会 TypeError；runner 侧显式映射（与 maint/watchdog 已有映射一致），stopguard 未改。

## 6. 卡点 / 偏差说明

1. stopguard.py 未改：decide_force_stop/decide_coupon_handling/guard_protection 现行 API
   已覆盖全部出口；read_stop_files 键名问题在 runner 映射解决，避免动 maint/watchdog 已依赖的键名。
2. fan_diamond_confirm 开路径未保留作按钮定位：支付按钮行直接从帧行筛选标注，
   与其定位结果等价（确认并不再提醒行）；金额判定全走 decide_payment。
3. note_room_read_result 的 independent_failure：每次 check_room 完成尝试记一次独立失败
   （非同帧复读）；帧 request_id 未透传到此层，同房同故障复读的细分等第 4 批逻辑读预算接线时再细化。
4. 购物大按钮居中底部几何用 720×1560 实测常数（GEO_DEFAULT 无宽高键）；
   双台步帧复核比例属 CALIBERS 残留校准项，判定结构不变。
5. main 主循环停令检查在守房恢复之前 break，与旧 stop_file while 条件语义一致
   （守房中 stay 本身阻塞到 draw+10，退出段 restore_original 守房时自跳过）。
6. token 量：看不到本 Muse 这边实际干活的 token 量，明说看不到，不估算。
