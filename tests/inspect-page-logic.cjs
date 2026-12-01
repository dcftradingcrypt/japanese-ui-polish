// SPDX-License-Identifier: MIT
// DOM API doubles: logic tests only, not rendered-browser verification.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(require('node:path').join(__dirname, '../skills/japanese-ui-polish/scripts/inspect-page.js'), 'utf8');

function fixture(children, options = {}) {
  const calls = { mutation: 0, values: 0, forbiddenText: 0, external: 0 };
  let document;
  const failMutation = () => { calls.mutation++; throw new Error('DOM mutation attempted'); };
  class Text {
    constructor(data, guarded = false, columns = 1000) {
      this.nodeType = 3; this._data = data; this.guarded = guarded; this.columns = columns;
      this.parentElement = null; this.parentNode = null;
    }
    get data() { if (this.guarded) { calls.forbiddenText++; throw new Error('Excluded text was read'); } return this._data; }
  }
  class Element {
    constructor(tag, attrs = {}, kids = [], css = {}, geometry = {}) {
      this.nodeType = 1; this.localName = tag; this.tagName = tag.toUpperCase();
      this.attrs = { ...attrs }; this.css = { ...css }; this.childNodes = kids;
      this.parentElement = null; this.parentNode = null;
      this.box = { left: 0, top: 0, width: css.display === 'contents' ? 0 : 200, height: css.display === 'contents' ? 0 : 24, ...geometry };
      this.clientWidth = geometry.clientWidth ?? this.box.width;
      this.clientHeight = geometry.clientHeight ?? this.box.height;
      this.scrollWidth = geometry.scrollWidth ?? this.clientWidth;
      this.scrollHeight = geometry.scrollHeight ?? this.clientHeight;
      this.shadowRoot = null;
      for (const child of kids) { child.parentElement = this; child.parentNode = this; }
    }
    get id() { return this.attrs.id || ''; }
    get children() { return this.childNodes.filter(x => x.nodeType === 1); }
    get type() { return this.attrs.type || ({ input: 'text', button: 'submit', textarea: 'textarea', select: 'select-one' }[this.localName]) || ''; }
    get required() { return 'required' in this.attrs; }
    get labels() { return document ? document.querySelectorAll('label').filter(x => x.attrs.for === this.id) : []; }
    get elements() { return this.querySelectorAll('input,textarea,select,button'); }
    get value() { calls.values++; throw new Error('Input value was read'); }
    get innerText() { throw new Error('innerText must not be used'); }
    get textContent() { throw new Error('textContent must not be used'); }
    getAttribute(key) { return Object.hasOwn(this.attrs, key) ? String(this.attrs[key]) : null; }
    setAttribute() { failMutation(); }
    appendChild() { failMutation(); }
    remove() { failMutation(); }
    getBoundingClientRect() { return { ...this.box, right: this.box.left + this.box.width, bottom: this.box.top + this.box.height }; }
    getClientRects() {
      for (let parent = this; parent; parent = parent.parentElement) if (parent.css.display === 'none') return [];
      if (this.css.display === 'contents') return [];
      return [this.getBoundingClientRect()];
    }
    matches(query) { return query.split(',').some(raw => match(this, raw.trim())); }
    querySelectorAll(query) { return descendants(this).filter(x => x.nodeType === 1 && x.matches(query)); }
    querySelector(query) { return this.querySelectorAll(query)[0] || null; }
  }
  function match(el, query) {
    if (query === '*') return true;
    if (query === ':disabled') return 'disabled' in el.attrs;
    if (query.startsWith('#')) return el.id === query.slice(1);
    if (query === 'svg title') {
      for (let parent = el.parentElement; parent; parent = parent.parentElement) if (el.localName === 'title' && parent.localName === 'svg') return true;
      return false;
    }
    const not = query.match(/:not\(\[([^=]+)=([^\]]+)\]\)/);
    if (not && el.getAttribute(not[1]) === not[2]) return false;
    query = query.replace(/:not\([^)]*\)/g, '');
    const name = query.match(/^[a-z0-9-]+/i)?.[0];
    if (name && el.localName !== name) return false;
    for (const item of query.matchAll(/\[([^=\]]+)(?:=([^\]]+))?\]/g)) {
      const actual = el.getAttribute(item[1]);
      if (actual === null || (item[2] !== undefined && actual !== item[2].replace(/["']/g, ''))) return false;
    }
    return true;
  }
  function descendants(root) {
    const nodes = [];
    for (const node of root.childNodes) { nodes.push(node); if (node.nodeType === 1) nodes.push(...descendants(node)); }
    return nodes;
  }
  function fromSpec(spec) {
    if (typeof spec === 'string') return new Text(spec);
    if (spec.text !== undefined) return new Text(spec.text, !!spec.guarded, spec.columns || 1000);
    return new Element(spec.tag, spec.attrs || {}, (spec.children || []).map(fromSpec), spec.css || {}, spec.geometry || {});
  }
  const body = new Element('body', {}, children.map(fromSpec), {}, { width: 390, height: 844 });
  const html = new Element('html', {}, [body], {}, { width: 390, height: 844, scrollWidth: options.scrollWidth || 390 });
  document = {
    body, documentElement: html, scrollingElement: html, title: 'Fixture', readyState: 'complete', fonts: { status: 'loaded' }, designMode: 'off',
    querySelectorAll: query => [html, ...descendants(html)].filter(x => x.nodeType === 1 && x.matches(query)),
    getElementById: id => [html, ...descendants(html)].find(x => x.nodeType === 1 && x.id === id) || null,
    get forms() { return this.querySelectorAll('form'); },
    get cookie() { calls.external++; throw new Error('Cookie accessed'); },
    createTreeWalker(root, mask) {
      const nodes = descendants(root).filter(x => (x.nodeType === 1 && (mask & 1)) || (x.nodeType === 3 && (mask & 4)));
      let index = 0; return { nextNode: () => nodes[index++] || null };
    },
    createRange() {
      let startNode, start = 0, end = 0;
      return {
        setStart(node, index) { startNode = node; start = index; }, setEnd(node, index) { end = index; },
        selectNodeContents(node) {
          if (node.guarded) { calls.forbiddenText++; throw new Error('Excluded text range was inspected'); }
          startNode = node; start = 0; end = node._data.length;
        },
        getClientRects() { const top = Math.floor(start / startNode.columns) * 20; const left = (start % startNode.columns) * 8; return [{ left, right: left + (end - start) * 8, top, bottom: top + 20, width: (end - start) * 8, height: 20 }]; }
      };
    }
  };
  function computed(el) {
    const defaults = {
      display: /^(html|body|div|p|form|h[1-6])$/.test(el.localName) ? 'block' : 'inline',
      visibility: 'visible', opacity: '1', contentVisibility: 'visible', overflowX: 'visible', overflowY: 'visible',
      textOverflow: 'clip', webkitLineClamp: 'none', writingMode: 'horizontal-tb', transform: 'none', whiteSpace: 'normal',
      fontSize: '16px', lineHeight: '28.8px', letterSpacing: 'normal'
    };
    const result = { ...defaults, ...el.css };
    result.getPropertyValue = key => result[key] || '';
    return result;
  }
  const context = {
    document, location: { pathname: options.pathname || '/page', search: options.search || '', hash: options.hash || '' },
    window: { innerWidth: 390, innerHeight: 844, CSS: { escape: x => x } }, CSS: { escape: x => x },
    HTMLElement: Element, NodeFilter: { SHOW_ELEMENT: 1, SHOW_TEXT: 4 }, getComputedStyle: computed,
    console: { table() {} }, fetch() { calls.external++; throw new Error('Network attempted'); },
    get localStorage() { calls.external++; throw new Error('Storage accessed'); }
  };
  const serialize = node => node.nodeType === 3 ? { text: node._data } : { tag: node.localName, attrs: node.attrs, css: node.css, children: node.childNodes.map(serialize) };
  const before = JSON.stringify(serialize(html));
  const report = vm.runInNewContext(source, context, { timeout: 10000 });
  assert.equal(JSON.stringify(serialize(html)), before, 'The fixture DOM changed');
  assert.deepEqual(calls, { mutation: 0, values: 0, forbiddenText: 0, external: 0 });
  return report;
}

let passed = 0;
function test(name, run) { run(); passed++; console.log('PASS', name); }

test('visible text excludes hidden, editable and form-value content; inline currency stays adjacent', () => {
  const report = fixture([
    { tag: 'p', children: ['Price ', { tag: 'span', children: ['3,980'] }, { tag: 'span', children: ['円'] }] },
    { tag: 'p', children: ['Next paragraph'] },
    { tag: 'p', css: { opacity: '0' }, children: [{ text: 'opacity-private', guarded: true }] },
    { tag: 'p', css: { display: 'none' }, children: [{ text: 'hidden-private', guarded: true }] },
    { tag: 'textarea', children: [{ text: 'textarea-private', guarded: true }] },
    { tag: 'select', children: [{ tag: 'option', children: [{ text: 'option-private', guarded: true }] }] },
    { tag: 'div', attrs: { contenteditable: 'true' }, children: [{ text: 'editor-private', guarded: true }] },
    { tag: 'script', children: [{ text: 'script-private', guarded: true }] },
    { tag: 'form', attrs: { action: '/book', method: 'post' }, children: [
      { tag: 'label', attrs: { for: 'name' }, children: ['Full name', { tag: 'textarea', children: [{ text: 'label-textarea-private', guarded: true }] }, { tag: 'span', attrs: { contenteditable: '' }, children: [{ text: 'label-editor-private', guarded: true }] }] },
      { tag: 'input', attrs: { id: 'name', name: 'customer', required: '' } },
      { tag: 'input', attrs: { name: 'other', 'aria-labelledby': 'hidden-name' } },
      { tag: 'span', attrs: { id: 'hidden-name' }, css: { display: 'none' }, children: ['Accessible name'] }
    ] },
    { tag: 'a', attrs: { href: '/pricing' }, children: ['Prices'] }
  ]);
  assert.equal(report.schema, 'japanese-ui-polish/1');
  assert.match(report.snapshot.text, /Price 3,980円 Next paragraph/);
  assert.doesNotMatch(report.snapshot.text, /private|Accessible name/);
  assert.equal(report.snapshot.forms[0].controls.find(x => x.name === 'customer').label, 'Full name');
  assert.equal(report.snapshot.forms[0].controls.find(x => x.name === 'other').label, 'Accessible name');
  assert.equal(report.snapshot.links[0].href, '/pricing');
  assert.equal(report.coverage.truncated, false);
  JSON.stringify(report);
});

test('route identity preserves query and hash', () => {
  const report = fixture([{ tag: 'p', children: ['Screen'] }], { pathname: '/app', search: '?tab=prices', hash: '#/checkout' });
  assert.equal(report.page.path, '/app?tab=prices#/checkout');
});

test('display:contents preserves rendered direct text and link snapshots', () => {
  const report = fixture([
    { tag: 'div', css: { display: 'contents' }, children: ['3,980', { tag: 'span', children: ['円'] }] },
    { tag: 'a', attrs: { href: '/plans' }, css: { display: 'contents' }, children: ['See ', { tag: 'span', children: ['plans'] }] },
    { tag: 'a', attrs: { href: '/nested' }, css: { display: 'contents' }, children: [{ tag: 'span', css: { display: 'contents' }, children: ['Nested link'] }] },
    { tag: 'a', attrs: { href: '/hidden' }, css: { display: 'contents' }, children: [{ tag: 'span', css: { display: 'none' }, children: [{ text: 'hidden-private', guarded: true }] }] },
    { tag: 'div', css: { opacity: '0' }, children: [{ tag: 'span', css: { display: 'contents' }, children: [{ text: 'opacity-private', guarded: true }] }] },
    { tag: 'div', css: { display: 'contents' }, children: [{ tag: 'textarea', children: [{ text: 'textarea-private', guarded: true }] }] }
  ]);
  assert.match(report.snapshot.text, /3,980円/);
  assert.doesNotMatch(report.snapshot.text, /private/);
  assert.equal(report.snapshot.links.find(x => x.href === '/plans').text, 'See plans');
  assert.equal(report.snapshot.links.find(x => x.href === '/nested').text, 'Nested link');
  assert(!report.snapshot.links.some(x => x.href === '/hidden'));
  assert(report.coverage.contentsLayoutChecks > 0);
  assert.equal(report.coverage.truncated, false);
});

test('key findings use measured geometry and explicit line breaks are excluded', () => {
  const report = fixture([
    { tag: 'h1', attrs: { id: 'heading' }, children: [{ text: '相談予約はこちら', columns: 7 }] },
    { tag: 'h2', attrs: { id: 'explicit' }, children: ['相談予約', { tag: 'br' }, 'を'] },
    { tag: 'p', attrs: { id: 'clipped' }, css: { overflowX: 'hidden' }, geometry: { clientWidth: 80, scrollWidth: 140 }, children: ['Clipped text'] },
    { tag: 'button', geometry: { width: 20, height: 20 }, children: ['Go'] },
    { tag: 'input', attrs: { placeholder: 'Name' } }
  ], { scrollWidth: 600 });
  const rules = new Set(report.findings.map(x => x.rule));
  for (const rule of ['page-horizontal-overflow', 'clipped-short-text', 'input-label-review', 'small-button-target', 'short-final-line']) assert(rules.has(rule), rule);
  assert(!report.findings.some(x => x.selector === '#explicit' && x.rule === 'short-final-line'));
  assert(report.coverage.explicitBreaksSkipped >= 1);
  assert.equal(report.coverage.truncated, false);
});

test('aesthetic choices alone do not produce findings', () => {
  const report = fixture([{ tag: 'p', css: { fontWeight: '900', borderRadius: '999px', backgroundImage: 'linear-gradient(purple, blue)' }, children: ['Brand text'] }]);
  assert.equal(report.findings.length, 0);
});

test('text-character cap is explicit', () => {
  const report = fixture([{ tag: 'span', children: ['x'.repeat(300001)] }]);
  assert.equal(report.snapshot.text.length, 300000);
  assert.equal(report.coverage.truncated, true);
});

test('text-node traversal cap is explicit', () => {
  const report = fixture(Array.from({ length: 10001 }, () => ({ tag: 'span', children: ['x'] })));
  assert.equal(report.coverage.textTraversalNodesScanned, 20000);
  assert.equal(report.coverage.truncated, true);
});

console.log(`${passed} logic tests passed. No rendered-browser checks were performed.`);
