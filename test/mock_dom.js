// 앱 화면 시험용 가짜 DOM (quickjs) — test_pin.py · test_sync.py 가 함께 쓴다.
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
El_.prototype.removeAttribute = function(k){ delete this.attributes[k]; };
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
