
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
