# 脱敏结构与关键代码位置（只字段名+类型，值脱敏）

## config.json（双台，字段相同值不同）
mode:str run_minutes:int max_joins:int all_prizes:bool device:str bridge:str return_lead_s:int join_at_s:int icon_wait_s:int skip_rooms:list[str] browse_interval_s:int followed_rooms:list[str]（华为 33/小米 16）icon_wait_extend_s:int organize_start/end:str gap_start/end:str device_id:str bridge_token_script:str low_value_gate:bool four_conditions:bool display_profile:bool gap_browse:bool prefer_peer:bool bridge_task:str runner_task:str geometry:dict browse_task:str。已无 focus_rooms 分档字段。

## 状态/队列
- state/status-now.json：ts room doing last guard queue_next queue[{room,prize,draw,found_at,page_kind}] shadow_queue stats{discovered,joined,join_remaining,stay_secs,missed,rounds} mode code_ver。华为停 12-21 21:07、小米停 12-19 14:34。
- state/queue.json、user_queue.json：list[{room,prize,draw,found_at,page_kind}]
- state/room_state.json：按房 {consecutive_no_icon,non_target_streak,next_scan_at,last_prize_type,last_visit,last_target_at,prize_seen_at,prize_change{...skip_until}}
- 共享 C:\fudai-shared\state.json：{huawei/xiaomi/iphone:{ts,queue,guard,recent_checks,browse_due_at,doing,claims,nobag,prize_skips},scan_claims,join_claims}
- 停令 state/stop：字段 kind/reason/started_at，当前双台 kind=user（华为 12-21 22:17、小米 12-21 20:36）
- escalation.json {ts,incident_id,kind,src,first_seen,escalate,delivery,failure,operator_action}；adb_outage.json {incident_id,phase,first_seen,events,refused,last_retry,opened_at}；auto_handle.json；browse_state/gap_browse_state/qualification.json。
- device_lock.json、possibly_joined.json 当前不存在（代码有引用）。
- 看板 board-data.json {schema,generated_at,date,devices{status,today_rounds,today_missed,guard_shot,run_state,merged_rounds,score},prize_situation,valid_rooms,history_calendar}；result_overrides.json、history-cache.json。

## 停令/付费/核验代码与测试位置（双台同名文件）
- 停令维护：runner/maint.py、watchdog.py、device_lock.py、browse.py（华为）
- 付费钻石抖币：runner/runner.py（57 处命中）、watchdog.py、browse.py、iphone_runner.py
- 核验 reopen/任务已完成/等待开奖：runner.py（71）、watchdog.py、iphone_runner.py、board_server.py/board_preprocess.py
- 告警 escalation/alert/adb_outage：watchdog.py（52）、runner.py（33）
- 测试 runner/：test_rules.py（付费/核验/告警）、test_watchdog_rules.py（stop/告警）、test_coord.py、test_organize_window.py、test_join_decision.py、test_deploy20261218.py、test_coord_patrol.py、test_screen_wake.py（华为）、test_display_profile.py（小米）、test_codex_*（12-17 旧批）
