// Gemini share page (gemini.google.com/share/ID) -> {meta:{title, model, published}, turns:[{user, time, ai(markdown), raw, dropped}]}.
// Anchors are Gemini's Angular custom elements (stable component names, not obfuscated classes):
//   share-turn-viewer   one Q&A round        user-query p.query-text-line   user prompt lines (h5 a11y label skipped)
//   user-query-file-preview [data-test-id=filename-label]   uploaded file chip (file body is not in the share page)
//   message-content div.markdown   AI answer   .math-inline/.math-block[data-math]   KaTeX with the original LaTeX
//   code-block (.code-block-decoration = language label + buttons, code[data-test-id=code-content])   table-block > table
//   source-footnote / sources-carousel-inline   citation shells, empty in share view (no URL to keep)
// The page is discarded after evaluate, so the answer DOM is normalized in place first: `raw` (visible text for the
// completeness guard) and `ai` (markdown) are then computed from the same tree and only differ by markdown syntax.
() => {
  const q = (root, s) => root.querySelector(s);
  const txt = el => (el ? el.innerText : '').replace(/​/g, '').trim();
  const sv = q(document, 'share-viewer') || document;
  const meta = {
    title: txt(q(sv, 'h1.headline')),
    created_with: txt(q(sv, 'strong.gds-emphasized-body-s')),  // header「透過「X」建立」: the Gem (or mode) the chat ran in
    published: txt(q(sv, '.publish-time-text')),  // locale-dependent text; run.py parses it to ISO
  };

  const prep = ans => {
    ans.querySelectorAll('.math-block[data-math]').forEach(m => {
      const d = document.createElement('div'); d.textContent = '$$' + m.getAttribute('data-math').trim() + '$$'; m.replaceWith(d);
    });
    ans.querySelectorAll('.math-inline[data-math]').forEach(m => {
      const s = document.createElement('span'); s.textContent = '$' + m.getAttribute('data-math').trim() + '$'; m.replaceWith(s);
    });
    ans.querySelectorAll('code-block').forEach(cb => {
      const lang = txt(q(cb, '.code-block-decoration > span'));
      cb.setAttribute('data-gf-lang', lang.toLowerCase().replace(/\s+/g, ''));
      cb.querySelectorAll('.code-block-decoration').forEach(x => x.remove());
    });
    ans.querySelectorAll('source-footnote, sources-carousel-inline, button, gem-icon-button, mat-icon, .cdk-visually-hidden')
      .forEach(x => x.remove());
  };

  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA', 'INPUT', 'SVG', 'svg']);
  const vis = el => !el.checkVisibility || el.checkVisibility() || getComputedStyle(el).display === 'contents';
  // ImgMarkLaw (same as note-from-google-ai): a content picture cannot become text -> https image kept as markdown, else a marker
  const pic = n => {
    if (n.tagName !== 'IMG' || n.classList.contains('katex-svg')) return '';
    const r = n.getBoundingClientRect();
    if (r.width < 64 || r.height < 64) return '';
    const alt = (n.getAttribute('alt') || '').replace(/\s+/g, ' ').trim();
    const src = n.getAttribute('src') || '';
    return /^https:\/\//.test(src) ? `![${alt.replace(/([\[\]])/g, '\\$1')}](${src})` : (alt ? `〔圖片未擷取：${alt}〕` : '〔圖片未擷取〕');
  };
  const wrap = (mark, s) => { const t = s.trim(); return t ? s.replace(t, mark + t + mark) : s; };
  const inline = n => {
    if (n.nodeType === 3) return n.textContent.replace(/​/g, '');
    if (n.nodeType !== 1 || SKIP.has(n.tagName) || !vis(n)) return '';
    if (pic(n)) return pic(n);
    const t = n.tagName;
    if (t === 'BR') return '\n';
    if (t === 'CODE') return '`' + n.textContent + '`';
    const s = [...n.childNodes].map(inline).join('');
    if (t === 'B' || t === 'STRONG') return wrap('**', s);
    if (t === 'I' || t === 'EM') return wrap('*', s);
    if (t === 'A' && /^https?:\/\//.test(n.getAttribute('href') || '') && s.trim())
      return `[${s.trim().replace(/([\[\]])/g, '\\$1')}](${n.getAttribute('href').replace(/\(/g, '%28').replace(/\)/g, '%29').replace(/\s/g, '%20')})`;
    if (/^(DIV|P)$/.test(t)) return '\n' + s + '\n';
    return s;
  };
  const one = s => s.replace(/[ \t]*\n[ \t]*/g, '\n').replace(/\n{2,}/g, '\n').trim();
  const BLOCK = /^(DIV|P|H[1-6]|UL|OL|LI|TABLE|PRE|BLOCKQUOTE|HR|CODE-BLOCK|TABLE-BLOCK)$/;
  const hasBlock = el => [...el.children].some(c => BLOCK.test(c.tagName) || hasBlock(c));
  const cell = c => one(inline(c)).replace(/\n/g, '<br>').replace(/\|/g, '\\|');

  const walk = (el, out) => {
    if (SKIP.has(el.tagName) || !vis(el)) return;
    if (pic(el)) { out.push(pic(el), ''); return; }
    const t = el.tagName;
    if (/^H[1-6]$/.test(t)) { const s = one(inline(el)).replace(/\n/g, ' '); if (s) out.push('#'.repeat(Math.min(6, +t[1])) + ' ' + s, ''); return; }
    if (t === 'HR') { out.push('***', ''); return; }
    if (t === 'CODE-BLOCK') {
      const code = q(el, 'code[data-test-id="code-content"]') || q(el, 'code') || q(el, 'pre');
      out.push('```' + (el.getAttribute('data-gf-lang') || ''), (code ? code.innerText : '').replace(/\n$/, ''), '```', '');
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
    if (t === 'BLOCKQUOTE') {
      const sub = []; [...el.children].forEach(c => walk(c, sub));
      const s = sub.join('\n').replace(/\n{3,}/g, '\n\n').trim();
      if (s) out.push(s.split('\n').map(l => l ? '> ' + l : '>').join('\n'), '');
      return;
    }
    // a list item can hold blocks (nested list, code-block, math-block, table): render its content as blocks, then indent
    // under the marker; blank lines are dropped (tight list) except inside code fences
    if (t === 'UL' || t === 'OL') {
      let k = +(el.getAttribute('start') || 1);
      [...el.children].filter(li => li.tagName === 'LI' && vis(li)).forEach(li => {
        const mark = t === 'OL' ? `${k++}. ` : '- ', ind = ' '.repeat(mark.length);
        const sub = [];
        let buf = [];
        const flush = () => { const s = one(buf.map(inline).join('')); if (s) sub.push(s); buf = []; };
        [...li.childNodes].forEach(c => {
          if (c.nodeType === 1 && (BLOCK.test(c.tagName) || hasBlock(c))) { flush(); walk(c, sub); } else buf.push(c);
        });
        flush();
        let fence = false;
        const lines = sub.join('\n').split('\n').filter(l => { if (/^\s*```/.test(l)) fence = !fence; return fence || /^\s*```/.test(l) || l.trim(); });
        if (lines.length) out.push(mark + lines.map((l, i) => (i && l ? ind + l : l)).join('\n'));
      });
      out.push('');
      return;
    }
    if (hasBlock(el)) { [...el.children].forEach(c => walk(c, out)); return; }
    const s = one(inline(el));
    if (s) out.push(s, '');
  };

  const turns = [...document.querySelectorAll('share-turn-viewer')].map(tv => {
    const lines = [...tv.querySelectorAll('user-query p.query-text-line')].map(p => p.innerText.replace(/​/g, '').trimEnd());
    const files = [...tv.querySelectorAll('user-query-file-preview')].map(fp => {
      const name = txt(q(fp, '[data-test-id="filename-label"]'));
      return name ? `📎 附件：${name}` : '📎 附件：圖片（分享頁未露檔名）';  // 261126 AttachNameLaw：與 n2p_attach --name 同格式
    });
    const user = [...files, lines.join('\n').trim()].filter(Boolean).join('\n\n');
    const ans = q(tv, 'message-content div.markdown') || q(tv, 'message-content');
    const out = [];
    if (ans) { prep(ans); walk(ans, out); }
    const ai = out.join('\n').replace(/\n{3,}/g, '\n\n').replace(/\*{4}/g, '').trim();
    return { user, time: '', ai, raw: ans ? ans.innerText : '', dropped: '' };
  });
  return { meta, turns };
}
