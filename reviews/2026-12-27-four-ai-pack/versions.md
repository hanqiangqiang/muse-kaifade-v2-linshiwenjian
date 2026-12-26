# 代码版本与 git/GitHub 提交（打包时实测）

## huawei C:\fudai\runner rc=0
ff4c107 rollback daytime version (code_ver cd1356d6)
8e8e957 fix entry unknown loading frame discarded by 12s deadline (code_ver 5f8db70b)
7ff2b24 fix 5min probe unresponsive popup entry-fail restart (code_ver cd1356d6)
189adb3 fix fan CTA amount split-row merge (code_ver 36145fc6)
575c050 fix shop fan bottom button + ui streak reset + queue dedupe, add ally to huawei list (code_ver 5fdb75aa)
?? deploy_052a6121.ps1
?? deploy_5f8db70b.ps1
?? deploy_5fdb75aa.ps1
?? deploy_both_8a8df97f.ps1
?? deploy_one_8a8df97f.ps1
?? deploy_rollback_cd1356d6.ps1
?? deploy_spin.ps1
?? deploy_ui3.ps1
?? git_sync_36145fc6.ps1
?? git_sync_5f8db70b.ps1

## xiaomi C:\fudai-xiaomi rc=0
9c30265 xiaomi unplug gate guard: stop immediately when unplugged (code_ver 4ad5e2d4)
fb61e73 xiaomi followed rooms 16 to 32 after verified follows 20261222
d0e17ea archive sanitized xiaomi bridge start template (token stays local)
df3e80d icon wait unified 30s, remove focus-room tiers xiaomi (2026-12-21 user, sync huawei e02bc37)
05f8fa6 fix panel tap: icon settled lower-left (45,265) not center (57,233)
 M runner/config.json
 M runner/runner.py
 M runner/test_rules.py
?? runner/test_fan_amount_split.py
?? runner/test_fan_payment_flow.py
?? runner/test_fan_payment_regression.py
?? runner/test_fan_verify_trio.py
?? runner/test_probe_unresponsive.py
?? runner/test_shop_fan_streak.py
?? runner/test_ui_unresolved_restart.py

## board C:\fudai-board rc=0
7bd6209 board: label pre-draw screenshot as participation success, separate from not-won result 2026-12-25
81a3a97 archive board mktasks.ps1 (scheduled-task setup script)
e88eacc board overrides 20261220-21: exclude 4 lost 4 (notification two-filter checks 2026-12-21)
fc8cb75 board overrides 20261220 evening: lost 6 exclude 9 (notify two-filter check 2026-12-21 01:35)
0bd98b0 board overrides 20261220 daytime
 M result_overrides.json

## github-formal-v2(只读版本) C:\fudai\github-repo rc=0
326c8ba docs: changelog v7.9 and ledger 2026-12-23 daytime replay
06439d7 docs: changelog v7.7/v7.8 and ledger 2026-12-22 night replay
b89fc99 fix live-fake pidfile arg polluting repo root (CHG-20261222-02)
8087914 fix governance round8: monotone findings algebra per GPT plan4, seventh review six groups (CHG-20261222-02)
7cd8ef4 fix governance round7: reconcile convergence per GPT plan3, six groups (CHG-20261222-02)
