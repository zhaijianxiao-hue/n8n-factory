import json
import subprocess

import pytest

from dual_push import (
    BASE,
    LAYOUT,
    bind_routes,
    ROUTES,
    add_branches,
    chain,
    node,
    sender,
    smoke_parent,
    station_branches,
    tcl_only,
)


def run_code(node, item, mode="production", refs=None):
    source = """const {src,item,mode,refs}=JSON.parse(require('fs').readFileSync(0,'utf8'));
const f=new Function('$input','$execution','$','$now',src);
console.log(JSON.stringify(f({first:()=>item,all:()=>[item]},{mode},name=>({first:()=>refs[name]}),
{toFormat:()=> '20261218'})));"""
    return json.loads(
        subprocess.check_output(
            ["node", "-e", source],
            input=json.dumps(
                dict(src=node["parameters"]["jsCode"], item=item, mode=mode, refs=refs)
            ).encode(),
        )
    )


@pytest.fixture(autouse=True)
def local_routes(monkeypatch):
    for key in list(ROUTES):
        monkeypatch.delitem(ROUTES, key)
    for key, routes in bind_routes(
        {code: "fixture_" + code for code in LAYOUT}
    ).items():
        monkeypatch.setitem(ROUTES, key, routes)


def test_reject_incomplete_and_duplicate_bindings():
    with pytest.raises(ValueError):
        bind_routes({})
    with pytest.raises(ValueError):
        bind_routes(dict.fromkeys(LAYOUT, "same"))


def test_scope():
    assert len(ROUTES) == 9
    assert sum(len(v) for v in ROUTES.values()) == 20
    assert sorted(t for v in ROUTES.values() for t in v) == ["H01"] * 6 + [
        "H02",
        "H03",
        "H04",
    ] + ["H05"] * 10 + ["H06"]


def test_sender_isolated_and_checks_receipt():
    chat = "oc_" + "1" * 32
    w = sender("mock", {"TEST": chat}, ["caller"])
    nodes = {n["name"]: n for n in w["nodes"]}
    assert "app_secret" not in json.dumps(w)
    assert w["settings"]["saveDataSuccessExecution"] == "none"
    item = {
        "json": {
            "route": "TEST",
            "title": "测试",
            "url": "https://example.org",
            "label": "详情",
            "day": "20261218",
            "image": "QUJD",
        }
    }
    prepared = run_code(nodes["核对目标"], item)[0]
    assert prepared["json"]["chat"] == chat
    assert "oc_" not in prepared["json"]["uuid"]
    refs = {"核对目标": prepared}
    sent = run_code(
        nodes["生成群卡片"],
        {"json": {"code": 0, "data": {"image_key": "img_new"}}},
        refs=refs,
    )[0]["json"]
    assert sent["receive_id"] == chat
    assert json.loads(sent["content"])["body"]["elements"][0]["img_key"] == "img_new"
    for response, status in [
        ({"code": 0}, "unknown"),
        ({"code": 230002}, "failed"),
        ({"error": "secret"}, "unknown"),
        ({"code": 0, "data": {"message_id": "om_a", "chat_id": chat}}, "sent"),
    ]:
        receipt = run_code(nodes["核对发送回执"], {"json": response}, refs=refs)[0][
            "json"
        ]
        assert receipt["status"] == status
        assert "secret" not in str(receipt)
    assert (
        run_code(nodes["核对目标"], {"json": {**item["json"], "route": "F06-1"}}) == []
    )


def test_fail_closed():
    with pytest.raises(ValueError):
        add_branches({"id": "unlisted"}, "sender")
    with pytest.raises(ValueError):
        sender("mock", {}, [])
    w = smoke_parent("sender", "QUJD")
    assert "scheduleTrigger" not in json.dumps(w)
    assert "oc_" not in json.dumps(w)


def test_preserve_source_and_split_two_order_cards():
    wid = next(w for w, ids in ROUTES.items() if ids == ("H03", "H04"))
    w = {
        "id": wid,
        "active": True,
        "versionId": "published",
        "activeVersionId": "published",
        "name": "orders",
        "nodes": [],
        "connections": {},
        "settings": {"executionOrder": "v1"},
    }
    for suffix, title in [("", "汇总"), ("1", "业务经理")]:
        card = {
            "header": {"title": {"content": title}},
            "elements": [
                {
                    "actions": [
                        {"url": "https://example.org", "text": {"content": "查看"}}
                    ]
                }
            ],
        }
        branch = chain(
            title,
            [
                node(
                    "picture" + suffix,
                    "extractFromFile",
                    {"destinationKey": "image_base64"},
                    0,
                ),
                node(
                    "auth" + suffix,
                    "httpRequest",
                    {"url": BASE + "auth/v3/tenant_access_token/internal"},
                    1,
                ),
                node("pack" + suffix, "code", {}, 2),
                node(
                    "upload" + suffix, "httpRequest", {"url": BASE + "im/v1/images"}, 3
                ),
                node(
                    "上传图片到飞书" + suffix,
                    "httpRequest",
                    {
                        "url": BASE + "bot/v2/hook/mock",
                        "jsonBody": "=" + json.dumps({"card": card}),
                    },
                    4,
                ),
            ],
            {},
        )
        w["nodes"].extend(branch["nodes"])
        w["connections"].update(branch["connections"])
    w["activeVersion"] = {"nodes": w["nodes"], "connections": w["connections"]}
    result = add_branches(w, "child")
    assert result["nodes"][:10] == w["nodes"]
    assert len(tcl_only(result, wid, "child")["nodes"]) == 6
    chats = {
        k: "oc_" + str(i) * 32
        for i, k in enumerate(["H01", "H02", "H03", "H04", "H05", "H06"])
    }
    guard = sender("fake", chats, list(ROUTES))["nodes"][1]
    for i, suffix in enumerate(["", "1"]):
        edge = result["connections"]["picture" + suffix]["main"][0]
        assert edge[0]["node"] == "auth" + suffix and len(edge) == 2
        pack = next(n for n in result["nodes"] if n["name"] == edge[1]["node"])
        item = {"json": {"image_base64": "QUJD"}}
        assert run_code(pack, item, "test") == []
        data = run_code(pack, item)[0]
        assert data["json"]["title"] == ["汇总", "业务经理"][i]
        assert run_code(guard, data)[0]["json"]["chat"] == chats[ROUTES[wid][i]]
    with pytest.raises(ValueError):
        add_branches(dict(w, versionId="draft"), "child")
    with pytest.raises(ValueError):
        add_branches(w | result | {"activeVersion": result}, "child")


def test_station_keeps_unpublished_agent_and_six_separate_images():
    wid = "fixture_F05"
    src = {
        "id": wid,
        "name": "station",
        "active": True,
        "activeVersionId": "published",
        "versionId": "draft",
        "settings": {"executionOrder": "v1"},
    }
    nodes = [node("If", "if", {}, -200)]
    connections = {"If": {"main": [[], []]}}
    for i in range(6):
        suffix = str(i) if i else ""
        title = "材料" + str(i)
        body = {
            "card": {
                "header": {"title": {"content": title}},
                "elements": [
                    {
                        "actions": [
                            {
                                "url": "https://example.org/" + str(i),
                                "text": {"content": "查看"},
                            }
                        ]
                    }
                ],
            }
        }
        arm = chain(
            title,
            [
                node(
                    "extract" + suffix,
                    "extractFromFile",
                    {"destinationKey": "image_base64"},
                    0,
                ),
                node(
                    "auth" + suffix,
                    "httpRequest",
                    {"url": BASE + "auth/v3/tenant_access_token/internal"},
                    1,
                ),
                node("pack" + suffix, "code", {}, 2),
                node(
                    "upload" + suffix, "httpRequest", {"url": BASE + "im/v1/images"}, 3
                ),
                node(
                    "上传图片到飞书" + suffix,
                    "httpRequest",
                    {
                        "url": BASE + "bot/v2/hook/mock",
                        "jsonBody": "=" + json.dumps(body),
                    },
                    4,
                ),
            ],
            {},
        )
        nodes.extend(arm["nodes"])
        connections.update(arm["connections"])
        connections["If"]["main"][0].append(
            {"node": "extract" + suffix, "type": "main", "index": 0}
        )
    agent = {
        "name": "AI Agent",
        "id": "draft",
        "type": "@n8n/n8n-nodes-langchain.agent",
        "parameters": {},
    }
    draft_if = {
        "main": [
            connections["If"]["main"][0],
            [{"node": "AI Agent", "type": "main", "index": 0}],
        ]
    }
    src.update(
        activeVersion={
            "nodes": nodes,
            "connections": connections,
            "versionId": "published",
        },
        nodes=nodes + [agent],
        connections=connections | {"If": draft_if},
    )
    published, draft = station_branches(src, "child")
    assert (
        agent not in published["nodes"]
        and draft["nodes"][: len(nodes) + 1] == src["nodes"]
    )
    assert published["connections"]["If"]["main"][1] == []
    assert draft["connections"]["If"] == draft_if
    assert draft["nodes"][-12:] == published["nodes"][-12:]
    outputs = []
    for i in range(6):
        pack = published["nodes"][len(nodes) + 2 * i]
        data = run_code(pack, {"json": {"image_base64": str(i)}})[0]
        assert data["json"]["title"] == "材料" + str(i)
        assert data["json"]["route"] == f"{wid}-{i}"
        outputs.append(data["json"]["route"])
    assert len(set(outputs)) == 6
    for graph in (draft, published):
        names = [n["name"] for n in graph["nodes"]]
        result = tcl_only(graph, wid, "child")
        assert len(result["nodes"]) == len(names) - 24
        assert graph["connections"]["If"] == result["connections"]["If"]
        assert "hook/mock" not in json.dumps(result)
        assert len(graph["connections"]["extract"]["main"][0]) == 2
        assert result["nodes"][-12:] == graph["nodes"][-12:]
        for i in range(6):
            key = "extract" + (str(i) if i else "")
            assert (
                result["connections"][key]["main"][0]
                == graph["connections"][key]["main"][0][1:]
            )
        with pytest.raises(ValueError):
            tcl_only(graph, wid, "different")
        graph["connections"]["upload"]["main"][0].append(
            {"node": "If", "type": "main", "index": 0}
        )
        with pytest.raises(ValueError):
            tcl_only(graph, wid, "child")
    with pytest.raises(ValueError):
        station_branches(src | {"nodes": src["nodes"] + [agent]}, "child")
