# 代码版本与 git/GitHub 提交（打包时实测）

## huawei C:\fudai\runner rc=0
1edb7da 2026-12-30 four fixes c82c0ca3: wrong-room retry60, patrol longest-unseen, no-icon cooldown 5/10/15 cap, join at >=15s; afternoon draw window 2026-12-30 15-17 normal prizes
2ec6848 2026-12-29 afternoon value draw: 15-20 only prizes over 2000 (d47e0818), sync 14:20 patrol/coord/unified
c6f1598 huawei version record 9a93584c
442efe4 partial name match: fragment >=2 chars and >=half of followed name (Guoxiaopang read as Guoxiao/Xiaopang)
919932e fix followed match: keyword/core name hit, exact match emptied patrol (code_ver 9a93584c)
 M config.json
 M coord.py
 M entry.py
 M events.py
 M payconfirm.py
 M runner.py
 M schedule.py
 M unified.py
?? check_deploy_window.py
?? config.json.new-fourfix

## xiaomi C:\fudai-xiaomi rc=0
b470679 fix: user reminder draw ISO string no longer crashes runner (2026-12-30 21:21 panel probe)
7376119 xiaomi runner 9a93584c archive (disk only, not loaded, unplugged)
cead7d4 baseline: align disk cf09f21a (not loaded, unplugged) + test_rules (batch0 whitelist)
9c30265 xiaomi unplug gate guard: stop immediately when unplugged (code_ver 4ad5e2d4)
fb61e73 xiaomi followed rooms 16 to 32 after verified follows 20261222
 M runner/config.json
 M runner/coord.py
 M runner/entry.py
 M runner/events.py
 M runner/patrol.py
 M runner/payconfirm.py
 M runner/runner.py
 M runner/schedule.py
 M runner/watchdog.py
?? bridge/stepframes/

## board C:\fudai-board rc=0
d8d5db5 board version record overrides protected
5cdd58a deploy batch7 board (batch7_enabled on)
aa97f66 data: board manual result_overrides (batch0 separate data commit, rollback must not overwrite)
7bd6209 board: label pre-draw screenshot as participation success, separate from not-won result 2026-12-25
81a3a97 archive board mktasks.ps1 (scheduled-task setup script)
 M board_guard.py
 M board_preprocess.py
 M board_server.py
 M result_overrides.json
?? state/

## github-formal-v2(只读版本) C:\fudai\github-repo rc=0
3b3e98a chenbo diamond bag panel: promo model words no longer override panel prize; real bag panel not closed as discount/diamond page (deployed 6724dcad, includes prior 0506b1a4 panel-candidate fixes not yet in repo)
4bee5fd rebase dot fixes onto c97fe0ed watch retry
04551b3 rebase dot fixes onto evening fd0cb12e watch-required lead
c4dae08 dot three fixes: perfume explicit non-target hour-skip, xiaomi icon tap dy-37 exact coupon slot retry, read-gap unknown no nobag cooldown; afternoon value None uncertain. includes evening deployed base 4c0bf4ff sync
8607d5b afternoon 2026-12-30 17:00-20:00: non-target prizes over 2000 yuan also drawable, original phone/iPad/MacBook unchanged, value window start config, eligible prizes do not hour-stop patrol; includes deployed c82c0ca3 afternoon batch (draw window, wrong-room retry60, no-icon cooldown cap, join from 15s). deployed both phones 25c5a67d
