# 品质日报-飞书推送：迁移索引

最后复核：2026-09-14。

- 原 n8n 工作流已暂停；其通用 screenshot-service 保持 active。
- 新调度位于 NexCore `quality.daily-dashboard-feishu-push`。
- 当天测试群发送、消息回查和重复抑制已通过，次日自动发送待用户验收。
- 图片渲染仍复用 NexReport；密钥已配置在 NexCore 服务端环境中。
- n8n 显示 Succeeded 只代表节点执行成功，旧链路可能成功推送空白图片。

跨项目入口：NexCore `docs/operations/quality-delivery.md`；NexReport
`topics/report-rendering.md`；本仓库 `services/screenshot-service/README.md`。
恢复旧发送前必须先停用 NexCore 发送调度并核对当天每群回执，避免重复发消息。
其他工作流迁移复用 `topics/n8n/workflow-migration.md` 的交互与取证步骤。
不要因为 n8n 工作流停用了就删除或停用公用截图服务。
