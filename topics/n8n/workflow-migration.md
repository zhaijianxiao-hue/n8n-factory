# n8n 工作流调查与向 NexCore 迁移

最后复核：2026-09-14。由品质日报飞书推送的实际迁移提炼，供其他 workflow 复用。

## 入口与工具

先读根 AGENTS、KNOWLEDGE、LEARNINGS 和产品文档。n8n 操作优先使用本仓库
`.opencode/skill/n8n/SKILL.md` 和 `scripts/n8n_api.py` 中的 `N8nClient`。
AGENTS 历史全局路径 `~/.agents/skills/n8n` 在本机可能不存在，优先回到这个
已验证的项目副本，不直接假设 `python -m n8n` 可用。

本地 `.env.local` 的字段是 N8N_URL、N8N_API_KEY，而工具默认读取
N8N_BASE_URL、N8N_API_KEY。使用 dotenv_values 后显式构造 client，或只在
当前进程内映射 URL。不要输出 `.env.local` 全文，不写 shell profile。
Windows 运行中文 JSON 工具用 `PYTHONUTF8=1`；解释器需要 requests/python-dotenv。

## 只读调查

1. 从 UI URL 提取 workflow_id 和 execution_id；不要仅按中文名猜工作流。
2. `get_workflow(id)` 读取当前 active、versionId、updatedAt、nodes、connections、settings。
3. `list_executions(workflow_id=id, limit=...)` 按当前实例返回包装中的 data 列表读取。
4. 节点级证据必须请求 includeData=true：

```python
import sys
from dotenv import dotenv_values
sys.path.insert(0, '.opencode/skill/n8n/scripts')
from n8n_api import N8nClient

config = dotenv_values('.env.local')
client = N8nClient(base_url=config['N8N_URL'], api_key=config['N8N_API_KEY'])
execution = client._request('GET', f'executions/{execution_id}',
                            params={'includeData': 'true'}, timeout=30)
# Inspect selected fields in memory; never print the entire execution/workflow.
run_data = execution.get('data', {}).get('resultData', {}).get('runData', {})
```

当前 get_execution helper 未附带 includeData；上例仍复用其认证/请求实现。
结构验证 validate 只读；`dry_run_workflow`/dry-run helper 会发执行请求，可能
触发上传、推送或业务写入，绝不可作为无副作用的探测。公共 API 不保证支持
`/workflows/{id}/execute`；不要为了绕过限制在生产容器盲目运行 n8n execute。

## 执行证据结构与时区

- `data.resultData.runData[node_name]` 是一个 attempt 数组，不应只取首个就宣称
  所有循环/重试都成功。
- 每个 attempt 的 `data.main` 是“输出口 → item”二维数组，分支要分开看。
- item 包含 json 和/或 binary。大图片可能在 image_base64，文件节点可能只
  保存 binary 元信息或独立 binary 引用；不要把 absence 当成没有生成图。
- `startTime` 是毫秒时间戳，`executionTime` 单位为毫秒；startedAt/stoppedAt
  通常是 UTC，业务展示需换成 Asia/Shanghai。Wait 节点恢复后时间可能已经
  跨过等待窗口，应根据上下游结束/开始时间重建真实时序。
- 当前 workflow 定义不一定等于历史执行版本。优先检查执行保存的 workflowData，
  对照 versionId/更新时间；不一致时必须注明使用了哪个版本。
- 不同主机可能存在时钟偏差，使用各自日志和请求序列交叉核对，不能只依赖 HTTP Date。

## 从节点成功追到业务结果

按连接关系画出实际链路，列出每个节点的输入日期、服务地址、等待条件、输出
状态、行数、图像大小和外部回执。跨层日志至少覆盖：n8n execution → 被调用
服务 → 页面/backend → 数据服务。HTTP 200、Succeeded、PNG 非空分别只证明
各自环节；最终截图内容和目标日期须独立核验。

图片可从 execution 的 base64 解码到本地临时目录做目视验证，但不能提交到
公共仓库。首次/末次图片分别看，不能假设“最后一次一定更完整”。本次案例中
首图正确，第二次冷启动页面因空日期 400 变为空白，而全链路仍 Succeeded。

## 凭据与脱敏

调查只能输出节点名、类型、状态、时长、字段名和经过选择的非敏感值。
以下属于秘密：App Secret、tenant_access_token、Authorization、完整 webhook
地址、display_token。它们既可能出现在节点参数，也可能留在 execution json。
不要原样导出 workflow.json 到 Git。单纯去掉 URL query 不足以脱敏：webhook
的秘密就在路径中。日志应只保留 host 或逻辑目标名。

迁移目标服务时在进程内读取原参数，通过 stdin/受保护配置写入目标环境文件，
避免秘密出现在命令行参数/日志。环境文件先备份、保留 owner/mode，再原子更新；
只打印变量名和存在性。NexCore 统一 NEXCORE_ 前缀及 SecretStr 设置，重建容器
后验证读取。客户端 token 不进入 workflow attributes/steps。

## 停用与恢复

当前实例已验证的公共 API 是 POST activate/deactivate。项目 helper 的历史
PATCH 实现及旧参考文档可能不适用于此服务器，实际应调用：

```python
client._request('POST', f'workflows/{workflow_id}/deactivate', timeout=30)
assert client.get_workflow(workflow_id)['active'] is False
# Only with explicit rollback/cutover authorization:
client._request('POST', f'workflows/{workflow_id}/activate', timeout=30)
assert client.get_workflow(workflow_id)['active'] is True
```

停用要以测试验收/用户授权为前提。修改工作流使用 PUT，提交字段仅 name、nodes、
connections、settings；保留 node IDs。修改前保留受保护的备份，修改后 GET 回查。
PowerShell 单元素嵌套数组容易被展开，connections.main 必须保留二维结构。

## 迁移清单与切换顺序

每个迁移至少交接：旧 workflow ID/版本/调度/时区/业务日期、每个外部服务 owner、
副作用目标、凭据变量名、重试语义、去重键、最后成功回执、回滚条件、代码分支
与线上部署 revision。区分“改代码”与“移动服务所在机器”；公用服务可继续复用。

1. 读取原定义和历史 execution，验证真实副作用与业务结果。
2. NexCore 先做独立 workflow，数据生产和发送失败状态分开，保留步骤审计。
3. 先做只读检查，再 render-only/preview，最后发明确的测试目标。
4. 持久幂等通过后才关闭原发送入口，再打开新调度，避免双写/双发。
5. 次日真实结果单独验收；未验收不能标为长期稳定。
6. 回滚先关闭新入口、核查当天成功/unknown 记录，再恢复旧入口。

推荐知识落点：流程 owner 在 NexCore workflow/operations；页面协议在 NexReport
topics；通用服务 API 在本仓库 services；本仓库 workflows 留迁移索引，不复制
三套相互漂移的业务设计。
