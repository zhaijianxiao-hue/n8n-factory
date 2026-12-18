"""Build the opt-in TCL branch from a verified published n8n graph (no API writes)."""

import copy
import json
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

# Use the original send nodes in name order. A workflow may only have suffix 1.
LAYOUT = {
    "F06": ("H02",),
    "F07": ("H03", "H04"),
    "F08": ("H05", "H05"),
    "F09": ("H05",),
    "F10": ("H05",) * 4,
    "F11": ("H05",),
    "F12": ("H05", "H05"),
    "F13": ("H06",),
    "F05": ("H01",) * 6,
}


def bind_routes(ids):
    """Bind the reviewed layout to an installation without publishing its IDs."""
    if not isinstance(ids, dict) or set(ids) != set(LAYOUT):
        raise ValueError("incomplete workflow mapping")
    if not all(
        isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", v)
        for v in ids.values()
    ) or len(set(ids.values())) != len(ids):
        raise ValueError("invalid or duplicate workflow ID")
    return {ids[code]: routes for code, routes in LAYOUT.items()}


_CONFIG = Path(__file__).with_name("workflow_ids.local.json")
ROUTES = (
    bind_routes(json.loads(_CONFIG.read_text(encoding="utf-8-sig")))
    if _CONFIG.exists()
    else {}
)
BASE = "https://open.feishu.cn/open-apis/"
CREDENTIAL = "TCL Feishu - tenant auth"
NAME = "TCL 飞书报表卡片投递"
NO_HISTORY = dict(
    executionOrder="v1",
    saveDataSuccessExecution="none",
    saveDataErrorExecution="none",
    saveManualExecutions=False,
    saveExecutionProgress=False,
)


def node(name, kind, params, x, y=0, version=1, **extra):
    return dict(
        id=str(uuid5(NAMESPACE_URL, "tcl-report/" + name)),
        name=name,
        type="n8n-nodes-base." + kind,
        typeVersion=version,
        parameters=params,
        position=[x, y],
        **extra,
    )


def link(name):
    return {"node": name, "type": "main", "index": 0}


def chain(name, nodes, settings):
    return dict(
        name=name,
        nodes=nodes,
        settings=settings,
        connections={
            a["name"]: {"main": [[link(b["name"])]]} for a, b in zip(nodes, nodes[1:])
        },
    )


def code(name, js, x, y=0, **extra):
    return node(name, "code", {"jsCode": js}, x, y, 2, **extra)


def post(name, endpoint, x, timeout, **params):
    return node(
        name,
        "httpRequest",
        {
            "method": "POST",
            "url": BASE + endpoint,
            "sendBody": True,
            "options": {
                "timeout": timeout,
                "redirect": {"redirect": {"followRedirects": False}},
            },
            **params,
        },
        x,
        version=4.4,
        onError="continueRegularOutput",
    )


def sender(credential_id, chats, callers):
    if not credential_id or not callers or not chats:
        raise ValueError("missing sender configuration")
    if any(not re.fullmatch(r"oc_[a-f0-9]{32}", v) for v in chats.values()):
        raise ValueError("invalid chat")
    if set(chats) == {"TEST"}:
        targets = chats
    else:
        if set(callers) != set(ROUTES) or set(chats) != {
            x for v in ROUTES.values() for x in v
        }:
            raise ValueError("unexpected destination or caller")
        targets = {
            f"{wid}-{i}": chats[key]
            for wid, keys in ROUTES.items()
            for i, key in enumerate(keys)
        }
    check = (
        "const routes = "
        + json.dumps(targets)
        + ";\n"
        + """
const p = $input.first().json;
if (!Object.prototype.hasOwnProperty.call(routes, p.route)) return [];
if ($input.all().length !== 1 || !p.image || !p.title || !/^https?:\\/\\//.test(p.url)
    || !/^\\d{8}$/.test(p.day)) throw Error('TCL invalid report');
return [{json:{...p, chat:routes[p.route], uuid:'report-'+p.day+'-'+p.route}}];"""
    )
    headers = dict(
        sendHeaders=True,
        headerParameters={
            "parameters": [
                {
                    "name": "Authorization",
                    "value": "=Bearer {{ $('取得应用令牌').first().json.tenant_access_token }}",
                }
            ]
        },
    )
    prepare = """
const token = $input.first().json;
if (token.code !== 0 || !token.tenant_access_token) throw Error('TCL auth rejected');
return [{json:{image:$('核对目标').first().json.image}}];"""
    card = """
const r=$input.first().json;
if(r.code!==0 || !r.data?.image_key) throw Error('TCL upload rejected');
const p=$('核对目标').first().json;
const card={schema:'2.0',config:{width_mode:'default',enable_forward:false},
  header:{title:{tag:'plain_text',content:p.title},template:'purple'},
  body:{direction:'vertical',vertical_spacing:'medium',elements:[
    {tag:'img',img_key:r.data.image_key,alt:{tag:'plain_text',content:p.title},
     scale_type:'fit_horizontal',preview:true},
    {tag:'button',type:'primary_filled',width:'fill',text:{tag:'plain_text',content:p.label},
     behaviors:[{type:'open_url',default_url:p.url,pc_url:'',ios_url:'',android_url:''}]}
  ]}};
return [{json:{receive_id:p.chat,msg_type:'interactive',content:JSON.stringify(card),uuid:p.uuid}}];"""
    receipt = """
const r=$input.first().json, p=$('核对目标').first().json;
const sent=r.code===0 && r.data?.chat_id===p.chat && !!r.data.message_id;
return [{json:{route:p.route,uuid:p.uuid,status:sent?'sent':
    (typeof r.code==='number' && r.code!==0?'failed':'unknown'),
    code:typeof r.code==='number'?r.code:null,message_id:sent?r.data.message_id:null}}];"""
    nodes = [
        node(
            "接收报表",
            "executeWorkflowTrigger",
            {"inputSource": "passthrough"},
            0,
            version=1.1,
        ),
        code("核对目标", check, 220),
        post(
            "取得应用令牌",
            "auth/v3/tenant_access_token/internal",
            440,
            15000,
            authentication="genericCredentialType",
            genericAuthType="httpCustomAuth",
            specifyBody="json",
            jsonBody="{}",
        ),
        code("取回截图", prepare, 660),
        node(
            "转换截图",
            "convertToFile",
            {
                "operation": "toBinary",
                "sourceProperty": "image",
                "binaryPropertyName": "screenshot",
                "options": {"fileName": "report.png", "mimeType": "image/png"},
            },
            880,
            version=1.1,
        ),
        post(
            "上传集团图片",
            "im/v1/images",
            1100,
            45000,
            **headers,
            contentType="multipart-form-data",
            bodyParameters={
                "parameters": [
                    {"name": "image_type", "value": "message"},
                    {
                        "parameterType": "formBinaryData",
                        "name": "image",
                        "inputDataFieldName": "screenshot",
                    },
                ]
            },
        ),
        code("生成群卡片", card, 1320),
        post(
            "按群 ID 发送",
            "im/v1/messages",
            1540,
            30000,
            **headers,
            sendQuery=True,
            queryParameters={
                "parameters": [{"name": "receive_id_type", "value": "chat_id"}]
            },
            specifyBody="json",
            jsonBody="={{ JSON.stringify($json) }}",
        ),
        code("核对发送回执", receipt, 1760),
    ]
    nodes[2]["credentials"] = {
        "httpCustomAuth": {"id": credential_id, "name": CREDENTIAL}
    }
    return chain(
        NAME,
        nodes,
        dict(
            NO_HISTORY,
            callerPolicy="workflowsFromAList",
            callerIds=",".join(callers),
            executionTimeout=150,
        ),
    )


def invoke(name, child, x, y):
    return node(
        name,
        "executeWorkflow",
        {
            "workflowId": {"__rl": True, "value": child, "mode": "id"},
            "options": {"waitForSubWorkflow": True},
        },
        x,
        y,
        1.3,
        onError="continueRegularOutput",
    )


def add_branches(w, child):
    wid = w["id"]
    if (
        wid not in ROUTES
        or not child
        or not w.get("active")
        or w["versionId"] != w["activeVersionId"]
    ):
        raise ValueError("wrong scope, inactive workflow or unpublished edits")
    if (
        w["nodes"] != w["activeVersion"]["nodes"]
        or w["connections"] != w["activeVersion"]["connections"]
    ):
        raise ValueError("published graph differs")
    original = {n["name"]: n for n in w["nodes"]}
    if any(name.startswith("TCL · ") for name in original):
        raise ValueError("branch already exists")
    result = copy.deepcopy({k: w[k] for k in ("name", "nodes", "connections")})
    # The API merges settings. Never post unsupported or unrelated editor settings.
    result["settings"] = {"executionOrder": w["settings"]["executionOrder"]}
    senders = sorted(n for n in original if re.fullmatch("上传图片到飞书[0-9]*", n))
    if len(senders) != len(ROUTES[wid]) or result["settings"]["executionOrder"] != "v1":
        raise ValueError("unexpected graph")
    y = max(n["position"][1] for n in w["nodes"]) + 300
    for i, send in enumerate(senders):
        key = send
        for kind in ["httpRequest", "code", "httpRequest", "extractFromFile"]:
            (key,) = [
                name
                for name, ports in w["connections"].items()
                if any(item["node"] == key for port in ports["main"] for item in port)
            ]
            if original[key]["type"] != "n8n-nodes-base." + kind or original[key].get(
                "disabled"
            ):
                raise ValueError("unexpected screenshot path")
        if original[key]["parameters"].get("destinationKey") != "image_base64":
            raise ValueError("unrecognized image field")
        params = original[send]["parameters"]
        if not params["url"].startswith(BASE + "bot/v2/hook/"):
            raise ValueError("wrong source")
        card = json.loads(params["jsonBody"].removeprefix("="))["card"]
        button = card["elements"][-1]["actions"][0]
        url = button["url"]
        if url == "{{ $('构造动态URL').item.json.report_url }}":
            url_expr = "$('构造动态URL').first().json.report_url"
        elif url.startswith(("http://", "https://")) and "{{" not in url:
            url_expr = json.dumps(url)
        else:
            raise ValueError("unknown report link")
        meta = {
            "route": f"{wid}-{i}",
            "title": card["header"]["title"]["content"],
            "label": button["text"]["content"],
        }
        js = (
            "if ($execution.mode !== 'production') return [];\n"
            "const report = " + json.dumps(meta, ensure_ascii=False) + ";\n"
            "return [{json:{...report,day:$now.toFormat('yyyyMMdd'),"
            "image:$input.first().json.image_base64,url:" + url_expr + "}}];"
        )
        prefix = "TCL · " + str(i + 1) + " · "
        x = original[key]["position"][0] + 240
        pack = code(prefix + "准备报表", js, x, y, onError="continueRegularOutput")
        call = invoke(prefix + "发送与回执", child, x + 260, y)
        result["nodes"].extend([pack, call])
        result["connections"][key]["main"][0].append(link(pack["name"]))
        result["connections"][pack["name"]] = {"main": [[link(call["name"])]]}
        y += 200
    return result


def station_branches(w, child):
    """Prepare two revisions without ever publishing the editor-only AI path."""
    live = w["activeVersion"]
    if (
        ROUTES.get(w["id"]) != LAYOUT["F05"]
        or live["versionId"] != w["activeVersionId"]
    ):
        raise ValueError("unexpected station version")
    agent = w["nodes"][-1]
    if (
        agent["name"] != "AI Agent"
        or agent["type"] != "@n8n/n8n-nodes-langchain.agent"
        or w["nodes"][:-1] != live["nodes"]
    ):
        raise ValueError("unreviewed station draft")
    expected = copy.deepcopy(live["connections"])
    if expected["If"]["main"][1]:
        raise ValueError("unexpected published false path")
    expected["If"]["main"][1].append(link("AI Agent"))
    if w["connections"] != expected:
        raise ValueError("unreviewed station connections")

    source = dict(
        w,
        nodes=live["nodes"],
        connections=live["connections"],
        versionId=live["versionId"],
    )
    published = add_branches(source, child)
    draft = copy.deepcopy(published)
    draft["nodes"].insert(len(live["nodes"]), copy.deepcopy(agent))
    draft["connections"]["If"] = expected["If"]
    return published, draft


def tcl_only(graph, wid, child):
    """Remove only verified, private legacy tails from one reviewed revision."""
    nodes = {n["name"]: n for n in graph["nodes"]}
    edges = copy.deepcopy(graph["connections"])
    removed = set()

    def targets(name):
        return [
            edge["node"]
            for port in edges.get(name, {}).get("main", [])
            for edge in port
        ]

    def unique_source(name):
        (source,) = [src for src in edges if name in targets(src)]
        return source

    for i in range(len(ROUTES[wid])):
        pack = f"TCL · {i + 1} · 准备报表"
        (call,) = targets(pack)
        if (
            nodes[call]["type"] != "n8n-nodes-base.executeWorkflow"
            or nodes[call]["parameters"]["workflowId"]["value"] != child
            or nodes[call].get("disabled")
            or nodes[pack].get("disabled")
            or f'"{wid}-{i}"' not in nodes[pack]["parameters"]["jsCode"]
        ):
            raise ValueError("TCL path changed")
        split = unique_source(pack)
        if not nodes[split]["type"].endswith(".extractFromFile"):
            raise ValueError("unexpected split")
        auth, retained = targets(split)
        if retained != pack or edges[split] != {"main": [[link(auth), link(pack)]]}:
            raise ValueError("unexpected branch layout")
        (code_node,) = targets(auth)
        (upload,) = targets(code_node)
        (send,) = targets(upload)
        if (
            nodes[auth]["parameters"].get("url")
            != BASE + "auth/v3/tenant_access_token/internal"
            or not nodes[code_node]["type"].endswith(".code")
            or nodes[upload]["parameters"].get("url") != BASE + "im/v1/images"
            or not nodes[send]["parameters"]
            .get("url", "")
            .startswith(BASE + "bot/v2/hook/")
            or targets(send)
        ):
            raise ValueError("legacy path changed")
        for name in (auth, code_node, upload, send):
            unique_source(name)
            removed.add(name)
        edges[split] = {"main": [[link(pack)]]}

    for name in removed:
        edges.pop(name, None)
    kept = [n for n in graph["nodes"] if n["name"] not in removed]
    if len(removed) != 4 * len(ROUTES[wid]) or any(
        token in json.dumps(kept)
        for token in ("bot/v2/hook/", "app_secret", "tenant_access_token")
    ):
        raise ValueError("legacy nodes remain")
    return dict(
        name=graph["name"],
        nodes=kept,
        connections=edges,
        settings={"executionOrder": graph["settings"]["executionOrder"]},
    )


def smoke_parent(child, image):
    sample = dict(
        route="TEST",
        title="TCL 报表推送联调（模拟数据）",
        label="打开飞书帮助中心",
        url="https://www.feishu.cn/hc/zh-CN/",
        image=image,
    )
    return chain(
        "TCL 飞书隔离验证（仅手动）",
        [
            node("手动验证", "manualTrigger", {}, 0),
            code(
                "仅使用模拟数据",
                "return [{json:{day:$now.toFormat('yyyyMMdd'),..."
                + json.dumps(sample, ensure_ascii=False)
                + "}}];",
                220,
            ),
            invoke("校验集团卡片", child, 440, 0),
        ],
        NO_HISTORY.copy(),
    )
