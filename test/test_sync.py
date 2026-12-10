#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""앱 ↔ Code.gs 주고받기 검사 (한 컨텍스트에서 가짜 스프레드시트 + 가짜 네트워크).

1) 저장 한 번에 요청 1회 — 쓰기 응답에 최신 목록이 함께 와서 다시 읽지 않는다
2) 수정도 1회 — 시트 한 줄 유지
3) 삭제도 1회 — 목록에서 빠진다
4) 카드포함(교육비) 왕복, 금액·날짜 보존
5) 잠금 상태에서 PIN 이 틀리면 서버가 PIN_INVALID, 앱이 '비밀번호가 틀렸습니다'
6) 이 기기에만 있던 기록을 서버로 옮긴다(서버가 비었을 때 한 번)

사용: python3 test/test_sync.py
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


def build():
    ctx = quickjs.Context()
    ctx.eval(MOCK_DOM)
    ctx.eval(MOCK_GAS)
    ctx.eval(GS)
    ctx.eval(APP)
    # 실제 서버(doGet/doPost)로 바로 이어지는 가짜 네트워크
    ctx.eval(r"""
    var __calls = [];
    fetch = function(url, opts){
      opts = opts || {};
      __calls.push({ url: url, method: opts.method || 'GET', body: opts.body || '' });
      var out;
      if (opts.method === 'POST'){
        out = doPost({ postData: { contents: opts.body } });
      } else {
        var q = {};
        var qs = String(url).split('?')[1] || '';
        qs.split('&').forEach(function(kv){
          if (!kv) return;
          var p = kv.split('=');
          q[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || '');
        });
        out = doGet({ parameter: q });
      }
      return Promise.resolve({ text: function(){ return Promise.resolve(out.getContent()); } });
    };
    """)
    return ctx


ctx = build()


def drain():
    for _ in range(4000):
        try:
            if not ctx.execute_pending_job():
                return
        except Exception:  # noqa: BLE001
            return


def ev(expr):
    r = ctx.eval(expr)
    drain()
    return r


def js(expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


def calls():
    return js("__calls.length")


def reset_calls():
    ev("__calls = [];")


def server_rows():
    return js("__sheets['1pXbB9bHQ3iNs01rubt_5qfb_ZETqppPBSTukZZpHzdQ'].sheets['내역'].getLastRow() - 1")


# 앱을 서버 모드로 세운다
ev("API_URL = 'https://script.google.com/macros/s/TEST/exec';")
ev("savePin('810716'); state.mode = 'server'; state.pendingPin = '';")
ev("showLock(''); renderAll();")

print("[1] 저장 — 왕복 1회")
reset_calls()
ev("saveEntry({date:'2026-12-03', type:'expense', category:'신용카드', amount:452000, memo:'12월 카드값'})")
check("요청 1회", calls() == 1, calls())
check("시트 1줄", server_rows() == 1, server_rows())
check("화면 목록 1건", js("state.entries.length") == 1, js("state.entries.length"))
check("금액 보존", js("state.entries[0].amount") == 452000)
check("모드 서버", js("state.mode") == "server")

print("[2] 수정 — 왕복 1회")
first_id = js("state.entries[0].id")
reset_calls()
ev("saveEntry({id:'%s', date:'2026-12-03', type:'expense', category:'신용카드', amount:500000, memo:'카드값 정정'})" % first_id)
check("요청 1회", calls() == 1, calls())
check("시트 한 줄 유지", server_rows() == 1, server_rows())
check("값 바뀜", js("state.entries[0].amount") == 500000)
check("메모 바뀜", js("state.entries[0].memo") == "카드값 정정")

print("[3] 카드포함 왕복")
reset_calls()
ev("saveEntry({date:'2026-12-05', type:'expense', category:'교육비', amount:250000, exclude_total:true, memo:'태권도'})")
check("요청 1회", calls() == 1, calls())
edu = js("state.entries.filter(function(e){return e.category==='교육비';})[0]")
check("카드포함 유지", edu["exclude_total"] is True, edu)
check("총 지출에서 빠짐", js("calcTotals(state.entries).expense") == 500000, js("calcTotals(state.entries)"))
check("항목 합계엔 들어감", js("catTotals(state.entries).filter(function(c){return c.category==='교육비';})[0].amount") == 250000)

print("[4] 삭제 — 왕복 1회")
reset_calls()
ev("deleteEntry('%s')" % first_id)
check("요청 1회", calls() == 1, calls())
check("시트 1줄", server_rows() == 1, server_rows())
check("화면 1건", js("state.entries.length") == 1)

print("[5] PIN")
ev("savePin('')")
ev("unlock('000000')")
check("틀린 PIN → 안내", js("$('lockMsg').textContent") == "비밀번호가 틀렸습니다", js("$('lockMsg').textContent"))
check("PIN 저장 안 함", js("storedPin()") == "")

print("[6] 이 기기 기록 → 서버로 한 번")
# 서버를 비우고, 이 기기에만 2건을 둔 상태에서 처음 연결
ev("__sheets['1pXbB9bHQ3iNs01rubt_5qfb_ZETqppPBSTukZZpHzdQ'].sheets['내역'].cells = {};")
ev("localStorage.removeItem('zam_budget_migrated');")
ev("localStorage.setItem('zam_budget_data_v1', JSON.stringify({v:1, entries:["
   "{id:'L1', date:'2026-11-01', type:'expense', category:'보험', amount:120000},"
   "{id:'L2', date:'2026-11-02', type:'income', category:'급여', amount:3000000}]}));")
ev("savePin('810716'); state.pendingPin = '';")
ev("maybeMigrate([])")
check("서버에 2건", server_rows() == 2, server_rows())
check("이전 표시", js("localStorage.getItem('zam_budget_migrated')") == "1")
ev("maybeMigrate([])")
check("두 번 옮기지 않음", server_rows() == 2, server_rows())

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
