import hashlib
import json
import subprocess
from datetime import date

import pytest
from fastapi import HTTPException

import workflow
from factory_render import board_url

ORIGIN = "https://example.org"
TEST = "oc_" + "a" * 32
FORMAL = "oc_" + "b" * 32


def make_graph(monkeypatch, **options):
    nodes = [{"name": "input"}, {"name": "route"}, workflow.code("生成群卡片", """
const card={body:{elements:[{tag:'img'},{tag:'button'}]}};
return [{json:{receive_id:'demo',content:JSON.stringify(card)}}];""", 0), {"name": "receipt"}]
    digest = hashlib.sha256(json.dumps(nodes, sort_keys=True).encode()).hexdigest()
    monkeypatch.setattr(workflow, "SENDER_DIGEST", digest)
    sender = dict(id=workflow.SENDER, active=True, nodes=nodes, activeVersion={"nodes": nodes},
                  versionId="one", activeVersionId="one")
    credential = dict(id="test", type="httpHeaderAuth", name="test")
    return workflow.build(sender, credential, "http://example.org/factory-board", ORIGIN,
                          TEST, **options)


def test_preview_cannot_send(monkeypatch):
    graph = make_graph(monkeypatch)
    assert graph["nodes"][1]["disabled"]
    assert graph["settings"]["timezone"] == "Asia/Shanghai"
    assert graph["nodes"][1]["parameters"]["rule"]["interval"][0]["expression"] == "0 0 12 * * *"
    assert graph["nodes"][-1]["name"] == "核对目标"
    assert "preview:true" in graph["nodes"][-1]["parameters"]["jsCode"]
    assert FORMAL not in json.dumps(graph)


def test_same_chat_rejected(monkeypatch):
    with pytest.raises(ValueError):
        make_graph(monkeypatch, production_chat=TEST)


def test_noon_uses_formal_chat_and_manual_stays_in_test(monkeypatch):
    graph = make_graph(monkeypatch, preview=False, production_chat=FORMAL)
    assert not graph["nodes"][1]["disabled"]
    assert graph["settings"]["timezone"] == "Asia/Shanghai"
    assert graph["nodes"][1]["parameters"]["rule"]["interval"][0]["expression"] == "0 0 12 * * *"
    scripts = {n["name"]: n["parameters"]["jsCode"] for n in graph["nodes"]
               if n.get("type") == "n8n-nodes-base.code"}
    script = """
const assert = require('node:assert/strict');
const scripts = JSON.parse(require('fs').readFileSync(0,'utf8'));
const date = '2026-12-23';
const clock = {setZone(zone) {
  assert.equal(zone,'Asia/Shanghai');
  return {minus(delta) {
    assert.deepEqual(delta,{days:1});
    return {toISODate:()=>date};
  }};
}};
function route(manual, scheduled, mode) {
  const trigger = name => ({isExecuted:name==='手动测试群'?manual:scheduled});
  const day = new Function('$','$execution','$now',scripts['统计日期和投递环境']);
  const ctx = day(trigger,{mode},clock)[0];
  const r = {report_date:date,sha256:'a'.repeat(64),image_base64:'iVBORw0KGgo',
    url:'https://example.org/reports/factory-operations-dashboard?display_token=sample&report_date='+date};
  return new Function('$input','$',scripts['核对目标'])(
    {all:()=>[r],first:()=>({json:r})},()=>({first:()=>ctx}))[0].json;
}
const prod = route(false,true,'production');
assert.equal(prod.chat,'oc_'+'b'.repeat(32));
assert.equal(prod.title,'工厂运营监控看板 · '+date);
assert.equal(prod.label,'查看详情');
const card = JSON.parse(new Function(scripts['生成群卡片'])()[0].json.content);
const elements = card.body.elements;
assert.deepEqual(elements.map(e=>e.tag),['img','button','markdown']);
assert.equal(elements[2].content,"<font color='grey'>需使用公司内网</font>");
assert.equal(elements[2].text_size,'notation');
assert.equal(elements[2].text_align,'center');
assert.equal(prod.uuid,'factory-production-'+date);
for (const mode of ['manual','production']) {
  const test = route(true,false,mode);
  assert.equal(test.label,prod.label);
  assert.equal(test.chat,'oc_'+'a'.repeat(32));
  assert.notEqual(test.uuid,prod.uuid);
}
assert.throws(()=>route(false,true,'manual'));
assert.throws(()=>route(true,true,'production'));
assert.throws(()=>route(false,false,'production'));
"""
    subprocess.run(["node", "-e", script], input=json.dumps(scripts).encode(), check=True)


def test_guarded_send_and_receipt(monkeypatch):
    graph = make_graph(monkeypatch, preview=False)
    assert graph["nodes"][1]["disabled"]
    scripts = {n["name"]: n["parameters"]["jsCode"] for n in graph["nodes"]
               if n.get("type") == "n8n-nodes-base.code"}
    script = """
const assert = require('node:assert/strict');
const scripts = JSON.parse(require('fs').readFileSync(0,'utf8'));
const ctx = {date:'2026-01-01',route:'test'};
const r = {report_date:ctx.date,sha256:'0'.repeat(64),image_base64:'iVBORw0KGgo',
 url:'https://example.org/reports/factory-operations-dashboard?display_token=sample&report_date='+ctx.date};
function run(name, json, prev) {
 const input = {all:()=>[json],first:()=>({json})};
 return new Function('$input','$',scripts[name])(input,()=>({first:()=>({json:prev})}))[0].json;
}
const p = run('核对目标',r,ctx);
assert.equal(p.chat, 'oc_'+'a'.repeat(32));
assert.throws(()=>run('核对目标',r,{...ctx,route:'production'}));
assert.throws(()=>run('核对目标',{...r,report_date:'2025-12-31'},ctx));
assert.throws(()=>run('核对目标',{...r,image_base64:''},ctx));
const ok = {code:0,data:{chat_id:p.chat,message_id:'demo'}};
assert.equal(run('核对发送回执',ok,p).status,'sent');
assert.throws(()=>run('核对发送回执',{code:0,data:{chat_id:p.chat}},p));
assert.throws(()=>run('核对发送回执',ok,{...p,chat:'other'}));
"""
    subprocess.run(["node", "-e", script], input=json.dumps(scripts).encode(), check=True)


def test_render_url():
    day = date(2026, 1, 1)
    assert board_url(ORIGIN, "x" * 43, day).endswith("&report_date=2026-01-01")
    with pytest.raises(HTTPException):
        board_url(ORIGIN, "", day)
