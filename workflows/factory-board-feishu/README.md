# 工厂运营监控看板飞书群推送

n8n 工作流 `6WfpOGzYTHss6BF5`。2026-12-24 完成隔离测试，首次正式发布版本前缀 `754a02a8`。每天北京时间 12:00（含周末）由报表机器人发到正式群。手动入口仅发测试群，两个目标按群 ID 区分，不要为了查看截图重跑。

首次定时核验通过。2026-12-24 12:00:07 正式群收到一条 12 月 23 日的看板卡片。按应用 ID 与测试回执核对了发件人，卡片包含整图和已验证的同日链接，测试群没有同步收到。

2026-12-24 中午推送后已发布 `c183861a`。按测试群验收的样式，长图下方按钮改为「查看详情」，按钮下方居中显示灰色小字「需使用公司内网」。保留原日期链接、群映射与调度。12 月 24 日不补发，新版首次定时为 12 月 25 日 12:00。

2026-12-28 发布 `0eb073f0`，每日 12:00 向两个正式群各发一张相同卡片，手动入口仍只发测试群。已核实机器人在两个正式群内，并用只读入群查询和模拟回执验证双群分流。

- 统计日取北京时间昨日。按方案 A，页面已渲染就按原样发送，不因部分发布或缺指标延迟。展示链接固定统计日，按钮打开的是该日最新页面。
- `factory_render.py` 接受 `POST /factory-board?report_date=YYYY-MM-DD`。仅允许 n8n 容器来源，目标来自受控的 `FACTORY_ORIGIN`，只读固定看板。页面 ready、业务日、生成时间、表格、图表与末区验过后才返回 PNG 和链接。
- 展示令牌使用 n8n 受限 HTTP Header 凭证注入，凭证名 `Factory board - display (n8n host only)`。执行数据包含展示地址、图片和飞书令牌，禁止保存或输出原始数据。飞书卡片关闭转发，链接仍需按持有者可访问的敏感信息管理。
- 用项目 n8n 技能读取 `workflow.SENDER` 的发布版本和凭证引用，调用 `workflow.build(sender, credential, endpoint, origin, test_chat)` 构造不含发件节点的预览图。若投递模板变化需先复查；按节点摘要锁定已验证版本。验证结构并读回节点、连接和禁用状态后，获准实发才传 `preview=False`。测试图不传 `production_chat`。
- 双群正式配置使用 `preview=False`，原群传 `production_chat`，新增群传 `second_chat`，两者与测试群必须各不相同。省略 `second_chat` 会恢复单群模式。正式入口需同时命中定时触发器与 production 执行模式。每次改动使用项目 n8n 技能核对发布与保存版本、节点、连接、群映射和时区。
- 每次只截图、上传一次，生成卡片后再按群分发。原群请求 UUID 保持不变，第二群追加 `-2`。按群 ID 匹配回执并校验消息 ID 不重复。某一群失败或结果不明时先核对各群收件，禁止直接重跑整个流程。
- 本地测试使用 `python -m pytest -q workflows/factory-board-feishu`，需要 Node.js、FastAPI 和 Playwright。

## 持久截图服务

在 n8n 主机上，`factory-board-render.service` 由 systemd 托管，开机自动启动，退出后 10 秒重启。专用实例复用已安装的 Python、FastAPI、Playwright 和 Chromium，未修改共享 screenshot-service。旧的临时单元已停止，不要同时启动两个监听器。

- 程序安装在 `/opt/factory-board-feishu/factory_render.py`，单元安装在 `/etc/systemd/system/factory-board-render.service`。两者由 root 持有，服务进程使用 prd-n8n 账号。
- `/etc/factory-board-render.env` 由 root 持有，权限 0600。包含 `FACTORY_ORIGIN`（HTTPS 报表站点，不带路径和令牌）、`FACTORY_BRIDGE`（Docker 网桥网关）、`FACTORY_N8N_CLIENT`（n8n 容器 IP）。只绑定网桥，禁用代理头和访问日志。展示令牌只由 n8n 凭证注入。
- 重建 Docker 网络或容器后复核网关与容器 IP。若发生变化，同步检查上述配置、工作流截图地址和凭证允许的主机。禁止放宽来源限制。检查 `systemctl is-enabled factory-board-render`、`systemctl is-active factory-board-render` 和 `journalctl -u factory-board-render`。重启验证后运行无发件节点的预览图，保留两个触发节点供日期节点判断来源。
- 个人账号不在正式群时，个人查询可能返回机器人数量 0。以实际投递应用的入群状态和群内机器人列表核实。用该应用按群和时间窗口核查消息 ID、卡片标题及跳转日期，禁止打印完整响应。需要暂停时先停用本工作流并回查 active 状态，保留共享截图与其他报表服务。
