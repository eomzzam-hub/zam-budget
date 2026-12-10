#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""당겨서 새로고침 손짓 검사 — 손가락 세 이벤트(start·move·end)로 알약과 새로고침이 어떻게 도는지.

1) 62px 아래로 당기면 '당겨서 새로고침' → 65px 를 넘기면 '놓으면 새로고침'
2) 놓으면 새로고침이 한 번 돌고 '새로고침 중...' → '새로고침 완료'
3) 임계치에 못 미치면 놓아도 새로고침하지 않는다
4) 스크롤이 내려가 있거나 내역 창이 열려 있으면 손짓을 가져가지 않는다
5) 새로고침 중에 또 당겨도 두 번 돌지 않는다

사용: python3 test/test_pull.py
"""
import json
import pathlib
import re
import sys

import quickjs

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
APP = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", HTML, re.S)[0]
MOCK_DOM = (HERE / "mock_dom.js").read_text(encoding="utf-8")

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


ctx = quickjs.Context()
ctx.eval(MOCK_DOM)
ctx.eval(APP)
ctx.eval(r"""
var __refresh = 0;
var __held = false;
var __resolveR = null;
var __el = new El_('pullRefresh');
var __text = new El_('pullText');
var __ico = new El_('pullIco');
var __scroll = 0;
var __blocked = false;
var pullT = createPullToRefresh({
  el: __el, textEl: __text, iconEl: __ico, threshold: 65, maxPull: 112,
  getScrollY: function(){ return __scroll; },
  isBlocked: function(){ return __blocked; },
  onRefresh: function(){ __refresh++; return __held ? new Promise(function(r){ __resolveR = r; }) : Promise.resolve(true); },
  settleMs: 0
});
function touch(y, target){ return { touches: [{ clientY: y }], target: target || null, cancelable: true }; }
""")


def ev(expr):
    r = ctx.eval(expr)
    for _ in range(2000):
        try:
            if not ctx.execute_pending_job():
                break
        except Exception:  # noqa: BLE001
            break
    return r


def js(expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


print("[1] 당기는 동안 문구·아이콘")
check("시작", js("pullT.start(touch(300))") is True)
js("pullT.move(touch(340))")
check("조금 당기면 '당겨서 새로고침'", js("__text.textContent") == "당겨서 새로고침", js("__text.textContent"))
check("아래 화살표", js("__ico.textContent") == "↓")
check("브라우저 스크롤 막음", js("pullT.move(touch(400))") is True)
check("임계치 넘으면 '놓으면 새로고침'", js("__text.textContent") == "놓으면 새로고침", js("__text.textContent"))
check("클래스 ready", js("__el.classList.contains('ready')") is True)

print("[2] 놓으면 한 번 새로고침 · 완료 표시")
check("놓음", js("pullT.end()") is True)
check("새로고침 1회", js("__refresh") == 1, js("__refresh"))
check("'새로고침 중...'", js("__text.textContent") == "새로고침 중...", js("__text.textContent"))
ev("")
check("'새로고침 완료'", js("__text.textContent") == "새로고침 완료", js("__text.textContent"))

print("[3] 임계치에 못 미치면 안 돈다")
ev("__refresh = 0;")
js("pullT.start(touch(300))")
js("pullT.move(touch(330))")
check("놓음", js("pullT.end()") is False)
check("새로고침 안 함", js("__refresh") == 0)

print("[4] 스크롤·창이 열려 있으면 양보")
ev("__scroll = 200;")
check("스크롤 중 시작 안 함", js("pullT.start(touch(300))") is False)
ev("__scroll = 0; __blocked = true;")
check("입력 창 열려 있으면 시작 안 함", js("pullT.start(touch(300))") is False)
ev("__blocked = false;")

print("[5] 새로고침 중 겹쳐 당겨도 한 번만")
ev("__refresh = 0; __held = true;")
ev("pullT.start(touch(300)); pullT.move(touch(400)); pullT.end();")
check("1회", js("__refresh") == 1, js("__refresh"))
check("busy", js("pullT.busy()") is True)
check("새 손짓은 시작도 안 함", js("pullT.start(touch(300))") is False)
ev("pullT.start(touch(300)); pullT.move(touch(400)); pullT.end();")
check("두 번째 손짓도 새로고침은 1회", js("__refresh") == 1, js("__refresh"))
ev("__resolveR(true);")
check("'새로고침 완료'", js("__text.textContent") == "새로고침 완료", js("__text.textContent"))

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
