/**
 * Cleans the HTML the visual editor sends before it is stored or previewed.
 *
 * The editor is a "what you see is what you get" page, so what arrives is
 * whatever the browser (or a paste from ChatGPT, Word or a web page) produced:
 * inline styles, spans, classes, the odd script. This keeps a small set of tags
 * and attributes — the same set the 37 imported posts use, plus tables — and
 * drops everything else, so a pasted post can never break the page layout or
 * carry anything that runs.
 *
 * Workers have no DOM, so this is a small tokenizer rather than a parser. It
 * always emits balanced tags.
 */

// tag -> attributes kept
const ALLOWED = {
  p: [], h2: [], h3: [], h4: [], h5: [],
  ul: [], ol: [], li: [], blockquote: [],
  strong: [], em: [], u: [], s: [], sub: [], sup: [],
  br: [], hr: [],
  a: ['href', 'title'],
  img: ['src', 'alt', 'width', 'height'],
  figure: ['class'], figcaption: [],
  table: [], thead: [], tbody: [], tr: [], th: [], td: [],
};
const RENAME = { b: 'strong', i: 'em', h1: 'h2', h6: 'h5', strike: 's', del: 's' };
const VOID = { br: 1, hr: 1, img: 1 };
// removed together with everything inside them
const DROP_WHOLE = {
  script: 1, style: 1, iframe: 1, object: 1, embed: 1, noscript: 1, template: 1,
  svg: 1, math: 1, head: 1, title: 1, select: 1, textarea: 1, button: 1, canvas: 1,
  video: 1, audio: 1,
};
const FIGURE_SIZES = { 'size-m': 1, 'size-s': 1 };
const OWN_HOST = 'balancehomeorganizing.com';

const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", colon: ':', tab: '\t', newline: '\n', nbsp: ' ' };

function decodeEntities(s) {
  return String(s).replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);?/gi, (m, e) => {
    const k = e.toLowerCase();
    if (k[0] === '#') {
      const n = k[1] === 'x' ? parseInt(k.slice(2), 16) : parseInt(k.slice(1), 10);
      return n > 0 && n < 0x10ffff ? String.fromCodePoint(n) : '';
    }
    return k in NAMED ? NAMED[k] : m;
  });
}

const attrEsc = (s) =>
  String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** A web, mail, phone or site-relative address; anything else (javascript:, data:) is refused. */
export function safeUrl(raw) {
  const v = decodeEntities(raw).replace(/[\u0000- \u007f]+/g, '').trim();
  if (!v) return null;
  const scheme = v.match(/^([a-z][a-z0-9+.-]*):/i);
  if (scheme && !/^(https?|mailto|tel)$/i.test(scheme[1])) return null;
  return decodeEntities(raw).trim();
}

function hostOf(url) {
  const m = String(url).match(/^https?:\/\/([^/?#]+)/i);
  return m ? m[1].toLowerCase().replace(/^www\./, '') : '';
}

/** Amazon's own domains and its short links: these are affiliate links. */
export function isAmazon(url) {
  const h = hostOf(url);
  return /(^|\.)amzn\.to$/.test(h) || /(^|\.)a\.co$/.test(h) || /(^|\.)amazon\.[a-z.]{2,6}$/.test(h);
}

function parseAttrs(src) {
  const out = {};
  const re = /([^\s"'<>\/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
  let m;
  while ((m = re.exec(src))) {
    const name = m[1].toLowerCase();
    if (!(name in out)) out[name] = m[2] ?? m[3] ?? m[4] ?? '';
  }
  return out;
}

function openTag(tag, attrs) {
  const keep = ALLOWED[tag];
  const parts = [];

  if (tag === 'a') {
    const href = attrs.href != null ? safeUrl(attrs.href) : null;
    if (!href) return null; // a link with nowhere to go: keep its text only
    parts.push(`href="${attrEsc(href)}"`);
    if (attrs.title) parts.push(`title="${attrEsc(decodeEntities(attrs.title))}"`);
    const host = hostOf(href);
    if (host && host !== OWN_HOST) {
      parts.push('target="_blank"', `rel="${isAmazon(href) ? 'noopener sponsored' : 'noopener'}"`);
    }
  } else if (tag === 'img') {
    const src = attrs.src != null ? safeUrl(attrs.src) : null;
    if (!src) return null;
    parts.push(`src="${attrEsc(src)}"`, `alt="${attrEsc(decodeEntities(attrs.alt || ''))}"`);
    for (const k of ['width', 'height']) {
      if (/^\d{1,5}$/.test(attrs[k] || '')) parts.push(`${k}="${attrs[k]}"`);
    }
    parts.push('loading="lazy"', 'decoding="async"');
  } else if (tag === 'figure') {
    const size = String(attrs.class || '').split(/\s+/).find((c) => FIGURE_SIZES[c]);
    if (size) parts.push(`class="${size}"`);
  } else {
    for (const k of keep) {
      if (attrs[k]) parts.push(`${k}="${attrEsc(decodeEntities(attrs[k]))}"`);
    }
  }
  return `<${tag}${parts.length ? ' ' + parts.join(' ') : ''}${VOID[tag] ? ' /' : ''}>`;
}

export function sanitizeHtml(input) {
  const src = String(input ?? '').replace(/\r\n?/g, '\n');
  const re = /<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<!doctype[^>]*>|<(\/?)([a-zA-Z][a-zA-Z0-9:-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>|[^<]+|</gi;
  const out = [];
  const stack = [];
  let dropping = null; // tag whose whole content is being discarded
  let m;

  while ((m = re.exec(src))) {
    const tok = m[0];
    const rawName = m[2] ? m[2].toLowerCase() : null;

    if (dropping) {
      if (rawName === dropping && m[1] === '/') dropping = null;
      continue;
    }
    if (!rawName) {
      if (tok[0] === '<' && tok.length > 1) continue; // comment, CDATA, doctype
      out.push(tok === '<' ? '&lt;' : tok.replace(/>/g, '&gt;'));
      continue;
    }
    if (DROP_WHOLE[rawName]) {
      if (m[1] !== '/' && !/\/\s*$/.test(m[3])) dropping = rawName;
      continue;
    }

    const tag = RENAME[rawName] || rawName;
    if (!(tag in ALLOWED)) continue; // unknown tag: keep what is inside it

    if (m[1] === '/') {
      if (VOID[tag]) continue;
      const at = stack.lastIndexOf(tag);
      if (at < 0) continue; // closer with no opener
      while (stack.length > at) {
        const t = stack.pop();
        if (t[0] !== '#') out.push(`</${t}>`);
      }
      continue;
    }

    const html = openTag(tag, parseAttrs(m[3]));
    if (html === null) {
      if (!VOID[tag]) stack.push('#skip:' + tag); // remember so its closer is swallowed too
      continue;
    }
    out.push(html);
    if (!VOID[tag]) stack.push(tag);
  }
  while (stack.length) {
    const t = stack.pop();
    if (t[0] !== '#') out.push(`</${t}>`);
  }

  return tidy(out.join(''));
}

/** Drop the empty paragraphs and stray breaks an editor leaves at the edges. */
function tidy(html) {
  const empty = /<(p|h[2-5]|li|blockquote|figure|figcaption|strong|em|u|s|a\b[^>]*)>(?:\s|&nbsp;| |<br \/>)*<\/(?:p|h[2-5]|li|blockquote|figure|figcaption|strong|em|u|s|a)>/g;
  let prev;
  do { prev = html; html = html.replace(empty, ''); } while (html !== prev);
  return html.replace(/^(?:\s|<br \/>)+|(?:\s|<br \/>)+$/g, '');
}
