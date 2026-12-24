"""Build an inactive n8n workflow. Never export display credentials or execution data."""

import copy
import hashlib
import json
import re
from uuid import NAMESPACE_URL, uuid5

NAME = "工厂运营监控看板 - 飞书群推送"
SENDER = "dYE81hEroOx4OPRQ"
SENDER_DIGEST = "88badfe555cb3147f39d8a6b73fc15d3e9299e5438ce56be98766a6e13df1bcf"
MANUAL = "手动测试群"
NOON = "每日中午 12 点（正式）"
RENDER = "截取昨日完整看板"
DAY = "统计日期和投递环境"


def node(name, kind, version, parameters, x, y=0, **extra):
    return dict(id=str(uuid5(NAMESPACE_URL, "factory-board/" + name)), name=name,
                type="n8n-nodes-base." + kind, typeVersion=version,
                parameters=parameters, position=[x, y], **extra)


def code(name, script, x):
    return node(name, "code", 2, {"jsCode": script}, x)


def build(sender, credential, endpoint, origin, test_chat, *, preview=True, production_chat=None):
    """A production route is absent from the test graph, including on manual replay."""
    if (not sender.get("active") or sender["id"] != SENDER
            or sender["versionId"] != sender["activeVersionId"]
            or sender["nodes"] != sender["activeVersion"]["nodes"]
            or hashlib.sha256(json.dumps(sender["nodes"], sort_keys=True).encode()).hexdigest()
            != SENDER_DIGEST):
        raise ValueError("Review changed sender before reuse")
    if not re.fullmatch(r"oc_[a-f0-9]{32}", test_chat):
        raise ValueError("Invalid test chat")
    routes = {"test": test_chat}
    if production_chat is not None:
        if production_chat == test_chat or not re.fullmatch(r"oc_[a-f0-9]{32}", production_chat):
            raise ValueError("Invalid production chat")
        routes["production"] = production_chat
    if credential["type"] != "httpHeaderAuth" or not credential["id"]:
        raise ValueError("Missing display credential")
    nodes = [
        node(MANUAL, "manualTrigger", 1, {}, 0, -100),
        node(NOON, "scheduleTrigger", 1.3, {"rule": {"interval": [
            {"field": "cronExpression", "expression": "0 0 12 * * *"}
        ]}}, 0, 100, disabled=not production_chat),
        code(DAY, """
const manual = $('手动测试群').isExecuted;
const scheduled = $('每日中午 12 点（正式）').isExecuted;
if (manual === scheduled || (scheduled && $execution.mode !== 'production'))
  throw Error('Invalid trigger');
const date = $now.setZone('Asia/Shanghai').minus({days:1}).toISODate();
return [{json:{date,route:manual?'test':'production'}}];""", 250),
        node(RENDER, "httpRequest", 4.4, {
            "method": "POST", "url": endpoint, "authentication": "genericCredentialType",
            "genericAuthType": "httpHeaderAuth", "sendQuery": True,
            "queryParameters": {"parameters": [{"name": "report_date", "value": "={{ $json.date }}"}]},
            "options": {"timeout": 150000, "redirect": {"redirect": {"followRedirects": False}}},
        }, 500, credentials={"httpHeaderAuth": {k: credential[k] for k in ("id", "name")}}),
    ]
    verify = (
        "const chats = " + json.dumps(routes) + ";\n"
        "const base = " + json.dumps(origin + "/reports/factory-operations-dashboard?display_token=") + ";\n"
        + """
const {date,route} = $('统计日期和投递环境').first().json;
const r = $input.first().json;
if (!Object.hasOwn(chats,route) || $input.all().length!==1 || r.report_date!==date ||
    !r.url?.startsWith(base) || !r.url.endsWith('&report_date='+date) ||
    !r.image_base64?.startsWith('iVBORw0KGgo') || !/^[a-f0-9]{64}$/.test(r.sha256))
  throw Error('Invalid factory dashboard or destination');
"""
    )
    if preview:
        verify += "return [{json:{date,route,sha256:r.sha256,preview:true}}];"
    else:
        verify += """
const title = (route==='test'?'【测试】':'')+'工厂运营监控看板 · '+date;
return [{json:{title,route,chat:chats[route],url:r.url,image:r.image_base64,
  label:'查看详情',uuid:'factory-'+route+'-'+date,sha256:r.sha256}}];"""
    nodes.append(code("核对目标", verify, 750))
    if not preview:
        # Reuse only the reviewed transport, never its production destination map.
        for source in sender["nodes"][2:-1]:
            item = copy.deepcopy(source)
            if item["name"] == "生成群卡片":
                # Append the factory-only note before the shared sender serializes the card.
                script = item["parameters"]["jsCode"]
                marker = "return [{json:{receive_id:"
                if script.count(marker) != 1:
                    raise ValueError("Review changed card serializer")
                footer = """card.body.elements.push({
  tag:'markdown',text_size:'notation',text_align:'center',
  content:"<font color='grey'>需使用公司内网</font>"
});
"""
                item["parameters"]["jsCode"] = script.replace(marker, footer + marker)
            item["position"] = [(len(nodes)-1)*250, 0]
            item.pop("onError", None)
            nodes.append(item)
        nodes.append(code("核对发送回执", """
const r=$input.first().json, p=$('核对目标').first().json;
if (r.code!==0 || r.data?.chat_id!==p.chat || !r.data?.message_id)
  throw Error('Delivery unconfirmed. Check chat before retry.');
return [{json:{status:'sent',message_id:r.data.message_id,route:p.route,
  uuid:p.uuid,sha256:p.sha256}}];""", 250*(len(nodes)-1)))
    edges = {}
    for i, n in enumerate(nodes[:-1]):
        dest = nodes[max(2, i+1)]["name"]
        edges[n["name"]] = {"main": [[{"node": dest, "type": "main", "index": 0}]]}
    return dict(name=NAME, nodes=nodes, connections=edges, settings=dict(
        executionOrder="v1", timezone="Asia/Shanghai", executionTimeout=300,
        saveDataSuccessExecution="none", saveDataErrorExecution="none",
        saveExecutionProgress=False, saveManualExecutions=False, callerPolicy="none",
    ))
