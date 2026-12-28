# REPORT-wired — 第2–7批返工接线总报告（隔离副本，未部署）

日期：2026-12-28。隔离副本：本地 `~/workspace/batch-wired/`，Windows 隔离 `C:\fudai\batch-wired\`（同步读回见 §8）。
未部署、未操作手机、未重启运行程序、未碰运行目录、未运行任何 deploy/launch 脚本（deploy_spin.ps1 未运行）。
真实一轮未验证，不称修好。规格：《完整实施规格-合并版-20261228.md》1211 行。

打回四项处置：①每批接进真实调用点、旧路径开分支删除；②maint/watchdog/coord/看板/phone-state/bridge 双份基于 Windows live 现行版纳入一起改；
③旧日志原始记录真回放、缺失标 unknown；④待定口径按规格+截图定死，无需问强韩。
残留 grep：代码内无决策接口/待接入（仅 WIRED-*.md 中「不留决策接口/待接入」字样）。

开关语义（全批一致）：`batchN_enabled` 现读 config，默认关；关 = 旧行为逐字保留（旧段原样在关分支），
开 = 新行为，旧段在开分支内不执行（删除清单即开路径不执行段，验收转默认开后物理删除）。
依赖：batch3 依赖 batch2、batch5 依赖 batch4（依赖关时本批按关处理并 alog 警告）。

## 1. 来源现行文件与哈希（SOURCES-live.md 全表）

2026-12-28 17:53–17:56 自 Windows 只读拉取，逐文件 SHA256 与 Windows 侧一致。关键来源：

| 文件 | Windows 来源 | 行数 | SHA256 前16 |
|---|---|---:|---|
| runner.py | `C:\fudai\runner\runner.py`（小米磁盘同哈希） | 4961 | cf09f21aa5d43e00 |
| maint.py | `C:\fudai\runner\maint.py` | 228 | 920ee92347c95f43 |
| watchdog.py | `C:\fudai\runner\watchdog.py` | 979 | 103d0f08fab95342 |
| coord.py | `C:\fudai\runner\coord.py` | 534 | 6f0e9e5c6973abf1 |
| bridge.py 华为 | `C:\fudai\github-repo\windows-bridge\bridge.py` | 443 | 670788448799dda0 |
| bridge.py 小米 | `C:\fudai-xiaomi\bridge\bridge.py` | 443 | b2782a8de1273350 |
| board_preprocess.py | `C:\fudai-board\board_preprocess.py` | 780 | 491a2511e5702be6 |
| board_server.py | `C:\fudai-board\board_server.py` | 1379 | 027f9b5e24bee5bc |
| board_guard.py | `C:\fudai-board\board_guard.py` | 162 | dde752f588f044b0 |
| qwen_suggest.py | `C:\fudai-board\qwen_suggest.py`（未改） | 72 | ee6f86b9de8f4421 |
| phone-state.sh | `C:\fudai\state\phone-state.sh` | 34 | 4e9c8347b11b9203 |
| heartbeat-phone.sh | `C:\fudai\state\heartbeat-phone.sh` | 57 | c5ef6bfd9f369931 |

依赖一并拉：config_check/device_lock/log_throttle/browse/ocrpage/launch_runner（只拉未运行）、
display_profile（仅小米有，华为靠 try/import 置 None，华为现行加载方式 unknown）。
凭证文件未拉未读原文（config.json 双台、token.txt）；代码内凭证/标识行只报行号不抄值（见 SOURCES-live.md）。
改后行数：runner 8343、maint 405、watchdog 1260、coord 816、board_preprocess 1086、board_server 1668、
board_guard 184、phone-state 66、heartbeat 89；模块 stopguard 612、payconfirm 451、entry 540、schedule 399、
patrol 588、brushboard 446、shadow 213、stepframe 469、events 350。
bridge-huawei 改后哈希 5b2220f8…（第1批步帧版）；bridge-xiaomi 仍 b2782a8d…（未改，部署时双台同改、差异仍端口/序列号两行）。

## 2. 每批接线点（改后行号，明细见各 WIRED-*.md 全表）

### 第2批 停令/守房/强停（WIRED-b2b3.md §1–2）
总则：loader 区 runner.py:388–458（前移、尾部删除）、守房快照 460、停令快照 473、`_is_guarding` 479、
页面分类 491、强停 funnel `_b2_decide` 528、关券 funnel 551、核验失败记录 568。
接线：main 启动查停令 5517、主循环停令 5638–5656、guarding_future 全部调用换快照（restore 2366、open_panel 3186）、
cleanup_done（stay 3315、stay_unknown 4372、_finish_guard 1385）、save_possibly_joined 1312、
close_popup 无响应+关券 2194（13 调用点全带 context）、recover_app 2397（无 decision 零 adb）、
navigate 连败 2653、exit_room 关券/兜底 2796/2820、note_room_read_result 4643、probe 5417、
return_to 5163、panelfail 4945、reopen_panel_verify 失败出口 3622 起三处。

### 第3批 付款与确认（WIRED-b2b3.md §3）
任务区锚点 586/600、确认门 606、账本供给 618、按钮标注 634、参加后判定 651、通知定性入口 668；
参加前预检+chosen 门 3825/3904、点后支付段合并 4029、额度预落盘 CTA 3982/支付页 4126、
确认判定 3870/4285/4444 全走任务区门、购物大按钮 task_buttons 3402（标注 3427 起）+chosen 门 3907、
参加后核验 3798/3877/3913/4273/4298/4320/4455；payconfirm.py:334 两句 y 差、:396 购物只认标注。

### 第4批 进房/身份/读屏/探活（WIRED-b4b5.md）
模糊判定 entry.py:24、shadow.py:46/62；EntrySession：_entry_frame_state 5654、旧环 5683、新环 5749、
try_enter_room 5884（0/3/6/9 最多4点、12秒截止、补读25秒、模糊双上限只记一次）；
host_state 3538 身份四分、comment_composer_ok 3640、continue_actual 记账 handle_panel:5175、
followed_status 725/is_followed 1940 三态；逻辑读预算 _ocr_once 2720/ocr 2737/ocr_region 2761/
room_frame 3607/reopen 4354（总共≤2次、502不增计数、request_id 细化 independent_failure note 5467）；
ProbeTimer probe 6600+合法等待包装 2600/6519/6527；UnconfirmedTracker _post_join_record 1025；
verify 诊断 926；队列别名/find_in_list 6143/return_to 6229 精确匹配。

### 第5批 轮次/资格/提醒/调度（WIRED-b4b5.md）
prize_priority 2198 删提级、_known_rounds 769、红米让位 2225/2271、认领剔除删三处 2290/2372/2509、
用户提醒 normalize import_user_queue 2013/load_queue 2182、pick_queue 2477、平板/观看门 handle_panel:5175、
差8秒 same_round、dedupe 1984、开奖后下一轮 _check_room 5894（180留/181排队）、
NoIconReentry 共用额度、整点取消 record_non_target 1623、coord eligible 三态供给 coord_sync 1311。

### 第6批 巡房/去重/删分档（WIRED-b6b7.md）
patrol.py 全停口径重写（prize_category/NonIPhoneHourGate/apply_peer）；主循环选房 main:8171-8180、
_patrol_main_b6 1029、_pick_patrol_candidate_b6 974（刷新一次建清单、只入已关注、翻屏 merge）；
结果映射 _patrol_mark_result 901/check_room 6506、四数对账；暂缓阻断 _patrol_defer_blockers 838；
跨强停落盘续看、守房中断续巡；对方同步 _patrol_apply_peer 672/coord_publish 2066/coord_sync 2111/
_check_room 6815-6830；within 300→120 两处；空扫五原因 main 8136/8156；
删分档 load_room_state 2359/no_icon 2417/icon_wait 6347/main 7833；6.2 全停触发 handle_panel 6048/
record_non_target 2473/record_target_prize 2456；队列保留 return_to 7142；看板字段双写；平板门计数供给。

### 第7批 刷视频与看板（WIRED-b6b7.md + WIRED-board.md）
runner 侧：时段决策 gap_browse_slot 178/_brush_decide 1232、下午刷 main 7896/browse_gap_three 7464、
黄金刷 _brush_tick 1213/_brush_state 1166/main 8056/启动读回 7818（满1小时1个、守房 defer、双台错开600秒、跨重启落盘）。
看板：preprocess 开关 37-67、未确认不放图 191、confirmed_rounds 222、_score_b7 313、_merge_b7 349、
merge_and_score 426、6.2 标注 500/551、全列 569/696、_day_summary_b7 753、缓存失效 768、
_overrides_union 855、apply_overrides 887；server 开关 26-96、_today_rounds_b7 280、缓存键含修订摘要 490、
页面 JS 全列/三套数字/停更>180红字；guard _recompute 43/validate 67。
phone 两脚本 batch7-fields 段（phone-state:61、heartbeat:84 拼 fg_app/storage_free_mb，失败 unknown，旧字段不丢）。

### maint/watchdog/coord（WIRED-maint.md）
maint：开关/loader 37-58、停令映射 59-67、迁移/执行计划 69-115、pause 184（只写维护文件）、
user_stop 260（ask_user 不写返回2）、resume 307（只解本侧、损坏不拉起）。
watchdog：开关/共用判断 161-232、guarding 380、stop_info 等 408/444/449/467/522、resume_task 604、
handle_stuck 679-899（守房/停令在先只记不碰、decide_force_stop 两路径、streak 落盘、结构化事件）、
failure_rate_check 962 读结构化事件。
coord：开关 29-56（batch6 强制 within=120）、patrol_checks 共享字段 102-259、队列标注 130、
shadow/import 341/360、peer_recently_checked 387、followed_known 三态/精确匹配 472-549、
try_scan_claim 554、pick_divided 744 schedule 口径。

## 3. 旧路径删除清单（开分支不执行，验收转默认开后物理删除）

- 第2批：文件尾 loader 整段（原5137–5231，已物理删除前移）；单文件 stop exists 启动/主循环判断；
  guarding_future 全部调用及异常返回 False；recover PatrolYield 预算段；navigate/exit/probe 600秒限频与无条件强停；
  exit 关券失败计数强停、退房兜底无条件 recover；note 明确列表计数强停、60秒/近轮延后、旧 streak 口径；
  probe 近轮不触发与无弹窗强停；return_to 沿用旧 coords；panelfail 强停段与限频。
- 第3批：diamond_fee/coin_fee/payment_decision 付款路径全部调用；fan_paid_cta_decision 与 chosen 分段门；
  fan_diamond_confirm 金额判定；抖币/钻石段取额双额门判断；旧 confirmed/submitted 记法；
  paid_total 累加代替账本；join_confirmed 旧口径全部（替代说法/全屏捷径/单句/会员形态）与
  panel_pending_tasks 否决叠加；handle_panel 单句捷径；task_buttons 单句吞按钮。
- 第4批：try_enter_room 旧手写环与旧 loading 口径；host_state 名单信任放行、core_match/canon 简化兜底；
  is_followed fail-closed；ocr range(3) 重试环与外层重读放大；probe 进程启动锚点与旧强关段；
  find_in_list 简化/子串/房名键兜底。
- 第5批：prize_priority 主播名提级与旧正则；四处认领剔除；import_user_queue 旧环（+20作废/默认iPhone/未关注丢弃）
  与 load_queue/主环 prune +20 段；pick_queue 旧排序；handle_panel 平板无门/观看直接 skip/>5秒一刀切；
  _check_room 下一轮旧环（240限制/sleep3/30秒wait_icon）；record_non_target +3600/删队列/下次扫描 max；
  NoIcon 即时冷却与 return_to 无额度重试。
- 第6批：主循环逐间过滤挑第一间（原7165-7252）；trio 特殊翻屏调用与函数体；a_rooms 默认名单、
  QIER_HOURLY_ROOMS、琦儿种子、no_icon 3600 段；within=300 两处；record_non_target 删队列与 +3600；
  return_to 奖品跳过作废段。grep 残留只剩关分支旧段（行号见 WIRED-b6b7.md 删除清单7）。
- 第7批：gap_browse_state 读写与 last_count/retry、next_browse_at 手工推进、COORD.browse_stagger、
  gap_browse 夜窗槽路径；看板旧 merge 只认汇总、未知奖品过滤、apply_overrides 旧段（exclude删轮/lost置confirmed）、
  history 旧缓存 sig、[:10]/[:12] 截断、未确认放图、server 旧合并 dedup 与 cap=4 截断、guard 旧 lost 校验；
  phone 无删除只加字段。
- maint/watchdog/coord：pause/user_stop 覆盖写单文件 stop、resume 无条件删 stop 拉起；
  watchdog 单文件 kind 判断、卡住即 force-stop、搜文字计数、各处单文件 exists；
  coord within=300 放大、认领解除顶级阻挡、名称简化匹配。grep find_residue 三文件均 []。

## 4. 真回放结果（batch-rework/REPLAY-REAL.md，原始记录 56 文件）

覆盖：华为 actions 12-26/27/28（6074/7081/4017 行）、小米 actions 12-26（2561）、
华为 ocr-raw 12-26/27/28（5087/5688/4038）、看板 history-cache/board-data/result_overrides、qualification 快照。
- 79 次进房（12-26 08–15）：复算 n=79 均值13.157s 中位13.951 p90 18.174 >12s=49 最长24.26s，
  与规格差异 count0/mean-0.003/gt12 0/max0；帧回放 79 会话全有 entered 帧，EntrySession continue 78/exit_list 1，
  模拟点按 =实际74/少于实际5/多于0；08–15 全帧2629 分类分布与模糊命中79帧见 REPLAY-REAL §1。
- 53 次串房（12-27 08–15 wrong）：复算53（潮爸系20+小小伞标题系33），全天64，与规格差异0；
  身份回放判定 continue_actual 53/53，继承开奖/认领/参加/付款=0。
- 误重启10次（12-27 探活关抖音）：新强停规则回放还会关 0/10（当刻帧均 still_on_list，
  go_next_room 不计数不关）；合法等待只检查5次；与规格差异 count0。
- 12-26 无响应窗：563帧中同时含关闭应用+无响应557帧，影子 popup_unresponsive 557，与规格差异0；
  路径1强停回放 close_app_and_reopen。
- 12-27 23:36 加载：模糊帧2（23:36:23/24），双上限截止23:36:33，回放 tap→reread→reread→continue_entered，
  count_unreadable=0；原动作已强停。MANIFEST 帧数差异已注明（该分钟实测9帧）。
- 12-28 00:11 券：含券种类帧6，新规则 close_coupon_only 不关抖音不计数；原动作关券失败后强停。
  MANIFEST 总帧数差异已注明（实测8帧，含券6对上）。
- 看板 12-26 复算：华为合并98/确认16/守房98（history-cache 记12，差4=iPhone0确认4轮）；
  小米合并26/确认23/守房25（history 记20，差3）；三套数字 reconciled=True；overrides 169条；
  与规格记载逐项对上。看板真数据对账另见 WIRED-board.md（开/关双开关、修订并集169不覆盖、缓存失效重算）。
- unknown 逐项：手机端 phone-state/heartbeat 日志（Windows无副本）；华为 bridge 运行日志；
  watchdog/maint 独立日志；12-26 status-now/possibly_joined 当刻快照；config.json geometry/followed 原文
  （用 qualification 快照+GEO_DEFAULT 替代）；进房 t0/帧 ts 只到秒；队列原目标主播与当时队列实况；
  明确未关注证据（名单外记未知）；合法等待区间无落盘（ProbeTimer 秒数无法真回放，只回放强停决策）；
  00:11 券截图无对应文件只有 OCR 帧；12-26 board-data 快照已被覆盖；小米 12-26 14:50 后无记录。

## 5. 待定口径定死依据（batch-rework/CALIBERS.md）

1. 模糊页：正文区零可读行（状态栏 y≤60 存在、正文 y>60 非 X 行数为0），阈值恰为0不放宽；
   依据规格449/116/117行 + 23:36 两帧样本（正文0 vs 次小值6空档、锐度4.3 vs 932/1175佐证、置信度禁用）；
   空帧不算模糊、X 非必需、只在进房语境启用10秒计时、宁漏不错。
2. 任务区：福袋锚点行（超级福袋/福袋奖品/福袋任务/参与条件，排除超级福袋助手，y>350 内找）y−20 以下；
   无锚点=未确认；两句齐全同行或相邻行 |Δy|≤60；否定词任务区内否决、panel_pending_tasks 不叠加；
   依据规格395/396行 + 面板样本几何（锚点y707、面板内无聊天、图标区等待开奖排除）。
3. 购物大按钮四条件标注只认标注：全标签（含并关注/并点亮）+任务行下方>15px 或居中底部
   （|x−W/2|≤0.17W 且 y≥0.80H）+同行无已/未达成标记+同行碎片先合并；无标注不点、找不到不退点任务行；
   依据规格395行 + runner 现行实测几何（2026-12-25）+ 面板样本（任务行x130 vs 大按钮x359）。
4. 6.2 全停：明确读清奖品非 iPhone 即停本小时新巡（MacBook/平板/其他手机/明确产品都触发，
   三人会员红包/iPhone/折扣/没读清/裸苹果不触发），队列保留返房、已参加守完、点名/已确定下一轮豁免、
   整点解除查时段、双台共享、看板标注；依据规格873-874用户定原文优先于905改法读法、
   董先生iPad例子、与5.6分工、后果不对称；已知代价（同间本小时新起iPhone可能等整点）记录并设计数
   non_iphone_stop_missed_iphone。test_b6 旧口径用例已按全停反转（现全量301 OK，见§6）。

## 6. 测试全跑实际数字（收尾亲自复跑）

- `PYTHONPATH=bridge-huawei:. python3 -m unittest discover -s tests`：**Ran 301 tests OK**（19.0s，exit 0）。
  注：不带 PYTHONPATH 时 test_bridge_offline 导入 bridge 失败（既有布局问题，bridge.py 在 bridge-huawei/ 下）。
- 开关关/开双跑：wired_b2b3 24/24、wired_b4b5 36/36、wired_b6b7 23/23（操作序列差异只在预期处）。
- 模块：b2 23、b3 21、b4 41、b5 34、b6 19、b7 13、batch1 29、wired_board 9、wired_coord 19、
  wired_maint 16、wired_watchdog 23、bridge 离线全过；py_compile、sh -n、页面 JS node --check 全过（各 WIRED 记录）。

## 7. 回滚办法

- 每批独立开关 `batchN_enabled` 默认关，关即旧行为逐字（热读 config，改开关不需改代码；
  桥步帧开关 STEPFRAME_ENABLED 改后需重启桥，部署时做）；模块缺失/import 失败回旧行为。
- 文件级回滚：恢复上一批隔离文件或基线版（运行版 cf09f21a、双桥 67078844/b2782a8d、
  基线备份 C:\fudai\baseline-20261228\）；看板 brushboard.py 须随看板同目录部署否则开关开也回旧行为（安全不生效）。
- 回滚不覆盖：已产生付款记录/账本、有效停令双文件、正在守房记录、看板人工修订
  （result_overrides 并集只增不减、本地优先）；停令回滚旧单文件注意事项、巡房清单开关回扫一屏见各 WIRED。
- 部署顺序（审过后）：0基线→1步帧/影子/事件→2→3→4→5→6→7 逐批，安全空档双台不守房无近轮，
  部署后读回实际加载版本；本阶段不部署。

## 8. 同步与运行版复核

- 同步方法：本地隔离副本（排除 __pycache__）打包 batch-wired.tgz（3.2MB），scp 经 tunnel proxy
  上传到 `C:\fudai\batch-wired\` 并在 Windows 解压；只写隔离目录。
- 哈希比对：Windows 侧逐文件 Get-FileHash SHA256 共 63 文件，与本地 sha256sum 清单逐行比对
  （按路径排序、去 CRLF）**63/63 一致**，含本报告（同步后单独复核）。
- 运行版复核（2026-12-28 18:29 只读）：`C:\fudai\runner\runner.py` 与小米磁盘 runner.py 均
  cf09f21aa5d43e00… 未动；华为桥 670788448799dda0…、小米桥 b2782a8de1273350… 不变。
- status 只读：华为 `C:\fudai\state\status-now.json` ts 18:29:16、中间时段停抽待命、guard=null、
  queue=[]、code_ver=cf09f21a；小米 status 停 2026-12-26 14:50:49、code_ver=cd1356d6、
  过期 guard/queue 记录原样未清除、磁盘 cf09f21a 未加载。

## 9. 未验证 / 卡点明说

- 真实一轮各批、真实停抽监控不误报、真实付1钻+通知定性+消息送达、真实确认/守房/返房/撞轮/提醒/平板/连轮、
  黄金时段影子抽查、小米加载：均未验证。
- phone 两命令（dumpsys/df）未在华为实测，失败写 unknown；batch7.conf 须随脚本放手机同目录。
- 平板门 iPhone 房计数来源 queue+COORD_SHADOW+清单已看房，可能偏低偏向放行；开奖后 draw 时刻近似；
  清单房名与主播名别名差异大时停巡/暂缓可能对不上；黄金计时墙钟口径与旧 browse_due 差异已记录。
- maint user-stop 开 batch2 后无期限口径拒绝写文件返回2（规格写死，操作方须带参数）；
  batch5 eligible 三态依赖 batch4 同开；coord publish 需 runner 调 mark_patrol_* 才有 seen_clear 共享。
- 等证据项（点福袋合计6次合算入口、故障恢复结构化事件、同轮偏差上限）不在2–7批范围，未写未藏。
- 卡点：无执行卡点。token 量看不到，不估算。
