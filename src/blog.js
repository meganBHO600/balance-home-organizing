/**
 * Blog rendering from D1.
 *
 * Posts live in the database so Megan can publish without a git push. The page
 * shell comes from chrome.json, which tools/build.py generates from the same
 * nav()/footer() used by the static pages — so the two cannot drift apart.
 *
 * Anything not found in D1 falls through to the static files, so the site keeps
 * working before and during the migration.
 */
import chrome from './chrome.json';
import imgDims from './imgdims.json';
import { isAmazon } from './sanitize.js';

const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function shell(kind, { title, description, headExtra = '', body }) {
  const c = chrome[kind];
  return (
    c.head
      .replace('@@TITLE@@', esc(title))
      .replace('@@DESCRIPTION@@', esc(description))
      .replace('@@HEAD_EXTRA@@', headExtra) +
    body +
    c.tail
  );
}

const html = (markup, status = 200) =>
  new Response(markup, {
    status,
    headers: {
      'content-type': 'text/html; charset=utf-8',
      'cache-control': 'public, max-age=60',
    },
  });

// Dates are shown in the business's own time zone. In UTC, a post published
// after 4 or 5 pm in California carried the next day's date.
const SITE_TZ = 'America/Los_Angeles';

function fmtDate(ms) {
  return new Date(ms).toLocaleDateString('en-US', {
    year: 'numeric', month: 'long', day: 'numeric', timeZone: SITE_TZ,
  });
}

/** YYYY-MM-DD in the site's time zone, for the <time datetime> attribute. */
function isoDay(ms) {
  return new Date(ms).toLocaleDateString('en-CA', { timeZone: SITE_TZ });
}

/** JSON that cannot close the <script> tag it sits in. */
const safeJson = (x) => JSON.stringify(x).replace(/</g, '\\u003c');

/** Google cuts titles at about 60 characters: keep a long post title whole and drop the business name. */
export function fitTitle(title) {
  const full = `${title} — Balance Home Organizing`;
  return full.length <= 62 ? full : title;
}

/**
 * Add width and height to the site's own photos in a post, so the page does
 * not jump around while they load. Sizes come from imgdims.json (built by
 * tools/build.py); photos uploaded from the editor are left as they are.
 */
export function sizeImages(markup) {
  return String(markup || '').replace(/<img\b[^>]*>/gi, (tag) => {
    if (/\swidth=/i.test(tag)) return tag;
    const src = /src="([^"]+)"/i.exec(tag);
    const d = src && imgDims[src[1].replace(/^(?:\.\.\/|\/)+/, '')];
    return d ? tag.replace(/<img\s/i, `<img width="${d[0]}" height="${d[1]}" `) : tag;
  });
}

/** The blog as a feed (RSS), newest first, straight from the database. */
export async function feed(env, origin) {
  const r = await env.DB.prepare(
    `SELECT slug, title, excerpt, published_at FROM posts
      WHERE status = 'published' ORDER BY published_at DESC LIMIT 20`
  ).all();
  const items = (r.results || []).map((p) => {
    const url = `${origin}/blog/${p.slug}`;
    return `<item><title>${esc(p.title)}</title><link>${esc(url)}</link><guid>${esc(url)}</guid>` +
      `<pubDate>${new Date(p.published_at || Date.now()).toUTCString()}</pubDate>` +
      `<description>${esc(p.excerpt || p.title)}</description></item>`;
  });
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>` +
    `<title>Balance Home Organizing Blog</title><link>${origin}/blog</link>` +
    `<description>Home organizing tips from Balance Home Organizing.</description><language>en-us</language>\n` +
    `${items.join('\n')}\n</channel></rss>\n`;
  return new Response(xml, {
    status: 200,
    headers: { 'content-type': 'application/rss+xml; charset=utf-8', 'cache-control': 'public, max-age=600' },
  });
}

/** Open Graph + article schema so a pin created from this URL fills itself in. */
function postHead(post, origin) {
  const url = `${origin}/blog/${post.slug}`;
  const img = post.pin_image || post.thumb;
  const abs = img ? (img.startsWith('http') ? img : `${origin}/${img.replace(/^\.\.\//, '')}`) : null;
  const schema = {
    '@context': 'https://schema.org',
    '@type': 'BlogPosting',
    headline: post.title,
    description: post.excerpt || post.title,
    datePublished: post.published_at ? new Date(post.published_at).toISOString() : undefined,
    author: { '@type': 'Person', name: post.author },
    publisher: { '@type': 'Organization', name: 'Balance Home Organizing' },
    mainEntityOfPage: url,
    image: abs || undefined,
  };
  const crumbs = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: 'Home', item: `${origin}/` },
      { '@type': 'ListItem', position: 2, name: 'Blog', item: `${origin}/blog` },
      { '@type': 'ListItem', position: 3, name: post.title, item: url },
    ],
  };
  return [
    `<link rel="canonical" href="${esc(url)}" />`,
    `<meta property="og:type" content="article" />`,
    `<meta property="og:site_name" content="Balance Home Organizing" />`,
    `<meta property="og:title" content="${esc(post.title)}" />`,
    `<meta property="og:description" content="${esc(post.excerpt || post.title)}" />`,
    `<meta property="og:url" content="${esc(url)}" />`,
    abs ? `<meta property="og:image" content="${esc(abs)}" />` : '',
    `<meta name="twitter:card" content="summary_large_image" />`,
    `<script type="application/ld+json">${safeJson(schema)}</script>`,
    `<script type="application/ld+json">${safeJson(crumbs)}</script>`,
  ].filter(Boolean).join('\n');
}

/** Site-relative image path as seen from the site root ("media/x.jpg"), or an absolute URL. */
function imgSrc(path, prefix = '') {
  if (!path) return '';
  if (/^https?:\/\//i.test(path)) return path;
  return prefix + path.replace(/^(?:\.\.\/|\/)+/, '');
}

/**
 * The Amazon products Megan lists in the editor, shown at the end of the post.
 * The disclosure line is her own wording from the existing posts; Amazon
 * requires one wherever affiliate links appear.
 */
export function productsBlock(post) {
  let links = [];
  try { links = JSON.parse(post.amazon_links || '[]'); } catch { links = []; }
  links = (Array.isArray(links) ? links : []).filter((l) => l && /^https?:\/\//i.test(l.url || ''));
  if (!links.length) return '';
  const items = links
    .map((l) => `<li><a href="${esc(l.url)}" target="_blank" rel="noopener sponsored">${esc(l.label || 'View on Amazon')}</a></li>`)
    .join('\n');
  return `<h2>Products in this post</h2>
<ul>
${items}
</ul>`;
}

/**
 * Amazon requires a disclosure wherever affiliate links appear. Megan can put
 * Amazon links anywhere in a post now, so this adds the line (her own wording
 * from the existing posts) whenever a post links to Amazon and does not already
 * say so itself.
 */
export function disclosure(post) {
  const body = String(post.body_html || '');
  let listed = [];
  try { listed = JSON.parse(post.amazon_links || '[]'); } catch { listed = []; }
  const inBody = [...body.matchAll(/<a\s[^>]*href="([^"]+)"/gi)].some((m) => isAmazon(m[1].replace(/&amp;/g, '&')));
  const inList = (Array.isArray(listed) ? listed : []).some((l) => l && isAmazon(l.url || ''));
  if (!inBody && !inList) return '';
  if (/amazon associate|affiliate link|affiliate program|commission/i.test(body.replace(/<[^>]+>/g, ' '))) return '';
  return `<p class="post__disclosure"><em>Disclosure: I&#39;m a participant in the Amazon Associates Program.</em></p>`;
}

/**
 * The Blog page is a static file listing the posts that existed at build time.
 * This adds a card for every published post that is not already on it (or on
 * the static "older posts" page), newest first, so a post Megan publishes
 * shows up without a rebuild. Any failure returns the static page untouched.
 */
export async function withNewPosts(env, request, res) {
  const type = res.headers.get('content-type') || '';
  if (res.status !== 200 || !type.includes('text/html')) return res;
  const page = await res.text();
  const headers = new Headers(res.headers);
  headers.delete('etag');
  headers.delete('content-length');
  const plain = () => new Response(page, { status: 200, headers });
  try {
    const marker = '<div class="post-grid">';
    const at = page.indexOf(marker);
    if (at < 0) return plain();

    const olderRes = await env.ASSETS.fetch(new Request(new URL('/blog-older', request.url)));
    if (olderRes.status !== 200) return plain();
    const known = page + (await olderRes.text());

    const r = await env.DB.prepare(
      `SELECT slug, title, thumb FROM posts
        WHERE status = 'published' ORDER BY published_at DESC`
    ).all();
    const fresh = (r.results || []).filter((p) => !known.includes(`blog/${p.slug}.html"`));
    if (!fresh.length) return plain();

    const cards = fresh.map((p) => {
      const src = imgSrc(p.thumb);
      const pic = src
        ? `<img src="${esc(src)}" alt="${esc(p.title)}" loading="lazy" decoding="async" />`
        : '';
      return `<a href="blog/${esc(p.slug)}.html">
  <figure>${pic}</figure>
  <h2>${esc(p.title)}</h2>
</a>`;
    }).join('\n');

    headers.set('cache-control', 'public, max-age=60');
    const cut = at + marker.length;
    return new Response(page.slice(0, cut) + '\n' + cards + page.slice(cut), { status: 200, headers });
  } catch (err) {
    console.error('blog list fell back to static:', err && err.message);
    return plain();
  }
}

export async function renderPost(env, slug, origin) {
  const post = await env.DB.prepare(
    `SELECT * FROM posts WHERE slug = ? AND status = 'published'`
  ).bind(slug).first();
  if (!post) return null;
  return html(await postPage(env, post, origin));
}

/**
 * The editor's Preview: the real post page, built from what is in the editor
 * right now, saved or not. Only ever reached through /admin, behind sign-in.
 */
export async function renderPreview(env, post, origin) {
  let page = await postPage(env, post, origin, true);
  // The page's links are written relative to /blog/<slug>; preview is served
  // from /admin/preview, so point them back where they expect to be.
  page = page.replace(/<head>/i, `<head>\n<base href="${esc(origin)}/blog/${esc(post.slug || 'preview')}" />\n<meta name="robots" content="noindex" />`);
  page = page.replace(/<body([^>]*)>/i, `<body$1>
<div style="position:sticky;top:0;z-index:1000;background:#4a433a;color:#fff;font:500 14px/1.4 Montserrat,system-ui,sans-serif;padding:10px 16px;text-align:center">
Preview. Only you can see this page. Close this tab to go back to the editor.</div>`);
  return new Response(page, {
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
  });
}

async function postPage(env, post, origin, preview = false) {
  const slug = post.slug;

  const terms = await env.DB.prepare(
    `SELECT t.kind, t.name, t.slug FROM terms t
       JOIN post_terms pt ON pt.term_id = t.id
       JOIN posts p ON p.id = pt.post_id
      WHERE p.slug = ? ORDER BY t.kind, t.name`
  ).bind(slug).all();

  const neighbours = await env.DB.prepare(
    `SELECT slug, title, published_at FROM posts
      WHERE status = 'published' ORDER BY published_at DESC`
  ).all();
  const list = neighbours.results || [];
  const i = list.findIndex((p) => p.slug === slug);
  // a draft being previewed is not in the list yet: it will be the newest post
  const newer = i > 0 ? list[i - 1] : null;
  const older = i >= 0 ? (i < list.length - 1 ? list[i + 1] : null) : (preview && list[0]) || null;
  const when = post.published_at || Date.now();

  const termLinks = (terms.results || [])
    .map((t) => `<a href="${t.kind}/${esc(t.slug)}.html">${esc(t.name)}</a>`)
    .join('');

  const nav = [
    newer ? `<a href="${esc(newer.slug)}" rel="prev">&larr; ${esc(newer.title)}</a>` : '',
    older ? `<a href="${esc(older.slug)}" rel="next">${esc(older.title)} &rarr;</a>` : '',
  ].filter(Boolean).join('');

  const body = `<article class="post">
  <header class="post__header">
    <p class="post__meta"><time datetime="${isoDay(when)}">${fmtDate(when)}</time>
      ${post.author ? '&middot; ' + esc(post.author) : ''}</p>
    <h1>${esc(post.title)}</h1>
  </header>
  <div class="post__body">
${sizeImages(post.body_html)}
${productsBlock(post)}
${disclosure(post)}
  </div>
  ${termLinks ? `<p class="post__terms">${termLinks}</p>` : ''}
  <p class="post__back"><a href="../blog.html">&larr; All tips</a></p>
  ${nav ? `<nav class="post-nav" aria-label="More posts">${nav}</nav>` : ''}
</article>`;

  return shell('post', {
    title: fitTitle(post.title),
    description: (post.excerpt || post.title).slice(0, 180),
    headExtra: postHead(post, origin),
    body,
  });
}

/**
 * site/sitemap.xml is written by tools/build.py, so it only knows the posts
 * that existed at the last build. Add any post Megan has published since, so
 * Google hears about it without a rebuild. Any failure returns the static file.
 */
export async function withNewSitemapPosts(env, origin, res) {
  if (res.status !== 200) return res;
  const xml = await res.text();
  const headers = new Headers(res.headers);
  headers.delete('etag');
  headers.delete('content-length');
  headers.set('content-type', 'application/xml; charset=utf-8');
  const plain = () => new Response(xml, { status: 200, headers });
  try {
    if (!env.DB || !xml.includes('</urlset>')) return plain();
    const r = await env.DB.prepare(
      `SELECT slug, published_at FROM posts
        WHERE status = 'published' ORDER BY published_at DESC`
    ).all();
    const rows = (r.results || [])
      .filter((p) => /^[a-z0-9][a-z0-9-]*$/i.test(p.slug || ''))
      .filter((p) => !xml.includes(`/blog/${p.slug}</loc>`))
      .map((p) => {
        const mod = p.published_at ? `<lastmod>${isoDay(p.published_at)}</lastmod>` : '';
        return `  <url><loc>${origin}/blog/${p.slug}</loc>${mod}</url>`;
      });
    if (!rows.length) return plain();
    return new Response(xml.replace('</urlset>', `${rows.join('\n')}\n</urlset>`), { status: 200, headers });
  } catch (err) {
    console.error('sitemap fell back to static:', err.message);
    return plain();
  }
}
