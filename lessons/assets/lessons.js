/* Shared code for the lesson pages. All data strings go into the DOM as text nodes, never as HTML. */
(function () {
  'use strict';
  var COUNT = 14;
  var LANES = { sec: 'חילוני', trad: 'מסורתי', rel: 'דתי' };
  var KIND_CLASS = { 'פתיחה': 'k-open', 'סרטון': 'k-video', 'הקניה': 'k-teach', 'פעילות': 'k-act', 'דיון': 'k-talk', 'סיכום': 'k-end' };

  /* h('div', {class:'x', onclick:fn}, child, 'text', [more]) */
  function h(tag, attrs) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), v);
      else if (k === 'class') el.className = v;
      else el.setAttribute(k, v === true ? '' : v);
    });
    for (var i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  }
  function add(el, child) {
    if (child === null || child === undefined || child === false) return el;
    if (Array.isArray(child)) child.forEach(function (c) { add(el, c); });
    else el.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
    return el;
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
  function list(a) { return Array.isArray(a) ? a : []; }

  /* "a *b* c" -> nodes with <em> */
  function emphasize(s) {
    return String(s === undefined || s === null ? '' : s).split(/\*([^*]+)\*/).map(function (part, i) {
      return i % 2 ? h('em', {}, part) : document.createTextNode(part);
    });
  }

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function lessonN() {
    var raw = new URLSearchParams(location.search).get('n');
    var n = /^\d{1,2}$/.test(raw || '') ? Number(raw) : 1;
    return n >= 1 && n <= COUNT ? n : 1;
  }
  function load(n) {
    return fetch('data/' + pad(n) + '.json', { cache: 'no-cache' }).then(function (r) {
      return r.ok ? r.json() : null;
    }).then(function (d) {
      return d && typeof d === 'object' ? d : null;
    }).catch(function () { return null; });
  }

  function missing(n) {
    return h('div', { class: 'notice', role: 'status' },
      h('h1', {}, 'שיעור ' + n + ' עדיין לא זמין'),
      h('p', {}, 'לא הצלחנו לטעון את תוכן השיעור. נסו לרענן את הדף, או בחרו שיעור אחר.'),
      h('p', {}, h('a', { class: 'btn solid', href: 'index.html' }, 'לכל השיעורים')));
  }

  function fileExists(url) {
    return fetch(url, { method: 'HEAD' }).then(function (r) { return r.ok; }).catch(function () { return false; });
  }
  /* A download link that turns into a short message when the file is not there. */
  function fileLink(url, label, missingText, cls) {
    var a = h('a', { class: cls || 'link', href: url }, label);
    fileExists(url).then(function (ok) {
      if (!ok) a.replaceWith(h('span', { class: 'unavailable' }, missingText));
    });
    return a;
  }

  function section(id, title) {
    var s = h('section', { id: id, class: 'block', 'aria-labelledby': id + '-h' }, h('h2', { id: id + '-h' }, title));
    for (var i = 2; i < arguments.length; i++) add(s, arguments[i]);
    return s;
  }
  /* One malformed field must not take the whole page down. */
  function safe(build) {
    try { return build(); } catch (e) {
      console.warn(e);
      return h('p', { class: 'unavailable' }, 'החלק הזה עדיין לא זמין.');
    }
  }

  function glossary(items) {
    return h('dl', { class: 'glossary' }, list(items).map(function (g) {
      return h('div', {}, h('dt', {}, g.term), h('dd', {}, g.def));
    }));
  }
  function sources(items) {
    return h('ul', { class: 'sources' }, list(items).map(function (s) { return h('li', {}, emphasize(s)); }));
  }
  function pager(page, n) {
    function link(k, label) {
      return k >= 1 && k <= COUNT ? h('a', { class: 'btn', href: page + '?n=' + k }, label) : h('span');
    }
    return h('nav', { class: 'pager', 'aria-label': 'מעבר בין שיעורים' },
      link(n - 1, '→ לשיעור ' + (n - 1)), link(n + 1, 'לשיעור ' + (n + 1) + ' ←'));
  }

  window.Lessons = {
    COUNT: COUNT, LANES: LANES, KIND_CLASS: KIND_CLASS,
    h: h, add: add, clear: clear, list: list, emphasize: emphasize, pad: pad,
    lessonN: lessonN, load: load, missing: missing, fileExists: fileExists, fileLink: fileLink,
    section: section, safe: safe, glossary: glossary, sources: sources, pager: pager
  };
})();
