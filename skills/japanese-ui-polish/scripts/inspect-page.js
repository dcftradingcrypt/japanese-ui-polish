// SPDX-License-Identifier: MIT
/*
 * Japanese UI polish: inspect the currently rendered top-level document.
 * Run in a browser console, or evaluate the file through an authorized browser tool.
 * Returns a JSON-serializable report. It does not change the page, click controls,
 * read input values/cookies/storage, fetch URLs, or load dependencies.
 *
 * The route key includes pathname, query and hash. Capture the same route,
 * state and viewport before and after editing. Wait for fonts
 * and application data first. Empty findings are not a quality/accessibility pass.
 * Review findings require visual judgment. Shadows, frames, dynamic states,
 * keyboard behavior and contrast require separate checks, listed in coverage.
 */
(function inspectJapaneseUI() {
  "use strict";

  const LIMITS = Object.freeze({
    elements: 4000, findings: 120, wrapElements: 160, wrapCharacters: 16000,
    text: 300000, textNodes: 20000, links: 2000, forms: 300, controls: 2000, string: 4096
  });
  const doc = document;
  const root = doc.documentElement;
  const body = doc.body;
  const normalize = value => String(value || "").replace(/\s+/gu, " ").trim();
  const round = value => Math.round(value * 100) / 100;
  const findings = [];
  const coverage = {
    scope: "rendered top-level light DOM at the current state and viewport",
    truncated: false,
    elementsTotal: 0, elementsScanned: 0, findingsOmitted: 0,
    wrapElementsChecked: 0, wrapCharactersMeasured: 0,
    wrapElementsSkipped: 0, explicitBreaksSkipped: 0,
    linksCaptured: 0, formsCaptured: 0, controlsCaptured: 0,
    textTraversalNodesScanned: 0, textNodesCaptured: 0,
    contentsLayoutChecks: 0, contentsLayoutNodesScanned: 0,
    framesSkipped: 0, openShadowRootsObserved: 0,
    fontStatus: doc.fonts ? doc.fonts.status : "unavailable",
    documentState: doc.readyState,
    limits: LIMITS,
    limitations: [
      "No interaction, keyboard, focus, hover, loading/error state or link-destination test is performed.",
      "Contrast, overlapping layers, pseudo-elements, canvas and visual brand quality require separate inspection.",
      "Iframe and shadow-root contents are excluded; closed shadow roots cannot be counted.",
      "Visibility is inferred from layout and CSS, not from pixels; an element may be obscured by another layer.",
      "Form snapshots cover visible native controls only; hidden fields, custom controls and event handlers require separate checks.",
      "The text snapshot follows DOM order and excludes form-value elements, editable regions and CSS-hidden text; visual reading order needs separate inspection.",
      "The report contains visible page text and labels, but input values are not read. Keep reports within the intended project."
    ]
  };
  const styles = new WeakMap();
  const style = el => {
    if (!styles.has(el)) styles.set(el, getComputedStyle(el));
    return styles.get(el);
  };
  const visibleCache = new WeakMap();
  function cssAllowsPaint(el) {
    const cs = style(el);
    if (cs.display === "none" || cs.visibility === "hidden" || cs.visibility === "collapse" ||
        cs.contentVisibility === "hidden") return false;
    for (let parent = el; parent; parent = parent.parentElement) {
      const ps = style(parent);
      if (ps.display === "none" || Number(ps.opacity) === 0 || ps.contentVisibility === "hidden") return false;
    }
    return true;
  }
  function contentsHasLayout(el) {
    // display:contents has no own box. Inspect rendered descendants and text
    // ranges without reading form values or changing any node.
    coverage.contentsLayoutChecks += 1;
    const walker = doc.createTreeWalker(el, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    const range = doc.createRange();
    let visited = 0;
    let node;
    while ((node = walker.nextNode())) {
      if (visited >= LIMITS.textNodes) { coverage.truncated = true; return false; }
      visited += 1;
      coverage.contentsLayoutNodesScanned += 1;
      if (node.nodeType === 1) {
        if (cssAllowsPaint(node) && [...node.getClientRects()].some(rect => rect.width > 0 && rect.height > 0)) return true;
      } else if (node.nodeType === 3 && textAllowed(node.parentElement, false) && cssAllowsPaint(node.parentElement)) {
        range.selectNodeContents(node);
        if ([...range.getClientRects()].some(rect => rect.width > 0 && rect.height > 0)) return true;
      }
    }
    return false;
  }
  function visible(el) {
    if (visibleCache.has(el)) return visibleCache.get(el);
    const result = cssAllowsPaint(el) && (el.getClientRects().length > 0 ||
      (style(el).display === "contents" && contentsHasLayout(el)));
    visibleCache.set(el, result);
    return result;
  }
  function bound(value, max = LIMITS.string) {
    const text = String(value || "");
    if (text.length <= max) return text;
    coverage.truncated = true;
    return text.slice(0, max);
  }
  const forbiddenText = new Set(["input", "textarea", "select", "option", "script", "style", "template", "noscript"]);
  function textAllowed(el, visibleOnly) {
    if (!el || String(doc.designMode || "").toLowerCase() === "on") return false;
    for (let parent = el; parent; parent = parent.parentElement) {
      if (forbiddenText.has(parent.localName)) return false;
      const editable = parent.getAttribute("contenteditable");
      if (editable !== null && editable.toLowerCase() !== "false") return false;
    }
    return !visibleOnly || visible(el);
  }
  const visibleTextCache = new WeakMap();
  const labelTextCache = new WeakMap();
  function safeText(el, visibleOnly = true) {
    const cache = visibleOnly ? visibleTextCache : labelTextCache;
    if (cache.has(el)) return cache.get(el);
    if (!textAllowed(el, visibleOnly)) { cache.set(el, ""); return ""; }
    const maxChars = visibleOnly ? LIMITS.text : LIMITS.string;
    const walker = doc.createTreeWalker(el, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    const chunks = [];
    let previousBlock = null;
    let pendingBreak = false;
    let nodes = 0;
    let characters = 0;
    let textNodes = 0;
    let node;
    while ((node = walker.nextNode())) {
      if (nodes >= LIMITS.textNodes) { coverage.truncated = true; break; }
      nodes += 1;
      if (node.nodeType === 1) {
        if (node.localName === "br" && textAllowed(node, visibleOnly)) pendingBreak = true;
        continue;
      }
      if (node.nodeType !== 3 || !textAllowed(node.parentElement, visibleOnly)) continue;
      let block = node.parentElement;
      while (block !== el && block.parentElement &&
          !/^(block|flow-root|flex|grid|list-item|table-cell|table-caption)$/.test(style(block).display)) block = block.parentElement;
      if (chunks.length && (pendingBreak || (previousBlock && previousBlock !== block))) {
        chunks.push(" ");
        characters += 1;
      }
      pendingBreak = false;
      previousBlock = block;
      const available = maxChars - characters;
      if (available <= 0) { coverage.truncated = true; break; }
      const data = node.data;
      chunks.push(data.slice(0, available));
      characters += Math.min(data.length, available);
      textNodes += 1;
      if (data.length > available) { coverage.truncated = true; break; }
    }
    if (el === body && visibleOnly) {
      coverage.textTraversalNodesScanned = nodes;
      coverage.textNodesCaptured = textNodes;
    }
    const result = normalize(chunks.join(""));
    cache.set(el, result);
    return result;
  }
  function selector(el) {
    if (el.id && window.CSS && typeof CSS.escape === "function") {
      const id = "#" + CSS.escape(el.id);
      if (doc.querySelectorAll(id).length === 1) return id;
    }
    const parts = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const tag = node.localName;
      const siblings = node.parentElement ? [...node.parentElement.children].filter(x => x.localName === tag) : [node];
      parts.unshift(tag + (siblings.length > 1 ? ":nth-of-type(" + (siblings.indexOf(node) + 1) + ")" : ""));
      if (node === body || node === root) break;
    }
    return parts.join(" > ");
  }
  function label(el) {
    const ids = normalize(el.getAttribute("aria-labelledby"));
    if (ids) {
      const fromIds = normalize(ids.split(" ").map(id => {
        const target = doc.getElementById(id);
        return target ? safeText(target, false) : "";
      }).join(" "));
      if (fromIds) return fromIds;
    }
    const aria = normalize(el.getAttribute("aria-label"));
    if (aria) return aria;
    if (el.labels && el.labels.length) {
      const fromLabels = normalize([...el.labels].map(item => safeText(item, false)).join(" "));
      if (fromLabels) return fromLabels;
    }
    const text = safeText(el);
    if (text && !el.matches("input,textarea,select")) return text;
    const imageLabel = normalize([...el.querySelectorAll("img[alt],svg title")].filter(item => textAllowed(item, false))
      .map(item => item.localName === "img" ? item.getAttribute("alt") : safeText(item, false)).join(" "));
    return imageLabel || normalize(el.getAttribute("title"));
  }
  function add(rule, level, el, evidence, suggestion) {
    if (findings.length >= LIMITS.findings) {
      coverage.findingsOmitted += 1;
      coverage.truncated = true;
      return;
    }
    findings.push({
      rule, level, selector: selector(el),
      text: (safeText(el) || label(el)).slice(0, 160),
      evidence, suggestion
    });
  }

  const width = window.innerWidth;
  const layoutWidth = root ? (root.clientWidth || width) : width;
  const page = {
    path: location.pathname + (location.search || "") + (location.hash || ""),
    title: doc.title,
    viewport: { width, height: window.innerHeight }
  };
  const snapshot = { text: "", links: [], forms: [] };
  if (!body || !root) {
    coverage.limitations.push("No HTML body was available; no checks or snapshots could be completed.");
    coverage.truncated = true;
    return { schema: "japanese-ui-polish/1", page, coverage, findings, snapshot };
  }

  const all = [...body.querySelectorAll("*")];
  coverage.elementsTotal = all.length;
  const elements = all.slice(0, LIMITS.elements);
  coverage.elementsScanned = elements.length;
  coverage.truncated = all.length > elements.length;
  coverage.framesSkipped = doc.querySelectorAll("iframe,frame").length;
  coverage.openShadowRootsObserved = elements.filter(el => el.shadowRoot).length;
  if (coverage.fontStatus === "loading") coverage.limitations.push("Fonts are still loading; rerun after they settle.");

  const scrolling = doc.scrollingElement || root;
  const scrollWidth = scrolling.scrollWidth;
  if (scrollWidth > layoutWidth + 2) {
    const overflowX = style(root).overflowX;
    const clipped = /^(hidden|clip)$/.test(overflowX) || /^(hidden|clip)$/.test(style(body).overflowX);
    add("page-horizontal-overflow", clipped ? "review" : "issue", body,
      { viewportWidth: layoutWidth, windowInnerWidth: width, documentScrollWidth: scrollWidth, rootOverflowX: overflowX, clippingDeclared: clipped },
      clipped ? "画面外の内容が意図せず隠れていないか確認する。" : "ページ全体の横スクロールを発生させている要素を確認する。");
  }

  function insideHorizontalContainer(el) {
    for (let parent = el.parentElement; parent && parent !== body && parent !== root; parent = parent.parentElement) {
      if (/^(auto|scroll|hidden|clip)$/.test(style(parent).overflowX)) return true;
    }
    return false;
  }
  const shortTextTags = "h1,h2,h3,h4,h5,h6,p,button,a,label";
  const clippingSeen = new Set();
  let outsideReported = 0;
  for (const el of elements) {
    if (!(el instanceof HTMLElement) || !visible(el)) continue;
    const cs = style(el);
    const box = el.getBoundingClientRect();
    const text = el.matches(shortTextTags + ",table") ? safeText(el) : "";
    if (scrollWidth > layoutWidth + 2 && outsideReported < 12 && text &&
        el.matches(shortTextTags + ",input,select,textarea,img,table") &&
        (box.right > layoutWidth + 2 || box.left < -2) && !insideHorizontalContainer(el)) {
      outsideReported += 1;
      add("element-outside-viewport", "review", el,
        { left: round(box.left), right: round(box.right), width: round(box.width), viewportWidth: layoutWidth },
        "この要素がページ全体のはみ出しの原因か、画像と周囲のレイアウトで確認する。");
    }

    if (text && text.length <= 120 && el.matches(shortTextTags) &&
        !el.querySelector("input,textarea,select,img,svg,table") && el.clientWidth > 0 && el.clientHeight > 0) {
      const cutX = /^(hidden|clip)$/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 2;
      const cutY = /^(hidden|clip)$/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 2;
      const lineClamp = cs.webkitLineClamp || cs.getPropertyValue("line-clamp");
      const intentional = cs.textOverflow === "ellipsis" || (lineClamp && lineClamp !== "none" && lineClamp !== "0");
      const key = [text, round(box.left), round(box.top)].join("|");
      if ((cutX || cutY) && !intentional && !clippingSeen.has(key)) {
        clippingSeen.add(key);
        add("clipped-short-text", "review", el,
          { clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, clientHeight: el.clientHeight,
            scrollHeight: el.scrollHeight, overflowX: cs.overflowX, overflowY: cs.overflowY },
          "短い文章や操作名が切れていないか確認し、必要なら幅・高さ・折り返しを調整する。");
      }
    }

    if (el.matches("input:not([type=hidden]),textarea,select") &&
        !el.matches("input[type=button],input[type=submit],input[type=reset],input[type=image]") && !label(el)) {
      add("input-label-review", "review", el,
        { type: el.type || el.localName, placeholderPresent: !!el.getAttribute("placeholder"),
          checkedSources: ["aria-labelledby", "aria-label", "associated labels", "title"] },
        "この入力欄の目的が見た目と読み上げの両方で伝わるか確認し、必要なラベルを関連付ける。");
    }

    if (el.matches("button,input[type=button],input[type=submit],input[type=reset],input[type=image]") &&
        box.width > 0 && box.height > 0 && (box.width < 24 || box.height < 24)) {
      add("small-button-target", "review", el,
        { width: round(box.width), height: round(box.height), referenceSize: 24,
          note: "Spacing and other exceptions are not evaluated; this is not a conformance failure." },
        "スマホで押し分けられるか、周囲の間隔を含めて確認する。");
    }
  }

  const segmenter = typeof Intl.Segmenter === "function" ? new Intl.Segmenter("ja", { granularity: "grapheme" }) : null;
  coverage.characterSegmentation = segmenter ? "grapheme" : "code-point";
  function segments(text) {
    if (segmenter) return [...segmenter.segment(text)].map(item => ({ text: item.segment, index: item.index }));
    const out = [];
    let index = 0;
    for (const ch of text) { out.push({ text: ch, index }); index += ch.length; }
    return out;
  }
  const wrapTargets = elements.filter(el => el instanceof HTMLElement && el.matches(shortTextTags) && visible(el));
  let wrapCandidates = 0;
  for (const el of wrapTargets) {
    const text = safeText(el);
    if (!/[\u3040-\u30ff\u3400-\u9fff]/u.test(text) || text.length > (/^H[1-6]$/.test(el.tagName) ? 180 : 80)) continue;
    wrapCandidates += 1;
    if (coverage.wrapElementsChecked >= LIMITS.wrapElements || coverage.wrapCharactersMeasured >= LIMITS.wrapCharacters) {
      coverage.truncated = true;
      coverage.wrapElementsSkipped += 1;
      continue;
    }
    const cs = style(el);
    if (el.querySelector("br")) {
      coverage.explicitBreaksSkipped += 1;
      continue;
    }
    if (cs.writingMode !== "horizontal-tb" || cs.transform !== "none" ||
        el.querySelector("ruby,sup,sub,input,textarea,select,svg") ||
        /pre|break-spaces/.test(cs.whiteSpace) ||
        [...el.querySelectorAll("*")].some(child => /^(block|flex|grid|table|list-item)/.test(style(child).display))) {
      coverage.wrapElementsSkipped += 1;
      continue;
    }
    coverage.wrapElementsChecked += 1;
    const walker = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = doc.createRange();
    const lines = [];
    let node;
    let stopped = false;
    while ((node = walker.nextNode())) {
      if (!textAllowed(node.parentElement, true)) continue;
      for (const item of segments(node.data)) {
        if (/^\s+$/u.test(item.text)) continue;
        if (coverage.wrapCharactersMeasured >= LIMITS.wrapCharacters) {
          coverage.truncated = true;
          stopped = true;
          break;
        }
        coverage.wrapCharactersMeasured += 1;
        range.setStart(node, item.index);
        range.setEnd(node, item.index + item.text.length);
        const rect = range.getClientRects()[0];
        if (!rect || rect.width <= 0 || rect.height <= 0) continue;
        let line = lines.find(itemLine => Math.min(itemLine.bottom, rect.bottom) - Math.max(itemLine.top, rect.top) >
          0.55 * Math.min(itemLine.bottom - itemLine.top, rect.height));
        if (!line) { line = { top: rect.top, bottom: rect.bottom, text: "", characters: 0 }; lines.push(line); }
        line.top = Math.min(line.top, rect.top);
        line.bottom = Math.max(line.bottom, rect.bottom);
        line.text += item.text;
        line.characters += 1;
      }
      if (stopped) break;
    }
    if (stopped || lines.length < 2) continue;
    lines.sort((a, b) => a.top - b.top);
    const last = lines[lines.length - 1];
    if (last.characters <= 3) {
      add("short-final-line", "review", el,
        { lines: lines.map(line => line.text), lastLineCharacters: last.characters, fontSize: cs.fontSize,
          lineHeight: cs.lineHeight, letterSpacing: cs.letterSpacing, availableWidth: round(el.getBoundingClientRect().width) },
        "最後の短い行が不自然か目で確認する。意味やブランド表現を保ち、必要な場合だけ折り返しを整える。");
    }
  }
  coverage.wrapCandidates = wrapCandidates;

  snapshot.text = safeText(body);
  let linksSeen = 0;
  for (const el of doc.querySelectorAll("a[href]")) {
    if (!visible(el)) continue;
    linksSeen += 1;
    if (snapshot.links.length >= LIMITS.links) { coverage.truncated = true; continue; }
    snapshot.links.push({ href: bound(el.getAttribute("href")), text: bound(label(el), 1000) });
  }
  coverage.linksTotal = linksSeen;
  coverage.linksCaptured = snapshot.links.length;
  let formsSeen = 0;
  let controlsSeen = 0;
  for (const form of doc.forms) {
    const controls = [...form.elements].filter(el =>
      el instanceof HTMLElement && el.matches("input:not([type=hidden]),textarea,select,button") && visible(el));
    if (!visible(form) && !controls.length) continue;
    formsSeen += 1;
    controlsSeen += controls.length;
    if (snapshot.forms.length >= LIMITS.forms) { coverage.truncated = true; continue; }
    const entry = { action: bound(form.getAttribute("action") || ""), method: (form.getAttribute("method") || "get").toLowerCase(), controls: [] };
    for (const el of controls) {
      if (coverage.controlsCaptured >= LIMITS.controls) { coverage.truncated = true; continue; }
      entry.controls.push({ name: bound(el.getAttribute("name") || "", 512), type: el.type || el.localName,
        required: !!el.required, disabled: el.matches(":disabled"), label: bound(label(el), 1000) });
      coverage.controlsCaptured += 1;
    }
    snapshot.forms.push(entry);
  }
  coverage.formsTotal = formsSeen;
  coverage.controlsTotal = controlsSeen;
  coverage.formsCaptured = snapshot.forms.length;
  if (coverage.truncated) coverage.limitations.push("At least one scan or snapshot limit was reached; inspect the omitted area separately.");
  const report = { schema: "japanese-ui-polish/1", page, coverage, findings, snapshot };
  if (typeof console !== "undefined" && typeof console.table === "function") {
    console.table(findings.map(item => ({ 種類: item.rule, 判断: item.level, 場所: item.selector, 内容: item.text, 確認: item.suggestion })));
  }
  return report;
})();
