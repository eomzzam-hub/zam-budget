#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZAM 수입 지출 관리 — 화면(app) 검사.

1) 문법 — esprima 로 두 <script> 블록
2) 계산 — quickjs 로 순수 함수만 불러 확인
   · 연도 · 월 · 항목 필터
   · 총 지출·남은 돈에서 '카드포함(총합계 제외)' 을 뺀다(이중 계산 방지)
   · 항목별 합계에는 '카드포함' 도 그대로 들어간다
   · 월별 요약(1~12월) 수입·지출·남은 돈
   · 연도 목록 · 직접 입력 항목 · 날짜별 묶기 · 콤마
3) 화면 — 잠금(PIN) 화면, 필터 3개, 교육·통신 자동 카드포함, 내역 추가/수정/삭제 단추, 월별 요약 탭
   · 예전 이름(교육비·경조사비)은 교육·통신으로 읽는다

사용: python3 test/test_app.py
"""
import json
import pathlib
import re
import sys

import esprima
import quickjs

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


print("[1] 문법")
blocks = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", HTML, re.S)
check("script 블록 1개", len(blocks) == 1, len(blocks))
APP = blocks[0] if blocks else ""
try:
    esprima.parseScript(APP)
    check("앱 스크립트 문법", True)
except Exception as e:  # noqa: BLE001
    check("앱 스크립트 문법", False, e)

print("[2] 계산")
ctx = quickjs.Context()
ctx.eval("var module = { exports: {} };")
ctx.eval(APP)
Z = "module.exports"


def js(expr):
    return json.loads(ctx.eval("JSON.stringify(%s)" % expr))


def call(fn, *args):
    payload = ",".join(json.dumps(a, ensure_ascii=False) for a in args)
    return js("%s.%s(%s)" % (Z, fn, payload))


ROWS = [
    {"id": "a", "date": "2026-12-10", "type": "income", "category": "급여", "amount": 3200000},
    {"id": "b", "date": "2026-12-03", "type": "expense", "category": "신용카드", "amount": 452000,
     "memo": "12월 카드값"},
    {"id": "c", "date": "2026-12-05", "type": "expense", "category": "교육비", "amount": 250000,
     "exclude_total": True, "memo": "태권도"},          # 예전 이름 → 교육
    {"id": "d", "date": "2026-12-05", "type": "expense", "category": "보험", "amount": 100000},
    {"id": "e", "date": "2026-11-20", "type": "expense", "category": "경조사비", "amount": 200000},  # → 통신
    {"id": "f", "date": "2025-06-01", "type": "income", "category": "기타수입", "amount": 500000},
]
entries = call("normList", ROWS)

check("정렬 — 최신 날짜 위", [e["id"] for e in entries][:3] == ["a", "d", "c"], [e["date"] for e in entries])

f12 = call("filterEntries", entries, {"year": "2026", "month": "12", "cat": ""})
check("2026년 12월 → 4건", len(f12) == 4, len(f12))

f_cat = call("filterEntries", entries, {"year": "2026", "month": "", "cat": "교육"})
check("항목 필터", len(f_cat) == 1 and f_cat[0]["category"] == "교육", f_cat)

f_year = call("filterEntries", entries, {"year": "2025", "month": "", "cat": ""})
check("연도 필터", len(f_year) == 1 and f_year[0]["amount"] == 500000, f_year)

t = call("calcTotals", f12)
check("총 수입", t["income"] == 3200000, t)
check("총 지출 — 카드포함 25만 제외", t["expense"] == 552000, t)
check("남은 돈 — 카드포함 빼고 계산", t["remain"] == 2648000, t)
check("카드포함 합계 따로", t["excluded"] == 250000, t)

ct = call("catTotals", f12)
edu = [x for x in ct if x["category"] == "교육"][0]
check("항목별 합계 — 교육 25만 그대로(예전 교육비도 합쳐짐)", edu["amount"] == 250000, edu)
check("항목별 합계 — 제외 표시", edu["excluded"] == 250000 and edu["exCount"] == 1, edu)
card = [x for x in ct if x["category"] == "신용카드"][0]
check("항목별 합계 — 신용카드", card["amount"] == 452000 and card["excluded"] == 0, card)

m = call("monthRows", entries, "2026")
check("월별 12줄", len(m) == 12, len(m))
d12 = m[11]
check("12월 수입", d12["income"] == 3200000, d12)
check("12월 지출(카드포함 제외)", d12["expense"] == 552000, d12)
check("12월 남은 돈", d12["remain"] == 2648000, d12)
check("11월 지출", m[10]["expense"] == 200000, m[10])
check("1월 빈 달", m[0]["income"] == 0 and m[0]["expense"] == 0 and m[0]["remain"] == 0, m[0])

yl = call("yearList", entries, 2026)
check("연도 목록 내림차순", yl == ["2026", "2025"], yl)

cl = call("catList", entries, "expense")
check("지출 항목 6개 — 교육·통신·기타", cl == ["신용카드", "대출", "보험", "교육", "통신", "기타"], cl)
check("예전 이름은 목록에 안 나온다", "교육비" not in cl and "경조사비" not in cl, cl)
check("특별지출 없음", "특별지출" not in cl, cl)
check("수입 기본 2개", call("catList", entries, "income") == ["급여", "기타수입"], call("catList", entries, "income"))

custom = call("normList", ROWS + [{"id": "g", "date": "2026-12-09", "type": "income",
                                    "category": "이자수익", "amount": 12000}])
check("직접 입력 항목이 목록에 붙는다", call("catList", custom, "income") == ["급여", "기타수입", "이자수익"],
      call("catList", custom, "income"))

g = call("groupByDate", f12)
check("날짜별 묶기 — 3일", len(g) == 3, [x["date"] for x in g])
check("12월 5일 2건", [x for x in g if x["date"] == "2026-12-05"][0]["items"].__len__() == 2, g)

check("콤마", call("comma", 2648000) == "2,648,000", call("comma", 2648000))
check("콤마 0", call("comma", 0) == "0")

n = call("normEntry", {"date": "2026.12.9", "type": "expense", "amount": "-1500", "exclude_total": "Y"})
check("날짜 아닌 값은 오늘로", re.match(r"^\d{4}-\d{2}-\d{2}$", n["date"]) is not None, n["date"])
check("금액 절댓값", n["amount"] == 1500, n["amount"])
check("exclude_total 'Y' 인식", n["exclude_total"] is True, n)
check("예전 이름 교육비 → 교육", call("normEntry", {"type": "expense", "category": "교육비",
                                                    "amount": 1})["category"] == "교육")
check("예전 이름 경조사비 → 통신", call("normEntry", {"type": "expense", "category": "경조사비",
                                                      "amount": 1})["category"] == "통신")
check("새 이름은 그대로", call("normEntry", {"type": "expense", "category": "교육",
                                              "amount": 1})["category"] == "교육")
check("수입 항목은 이름을 바꾸지 않는다", call("normEntry", {"type": "income", "category": "경조사비",
                                                              "amount": 1})["category"] == "경조사비")
check("수입은 카드포함 무시", call("normEntry", {"type": "income", "category": "급여", "amount": 1,
                                              "exclude_total": True})["exclude_total"] is False)

print("[3] 화면 구조")
check("PIN 상수 810716", "var LOCAL_PIN = '810716';" in HTML)
check("잠금 화면", 'id="lockScreen"' in HTML and 'id="lockPin"' in HTML)
check("연도·월·항목 필터", all(x in HTML for x in ('id="yearSel"', 'id="monthSel"', 'id="catSel"')))
check("월별 요약 탭", 'data-view="month"' in HTML and 'id="monthTable"' in HTML)
check("내역 추가 단추", 'id="btnAdd"' in HTML)
check("교육·통신 자동 카드포함", "CARD_AUTO = { '교육': true, '통신': true }" in HTML)
for _c in ("교육", "통신"):
    check("자동 카드포함 — " + _c, call("cardAutoOn", "expense", _c) is True)
for _c in ("신용카드", "대출", "보험", "기타"):
    check("자동 아님 — " + _c, call("cardAutoOn", "expense", _c) is False)
check("수입은 자동 아님", call("cardAutoOn", "income", "교육") is False)
check("카드포함 토글", 'id="fExBtn"' in HTML and "카드포함 (총합계 제외)" in HTML)
check("삭제 단추(수정)", 'id="fDel"' in HTML)
check("수입 항목 급여·기타수입", "CAT_INCOME = ['급여', '기타수입']" in HTML)
check("지출 6개(3×2) — 교육 다음 통신", "CAT_EXPENSE = ['신용카드', '대출', '보험', '교육', '통신', '기타']" in HTML)
check("항목 칸이 한 줄 차지하지 않음", "grid-column:1 / -1" not in HTML)
check("앱 이름", "<title>ZAM</title>" in HTML and "<h1>ZAM</h1>" in HTML)
check("항목 필터 이름 — 교육", "(v === '교육' ? ' (카드포함)'" not in HTML)
check("다크 모드", "color-scheme:dark" in HTML and 'name="theme-color" content="#050506"' in HTML)
check("다크 배경", "--bg:#0c0e12" in HTML and "prefers-color-scheme" not in HTML)
check("manifest 연결", 'href="manifest.json"' in HTML)
check("서비스 워커 등록", "serviceWorker" in HTML and "sw.js" in HTML)
check("캐시 먼저 그리기", "cacheLoad()" in HTML and "cacheSave(" in HTML)
check("서버(Apps Script) 주소 연결", "var API_URL = 'https://script.google.com/macros/s/" in HTML)
check("쓰기 응답 반영(왕복 1회)", "data.entries" in HTML)
check("상태 줄에 '구글 시트' 글자 없음", "구글 시트'" not in HTML and "' · ' + esc(modeTxt)" not in HTML)
check("전체항목 버튼", 'id="btnAllCats"' in HTML and '>전체항목</button>' in HTML)
check("'눌러서 그 항목만 보기' 문구 제거", "눌러서 그 항목만 보기" not in HTML)
check("항목 선택 강조 파란색", "--blue:#60a5fa" in HTML and ".catcard.on{border-color:var(--blue)" in HTML
      and ".catcard.on .cn{color:var(--blue);}" in HTML and ".catcard.on{border-color:var(--red)" not in HTML)
check("상단 줄무늬 흰 테두리", ".stripe{height:6px" in HTML and "border-top:1px solid #f5f5f3" in HTML
      and "border-bottom:1px solid #f5f5f3" in HTML)
check("내역 배지 아이콘(SVG) — +/− 대신", "catIconSvg(e.category, e.type)" in HTML
      and "(isInc ? '＋' : '−')" not in HTML)
for _c in ('신용카드', '대출', '보험', '교육', '통신', '기타', '급여'):
    check("항목 아이콘 정의 — " + _c, ("'" + _c + "'") in HTML)
check("'교육' 은 펼친 책", "'교육': ICON_BOOK" in HTML and "M12 6.6C10.1 5.1" in HTML)
tel = call("catIconSvg", "통신", "expense")
check("'통신' 은 휴대폰", tel.count("<rect") == 1 and "M11.1 18.5h1.8" in tel, tel)
for _c in ('교육비', '경조사비'):
    check("예전 이름 아이콘 남김 — " + _c, ("'" + _c + "': ICON_" in HTML) or ("'" + _c + "': '<" in HTML))
check("'기타' 는 악기 아이콘", "'기타': ICON_GUITAR" in HTML)
check("'기타수입' 도 악기 아이콘", "'기타수입': ICON_GUITAR" in HTML)
check("모르는 항목은 기본 아이콘", "(type === 'income' ? ICON_BILL : ICON_DOC)" in HTML)

b = re.search(r'<meta name="app-build" content="([^"]+)">', HTML)
check("app-build 있음", b is not None, b.group(1) if b else "")

man = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
check("manifest 이름", man["name"] == "ZAM" and man["short_name"] == "ZAM", man["name"])
check("manifest 다크 배경·주제색", man["background_color"] == "#0c0e12" and man["theme_color"] == "#050506",
      (man["background_color"], man["theme_color"]))
check("아이콘 192·512", [i["sizes"] for i in man["icons"]] == ["192x192", "512x512"], man["icons"])
check("세로 고정·standalone", man["display"] == "standalone" and man["orientation"] == "portrait")

print("[4] 입력 모달 — 3×2 칸·카드포함 표시")
MOCK_DOM = (ROOT / "test" / "mock_dom.js").read_text(encoding="utf-8")
d = quickjs.Context()
d.eval("var module = { exports: {} };")
d.eval(MOCK_DOM)
d.eval(APP)
d.eval("state.form.type='expense'; state.form.category='교육'; state.form.custom=''; state.form.exclude=false; paintSheet();")
cat_html = d.eval("document.getElementById('fCat').innerHTML")
check("모달 6칸(3×2)", cat_html.count('data-cat="') == 6, cat_html.count('data-cat="'))
check("모달 — 교육 칸에 카드포함", re.search(r'교육<span class="tag">카드포함</span>', cat_html) is not None,
      cat_html[:200])
check("모달 — 통신 칸에 카드포함", re.search(r'통신<span class="tag">카드포함</span>', cat_html) is not None,
      cat_html[:200])
check("모달 — 나머지 칸에는 없음", re.search(r'(신용카드|대출|보험|기타)<span class="tag">', cat_html) is None, cat_html[:200])
check("모달 — 고른 칸 표시(.tagcat.on)", 'class="tagcat on" data-cat="교육"' in cat_html, cat_html[:200])
d.eval("state.form.type='income'; paintSheet();")
inc_html = d.eval("document.getElementById('fCat').innerHTML")
check("수입 항목엔 카드포함 없음", "카드포함" not in inc_html, inc_html[:160])

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
