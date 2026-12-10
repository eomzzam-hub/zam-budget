#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZAM 수입 지출 관리 — PIN 잠금 흐름과 이 기기 저장 검사 (가짜 DOM, quickjs)

1) 처음에는 잠금 화면이 떠 있다
2) 틀린 PIN → 열리지 않고 '비밀번호가 틀렸습니다'
3) 810716 → 열리고, PIN 을 기기에 기억한다(localStorage)
4) 저장 → 이 기기 목록에 남고, 앱을 다시 켜도(readLocal) 남아 있다
5) 수정 → 같은 id 는 한 건으로 덮어쓴다
6) 삭제
7) 잠금(🔒) → 기억한 PIN 을 지우고 다시 잠근다

사용: python3 test/test_pin.py
"""
import json
import pathlib
import re
import sys

import esprima
import quickjs

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
APP = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", HTML, re.S)[0]

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


STUB = r"""
var __store = {};

function CL_(el){
  this.el = el;
  this.s = {};
}
CL_.prototype.add = function(c){ this.s[c] = true; };
CL_.prototype.remove = function(c){ delete this.s[c]; };
CL_.prototype.contains = function(c){ return !!this.s[c]; };
CL_.prototype.toggle = function(c, on){
  if (on === undefined) on = !this.s[c];
  if (on) this.s[c] = true; else delete this.s[c];
  return !!this.s[c];
};

function El_(id){
  this.id = id;
  this.classList = new CL_(this);
  this.value = '';
  this.textContent = '';
  this.innerHTML = '';
  this.disabled = false;
  this.attributes = {};
  this.style = {};
}
El_.prototype.addEventListener = function(){};
El_.prototype.setAttribute = function(k, v){ this.attributes[k] = v; };
El_.prototype.getAttribute = function(k){ return this.attributes[k] === undefined ? null : this.attributes[k]; };
El_.prototype.querySelectorAll = function(){ return []; };
El_.prototype.querySelector = function(){ return null; };
El_.prototype.focus = function(){};
El_.prototype.closest = function(){ return null; };

var __els = {};
var document = {
  readyState: 'loading',
  hidden: false,
  body: new El_('body'),
  getElementById: function(id){ if (!__els[id]) __els[id] = new El_(id); return __els[id]; },
  querySelectorAll: function(){ return []; },
  addEventListener: function(){}
};
var navigator = {};
var window = { addEventListener: function(){}, scrollY: 0 };
var history = { state: null, pushState: function(s){ this.state = s; }, back: function(){} };

var localStorage = {
  getItem: function(k){ return __store[k] === undefined ? null : __store[k]; },
  setItem: function(k, v){ __store[k] = String(v); },
  removeItem: function(k){ delete __store[k]; }
};

var __timers = [];
function setTimeout(fn, ms){ __timers.push(fn); return __timers.length; }
function clearTimeout(){}
function setInterval(fn, ms){ return 0; }
function clearInterval(){}
function AbortController(){ this.signal = null; this.abort = function(){}; }
function fetch(){ return Promise.reject(new Error('no network')); }
"""

ctx = quickjs.Context()
ctx.eval(STUB)
ctx.eval(APP)


def drain():
    for _ in range(2000):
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


# 이 시험은 '이 기기 저장' 모드만 본다 — 배포본에 들어 있는 서버 주소는 잠시 비워 둔다
ev("API_URL = '';")
# boot 은 readyState='loading' 이라 DOMContentLoaded 리스너만 걸고 끝난다 → 직접 화면을 세운다
ev("showLock(''); renderAll();")

print("[1] 처음 상태")
check("잠금 화면이 떠 있다", js("$('lockScreen').classList.contains('show')") is True)
check("기억한 PIN 없음", js("storedPin()") == "")

print("[2] 틀린 PIN")
ev("unlock('111111')")
check("열리지 않는다", js("$('lockScreen').classList.contains('show')") is True)
check("안내 문구", js("$('lockMsg').textContent") == "비밀번호가 틀렸습니다", js("$('lockMsg').textContent"))
check("PIN 저장 안 함", js("storedPin()") == "")

print("[3] 맞는 PIN")
ev("unlock('810716')")
check("잠금이 풀린다", js("$('lockScreen').classList.contains('show')") is False)
check("PIN 을 기기에 기억", js("storedPin()") == "810716")
check("이 기기 모드", js("state.mode") == "local")

print("[4] 저장")
ev("saveEntry({date:'2026-12-03', type:'expense', category:'신용카드', amount:452000, memo:'12월 카드값'})")
check("목록 1건", js("state.entries.length") == 1, js("state.entries.length"))
check("기기에 남는다", js("readLocal().length") == 1, js("readLocal()"))
check("캐시에도 남는다", js("cacheLoad().length") == 1)
check("금액", js("state.entries[0].amount") == 452000)
check("id 생김", js("state.entries[0].id").startswith("e"), js("state.entries[0].id"))

ev("saveEntry({date:'2026-12-05', type:'expense', category:'교육비', amount:250000, exclude_total:true, memo:'태권도'})")
check("2건", js("state.entries.length") == 2)
check("교육비 카드포함", js("state.entries[0].exclude_total") is True)
check("총 지출에서 빠짐", js("calcTotals(state.entries).expense") == 452000,
      js("calcTotals(state.entries)"))
check("남은 돈", js("calcTotals(state.entries).remain") == -452000)

print("[5] 수정")
first_id = js("state.entries[1].id")
ev("saveEntry({id:'%s', date:'2026-12-03', type:'expense', category:'신용카드', amount:500000})" % first_id)
check("한 건으로 덮어쓴다", js("state.entries.length") == 2, js("state.entries.length"))
check("금액 바뀜", js("state.entries.filter(function(e){return e.id==='%s';})[0].amount" % first_id) == 500000)

print("[6] 삭제")
ev("deleteEntry('%s')" % first_id)
check("1건 남음", js("state.entries.length") == 1)
check("기기에도 반영", js("readLocal().length") == 1)

print("[7] 잠금")
ev("lockNow()")
check("다시 잠긴다", js("$('lockScreen').classList.contains('show')") is True)
check("기억한 PIN 지움", js("storedPin()") == "")
check("캐시도 지움", js("cacheLoad()") is None)

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
