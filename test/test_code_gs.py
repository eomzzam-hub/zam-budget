#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZAM 수입 지출 관리 — Code.gs 검사 (가짜 스프레드시트)

1) PIN 이 틀리면 시트를 읽지 않고 PIN_INVALID 만 돌려준다
2) getData — 빈 시트면 [], 머리글 줄이 만들어진다
3) saveEntry — 새 기록 추가 · 같은 id 로 다시 저장하면 덮어쓴다(한 줄 유지)
4) 쓰기 응답에 최신 목록이 함께 온다(앱이 다시 읽지 않아도 됨) — 왕복 1회
5) exclude_total(카드포함) 왕복, 금액 0 거부, 날짜 서식 통일
6) deleteEntry — 지우고 목록을 돌려준다(없는 id 는 false)
7) 목록은 날짜 내림차순

사용: python3 test/test_code_gs.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import esprima  # noqa: E402
import quickjs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
GS = (ROOT / "Code.gs").read_text(encoding="utf-8")

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


MOCK = r"""
var __sheets = {};

function Sheet_(name){
  this.name = name; this.cells = {}; this.last = 0; this.frozen = 0; this.fmt = {};
}
Sheet_.prototype.key_ = function(r, c){ return r + ':' + c; };
Sheet_.prototype.get = function(r, c){
  var k = this.key_(r, c);
  return this.cells[k] === undefined ? '' : this.cells[k];
};
Sheet_.prototype.set = function(r, c, v){
  this.cells[this.key_(r, c)] = v;
  if (String(v) !== '' && r > this.last) this.last = r;
};
Sheet_.prototype.getName = function(){ return this.name; };
Sheet_.prototype.getMaxRows = function(){ return 1000; };
Sheet_.prototype.getLastRow = function(){
  var m = 0;
  for (var k in this.cells){ if (String(this.cells[k]) === '') continue; var r = Number(k.split(':')[0]); if (r > m) m = r; }
  return m;
};
Sheet_.prototype.setFrozenRows = function(n){ this.frozen = n; };
Sheet_.prototype.getRange = function(r, c, nr, nc){
  nr = nr || 1; nc = nc || 1;
  var sh = this;
  return {
    sh: sh, r: r, c: c, nr: nr, nc: nc,
    getValues: function(){
      var out = [];
      for (var i = 0; i < nr; i++){
        var row = [];
        for (var j = 0; j < nc; j++) row.push(sh.get(r + i, c + j));
        out.push(row);
      }
      return out;
    },
    setValues: function(vals){
      for (var i = 0; i < vals.length; i++)
        for (var j = 0; j < vals[i].length; j++) sh.set(r + i, c + j, vals[i][j]);
      return this;
    },
    setValue: function(v){ sh.set(r, c, v); return this; },
    setFontWeight: function(){ return this; },
    setNumberFormat: function(f){ sh.fmt[sh.key_(r, c)] = f; return this; }
  };
};
Sheet_.prototype.appendRow = function(vals){
  var r = this.getLastRow() + 1;
  for (var i = 0; i < vals.length; i++) this.set(r, i + 1, vals[i]);
  return this;
};
Sheet_.prototype.deleteRow = function(r){
  var rows = this.getLastRow();
  var grid = [];
  for (var i = 1; i <= rows; i++){
    var row = [];
    for (var c = 1; c <= 9; c++) row.push(this.get(i, c));
    grid.push(row);
  }
  grid.splice(r - 1, 1);
  this.cells = {};
  for (var a = 0; a < grid.length; a++)
    for (var b = 0; b < grid[a].length; b++) this.set(a + 1, b + 1, grid[a][b]);
  return this;
};

var SpreadsheetApp = {
  openById: function(id){
    if (!__sheets[id]) __sheets[id] = { id: id, sheets: {}, tz: 'Asia/Seoul' };
    var ss = __sheets[id];
    return {
      getSheetByName: function(n){ return ss.sheets[n] || null; },
      insertSheet: function(n){ ss.sheets[n] = new Sheet_(n); return ss.sheets[n]; },
      getSpreadsheetTimeZone: function(){ return ss.tz; }
    };
  },
  flush: function(){}
};

var LockService = {
  getScriptLock: function(){
    return { tryLock: function(){ return true; }, releaseLock: function(){} };
  }
};

var Utilities = {
  formatDate: function(d, tz, fmt){
    var t = new Date(d.getTime() + 9 * 3600 * 1000);   // Asia/Seoul
    function p(n){ return ('0' + n).slice(-2); }
    if (fmt === 'yyyy-MM-dd') return t.getUTCFullYear() + '-' + p(t.getUTCMonth() + 1) + '-' + p(t.getUTCDate());
    return t.getUTCFullYear() + '-' + p(t.getUTCMonth() + 1) + '-' + p(t.getUTCDate())
      + 'T' + p(t.getUTCHours()) + ':' + p(t.getUTCMinutes()) + ':' + p(t.getUTCSeconds());
  }
};

function Out_(s){
  this.s = s;
  this.getContent = function(){ return s; };
  this.setMimeType = function(){ return this; };
}
var ContentService = { createTextOutput: function(s){ return new Out_(s); }, MimeType: { JSON: 'json' } };
var HtmlService = { createHtmlOutput: function(s){ return new Out_(s); } };
"""


def load():
    ctx = quickjs.Context()
    ctx.eval(MOCK)
    ctx.eval(GS)
    return ctx


def call(ctx, fn, arg_json="null"):
    text = json.loads(ctx.eval("JSON.stringify(%s(%s).getContent())" % (fn, arg_json)))
    return json.loads(text)


def do_get(ctx, **params):
    return call(ctx, "doGet", "({parameter:%s})" % json.dumps(params))


def do_post(ctx, body):
    payload = json.dumps(body, ensure_ascii=False).replace("\\", "\\\\").replace("'", "\\'")
    return call(ctx, "doPost", "({postData:{contents:'%s'}})" % payload)


print("[1] 문법")
try:
    esprima.parseScript(GS)
    check("Code.gs 문법", True)
except Exception as e:  # noqa: BLE001
    check("Code.gs 문법", False, e)

ctx = load()

print("[2] PIN")
r = do_get(ctx, action="getData", pin="000000")
check("틀린 PIN 거부", r == {"ok": False, "error": "PIN_INVALID"}, r)

print("[3] 빈 시트")
r = do_get(ctx, action="getData", pin="810716")
check("빈 목록", r["ok"] is True and r["data"]["entries"] == [], r)
ctx.eval("__sheets['1pXbB9bHQ3iNs01rubt_5qfb_ZETqppPBSTukZZpHzdQ'].sheets['내역'].get(1,1)")
head = json.loads(ctx.eval(
    "JSON.stringify(__sheets['1pXbB9bHQ3iNs01rubt_5qfb_ZETqppPBSTukZZpHzdQ'].sheets['내역'].getRange(1,1,1,9).getValues()[0])"))
check("머리글 9칸", head == ["id", "date", "type", "category", "amount", "memo", "exclude_total",
                            "created_at", "updated_at"], head)

print("[4] 저장")
entry = {"date": "2026-12-03", "type": "expense", "category": "신용카드",
         "amount": 452000, "memo": "12월 카드값", "exclude_total": False}
r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": entry})
check("saveEntry ok", r["ok"] is True, r)
data = r["data"]
check("쓰기 응답에 목록 포함(왕복 1회)", isinstance(data.get("entries"), list) and len(data["entries"]) == 1, data)
check("id 생성", bool(data["entry"]["id"]), data["entry"])
check("금액 보존", data["entries"][0]["amount"] == 452000)
check("created_at 채움", bool(data["entries"][0]["created_at"]))

saved_id = data["entry"]["id"]
entry2 = dict(entry, id=saved_id, amount=470000, memo="수정")
r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": entry2})
check("같은 id 다시 저장 → 한 줄 유지", len(r["data"]["entries"]) == 1, len(r["data"]["entries"]))
check("수정 반영", r["data"]["entries"][0]["amount"] == 470000)
check("created_at 유지", r["data"]["entries"][0]["created_at"] == data["entries"][0]["created_at"])

print("[5] 카드포함 · 날짜 · 금액")
r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": {
    "date": "2026.12.5", "type": "expense", "category": "교육비", "amount": 250000.4,
    "memo": "태권도", "exclude_total": True}})
e = r["data"]["entries"][0]
check("날짜 서식 통일(2026-12-05)", e["date"] == "2026-12-05", e["date"])
check("금액 반올림", e["amount"] == 250000, e["amount"])
check("카드포함 왕복", e["exclude_total"] is True, e)
check("최신 날짜가 위", r["data"]["entries"][0]["date"] == "2026-12-05", r["data"]["entries"][0]["date"])

r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": {
    "date": "2026-12-06", "type": "expense", "category": "기타", "amount": 0}})
check("금액 0 거부", r["ok"] is False, r)

r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": {
    "date": "", "type": "expense", "category": "기타", "amount": 1000}})
check("날짜 없음 거부", r["ok"] is False, r)

print("[6] 수입")
r = do_post(ctx, {"pin": "810716", "action": "saveEntry", "entry": {
    "date": "2026-12-10", "type": "income", "category": "급여", "amount": 3200000}})
check("수입 저장", r["ok"] is True and r["data"]["entries"][0]["type"] == "income", r["data"]["entries"][0])
check("수입은 카드포함 없음", r["data"]["entries"][0]["exclude_total"] is False)

print("[7] 삭제")
r = do_post(ctx, {"pin": "810716", "action": "deleteEntry", "id": "nope"})
check("없는 id → false", r["ok"] is True and r["data"]["deleted"] is False, r)
r = do_post(ctx, {"pin": "810716", "action": "deleteEntry", "id": saved_id})
check("삭제 ok", r["ok"] is True and r["data"]["deleted"] is True, r)
ids = [x["id"] for x in r["data"]["entries"]]
check("목록에서 빠짐", saved_id not in ids, ids)
check("쓰기 응답에 목록", len(ids) == 2, ids)

print("[8] 잘못된 요청")
r = do_post(ctx, {"pin": "810716", "action": "hack"})
check("모르는 action", r["ok"] is False, r)
r = do_get(ctx, action="getData", pin="1111")
check("읽기도 PIN 확인", r["ok"] is False and r["error"] == "PIN_INVALID", r)

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
