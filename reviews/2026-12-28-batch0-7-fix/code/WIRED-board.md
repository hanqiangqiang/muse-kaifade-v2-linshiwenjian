# 子任务F接线产出：看板 + phone-state（第7批 7.2/7.3）

依据：`~/workspace/batch-rework/WIRING-MAP.md` §6.3+§9 现行行号、
规格 `spec-readback-blurfix.md` 第7批 7.2/7.3、`CALIBERS.md` 6.2 看板标注。
只改了 `board/board_preprocess.py`、`board/board_server.py`、
`board/board_guard.py`、`phone/phone-state.sh`、`phone/heartbeat-phone.sh`、
`brushboard.py`（小补，见下），新增 `tests/test_wired_board.py`。
未碰 runner.py/maint/watchdog/coord，未部署、未操作手机、未重启。
改前为 live 拉取版（哈希见 `SOURCES-live.md`：preprocess 491a2511…/780行、
server 027f9b5e…/1379行、guard dde752f5…/162行、qwen ee6f86b9…/72行未改、
phone-state 4e9c8347…/34行、heartbeat c5ef6bfd…/57行）；
改后 preprocess 1086行、server 1668行、guard 184行、phone-state 66行、
heartbeat 89行、brushboard 433行。

## 开关读法（同名 batch7_enabled，各自现行配置读法）

- 看板（preprocess/server）：独立进程，每次调用现读同目录 `config.json`
  的 `batch7_enabled`（preprocess:44、server:33；`FUDAI_BOARD_CONFIG`
  可指另一份供离线测试）。读失败/无文件 = 关 = 旧行为逐字保留；
  开但 `brushboard.py` import 失败也回旧行为（loader 语义同总则）。
  brushboard.py 部署时须放看板同目录（或上一级），loader 两处都找。
- phone（phone-state/heartbeat）：脚本同目录 `batch7.conf` 里
  `batch7_enabled=1/true/yes`，或环境变量 `BATCH7_ENABLED=1/true/yes`；
  关 = 旧行原样不加字段。
- 开路径旧段不执行（删除清单见下）；不留决策接口/待接入。

## 接线点（改后行号）

### board_preprocess.py
- :37-67 开关/loader；:191 attach 未确认（confirmed is not True）不放成功图；
  :222 parse_actions 新增 confirmed_rounds（单独确认轮原始事实，返回6元组）。
- :313 `_score_b7` 一套数字（参加不含排除/程序确认/守房/中奖/排除/
  未知奖品/人工lost/确认率）；:349 `_merge_b7` 原始记录（汇总=参加+开奖、
  守房、确认、stats）喂 `brushboard.merge_rounds`，按(设备,房名,开奖时间)
  合并去重，参加/确认/守房/开奖分开、守房不自动算确认、未知奖品单列
  （prize_display=未知）、未确认 shot=None。
- :426 merge_and_score 开关开走 _merge_b7，旧只认汇总合并段不执行。
- :500 `_prize_category` + :551 prize_situation 6.2 标注
  （non_iphone_category/until/note「本小时奖品X，停巡到HH:MM」，
  读 non_iphone_* 或 period_skip_*）；:569/:696 福袋情况[:10]/能抽[:12]
  截断只在关时执行，开时全列。
- :753 `_day_summary_b7` 历史日与今日同源（确认不含排除、未知单列、
  detail/by_device_detail）；:768 history_calendar 缓存 sig 含人工修订
  摘要+histprize-b7，修订一变缓存失效；历史日也 apply_overrides。
- :855 `_overrides_union` 本地 result_overrides.json 与 .incoming
  取并集本地优先（protect_overrides_on_sync），只增不减原子写回+日志
  条数/摘要；:887 apply_overrides 开时人工定性只写 manual_label/
  manual_result，lost 不置 confirmed、exclude 单列不删轮、确认率不变。
- build：guard_shot 未确认不放图；每台 numbers=three_number_sets 三套
  同源、today_rows 全列、next_rounds（至少4轮、不足 insufficient）、
  staleness（>180秒 stale/red）；输出 batch7_enabled；main 传 guard batch7。

### board_server.py
- :26-96 开关/loader/_overrides_union/_prize_category；:280
  `_today_rounds_b7` 今日原始记录重算（汇总/守房以 _src 区分、确认记录、
  stats、人工修订 manualLabel/excluded/manualResult、未知单列）。
- device_board 开时：todayRounds 全列、未确认 shot=None+守房图单独字段、
  确认 shotLabel=参与成功与开奖结果分开、numbers 三套同源、
  todayJoined 取同源 joined、nextRounds、staleness；actions 缓存键含
  修订摘要+开关（:490），修订失效；缓存 rounds 深拷贝防跨请求污染。
- prize_situation/valid_rooms：6.2 标注同 preprocess；[:10]/[:12] 只关时。
- 页面 JS（batch7Enabled 驱动 B7()）：今日记录全列可下滑（visible=rows.length，
  修 1152-1167/1189 漂移截断）、三套数字行、人工定性/奖品未知 pill、
  未确认不放图（shotHtml）、接下来轮次 nextSection 与今日分开
  （不足4轮如实标不编造）、发现未参加/能抽/福袋情况全列可下滑
  （修 890/1018/1048 slice 漂移）、每台数据时间+距今、停更>180秒红字、
  今日战绩三套数字+未知奖品 pill 全列、福袋情况 6.2 停巡 pill。
  关时 cap=4 等旧截断原样。

### board_guard.py
- :43 `_recompute(batch7)` 参加不含排除、确认只认程序确认；
  :67 validate_board(batch7) exclude 须单列标注、lost 须 manual_label
  （不再要求 confirmed=True）、unconfirmed_shot 只许未确认轮。

### phone/*.sh
- 两脚本 batch7-fields 段：batch7_enabled 读配置；collect_fg_app
  （timeout 3 dumpsys activity topResumedActivity，兜底 dumpsys window
  mCurrentFocus，只记包名）；collect_storage_free_mb（timeout 3 df -k
  /sdcard 兜底 /data，KB→MB）；失败/解析不到写 unknown；
  phone_extra_fields 开时拼 ` fg_app=… storage_free_mb=…` 到原行末
  （phone-state:61、heartbeat:84），旧字段不丢，充电/锁屏不加。

### brushboard.py（小补）
- prize_display：苹果18/Duo/Air 归一、iPhone 0 等型号没读清→未知、
  平板/会员红包/红米Redmi/华为荣耀/小米（排除专卖店）；
  merge_rounds 奖品取已识别者、结果取已读到者不被待查盖；
  three_number_sets 对账扩到 guard/unknown_prize/manual_lost；
  protect_overrides_on_sync 认看板修订形状
  {device,room_contains,draw_minute,action}。

### qwen_suggest.py
- 未改：只做文字归一建议、不算数字，与 7.2 数字同源无关。

## 删除清单（开路径不执行，验收转默认后物理删）
- preprocess：旧 merge_and_score 只认汇总合并段、_confirmed_summary
  未知奖品过滤（_history_prize 返回 None 丢轮）、apply_overrides 旧段
  （exclude 删轮、lost 置 confirmed=True）、history 旧缓存 sig、
  prize_situation[:10]/valid_rooms[:12]、attach confirmed=None 放图。
- server：旧 stats 合并+dedup 段、todayCap/sharedCap=4 截断、
  valid/prize slice(0,4)、prize_situation[:10]/valid_rooms[:12]、
  shotHtml 未确认放图、旧 actions 缓存键（无修订摘要）。
- guard：旧 lost 校验（result 含未中且 confirmed=True）、exclude 在场即错。
- phone：无删除，只加两字段（关时不加）。

## 测试数字（离线，真数据 raw-logs）
`python3 -m unittest tests.test_wired_board tests.test_b7` → 22 tests OK
（test_wired_board 9 + test_b7 13）。shell：`sh -n` 两脚本通过；
页面 JS 抽出 `node --check` 通过。关键对账（12-26 真数据）：
- 开：华为合并98轮/确认16/守房98，未知奖品12轮（iPhone 0，确认中4轮）；
  小米合并26/确认23/守房25，单独确认轮陈三废姐弟 14:50:36 保留
  （confirmed=True、guard=False）。与规格证明逐项对上。
- 关（旧行为）：华为历史确认12、小米合并25/确认20，与 history-cache.json
  旧记数（12+20=32）一致；开历史 16+23=39，未知奖品4单列。
- 人工修订真文件 169 条（exclude97+lost72，SHA256 eaf42b99…与规格一致）；
  incoming 59 条并集后仍 169 不覆盖；lost 不改 confirmed/确认率，
  exclude 单列；改修订后 history 缓存失效重算（15→16）。
- build() 双开关冒烟：关华为 merged80/confirmed18（18排除删轮+2 lost置确认），
  开 merged98/joined80/confirmed16/excluded18/manual_lost2，三套 reconciled，
  guard 校验双开关均无 error。
- server：小米今日26轮/确认23/守房25、nextRounds 不足4如实标、
  停更200秒 stale+red、未确认 shot=None。
- phone 桩测：开 fg_app=com.ss.android.ugc.aweme storage_free_mb=10240；
  采集失败 fg_app=unknown storage_free_mb=unknown；关输出为空旧行原样。

## 卡点 / 未验证
1. brushboard.py 部署位置：看板目录现无此文件，部署时须随看板文件一同
   放到 C:\fudai-board\（或上一级），并在同目录 config.json 写
   batch7_enabled；否则开关开也 import 失败回旧行为（安全但不生效）。
2. phone 两命令未在华为实测（不操作手机约束）：dumpsys activity/window
   与 df -k /sdcard 为候选，失败写 unknown 不丢旧字段；实测可用后再定死，
   batch7.conf 须随脚本放到手机同目录（或设 BATCH7_ENABLED）。
3. 修订同步通道：.incoming 文件约定为同步落点（现行无此文件时并集=本地，
   行为不变）；同步工具把远端修订写到 result_overrides.json.incoming
   即可，本地优先取并集、只增不减。169条/摘要已按真文件复核。
4. 6.2 停巡字段：看板读 non_iphone_category/until 或现行 period_skip_*
   兜底生成标注；runner/coord 侧若写新字段名不同，需对齐字段名
   （口径不变，标注逻辑已在）。
5. 正在抽就刷新（含提前开抽）未获用户点头，按规格边界未改。
6. token 量：本 Muse 这边看不到实际 token 数，明说看不到，不估算。
