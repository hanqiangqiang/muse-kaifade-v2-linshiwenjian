# 代码版本与 git/GitHub 提交（打包时实测）

## huawei C:\fudai\runner rc=0
c87175b baseline: align running cf09f21a + fan verify trio test (batch0 whitelist)
53f289c fix probe legit wait and wrong-room counting (code_ver 3d7bca6d)
59c3bb3 fix fan 1-diamond confirm popup (code_ver 6a081e2a)
ff4c107 rollback daytime version (code_ver cd1356d6)
8e8e957 fix entry unknown loading frame discarded by 12s deadline (code_ver 5f8db70b)
 M config.json
?? check_deploy_window.py
?? deploy_052a6121.ps1
?? deploy_3d7bca6d.ps1
?? deploy_5f8db70b.ps1
?? deploy_5fdb75aa.ps1
?? deploy_6a081e2a.ps1
?? deploy_both_8a8df97f.ps1
?? deploy_cf09f21a.ps1
?? deploy_one_8a8df97f.ps1

## xiaomi C:\fudai-xiaomi rc=0
cead7d4 baseline: align disk cf09f21a (not loaded, unplugged) + test_rules (batch0 whitelist)
9c30265 xiaomi unplug gate guard: stop immediately when unplugged (code_ver 4ad5e2d4)
fb61e73 xiaomi followed rooms 16 to 32 after verified follows 20261222
d0e17ea archive sanitized xiaomi bridge start template (token stays local)
df3e80d icon wait unified 30s, remove focus-room tiers xiaomi (2026-12-21 user, sync huawei e02bc37)
 M runner/config.json
?? runner/runner.py.new-3d7bca6d
?? runner/runner.py.new-6a081e2a
?? runner/runner.py.new-cf09f21a
?? runner/test_fan_amount_split.py
?? runner/test_fan_payment_flow.py
?? runner/test_fan_payment_regression.py
?? runner/test_fan_verify_trio.py
?? runner/test_fan_verify_trio.py.new-6a081e2a
?? runner/test_fan_verify_trio.py.new-cf09f21a

## board C:\fudai-board rc=0
aa97f66 data: board manual result_overrides (batch0 separate data commit, rollback must not overwrite)
7bd6209 board: label pre-draw screenshot as participation success, separate from not-won result 2026-12-25
81a3a97 archive board mktasks.ps1 (scheduled-task setup script)
e88eacc board overrides 20261220-21: exclude 4 lost 4 (notification two-filter checks 2026-12-21)
fc8cb75 board overrides 20261220 evening: lost 6 exclude 9 (notify two-filter check 2026-12-21 01:35)

## github-formal-v2(只读版本) C:\fudai\github-repo rc=0
c349769 docs: changelog v7.10/v7.11 (user confirmed 2026-12-24)
326c8ba docs: changelog v7.9 and ledger 2026-12-23 daytime replay
06439d7 docs: changelog v7.7/v7.8 and ledger 2026-12-22 night replay
b89fc99 fix live-fake pidfile arg polluting repo root (CHG-20261222-02)
8087914 fix governance round8: monotone findings algebra per GPT plan4, seventh review six groups (CHG-20261222-02)
