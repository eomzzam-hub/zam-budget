#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""새로고침으로 입력이 사라지던 문제의 재발 방지 검사.

1) 저장을 누르면 서버 응답을 기다리지 않고 이 기기(localStorage)에 먼저 들어간다
2) 저장 요청이 끝나기 전에 앱이 다시 열려도(요청 끊김) 큐에 남아 다음에 다시 보낸다
3) 방금 저장한 뒤 늦게 도착한 옛 getData 응답은 화면을 되돌리지 않는다
4) 아직 못 보낸 저장은 서버 목록을 받아도(서버가 모르고 응답해도) 사라지지 않는다
5) 못 보낸 삭제는 새로고침해도 되살아나지 않는다
6) 자주 부른 새로고침(겹침)은 요청을 하나로 합친다

사용: python3 test/test_outbox.py
"""
import json
import pathlib
import re
import sys

import esprima
import quickjs

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent

HTML = (ROOT / "index.html").read_text(encoding="utf-8")
APP = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", HTML, re.S)[0]
GS = (ROOT / "Code.gs").read_text(encoding="utf-8")
MOCK_GAS = (HERE / "mock_gas.js").read_text(encoding="utf-8")
MOCK_DOM = (HERE / "mock_dom.js").read_text(encoding="utf-8")

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


NET = r"""
var __calls = [];
var __holdGet = false;
var __holdPost = false;
var __defer = [];
function __res(out){ return { ok: true, text: function(){ return Promise.resolve(out.getContent()); } }; }
function __q(url){
  var q = {};
  var qs = String(url).split('?')[1] || '';
  qs.split('&').forEach(function(kv){
    if (!kv) return;
    var p = kv.split('=');
    q[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || '');
  });
  return q;
}
fetch = function(url, opts){
  opts = opts || {};
  var method = opts.method || 'GET';
  __calls.push({ url: url, method: method, body: opts.body || '' });
  if (method === 'POST'){
    if (__holdPost){
      // 요청이 서버에 닿기 전에 끊긴 것으로 본다
      return new Promise(function(resolve){
        __defer.push(function(){ resolve(__res(doPost({ postData: { contents: opts.body } }))); });
      });
    }
    return Promise.resolve(__res(doPost({ postData: { contents: opts.body } })));
  }
  var go = doGet({ parameter: __q(url) });
  if (__holdGet){
    return new Promise(function(resolve){ __defer.push(function(){ resolve(__res(go)); }); });
  }
  return Promise.resolve(__res(go));
};
"""


def build(store=None):
    ctx = quickjs.Context()
    ctx.eval(MOCK_DOM)
    if store:
        ctx.eval("__store = %s;" % json.dumps(store))
    ctx.eval(MOCK_GAS)
    ctx.eval(GS)
    ctx.eval(APP)
    ctx.eval(NET)
    return ctx


def drain(ctx):
    for _ in range(6000):
        try:
            if not ctx.execute_pending_job():
                return
        except Exception:  # noqa: BLE001
            return


def ev(ctx, expr):
    r = ctx.eval(expr)
    drain(ctx)
    return r


def js(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


def store(ctx):
    return js(ctx, "__store")


def rows(ctx):
    sid = "1pXbB9bHQ3iNs01rubt_5qfb_ZETqppPBSTukZZpHzdQ"
    return js(ctx, "(__sheets['%s'] && __sheets['%s'].sheets['내역']) ? "
                   "__sheets['%s'].sheets['내역'].getLastRow() - 1 : 0" % (sid, sid, sid))


def start(ctx):
    ev(ctx, "API_URL = 'https://script.google.com/macros/s/TEST/exec';")
    ev(ctx, "savePin('810716'); state.mode = 'server'; state.pendingPin = '';")


print("[1] 저장은 서버 응답을 기다리지 않고 이 기기에 먼저 들어간다")
ctx = build()
start(ctx)
ev(ctx, "__holdPost = true;")          # 서버 응답이 끝나지 않는 상황(요청이 끊긴 것과 같다)
ev(ctx, "saveEntry({date:'2026-12-10', type:'expense', category:'보험', amount:120000, memo:'실손'})")
check("화면에 바로 있음", js(ctx, "state.entries.length") == 1)
check("이 기기에 남음", js(ctx, "readLocal().length") == 1)
check("큐에 남음", js(ctx, "queueCount()") == 1)
check("서버에는 아직 없음", rows(ctx) == 0)

print("[2] 요청이 끊긴 채 앱을 다시 열어도 큐가 남아 다시 보낸다")
saved = store(ctx)
ctx2 = build(saved)                     # 페이지를 다시 연 것과 같다(같은 localStorage)
start(ctx2)
check("다시 열어도 목록에 있음", js(ctx2, "readLocal().length") == 1)
check("다시 열어도 큐에 있음", js(ctx2, "queueCount()") == 1)
ev(ctx2, "syncNow(true)")
check("큐를 서버로 보냄", rows(ctx2) == 1, rows(ctx2))
check("큐 비움", js(ctx2, "queueCount()") == 0)
check("화면 1건", js(ctx2, "state.entries.length") == 1)

print("[3] 늦게 도착한 옛 getData 응답은 방금 저장한 것을 지우지 않는다")
ctx3 = build()
start(ctx3)
ev(ctx3, "saveEntry({date:'2026-12-10', type:'expense', category:'기타', amount:1000, memo:'먼저'})")
ev(ctx3, "__holdGet = true; syncNow(true);")     # 옛 목록을 향한 요청을 붙잡아 둔다
ev(ctx3, "saveEntry({date:'2026-12-10', type:'expense', category:'교육비', amount:250000, memo:'학원'})")
check("새 저장이 서버에 들어감", rows(ctx3) == 2, rows(ctx3))
ev(ctx3, "var f = __defer.shift(); if (f) f();")   # 옛 응답 도착(그때는 1건)
check("옛 응답에 화면이 되돌아가지 않음", js(ctx3, "state.entries.length") == 2, js(ctx3, "state.entries.length"))

print("[4] 못 보낸 저장은 서버 목록을 받아도 사라지지 않는다")
ctx4 = build()
start(ctx4)
ev(ctx4, "__holdPost = true;")
ev(ctx4, "saveEntry({date:'2026-12-10', type:'income', category:'기타수입', amount:30000, memo:'중고판매'})")
ev(ctx4, "adoptServer([], 999)")                  # 서버는 이 저장을 모르는 목록을 준다
check("서버 응답 뒤에도 남음", js(ctx4, "state.entries.length") == 1, js(ctx4, "state.entries.length"))
check("그대로 큐에 있음", js(ctx4, "queueCount()") == 1)

print("[5] 못 보낸 삭제는 새로고침해도 되살아나지 않는다")
ctx5 = build()
start(ctx5)
ev(ctx5, "saveEntry({date:'2026-12-10', type:'expense', category:'기타', amount:5000, memo:'지울 것'})")
sid = js(ctx5, "state.entries[0].id")
ev(ctx5, "__holdPost = true;")
ev(ctx5, "deleteEntry('%s')" % sid)
check("화면에서 지움", js(ctx5, "state.entries.length") == 0)
ev(ctx5, "adoptServer([{id:'%s', date:'2026-12-10', type:'expense', category:'기타', amount:5000, memo:'지울 것'}], 555)" % sid)
check("서버 목록에 있어도 안 되살아남", js(ctx5, "state.entries.length") == 0)

print("[6] 겹친 새로고침은 요청을 하나로 합친다")
ctx6 = build()
start(ctx6)
ev(ctx6, "saveEntry({date:'2026-12-10', type:'expense', category:'기타', amount:7000})")
ev(ctx6, "__calls = [];")
ev(ctx6, "syncNow(true); syncNow(true); syncNow(true);")
check("요청 1회", js(ctx6, "__calls.length") == 1, js(ctx6, "__calls.length"))

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
