// Google AI Mode share page -> [{user, time, ai(markdown), raw(visible text for completeness check), dropped(footer text removed on purpose)}].
// Anchors are Google's semantic data-attributes (not obfuscated class names):
//   [data-scope-id="turn"]  one Q&A round; the user bubble is the element after its a11y <h2>
//   [data-subtree="aimc"]   the AI answer body;  [data-animation-skip] .kwdzO  the turn timestamp
// Source cards (SourceCardLaw): <li> whose child <div[data-src-id]> holds <a href="/goto?url=TOKEN"> (site .jdxGff, title .gpZmoc,
// snippet [data-crb-snippet-text]) -> "> [!source] 參考來源" callout. The card href is an opaque Google redirect; the real URL
// exists only in the hidden comment payload of the inline citation chip (<a.PMDqCb href=same TOKEN>), so url = chipMap[TOKEN].
() => {
  const out = [], dropped = [];
  const SKIP = new Set(['BUTTON','SVG','TEXTAREA','SCRIPT','STYLE','NOSCRIPT','IMG','INPUT','svg']);
  // display:contents wrappers report checkVisibility()=false but their children render
  // real <button> and role="button" widgets (citation chips, "顯示全部" show-all expander): UI, not content
  // an inline <span role="button"> without icon wrapping prose (entity/place chip, e.g. <u><span role=button>板橋的實體維修中心</span></u>) is sentence text, not UI
  const isBtn = el => el.tagName === 'BUTTON' ||
    (el.getAttribute('role') === 'button' && !(el.tagName === 'SPAN' && getComputedStyle(el).display === 'inline' && !el.querySelector('svg,img,button') && el.innerText.trim()));
  const vis = el => !el.checkVisibility || el.checkVisibility() || getComputedStyle(el).display === 'contents';
  // 261016 C5 ImgMarkLaw: a content-sized picture (IMG/SVG >= 64px both sides, not an icon inside a button) cannot be captured as text;
  // leave a visible marker instead of dropping it silently (otherwise a heading followed by a figure looks like a lost section)
  // IFRAME = Google sandboxed widget (scf.usercontent.goog SafeContentFrame shim; chart injected later by postMessage,
  // cross-origin so neither its DOM nor its source holds the data) -> marker asking for a screenshot
  const pic = n => {
    if (!/^(IMG|SVG|svg|IFRAME)$/.test(n.tagName) || !vis(n) || n.closest('button,[role="button"]')) return '';
    const r = n.getBoundingClientRect();
    if (r.width < 64 || r.height < 64) return '';
    if (n.tagName === 'IFRAME') return '〔互動圖表未擷取（Google 小工具，無法抓取，可截圖補上）〕';
    const alt = (n.getAttribute('alt') || n.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim();
    return alt ? `〔圖片未擷取：${alt}〕` : '〔圖片未擷取〕';
  };
  // 261015 MathStructLaw: MathML -> linear text keeping structure (mfrac a/b, msup ^, ° for ∘ exponent, msub _); annotation dropped
  const mt = n => {
    if (n.nodeType === 3) return n.textContent;
    if (n.nodeType !== 1) return '';
    const tag = n.tagName.toLowerCase(), c = [...n.children];
    if (tag === 'annotation' || tag === 'annotation-xml') return '';
    const g = x => { const t = mt(x).trim(); return /^[\w.∘°\u0370-\u03ff]+$/u.test(t) || /^\(.*\)$/.test(t) || /^\|.*\|$/.test(t) ? t : `(${t})`; };
    if (tag === 'mfrac' && c.length === 2) return `${g(c[0])}/${g(c[1])}`;
    if (tag === 'msup' && c.length === 2) { const e = mt(c[1]).trim(); return mt(c[0]) + (e === '∘' ? '°' : '^' + g(c[1])); }
    if (tag === 'msub' && c.length === 2) return mt(c[0]) + '_' + g(c[1]);
    if (tag === 'msubsup' && c.length === 3) return mt(c[0]) + '_' + g(c[1]) + '^' + g(c[2]);
    if (tag === 'msqrt') return `√(${c.map(mt).join('')})`;
    return [...n.childNodes].map(mt).join('');
  };
  // 261207 CodeBlockLaw: .aiModeUiCodeBlock__Container = header (.GlO4G language label) + <pre><code> source + footer ("請謹慎使用程式碼。" + copy button).
  // -> ```lang fence with the original newlines/indent; label and footer UI text go to dropped (guard exempt).
  // inside a list item (inline path) newlines are \u0002 placeholders so the LI blank-line collapse / re-indent cannot mangle the source
  const isCode = el => el.nodeType === 1 && /aiModeUiCodeBlock__Container/.test(el.getAttribute('class') || '') && !!el.querySelector('pre');
  const codeFence = (el, nl) => {
    const lang = (el.querySelector('.GlO4G')?.textContent || '').trim();
    const code = el.querySelector('pre').textContent.replace(/\u200b/g, '').replace(/\n+$/, '');
    dropped.push(lang, ...el.innerText.split('\n').map(x => x.trim()).filter(x => x && !code.includes(x)));
    return '```' + lang.toLowerCase().replace(/\s+/g, '') + nl + code.split('\n').join(nl) + nl + '```';
  };
  const inline = n => {
    if (n.nodeType === 3) return n.textContent;
    if (n.nodeType === 1 && isBtn(n)) { dropped.push(n.innerText); return ''; }
    // 261207 HighlightMarkLaw: <mark> wraps bold key sentences with screen-reader-only "[醒目顯示開始/結束]" spans (data-skip-highlighting) -> drop marker text, keep content
    if (n.nodeType === 1 && n.tagName === 'SPAN' && n.hasAttribute('data-skip-highlighting') && /^\s*\[醒目顯示(開始|結束)\]\s*$/.test(n.textContent)) { dropped.push(n.textContent); return ''; }
    if (isCode(n)) return '\u0002' + codeFence(n, '\u0002') + '\u0002';
    if (n.nodeType === 1 && pic(n)) return '\n' + pic(n) + '\n';
    if (n.nodeType !== 1 || SKIP.has(n.tagName) || !vis(n)) return '';
    if (n.tagName === 'BR') return '\n';
    // 261015 ImgMathLaw: formula rendered as image tiles (data-xpm-latex wrapper without MathML) -> its visible glyph text,
    // NFKC so math-italic 𝑋/𝜆/𝚫 become X/λ/Δ (otherwise the whole formula is silently lost)
    if (n.hasAttribute('data-xpm-copy-root') && n.hasAttribute('data-xpm-latex') && !n.querySelector('math'))
      return n.innerText.replace(/\s+/g, '').normalize('NFKC').replace(/∘/g, '°');
    if (n.tagName.toLowerCase() === 'math') return mt(n);
    const s = [...n.childNodes].map(inline).join('');
    // a DIV laid out inline (inline-block formula wrapper) or one that only boxes a MathML formula
    // (e.g. "→" rendered as <math>) is inline text, not a paragraph
    if (n.tagName === 'DIV' && /^inline/.test(getComputedStyle(n).display)) return n.querySelector('math') ? s.replace(/\s*\n\s*/g, '') : s;  // 261015：行內公式內部不換行
    const m = n.tagName === 'DIV' && n.querySelector('math');
    if (m && n.innerText.replace(/\s/g, '') === [...m.querySelectorAll('mi,mo,mn,mtext')].map(x => x.textContent).join('').replace(/\s/g, '')) return s;
    // 261027 NestedOlLaw: nested <ol> item keeps its number (CSS marker is not in innerText, so the guard can't catch the loss)
    if (n.tagName === 'LI' && n.parentElement && n.parentElement.tagName === 'OL')
      return '\n' + ([...n.parentElement.children].filter(x => x.tagName === 'LI').indexOf(n) + 1) + '. ' + s.trim() + '\n';
    if (/^(DIV|P|LI)$/.test(n.tagName)) return '\n' + s + '\n';
    if ((n.tagName === 'STRONG' || n.tagName === 'B') && s.trim()) return `**${s.trim()}** `.replace(/\*\* $/, '**');
    return s;
  };
  const GOTO = 'a[href^="/goto?url="]';
  // 261027 DirectHrefCardLaw: cards now link the real URL (was /goto?url= token) and the title span lost .gpZmoc -> aria-label
  const CARD_A = ':scope > div[data-src-id] > a[href]';
  const isCard = li => li.tagName === 'LI' && !!li.querySelector(CARD_A);
  const chipUrls = {};  // /goto href -> real URL (per turn)
  const SRC = '\u0001SRC';
  const cardLines = li => {
    const g = q => (li.querySelector(q)?.innerText || '').replace(/\u200b/g, '').trim();
    const a = li.querySelector(CARD_A), href = a.getAttribute('href');
    const site = g('.jdxGff').replace(/\s+/g, ' ');
    const title = (g('.gpZmoc') || (a.getAttribute('aria-label') || '').replace(/，影片，在「[^」]*」觀看$/, '')).replace(/\s+/g, ' ') || site;
    const url = ((href.startsWith('/goto?url=') ? chipUrls[href] : /^https?:\/\//.test(href) ? href : '') || '').replace(/\(/g, '%28').replace(/\)/g, '%29').replace(/\s/g, '%20');
    dropped.push(li.innerText);   // card chrome (video length "7m", thumbnail) is not content; guard exempt
    const esc = title.replace(/([\[\]])/g, '\\$1');
    const head = '> - ' + site + '｜' + (url ? `[${esc}](${url})` : title);
    const snip = g('[data-crb-snippet-text]').split('\n').map(x => x.trim()).filter(Boolean).map(x => '>   ' + x);
    return SRC + [head, ...snip].join('\n');
  };
  const BLOCK = /^(DIV|P|H[1-6]|UL|OL|LI|TABLE|SECTION|BLOCKQUOTE|PRE)$/;
  const hasBlock = el => [...el.children].some(c => BLOCK.test(c.tagName));
  const cell = c => inline(c).trim().replace(/\s*\n\s*/g, '<br>').replace(/\|/g, '\\|').trim();
  const walk = (el, depth) => {
    if (isBtn(el)) { dropped.push(el.innerText); return; }
    if (pic(el)) { out.push(pic(el), ''); return; }
    if (SKIP.has(el.tagName) || !vis(el)) return;
    // footer (privacy/terms/legal links) sits inside the answer subtree
    // recorded in `dropped` so the completeness guard knows it was removed on purpose, not lost
    if (el.querySelector('a[href*="policies.google.com"]') && el.innerText.length < 200) { dropped.push(el.innerText); return; }
    if (isCode(el)) { out.push(codeFence(el, '\n'), ''); return; }
    const t = el.tagName;
    const lvl = /^H[1-6]$/.test(t) ? +t[1] : (el.getAttribute('role') === 'heading' ? +(el.getAttribute('aria-level') || 3) : 0);
    // 261027 EchoHeadLaw: Google's screen-reader heading echoing the question ("AI 模式針對「…」的回覆") is UI noise, not answer text
    if (lvl && /^(AI 模式針對[\s\S]*的回覆|AI Mode response to[\s\S]*)$/.test(el.innerText.trim())) { dropped.push(el.innerText); return; }
    if (lvl) { const s = inline(el).replace(/\s+/g, ' ').trim(); if (s) out.push('#'.repeat(Math.min(6, lvl + 1)) + ' ' + s, ''); return; }
    if (false) { const s = inline(el).trim(); if (s) out.push('#'.repeat(Math.min(6, +t[1] + 1)) + ' ' + s); return; }
    if (t === 'UL' || t === 'OL') {
      [...el.children].filter(li => li.tagName === 'LI' && vis(li)).forEach((li, i) => {
        if (isCard(li)) { out.push(cardLines(li)); return; }
        // 261102 DupOrdinalLaw: walk already prefixes `${i+1}. `; inline(li) would add NestedOlLaw's number again ("1. 1. **x**") -> inline the children only
        const s = [...li.childNodes].map(inline).join('').trim().replace(/\n\s*\n+/g, '\n').replace(/\n/g, '\n' + '  '.repeat(depth + 1)).replace(/\u0002/g, '\n' + '  '.repeat(depth + 1));
        if (s) out.push('  '.repeat(depth) + (t === 'OL' ? `${i + 1}. ` : '- ') + s);
      });
      out.push('');
      return;
    }
    if (t === 'TABLE') {
      const rows = [...el.querySelectorAll('tr')].map(r => [...r.children].map(cell));
      if (rows.length) {
        out.push('| ' + rows[0].join(' | ') + ' |', '|' + rows[0].map(() => ' --- ').join('|') + '|');
        rows.slice(1).forEach(r => out.push('| ' + r.join(' | ') + ' |'));
        out.push('');
      }
      return;
    }
    if (hasBlock(el)) { [...el.children].forEach(c => walk(c, depth)); return; }
    const s = inline(el).replace(/\n{2,}/g, '\n').trim();
    if (s) out.push(s, '');
  };
  const turns = [...document.querySelectorAll('[data-scope-id="turn"]')]
    .filter(t => !t.parentElement.closest('[data-scope-id="turn"]'));
  return turns.map(t => {
    const h2 = [...t.querySelectorAll('h2')].find(h => h.nextElementSibling);
    let user = h2 ? h2.nextElementSibling.innerText.trim() : '';
    // 261208 AttachAskLaw: an attachment turn's bubble holds only the chip hint; the typed question lives in the a11y label
    // "你傳送了「…」並說：「…」" (h2 / sr-only text) -> append it after the hint (hint first, question second)
    const sent = [h2 && h2.innerText, ...[...t.querySelectorAll('[aria-label]')].map(e => e.getAttribute('aria-label'))]
      .map(x => (x || '').match(/你傳送了「[^」]*」並說：「([\s\S]*)」\s*$/)).find(Boolean);
    if (sent && sent[1].trim() && !user.includes(sent[1].trim())) user = (user ? user + '\n\n' : '') + sent[1].trim();
    const ts = t.querySelector('[data-animation-skip] .kwdzO');
    const ans = t.querySelector('[data-subtree="aimc"]');
    out.length = 0; dropped.length = 0;
    for (const k in chipUrls) delete chipUrls[k];
    if (ans) {
      const tw = document.createTreeWalker(ans, NodeFilter.SHOW_COMMENT); let c;
      while ((c = tw.nextNode())) {
        const a = c.parentElement && c.parentElement.querySelector(GOTO);
        if (!a || !c.data.includes('|||[["') && !c.data.includes('|||[[&quot;')) continue;
        try { const u = JSON.parse(c.data.slice(c.data.indexOf('|||') + 3).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'))[0][7]; if (typeof u === 'string' && /^https?:\/\//.test(u)) chipUrls[a.getAttribute('href')] = u; } catch (e) {}
      }
    }
    if (ans) walk(ans, 0);
    // adjacent <strong> runs serialize as "**a****b**" → merge into one bold run
    // adjacent source cards (separated only by blank lines) -> one callout block
    const merged = [];
    for (const x of out) {
      if (x.startsWith(SRC)) {
        let j = merged.length; while (j > 0 && merged[j - 1] === '') j--;
        if (j > 0 && merged._src) { merged.length = j; merged[j - 1] += '\n' + x.slice(SRC.length); merged.push(''); }
        else { merged.push('', '> [!source] 參考來源\n' + x.slice(SRC.length), ''); merged._src = true; }
      } else { merged.push(x); if (x !== '') merged._src = false; }
    }
    const ai = merged.join('\n').replace(/\n{3,}/g, '\n\n').replace(/\*{4}/g, '').replace(/\u0002/g, '\n').trim();
    return { user, time: ts ? ts.innerText.trim() : '', ai, raw: ans ? ans.innerText : '', dropped: dropped.join('\n') };
  });
}
