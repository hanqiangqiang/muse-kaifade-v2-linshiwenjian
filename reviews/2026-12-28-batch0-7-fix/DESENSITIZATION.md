# 脱敏核查记录（2026-12-28 推送前）

逐文件扫描模式：私钥头、GitHub token、sk- 密钥、AWS key、Bearer、URL 内嵌凭据、password/secret/token/cookie/api-key 字面赋值、邮箱。结果：无字面凭据值命中。

- 代码中 token 均为环境变量读取或凭据文件读取（bridge.py、runner.py、browse.py、watchdog.py、ocrpage.py），无字面值；coord.py 的 token 为认领标识生成与比较，payconfirm.py 的 password 为支付密码页面文字判定。
- 材料内无 config.json、无 token 文件、无凭据文件；config 类内容只有 config_check.py 代码本身，不含配置值。
- 长十六进制命中均为 SHA256 哈希清单（BASELINE-MANIFEST、packages 清单、SOURCES-live、CODEX-REVIEW）。
- IP 地址命中为回环与局域网设备地址及版本号样式数字，属代码原文，未改动。
- samples 动作/OCR 记录键名已核对，无 token/password/cookie 字段。
- 未删除、未改写任何材料文件；代码为真原文。
