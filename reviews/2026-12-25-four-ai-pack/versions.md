# 代码版本与 git/GitHub 提交（打包时实测）

## huawei C:\fudai\runner rc=0
373f34d shared runner: xiaomi unplug gate guard, huawei gate off (code_ver 4ad5e2d4)
ed95400 config: remove 绽家囤货 from followed_rooms (33->32, match xiaomi)
9a8df56 fix panel tap: icon settled lower-left (45,265) not center (57,233)
beafa3e identity: trust followed-list entry, block explicit other/fake (2026-12-21 user)
2794f26 enter taps 0/3/6/9, disconnect alert per incident, takeover xiaomi40/huawei75 (2026-12-21 user)
 M config.json
 M runner.py
 M test_coord_patrol.py
 M test_rules.py
?? deploy_spin.ps1
?? deploy_ui3.ps1
?? restart_ui3.ps1
?? runner_new.py
?? test_fan_payment_flow.py
?? test_fan_payment_regression.py

## xiaomi C:\fudai-xiaomi rc=0
9c30265 xiaomi unplug gate guard: stop immediately when unplugged (code_ver 4ad5e2d4)
fb61e73 xiaomi followed rooms 16 to 32 after verified follows 20261222
d0e17ea archive sanitized xiaomi bridge start template (token stays local)
df3e80d icon wait unified 30s, remove focus-room tiers xiaomi (2026-12-21 user, sync huawei e02bc37)
05f8fa6 fix panel tap: icon settled lower-left (45,265) not center (57,233)
 M runner/config.json
 M runner/runner.py
 M runner/test_rules.py
?? runner/test_fan_payment_flow.py
?? runner/test_fan_payment_regression.py
?? runner/test_ui_unresolved_restart.py

## board C:\fudai-board rc=0
81a3a97 archive board mktasks.ps1 (scheduled-task setup script)
e88eacc board overrides 20261220-21: exclude 4 lost 4 (notification two-filter checks 2026-12-21)
fc8cb75 board overrides 20261220 evening: lost 6 exclude 9 (notify two-filter check 2026-12-21 01:35)
0bd98b0 board overrides 20261220 daytime
c05335a fix false won: result with need-verify not counted won (board preprocess+guard assertion) + period_skip biz alert suppression; code_ver 3b0bb20f
 M result_overrides.json

## github-formal-v2(只读版本) C:\fudai\github-repo rc=0
326c8ba docs: changelog v7.9 and ledger 2026-12-23 daytime replay
06439d7 docs: changelog v7.7/v7.8 and ledger 2026-12-22 night replay
b89fc99 fix live-fake pidfile arg polluting repo root (CHG-20261222-02)
8087914 fix governance round8: monotone findings algebra per GPT plan4, seventh review six groups (CHG-20261222-02)
7cd8ef4 fix governance round7: reconcile convergence per GPT plan3, six groups (CHG-20261222-02)
