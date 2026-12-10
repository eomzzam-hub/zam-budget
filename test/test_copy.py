#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZAM — 내역 Copy(다음 달 복사)·기타 아이콘·항목 순서 검사.

1) 다음 달 같은 날 — 해 넘김, 말일 보정(1/31→2/28·2/29, 3/31→4/30), 윤년
2) 복사 안내 문구
3) Copy 단추는 신용카드·대출·보험·교육·통신(지출)에만
4) '기타'·'기타수입'은 악기 기타 아이콘, 직접 입력 수입은 지폐 아이콘 그대로
5) 지출 항목 순서 — 교육 다음 통신 (요약·입력·필터가 같은 목록을 쓴다)
6) 화면 — Copy 단추, twins-logo.png, 사선 무늬 제거, 세로 핀스트라이프

사용: python3 test/test_copy.py
"""
import json
import pathlib
import re
import sys

import esprima
import quickjs

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
SW = (ROOT / "sw.js").read_text(encoding="utf-8")

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


print("[1] 문법")
APP = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", HTML, re.S)[0]
try:
    esprima.parseScript(APP)
    check("앱 스크립트 문법", True)
except Exception as e:  # noqa: BLE001
    check("앱 스크립트 문법", False, e)

print("[2] 계산")
ctx = quickjs.Context()
ctx.eval("var module = { exports: {} };")
ctx.eval(APP)


def js(expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


def call(fn, *args):
    payload = ",".join(json.dumps(a, ensure_ascii=False) for a in args)
    return js("module.exports.%s(%s)" % (fn, payload))


CASES = [
    ("2026-12-28", "2027-01-28"),   # 해 넘김
    ("2027-01-31", "2027-02-28"),   # 말일 보정
    ("2028-01-31", "2028-02-29"),   # 윤년
    ("2027-03-31", "2027-04-30"),   # 31일 → 30일
    ("2027-05-15", "2027-06-15"),   # 그대로
    ("2026-11-30", "2026-12-30"),
    ("2027-02-28", "2027-03-28"),
]
for src, want in CASES:
    got = call("nextMonthDate", src)
    check("%s → %s" % (src, want), got == want, got)
check("날짜가 아니면 그대로", call("nextMonthDate", "2026.12.9") == "2026.12.9")

check("복사 안내 문구", call("copyToastText", "2027-01-28") == "2027년 1월 28일로 복사됐어요",
      call("copyToastText", "2027-01-28"))

print("[3] Copy 단추가 붙는 항목")
for c in ("신용카드", "대출", "보험", "교육", "통신"):
    ok = call("canCopy", {"type": "expense", "category": c})
    check("지출 " + c, ok is True, ok)
for c in ("기타", "급여", "기타수입", "용돈"):
    ok = call("canCopy", {"type": "expense", "category": c})
    check("지출 " + c + " 는 없음", ok is False, ok)
legacy = call("normEntry", {"type": "expense", "category": "교육비", "amount": 1})
check("예전 교육비 줄도 Copy 대상", call("canCopy", legacy) is True, legacy)
for c in ("교육비", "경조사비"):
    ok = call("canCopy", {"type": "expense", "category": c})
    check("예전 이름 그대로는 " + c + " 아님(읽을 때 바뀐다)", ok is False, ok)
check("Copy 대상 항목 목록에 통신 포함", js("module.exports.COPY_CATS") == ["신용카드", "대출", "보험", "교육", "통신"],
      js("module.exports.COPY_CATS"))
check("수입은 항목이 같아도 없음", call("canCopy", {"type": "income", "category": "보험"}) is False)

print("[4] 기타 아이콘")
g_exp = call("catIconSvg", "기타", "expense")
g_inc = call("catIconSvg", "기타수입", "income")
check("지출 기타 = 기타 모양", "m11.9 12.1 4.514-4.514" in g_exp, g_exp[:40])
check("수입 기타수입 = 기타 모양", "m11.9 12.1 4.514-4.514" in g_inc, g_inc[:40])
bill = call("catIconSvg", "용돈", "income")
check("직접 입력 수입은 지폐 그대로", "<rect" in bill and "<circle" in bill and "guitar" not in bill
      and "4.514" not in bill, bill[:40])
doc = call("catIconSvg", "없는항목", "expense")
check("모르는 지출 항목은 서류 아이콘", "M6.2 3h9.3" in doc, doc[:40])
check("아이콘은 SVG", g_exp.startswith("<svg") and g_exp.endswith("</svg>"))

print("[5] 지출 항목 순서")
order = js("module.exports.CAT_EXPENSE")
check("순서", order == ["신용카드", "대출", "보험", "교육", "통신", "기타"], order)
check("6개 그대로", len(order) == 6, len(order))
income = js("module.exports.CAT_INCOME")
check("수입은 급여·기타수입", income == ["급여", "기타수입"], income)

print("[6] 화면")
check("Copy 단추 그리기", 'class="copybtn"' in HTML and 'data-copy="' in HTML)
check("Copy 를 눌러도 수정 창이 안 열림", "ev.stopPropagation()" in HTML)
check("복사는 saveEntry 로 저장", "function copyToNextMonth" in HTML and "saveEntry(copy)" in HTML)
check("내역 줄은 div(단추 안 단추 방지)", 'class="item" role="button"' in HTML
      and '<button type="button" class="item"' not in HTML)
check("LG TWINS 로고 파일", (ROOT / "twins-logo.png").is_file())
check("요약 카드에 로고", 'src="twins-logo.png"' in HTML)
check("세로 핀스트라이프", "repeating-linear-gradient(90deg,rgba(255,255,255,.055)" in HTML)
check("사선 무늬 장식 제거", 'class="deco"' not in HTML and "rotate(-8deg)" not in HTML)
BUILD = re.search(r'<meta name="app-build" content="([^"]+)">', HTML).group(1)
CACHE_NAME = "zam-budget-v" + BUILD.split("-")[-1]
check("서비스 워커 캐시 이름이 빌드와 같음", "'" + CACHE_NAME + "'" in SW, CACHE_NAME)
check("로고를 오프라인 캐시에도", "./twins-logo.png" in SW)

print("[7] 로고 자리·T자 선명도·Copy 흐림")
twins_css = re.search(r"\.sum \.twins\{(.*?)\}", HTML, re.S).group(1)
check("로고 페이드 마스크 없음(모든 글자 같은 선명도)", "mask-image" not in HTML.split("</style>")[0])
check("로고는 오른쪽 빈 칸에" , "position:absolute" in twins_css and "right:" in twins_css, twins_css.strip()[:60])
check("로고를 숫자 줄 아래로 내림", re.search(r"top:(2[0-9]|3[0-9])px", twins_css) is not None)
copy_css = re.search(r"\.copybtn\{(.*?)\}", HTML, re.S).group(1)
check("Copy 배경 투명", "background:transparent" in copy_css)
check("Copy 테두리 아주 옅게", "rgba(255,255,255,.07)" in copy_css or "rgba(255,255,255,.08)" in copy_css)
check("Copy 글자 아주 옅게", re.search(r"color:rgba\(255,255,255,\.2[0-9]\)", copy_css) is not None)
check("Copy 누르는 표시는 그대로", ".copybtn:active" in HTML)

if fails:
    print("\n실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("\n모두 통과")
