"""Build the Balance Home Organizing site into site/*.html.

Shared chrome (head/nav/footer) lives here; repeating content (blog posts,
services, products, team, process steps) is rendered from content/*.json so the
35+ posts stay data, not hand-written markup.
"""
import datetime, html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
SITE = os.path.join(ROOT, "site")

def load(name):
    with open(os.path.join(CONTENT, name), encoding="utf-8") as f:
        return json.load(f)

SERVICES     = load("services.json")
PRODUCTS     = load("products.json")
TEAM         = load("team.json")
STEPS        = load("process.json")
STEPS_HOME   = load("process_home.json")
IMAGES       = load("images.json")
BLOG         = load("posts.json")          # all 37 posts, newest first
SERVICE_PAGES= load("services_detail.json")
CONSULT      = load("consultation.json")
CITIES       = load("cities.json")["cities"]          # one page per city served
SERVICE_EXTRA= load("services_extra.json")["services"]
PER_PAGE     = 20

ORIGIN = "https://balancehomeorganizing.com"
SERVICE_AREA = "San Diego County and Orange County"
# Megan's online calendar. None = the consultation page shows the email button.
# Paste the link here (in quotes) when she has one; nothing else needs to change.
BOOKING_URL = None

def e(s):
    return html.escape(s or "", quote=True)

_DIMS = {}

def dims(path):
    """Pixel size of a site image, so the browser can hold its space before it
    loads (stops the page jumping around, which Google measures)."""
    rel = re.sub(r"^(?:\.\./|/)+", "", path)
    if rel not in _DIMS:
        try:
            from PIL import Image
            with Image.open(os.path.join(SITE, rel)) as im:
                _DIMS[rel] = im.size
        except Exception:
            _DIMS[rel] = None
    return _DIMS[rel]

def img(path, alt, eager=False, **attrs):
    if not path:
        return ""
    extra = "".join(f' {k.replace("_", "-")}="{e(str(v))}"' for k, v in attrs.items())
    d = dims(path)
    size = f' width="{d[0]}" height="{d[1]}"' if d and "width" not in attrs else ""
    load = ' fetchpriority="high" decoding="async"' if eager else ' loading="lazy" decoding="async"'
    return f'<img src="{e(path)}" alt="{e(alt)}"{size}{load}{extra} />'

def size_body_images(markup, prefix="../"):
    """Add width and height to photos inside a blog post body."""
    def fix(m):
        tag = m.group(0)
        if " width=" in tag:
            return tag
        src = re.search(r'src="([^"]+)"', tag)
        d = dims(src.group(1)) if src else None
        return tag.replace("<img ", f'<img width="{d[0]}" height="{d[1]}" ', 1) if d else tag
    return re.sub(r"<img\b[^>]*>", fix, markup)

def asset_v(rel):
    """Short fingerprint of a style or script file. It goes on the end of the
    file's address so browsers fetch the new copy the moment the file changes,
    instead of showing a saved old one."""
    import hashlib
    return hashlib.md5(open(os.path.join(SITE, "assets", rel), "rb").read()).hexdigest()[:8]

def ld(data):
    """Structured data as text that is safe inside a <script> tag."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")

def fit_title(title):
    """Google cuts titles at about 60 characters. A long page name is kept
    whole and the business name dropped, rather than the other way round."""
    if len(title) <= 62:
        return title
    return re.split(r" (?:—|\|) Balance Home Organizing$", title)[0]

SECTION_NAMES = {"blog": ("Blog", "blog.html"), "services": ("Services", "services.html"),
                 "home-organizer": ("Service Areas", "service-areas.html")}

def breadcrumbs(filename, title):
    """Home > section > page, as data Google can show under the result."""
    if filename in ("index.html", "404.html"):
        return ""
    trail = [("Home", ORIGIN + "/")]
    top = filename.split("/")[0] if "/" in filename else None
    if top in SECTION_NAMES:
        trail.append((SECTION_NAMES[top][0], clean_url(SECTION_NAMES[top][1])))
    name = re.split(r" (?:—|\|) Balance Home Organizing$", title)[0]
    trail.append((name, clean_url(filename)))
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                for i, (n, u) in enumerate(trail)]}
    return f'<script type="application/ld+json">{ld(data)}</script>\n'

# --- site chrome ------------------------------------------------------------

# The live site's nav omits Home — the logo carries it.
NAV_LINKS = [
    ("services.html",    "Services"),
    ("process.html",     "Process"),
    ("about.html",       "About"),
    ("blog.html",        "Blog"),
    ("products.html",    "Favorite Products"),
]

CONTACT = {
    "email": "megan@balancehomeorganizing.com",
    "phone_display": "760.571.9292",
    "phone_href": "tel:7605719292",
}

SOCIAL = [
    ("https://www.instagram.com/balancehomeorganizing/", "Instagram", "assets/icons/instagram.svg"),
    ("https://www.yelp.com/biz/balance-home-organizing-san-marcos", "Yelp", "assets/icons/yelp.svg"),
    ("https://g.page/balance-home-organizing?share", "Google Maps", "assets/icons/google.svg"),
]

def nav(current, overlay=False, prefix=""):
    cls = "nav nav--overlay" if overlay else "nav"
    out = [f'<nav class="{cls}" aria-label="Main">']
    out.append(f'<a href="{prefix}index.html" class="nav-brand" aria-label="Balance Home Organizing — home">'
               f'{img(prefix + IMAGES["logo"], "Balance Home Organizing")}</a>')
    out.append('<div class="nav-links">')
    for href, label in NAV_LINKS:
        cur = ' aria-current="page"' if href == current else ""
        out.append(f'<a href="{prefix}{href}"{cur}>{label}</a>')
    out.append("</div>")
    cur = ' aria-current="page"' if current == "consultation.html" else ""
    out.append(f'<a href="{prefix}consultation.html" class="btn btn-primary"{cur}>Book Consultation</a>')
    out.append("</nav>")
    return "\n".join(out)

def footer(prefix=""):
    links = "".join(
        f'<a href="{prefix}{h}">{l}</a>' for h, l in [
            ("index.html", "Home"), ("services.html", "Services"),
            ("process.html", "Our Process"), ("products.html", "Products"),
            ("service-areas.html", "Service Areas"),
            ("contact.html", "Contact Us"), ("join-our-team.html", "Join our Team"),
        ])
    social = "".join(
        f'<a href="{h}" target="_blank" rel="noopener" aria-label="{l}">'
        f'<img src="{prefix}{i}" alt="" width="20" height="20" /></a>'
        for h, l, i in SOCIAL)
    return f"""<footer class="site-footer">
  <div class="site-footer__inner">
    <div style="max-width:320px">
      <div class="brand">Balance Home Organizing</div>
      <p>Professional Organizers in San Marcos, CA<br />Serving {SERVICE_AREA}</p>
    </div>
    <div>
      <p>Location: San Marcos, CA<br />
         Phone: <a href="{CONTACT['phone_href']}">{CONTACT['phone_display']}</a><br />
         Email: <a href="mailto:{CONTACT['email']}">{CONTACT['email']}</a></p>
    </div>
    <nav class="footer-links" aria-label="Footer">{links}</nav>
    <div class="footer-social">{social}</div>
  </div>
</footer>"""

def clean_url(filename):
    """The address visitors and Google actually see: no .html, no index."""
    path = re.sub(r"(?:^|(?<=/))index\.html$", "", filename)
    path = re.sub(r"\.html$", "", path)
    return f"{ORIGIN}/{path}"

SITEMAP = []   # (address, last-changed date) for every page Google should index

HEAD_COMMON = """<link rel="icon" href="/favicon.ico" sizes="any" />
<link rel="apple-touch-icon" href="/apple-touch-icon.png" />
<meta name="theme-color" content="#ffffff" />
<link rel="alternate" type="application/rss+xml" title="Balance Home Organizing Blog" href="/blog/rss.xml" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Montserrat:ital,wght@0,400;0,500;0,600;0,700;1,400&display=swap" />"""

def page(filename, title, description, body, current, warm=False, overlay_nav=False, prefix="",
         index=True, head_extra="", lastmod=None, image=None):
    body_cls = ' class="theme-warm"' if warm else ""
    title = fit_title(title)
    if index:
        url = clean_url(filename)
        SITEMAP.append((url, lastmod))
        seo = (f'<link rel="canonical" href="{url}" />\n'
               f'<meta property="og:type" content="website" />\n'
               f'<meta property="og:site_name" content="Balance Home Organizing" />\n'
               f'<meta property="og:title" content="{e(title)}" />\n'
               f'<meta property="og:description" content="{e(description)}" />\n'
               f'<meta property="og:url" content="{url}" />\n'
               f'<meta property="og:image" content="{ORIGIN}/{image or IMAGES["home-hero"]}" />\n'
               f'<meta name="twitter:card" content="summary_large_image" />\n'
               + breadcrumbs(filename, title))
    else:
        seo = '<meta name="robots" content="noindex" />\n'
    seo += head_extra
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{e(title)}</title>
<meta name="description" content="{e(description)}" />
{seo}{HEAD_COMMON}
<link rel="stylesheet" href="{prefix}assets/css/styles.css?v={asset_v("css/styles.css")}" />
</head>
<body{body_cls}>
<a class="skip-link" href="#main">Skip to content</a>
{nav(current, overlay_nav, prefix) if not overlay_nav else ""}
<main id="main">
{body}
</main>
{footer(prefix)}
<script src="{prefix}assets/js/forms.js?v={asset_v("js/forms.js")}" defer></script>
</body>
</html>
"""
    dest = os.path.join(SITE, filename)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(doc)
    return filename

# --- shared sections --------------------------------------------------------

def cta_band(prefix=""):
    return f"""<section class="cta-band">
  <figure>{img(prefix + IMAGES['cta-jars'], '', style='object-position:center')}</figure>
  <div class="cta-band__inner">
    <h2>Let&rsquo;s Get Organized!</h2>
    <p>Book a free, virtual 30 minute consultation to discuss your needs and goals!</p>
    <a href="{prefix}consultation.html" class="btn btn-primary">Get Started</a>
  </div>
</section>"""

def step_rows(steps):
    out = []
    for s in steps:
        cta = ""
        if s.get("cta"):
            href = {"./Services.dc.html": "services.html",
                    "./Contact.dc.html": "consultation.html",
                    "./About.dc.html": "about.html"}.get(s["cta_href"], "consultation.html")
            cta = f'<a href="{href}" class="btn btn-primary">{e(s["cta"])}</a>'
        out.append(f"""<div class="panel-row">
  <figure>{img(s['local_image'], s['alt'])}</figure>
  <div class="panel">
    <h3>{e(s['title'])}</h3>
    <p>{e(s['body'])}</p>
    {cta}
  </div>
</div>""")
    return "\n".join(out)

def post_date(p):
    return datetime.datetime.utcfromtimestamp(p["published_ms"] / 1000)

def post_url(p, prefix=""):
    return f'{prefix}blog/{p["slug"]}.html'

def blog_grid(posts, prefix=""):
    cards = []
    for p in posts:
        thumb = p.get("local_thumb")
        figure = (f'<figure>{img(prefix + thumb, p["title"])}</figure>' if thumb
                  else '<figure aria-hidden="true"></figure>')
        cards.append(f"""<a href="{post_url(p, prefix)}">
  {figure}
  <h2>{e(p['title'])}</h2>
</a>""")
    return f'<div class="post-grid">\n{chr(10).join(cards)}\n</div>'

def term_slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") or "untagged"

def collect_terms():
    tags, cats = {}, {}
    for p in BLOG:
        for t in p.get("tags") or []:
            tags.setdefault(t, []).append(p)
        for c in p.get("categories") or []:
            cats.setdefault(c, []).append(p)
    return tags, cats

TAGS, CATEGORIES = collect_terms()

def terms_block(p):
    links = []
    for kind, key in (("category", "categories"), ("tag", "tags")):
        for t in p.get(key) or []:
            links.append(f'<a href="{kind}/{term_slug(t)}.html">{e(t)}</a>')
    return f'<p class="post__terms">{"".join(links)}</p>' if links else ""

def build_archives():
    n = 0
    for kind, terms in (("tag", TAGS), ("category", CATEGORIES)):
        for term, items in sorted(terms.items()):
            body = f"""<div class="wrap">
  <hr class="hr" />
  <section class="section--tight">
    <p class="archive__kicker">{kind.capitalize()}</p>
    <h1 class="archive__title">{e(term)}</h1>
    <p class="archive__count">{len(items)} post{'s' if len(items) != 1 else ''}</p>
    {blog_grid(items, prefix='../../')}
    <div class="pager"><a href="../../blog.html" class="btn btn-ghost">&larr; All tips</a></div>
  </section>
</div>"""
            page(f"blog/{kind}/{term_slug(term)}.html",
                 f"{term} — Balance Home Organizing",
                 f"Organizing tips tagged {term} from Balance Home Organizing.",
                 body, "blog.html", warm=True, prefix="../../", index=False)
            n += 1
    return n

def build_post(p, newer, older):
    d = post_date(p)
    nav_links = []
    if newer:
        nav_links.append(f'<a href="{newer["slug"]}.html" rel="prev">&larr; {e(newer["title"])}</a>')
    if older:
        nav_links.append(f'<a href="{older["slug"]}.html" rel="next">{e(older["title"])} &rarr;</a>')
    adjacent = ('<nav class="post-nav" aria-label="More posts">' + "".join(nav_links) + "</nav>") if nav_links else ""
    body = f"""<article class="post">
  <header class="post__header">
    <p class="post__meta"><time datetime="{d.strftime('%Y-%m-%d')}">{d.strftime('%B %-d, %Y')}</time>
      {'&middot; ' + e(p['author']) if p.get('author') else ''}</p>
    <h1>{e(p['title'])}</h1>
  </header>
  <div class="post__body">
{size_body_images(p['body_clean'].replace('%ROOT%', '../'))}
  </div>
  {terms_block(p)}
  <p class="post__back"><a href="../blog.html">&larr; All tips</a></p>
  {adjacent}
</article>

{cta_band(prefix='../')}"""
    return page(f"blog/{p['slug']}.html",
                f"{p['title']} — Balance Home Organizing",
                p.get("excerpt") or p["title"],
                body, "blog.html", prefix="../", lastmod=d.strftime("%Y-%m-%d"),
                image=p.get("local_thumb"))

# --- pages ------------------------------------------------------------------

HOME_FAQ = [
    ("What does a professional home organizer do?",
     "We sort, purge and organize the spaces in your home, then set up systems that fit your day-to-day life: "
     "kitchens and pantries, closets, garages, playrooms, nurseries, home offices, bedrooms and bathrooms. "
     "We also pack before a move and unpack after one."),
    ("Which areas do you serve?",
     f"{SERVICE_AREA}, plus Temecula. We are based in San Marcos."),
    ("How do I get started?",
     "Book a free virtual consultation. It takes about 30 minutes. We talk through your space and your goals, "
     "then put together a plan."),
]

def build_home():
    home_services = "".join(
        f'<li><a href="services/{d["slug"]}.html">{e(SERVICE_EXTRA.get(d["slug"], {}).get("h1") or d["title"])}</a></li>'
        for d in SERVICE_PAGES)
    featured = ["san-marcos", "carlsbad", "encinitas", "oceanside", "escondido", "san-diego", "la-jolla",
                "del-mar", "rancho-santa-fe", "san-clemente", "dana-point", "laguna-niguel", "mission-viejo"]
    by_slug = {c["slug"]: c for c in CITIES}
    home_cities = "".join(f'<a href="{city_file(by_slug[x])}">{e(by_slug[x]["name"])}</a>' for x in featured if x in by_slug)
    home_faq_html = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in HOME_FAQ)
    faq_schema = {"@context": "https://schema.org", "@type": "FAQPage",
                  "mainEntity": [{"@type": "Question", "name": q,
                                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in HOME_FAQ]}
    body = f"""<section class="hero" style="position:relative;width:100%;min-height:760px;overflow:hidden">
  <div style="position:absolute;inset:0">{img(IMAGES['home-hero'], 'Organized home interior', eager=True)}</div>
  <div style="position:absolute;inset:0;background:rgba(255,255,255,0.72)"></div>
  {nav('index.html', overlay=True)}
  <div style="position:relative;max-width:900px;margin:0 auto;padding:clamp(60px,10vh,120px) var(--edge) 0;text-align:center">
    <h1 style="font-size:clamp(34px,4.6vw,58px);line-height:1.18">Is your home clutter causing you stress?</h1>
    <p style="font-size:17px;max-width:56ch;margin:var(--space-4) auto 0;color:color-mix(in srgb, var(--color-text) 82%, transparent)">We are a team of professional organizers, located in San Diego County, dedicated to bringing balance and simplicity to your home through organized living.</p>
    <div style="display:flex;gap:var(--space-3);flex-wrap:wrap;justify-content:center;margin-top:var(--space-6)">
      <a href="services.html" class="btn btn-primary">See Services</a>
    </div>
  </div>
</section>

<div class="wrap">
  <hr class="hr" />

  <section class="panel-row" style="margin-block:var(--space-2)">
    <figure>{img(IMAGES['home-help'], 'Organized living room')}</figure>
    <div class="panel panel--wide">
      <h2>We are here to help&hellip;</h2>
      <p>We understand the struggle and commitment it takes to become organized, that&rsquo;s why we&rsquo;re here to help. We want the process of getting organized to be a meaningful and stress-free experience.</p>
    </div>
  </section>

  <hr class="hr" />

  <section class="section">
    <h2 class="section__title">Our Process</h2>
    {step_rows(STEPS_HOME)}
  </section>

  <hr class="hr" />

  <section class="section home-more">
    <h2 class="section__title">Home Organizing Services</h2>
    <p class="home-more__lead">{e(APPROACH)}</p>
    <ul class="service__list service__list--links">{home_services}</ul>

    <h2 class="section__title">Where We Organize</h2>
    <p class="home-more__lead">We organize homes across {SERVICE_AREA}. <a href="service-areas.html">See every city we serve</a>.</p>
    <p class="city__nearby">{home_cities}</p>

    <h2 class="section__title">Common Questions</h2>
    <div class="city__faq">{home_faq_html}</div>
  </section>
</div>

{cta_band()}"""
    schema = {
        "@context": "https://schema.org",
        "@type": "ProfessionalService",
        "name": "Balance Home Organizing",
        "url": ORIGIN + "/",
        "image": f"{ORIGIN}/{IMAGES['home-hero']}",
        "logo": f"{ORIGIN}/{IMAGES['logo']}",
        "telephone": "+1-760-571-9292",
        "email": CONTACT["email"],
        "founder": {"@type": "Person", "name": "Megan Mossuto"},
        "address": {"@type": "PostalAddress", "addressLocality": "San Marcos",
                    "addressRegion": "CA", "addressCountry": "US"},
        "areaServed": [{"@type": "AdministrativeArea", "name": "San Diego County, CA"},
                       {"@type": "AdministrativeArea", "name": "Orange County, CA"}],
        "sameAs": [h for h, _, _ in SOCIAL],
    }
    head = (f'<script type="application/ld+json">{ld(schema)}</script>\n'
            f'<script type="application/ld+json">{ld(faq_schema)}</script>\n'
            f'<link rel="preload" as="image" href="{IMAGES["home-hero"]}" fetchpriority="high" />\n')
    return page("index.html", "Balance Home Organizing | San Diego & Orange County Organizers",
                f"Professional home organizers in San Marcos, CA, serving {SERVICE_AREA}. "
                "Book a free virtual consultation today.",
                body, "index.html", overlay_nav=True, head_extra=head)

def build_services():
    detail = {d["slug"]: d for d in SERVICE_PAGES}
    service_links = "".join(
        f'<li><a href="services/{d["slug"]}.html">{e(SERVICE_EXTRA.get(d["slug"], {}).get("h1") or d["title"])}</a></li>'
        for d in SERVICE_PAGES)
    tiles = []
    for s in SERVICES:
        slug = s["href"].rstrip("/").split("/")[-1]
        href = f"services/{slug}.html" if slug in detail else s["href"]
        ext = "" if slug in detail else ' target="_blank" rel="noopener"'
        tiles.append(f"""<a href="{e(href)}"{ext} class="center">
  <figure>{img(s['local_image'], s['alt'])}</figure>
  <span class="tile-label">{e(s['title'])}</span>
</a>""")
    body = f"""<div class="wrap">
  <section class="section">
    <h1 class="visually-hidden">Home Organizing Services</h1>
    <div class="circle-grid">
{chr(10).join(tiles)}
    </div>
  </section>
  <article class="service" style="padding-top:0">
    <h2 class="service__sub">Home organizing services for every room</h2>
    <p class="service__body">{e(APPROACH)}</p>
    <ul class="service__list service__list--links">{service_links}</ul>
    {HOW_IT_WORKS}
    <p class="service__where">We organize homes across {SERVICE_AREA}. <a href="service-areas.html">See every city we serve</a>.</p>
  </article>
</div>

{cta_band()}"""
    return page("services.html", "Services — Balance Home Organizing",
                "Kitchen, pantry, playroom, closet, moving, home office, garage, nursery and "
                f"bedroom organizing services across {SERVICE_AREA}.",
                body, "services.html")

def build_process():
    body = f"""<div class="wrap">
  <div style="position:relative;margin-inline:calc(-1 * var(--edge));width:calc(100% + 2 * var(--edge));aspect-ratio:16/7;overflow:hidden">
    {img(IMAGES['process-hero'], 'Organized shelving', style='position:absolute;inset:0')}
    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding-bottom:18%">
      <h1 style="font-size:clamp(30px,3.6vw,40px);line-height:1.1;color:var(--color-text)">Our Process</h1>
    </div>
  </div>

  <section style="padding-block:clamp(64px,15vw,220px) var(--space-7);max-width:900px;margin:0 auto;text-align:center">
    <h2 style="font-size:clamp(26px,2.8vw,32px)">Why Hire Professional Organizers?</h2>
    <p class="muted" style="font-size:16.5px;margin-top:var(--space-4)">Whether you were born with the organizing gene or not; getting organized can be time consuming and overwhelming. A professional organizer is an unbiased and non judgmental person to assess your organizing goals and challenges. Once these are identified, our team will commit to helping you reach your unique goals to create balance in your day-to-day life.</p>
    <p style="font-size:22px;font-style:italic;color:color-mix(in srgb, var(--color-text) 55%, transparent);margin-top:var(--space-7)">The hardest part is getting started&hellip;</p>
  </section>

  <hr class="hr" />

  <section class="section--tight">
    {step_rows(STEPS)}
  </section>

  <hr class="hr" />

  <section class="section home-more">
    <h2 class="section__title">Common Questions</h2>
    <div class="city__faq">{"".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in HOME_FAQ)}</div>
    <p class="home-more__lead" style="margin-top:var(--space-6)"><a href="services.html">See our services</a> or <a href="service-areas.html">find your city</a>.</p>
  </section>
</div>

{cta_band()}"""
    return page("process.html", "Our Process — Balance Home Organizing",
                "Four steps: choose a space, schedule a free virtual consultation, make a plan, "
                "and our team organizes.",
                body, "process.html")

def build_about():
    members = []
    for m in TEAM:
        members.append(f"""<div class="center">
  <figure>{img(m['local_image'], m['alt'])}</figure>
  <h3>{e(m['name'])}</h3>
  <p class="role">{e(m['role'])}</p>
</div>""")
    body = f"""<div class="wrap">
  <section class="section">
    <h2 class="section__title">About the Team</h2>
    <div class="circle-grid team-grid">
{chr(10).join(members)}
    </div>
  </section>

  <hr class="hr" />

  <section class="section split">
    <figure style="margin:0;width:100%;aspect-ratio:4/5;overflow:hidden">
      {img(IMAGES['about-founder'], 'Megan Mossuto, founder', style='object-fit:contain')}
    </figure>
    <div class="prose">
      <h1 style="font-size:clamp(30px,3.6vw,40px);line-height:1.12;margin-bottom:var(--space-4)">About Balance Home</h1>
      <p>Megan Mossuto is the Owner &amp; Organizer of Balance Home Organizing, a professional home organization company. After many years of the 9-to-5 career in sales, Megan decided to pursue her true passion of connecting and helping others through home organization. Now, Megan and her team are helping clients throughout {SERVICE_AREA}.</p>
      <p>Organizing a client&rsquo;s home is so much more than just beautifying the space and making it look &lsquo;Pinterest&rsquo; worthy. It&rsquo;s about creating an environment that gives people permission to let go of the things they don&rsquo;t enjoy anymore. No matter the season of life you&rsquo;re in, we want to help you be your most productive self. We pride ourselves in understanding our clients&rsquo; unique needs and creating systems that work for their day-to-day life.</p>
      <p>We truly feel honored that our team is a trusted, reliable and professional home organization company throughout {SERVICE_AREA}.</p>
      <p>Let us help you achieve your organizing goals.</p>
    </div>
  </section>

  <hr class="hr" />

  <section class="section home-more">
    <h2 class="section__title">What We Organize</h2>
    <ul class="service__list service__list--links">{"".join(f'<li><a href="services/{d["slug"]}.html">{e(SERVICE_EXTRA.get(d["slug"], {}).get("h1") or d["title"])}</a></li>' for d in SERVICE_PAGES)}</ul>
    <h2 class="section__title">Where We Organize</h2>
    <p class="home-more__lead">We organize homes across {SERVICE_AREA}. <a href="service-areas.html">See every city we serve</a>.</p>
  </section>
</div>

{cta_band()}"""
    return page("about.html", "About — Balance Home Organizing",
                "Meet Megan Mossuto and the Balance Home Organizing team, professional home "
                f"organizers serving {SERVICE_AREA}.",
                body, "about.html")

def build_blog():
    body = f"""<div class="wrap">
  <hr class="hr" />
  <section class="section--tight">
    <h1 class="visually-hidden">Organizing tips</h1>
    {blog_grid(BLOG[:PER_PAGE])}
    <div class="pager">
      <a href="blog-older.html" class="btn btn-ghost">Older Posts</a>
    </div>
  </section>
</div>"""
    return page("blog.html", "Blog: Home Organizing Tips — Balance Home Organizing",
                "Organizing tips, product picks and practical guides from the Balance Home "
                "Organizing team.",
                body, "blog.html", warm=True)

def build_blog_older():
    body = f"""<div class="wrap">
  <hr class="hr" />
  <section class="section--tight">
    <h1 class="visually-hidden">Organizing tips — older posts</h1>
    {blog_grid(BLOG[PER_PAGE:])}
    <div class="pager">
      <a href="blog.html" class="btn btn-ghost">&larr; Newer Posts</a>
    </div>
  </section>
</div>"""
    return page("blog-older.html", "Blog, older posts — Balance Home Organizing",
                "Earlier organizing tips and guides from the Balance Home Organizing team.",
                body, "blog.html", warm=True)

def build_products():
    tiles = []
    for p in PRODUCTS:
        tiles.append(f"""<a href="{e(p['href'])}" target="_blank" rel="noopener">
  <figure>{img(p['local_image'], p['alt'])}</figure>
  <h2>{e(p['title'])} &rarr;</h2>
</a>""")
    body = f"""<div class="wrap">
  <section class="section split split--center">
    <div>
      <h1 style="font-size:clamp(34px,4vw,48px);line-height:1.12">Shop Our Favorite Products</h1>
      <p class="muted" style="font-size:17px;margin-top:var(--space-4)">Searching for the best in class organizing products? Check out our Amazon Affiliate Store. When you click and shop, we receive a commission.</p>
      <a href="https://www.amazon.com/shop/balancehomeorganizing/" target="_blank" rel="noopener" class="btn btn-primary" style="margin-top:var(--space-5)">Shop All</a>
    </div>
    <figure style="margin:0;width:100%;aspect-ratio:4/3;overflow:hidden">
      {img(IMAGES['products-hero'], 'Organized kitchen shelves')}
    </figure>
  </section>

  <hr class="hr" />

  <section class="section">
    <div class="product-grid">
{chr(10).join(tiles)}
    </div>
  </section>
</div>"""
    return page("products.html", "Favorite Products — Balance Home Organizing",
                "Our favorite organizing products, by category, in the Balance Home Organizing "
                "Amazon affiliate store.",
                body, "products.html")

def build_service_pages():
    order = [d["slug"] for d in SERVICE_PAGES]
    for i, d in enumerate(SERVICE_PAGES):
        gallery = "".join(
            f'<figure>{img("../" + u, d["title"] + " organizing")}</figure>'
            for u in d.get("local_images", []))
        nxt = SERVICE_PAGES[(i + 1) % len(SERVICE_PAGES)]
        x = SERVICE_EXTRA.get(d["slug"], {})
        paras = "".join(f'<p class="service__body">{e(t)}</p>' for t in (d["body"], x.get("more")) if t)
        includes = "".join(f"<li>{e(t)}</li>" for t in x.get("includes", []))
        includes = (f'<h2 class="service__sub">What&rsquo;s included</h2><ul class="service__list">{includes}</ul>'
                    if includes else "")
        body = f"""<article class="service">
  <header class="service__header">
    <h1>{e(x.get('h1') or d['title'])}</h1>
    <p class="service__tagline">{e(d['tagline'])}</p>
  </header>
  {paras}
  {includes}
  {HOW_IT_WORKS}
  <h2 class="service__sub">Our approach</h2>
  <p class="service__body">{e(APPROACH)}</p>
  {related_posts(RELATED[d["slug"]], "../", "Tips from our blog")}
  <p class="service__where">We organize homes across {SERVICE_AREA}. <a href="../service-areas.html">See every city we serve</a>.</p>
  <p><a href="../consultation.html" class="btn btn-primary">Get Started</a></p>
  <div class="service__gallery">{gallery}</div>
  <nav class="post-nav" aria-label="More services">
    <a href="../services.html">&larr; All services</a>
    <a href="{nxt['slug']}.html" rel="next">{e(nxt['title'])} &rarr;</a>
  </nav>
</article>

{cta_band(prefix='../')}"""
        page(f"services/{d['slug']}.html",
             f"{x.get('h1') or d['title']} — Balance Home Organizing",
             f"{x.get('h1') or d['title']} by Balance Home Organizing, serving {SERVICE_AREA}. "
             "Book a free 30-minute virtual consultation.",
             body, "services.html", prefix="../",
             head_extra='<script type="application/ld+json">' + json.dumps({
                 "@context": "https://schema.org", "@type": "Service",
                 "name": x.get("h1") or d["title"], "serviceType": "Home organizing",
                 "url": clean_url(f"services/{d['slug']}.html"),
                 "provider": {"@type": "ProfessionalService", "name": "Balance Home Organizing",
                              "url": ORIGIN + "/", "telephone": "+1-760-571-9292"},
                 "areaServed": [{"@type": "AdministrativeArea", "name": "San Diego County, CA"},
                                {"@type": "AdministrativeArea", "name": "Orange County, CA"}],
             }, ensure_ascii=False) + "</script>\n")
    return len(SERVICE_PAGES)

HOW_IT_WORKS = """<h2 class="service__sub">How it works</h2>
  <ol class="service__list">
    <li><strong>Choose a space.</strong> Your whole home or just one room.</li>
    <li><strong>Schedule a virtual consultation.</strong> Free of charge. We discuss your needs and goals in detail.</li>
    <li><strong>Make a plan.</strong> We create a game plan based on your unique needs.</li>
    <li><strong>We organize.</strong> Once we schedule dates and times, the team gets to work.</li>
  </ol>"""

REGION_ORDER = ["South Orange County", "North County San Diego", "San Diego", "Southwest Riverside County"]

# Megan's own posts that go with each service. Slugs from content/posts.json.
RELATED = {
    "kitchen-organization": ["mastering-the-art-of-kitchen-organization-a-step-by-step-guide",
                             "most-common-zones-for-kitchen-organization",
                             "quick-fixes-to-an-organized-refrigerator"],
    "playroom-organizing": ["unleashing-creativity-amp-order-a-guide-to-organizing-your-playroom",
                            "5-practical-steps-for-parents-to-teach-kids-organizing-skills",
                            "the-importance-of-teaching-organization-skills-to-children"],
    "closet-organization": ["closet-organization-unlocking-style-amp-efficiency-in-your-wardrobe",
                            "closet-organizing-quick-tips-and-tricks",
                            "10-must-have-organizing-products-on-amazon-for-a-clutter-free-closet"],
    "moving-organization": ["the-moving-advantage-benefits-of-organizing-before-you-move",
                            "tips-for-creating-space-in-a-small-house",
                            "the-joy-of-decluttering-why-purging-feels-so-good"],
    "home-office-organization": ["the-productivity-prescription-a-comprehensive-guide-to-organizing-your-office",
                                 "4-tips-to-get-digitally-organized",
                                 "5-effective-ways-stay-organized-for-your-daily-life"],
    "garage-organization": ["from-chaos-to-clarity-a-guide-to-organizing-your-garage",
                            "benefits-of-an-organized-garage-transforming-chaos-into-efficiency",
                            "organizing-your-holiday-decor"],
    "nursery-organization": ["the-importance-of-teaching-organization-skills-to-children",
                             "tips-for-organizing-your-laundry-space",
                             "why-hire-a-professional-organizer"],
    "bedroom-bathroom-organizing": ["tips-for-organizing-your-laundry-space",
                                    "purging-year-round-being-clutterfree",
                                    "the-mental-benefits-of-organizing-your-home-and-space"],
}
GENERAL_POSTS = ["why-hire-a-professional-organizer", "our-process-how-we-help", "who-do-we-service",
                 "the-benefits-of-hiring-a-professional-organizer-yearly",
                 "the-mental-benefits-of-organizing-your-home-and-space",
                 "the-joy-of-decluttering-why-purging-feels-so-good"]
POST_BY_SLUG = {p["slug"]: p for p in BLOG}

def related_posts(slugs, prefix, heading):
    """A short reading list: post title plus its one-line description."""
    items = "".join(
        f'<li><a href="{prefix}blog/{s}.html">{e(POST_BY_SLUG[s]["title"])}</a><br />{e(POST_BY_SLUG[s]["excerpt"])}</li>'
        for s in slugs)
    return f'<h2 class="service__sub">{heading}</h2><ul class="service__list service__list--plain">{items}</ul>'

# Megan's own words from the About page, reused where a page needs to say how
# the team works.
APPROACH = ("Organizing a client’s home is so much more than just beautifying the space and making it look "
            "‘Pinterest’ worthy. It’s about creating an environment that gives people permission to let go of "
            "the things they don’t enjoy anymore. No matter the season of life you’re in, we want to help you be "
            "your most productive self. We pride ourselves in understanding our clients’ unique needs and creating "
            "systems that work for their day-to-day life.")

def work_photos():
    """Megan's own project photos from the service pages, interleaved by room.
    Stock photos are left out, and so are the moving photos (they look like
    stock) and one garage photo that shows a client's name on a box."""
    skip = ("unsplash", "garage-organization-2-image10", "moving-organization")
    label = {"kitchen-organization": "Organized kitchen", "playroom-organizing": "Organized playroom",
             "closet-organization": "Organized closet", "moving-organization": "Move-in organizing",
             "home-office-organization": "Organized home office", "garage-organization": "Organized garage",
             "nursery-organization": "Organized nursery", "bedroom-bathroom-organizing": "Organized bedroom and bathroom"}
    cols = [[(u, label[d["slug"]]) for u in d.get("local_images", []) if not any(x in u for x in skip)]
            for d in SERVICE_PAGES]
    out = []
    for i in range(max(len(c) for c in cols)):
        out += [c[i] for c in cols if i < len(c)]
    return out

WORK_PHOTOS = work_photos()

def city_file(c):
    return f"home-organizer/{c['slug']}.html"

def build_city_pages():
    """One page per city, so a search for "home organizer" plus a town has a
    page that matches it. Each page has its own intro and neighborhood list
    (content/cities.json); the services, steps and questions are shared."""
    by_slug = {d["slug"]: d for d in SERVICE_PAGES}
    for c in CITIES:
        name = c["name"]
        services = "".join(
            f'<li><a href="../services/{d["slug"]}.html">{e(SERVICE_EXTRA.get(d["slug"], {}).get("h1") or d["title"])}</a></li>'
            for d in SERVICE_PAGES)
        areas = ""
        if c.get("areas"):
            areas = (f'<h2 class="service__sub">Neighborhoods we serve in {e(name)}</h2>'
                     f'<p class="service__body">{e(", ".join(c["areas"][:-1]) + " and " + c["areas"][-1] if len(c["areas"]) > 1 else c["areas"][0])}, '
                     f'and nearby.</p>')
        story = ""
        if c.get("story"):
            pic = f'<figure class="city__photo">{img("../" + c["photo"], "Home organizing project in " + name)}</figure>' if c.get("photo") else ""
            story = f'<h2 class="service__sub">A recent project in {e(name)}</h2>{pic}<p class="service__body">{e(c["story"])}</p>'
        # Megan's own project photos, three per page from three different rooms,
        # rotated so neighboring city pages do not show the same set. They are
        # labeled as the team's work, not as jobs in this city.
        k = CITIES.index(c)
        region_txt = 'the rest of San Diego County' if c['region'] == name else c['region']
        picks = []
        for start in (k, k * 7 + 3, k * 11 + 5):
            for step in range(len(WORK_PHOTOS)):
                cand = WORK_PHOTOS[(start + step) % len(WORK_PHOTOS)]
                if cand[1] not in [p[1] for p in picks]:
                    picks.append(cand)
                    break
        work = "".join(f'<figure>{img("../" + path, label + " by Balance Home Organizing")}</figure>'
                       for path, label in picks)
        work = (f'<h2 class="service__sub">Our work</h2>'
                f'<p class="service__body">Recent projects by the Balance Home Organizing team.</p>'
                f'<div class="service__gallery service__gallery--three">{work}</div>')
        near = [n for n in CITIES if n["region"] == c["region"] and n["slug"] != c["slug"]]
        nearby = "".join(f'<a href="{n["slug"]}.html">{e(n["name"])}</a>' for n in near)
        faq = [
            (f"Do you serve all of {name}?",
             f"Yes. We work with homeowners throughout {name} and {region_txt if region_txt.startswith('the rest') else 'the rest of ' + region_txt}."),
            ("How do I get started?",
             "Book a free virtual consultation. It takes about 30 minutes, and we cover your organizing "
             "needs and goals, assess how we can help and answer any questions you have."),
            ("Which rooms do you organize?",
             "Kitchens and pantries, closets, garages, playrooms, nurseries, home offices, bedrooms and "
             "bathrooms. We also pack before a move and unpack after one."),
        ]
        faq_html = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faq)
        schema = [{
            "@context": "https://schema.org", "@type": "Service",
            "serviceType": "Professional home organizing",
            "provider": {"@type": "ProfessionalService", "name": "Balance Home Organizing",
                         "url": ORIGIN + "/", "telephone": "+1-760-571-9292"},
            "areaServed": {"@type": "City", "name": f"{name}, CA"},
            "url": clean_url(city_file(c)),
        }, {
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq],
        }]
        head = f'<script type="application/ld+json">{ld(schema)}</script>\n'
        body = f"""<article class="service city">
  <header class="service__header">
    <h1>Home Organizers in {e(name)}, CA</h1>
    <p class="service__tagline">Professional home organizing for {e(name)} and {e(region_txt)}.</p>
  </header>
  <p class="service__body">{e(c['intro'])}</p>
  <p class="service__body">Balance Home Organizing is a team of professional organizers led by Megan Mossuto. We sort, set up and label your space, and we build systems that fit your day-to-day life, so your home stays organized after we leave.</p>
  <p><a href="../consultation.html" class="btn btn-primary">Book a free consultation</a></p>
  {story}
  <h2 class="service__sub">What we organize in {e(name)}</h2>
  <ul class="service__list service__list--links">{services}</ul>
  {work}
  <h2 class="service__sub">Our approach</h2>
  <p class="service__body">{e(APPROACH)}</p>
  {areas}
  {HOW_IT_WORKS}
  <h2 class="service__sub">Common questions</h2>
  <div class="city__faq">{faq_html}</div>
  {related_posts([GENERAL_POSTS[(k + j * 2) % len(GENERAL_POSTS)] for j in range(3)], "../", "Tips from our blog")}
  {'<h2 class="service__sub">Nearby cities we serve</h2><p class="city__nearby">' + nearby + '</p>' if nearby else ''}
  <nav class="post-nav" aria-label="More">
    <a href="../service-areas.html">&larr; All service areas</a>
    <a href="../services.html">All services &rarr;</a>
  </nav>
</article>

{cta_band(prefix='../')}"""
        page(city_file(c),
             f"Home Organizer in {name}, CA — Balance Home Organizing",
             f"Professional home organizers serving {name}, CA. Kitchens, closets, garages, playrooms "
             "and moves. Book a free 30-minute virtual consultation.",
             body, "", prefix="../", head_extra=head)
    return len(CITIES)

def build_service_areas():
    groups = []
    for region in REGION_ORDER:
        links = "".join(f'<a href="{city_file(c)}">{e(c["name"])}</a>' for c in CITIES if c["region"] == region)
        if links:
            groups.append(f'<h2 class="service__sub">{e(region)}</h2><p class="city__nearby">{links}</p>')
    body = f"""<article class="service city">
  <header class="service__header">
    <h1>Where We Organize</h1>
    <p class="service__tagline">From South Orange County through San Diego.</p>
  </header>
  <p class="service__body">Balance Home Organizing serves homes across {SERVICE_AREA}, plus Temecula. Choose your city to see how we can help.</p>
  {''.join(groups)}
  <p class="service__body">Don&rsquo;t see your city? <a href="contact.html">Send us a message</a> and ask.</p>
</article>

{cta_band()}"""
    return page("service-areas.html", "Service Areas — Balance Home Organizing",
                f"Balance Home Organizing serves {len(CITIES)} cities across Orange County, "
                "San Diego County and Temecula. Find your city and book a free virtual consultation.",
                body, "")

def build_consultation():
    paras = CONSULT.get("paragraphs", [])
    # With a calendar link the sentence and the button both point at the
    # calendar; without one they both say "email", so the page never promises
    # a calendar that is not there.
    how = (CONSULT["how_calendar"] if BOOKING_URL else CONSULT["how_email"])
    lead = f"<p>{e(paras[0])}</p><p>{e(how)}</p>"
    button = (f'<a href="{e(BOOKING_URL)}" target="_blank" rel="noopener" class="btn btn-primary">Pick a time on our calendar</a>'
              if BOOKING_URL else
              f'<a href="mailto:{CONTACT["email"]}?subject=Virtual%20consultation" class="btn btn-primary">Email us to book</a>')
    rest = (f'<p>Email: <a href="mailto:{CONTACT["email"]}">{CONTACT["email"]}</a></p>'
            f'<p>Phone Number: <a href="{CONTACT["phone_href"]}">760.571.9292</a></p>'
            f'<p>Organizing Service Areas:</p><p>{SERVICE_AREA}. <a href="service-areas.html">See every city we serve</a>.</p>')
    body = f"""<div class="wrap consult">
  <h1>{e(CONSULT.get('title', 'Book a Virtual Consultation'))}</h1>
  <div class="consult__lead">{lead}</div>
  <p>{button}</p>
  <div class="consult__details">{rest}</div>
  <p class="consult__alt">Prefer a form? <a href="contact.html">Send us a message</a>.</p>
</div>

{cta_band()}"""
    return page("consultation.html",
                "Book a Virtual Consultation — Balance Home Organizing",
                "Book a free 30-minute virtual consultation with Balance Home Organizing, "
                f"serving {SERVICE_AREA}.",
                body, "consultation.html")

def build_404():
    body = """<div class="wrap consult" style="text-align:center">
  <h1>We couldn&rsquo;t find that page</h1>
  <div class="consult__lead">
    <p>The link may be out of date, or the page may have moved when we rebuilt the site.</p>
  </div>
  <p style="display:flex;gap:var(--space-3);justify-content:center;flex-wrap:wrap;margin-top:var(--space-6)">
    <a href="/" class="btn btn-primary">Go to the homepage</a>
    <a href="/blog" class="btn btn-ghost">Browse organizing tips</a>
  </p>
</div>"""
    return page("404.html", "Page not found — Balance Home Organizing",
                "That page could not be found.", body, "", prefix="/", index=False)

def build_contact():
    body = f"""<div class="wrap split" style="padding-block:var(--space-8)">
  <div>
    <p style="font-size:15px;font-style:italic;font-weight:700;margin-bottom:var(--space-4)">Have a question?</p>
    <h1 style="font-size:clamp(38px,4.6vw,52px);line-height:1.08;margin-bottom:var(--space-6)">Get in touch.</h1>
    <p class="muted" style="line-height:1.7;margin-bottom:var(--space-8)">Balance Home Organizing was founded by Megan, a professional organizer for Southern California. We are located in San Marcos, California just north of San Diego. Whether you need more information or you just have a question, feel free to check us out or send us a question below.</p>
    <h2 style="font-size:24px;margin-bottom:var(--space-5)">Contact Details</h2>
    <p class="muted" style="margin-bottom:var(--space-4)">Organizing Service Areas:</p>
    <p class="muted" style="line-height:1.7;margin-bottom:var(--space-6)">{SERVICE_AREA}. <a href="service-areas.html" style="color:var(--color-salmon);text-decoration:underline">See every city we serve</a>.</p>
    <p class="muted" style="line-height:1.8;margin-bottom:var(--space-3)">Email: <a href="mailto:{CONTACT['email']}" style="color:var(--color-salmon);text-decoration:underline">{CONTACT['email']}</a></p>
    <p class="muted" style="line-height:1.8">Phone Number: <a href="{CONTACT['phone_href']}">760.571.9292</a></p>
  </div>

  <form class="form" data-form="contact" data-endpoint="/api/contact" novalidate>
    <div class="hp" aria-hidden="true">
      <label for="website">Leave this field empty</label>
      <input id="website" name="website" type="text" tabindex="-1" autocomplete="off" />
    </div>
    <div>
      <span class="field-label field-label--group">Name</span>
      <div class="field-pair">
        <div>
          <label class="field-label" for="fname">First Name <span class="field-hint">(required)</span></label>
          <input class="input" id="fname" name="first_name" type="text" autocomplete="given-name" required />
        </div>
        <div>
          <label class="field-label" for="lname">Last Name <span class="field-hint">(required)</span></label>
          <input class="input" id="lname" name="last_name" type="text" autocomplete="family-name" required />
        </div>
      </div>
    </div>
    <div>
      <label class="field-label" for="email">Email <span class="field-hint">(required)</span></label>
      <input class="input" id="email" name="email" type="email" autocomplete="email" required />
    </div>
    <div>
      <label class="field-label" for="phone">Phone Number</label>
      <input class="input" id="phone" name="phone" type="tel" autocomplete="tel" />
    </div>
    <div>
      <label class="field-label" for="zip">Zip Code</label>
      <input class="input" id="zip" name="zip" type="text" autocomplete="postal-code" inputmode="numeric" />
    </div>
    <fieldset style="border:0;padding:0;margin:0">
      <legend class="field-label" style="padding:0">Have you worked with an organizer in the past?</legend>
      <div class="radio-set">
        <label><input class="radio" type="radio" name="past_organizer" value="yes" />Yes</label>
        <label><input class="radio" type="radio" name="past_organizer" value="no" />No</label>
      </div>
    </fieldset>
    <div>
      <label class="field-label" for="message">Message <span class="field-hint">(required)</span></label>
      <textarea class="input" id="message" name="message" rows="5" required></textarea>
    </div>
    <p class="form-status" role="status" hidden></p>
    <button type="submit" class="btn btn-primary" style="align-self:start;padding:12px 28px">Send</button>
  </form>
</div>"""
    return page("contact.html", "Contact — Balance Home Organizing",
                "Get in touch with Balance Home Organizing in San Marcos, CA. Serving San Diego "
                "County and Orange County, including Carlsbad, Encinitas and Oceanside.",
                body, "contact.html")

def build_join():
    body = f"""<div class="wrap split" style="padding-block:var(--space-8)">
  <figure style="margin:0;width:100%;aspect-ratio:3/4;overflow:hidden">
    {img(IMAGES['hiring-flyer'], "Balance Home is hiring. We're looking for you.")}
  </figure>

  <div>
    <h1 style="font-size:clamp(34px,4vw,48px);line-height:1.1;margin-bottom:var(--space-5)">Our Team is Growing!</h1>
    <p style="margin-bottom:var(--space-2)">If you or someone you know loves . . . .</p>
    <ul style="padding-left:1.2em;margin:0 0 var(--space-5)">
      <li>Organizing</li>
      <li>Helping others</li>
      <li>Making a difference</li>
      <li>Working with a hardworking team</li>
    </ul>
    <p style="margin-bottom:var(--space-6)">Send us a message for more details!</p>

    <form class="form" data-form="join" data-endpoint="/api/join" novalidate>
      <div class="hp" aria-hidden="true">
        <label for="jwebsite">Leave this field empty</label>
        <input id="jwebsite" name="website" type="text" tabindex="-1" autocomplete="off" />
      </div>
      <div>
        <span class="field-label field-label--group">Name</span>
        <div class="field-pair">
          <div>
            <label class="field-label" for="jfname">First Name <span class="field-hint">(required)</span></label>
            <input class="input" id="jfname" name="first_name" type="text" autocomplete="given-name" required />
          </div>
          <div>
            <label class="field-label" for="jlname">Last Name <span class="field-hint">(required)</span></label>
            <input class="input" id="jlname" name="last_name" type="text" autocomplete="family-name" required />
          </div>
        </div>
      </div>
      <div>
        <label class="field-label" for="jemail">Email <span class="field-hint">(required)</span></label>
        <input class="input" id="jemail" name="email" type="email" autocomplete="email" required />
      </div>
      <div>
        <label class="field-label" for="jphone">Phone</label>
        <input class="input" id="jphone" name="phone" type="tel" autocomplete="tel" />
      </div>
      <div>
        <label class="field-label" for="jmessage">Message <span class="field-hint">(required)</span></label>
        <textarea class="input" id="jmessage" name="message" rows="5" required></textarea>
      </div>
      <p class="form-status" role="status" hidden></p>
      <button type="submit" class="btn btn-primary" style="align-self:start;padding:12px 28px">Send</button>
    </form>
  </div>
</div>"""
    return page("join-our-team.html", "Join Our Team — Balance Home Organizing",
                f"Balance Home Organizing is hiring professional organizers in {SERVICE_AREA}.",
                body, "")

def emit_chrome():
    """Write src/chrome.json: the page shell the Worker reuses for D1-backed posts.

    Generated from the same nav()/footer() used for the static pages, so the
    Worker and the static build cannot drift apart. Placeholders are filled in
    at request time by the Worker.
    """
    marker = "@@BODY@@"
    for name, prefix, warm in (("post", "../", False), ("archive", "../../", True)):
        doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>@@TITLE@@</title>
<meta name="description" content="@@DESCRIPTION@@" />
@@HEAD_EXTRA@@
{HEAD_COMMON}
<link rel="stylesheet" href="{prefix}assets/css/styles.css?v={asset_v("css/styles.css")}" />
</head>
<body{' class="theme-warm"' if warm else ''}>
<a class="skip-link" href="#main">Skip to content</a>
{nav("blog.html", False, prefix)}
<main id="main">
{marker}
</main>
{footer(prefix)}
<script src="{prefix}assets/js/forms.js?v={asset_v("js/forms.js")}" defer></script>
</body>
</html>
"""
        head, tail = doc.split(marker)
        CHROME[name] = {"head": head, "tail": tail, "prefix": prefix}
    dest = os.path.join(ROOT, "src", "chrome.json")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(CHROME, f, indent=2, ensure_ascii=False)
    return dest

CHROME = {}

def emit_sitemap():
    """site/sitemap.xml lists every page Google should index. The Worker adds
    any post Megan has published since this file was built (src/index.js)."""
    rows = []
    for url, lastmod in SITEMAP:
        mod = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
        rows.append(f"  <url><loc>{url}</loc>{mod}</url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join(rows) + "\n</urlset>\n")
    with open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    with open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\n\nSitemap: {ORIGIN}/sitemap.xml\n")
    return len(rows)

def emit_icons():
    """Browsers and phones ask for these two at the top of the site."""
    import shutil
    shutil.copyfile(os.path.join(SITE, IMAGES.get("favicon", "assets/img/favicon.ico")),
                    os.path.join(SITE, "favicon.ico"))
    from PIL import Image
    logo = Image.open(os.path.join(SITE, IMAGES["logo"])).convert("RGBA")
    tile = Image.new("RGBA", (180, 180), (255, 255, 255, 255))
    logo.thumbnail((140, 140), Image.LANCZOS)
    tile.paste(logo, ((180 - logo.width) // 2, (180 - logo.height) // 2), logo)
    tile.convert("RGB").save(os.path.join(SITE, "apple-touch-icon.png"), "PNG", optimize=True)

def emit_feed():
    """site/blog/rss.xml: the blog as a feed, for feed readers and for tools
    that post new articles to Pinterest or email. The Worker serves a live
    version from the database and falls back to this file."""
    from email.utils import format_datetime
    items = []
    for p in BLOG[:20]:
        d = post_date(p).replace(tzinfo=datetime.timezone.utc)
        url = clean_url(f"blog/{p['slug']}.html")
        items.append(f"<item><title>{e(p['title'])}</title><link>{url}</link><guid>{url}</guid>"
                     f"<pubDate>{format_datetime(d)}</pubDate>"
                     f"<description>{e(p.get('excerpt') or p['title'])}</description></item>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
           f"<title>Balance Home Organizing Blog</title><link>{ORIGIN}/blog</link>"
           "<description>Home organizing tips from Balance Home Organizing.</description>"
           "<language>en-us</language>\n" + "\n".join(items) + "\n</channel></rss>\n")
    with open(os.path.join(SITE, "blog", "rss.xml"), "w", encoding="utf-8") as f:
        f.write(xml)

def emit_image_sizes():
    """src/imgdims.json: photo sizes the Worker adds to posts it renders."""
    out = {}
    for d, _, files in os.walk(os.path.join(SITE, "assets", "img")):
        for n in files:
            rel = os.path.relpath(os.path.join(d, n), SITE).replace(os.sep, "/")
            size = dims(rel)
            if size:
                out[rel] = list(size)
    with open(os.path.join(ROOT, "src", "imgdims.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, sort_keys=True)

if __name__ == "__main__":
    os.makedirs(SITE, exist_ok=True)
    built = [build_home(), build_services(), build_process(), build_about(),
             build_blog(), build_blog_older(), build_products(),
             build_contact(), build_join(), build_consultation(), build_404(),
             build_service_areas()]
    for b in built:
        size = os.path.getsize(os.path.join(SITE, b))
        print(f"  {b:<22} {size:>7,} bytes")

    n_archives = build_archives()
    print(f"  blog/tag|category      {n_archives} archive pages")

    n_services = build_service_pages()
    print(f"  services/*.html        {n_services} service pages")

    n_cities = build_city_pages()
    print(f"  home-organizer/*.html  {n_cities} city pages")

    for i, p in enumerate(BLOG):
        build_post(p, BLOG[i - 1] if i else None,
                   BLOG[i + 1] if i + 1 < len(BLOG) else None)
    print(f"  blog/*.html            {len(BLOG)} post pages")
    emit_chrome()
    emit_icons(); emit_feed(); emit_image_sizes()
    print(f"  src/chrome.json        page shell for Worker-rendered posts")
    print(f"  sitemap.xml            {emit_sitemap()} addresses, plus robots.txt")
    print(f"\n{len(built) + len(BLOG) + n_services + n_archives + n_cities} pages built into site/")
