/**
 * Balance Home Organizing — static site + form handler.
 *
 * Everything under site/ is served as static assets. Two POST endpoints accept
 * the Contact and Join Our Team forms and email them to the inbox below.
 *
 * Email goes out through Resend rather than Cloudflare Email Routing: routing
 * would require Cloudflare MX records on the domain, which would replace Google
 * Workspace and break megan@balancehomeorganizing.com. Resend touches no DNS.
 *
 * Required secret:  RESEND_API_KEY
 */

import { renderPost, withNewPosts, withNewSitemapPosts, feed } from './blog.js';
import { serveMedia } from './media.js';
import { adminUser, adminDenied, handleAdminApi } from './admin.js';
import { adminPage } from './admin-page.js';
import { markdownToHtml } from './markdown.js';

const INBOX = 'megan@balancehomeorganizing.com';
const FROM = 'Balance Home Organizing <onboarding@resend.dev>';

const FORMS = {
  '/api/contact': {
    subject: 'Website enquiry',
    required: ['first_name', 'last_name', 'email', 'message'],
    fields: ['first_name', 'last_name', 'email', 'phone', 'zip', 'past_organizer', 'message'],
  },
  '/api/join': {
    subject: 'Join our team enquiry',
    required: ['first_name', 'last_name', 'email', 'message'],
    fields: ['first_name', 'last_name', 'email', 'phone', 'message'],
  },
};

const LABELS = {
  first_name: 'First name', last_name: 'Last name', email: 'Email',
  phone: 'Phone', zip: 'Zip code', message: 'Message',
  past_organizer: 'Worked with an organizer before',
};

const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8' },
  });

const clean = (v, max = 4000) =>
  typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '';

function validate(spec, data) {
  // honeypot: a real person never fills a hidden field
  if (clean(data.website)) return 'spam';
  for (const key of spec.required) {
    if (!clean(data[key])) return `${LABELS[key] || key} is required.`;
  }
  const email = clean(data.email);
  if (!/^[^@\s]+@[^@\s.]+\.[^@\s]+$/.test(email)) return 'That email address does not look right.';
  if (clean(data.message).length < 2) return 'Message is required.';
  return null;
}

async function send(env, spec, data, request) {
  const lines = spec.fields
    .map((k) => (clean(data[k]) ? `${LABELS[k] || k}: ${clean(data[k])}` : null))
    .filter(Boolean);
  lines.push('', `Sent from ${new URL(request.url).hostname}`, new Date().toUTCString());

  const name = `${clean(data.first_name)} ${clean(data.last_name)}`.trim();
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: {
      authorization: `Bearer ${env.RESEND_API_KEY}`,
      'content-type': 'application/json',
    },
    body: JSON.stringify({
      from: FROM,
      to: [INBOX],
      reply_to: clean(data.email),
      subject: `${spec.subject}${name ? ` — ${name}` : ''}`,
      text: lines.join('\n'),
    }),
  });

  if (!res.ok) {
    throw new Error(`resend ${res.status}: ${(await res.text()).slice(0, 300)}`);
  }
}

const CANONICAL_HOST = 'balancehomeorganizing.com';

export default {
  async fetch(request, env, ctx) {
    let res;
    try {
      res = await handle(request, env, ctx);
    } catch (err) {
      console.error('unhandled error, serving static:', err && err.message);
      res = await env.ASSETS.fetch(request);
    }
    try {
      return finish(res, new URL(request.url));
    } catch {
      return res;
    }
  },
};

/**
 * Headers every response should carry: let browsers keep photos and styles so
 * repeat visits are fast, and the standard safety headers browsers and
 * site-checkers look for.
 */
function finish(res, url) {
  const h = new Headers(res.headers);
  const p = url.pathname;
  if (res.status === 200 || res.status === 304) {
    if (/^\/assets\/img\//.test(p) || p === '/favicon.ico' || p === '/apple-touch-icon.png') {
      h.set('cache-control', 'public, max-age=2592000');
    } else if (/^\/assets\/(?:css|js|icons)\//.test(p)) {
      h.set('cache-control', 'public, max-age=3600, stale-while-revalidate=86400');
    }
  }
  h.set('x-content-type-options', 'nosniff');
  h.set('referrer-policy', 'strict-origin-when-cross-origin');
  h.set('strict-transport-security', 'max-age=31536000');
  h.set('x-frame-options', 'SAMEORIGIN');
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}

// Addresses people guess, old Squarespace-style names and short service names,
// each sent for good (301) to the page that answers them. Keys are lower case.
const ALIASES = {
  '/home': '/', '/index': '/',
  '/contact-us': '/contact', '/contactus': '/contact',
  '/our-process': '/process', '/how-it-works': '/process',
  '/favorite-products': '/products', '/shop': '/products', '/store': '/products',
  '/about-us': '/about', '/team': '/about', '/our-team': '/about',
  '/join': '/join-our-team', '/careers': '/join-our-team', '/jobs': '/join-our-team',
  '/book': '/consultation', '/booking': '/consultation', '/schedule': '/consultation',
  '/virtual-consultation': '/consultation', '/free-consultation': '/consultation',
  '/service-area': '/service-areas', '/areas': '/service-areas', '/locations': '/service-areas',
  '/home-organizer': '/service-areas',
  '/feed': '/blog/rss.xml', '/rss': '/blog/rss.xml', '/rss.xml': '/blog/rss.xml', '/blog/feed': '/blog/rss.xml',
  '/services/kitchen': '/services/kitchen-organization', '/services/pantry': '/services/kitchen-organization',
  '/services/closet': '/services/closet-organization', '/services/garage': '/services/garage-organization',
  '/services/playroom': '/services/playroom-organizing', '/services/nursery': '/services/nursery-organization',
  '/services/home-office': '/services/home-office-organization', '/services/office': '/services/home-office-organization',
  '/services/moving': '/services/moving-organization', '/services/bedroom': '/services/bedroom-bathroom-organizing',
  '/services/bathroom': '/services/bedroom-bathroom-organizing',
};

const termSlug = (t) => t.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'untagged';

/**
 * One clean address per page. Returns the address to send the visitor to, or
 * null when the one they asked for is already right. Squarespace answered to
 * capital letters, a trailing slash and "?category=" links; without this each
 * of those was a "page not found" after the move.
 */
function tidy(url) {
  const p = url.pathname;
  if (/^\/(?:api|media|assets|admin|tips)(?:\/|$)/i.test(p)) {
    // /tips is handled below; the rest are not pages. Old blog links with a
    // "?category=" or "?format=rss" still need translating, wherever they point.
    if (!/^\/tips\/?$/i.test(p)) return null;
  }
  if (/^\/(?:blog|tips)\/?$/i.test(p) && url.search) {
    const q = new URLSearchParams(url.search);
    if ((q.get('format') || '').toLowerCase() === 'rss') return `${url.origin}/blog/rss.xml`;
    if (q.get('category')) return `${url.origin}/blog/category/${termSlug(q.get('category'))}`;
    if (q.get('tag')) return `${url.origin}/blog/tag/${termSlug(q.get('tag'))}`;
  }
  if (/^\/tips/i.test(p)) return null;

  let to = p;
  const term = to.match(/^\/blog\/(category|tag)\/([^/]+?)(?:\.html)?\/?$/i);
  if (term) {
    let name = term[2];
    try { name = decodeURIComponent(name); } catch { /* keep as typed */ }
    to = `/blog/${term[1].toLowerCase()}/${termSlug(name)}`;
  } else {
    to = to.toLowerCase().replace(/\/index\.html$/, '/').replace(/\.html$/, '');
    if (to.length > 1) to = to.replace(/\/+$/, '');
    if (ALIASES[to]) to = ALIASES[to];
    const post = to.match(/^\/blog\/([a-z0-9-]+)$/);
    if (post && RENAMED[post[1]]) to = `/blog/${RENAMED[post[1]]}`;
  }
  return to === p ? null : `${url.origin}${to}${url.search}`;
}

// Old post address -> new one. Keys are lower case, without ".html".
const RENAMED = {
  urvjtlne3fc8wgec1fa1pk92dh07w1: 'the-importance-of-teaching-organization-skills-to-children',
};

async function handle(request, env, ctx) {
  {
    const url = new URL(request.url);

    // http -> https, permanently, so there is one secure address for Google
    // and for visitors. (Local previews on localhost are left alone.)
    if (url.protocol === 'http:' && url.hostname.endsWith(CANONICAL_HOST)) {
      url.protocol = 'https:';
      url.hostname = CANONICAL_HOST;
      return Response.redirect(url.toString(), 301);
    }

    // www -> apex, permanently. Keeps one canonical URL for SEO and means old
    // links and business cards that use www still land in the right place.
    if (url.hostname === `www.${CANONICAL_HOST}`) {
      url.hostname = CANONICAL_HOST;
      return Response.redirect(url.toString(), 301);
    }

    // Google Search Console proof of ownership. Google checks this address from
    // time to time, so it must keep answering exactly like this. Do not remove.
    if (url.pathname === '/google546e8d26b1fb1ede.html') {
      return new Response('google-site-verification: google546e8d26b1fb1ede.html', {
        headers: { 'content-type': 'text/html; charset=utf-8' },
      });
    }

    if (request.method === 'GET' || request.method === 'HEAD') {
      const better = tidy(url);
      if (better) return Response.redirect(better, 301);
    }

    // The blog as a feed. Live from the database; the built copy is the fallback.
    if (url.pathname === '/blog/rss.xml' && env.DB && request.method === 'GET') {
      try {
        return await feed(env, url.origin);
      } catch (err) {
        console.error('feed fell back to static:', err.message);
      }
    }

    // The old Squarespace site kept the blog under /tips. Search results, pins
    // and other sites still link there, so send each old address to its new
    // home for good (301) instead of "page not found".
    const tips = url.pathname.match(/^\/tips(?:\/(.*))?$/i);
    if (tips) {
      const rest = (tips[1] || '').replace(/\/+$/, '').replace(/\.html$/i, '');
      const moved = RENAMED[rest.toLowerCase()] || rest.toLowerCase();
      url.pathname = moved ? `/blog/${moved}` : '/blog';
      return Response.redirect(url.toString(), 301);
    }
    // Posts whose address changed on this site.
    const renamed = url.pathname.match(/^\/blog\/([a-z0-9-]+)(?:\.html)?$/i);
    if (renamed && RENAMED[renamed[1].toLowerCase()]) {
      url.pathname = `/blog/${RENAMED[renamed[1].toLowerCase()]}`;
      return Response.redirect(url.toString(), 301);
    }

    // The sitemap is built with the static pages; add posts published since.
    if (url.pathname === '/sitemap.xml' && request.method === 'GET') {
      return withNewSitemapPosts(env, url.origin, await env.ASSETS.fetch(request));
    }

    // Posts come from D1 so Megan can publish without a rebuild. Anything not
    // in the database falls through to the static files, so the site keeps
    // working before and during the migration.
    const post = url.pathname.match(/^\/blog\/([a-z0-9][a-z0-9-]*)(?:\.html)?$/i);
    if (post && env.DB && request.method === 'GET') {
      try {
        const rendered = await renderPost(env, post[1], url.origin);
        if (rendered) return rendered;
      } catch (err) {
        // Database not migrated yet, or a transient failure. Never surface this
        // to a visitor — the static copy of every post is still deployed.
        console.error('blog render fell back to static:', post[1], err.message);
      }
    }

    // The Blog page is static; add any post published since the last build.
    if (/^\/blog(?:\.html|\/)?$/i.test(url.pathname) && env.DB && request.method === 'GET') {
      // Ask for the page unconditionally: a "304 Not Modified" for the static
      // file would leave a returning visitor on a copy without the new post.
      const headers = new Headers(request.headers);
      headers.delete('if-none-match');
      headers.delete('if-modified-since');
      const fresh = new Request(request.url, { method: 'GET', headers });
      return withNewPosts(env, fresh, await env.ASSETS.fetch(fresh));
    }

    // Photos Megan uploads from the editor.
    const media = url.pathname.match(/^\/media\/([a-z0-9]{8,40})\.(?:jpg|png|webp|gif)$/);
    if (media && env.DB && request.method === 'GET') {
      return serveMedia(env, media[1]);
    }

    // --- admin -------------------------------------------------------------
    if (url.pathname === '/admin' || url.pathname === '/admin/') {
      const user = adminUser(request);
      if (!user) return adminDenied();
      return new Response(adminPage(user), {
        headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
      });
    }

    if (url.pathname === '/api/admin/preview' && request.method === 'POST') {
      if (!adminUser(request)) return json({ error: 'Not authorised.' }, 403);
      const { body_md = '' } = await request.json().catch(() => ({}));
      return json({ html: markdownToHtml(body_md) });
    }

    if (url.pathname.startsWith('/api/admin/')) {
      return handleAdminApi(request, env, url);
    }

    const spec = FORMS[url.pathname];

    if (spec) {
      if (request.method !== 'POST') return json({ error: 'Method not allowed.' }, 405);

      let data;
      try {
        data = await request.json();
      } catch {
        return json({ error: 'Could not read that submission.' }, 400);
      }

      const problem = validate(spec, data);
      // a honeypot hit gets a success response so bots do not learn anything
      if (problem === 'spam') return json({ ok: true });
      if (problem) return json({ error: problem }, 400);

      if (!env.RESEND_API_KEY) {
        console.error('RESEND_API_KEY is not set');
        return json({ error: 'Email is not configured yet.' }, 503);
      }

      try {
        await send(env, spec, data, request);
        return json({ ok: true });
      } catch (err) {
        console.error('send failed', err.message);
        return json({ error: 'That did not send.' }, 502);
      }
    }

    return env.ASSETS.fetch(request);
  }
}
