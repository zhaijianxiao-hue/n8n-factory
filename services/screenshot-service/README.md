# Screenshot Service

最后复核：2026-09-14。可复用服务，现有 n8n callers 继续受支持；品质日报的
编排和发送已迁入 NexCore。本服务不持有飞书 app secret，也不负责发送消息。

## 请求与响应

`POST /screenshot` 原参数 `url/width/height/full_page/delay_ms` 保持兼容。
机器报表模式同时提供 `expected_report_date`、`expected_run_id`，并可设置
`ready_timeout_ms`（1000—300000，默认 90000）。该模式不使用 delay_ms 盲等。
请求头 `X-Screenshot-Key` 对应服务端环境变量 `SCREENSHOT_REPORT_API_KEY`；
生产调用方 NexCore 中对应 `NEXCORE_QUALITY_DELIVERY_SCREENSHOT_KEY`。

服务等待 `[data-report-state]` 变为 ready 或 error；error 立即失败。ready 时
校验 data-report-date、data-report-run-id 和正数 data-report-row-count，再等待
字体/图片与图表动画完成。PNG 响应包含原有 image_base64，以及 report_date、
run_id、row_count、sha256、byte_count。目标页面由 NexReport 的
`topics/report-rendering.md` 定义契约，NexCore 再次核对这些响应字段。

日期/版本不符、缺数据不能返回成功图。旧通用调用仍只保证截图操作成功，
不保证页面业务数据就绪。每次请求使用独立浏览器，截图后关闭，二次截图不会
继承首次已经加载的数据。不要把固定延迟和双截图作为业务成功检测。

## 安全与部署

只允许 HTTP(S)，保留现有内网 host 白名单。URL 查询可能含展示 token，日志
只记录 host 和大小，不记录完整 URL、请求体、Authorization 或密钥。
环境文件留在 `/opt/screenshot-service/.env`；修改配置后重启对应 systemd。

维护路径：`services/screenshot-service/main.py` 和 `test_ready.py`。
测试：`python -m pytest services/screenshot-service/test_ready.py -q`。
上线前备份 main.py/.env，做编译和兼容验证；上线后检查 health、一次正常
report-ready 截图及错误 run_id 被阻断。不要停用仍服务其他 n8n 工作流的服务。

## 品质日报迁移入口

NexCore `workflows/quality-daily-feishu-push.md` 和
`docs/operations/quality-delivery.md` 负责调度、按日期/目标的幂等、回执、回滚。
旧工作流「品质日报-飞书推送」已暂停；状态见 `workflows/quality-daily-feishu/README.md`。
暂时保留旧定义用于追溯，不在仓库导出含 App Secret、webhook 或展示 token 的 JSON。
