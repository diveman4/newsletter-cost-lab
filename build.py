#!/usr/bin/env python3
"""Build the static site into ./site from data/platforms.json and content/*.html.

Usage: python3 build.py [--base-url https://user.github.io/repo/]
"""
import argparse, html, json, math, os, shutil, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(ROOT, "data", "platforms.json")))
SITE_NAME = "Newsletter Cost Lab"

# Hands-on test results written by TA (data/tests/<platform_id>.json). Only files with a tester and date are used;
# with no files, no test claims appear anywhere on the site.
TESTS = {}
_tdir = os.path.join(ROOT, "data", "tests")
if os.path.isdir(_tdir):
    for _f in sorted(os.listdir(_tdir)):
        if _f.endswith(".json"):
            _t = json.load(open(os.path.join(_tdir, _f)))
            if not (_t.get("tester") and _t.get("tested_on") and _t.get("platform_id")):
                raise SystemExit(f"data/tests/{_f}: needs platform_id, tester and tested_on")
            TESTS[_t["platform_id"]] = _t
for _p in DATA["platforms"]:
    if _p["id"] in TESTS:
        TESTS[_p["id"]]["_name"] = _p["name"]
PLACEMENT = {"inbox": "Inbox", "promotions": "Promotions tab", "spam": "Spam", "not_tested": "Not tested"}


def test_rows(t):
    r = t.get("results", {})
    rows = []
    if r.get("signup_to_first_issue_minutes") is not None:
        rows.append(("Sign-up to first issue sent", f"{r['signup_to_first_issue_minutes']} minutes"))
    sf = r.get("signup_form")
    if sf:
        rows.append(("Sign-up form or landing page built", ("Yes" if sf.get("done") else "No") + (f", {sf['minutes']} minutes" if sf.get("minutes") is not None else "") + (f". {sf['note']}" if sf.get("note") else "")))
    ip = r.get("inbox_placement")
    if ip:
        rows.append(("Where the test issue landed", "; ".join(f"{k.capitalize()}: {PLACEMENT.get(v, v)}" for k, v in ip.items())))
    ie = r.get("import_export")
    if ie:
        rows.append(("Import / export", "; ".join(x for x in [f"imported {ie['imported']} test contacts" if ie.get("imported") is not None else "", f"export included {ie['exported_fields']}" if ie.get("exported_fields") else "", ie.get("note", "")] if x)))
    ws = r.get("welcome_sequence")
    if ws:
        rows.append(("3-email welcome sequence on the free plan", ("Possible" if ws.get("possible_on_plan") else "Not possible") + (f". {ws['note']}" if ws.get("note") else "")))
    return rows


def gallery(t, rel=""):
    shots = t.get("screenshots", [])
    if not shots:
        return ""
    figs = ""
    for sh in shots:
        w, h = sh.get("w"), sh.get("h")
        size = f' width="{w}" height="{h}"' if w and h else ""
        figs += (f'<figure><a href="{rel}assets/tests/{html.escape(sh["file"])}" target="_blank" rel="noopener">'
                 f'<img src="{rel}assets/tests/{html.escape(sh["file"])}" alt="{html.escape(sh["caption"])}" loading="lazy"{size}></a>'
                 f'<figcaption>{html.escape(sh["caption"])}</figcaption></figure>')
    return f'<h3>Screenshots from the test</h3><p class="fine">Personal names and email addresses are blacked out. Tap an image to enlarge.</p><div class="shots">{figs}</div>'


def hands_on_line(ids, rel="", what="this comparison", only=""):
    """Accurate 'have we tested this?' sentence for pages covering several platforms."""
    tested = [i for i in ids if i in TESTS]
    if not tested:
        return f"<p>We haven't run hands-on tests of {'either platform' if len(ids) == 2 else 'these platforms'} yet, so {what} covers published prices{only} only.</p>"
    links = ", ".join(f'{html.escape(TESTS[i]["_name"])} ({html.escape(TESTS[i]["tested_on"])})' for i in tested)
    rest = len(ids) - len(tested)
    return (f'<p>Hands-on test results so far: {links}. See <a href="{rel}hands-on-tests.html">our hands-on tests</a>.'
            + (f" The other {'platform' if rest == 1 else 'platforms'} here {'hasn' if rest == 1 else 'haven'}'t been tested yet, so otherwise {what} covers published prices{only}." if rest else "")
            + "</p>")


def test_section(p, rel=""):
    t = TESTS.get(p["id"])
    if not t:
        return ""
    rows = "".join(f"<tr><th>{html.escape(a)}</th><td>{html.escape(b)}</td></tr>" for a, b in test_rows(t))
    probs = "".join(f"<li>{html.escape(x)}</li>" for x in t.get("problems", []))
    return (f'<h2>Our hands-on test of {html.escape(p["name"])}</h2>'
            f'<p>Tested by {html.escape(t["tester"])} on {html.escape(t["tested_on"])}, following our <a href="{rel}methodology.html#lab">fixed-task test</a>. Account: {html.escape(t.get("plan", "free plan"))}.</p>'
            f'<div class="scroll"><table class="grid-table"><tbody>{rows}</tbody></table></div>'
            + (f"<p><strong>What went wrong:</strong></p><ul>{probs}</ul>" if probs else "")
            + (f'<p>{html.escape(t["notes"])}</p>' if t.get("notes") else "")
            + (f'<blockquote class="tester">&ldquo;{html.escape(t["tester_comment"])}&rdquo; &mdash; {html.escape(t["tester"])}</blockquote>' if t.get("tester_comment") else "")
            + gallery(t, rel)
            + f'<p class="fine">One test on one date. Results such as inbox placement can vary from send to send. See <a href="{rel}hands-on-tests.html">all test results</a>.</p>')
GSC_VERIFICATION = "8OATEkWut0D8qP_lGnY6NPHhcCzGoT8kGBMH8Hik5fw"  # Google Search Console (TA)
OUT = os.path.join(ROOT, "site")

# ---------- cost model (mirrors assets/calc.js) ----------

def plan_options(p, subs, paid_needed, billing):
    """Yield (plan_label, monthly_price) options that can hold `subs`."""
    idx = 1 if billing == "annual" else 2
    fp = p["free_plan"]
    if fp["max_subscribers"] is None or subs <= (fp["max_subscribers"] or 0):
        if not paid_needed or fp["paid_subscriptions"]:
            yield ("Free", 0.0)
    for plan in p["plans"]:
        if paid_needed and not plan["paid_subscriptions"]:
            continue
        for tier in plan["tiers"]:
            if subs <= tier[0]:
                yield (plan["name"], float(tier[idx]))
                break


def cost(p, subs, paid_subs=0, price=0.0, billing="annual"):
    """Return dict(plan, base, fees, total) or dict(skip=reason)."""
    paid_needed = paid_subs > 0
    fm = p["fee_model"]
    if paid_needed and fm["type"] == "not_compared":
        return {"skip": "paid newsletters not compared yet"}
    opts = list(plan_options(p, subs, paid_needed, billing))
    if not opts:
        return {"skip": "no plan for this list size in our data"}
    plan, base = min(opts, key=lambda o: o[1])
    rev = paid_subs * price
    fees = 0.0
    if paid_needed:
        if fm["type"] == "own_processing":
            fees = rev * fm["pct"] / 100 + paid_subs * fm["fixed"]
        else:
            pr = DATA["processing"]
            fees = rev * (fm["pct"] + pr["stripe_pct"]) / 100 + paid_subs * pr["stripe_fixed"]
    return {"plan": plan, "base": base, "fees": fees, "total": base + fees}


def money(x):
    return "$0" if x == 0 else ("$" + (f"{x:,.0f}" if x >= 100 else f"{x:,.2f}".removesuffix(".00")))

# ---------- layout ----------

CSS = open(os.path.join(ROOT, "assets", "style.css")).read()


# Visit and outbound-click counting (GoatCounter; no cookies). Clicks on links to other sites are sent as events named
# "<aff|out>-<platform id or host>:<page path>", e.g. "aff-kit:/kit-pricing.html", so each weekly run can see which page sends clicks.
GOATCOUNTER_CODE = "newsletter-cost-lab"
_HOSTS = {}
for _p in DATA["platforms"]:
    for _k in ("official_url", "pricing_url", "affiliate_url"):
        if _p.get(_k):
            _HOSTS[_p[_k].split("/")[2].removeprefix("www.")] = _p["id"]
TRACKING = ("<script>(function(){var H=" + json.dumps(_HOSTS, separators=(",", ":")) + ";"
            "document.addEventListener('click',function(e){var a=e.target&&e.target.closest&&e.target.closest('a[href^=\"http\"]');if(!a)return;"
            "var h;try{h=new URL(a.href).hostname.replace(/^www\\./,'')}catch(x){return}if(h===location.hostname)return;"
            "var k=/sponsored/.test(a.rel||'')?'aff':'out';var pg=location.pathname.replace(/^\\/[^\\/]+(?=\\/)/,'')||'/';"
            "if(window.goatcounter&&window.goatcounter.count)window.goatcounter.count({path:k+'-'+(H[h]||h)+':'+pg,title:(a.textContent||'').trim().slice(0,60),event:true});},true);})();</script>\n"
            f'<script data-goatcounter="https://{GOATCOUNTER_CODE}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>')

# Footer links to every single-platform price guide (same order as the home page list; no platform singled out)
FOOTER_GUIDES = [("kit-pricing.html", "Kit pricing"), ("beehiiv-pricing.html", "beehiiv pricing"),
                 ("mailerlite-pricing.html", "MailerLite pricing"), ("ghost-pricing.html", "Ghost(Pro) pricing"),
                 ("systemeio-pricing.html", "systeme.io pricing"), ("buttondown-pricing.html", "Buttondown pricing"),
                 ("emailoctopus-pricing.html", "EmailOctopus pricing")]


def page(path, title, desc, body, base, jsonld=None):
    url = base + ("" if path == "index.html" else path)
    nav = [("index.html", "Cost calculator"), ("free-plans.html", "Free plans"),
           ("substack-fees.html", "Substack fees"), ("guides/choose-your-first-newsletter-platform.html", "Beginner guide"),
           ("methodology.html", "How we verify")]
    depth = path.count("/")
    rel = "../" * depth
    nav_html = "".join(f'<a href="{rel}{h}">{html.escape(t)}</a>' for h, t in nav)
    ld = f'<script type="application/ld+json">{json.dumps(jsonld)}</script>' if jsonld else ""
    if path == "index.html":  # site name for Google Search (WebSite structured data on the home page)
        ld += '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": base}) + "</script>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google-site-verification" content="{GSC_VERIFICATION}">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{html.escape(SITE_NAME)}">
<link rel="icon" href="{rel}favicon.ico" sizes="48x48">
<link rel="icon" href="{rel}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{rel}apple-touch-icon.png">
<style>{CSS}</style>
{ld}
</head>
<body>
<header class="top"><div class="wrap">
<a class="brand" href="{rel}index.html">{SITE_NAME}</a>
<nav>{nav_html}</nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer class="wrap foot">
<p>Prices last verified against each vendor's own pricing page on <strong>{DATA['verified_on']}</strong>. Vendors change prices without notice. Check the linked pricing page before you buy.</p>
<p>Price guides: {" · ".join(f'<a href="{rel}{h}">{html.escape(t)}</a>' for h, t in FOOTER_GUIDES)}</p>
<p><a href="{rel}about.html">About</a> · <a href="{rel}disclosure.html">Affiliate disclosure</a> · <a href="{rel}privacy.html">Privacy policy</a> · <a href="{rel}changelog.html">Price change log</a> · <a href="{rel}contact.html">Contact</a> · <a href="https://diveman4.github.io/">{SITE_NAME} home</a></p>
</footer>
{TRACKING}
</body>
</html>
"""


def platform_link(p, label=None, rel_prefix=""):
    label = html.escape(label or p["name"])
    if p.get("affiliate_url"):
        return f'<a href="{html.escape(p["affiliate_url"])}" rel="sponsored noopener" target="_blank">{label}</a><sup class="aff" title="Affiliate link">*</sup>'
    return f'<a href="{html.escape(p["official_url"])}" rel="noopener" target="_blank">{label}</a>'


def cta(p, verified):
    """A clearly labelled button to the vendor. Uses the affiliate link only where one is set (marked *)."""
    if p.get("affiliate_url"):
        return (f'<p class="cta"><a class="btn" href="{html.escape(p["affiliate_url"])}" rel="sponsored noopener" target="_blank">Visit {html.escape(p["name"])} &rarr;</a>'
                f'<sup class="aff" title="Affiliate link">*</sup> <span class="fine">Affiliate link. Opens {html.escape(p["name"])}\'s website. Our prices were checked {verified}; confirm the current price there.</span></p>')
    return (f'<p class="cta"><a class="btn" href="{html.escape(p["pricing_url"])}" rel="noopener" target="_blank">See {html.escape(p["name"])}\'s pricing page &rarr;</a> '
            f'<span class="fine">Our prices were checked {verified}; confirm the current price there.</span></p>')


def any_affiliate():
    return any(p.get("affiliate_url") for p in DATA["platforms"])


def disclosure_box(rel):
    if any_affiliate():
        return f'<p class="disc">Links marked * are affiliate links: if you buy through them we may earn a commission, at no extra cost to you. It never changes the numbers. <a href="{rel}disclosure.html">Details</a>.</p>'
    return f'<p class="disc">We have no affiliate links on this site right now. If that changes, every affiliate link will be marked next to the link. <a href="{rel}disclosure.html">Details</a>.</p>'

# ---------- pages ----------

def build(base):
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "guides"))
    os.makedirs(os.path.join(OUT, "assets"))
    shutil.copy(os.path.join(ROOT, "assets", "calc.js"), os.path.join(OUT, "assets", "calc.js"))
    for _ic in ("favicon.ico", "favicon.svg", "favicon-48.png", "favicon-96.png", "apple-touch-icon.png"):
        shutil.copy(os.path.join(ROOT, "assets", "icons", _ic), os.path.join(OUT, _ic))
    if os.path.isdir(os.path.join(ROOT, "assets", "tests")):
        shutil.copytree(os.path.join(ROOT, "assets", "tests"), os.path.join(OUT, "assets", "tests"))
    with open(os.path.join(OUT, "assets", "platforms.json"), "w") as f:
        json.dump(DATA, f)
    P = {p["id"]: p for p in DATA["platforms"]}
    pages = []
    PRICING_GUIDES = [("kit-pricing.html", "Kit pricing explained"), ("beehiiv-pricing.html", "beehiiv pricing explained"),
                      ("mailerlite-pricing.html", "MailerLite pricing explained"), ("ghost-pricing.html", "Ghost(Pro) pricing explained"),
                      ("systemeio-pricing.html", "systeme.io pricing explained"), ("buttondown-pricing.html", "Buttondown pricing explained"),
                      ("emailoctopus-pricing.html", "EmailOctopus pricing explained")]

    COMPARISONS = [("kit-vs-beehiiv-cost.html", "Kit vs beehiiv"), ("mailerlite-vs-kit-cost.html", "MailerLite vs Kit"),
                   ("ghost-vs-beehiiv-cost.html", "Ghost(Pro) vs beehiiv"), ("mailerlite-vs-beehiiv-cost.html", "MailerLite vs beehiiv"),
                   ("kit-vs-systemeio-cost.html", "Kit vs systeme.io"), ("substack-vs-beehiiv-cost.html", "Substack vs beehiiv"), ("kit-vs-substack-cost.html", "Kit vs Substack"),
                   ("ghost-vs-kit-cost.html", "Ghost(Pro) vs Kit"), ("beehiiv-vs-systemeio-cost.html", "beehiiv vs systeme.io"),
                   ("mailerlite-vs-systemeio-cost.html", "MailerLite vs systeme.io"),
                   ("substack-fees.html", "Substack vs beehiiv and Ghost (fees)")]


    # ---- index: calculator + cheapest table
    sizes = [500, 1000, 2500, 5000, 10000, 25000, 50000]
    head = "".join(f"<th>{s:,}</th>" for s in sizes)
    rows = ""
    for p in DATA["platforms"]:
        cells = ""
        for s in sizes:
            c = cost(p, s)
            cells += f'<td>{money(c["total"])}<small>{html.escape(c["plan"])}</small></td>' if "total" in c else '<td class="na">–</td>'
        rows += f"<tr><th>{platform_link(p)}</th>{cells}</tr>"
    cheapest = []
    for s in sizes:
        best = min(((cost(p, s), p) for p in DATA["platforms"] if "total" in cost(p, s) and p["id"] != "substack"),
                   key=lambda x: x[0]["total"])
        cheapest.append((s, best))
    bullets = "".join(f"<li><strong>{s:,} subscribers:</strong> {html.escape(b[1]['name'])} {html.escape(b[0]['plan'])} at {money(b[0]['total'])}/mo{' (free)' if b[0]['total']==0 else ''}</li>" for s, b in cheapest)
    body = f"""
<h1>What will your newsletter platform actually cost?</h1>
<p class="lede">Enter your list size and, if you charge readers, your paid subscribers. The calculator picks the cheapest plan on each platform that can hold your list, then adds the platform's cut and card-processing fees. Every price comes from the vendor's own pricing page, checked on {DATA['verified_on']}.</p>
{disclosure_box('')}
<section class="card" id="calc">
<div class="grid">
<label>Email subscribers<input id="subs" type="number" min="0" step="100" value="1000" inputmode="numeric"></label>
<label>Paid subscribers<input id="paid" type="number" min="0" step="10" value="0" inputmode="numeric"></label>
<label>Price per paid subscriber ($/month)<input id="price" type="number" min="0" step="1" value="8" inputmode="decimal"></label>
<label>Billing<select id="billing"><option value="annual">Pay yearly (monthly equivalent)</option><option value="monthly">Pay month to month</option></select></label>
</div>
<div id="result" aria-live="polite"><noscript><p>The calculator needs JavaScript. The static table below has the same numbers for free newsletters.</p></noscript></div>
<p class="fine">Fees assume one card payment per paid subscriber per month at Stripe's standard US rate ({DATA['processing']['stripe_pct']}% + ${DATA['processing']['stripe_fixed']:.2f}). Kit uses its own 3.5% + $0.30 transaction fee instead. Taxes, currency conversion and app-store purchases are not included.</p>
</section>

<h2>Cheapest option for a free newsletter</h2>
<p>For a newsletter you don't charge for (no paid subscriptions), billed yearly, the lowest monthly price in our data is:</p>
<ul>{bullets}</ul>
<p>Substack is $0 at any size but takes 10% once you charge readers. See <a href="substack-fees.html">when Substack's cut overtakes a flat plan</a>.</p>

<h2>Monthly price by list size (free newsletter, yearly billing)</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
<p class="fine">The cheapest plan that holds the list is used. "–" means the platform has no plan for that size in our data, or the price isn't verified yet. Buttondown prices are its base plan without add-ons (paid subscriptions and other features cost extra).</p>

<h2>Before you pick on price alone</h2>
<ul>
<li><strong>Free-plan ceilings differ a lot:</strong> 100 (Buttondown) to 10,000 (Kit) subscribers. See <a href="free-plans.html">the free plan comparison</a>.</li>
<li><strong>Paid newsletters change the maths.</strong> A percentage cut is cheap when you're small and expensive when you grow.</li>
<li><strong>Deciding between Kit and beehiiv?</strong> See <a href="kit-vs-beehiiv-cost.html">Kit vs beehiiv cost at every list size</a>.</li>
{('<li><strong>Hands-on tests:</strong> we ran the same tasks (first issue, sign-up form, inbox placement, import/export) on ' + ', '.join(html.escape(P[k]['name']) for k in TESTS if k in P) + '. <a href="hands-on-tests.html">See what happened</a>.</li>') if TESTS else ''}
<li><strong>Switching later has a cost.</strong> Paid subscribers on some platforms can't simply be moved. Pick a platform you can stay on for at least a year.</li>
</ul>

<h2>Price guides</h2>
<ul>
<li><a href="kit-pricing.html">Kit pricing explained</a>: every plan and list size, yearly vs monthly</li>
<li><a href="kit-discount.html">Kit (ConvertKit) discount, coupon and free trial</a>: what annual billing and the 14-day trial actually save</li>
<li><a href="beehiiv-pricing.html">beehiiv pricing explained</a>: Free, Lite and Pro at every list size</li>
<li><a href="beehiiv-discount.html">beehiiv discount and promo codes</a>: what actually lowers the price</li>
<li><a href="mailerlite-pricing.html">MailerLite pricing explained</a>: Free, Comfort and Power at every list size</li>
<li><a href="mailerlite-discount.html">MailerLite discount and promo codes</a>: 10% yearly, 30% nonprofit, and what each saves</li>
<li><a href="ghost-pricing.html">Ghost(Pro) pricing explained</a>: Starter, Publisher and Business at every list size</li>
<li><a href="systemeio-pricing.html">systeme.io pricing explained</a>: Free, Startup, Webinar and Unlimited by contact count</li>
<li><a href="buttondown-pricing.html">Buttondown pricing explained</a>: free plan and every paid tier by subscriber count</li>
<li><a href="emailoctopus-pricing.html">EmailOctopus pricing explained</a>: free plan to 2,500 subscribers and every Pro tier, yearly vs monthly</li>
<li><a href="cheapest-newsletter-platform-1000-subscribers.html">Cheapest newsletter platform for 1,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-5000-subscribers.html">Cheapest newsletter platform for 5,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-10000-subscribers.html">Cheapest newsletter platform for 10,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-25000-subscribers.html">Cheapest newsletter platform for 25,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-50000-subscribers.html">Cheapest newsletter platform for 50,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-100000-subscribers.html">Cheapest newsletter platform for 100,000 subscribers</a> (and what bigger lists cost)</li>
<li><a href="kit-vs-beehiiv-cost.html">Kit vs beehiiv cost at every list size</a></li>
<li><a href="mailerlite-vs-kit-cost.html">MailerLite vs Kit cost at every list size</a></li>
<li><a href="ghost-vs-beehiiv-cost.html">Ghost(Pro) vs beehiiv cost for free and paid newsletters</a></li>
<li><a href="mailerlite-vs-beehiiv-cost.html">MailerLite vs beehiiv cost at every list size</a></li>
<li><a href="kit-vs-systemeio-cost.html">Kit vs systeme.io cost for free and paid newsletters</a></li>
<li><a href="substack-vs-beehiiv-cost.html">Substack vs beehiiv cost for free and paid newsletters</a></li>
<li><a href="kit-vs-substack-cost.html">Kit vs Substack cost: fees for free and paid newsletters</a></li>
<li><a href="ghost-vs-kit-cost.html">Ghost(Pro) vs Kit cost for free and paid newsletters</a></li>
<li><a href="beehiiv-vs-systemeio-cost.html">beehiiv vs systeme.io cost for free and paid newsletters</a></li>
<li><a href="mailerlite-vs-systemeio-cost.html">MailerLite vs systeme.io cost at every list size</a> (with MailerLite's nonprofit discount)</li>
<li><a href="substack-fees.html">Substack fees vs flat-price plans</a></li>
<li><a href="newsletter-pricing-data.html">All prices as a free CSV/JSON download</a> (updated weekly)</li>
</ul>
<script src="assets/calc.js" defer></script>
"""
    ld = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Newsletter platform cost calculator",
          "applicationCategory": "BusinessApplication", "operatingSystem": "Any", "url": base,
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "dateModified": DATA["verified_on"]}
    pages.append(("index.html", "Newsletter Platform Cost Calculator (Kit, beehiiv, Substack, Ghost, MailerLite)",
                  "Compare the real monthly cost of Kit, beehiiv, Substack, Ghost, MailerLite and systeme.io at your list size, including paid-subscription fees. Prices verified " + DATA["verified_on"] + ".", body, ld))

    # ---- free plans
    rows = ""
    order = sorted(DATA["platforms"], key=lambda p: -(p["free_plan"]["max_subscribers"] if p["free_plan"]["max_subscribers"] is not None else 10**9))
    for p in order:
        fp = p["free_plan"]
        cap = "Any size" if fp["max_subscribers"] is None else ("No free plan" if fp["max_subscribers"] == 0 else f"{fp['max_subscribers']:,}")
        paid = "Yes" if fp["paid_subscriptions"] else "No"
        rows += f"<tr><th>{platform_link(p)}</th><td>{cap}</td><td>{paid}</td><td>{html.escape(fp['summary'])}</td><td><a href='{html.escape(p['pricing_url'])}' rel='noopener' target='_blank'>Pricing page</a></td></tr>"
    body = f"""
<h1>Newsletter platform free plans compared</h1>
<p class="lede">How many subscribers can you have before you pay, and can you charge readers on the free plan? Checked on each vendor's pricing page on {DATA['verified_on']}.</p>
{disclosure_box('')}
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>Free up to</th><th>Paid subs on free plan</th><th>What you get</th><th>Source</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>Which free plan fits?</h2>
<ul>
<li><strong>You want the most room before paying:</strong> Kit's free plan covers up to 10,000 subscribers, the highest fixed cap here (what Kit costs after that: <a href="kit-pricing.html">Kit pricing</a>). Substack has no cap, but takes 10% when you charge.</li>
<li><strong>You want to sell or charge from day one without a monthly bill:</strong> Substack (10% cut), Kit (3.5% + $0.30 per transaction) and systeme.io (0% platform fee, up to 2,000 contacts) allow it on free plans.</li>
<li><strong>You only need a small list for now:</strong> beehiiv (2,500) also works, but paid subscriptions need a paid plan.</li>
</ul>
<p>Want the monthly price once you outgrow the free plan? <a href="index.html">Use the cost calculator</a>, or see each platform's price guide: {", ".join(f'<a href="{h}">{html.escape(t)}</a>' for h, t in FOOTER_GUIDES)}.</p>
<p>Kit and beehiiv side by side once you pass their free limits: <a href="kit-vs-beehiiv-cost.html">Kit vs beehiiv cost at every list size</a>.</p>
"""
    pages.append(("free-plans.html", "Newsletter Platform Free Plans Compared (Subscriber Limits, " + DATA["verified_on"][:4] + ")",
                  "Free plan subscriber limits for Kit, beehiiv, Substack, systeme.io, MailerLite, Buttondown and Ghost, and whether you can charge readers on each.", body, None))

    # ---- substack break-even
    price = 8
    lists = [1000, 5000, 10000, 25000]
    rows = ""
    for s in lists:
        for rival in ("beehiiv", "ghost"):
            r = P[rival]
            found = None
            for paid in range(1, s + 1):
                sub = cost(P["substack"], s, paid, price)["total"]
                rc = cost(r, s, paid, price)
                if "total" in rc and sub > rc["total"]:
                    found = (paid, sub, rc)
                    break
            if found:
                paid, sub, rc = found
                rows += f"<tr><td>{s:,}</td><td>{html.escape(r['name'])} {html.escape(rc['plan'])}</td><td>{paid:,} paid readers (${paid*price:,.0f}/mo revenue)</td><td>{money(sub)} vs {money(rc['total'])}</td></tr>"
            else:
                rows += f"<tr><td>{s:,}</td><td>{html.escape(r['name'])}</td><td>Never within this list size</td><td>–</td></tr>"
    body = f"""
<h1>Substack fees: when does the 10% cut cost more than a flat plan?</h1>
<p class="lede">Substack is free until you charge readers, then keeps 10% of paid-subscription revenue on top of card fees. Flat-price platforms with a 0% cut (beehiiv Lite/Pro, Ghost Publisher) cost money every month but take nothing extra. This page finds the break-even point.</p>
{disclosure_box('')}
<h2>Break-even at ${price}/month per paid subscriber, yearly billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Total list</th><th>Compared with</th><th>Substack becomes more expensive at</th><th>Monthly cost at that point</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="fine">Both sides include Stripe's standard {DATA['processing']['stripe_pct']}% + ${DATA['processing']['stripe_fixed']:.2f} per payment, so the difference is Substack's 10% against the flat plan price. Prices verified {DATA['verified_on']}.</p>
<h2>How to read this</h2>
<p>The rule of thumb: Substack's cut overtakes a flat plan once 10% of your paid revenue is bigger than that plan's monthly price. At $8 per reader, every 10 paid subscribers adds $8 a month to Substack's take. A $49 plan is overtaken at around 62 paid readers.</p>
<p>Price isn't the only factor. Substack's network can bring readers, and moving paid subscribers off a platform later can mean asking them to re-subscribe. If you expect to charge readers within a year, run your own numbers in the <a href="index.html">calculator</a> before you start.</p>
<p>Only weighing Substack against beehiiv? See <a href="substack-vs-beehiiv-cost.html">Substack vs beehiiv cost</a>, with break-even points at $5, $8 and $10 a month for every beehiiv Lite tier. Against Kit, whose free plan also allows paid subscriptions: <a href="kit-vs-substack-cost.html">Kit vs Substack cost</a>.</p>
"""
    pages.append(("substack-fees.html", "Substack Fees vs beehiiv and Ghost: Break-even Calculator",
                  "When does Substack's 10% cut cost more than a flat beehiiv or Ghost plan? Break-even points by list size, using prices verified " + DATA["verified_on"] + ".", body, None))

    # ---- guide
    body = f"""
<h1>How to choose your first newsletter platform: a 6-question checklist</h1>
<p class="lede">Most "best newsletter platform" lists rank tools. This checklist helps you decide which one fits <em>your</em> plans before you put your first subscriber on it. It uses only the prices and limits we verified on {DATA['verified_on']}.</p>
{disclosure_box('../')}
<h2>1. How many subscribers do you expect in 12 months?</h2>
<p>Be honest: most first newsletters stay under 1,000 for their first year. If that's you, a free plan covers it on Kit (up to 10,000), beehiiv (2,500) or systeme.io (2,000). MailerLite's free plan stops at 250 and Buttondown's at 100.</p>
<h2>2. Will you charge readers?</h2>
<p>If yes, the free plans that allow it are Substack (10% cut), Kit (3.5% + $0.30 per transaction) and systeme.io (0% platform fee). beehiiv and Ghost need a paid plan for paid subscriptions, but take 0%. See <a href="../substack-fees.html">the break-even table</a>.</p>
<h2>3. Do you need automations (welcome sequences, tagging)?</h2>
<p>Kit's free plan doesn't include visual automations; its Creator plan does. beehiiv lists automations from its Lite plan. Decide whether a welcome sequence matters on day one or can wait.</p>
<h2>4. Is the newsletter the product, or does it support another business?</h2>
<p>If the newsletter <em>is</em> the product, publishing-first tools (Substack, beehiiv, Ghost) give you a website and archive. If it supports courses, coaching or products, an all-in-one tool like Kit or systeme.io may save you a second subscription.</p>
<h2>5. What will it cost when you succeed?</h2>
<p>Put your 12-month subscriber goal into the <a href="../index.html">cost calculator</a>, not today's number. A platform that's free now can cost $100+ a month at 10,000 subscribers. Each platform's price at every list size: {", ".join(f'<a href="../{h}">{html.escape(t)}</a>' for h, t in FOOTER_GUIDES)}.</p>
<h2>6. How hard would it be to leave?</h2>
<p>Exporting a free subscriber list is usually simple. Moving <em>paid</em> subscribers can be harder because payment setups differ between platforms. If you plan to charge, pick the platform you'd be happy to stay on.</p>
<h2>Quick picks by situation</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Your situation</th><th>Worth a look first</th><th>Why</th></tr></thead><tbody>
<tr><td>Free newsletter, want the most room before paying</td><td>{platform_link(P['kit'])}</td><td>Free up to 10,000 subscribers</td></tr>
<tr><td>Want to charge readers with no monthly bill</td><td>{platform_link(P['substack'])}</td><td>$0 to start, 10% of paid revenue</td></tr>
<tr><td>Plan to grow a paid newsletter past ~60 paying readers</td><td>{platform_link(P['beehiiv'])} or {platform_link(P['ghost'])}</td><td>0% cut on paid plans</td></tr>
<tr><td>Newsletter plus a course or digital product</td><td>{platform_link(P['systemeio'])}</td><td>Free up to 2,000 contacts, 0% platform fee</td></tr>
<tr><td>Small, simple, low-cost list</td><td>{platform_link(P['mailerlite'])}</td><td>Comfort from $10.80/mo (500 subs, yearly)</td></tr>
</tbody></table></div>
{hands_on_line([q["id"] for q in DATA["platforms"]], "../", "this guide", " and limits")}
"""
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": "How to choose your first newsletter platform: a 6-question checklist",
          "dateModified": DATA["verified_on"], "datePublished": DATA["verified_on"], "author": {"@type": "Organization", "name": SITE_NAME}}
    pages.append(("guides/choose-your-first-newsletter-platform.html", "How to Choose Your First Newsletter Platform (6-Question Checklist)",
                  "A practical checklist for picking your first newsletter tool: list size, paid subscriptions, automations, cost at scale and switching risk.", body, ld))

    # ---- Kit vs beehiiv (all numbers computed from platforms.json)
    kit, bee = P["kit"], P["beehiiv"]
    kv_sizes = [1000, 2500, 5000, 10000, 15000, 25000, 50000]

    def cell(c):
        return f'{money(c["total"])}<small>{html.escape(c["plan"])}</small>' if "total" in c else "–"

    def winner(a, b):
        if "total" not in a or "total" not in b:
            return "–"
        if a["total"] == b["total"]:
            return "Same"
        return "Kit" if a["total"] < b["total"] else "beehiiv"

    def free_rows(billing):
        r = ""
        for s in kv_sizes:
            a, b = cost(kit, s, billing=billing), cost(bee, s, billing=billing)
            r += f"<tr><td>{s:,}</td><td>{cell(a)}</td><td>{cell(b)}</td><td>{winner(a, b)}</td></tr>"
        return r

    def plan_price(p, plan_name, s, idx):
        for pl in p["plans"]:
            if pl["name"] == plan_name:
                for t in pl["tiers"]:
                    if s <= t[0]:
                        return t[idx]
        return None

    pair_rows = ""
    for s in kv_sizes:
        vals = [plan_price(kit, "Creator", s, 1), plan_price(bee, "Lite", s, 1), plan_price(kit, "Pro", s, 1), plan_price(bee, "Pro", s, 1)]
        pair_rows += f"<tr><td>{s:,}</td>" + "".join(f"<td>{money(v) if v is not None else '–'}</td>" for v in vals) + "</tr>"

    kv_price, kv_share = 8, 0.05
    paid_rows = ""
    for s in kv_sizes:
        paid = int(s * kv_share)
        a, b = cost(kit, s, paid, kv_price), cost(bee, s, paid, kv_price)
        paid_rows += (f"<tr><td>{s:,}</td><td>{paid:,} (${paid*kv_price:,}/mo)</td>"
                      f"<td>{cell(a)}</td><td>{cell(b)}</td><td>{winner(a, b)}</td></tr>")

    kit_free = kit["free_plan"]["max_subscribers"]
    bee_free = bee["free_plan"]["max_subscribers"]
    kfm, pr = kit["fee_model"], DATA["processing"]
    # first list size (from beehiiv's tier boundaries) where beehiiv's cheapest paid-newsletter option beats Kit's at 5% paying
    flip = None
    for s in kv_sizes:
        paid = int(s * kv_share)
        a, b = cost(kit, s, paid, kv_price), cost(bee, s, paid, kv_price)
        if "total" in a and "total" in b and b["total"] < a["total"]:
            flip = (s, a, b)
            break
    flip_txt = "In our paid-newsletter example, Kit stays cheaper at every list size we have data for."
    if flip:
        flip_txt = f"In our paid-newsletter example, beehiiv is first the cheaper option at {flip[0]:,} subscribers ({money(flip[2]['total'])} vs {money(flip[1]['total'])} a month)."
    kit_pro_note = next((pl.get("monthly_factor_note", "") for pl in kit["plans"] if pl["name"] == "Pro"), "")
    body = f"""
<h1>Kit vs beehiiv: what each costs at every list size</h1>
<p class="lede">Kit and beehiiv are both popular with people starting a newsletter, but they price very differently. This page puts their published prices side by side at each list size, for a free newsletter and for one that charges readers. Prices verified on each vendor's pricing page on {DATA['verified_on']}.</p>
{disclosure_box('')}
<h2>The short version</h2>
<ul>
<li><strong>Free plans:</strong> Kit is free up to {kit_free:,} subscribers; beehiiv is free up to {bee_free:,}. Between those sizes, a free newsletter costs $0 on Kit but needs a paid beehiiv plan.</li>
<li><strong>Charging readers:</strong> Kit's free plan allows paid subscriptions with a {kfm['pct']}% + ${kfm['fixed']:.2f} transaction fee. beehiiv needs a paid plan (Lite or above) but takes a 0% cut, so you pay only Stripe's {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f}.</li>
<li>{flip_txt}</li>
</ul>

<h2>Free newsletter, yearly billing (monthly equivalent)</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(kit)}</th><th>{platform_link(bee)}</th><th>Cheaper</th></tr></thead><tbody>{free_rows('annual')}</tbody></table></div>

<h2>Free newsletter, month-to-month billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>Kit</th><th>beehiiv</th><th>Cheaper</th></tr></thead><tbody>{free_rows('monthly')}</tbody></table></div>
<p class="fine">The cheapest plan that holds the list is used for each platform. Month-to-month prices are read from each vendor's pricing page with yearly billing switched off.</p>

<h2>Plan against plan, yearly billing</h2>
<p>If you already know you want a paid plan (for example for automations or to remove branding), these are the entry and upper plans side by side:</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>Kit Creator</th><th>beehiiv Lite</th><th>Kit Pro</th><th>beehiiv Pro</th></tr></thead><tbody>{pair_rows}</tbody></table></div>
<p class="fine">{html.escape(kit_pro_note)} Plan features differ, so compare what each plan includes on the vendor's pricing page before choosing on price.</p>

<h2>Paid newsletter example: {int(kv_share*100)}% of readers pay ${kv_price}/month</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>Paying readers</th><th>Kit total / month</th><th>beehiiv total / month</th><th>Cheaper</th></tr></thead><tbody>{paid_rows}</tbody></table></div>
<p class="fine">Totals are plan price (yearly billing) plus fees on paid subscriptions: Kit's {kfm['pct']}% + ${kfm['fixed']:.2f} per transaction, or Stripe's standard {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} with beehiiv's 0% cut. One card payment per paying reader per month is assumed. Your own numbers will differ; try them in the <a href="index.html">cost calculator</a>.</p>

<h2>Things the price tables don't show</h2>
<ul>
<li>Kit's free plan has no visual automations; beehiiv's free plan has no paid subscriptions.</li>
<li>Kit sometimes runs a first-year discount on Pro. The tables use the standard price.</li>
<li>Both vendors change prices from time to time. Every change we find goes in the <a href="changelog.html">price change log</a>.</li>
</ul>
<p>Also compare: <a href="mailerlite-vs-kit-cost.html">MailerLite vs Kit cost</a>, <a href="ghost-vs-beehiiv-cost.html">Ghost(Pro) vs beehiiv cost</a>, <a href="mailerlite-vs-beehiiv-cost.html">MailerLite vs beehiiv cost</a>, <a href="kit-pricing.html">Kit pricing</a>, <a href="beehiiv-pricing.html">beehiiv pricing</a>.</p>
{hands_on_line(["kit", "beehiiv"], only=" and limits")}
"""
    pages.append(("kit-vs-beehiiv-cost.html", "Kit vs beehiiv Cost at Every List Size (" + DATA["verified_on"][:4] + ")",
                  "Kit vs beehiiv prices side by side from 1,000 to 50,000 subscribers, for free and paid newsletters, using prices verified " + DATA["verified_on"] + ".", body, None))

    # ---- MailerLite vs Kit (all numbers computed from platforms.json)
    ml = P["mailerlite"]
    mk_sizes = [500, 1000, 2500, 5000, 8000, 10000, 15000, 20000, 25000, 30000, 35000, 40000, 45000, 50000, 55000]
    mk_sizes = [s for s in mk_sizes if "total" in cost(ml, s) and "total" in cost(kit, s)]

    def mk_winner(a, b):
        if a["total"] == b["total"]:
            return "Same"
        return "MailerLite" if a["total"] < b["total"] else "Kit"

    def mk_rows(billing):
        r = ""
        for s in mk_sizes:
            a, b = cost(ml, s, billing=billing), cost(kit, s, billing=billing)
            r += f"<tr><td>{s:,}</td><td>{cell(a)}</td><td>{cell(b)}</td><td>{mk_winner(a, b)}</td></tr>"
        return r

    mk_y = [(s, cost(ml, s), cost(kit, s)) for s in mk_sizes]
    kit_free_sizes = [s for s, a, b in mk_y if b["total"] == 0]
    above = [(s, a, b) for s, a, b in mk_y if b["total"] > 0]
    ml_wins = [s for s, a, b in above if a["total"] < b["total"]]
    kit_wins = [s for s, a, b in above if b["total"] < a["total"]]
    gap = max(abs(a["total"] - b["total"]) for s, a, b in above) if above else 0
    ml_first = ml["plans"][0]
    mk_pair = ""
    for s in mk_sizes:
        vals = [plan_price(ml, "Comfort", s, 1), plan_price(kit, "Creator", s, 1), plan_price(ml, "Power", s, 1), plan_price(kit, "Pro", s, 1)]
        mk_pair += f"<tr><td>{s:,}</td>" + "".join(f"<td>{money(v) if v is not None else '–'}</td>" for v in vals) + "</tr>"
    def _and(xs):
        xs = list(xs)
        return "" if not xs else (xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1])
    above_txt = ""
    if above:
        above_txt = (f"<li><strong>Above {kit_free:,} subscribers</strong> both are paid and, with yearly billing, the prices are close (at most {money(gap)} a month apart in our table). "
                     f"The cheaper one switches with each vendor's price tiers (yearly billing; see the month-to-month table too): MailerLite at {_and(f'{s:,}' for s in ml_wins) or 'none'}; "
                     f"Kit at {_and(f'{s:,}' for s in kit_wins) or 'none'} subscribers.</li>")
    # FAQ answering the comparison queries people search ("mailerlite vs convertkit", "is mailerlite cheaper than kit"); text also feeds FAQPage JSON-LD
    _ml_free = ml["free_plan"]["max_subscribers"]
    _kc = next(pl for pl in kit["plans"] if pl["name"] == "Creator")
    def _save_range(pl):
        sv = [round((1 - t[1] / t[2]) * 100) for t in pl["tiers"] if t[2]]
        return f"{min(sv)}%" if min(sv) == max(sv) else f"{min(sv)}-{max(sv)}%"
    _mk_sizes_q = [s for s in (1000, 5000, 10000) if s in mk_sizes or ("total" in cost(ml, s) and "total" in cost(kit, s))]
    _mk_at = []
    for s in _mk_sizes_q:
        a, b = cost(ml, s), cost(kit, s)
        am, bm = cost(ml, s, billing="monthly"), cost(kit, s, billing="monthly")
        _mk_at.append(f"{s:,} subscribers: MailerLite {money(a['total'])}/month billed yearly ({money(am['total'])} month to month, {a['plan']}); Kit {money(b['total'])} ({money(bm['total'])} month to month, {b['plan']}).")
    mk_qa = [
        ("Is MailerLite cheaper than Kit (ConvertKit)?",
         f"It depends on list size. Up to {_ml_free:,} subscribers both are free. From {_ml_free + 1:,} to {kit_free:,}, Kit's free plan still covers the list while MailerLite's cheapest paid plan, {ml_first['name']}, starts at {money(ml_first['tiers'][0][1])}/month billed yearly. "
         + (f"Above {kit_free:,}, both are paid and the cheaper one changes with each vendor's tiers: with yearly billing, MailerLite is cheaper at {_and(f'{s:,}' for s in ml_wins) or 'none of our sizes'} and Kit at {_and(f'{s:,}' for s in kit_wins) or 'none of our sizes'} subscribers." if above else "")),
        ("How much do MailerLite and Kit cost for 1,000, 5,000 and 10,000 subscribers?",
         "Cheapest option for a free newsletter at each size. " + " ".join(_mk_at)),
        ("Which free plan is bigger, MailerLite or Kit?",
         f"Kit's. Kit: {kit['free_plan']['summary']} MailerLite: {ml['free_plan']['summary']}"),
        ("How much do I save paying yearly on MailerLite and Kit?",
         f"On MailerLite {ml_first['name']}, yearly billing costs about {_save_range(ml_first)} less than month to month. On Kit {_kc['name']}, about {_save_range(_kc)} less, depending on list size."),
        ("Can I run a paid newsletter on MailerLite or Kit?",
         f"Kit allows paid subscriptions on every plan, including Free, and charges {kfm['pct']}% + ${kfm['fixed']:.2f} per transaction. MailerLite's paid-newsletter costs aren't in our data yet, so this page compares free newsletters only."),
    ]
    mk_faq_html = "<h2>MailerLite vs Kit pricing FAQ</h2>\n" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in mk_qa)
    mk_ld = {"@context": "https://schema.org", "@type": "FAQPage",
             "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in mk_qa]}
    body = f"""
<h1>MailerLite vs Kit: what each costs at every list size</h1>
<p class="lede">MailerLite and Kit (formerly ConvertKit) are both email tools many people start a newsletter with. This page puts their published prices side by side from {mk_sizes[0]:,} to {mk_sizes[-1]:,} subscribers, using each vendor's own pricing page, checked on {DATA['verified_on']}.</p>
{disclosure_box('')}
<h2>The short version</h2>
<ul>
<li><strong>Up to {kit_free:,} subscribers:</strong> Kit's free plan covers the list, so a free newsletter costs $0 on Kit. MailerLite's free plan stops at {ml['free_plan']['max_subscribers']:,} subscribers; above that its cheapest plan is {html.escape(ml_first['name'])}, from {money(ml_first['tiers'][0][1])}/month billed yearly.</li>
{above_txt}
<li><strong>Charging readers:</strong> Kit allows paid subscriptions on every plan, including Free, with a {kfm['pct']}% + ${kfm['fixed']:.2f} transaction fee. MailerLite's paid-newsletter costs aren't in our data yet, so this page compares free newsletters only.</li>
<li><strong>Free plans aren't equal:</strong> Kit: {html.escape(kit['free_plan']['summary'])} MailerLite: {html.escape(ml['free_plan']['summary'])}</li>
</ul>

<h2>Free newsletter, yearly billing (monthly equivalent)</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(ml)}</th><th>{platform_link(kit)}</th><th>Cheaper</th></tr></thead><tbody>{mk_rows('annual')}</tbody></table></div>

<h2>Free newsletter, month-to-month billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>MailerLite</th><th>Kit</th><th>Cheaper</th></tr></thead><tbody>{mk_rows('monthly')}</tbody></table></div>
<p class="fine">The cheapest plan that holds the list is used for each platform. Both vendors price in tiers, so the subscriber counts above are tier limits: a list slightly over one moves to the next price.</p>

<h2>Plan against plan, yearly billing</h2>
<p>If you already know you want a paid plan (for example for automations), these are each vendor's two main plans side by side:</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>MailerLite Comfort</th><th>Kit Creator</th><th>MailerLite Power</th><th>Kit Pro</th></tr></thead><tbody>{mk_pair}</tbody></table></div>
<p class="fine">{html.escape(kit_pro_note)} Plan features differ, so compare what each plan includes on the vendor's pricing page before choosing on price.</p>
<div class="ctas">{cta(ml, DATA['verified_on'])}{cta(kit, DATA['verified_on'])}</div>

<h2>Things the price tables don't show</h2>
<ul>
<li>The free plans differ in more than list size: see each one's limits in the short version above, and on <a href="free-plans.html">free plans compared</a>.</li>
<li>Kit sometimes runs a first-year discount on Pro. The tables use the standard price.</li>
<li>Prices change from time to time. Every change we find goes in the <a href="changelog.html">price change log</a>.</li>
</ul>
{mk_faq_html}
<p>More detail: <a href="mailerlite-pricing.html">MailerLite pricing</a>, <a href="kit-pricing.html">Kit pricing</a>, <a href="kit-vs-beehiiv-cost.html">Kit vs beehiiv</a>, <a href="mailerlite-vs-beehiiv-cost.html">MailerLite vs beehiiv</a>, or run your own numbers in the <a href="index.html">cost calculator</a>.</p>
{hands_on_line(["mailerlite", "kit"], only=" and limits")}
"""
    _mk_big = next((x for x in mk_sizes if x > kit["free_plan"]["max_subscribers"]), mk_sizes[-1])
    _mk_ml, _mk_kit = cost(ml, _mk_big), cost(kit, _mk_big)
    _mk_desc = (f"How MailerLite compares to Kit (ConvertKit) on pricing: Kit's free plan holds up to {kit['free_plan']['max_subscribers']:,} subscribers, MailerLite's {ml['free_plan']['max_subscribers']:,}. "
                f"At {_mk_big:,} subscribers MailerLite {_mk_ml['plan']} is {money(_mk_ml['total'])}/month vs Kit {_mk_kit['plan']} {money(_mk_kit['total'])} (yearly). "
                f"Every list size to {mk_sizes[-1]:,}, verified {DATA['verified_on']}.")
    pages.append(("mailerlite-vs-kit-cost.html", "MailerLite vs Kit (ConvertKit) Pricing Compared at Every List Size (" + DATA["verified_on"][:4] + ")",
                  _mk_desc, body, mk_ld))

    # ---- generic two-platform cost comparison (all numbers computed from platforms.json)
    def pair_page(aid, bid, fname, sizes, plan_pairs, lede, extra_points, paid_share=0.05, paid_price=8, title=None, desc=None, extra_html="", jsonld=None):
        A, B = P[aid], P[bid]
        sizes = [s for s in sizes if "total" in cost(A, s) or "total" in cost(B, s)]

        def win(a, b):
            if "total" not in a or "total" not in b:
                return "–"
            if a["total"] == b["total"]:
                return "Same"
            return A["name"] if a["total"] < b["total"] else B["name"]

        def rows(billing):
            r = ""
            for s in sizes:
                a, b = cost(A, s, billing=billing), cost(B, s, billing=billing)
                r += f"<tr><td>{s:,}</td><td>{cell(a)}</td><td>{cell(b)}</td><td>{html.escape(win(a, b))}</td></tr>"
            return r

        def sizes_txt(xs):
            xs = [f"{s:,}" for s in xs]
            return "" if not xs else (xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1])

        yr = [(s, cost(A, s), cost(B, s)) for s in sizes]
        a_w = [s for s, a, b in yr if win(a, b) == A["name"]]
        b_w = [s for s, a, b in yr if win(a, b) == B["name"]]
        free_bits = []
        if a_w:
            free_bits.append(f"{html.escape(A['name'])} at {sizes_txt(a_w)}")
        if b_w:
            free_bits.append(f"{html.escape(B['name'])} at {sizes_txt(b_w)}")
        free_line = ("With yearly billing, the cheaper one for a free newsletter is " + "; ".join(free_bits) + " subscribers.") if free_bits else ""

        def fee_desc(p):
            fm = p["fee_model"]
            if fm["type"] == "own_processing":
                return f"{p['name']} charges {fm['pct']}% + ${fm['fixed']:.2f} per transaction"
            if fm["type"] == "stripe":
                return f"{p['name']} takes {fm['pct']:g}% (Stripe's {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment still applies)"
            return f"{p['name']}: {fm['label']}"

        def paid_plan_note(p):
            fp = p["free_plan"]
            if fp["paid_subscriptions"] and fp["max_subscribers"] != 0:
                return f"{p['name']} allows them on its free plan"
            names = [pl["name"] for pl in p["plans"] if pl["paid_subscriptions"]]
            return f"{p['name']} needs {' or '.join(names)} for them"

        def fees_both():
            fa, fb = A["fee_model"], B["fee_model"]
            if fa["type"] == fb["type"] == "stripe" and fa["pct"] == fb["pct"]:
                return f"Both take {fa['pct']:g}% of paid-subscription revenue; Stripe's {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment still applies"
            return f"{fee_desc(A)}; {fee_desc(B)}"

        comparable = A["fee_model"]["type"] != "not_compared" and B["fee_model"]["type"] != "not_compared"
        paid_html, paid_line = "", ""
        if comparable:
            pr_rows, pa_w, pb_w = "", [], []
            for s in sizes:
                n = int(s * paid_share)
                a, b = cost(A, s, n, paid_price), cost(B, s, n, paid_price)
                w = win(a, b)
                (pa_w if w == A["name"] else pb_w if w == B["name"] else []).append(s)
                pr_rows += f"<tr><td>{s:,}</td><td>{n:,} (${n*paid_price:,}/mo)</td><td>{cell(a)}</td><td>{cell(b)}</td><td>{html.escape(w)}</td></tr>"
            bits = []
            if pa_w:
                bits.append(f"{html.escape(A['name'])} at {sizes_txt(pa_w)}")
            if pb_w:
                bits.append(f"{html.escape(B['name'])} at {sizes_txt(pb_w)}")
            paid_line = (f"<li><strong>Charging readers:</strong> {html.escape(paid_plan_note(A))}; {html.escape(paid_plan_note(B))}. "
                         f"{html.escape(fees_both())}. In our example ({int(paid_share*100)}% of readers paying ${paid_price}/month), the cheaper one is "
                         + "; ".join(bits) + " subscribers.</li>")
            paid_html = f"""
<h2>Paid newsletter example: {int(paid_share*100)}% of readers pay ${paid_price}/month</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>Paying readers</th><th>{html.escape(A['name'])} total / month</th><th>{html.escape(B['name'])} total / month</th><th>Cheaper</th></tr></thead><tbody>{pr_rows}</tbody></table></div>
<p class="fine">Totals are the cheapest plan that allows paid subscriptions (yearly billing) plus fees. {html.escape(fees_both())}. One card payment per paying reader per month is assumed. Your own numbers will differ; try them in the <a href="index.html">cost calculator</a>.</p>
"""
        else:
            skip = [p["name"] for p in (A, B) if p["fee_model"]["type"] == "not_compared"]
            paid_line = f"<li><strong>Charging readers:</strong> {html.escape(' and '.join(skip))} paid-newsletter costs aren't in our data yet, so this page compares free newsletters only.</li>"

        pp_head = "".join(f"<th>{html.escape(P[pid]['name'])} {html.escape(pn)}</th>" for pid, pn in plan_pairs)
        pp_rows = ""
        for s in sizes:
            vals = [plan_price(P[pid], pn, s, 1) for pid, pn in plan_pairs]
            pp_rows += f"<tr><td>{s:,}</td>" + "".join(f"<td>{money(v) if v is not None else '–'}</td>" for v in vals) + "</tr>"
        notes = " ".join(html.escape(pl["monthly_factor_note"]) for p in (A, B) for pl in p["plans"] if pl.get("monthly_factor_note"))
        others = " · ".join(f'<a href="{f}">{html.escape(t)}</a>' for f, t in COMPARISONS if f != fname)
        guides = ", ".join(f'<a href="{g}">{html.escape(t)}</a>' for g, t in PRICING_GUIDES if g.split("-")[0] in (aid, bid))
        body = f"""
<h1>{html.escape(A['name'])} vs {html.escape(B['name'])}: what each costs at every list size</h1>
<p class="lede">{lede} Prices are from each vendor's own pricing page, checked on {DATA['verified_on']}.</p>
{disclosure_box('')}
<h2>The short version</h2>
<ul>
<li><strong>Free plans:</strong> {html.escape(A['name'])}: {html.escape(A['free_plan']['summary'])} {html.escape(B['name'])}: {html.escape(B['free_plan']['summary'])}</li>
<li><strong>Free newsletter:</strong> {free_line}</li>
{paid_line}
{"".join(f"<li>{x}</li>" for x in extra_points)}
</ul>

<h2>Free newsletter, yearly billing (monthly equivalent)</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(A)}</th><th>{platform_link(B)}</th><th>Cheaper</th></tr></thead><tbody>{rows('annual')}</tbody></table></div>

<h2>Free newsletter, month-to-month billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{html.escape(A['name'])}</th><th>{html.escape(B['name'])}</th><th>Cheaper</th></tr></thead><tbody>{rows('monthly')}</tbody></table></div>
<p class="fine">The cheapest plan that holds the list is used for each platform. "–" means no plan for that size in our data. Both vendors price in tiers, so a list slightly over a tier limit moves to the next price.</p>
{paid_html}
<h2>Plan against plan, yearly billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th>{pp_head}</tr></thead><tbody>{pp_rows}</tbody></table></div>
<p class="fine">{notes} Plan features differ, so compare what each plan includes on the vendor's pricing page before choosing on price.</p>
{extra_html}
<div class="ctas">{cta(A, DATA['verified_on'])}{cta(B, DATA['verified_on'])}</div>

<h2>Related</h2>
<p>Price guides: {guides}. Other comparisons: {others}. Or run your own numbers in the <a href="index.html">cost calculator</a>. Every price change we find goes in the <a href="changelog.html">price change log</a>.</p>
{hands_on_line([A["id"], B["id"]], only=" and limits")}
"""
        year = DATA["verified_on"][:4]
        pages.append((fname, title or f"{A['name']} vs {B['name']} Cost at Every List Size ({year})",
                      desc or f"{A['name']} vs {B['name']} prices side by side from {sizes[0]:,} to {sizes[-1]:,} subscribers, yearly and monthly, using prices verified {DATA['verified_on']}.",
                      body, jsonld))

    _gh, _bh = P["ghost"], P["beehiiv"]
    _gh_paid = [pl for pl in _gh["plans"] if pl["paid_subscriptions"]]
    _gh_nopaid = [pl["name"] for pl in _gh["plans"] if not pl["paid_subscriptions"]]
    pair_page("ghost", "beehiiv", "ghost-vs-beehiiv-cost.html",
              [1000, 2500, 5000, 10000, 25000, 50000, 100000],
              [("ghost", "Publisher"), ("beehiiv", "Lite"), ("ghost", "Business"), ("beehiiv", "Pro")],
              "Ghost(Pro) and beehiiv both take a 0% cut of paid subscriptions, so for a paid newsletter the difference comes down to the plan price at your list size. This page puts their published prices side by side, for a free newsletter and for one that charges readers.",
              [f"<strong>Members vs subscribers:</strong> Ghost(Pro) prices by members (free and paying sign-ups together); beehiiv prices by subscribers. Both count everyone on your list.",
               f"<strong>Ghost(Pro) Starter</strong> ({money(_gh['plans'][0]['tiers'][0][1])}/month billed yearly, up to {_gh['plans'][0]['tiers'][0][0]:,} members) is the cheapest Ghost(Pro) plan but doesn't include paid memberships; {' and '.join(html.escape(pl['name']) for pl in _gh_paid)} do. Ghost's pricing page shows Business at its {_gh_paid[-1]['tiers'][0][0]:,}-member price for smaller lists."],
              title="Ghost(Pro) vs beehiiv Cost for Free and Paid Newsletters (" + DATA["verified_on"][:4] + ")",
              desc="Ghost(Pro) vs beehiiv prices side by side from 1,000 to 100,000 subscribers, for free and paid newsletters (both take 0%), using prices verified " + DATA["verified_on"] + ".")

    _ml = P["mailerlite"]
    pair_page("mailerlite", "beehiiv", "mailerlite-vs-beehiiv-cost.html",
              [500, 1000, 2500, 5000, 10000, 25000, 50000, 100000],
              [("mailerlite", "Comfort"), ("beehiiv", "Lite"), ("mailerlite", "Power"), ("beehiiv", "Pro")],
              "MailerLite is an email marketing tool priced by subscribers; beehiiv is a newsletter platform with a website built in. This page puts their published prices side by side from 500 to 100,000 subscribers.",
              [f"<strong>Smallest paid plans:</strong> MailerLite {html.escape(_ml['plans'][0]['name'])} starts at {money(_ml['plans'][0]['tiers'][0][1])}/month billed yearly for up to {_ml['plans'][0]['tiers'][0][0]:,} subscribers; beehiiv {html.escape(_bh['plans'][0]['name'])} starts at {money(_bh['plans'][0]['tiers'][0][1])}/month billed yearly for up to {_bh['plans'][0]['tiers'][0][0]:,}."],
              title="MailerLite vs beehiiv Pricing Compared at Every List Size (" + DATA["verified_on"][:4] + ")")

    _kt, _sy = P["kit"], P["systemeio"]
    _sy_free = _sy["free_plan"]["max_subscribers"]
    _kt_free = _kt["free_plan"]["max_subscribers"]
    _sy_first = _sy["plans"][0]
    _sy_cap = max(t[0] for pl in _sy["plans"] for t in pl["tiers"])
    _sy_unl = next(pl for pl in _sy["plans"] if any(t[0] == _sy_cap for t in pl["tiers"]))
    _kt_cr = next(pl for pl in _kt["plans"] if pl["name"] == "Creator")
    _kt_next = next(t for t in _kt_cr["tiers"] if t[0] > _kt_free)
    pair_page("kit", "systemeio", "kit-vs-systemeio-cost.html",
              [1000, 2000, 2500, 5000, 10000, 15000, 25000, 50000],
              [("kit", "Creator"), ("kit", "Pro")] + [("systemeio", pl["name"]) for pl in _sy["plans"]],
              f"Kit (formerly ConvertKit) and systeme.io both let you charge readers on their free plans, but they price paid plans very differently: Kit steps up in subscriber tiers, while systeme.io has {len(_sy['plans'])} plans set by contact count, the largest with no cap in our data. This page puts their published prices side by side from 1,000 to 50,000 subscribers.",
              [f"<strong>Both free up to {_sy_free:,}:</strong> for a free newsletter, both cost $0 up to {_sy_free:,} subscribers. Past that, Kit's free plan continues to {_kt_free:,}, while systeme.io moves to {html.escape(_sy_first['name'])} ({money(_sy_first['tiers'][0][1])}/month billed yearly, up to {_sy_first['tiers'][0][0]:,} contacts).",
               f"<strong>Past Kit's free plan:</strong> Kit Creator is {money(_kt_next[1])}/month billed yearly up to {_kt_next[0]:,} subscribers and {money(_kt_cr['tiers'][-1][1])} up to {_kt_cr['tiers'][-1][0]:,} (the largest size in our data). systeme.io {html.escape(_sy_unl['name'])} stays at {money(_sy_unl['tiers'][0][1])}/month billed yearly, with no contact cap in our data.",
               "<strong>Contacts vs subscribers:</strong> systeme.io prices by contacts (everyone on your list); Kit prices by subscribers. This page treats the two numbers as the same.",
               f"<strong>systeme.io yearly prices</strong> are calculated from its \"2 months free\" offer on yearly billing."],
              title="Kit vs systeme.io Cost for Free and Paid Newsletters (" + DATA["verified_on"][:4] + ")",
              desc="Kit (ConvertKit) vs systeme.io prices side by side from 1,000 to 50,000 subscribers, for free and paid newsletters, yearly and monthly, using prices verified " + DATA["verified_on"] + ".")

    # ---- Substack vs beehiiv (all numbers computed from platforms.json)
    _sb, _bb = P["substack"], P["beehiiv"]
    _bb_lite = next(pl for pl in _bb["plans"] if pl["name"] == "Lite")
    _bb_free = _bb["free_plan"]["max_subscribers"]
    _cut = _sb["fee_model"]["pct"] - _bb["fee_model"]["pct"]
    _prices = (5, 8, 10)

    def _breakeven(s, price, billing="annual"):
        """Smallest number of paying readers at which Substack costs more than beehiiv (checked with cost())."""
        bc = cost(_bb, s, 1, price, billing=billing)
        if "total" not in bc:
            return None
        n = int(bc["base"] // (price * _cut / 100)) + 1
        while n > 1 and cost(_sb, s, n - 1, price)["total"] > cost(_bb, s, n - 1, price, billing=billing)["total"]:
            n -= 1
        while n <= s and not cost(_sb, s, n, price)["total"] > cost(_bb, s, n, price, billing=billing)["total"]:
            n += 1
        return n if n <= s else None

    _sb_sizes = [t[0] for t in _bb_lite["tiers"]]
    _be_rows = ""
    for s in _sb_sizes:
        bc = cost(_bb, s, 1, 8)
        cells = ""
        for pz in _prices:
            n = _breakeven(s, pz)
            cells += f"<td>{f'{n:,} paying ({n / s * 100:.1f}% of list)' if n else 'Never within this list size'}</td>"
        nm = _breakeven(s, 8, "monthly")
        _be_rows += f"<tr><td>{s:,}</td><td>{money(bc['base'])}<small>{html.escape(bc['plan'])}</small></td>{cells}<td>{f'{nm:,}' if nm else '–'}</td></tr>"
    _n1k, _n10k = _breakeven(1000, 8), _breakeven(10000, 8)
    _l1k, _l10k = cost(_bb, 1000, 1, 8)["base"], cost(_bb, 10000, 1, 8)["base"]
    _pr = DATA["processing"]
    _bb_over = cost(_bb, _bb_free + 1)
    _bb_over_cap = next(t[0] for pl in _bb["plans"] if pl["name"] == _bb_over["plan"] for t in pl["tiers"] if _bb_free + 1 <= t[0])
    _sb_qa = [
        ("Is Substack cheaper than beehiiv?",
         f"For a free newsletter, Substack is $0 at any list size; beehiiv is $0 up to {_bb_free:,} subscribers, and just above that its cheapest option is {_bb_over['plan']} at {money(_bb_over['total'])}/month billed yearly (up to {_bb_over_cap:,} subscribers). "
         f"For a paid newsletter, Substack keeps {_sb['fee_model']['pct']:g}% of paid-subscription revenue while beehiiv takes {_bb['fee_model']['pct']:g}% but needs a paid plan. "
         f"At $8 a month per reader, Substack becomes the more expensive option at {_n1k:,} paying readers on a 1,000-subscriber list and at {_n10k:,} paying readers on a 10,000-subscriber list (beehiiv {_bb_lite['name']}, yearly billing)."),
        ("How many paid subscribers before beehiiv costs less than Substack?",
         f"Once {_cut:g}% of your paid revenue is more than the beehiiv plan price. beehiiv {_bb_lite['name']} is {money(_l1k)}/month billed yearly up to 1,000 subscribers, so at $8 per reader that happens at {_n1k:,} paying readers. "
         f"Up to 10,000 subscribers {_bb_lite['name']} is {money(_l10k)}/month, so the point is {_n10k:,} paying readers. The table on this page gives the numbers at $5, $8 and $10 for every {_bb_lite['name']} tier."),
        ("Can I charge readers on beehiiv's free plan?",
         ("Yes." if _bb["free_plan"]["paid_subscriptions"] else
          f"No. beehiiv's free plan (up to {_bb_free:,} subscribers) doesn't include paid subscriptions. They start on {_bb_lite['name']}, from {money(_bb_lite['tiers'][0][1])}/month billed yearly ({money(_bb_lite['tiers'][0][2])} month to month).")),
        ("Do I still pay card fees on Substack and beehiiv?",
         f"Yes, on both. Stripe's standard {_pr['stripe_pct']}% + ${_pr['stripe_fixed']:.2f} per payment applies on each platform. Substack's {_sb['fee_model']['pct']:g}% is charged on top of that; beehiiv adds {_bb['fee_model']['pct']:g}%."),
    ]
    _sb_extra = f"""
<h2>Break-even: how many paying readers before Substack costs more</h2>
<p>Substack's {_sb['fee_model']['pct']:g}% cut grows with your revenue; beehiiv's plan price doesn't. This table shows the number of paying readers at which Substack's cut becomes bigger than the beehiiv plan you'd need (paid subscriptions need {html.escape(_bb_lite['name'])} or higher on beehiiv).</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>beehiiv plan<br><small>yearly billing</small></th><th>At $5/month</th><th>At $8/month</th><th>At $10/month</th><th>At $8, beehiiv billed monthly</th></tr></thead><tbody>{_be_rows}</tbody></table></div>
<p class="fine">Both sides include Stripe's standard {_pr['stripe_pct']}% + ${_pr['stripe_fixed']:.2f} per payment, so the difference is Substack's {_sb['fee_model']['pct']:g}% against the beehiiv plan price. One payment per paying reader per month is assumed; yearly reader plans and taxes are ignored. Below the break-even number, Substack costs less.</p>
<h2>Substack vs beehiiv cost FAQ</h2>
""" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in _sb_qa) + """
<h2>What the numbers leave out</h2>
<ul>
<li>Substack's network and recommendations can bring readers, and that isn't priced here. Neither are the extra features on beehiiv's paid plans: compare them on each vendor's site.</li>
<li>Moving paid subscribers between platforms later can be harder than moving a free list, so it's worth choosing with your 12-month plans in mind.</li>
<li>For Substack against Ghost(Pro) as well, see <a href="substack-fees.html">Substack fees vs flat-price plans</a>.</li>
</ul>
"""
    pair_page("substack", "beehiiv", "substack-vs-beehiiv-cost.html",
              [1000, 2500, 5000, 10000, 25000, 50000, 100000],
              [("beehiiv", "Lite"), ("beehiiv", "Pro")],
              f"Substack costs nothing until you charge readers, then keeps {_sb['fee_model']['pct']:g}% of paid-subscription revenue. beehiiv is free up to {_bb_free:,} subscribers and charges a monthly plan price above that or for paid subscriptions, but takes {_bb['fee_model']['pct']:g}%. This page shows which one costs less at your list size and revenue.",
              [f"<strong>Where the switch happens:</strong> at $8 a month per reader on beehiiv {html.escape(_bb_lite['name'])} (yearly billing), Substack costs more from {_n1k:,} paying readers on a 1,000-subscriber list and from {_n10k:,} on a 10,000-subscriber list. See the break-even table below."],
              title="Substack vs beehiiv Cost: Free and Paid Newsletters Compared (" + DATA["verified_on"][:4] + ")",
              desc=f"Substack's {_sb['fee_model']['pct']:g}% cut vs beehiiv's plan prices from 1,000 to 100,000 subscribers, with break-even points at $5, $8 and $10 per reader. Prices verified {DATA['verified_on']}.",
              extra_html=_sb_extra,
              jsonld={"@context": "https://schema.org", "@type": "FAQPage",
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _sb_qa]})

    # ---- Kit vs Substack (all numbers computed from platforms.json)
    _ks, _kk = P["substack"], P["kit"]
    _kfm, _sfm = _kk["fee_model"], _ks["fee_model"]
    _kfree = _kk["free_plan"]["max_subscribers"]

    def _per_payment(p, price):
        fm = p["fee_model"]
        if fm["type"] == "own_processing":
            return price * fm["pct"] / 100 + fm["fixed"]
        return price * (fm["pct"] + _pr["stripe_pct"]) / 100 + _pr["stripe_fixed"]

    _fee_rows = ""
    for pz in (5, 8, 10):
        fk, fs = _per_payment(_kk, pz), _per_payment(_ks, pz)
        _fee_rows += (f"<tr><td>${pz}</td><td>{money(fk)} (you keep {money(pz - fk)})</td><td>{money(fs)} (you keep {money(pz - fs)})</td>"
                      f"<td>{money((fs - fk) * 100)}</td></tr>")

    def _ks_flip(s, price):
        """Smallest number of paying readers at which Substack costs more than Kit's cheapest option (checked with cost())."""
        for n in range(1, s + 1):
            a, b = cost(_ks, s, n, price), cost(_kk, s, n, price)
            if "total" in b and a["total"] > b["total"]:
                return n
        return None

    _ks_sizes = [t[0] for t in next(pl for pl in _kk["plans"] if pl["name"] == "Creator")["tiers"] if t[0] > _kfree]
    _flip_rows = ""
    for s in _ks_sizes:
        kc = cost(_kk, s, 1, 8)
        n8 = _ks_flip(s, 8)
        _flip_rows += f"<tr><td>{s:,}</td><td>{money(kc['base'])}<small>{html.escape(kc['plan'])}</small></td><td>{f'{n8:,} paying ({n8 / s * 100:.1f}% of list)' if n8 else 'Never within this list size'}</td></tr>"
    _f8k, _f8s = _per_payment(_kk, 8), _per_payment(_ks, 8)
    _first_paid = _ks_sizes[0] if _ks_sizes else None
    _n_first = _ks_flip(_first_paid, 8) if _first_paid else None
    _kc_first = cost(_kk, _first_paid, 1, 8) if _first_paid else None
    _ks_qa = [
        ("Is Kit cheaper than Substack for a paid newsletter?",
         f"Up to {_kfree:,} subscribers, yes: both are free to use, and per payment Kit charges {_kfm['pct']}% + ${_kfm['fixed']:.2f}, while Substack takes {_sfm['pct']:g}% plus Stripe's {_pr['stripe_pct']}% + ${_pr['stripe_fixed']:.2f}. "
         f"On an $8 monthly payment that is about {money(_f8k)} on Kit against {money(_f8s)} on Substack. "
         + (f"Above {_kfree:,} subscribers Kit needs a paid plan ({_kc_first['plan']} from {money(_kc_first['base'])}/month billed yearly up to {_first_paid:,}), so Substack is cheaper until you have about {_n_first:,} paying readers at $8." if _n_first else "")),
        ("Can I charge readers on Kit's free plan?",
         f"Yes. {_kk['free_plan']['summary']} Paid subscriptions are allowed on it, with the {_kfm['pct']}% + ${_kfm['fixed']:.2f} transaction fee."),
        ("Does Kit's fee include card processing?",
         f"Yes. Kit's help center describes the {_kfm['pct']}% + ${_kfm['fixed']:.2f} per transaction as the only cost of selling through Kit, with no separate Stripe setup (the fixed part differs by currency). Substack's {_sfm['pct']:g}% is charged on top of Stripe's card fees."),
        ("What does Substack cost if my newsletter is free?",
         f"Nothing at any list size. Kit is also free up to {_kfree:,} subscribers; past that, a free newsletter costs nothing on Substack but needs a paid Kit plan."),
    ]
    _ks_extra = f"""
<h2>Fees on each reader payment</h2>
<p>Below {_kfree:,} subscribers neither platform charges a plan price, so the only cost of a paid newsletter is the fee taken from each payment:</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Reader pays / month</th><th>{platform_link(_kk)} fee</th><th>{platform_link(_ks)} fee</th><th>Extra Substack fees per 100 paying readers / month</th></tr></thead><tbody>{_fee_rows}</tbody></table></div>
<p class="fine">Kit: {_kfm['pct']}% + ${_kfm['fixed']:.2f} per transaction, which Kit's <a href="https://help.kit.com/en/articles/4199324-kit-commerce-overview-faqs" rel="noopener" target="_blank">help center</a> describes as the only cost per sale (USD; the fixed part differs by currency). Substack: {_sfm['pct']:g}% plus Stripe's standard {_pr['stripe_pct']}% + ${_pr['stripe_fixed']:.2f} per payment. One payment per paying reader per month; taxes and currency conversion ignored.</p>
<h2>Above {_kfree:,} subscribers: when Kit's plan price pays for itself</h2>
<p>Past Kit's free plan you pay for a Kit plan, so Substack can be cheaper until enough readers pay. At $8 a month per reader, Substack becomes the more expensive option at:</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Kit plan<br><small>yearly billing</small></th><th>Substack costs more from</th></tr></thead><tbody>{_flip_rows}</tbody></table></div>
<p class="fine">Both totals include each platform's fees on every payment, as in the table above. Below these numbers, Substack costs less.</p>
<h2>Kit vs Substack cost FAQ</h2>
""" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in _ks_qa) + """
<h2>What the numbers leave out</h2>
<ul>
<li>Substack's network and recommendations can bring readers, and that isn't priced here. Kit's plans include email marketing features such as automations on paid plans: compare features on each vendor's site.</li>
<li>Moving paid subscribers between platforms later can be harder than moving a free list.</li>
<li>For Substack against beehiiv or Ghost(Pro), see <a href="substack-vs-beehiiv-cost.html">Substack vs beehiiv cost</a> and <a href="substack-fees.html">Substack fees vs flat-price plans</a>.</li>
</ul>
"""
    pair_page("kit", "substack", "kit-vs-substack-cost.html",
              [1000, 5000, 10000, 15000, 25000, 55000],
              [("kit", "Creator"), ("kit", "Pro")],
              f"Kit (formerly ConvertKit) and Substack both let you charge readers without a monthly bill: Kit's free plan covers up to {_kfree:,} subscribers with a {_kfm['pct']}% + ${_kfm['fixed']:.2f} transaction fee, and Substack keeps {_sfm['pct']:g}% of paid revenue plus card fees. This page shows what each costs for a free and a paid newsletter.",
              [f"<strong>Per $8 payment:</strong> about {money(_f8k)} in fees on Kit against {money(_f8s)} on Substack, so on a paid newsletter under {_kfree:,} subscribers Kit costs less."],
              paid_share=0.05, paid_price=8,
              title="Kit vs Substack Cost: Fees for Free and Paid Newsletters (" + DATA["verified_on"][:4] + ")",
              desc=f"Kit (ConvertKit) vs Substack costs: Kit's {_kfm['pct']}% + ${_kfm['fixed']:.2f} fee vs Substack's {_sfm['pct']:g}% plus card fees, and when a paid Kit plan pays for itself above {_kfree:,} subscribers. Prices verified {DATA['verified_on']}.",
              extra_html=_ks_extra,
              jsonld={"@context": "https://schema.org", "@type": "FAQPage",
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _ks_qa]})

    def _flip(cheap_first, other, s, price):
        """Smallest number of paying readers at which `cheap_first` costs more than `other` (checked with cost())."""
        for n in range(1, s + 1):
            a, b = cost(cheap_first, s, n, price), cost(other, s, n, price)
            if "total" in a and "total" in b and a["total"] > b["total"]:
                return n
        return None

    def _faq_ld(qa):
        return {"@context": "https://schema.org", "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}

    # ---- Ghost(Pro) vs Kit (all numbers computed from platforms.json)
    _gk, _kg = P["ghost"], P["kit"]
    _gk_fm, _kg_fm = _gk["fee_model"], _kg["fee_model"]
    _kg_free = _kg["free_plan"]["max_subscribers"]
    _gk_start = next(pl for pl in _gk["plans"] if pl["name"] == "Starter")
    _gk_pub = next(pl for pl in _gk["plans"] if pl["name"] == "Publisher")
    _gk_paid = [pl["name"] for pl in _gk["plans"] if pl["paid_subscriptions"]]
    _gk_kit_max = max(t[0] for pl in _kg["plans"] for t in pl["tiers"])
    _gk_sizes = [t[0] for t in _gk_pub["tiers"] if t[0] <= _gk_kit_max]
    _gk_fee_rows = ""
    for pz in (5, 8, 10):
        fk, fg = _per_payment(_kg, pz), _per_payment(_gk, pz)
        _gk_fee_rows += f"<tr><td>${pz}</td><td>{money(fk)} (you keep {money(pz - fk)})</td><td>{money(fg)} (you keep {money(pz - fg)})</td><td>{money((fk - fg) * 100)}</td></tr>"
    _gk_flip_rows = ""
    _gk_flips = {}
    for s in _gk_sizes:
        gc, kc = cost(_gk, s, 1, 8), cost(_kg, s, 1, 8)
        n8 = _flip(_kg, _gk, s, 8)
        _gk_flips[s] = n8
        when = ("From the first paying reader" if n8 == 1 else f"{n8:,} paying ({n8 / s * 100:.1f}% of list)") if n8 else "Never within this list size"
        _gk_flip_rows += (f"<tr><td>{s:,}</td><td>{money(kc['base'])}<small>{html.escape(kc['plan'])}</small></td>"
                          f"<td>{money(gc['base'])}<small>{html.escape(gc['plan'])}</small></td><td>{when}</td></tr>")
    _gk_f8k, _gk_f8g = _per_payment(_kg, 8), _per_payment(_gk, 8)
    _gk_1k, _gk_10k = _gk_flips.get(1000), _gk_flips.get(10000)
    _gk_big = [s for s in _gk_sizes if s > _kg_free]
    _gk_big_txt = "; ".join(f"at {s:,}, Kit {cost(_kg, s)['plan']} is {money(cost(_kg, s)['total'])} and Ghost(Pro) {cost(_gk, s)['plan']} is {money(cost(_gk, s)['total'])}" for s in _gk_big)
    _gk_kit_big = sorted({t[0] for pl in _kg["plans"] for t in pl["tiers"] if t[0] > _kg_free})
    _gk_ghost_le = all("total" in cost(_gk, s, 1, 8) and cost(_gk, s, 1, 8)["base"] <= cost(_kg, s, 1, 8)["base"] for s in _gk_kit_big)
    _gk_qa = [
        ("Is Ghost(Pro) or Kit cheaper for a free newsletter?",
         f"Up to {_kg_free:,} subscribers, Kit: its free plan costs $0, while Ghost(Pro) has no free plan. Ghost(Pro)'s cheapest plan is Starter at {money(_gk_start['tiers'][0][1])}/month billed yearly for up to {_gk_start['tiers'][0][0]:,} members, and at {_kg_free:,} members Ghost(Pro) is {money(cost(_gk, _kg_free)['total'])}/month. "
         f"Above {_kg_free:,}, Kit needs a paid plan and the prices get close or flip (yearly billing): {_gk_big_txt}."),
        ("Which is cheaper for a paid newsletter, Ghost(Pro) or Kit?",
         (f"Kit's free plan allows paid subscriptions up to {_kg_free:,} subscribers with a {_kg_fm['pct']}% + ${_kg_fm['fixed']:.2f} fee per payment; Ghost(Pro) needs {' or '.join(_gk_paid)} and takes {_gk_fm['pct']:g}%, with Stripe's {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment. "
         f"On an $8 payment that is about {money(_gk_f8k)} on Kit against {money(_gk_f8g)} on Ghost(Pro). "
         + (f"At $8 per reader, Ghost(Pro) becomes the cheaper option at {_gk_1k:,} paying readers on a 1,000-member list and {_gk_10k:,} on a 10,000-member list. " if _gk_1k and _gk_10k else "")
         + (f"Above {_kg_free:,} subscribers, Ghost(Pro)'s cheapest paid plan costs the same or less than Kit's cheapest plan at every Kit tier in our data, and its per-payment fee is lower." if _gk_ghost_le and _gk_f8g < _gk_f8k else "")).strip()),
        ("Does Ghost(Pro) take a cut of paid memberships?",
         f"No. Ghost takes {_gk_fm['pct']:g}%; you pay Stripe's standard {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment. Kit charges {_kg_fm['pct']}% + ${_kg_fm['fixed']:.2f} per transaction, which Kit describes as covering card processing as well."),
        ("Can I charge readers on Ghost(Pro) Starter or Kit's free plan?",
         f"Not on Ghost(Pro) Starter: paid memberships need {' or '.join(_gk_paid)}, from {money(_gk_pub['tiers'][0][1])}/month billed yearly ({money(_gk_pub['tiers'][0][2])} month to month). Kit's free plan does allow paid subscriptions, up to {_kg_free:,} subscribers."),
    ]
    _gk_extra = f"""
<h2>Fees on each reader payment</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Reader pays / month</th><th>{platform_link(_kg)} fee</th><th>{platform_link(_gk)} fee</th><th>Extra Kit fees per 100 paying readers / month</th></tr></thead><tbody>{_gk_fee_rows}</tbody></table></div>
<p class="fine">Kit: {_kg_fm['pct']}% + ${_kg_fm['fixed']:.2f} per transaction (USD), which includes card processing. Ghost(Pro): {_gk_fm['pct']:g}% plus Stripe's standard {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment. One payment per paying reader per month; taxes and currency conversion ignored.</p>
<h2>When Ghost(Pro)'s plan price pays for itself</h2>
<p>Kit's fee per payment is higher, but up to {_kg_free:,} subscribers Kit has no plan price at all. This table shows the number of paying readers at $8 a month at which Kit becomes the more expensive option (cheapest plan that allows paid subscriptions on each, yearly billing):</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Members / subscribers up to</th><th>Kit plan</th><th>Ghost(Pro) plan</th><th>Kit costs more from</th></tr></thead><tbody>{_gk_flip_rows}</tbody></table></div>
<p class="fine">Both totals include each platform's fees on every payment. Below these numbers, Kit costs less. Kit's price tiers and Ghost(Pro)'s member tiers have different limits, so each row uses the cheapest plan on each that holds that many people.</p>
<h2>Ghost(Pro) vs Kit cost FAQ</h2>
""" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in _gk_qa) + """
<h2>What the numbers leave out</h2>
<ul>
<li>Ghost(Pro) is a publishing platform with a website and memberships; Kit is email marketing with landing pages and, on paid plans, automations. Compare features on each vendor's site before choosing on price.</li>
<li>Self-hosting Ghost is free software, but you pay for and run your own server, which isn't priced here.</li>
<li>Ghost(Pro) counts members (free and paying sign-ups together); Kit counts subscribers. This page treats the two numbers as the same.</li>
</ul>
"""
    pair_page("ghost", "kit", "ghost-vs-kit-cost.html",
              [1000, 2500, 5000, 10000, 15000, 25000, 50000],
              [("ghost", "Publisher"), ("kit", "Creator"), ("ghost", "Business"), ("kit", "Pro")],
              f"Kit (formerly ConvertKit) is free up to {_kg_free:,} subscribers, even for a paid newsletter, but takes {_kg_fm['pct']}% + ${_kg_fm['fixed']:.2f} of each payment. Ghost(Pro) has no free plan but takes {_gk_fm['pct']:g}% of paid memberships. This page shows which costs less at your list size, for a free and a paid newsletter.",
              [f"<strong>Up to {_kg_free:,}:</strong> Kit costs $0 for a free newsletter; Ghost(Pro) starts at {money(_gk_start['tiers'][0][1])}/month billed yearly (Starter, up to {_gk_start['tiers'][0][0]:,} members, no paid memberships).",
               f"<strong>Above {_kg_free:,}:</strong> {_gk_big_txt} (yearly billing, free newsletter)."],
              title="Ghost(Pro) vs Kit Cost for Free and Paid Newsletters (" + DATA["verified_on"][:4] + ")",
              desc=f"Ghost(Pro) vs Kit (ConvertKit) prices from 1,000 to 50,000 subscribers: Kit's free plan up to {_kg_free:,}, its {_kg_fm['pct']}% + ${_kg_fm['fixed']:.2f} fee vs Ghost's {_gk_fm['pct']:g}%, and when a Ghost(Pro) plan pays for itself. Prices verified {DATA['verified_on']}.",
              extra_html=_gk_extra, jsonld=_faq_ld(_gk_qa))

    # ---- beehiiv vs systeme.io (all numbers computed from platforms.json)
    _bs, _sb2 = P["beehiiv"], P["systemeio"]
    _bs_free, _sy_free2 = _bs["free_plan"]["max_subscribers"], _sb2["free_plan"]["max_subscribers"]
    _bs_lite = next(pl for pl in _bs["plans"] if pl["name"] == "Lite")
    _sy_first2 = _sb2["plans"][0]
    _sy_cap2 = max(t[0] for pl in _sb2["plans"] for t in pl["tiers"])
    _sy_unl2 = next(pl for pl in _sb2["plans"] if any(t[0] == _sy_cap2 for t in pl["tiers"]))
    _bs_sizes = [1000, 2000, 2500, 5000, 10000, 25000, 50000, 100000]
    _gap_rows = ""
    for s in _bs_sizes:
        bf, sf = cost(_bs, s), cost(_sb2, s)
        bp, sp = cost(_bs, s, 1, 8), cost(_sb2, s, 1, 8)
        _gap_rows += (f"<tr><td>{s:,}</td><td>{money(bf['total'])}<small>{html.escape(bf['plan'])}</small></td><td>{money(sf['total'])}<small>{html.escape(sf['plan'])}</small></td>"
                      f"<td>{money(bp['base'])}<small>{html.escape(bp['plan'])}</small></td><td>{money(sp['base'])}<small>{html.escape(sp['plan'])}</small></td>"
                      f"<td>{money((bp['base'] - sp['base']) * 12) if bp['base'] != sp['base'] else 'Same'}</td></tr>")
    _bs_win_free = [s for s in _bs_sizes if cost(_bs, s)["total"] < cost(_sb2, s)["total"]]
    _bs_above = sorted({t[0] for pl in _bs["plans"] for t in pl["tiers"] if t[0] > _bs_free} | {s for s in _bs_sizes if s > _bs_free})
    _bs_sy_all = all(cost(_sb2, s)["total"] < cost(_bs, s)["total"] for s in _bs_above if "total" in cost(_bs, s))
    _bs_qa = [
        ("Is systeme.io cheaper than beehiiv?",
         f"At most list sizes in our data, yes. Both are free up to {_sy_free2:,} subscribers. Between {_sy_free2 + 1:,} and {_bs_free:,}, beehiiv's free plan still covers a free newsletter while systeme.io moves to {_sy_first2['name']} ({money(_sy_first2['tiers'][0][1])}/month billed yearly). "
         + (f"Above {_bs_free:,}, systeme.io's plans cost less at every beehiiv tier in our data: for example" if _bs_sy_all else f"Above {_bs_free:,}, for example it's")
         + f" {money(cost(_sb2, 10000)['total'])} vs {money(cost(_bs, 10000)['total'])} a month at 10,000 subscribers, and {money(cost(_sb2, 50000)['total'])} vs {money(cost(_bs, 50000)['total'])} at 50,000 (yearly billing)."),
        ("Can I charge readers on the free plan of beehiiv or systeme.io?",
         f"On systeme.io, yes: its free plan (up to {_sy_free2:,} contacts) includes checkout and allows paid subscriptions. On beehiiv, no: paid subscriptions start on {_bs_lite['name']}, from {money(_bs_lite['tiers'][0][1])}/month billed yearly ({money(_bs_lite['tiers'][0][2])} month to month)."),
        ("Do beehiiv or systeme.io take a cut of paid subscriptions?",
         f"Neither: beehiiv takes {_bs['fee_model']['pct']:g}% and systeme.io {_sb2['fee_model']['pct']:g}%. Payment processor fees still apply on both (Stripe's standard rate is {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment), so for a paid newsletter the difference is the plan price."),
        ("What does each cost at 10,000 subscribers?",
         f"With yearly billing, beehiiv {cost(_bs, 10000)['plan']} is {money(cost(_bs, 10000)['total'])}/month ({money(cost(_bs, 10000, billing='monthly')['total'])} month to month) and systeme.io {cost(_sb2, 10000)['plan']} is {money(cost(_sb2, 10000)['total'])}/month ({money(cost(_sb2, 10000, billing='monthly')['total'])} month to month)."),
    ]
    _bs_extra = f"""
<h2>Monthly price at each list size, and the yearly gap for a paid newsletter</h2>
<p>Because both take {_bs['fee_model']['pct']:g}% of paid subscriptions, the processor fees are the same on both and the only difference is the plan price:</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>beehiiv, free newsletter</th><th>systeme.io, free newsletter</th><th>beehiiv, paid newsletter</th><th>systeme.io, paid newsletter</th><th>Paid: extra per year on beehiiv</th></tr></thead><tbody>{_gap_rows}</tbody></table></div>
<p class="fine">Monthly equivalent of yearly billing, cheapest plan that holds the list (and, for a paid newsletter, allows paid subscriptions). systeme.io yearly prices are calculated from its "2 months free" offer. Processor fees are left out because they're the same on both.</p>
<h2>beehiiv vs systeme.io cost FAQ</h2>
""" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in _bs_qa) + """
<h2>What the numbers leave out</h2>
<ul>
<li>systeme.io's plans also include funnels, courses and checkout; beehiiv is a newsletter platform with a website built in. Features differ, so compare them on each vendor's site before choosing on price.</li>
<li>Promotions aren't in the tables. For what beehiiv's offers actually save, see <a href="beehiiv-discount.html">beehiiv discount and promo codes</a>.</li>
<li>systeme.io prices by contacts (everyone on your list); beehiiv prices by subscribers. This page treats the two numbers as the same.</li>
</ul>
"""
    pair_page("beehiiv", "systemeio", "beehiiv-vs-systemeio-cost.html",
              _bs_sizes,
              [("beehiiv", "Lite"), ("beehiiv", "Pro")] + [("systemeio", pl["name"]) for pl in _sb2["plans"]],
              f"beehiiv is free up to {_bs_free:,} subscribers but needs a paid plan to charge readers; systeme.io is free up to {_sy_free2:,} contacts and allows paid subscriptions on that free plan. Neither takes a cut of paid subscriptions. This page puts their published prices side by side from 1,000 to 100,000 subscribers.",
              [f"<strong>Where beehiiv is cheaper:</strong> " + (f"a free newsletter of {_sy_free2 + 1:,} to {_bs_free:,} subscribers, which beehiiv's free plan still covers." if _bs_win_free else "nowhere in our data."),
               f"<strong>Large lists:</strong> systeme.io {html.escape(_sy_unl2['name'])} is {money(_sy_unl2['tiers'][0][1])}/month billed yearly with no contact cap in our data; beehiiv {html.escape(_bs_lite['name'])} rises to {money(_bs_lite['tiers'][-1][1])}/month at {_bs_lite['tiers'][-1][0]:,} subscribers.",
               "<strong>systeme.io yearly prices</strong> are calculated from its \"2 months free\" offer on yearly billing."],
              title="beehiiv vs systeme.io Cost for Free and Paid Newsletters (" + DATA["verified_on"][:4] + ")",
              desc=f"beehiiv vs systeme.io prices from 1,000 to 100,000 subscribers: free plan limits ({_bs_free:,} vs {_sy_free2:,}), which one lets you charge readers for free, and the yearly cost gap. Prices verified {DATA['verified_on']}.",
              extra_html=_bs_extra, jsonld=_faq_ld(_bs_qa))

    # ---- MailerLite vs systeme.io (queries: MailerLite and systeme.io pricing clusters; all numbers from platforms.json)
    _mx, _sx = P["mailerlite"], P["systemeio"]
    _mx_free, _sx_free = _mx["free_plan"]["max_subscribers"], _sx["free_plan"]["max_subscribers"]
    _mxd = _mx["discounts"]
    _mx_np, _mx_ap = _mxd["nonprofit_pct"], _mxd["annual_pct"]
    _sx_cap = max(t[0] for pl in _sx["plans"] for t in pl["tiers"])
    _sx_unl = next(pl for pl in _sx["plans"] if any(t[0] == _sx_cap for t in pl["tiers"]))
    _mx_comfort = next(pl for pl in _mx["plans"] if pl["name"] == "Comfort")
    _mx_top = max(t[0] for t in _mx_comfort["tiers"])
    _ms_sizes = [1000, 2000, 2500, 5000, 10000, 25000, 50000, 100000, 200000]
    _ms_rows, _ms_m_cheaper, _ms_np_cheaper = "", [], []
    for s in _ms_sizes:
        my, sy = cost(_mx, s), cost(_sx, s)
        mm = cost(_mx, s, billing="monthly")
        if "total" not in my or "total" not in sy or "total" not in mm:
            continue
        np_price = round(mm["total"] * (1 - _mx_np / 100), 2)
        gap = (my["total"] - sy["total"]) * 12
        if my["total"] < sy["total"]:
            _ms_m_cheaper.append(s)
        if np_price < sy["total"]:
            _ms_np_cheaper.append(s)
        _ms_rows += (f"<tr><td>{s:,}</td><td>{money(my['total'])}<small>{html.escape(my['plan'])}</small></td>"
                     f"<td>{money(np_price)}<small>{html.escape(mm['plan'])}, {_mx_np}% off</small></td>"
                     f"<td>{money(sy['total'])}<small>{html.escape(sy['plan'])}</small></td>"
                     f"<td>{('+' if gap > 0 else '−') + money(abs(gap))}</td></tr>")
    _ms_all_s_cheaper = all(cost(_sx, s)["total"] < cost(_mx, s)["total"] for s in _ms_sizes)
    _ms_c10 = cost(_mx, 10000)
    _ms_s10 = cost(_sx, 10000)
    _ms_sfirst = _sx["plans"][0]
    _ms_mover = cost(_mx, _mx_free + 1)
    _ms_qa = [
        ("Is systeme.io cheaper than MailerLite?",
         (f"For a free newsletter, systeme.io costs less than MailerLite at every list size we compared ({_ms_sizes[0]:,} to {_mx_top:,}), on yearly billing. "
          if not _ms_m_cheaper and _ms_all_s_cheaper else
          f"MailerLite is cheaper at {', '.join(f'{x:,}' for x in _ms_m_cheaper)} subscribers; systeme.io at the other sizes we compared. ")
         + f"At 10,000 subscribers, MailerLite {_ms_c10['plan']} is {money(_ms_c10['total'])}/month billed yearly and systeme.io {_ms_s10['plan']} is {money(_ms_s10['total'])}/month. "
         f"systeme.io counts contacts (everyone on your list), and its plans also include funnels, courses and checkout, while MailerLite is an email marketing tool, so compare features before choosing on price."),
        ("Which free plan holds more subscribers, MailerLite or systeme.io?",
         f"systeme.io. Its free plan holds up to {_sx_free:,} contacts; MailerLite's holds up to {_mx_free:,} subscribers. MailerLite: {_mx['free_plan']['summary']} systeme.io: {_sx['free_plan']['summary']}"),
        ("What does MailerLite cost once I pass its free plan?",
         f"Just above {_mx_free:,} subscribers, MailerLite's cheapest option is {_ms_mover['plan']} at {money(_ms_mover['total'])}/month billed yearly. "
         f"systeme.io stays free up to {_sx_free:,} contacts, then {_ms_sfirst['name']} is {money(_ms_sfirst['tiers'][0][1])}/month billed yearly ({money(_ms_sfirst['tiers'][0][2])} month to month) for up to {_ms_sfirst['tiers'][0][0]:,} contacts."),
        ("Does MailerLite's nonprofit discount make it cheaper than systeme.io?",
         f"MailerLite gives nonprofits {_mx_np}% off its paid plans, instead of the {_mx_ap}% annual discount (it applies one discount at a time). "
         + (f"In our comparison that makes MailerLite cheaper only at {', '.join(f'{x:,}' for x in _ms_np_cheaper)} subscribers." if _ms_np_cheaper else
            f"In our comparison ({_ms_sizes[0]:,} to {_mx_top:,} subscribers), MailerLite still costs more than systeme.io's cheapest option at every list size, even with that discount.")),
        ("Can I charge for a newsletter on either free plan?",
         f"systeme.io's free plan allows paid subscriptions, and systeme.io takes a {_sx['fee_model']['pct']:g}% transaction fee (payment processor fees still apply). "
         "MailerLite's paid-newsletter costs aren't in our data yet, so this page compares free newsletters only."),
    ]
    _ms_extra = f"""
<h2>What the difference adds up to in a year</h2>
<p>Cheapest option on each platform for a free newsletter. The last column is how much more (+) or less (−) MailerLite costs over 12 months on yearly billing. The nonprofit column uses MailerLite's {_mx_np}% nonprofit discount.</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(_mx)}<br><small>yearly billing</small></th><th>MailerLite<br><small>nonprofit price</small></th><th>{platform_link(_sx)}<br><small>yearly billing</small></th><th>MailerLite vs systeme.io<br><small>per year</small></th></tr></thead><tbody>{_ms_rows}</tbody></table></div>
<p class="fine">Monthly equivalents. Nonprofit prices are {_mx_np}% off MailerLite's month-to-month price, because MailerLite applies only one discount at a time and {_mx_np}% is the higher one; MailerLite's page doesn't say whether the nonprofit price is billed monthly or yearly. systeme.io's largest plan, {html.escape(_sx_unl['name'])}, has no contact cap in our data. More on MailerLite's discounts: <a href="mailerlite-discount.html">MailerLite discount and promo codes</a>.</p>
<h2>MailerLite vs systeme.io cost FAQ</h2>
""" + "".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n" for q, a in _ms_qa) + f"""
<h2>What the numbers leave out</h2>
<ul>
<li>systeme.io prices by contacts (everyone on your list); MailerLite prices by subscribers. This page treats the two numbers as the same.</li>
<li>systeme.io's plans include funnels, courses and checkout; MailerLite focuses on email marketing, with extra features on Power. What each plan includes is on <a href="{html.escape(_mx['pricing_url'])}" rel="noopener" target="_blank">MailerLite's</a> and <a href="{html.escape(_sx['pricing_url'])}" rel="noopener" target="_blank">systeme.io's</a> pricing pages.</li>
</ul>
"""
    pair_page("mailerlite", "systemeio", "mailerlite-vs-systemeio-cost.html",
              _ms_sizes,
              [("mailerlite", "Comfort"), ("mailerlite", "Power")] + [("systemeio", pl["name"]) for pl in _sx["plans"]],
              f"MailerLite prices in subscriber tiers, from a free plan for up to {_mx_free:,} subscribers up to {_mx_top:,} in our data. systeme.io has a free plan for up to {_sx_free:,} contacts and {len(_sx['plans'])} flat-price plans, the largest with no contact cap. This page puts their published prices side by side.",
              [f"<strong>Large lists:</strong> MailerLite Comfort rises to {money(_mx_comfort['tiers'][-1][1])}/month billed yearly at {_mx_top:,} subscribers; systeme.io {html.escape(_sx_unl['name'])} stays at {money(_sx_unl['tiers'][0][1])}/month billed yearly.",
               f"<strong>Discounts:</strong> MailerLite takes {_mx_ap}% off for yearly billing, or {_mx_np}% for nonprofits (one discount at a time). systeme.io yearly prices are calculated from its \"2 months free\" offer."],
              title="MailerLite vs systeme.io Pricing Compared at Every List Size (" + DATA["verified_on"][:4] + ")",
              desc=f"MailerLite vs systeme.io prices from 1,000 to {_mx_top:,} subscribers: free plans ({_mx_free:,} vs {_sx_free:,}), yearly and monthly prices, the cost gap per year and MailerLite's {_mx_np}% nonprofit price. Verified {DATA['verified_on']}.",
              extra_html=_ms_extra, jsonld=_faq_ld(_ms_qa))

    # ---- single-platform pricing pages (all numbers from platforms.json)
    def tier_price(plan, s, idx):
        for t in plan["tiers"]:
            if s <= t[0]:
                return t[idx]
        return None

    def cheapest_other(p, s, billing="annual"):
        best = None
        for q in DATA["platforms"]:
            if q["id"] in (p["id"], "substack"):
                continue
            c = cost(q, s, billing=billing)
            if "total" in c and (best is None or c["total"] < best[1]["total"]):
                best = (q, c)
        return best

    def pricing_page(pid, fname, extra_note="", size_labels=None, unit="subscribers", title=None, desc=None, extra_related="", faq=False, extra_html="", extra_faq=None):
        size_labels = size_labels or {}
        p = P[pid]
        fp = p["free_plan"]
        sizes = sorted({t[0] for pl in p["plans"] for t in pl["tiers"]})
        head = "".join(f"<th>{html.escape(pl['name'])}<br><small>yearly</small></th><th>{html.escape(pl['name'])}<br><small>monthly</small></th>" for pl in p["plans"])
        rows = ""
        for s in sizes:
            cells = ""
            for pl in p["plans"]:
                y, m = tier_price(pl, s, 1), tier_price(pl, s, 2)
                cells += f"<td>{money(y) if y is not None else '–'}</td><td>{money(m) if m is not None else '–'}</td>"
            rows += f"<tr><td>{html.escape(size_labels.get(s, f'{s:,}'))}</td>{cells}</tr>"
        entry = p["plans"][0]
        e_y, e_m = entry["tiers"][0][1], entry["tiers"][0][2]
        savings = [round((1 - t[1] / t[2]) * 100) for t in entry["tiers"] if t[2]]
        save_txt = f"{min(savings)}%" if min(savings) == max(savings) else f"{min(savings)}-{max(savings)}%"
        fm = p["fee_model"]
        pr = DATA["processing"]
        if fm["type"] == "own_processing":
            fee_txt = f"{p['name']} charges {fm['pct']}% + ${fm['fixed']:.2f} per transaction on paid subscriptions."
        elif fm["type"] == "stripe":
            fee_txt = f"{p['name']} takes {fm['pct']:g}% of paid-subscription revenue; Stripe's standard {pr['stripe_pct']}% + ${pr['stripe_fixed']:.2f} per payment still applies."
        else:
            fee_txt = html.escape(fm["label"]) + "."
        # what each step up costs, and the cheapest alternative at the same size
        cmp_sizes = [s for s in [1000, 5000, 10000, 25000, 50000, 100000] if "total" in cost(p, s)]
        cmp_rows = ""
        for s in cmp_sizes:
            c = cost(p, s)
            o = cheapest_other(p, s)
            other = f"{html.escape(o[0]['name'])} {html.escape(o[1]['plan'])}: {money(o[1]['total'])}" if o else "–"
            cmp_rows += f"<tr><td>{s:,}</td><td>{money(c['total'])}<small>{html.escape(c['plan'])}</small></td><td>{other}</td></tr>"
        notes = " ".join(html.escape(pl["monthly_factor_note"]) for pl in p["plans"] if pl.get("monthly_factor_note"))
        if p.get("annual_note"):
            notes += " " + html.escape(p["annual_note"])
        year = DATA["verified_on"][:4]
        plan_names = ", ".join(pl["name"] for pl in p["plans"])
        fm_name = f" (formerly {p['formerly']})" if p.get("formerly") else ""
        if fp["max_subscribers"] is None:
            q_free = "It's free at any list size."
        elif fp["max_subscribers"] == 0:
            q_free = f"There's no free plan."
        else:
            q_free = f"It's free up to {fp['max_subscribers']:,} {unit}."
        q_at = []
        for qs in (10000, 25000):
            qc = cost(p, qs)
            if "total" in qc:
                q_at.append(f"at {qs:,} {unit} the cheapest option is {money(qc['total'])}/month ({html.escape(qc['plan'])})")
        q_at_txt = (" With yearly billing, " + " and ".join(q_at) + ".") if q_at else ""
        answer = (f'<div class="answer"><p><strong>How much does {html.escape(p["name"])} cost?</strong> {q_free} '
                  f'Paid plans start at {money(e_y)}/month billed yearly ({money(e_m)} month to month) for up to {entry["tiers"][0][0]:,} {unit}.{q_at_txt}</p></div>')
        # optional FAQ: plain-text answers built only from platforms.json (same text feeds FAQPage JSON-LD)
        faq_html, faq_ld = "", None
        if faq:
            qa = []
            if fp["max_subscribers"] == 0:
                qa.append((f"Is {p['name']} free?", f"No. {fp['summary']}"))
            elif fp["max_subscribers"]:
                _paid_on_free = ("You can charge readers on the free plan." if fp["paid_subscriptions"] else
                                 ("Paid subscriptions need " + " or ".join(pl["name"] for pl in p["plans"] if pl["paid_subscriptions"]) + "." if fm["type"] != "not_compared" else ""))
                qa.append((f"Is {p['name']} free?", f"Yes, up to {fp['max_subscribers']:,} {unit}. {fp['summary']} {_paid_on_free}".strip()))
            def lbl(n):
                return size_labels.get(n, f"{n:,}")
            plan_bits = []
            if fp["max_subscribers"] not in (0,):
                plan_bits.append(f"Free: {fp['summary']}")
            for pl in p["plans"]:
                t0, tl = pl["tiers"][0], pl["tiers"][-1]
                if len(pl["tiers"]) == 1:
                    cap = f"with no {unit[:-1]} cap in our data" if t0[0] in size_labels else f"up to {lbl(t0[0])} {unit}"
                    plan_bits.append(f"{pl['name']}: {money(t0[1])}/month billed yearly ({money(t0[2])} month to month), {cap}.")
                else:
                    plan_bits.append(f"{pl['name']}: from {money(t0[1])}/month billed yearly ({money(t0[2])} month to month) for up to {lbl(t0[0])} {unit}, rising to {money(tl[1])}/month billed yearly at {lbl(tl[0])} {unit}.")
            qa.append((f"What plans does {p['name']} have, and what does each cost?", " ".join(plan_bits)))
            size_bits = []
            for qs in (1000, 5000, 10000):
                cy, cm = cost(p, qs), cost(p, qs, billing="monthly")
                if "total" in cy and "total" in cm and cy["total"] == 0 and cm["total"] == 0:
                    size_bits.append(f"{qs:,} {unit}: $0 on the {cy['plan']} plan.")
                elif "total" in cy and "total" in cm:
                    size_bits.append(f"{qs:,} {unit}: {money(cy['total'])}/month billed yearly ({cy['plan']}), or {money(cm['total'])} paying month to month ({cm['plan']}).")
            if size_bits:
                qa.append((f"How much is {p['name']} per month for 1,000, 5,000 and 10,000 {unit}?",
                           "Cheapest option at each size, for a free newsletter: " + " ".join(size_bits)))
            fmax = fp["max_subscribers"]
            if fmax:
                ny, nm = cost(p, fmax + 1), cost(p, fmax + 1, billing="monthly")
                if "total" in ny and "total" in nm:
                    nxt = next(t[0] for pl in p["plans"] if pl["name"] == ny["plan"] for t in pl["tiers"] if fmax + 1 <= t[0])
                    qa.append((f"What happens when I go over {p['name']}'s free plan limit?",
                               f"The free plan holds up to {fmax:,} {unit}. Above that, the cheapest plan is {ny['plan']} at {money(ny['total'])}/month billed yearly ({money(nm['total'])} month to month), which covers up to {lbl(nxt)} {unit}. Smaller paid tiers exist, but they don't hold more {unit} than the free plan."
                               if any(pl["tiers"][0][0] <= fmax for pl in p["plans"]) else
                               f"The free plan holds up to {fmax:,} {unit}. Above that, the cheapest plan is {ny['plan']} at {money(ny['total'])}/month billed yearly ({money(nm['total'])} month to month), which covers up to {lbl(nxt)} {unit}."))
            yr_txt = f"Yes. On the {entry['name']} plan, paying yearly costs about {save_txt} less than paying month to month" + (", depending on list size." if len(entry["tiers"]) > 1 else ".")
            if p.get("annual_note"):
                yr_txt += " " + p["annual_note"]
            qa.append((f"Is {p['name']} cheaper if I pay yearly?", yr_txt))
            if fm["type"] != "not_compared":
                ok_plans = (["Free"] if fp["paid_subscriptions"] and fp["max_subscribers"] != 0 else []) + [pl["name"] for pl in p["plans"] if pl["paid_subscriptions"]]
                no_plans = (["Free"] if not fp["paid_subscriptions"] and fp["max_subscribers"] != 0 else []) + [pl["name"] for pl in p["plans"] if not pl["paid_subscriptions"]]
                cheapest_paid = cost(p, 1000, 1, 8)
                pp_txt = f"Paid subscriptions are available on {', '.join(ok_plans[:-1]) + ' and ' + ok_plans[-1] if len(ok_plans) > 1 else ok_plans[0]}."
                if no_plans:
                    pp_txt += f" {' and '.join(no_plans)} {'does' if len(no_plans) == 1 else 'do'} not include them."
                if "total" in cheapest_paid:
                    pp_txt += (f" For a list of up to 1,000 {unit}, the cheapest way to charge readers is {cheapest_paid['plan']}"
                               + (f" at {money(cheapest_paid['base'])}/month billed yearly." if cheapest_paid["base"] else " at $0/month."))
                qa.append((f"Which {p['name']} plans let me charge for subscriptions?", pp_txt))
                if fm["type"] == "own_processing":
                    ex = 8 * fm["pct"] / 100 + fm["fixed"]
                else:
                    ex = 8 * (fm["pct"] + pr["stripe_pct"]) / 100 + pr["stripe_fixed"]
                qa.append((f"Does {p['name']} take a cut of paid newsletter revenue?",
                           fee_txt + f" Example: on one $8 monthly payment, that is about {money(ex)} in fees, so you keep about {money(8 - ex)}."))
            qa.extend(extra_faq or [])
            faq_html = "<h2>" + html.escape(p["name"]) + " pricing FAQ</h2>\n" + "".join(
                f'<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>\n' for q, a in qa)
            faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
        body = f"""
<h1>{html.escape(p['name'])}{html.escape(fm_name)} pricing explained: what you'll pay at every list size</h1>
<p class="lede">{html.escape(p['name'])} prices depend on how many {unit} you have and on whether you pay yearly or monthly. This page lists every price on {html.escape(p['name'])}'s own <a href="{html.escape(p['pricing_url'])}" rel="noopener" target="_blank">pricing page</a>, checked on {DATA['verified_on']}.</p>
{disclosure_box('')}
{answer}
{cta(p, DATA['verified_on'])}
<h2>The short version</h2>
<ul>
<li><strong>Free plan:</strong> {html.escape(fp['summary'])} {"You can charge readers on the free plan." if fp["paid_subscriptions"] else ("Paid subscriptions need a paid plan." if fm["type"] != "not_compared" else "")}</li>
<li><strong>Paid plans:</strong> {html.escape(plan_names)}. The cheapest starts at {money(e_y)}/month billed yearly ({money(e_m)} month to month) for up to {entry['tiers'][0][0]:,} {unit}.</li>
<li><strong>Yearly billing</strong> saves about {save_txt} on the {html.escape(entry['name'])} plan, depending on list size.</li>
<li><strong>Paid newsletters:</strong> {fee_txt}</li>
</ul>
<h2>{html.escape(p['name'])} price by list size</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>{unit.capitalize()} up to</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
<p class="fine">"Yearly" is the monthly equivalent when billed yearly. "–" means that plan isn't offered at that size in our data. {notes} {extra_note}</p>
<h2>How {html.escape(p['name'])} compares at the same size</h2>
<p>For a free newsletter on yearly billing, here is {html.escape(p['name'])}'s cheapest option next to the cheapest option on any other platform we track (Substack excluded, since it's free until you charge):</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(p)}</th><th>Cheapest elsewhere</th></tr></thead><tbody>{cmp_rows}</tbody></table></div>
<p class="fine">Plans differ in features, so the cheapest price isn't automatically the best fit. Run your own numbers, including paid subscribers, in the <a href="index.html">cost calculator</a>.</p>
{extra_html}{faq_html}{cta(p, DATA['verified_on'])}
<h2>Related</h2>
<ul>
{"".join(f'<li><a href="{f}">{html.escape(t)} cost compared</a></li>' for f, t in COMPARISONS if f != "substack-fees.html" and p["id"] in f.replace("-cost.html", "").split("-vs-"))}
<li><a href="cheapest-newsletter-platform-1000-subscribers.html">Cheapest newsletter platform for 1,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-5000-subscribers.html">Cheapest newsletter platform for 5,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-10000-subscribers.html">Cheapest newsletter platform for 10,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-25000-subscribers.html">Cheapest newsletter platform for 25,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-50000-subscribers.html">Cheapest newsletter platform for 50,000 subscribers</a></li>
<li><a href="cheapest-newsletter-platform-100000-subscribers.html">Cheapest newsletter platform for 100,000 subscribers</a> (and what bigger lists cost)</li>
<li>Other price guides: {", ".join(f'<a href="{g}">{html.escape(t)}</a>' for g, t in PRICING_GUIDES if g != fname)}</li>
{extra_related}<li><a href="free-plans.html">Free plans compared</a></li>
<li><a href="changelog.html">Price change log</a></li>
</ul>
{test_section(p) or f"<p>We haven't run hands-on tests of {html.escape(p['name'])} yet, so this page covers published prices and limits only.</p>"}
"""
        pages.append((fname, title or f"{p['name']} Pricing {year}{fm_name}: Every Plan and List Size Explained",
                      desc or f"{p['name']}{fm_name} pricing at every subscriber count: free plan limit, {plan_names} prices on yearly and monthly billing, and paid-newsletter fees. Verified {DATA['verified_on']}.", body, faq_ld))

    _yr = DATA["verified_on"][:4]
    _kd = P["kit"].get("discounts") or {}
    _k_faq = []
    if _kd:
        _kc = P["kit"]["plans"][0]
        _kc1 = _kc["tiers"][0]
        _kc1_tot = dict((n, t) for n, t in _kc.get("annual_totals", []))[_kc1[0]]
        _k_faq = [
            ("Does Kit (ConvertKit) have a free trial?",
             f"Yes. Kit's pricing page offers a {_kd['trial_days']}-day free trial of the {' and '.join(pl['name'] for pl in P['kit']['plans'])} plans with no credit card required. When the trial ends you add a card to keep the paid plan, or stay on the free plan (up to {P['kit']['free_plan']['max_subscribers']:,} subscribers)."),
            ("Is there a Kit discount or coupon code?",
             f"{_kd['note']} The ways to pay less are annual billing (Kit labels it \"save {_kd['annual_pct_claim']}%\": {_kc['name']} at {_kc1[0]:,} subscribers is ${_kc1_tot:,} a year instead of {money(_kc1[2])} a month, saving ${_kc1[2] * 12 - _kc1_tot:,}) and the free plan. Details: Kit discount page on this site."),
            ("Can I get a refund from Kit?",
             f"Kit's pricing FAQ says it refunds monthly and annual plans within the first {_kd['refund_days']} days after you sign up."),
        ]
    pricing_page("kit", "kit-pricing.html",
                 title=f"Kit Pricing & Plans {_yr} (formerly ConvertKit): Free, Creator and Pro at Every List Size",
                 desc=f"How much Kit (ConvertKit) costs: free up to {P['kit']['free_plan']['max_subscribers']:,} subscribers, then " + "; ".join(f"{pl['name']} from {money(pl['tiers'][0][1])}/month billed yearly or {money(pl['tiers'][0][2])} billed monthly" for pl in P['kit']['plans']) + f", prices up to {max(t[0] for pl in P['kit']['plans'] for t in pl['tiers']):,} subscribers, and Kit's {P['kit']['fee_model']['pct']}% + ${P['kit']['fee_model']['fixed']:.2f} fee on payments. Verified {DATA['verified_on']}.", faq=True,
                 extra_faq=_k_faq, extra_related=('<li><a href="kit-discount.html">Kit (ConvertKit) discount, coupon and free trial: what actually lowers the price</a></li>\n' if _kd else ""))
    _bt = [t[0] for pl in P['beehiiv']['plans'] for t in pl['tiers']]
    pricing_page("beehiiv", "beehiiv-pricing.html",
                 title=f"beehiiv Pricing {_yr}: Free, Lite and Pro Plans and What Each Costs by List Size",
                 desc=f"How much beehiiv costs: free up to {P['beehiiv']['free_plan']['max_subscribers']:,} subscribers, then Lite and Pro prices from {min(_bt):,} to {max(_bt):,} subscribers on yearly and monthly billing, plus beehiiv's {P['beehiiv']['fee_model']['pct']:g}% cut on paid subscriptions. Verified {DATA['verified_on']}.",
                 extra_related='<li><a href="beehiiv-discount.html">beehiiv discount and promo codes: what actually lowers the price</a></li>\n', faq=True,
                 extra_faq=([("Does beehiiv have a Scale plan?",
                              f"Not on beehiiv's current pricing page. When we checked on {P['beehiiv']['plans_listed']['verified_on']}, it listed {', '.join(P['beehiiv']['plans_listed']['names'][:-1])} and {P['beehiiv']['plans_listed']['names'][-1]}, with no plan called Scale. "
                              + "If an older article mentions Scale, compare using today's plans: " + "; ".join(f"{pl['name']} starts at {money(pl['tiers'][0][1])}/month billed yearly ({money(pl['tiers'][0][2])} month to month) for up to {pl['tiers'][0][0]:,} subscribers" for pl in P['beehiiv']['plans']) + ".")]
                            if P['beehiiv'].get('plans_listed') else None))
    _ml = P["mailerlite"]
    _ml_top = max(t[0] for pl in _ml["plans"] for t in pl["tiers"])
    # MailerLite extras (queries "mailerlite pricing comparison", "mailerlite pricing plans", "mailerlite plans"):
    # every tracked platform at the same sizes, and what Power costs over Comfort. Numbers only from platforms.json.
    _mlc_sizes = [1000, 2500, 5000, 10000, 25000, 50000]
    _mlc_ref = 10000
    _mlc = []
    for q in DATA["platforms"]:
        if q["id"] == "substack":
            continue
        cs = [cost(q, s) for s in _mlc_sizes]
        ref = cost(q, _mlc_ref)
        _mlc.append((ref.get("total", float("inf")), q["name"].lower(), q, cs))
    _mlc.sort(key=lambda r: (r[0], r[1]))
    _mlc_rows = "".join(
        f"<tr><td>{('<strong>' + platform_link(q) + '</strong>') if q['id'] == 'mailerlite' else platform_link(q)}</td>"
        + "".join(f"<td>{money(c['total'])}<small>{html.escape(c['plan'])}</small></td>" if "total" in c else "<td>–</td>" for c in cs)
        + "</tr>" for _, _, q, cs in _mlc)
    _mlc_pos = [r[2]["id"] for r in _mlc].index("mailerlite") + 1
    _ml_c = next(pl for pl in _ml["plans"] if pl["name"] == "Comfort")
    _ml_p = next(pl for pl in _ml["plans"] if pl["name"] == "Power")
    _gap_rows, _gaps = "", []
    for gs in [1000, 5000, 10000, 25000, 50000, 100000, 150000, 200000]:
        cy, py = tier_price(_ml_c, gs, 1), tier_price(_ml_p, gs, 1)
        cm, pm = tier_price(_ml_c, gs, 2), tier_price(_ml_p, gs, 2)
        if None in (cy, py, cm, pm):
            continue
        _gaps.append(py - cy)
        _gap_rows += (f"<tr><td>{gs:,}</td><td>{money(cy)}</td><td>{money(py)}</td><td>+{money(py - cy)}/mo<small>+{money((py - cy) * 12)}/yr</small></td>"
                      f"<td>+{money(pm - cm)}/mo</td></tr>")
    _ml_extra = f"""
<h2>MailerLite pricing comparison: every platform at the same list size</h2>
<p>Cheapest plan on each platform for a free newsletter, billed yearly, sorted by the price at {_mlc_ref:,} subscribers. At {_mlc_ref:,} subscribers MailerLite is number {_mlc_pos} of {len(_mlc)} here.</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th>{"".join(f"<th>{s:,}</th>" for s in _mlc_sizes)}</tr></thead><tbody>{_mlc_rows}</tbody></table></div>
<p class="fine">Monthly equivalent of yearly billing; the plan name is under each price. "–" means no plan for that list size in our data. Substack isn't in the table because it's $0 at any size until you charge readers (then it takes {P['substack']['fee_model']['pct']:g}%). systeme.io counts contacts, not only subscribers. Side-by-side pages: <a href="mailerlite-vs-kit-cost.html">MailerLite vs Kit</a>, <a href="mailerlite-vs-beehiiv-cost.html">MailerLite vs beehiiv</a>.</p>
<h2>Comfort or Power: what the upgrade costs</h2>
<p>MailerLite has two paid plans. Power costs {money(min(_gaps))} to {money(max(_gaps))} a month more than Comfort on yearly billing at the list sizes below. What Power adds is listed on <a href="{html.escape(_ml['pricing_url'])}" rel="noopener" target="_blank">MailerLite's pricing page</a>.</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>Comfort<br><small>yearly</small></th><th>Power<br><small>yearly</small></th><th>Power costs more by<br><small>yearly billing</small></th><th>Gap<br><small>monthly billing</small></th></tr></thead><tbody>{_gap_rows}</tbody></table></div>
<p class="fine">"Yearly" is the monthly equivalent when billed yearly. For the 10% yearly discount and the 30% nonprofit discount, see <a href="mailerlite-discount.html">MailerLite discounts</a>.</p>
"""
    pricing_page("mailerlite", "mailerlite-pricing.html",
                 title=f"MailerLite Pricing {_yr}: Free, Comfort and Power Plans by Subscriber Count",
                 desc=f"MailerLite plans and prices: free up to {_ml['free_plan']['max_subscribers']:,} subscribers, then " + " and ".join(f"{pl['name']} from {money(pl['tiers'][0][1])}/month billed yearly ({money(pl['tiers'][0][2])} monthly)" for pl in _ml["plans"]) + f", with the price at every list size up to {_ml_top:,} subscribers. Verified {DATA['verified_on']}.",
                 extra_related='<li><a href="mailerlite-discount.html">MailerLite discount and promo codes: what actually lowers the price</a></li>\n', faq=True,
                 extra_html=_ml_extra)
    _g = P["ghost"]
    _g_nopaid = [pl["name"] for pl in _g["plans"] if not pl["paid_subscriptions"]]
    _g_paid = [pl["name"] for pl in _g["plans"] if pl["paid_subscriptions"]]
    _g_start = next(pl for pl in _g["plans"] if pl["name"] == "Starter")
    pricing_page("ghost", "ghost-pricing.html", title=f"Ghost Pro Pricing {_yr}: Ghost(Pro) Starter, Publisher and Business Plans by Member Count",
                 desc=f"What a Ghost(Pro) subscription costs per month from {min(t[0] for pl in P['ghost']['plans'] for t in pl['tiers']):,} to {max(t[0] for pl in P['ghost']['plans'] for t in pl['tiers']):,} members: Starter, Publisher and Business prices on yearly and monthly billing, and Ghost's {P['ghost']['fee_model']['pct']:g}% fee on paid memberships. Verified {DATA['verified_on']}.",
                 extra_note=
                 f"Starter is listed up to {_g_start['tiers'][-1][0]:,} members only. "
                 f"Paid memberships need {' or '.join(_g_paid)}; {', '.join(_g_nopaid)} does not include them. "
                 f"Ghost's pricing page shows the Business price below {_g['plans'][-1]['tiers'][0][0]:,} members at its {_g['plans'][-1]['tiers'][0][0]:,}-member rate. "
                 "Self-hosting Ghost is free software but you pay for and run your own server, which isn't priced here.", faq=True)

    _s = P["systemeio"]
    _s_cap = max(t[0] for pl in _s["plans"] for t in pl["tiers"])
    _s_unl = next(pl["name"] for pl in _s["plans"] if any(t[0] == _s_cap for t in pl["tiers"]))
    pricing_page("systemeio", "systemeio-pricing.html",
                 f"systeme.io prices by contacts (everyone on your list), not only newsletter subscribers. "
                 f"\"No limit\" is the {_s_unl} plan, which has no contact cap. "
                 "The free plan also includes funnels, courses and checkout, so you're not paying for email alone. "
                 "Payment processor fees still apply; the fee above assumes Stripe's standard US rate.",
                 size_labels={_s_cap: "No limit"}, unit="contacts", faq=True,
                 title=f"systeme.io Pricing & Plans {_yr}: Free, " + ", ".join(pl["name"] for pl in _s["plans"][:-1]) + f" and {_s['plans'][-1]['name']} Prices by Contact Count",
                 desc=f"How much systeme.io costs: free up to {_s['free_plan']['max_subscribers']:,} contacts, then "
                      + "; ".join(f"{pl['name']} {money(pl['tiers'][0][1])}/month billed yearly ({money(pl['tiers'][0][2])} monthly) "
                                  + ("with no contact cap" if pl["tiers"][0][0] == _s_cap else f"for up to {pl['tiers'][0][0]:,} contacts") for pl in _s["plans"])
                      + f". {_s['fee_model']['pct']}% systeme.io transaction fee (payment processor fees still apply). Verified {DATA['verified_on']}.")
    _bd = P["buttondown"]
    _bd_top = max(t[0] for pl in _bd["plans"] for t in pl["tiers"])
    pricing_page("buttondown", "buttondown-pricing.html",
                 title=f"Buttondown Pricing {_yr}: Free Plan and Every Paid Tier by Subscriber Count",
                 desc=f"What Buttondown costs per month: free up to {_bd['free_plan']['max_subscribers']:,} subscribers, then every tier up to {_bd_top:,} subscribers on yearly and monthly billing, with add-ons such as paid subscriptions priced separately. Verified {DATA['verified_on']}.",
                 faq=True)
    _eo = P["emailoctopus"]
    _eo_pro = _eo["plans"][0]
    _eo_top = max(t[0] for t in _eo_pro["tiers"])
    pricing_page("emailoctopus", "emailoctopus-pricing.html",
                 title=f"EmailOctopus Pricing {_yr}: Free Plan and Pro Cost at Every Subscriber Count",
                 desc=f"What EmailOctopus costs: free up to {_eo['free_plan']['max_subscribers']:,} subscribers, then Pro from {money(_eo_pro['tiers'][0][1])}/month billed yearly ({money(_eo_pro['tiers'][0][2])} monthly), with every tier up to {_eo_top:,} subscribers on yearly and monthly billing and the cheapest alternative at each size. Verified {DATA['verified_on']}.",
                 faq=True)

    # ---- beehiiv discounts (numbers from platforms.json: tiers, referral_offer, yearly_saving_claim)
    _b = P["beehiiv"]
    _ro = _b.get("referral_offer")
    _ys = _b.get("yearly_saving_claim")
    if _ro:
        _bf = _b["free_plan"]["max_subscribers"]
        _pct, _mon = _ro["discount_pct"], _ro["discount_months"]
        _lite = next(pl for pl in _b["plans"] if pl["name"] == "Lite")
        _show = [t for t in _lite["tiers"] if t[0] in (1000, 2500, 5000, 10000, 25000, 50000, 100000)]
        d_rows = ""
        for s_, y_, m_ in _show:
            yearly_save = (m_ - y_) * 12
            ref_save = m_ * _pct / 100 * _mon
            first_year_ref = m_ * 12 - ref_save
            d_rows += (f"<tr><td>{s_:,}</td><td>{money(m_)}</td><td>{money(y_)}</td>"
                       f"<td>{money(yearly_save)}</td><td>{money(ref_save)}</td><td>{money(first_year_ref)}</td><td>{money(y_ * 12)}</td></tr>")
        pro = next(pl for pl in _b["plans"] if pl["name"] == "Pro")
        p_rows = ""
        for s_, y_, m_ in [t for t in pro["tiers"] if t[0] in (1000, 10000, 25000, 100000)]:
            p_rows += f"<tr><td>{s_:,}</td><td>{money(m_)}</td><td>{money(y_)}</td><td>{money((m_ - y_) * 12)}</td><td>{money(m_ * _pct / 100 * _mon)}</td></tr>"
        alt_rows = ""
        for s_ in (5000, 10000, 25000, 50000):
            c = cost(_b, s_)
            o = cheapest_other(_b, s_)
            if "total" in c and o:
                alt_rows += f"<tr><td>{s_:,}</td><td>{money(c['total'])}<small>{html.escape(c['plan'])}</small></td><td>{html.escape(o[0]['name'])} {html.escape(o[1]['plan'])}: {money(o[1]['total'])}</td></tr>"
        l1 = _lite["tiers"][0]
        _yearly_wins = all((m_ - y_) * 12 > m_ * _pct / 100 * _mon for _, y_, m_ in _show)
        _cmp_txt = ("Over a full year, yearly billing saves more than the referral offer at every Lite list size below."
                    if _yearly_wins else "Which saves more depends on your list size; see the table below.")
        body = f"""
<h1>beehiiv discount, coupon and promo codes: what actually lowers the price</h1>
<p class="lede">People search for a beehiiv coupon before they upgrade. Here is what beehiiv's own pages offered when we checked on {html.escape(_ro['verified_on'])}, and how much each option saves at your list size. Every price comes from beehiiv's <a href="{html.escape(_b['pricing_url'])}" rel="noopener" target="_blank">pricing page</a>.</p>
{disclosure_box('')}
<div class="answer"><p><strong>Is there a beehiiv discount code?</strong> beehiiv's pricing page showed no coupon or promo code when we checked. The ways to pay less are: stay on the free plan (up to {_bf:,} subscribers), pay yearly, and the partner-referral offer: according to beehiiv's <a href="{html.escape(_ro['source'])}" rel="noopener" target="_blank">partner page</a>, customers referred through a partner link get a {_ro['trial_days']}-day trial and {_pct}% off their first {_mon} months. {_cmp_txt}</p></div>
<h2>The short version</h2>
<ul>
<li><strong>Free plan:</strong> {html.escape(_b['free_plan']['summary'])} If you're under {_bf:,} subscribers and don't charge readers, the cheapest beehiiv is $0.</li>
<li><strong>Yearly billing:</strong> {("beehiiv's pricing FAQ says: &ldquo;" + html.escape(_ys['text']) + "&rdquo;") if _ys else ''} On Lite at {l1[0]:,} subscribers that's {money(l1[1])}/month instead of {money(l1[2])}, or {money((l1[2] - l1[1]) * 12)} a year.</li>
<li><strong>Partner referral offer:</strong> {_pct}% off the first {_mon} months. On Lite at {l1[0]:,} subscribers, month to month, that's {money(l1[2] * _pct / 100 * _mon)} in total. {html.escape(_ro.get('note', ''))}</li>
<li><strong>Coupon sites:</strong> we only list offers shown on beehiiv's own pages. We can't vouch for codes posted elsewhere.</li>
</ul>
<h2>What each option saves on beehiiv Lite</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>Yearly billing (per month)</th><th>Yearly billing saves / year</th><th>Referral offer saves ({_pct}% &times; {_mon} months)</th><th>First year, monthly + referral offer</th><th>First year, yearly billing</th></tr></thead><tbody>{d_rows}</tbody></table></div>
<p class="fine">Referral savings are calculated on month-to-month prices, because beehiiv's partner page doesn't say whether the {_pct}% applies to yearly billing. Whether the offer can be combined with yearly billing isn't stated either. Taxes not included.</p>
<h2>Same numbers for beehiiv Pro</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>Yearly billing (per month)</th><th>Yearly billing saves / year</th><th>Referral offer saves</th></tr></thead><tbody>{p_rows}</tbody></table></div>
<h2>Is beehiiv the cheapest option at your size?</h2>
<p>A discount matters less than picking the right platform. For a free newsletter on yearly billing, here is beehiiv's cheapest plan next to the cheapest plan on any other platform we track (Substack excluded):</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(_b)}</th><th>Cheapest elsewhere</th></tr></thead><tbody>{alt_rows}</tbody></table></div>
<p class="fine">Plans differ in features, so the cheapest price isn't automatically the best fit. beehiiv takes {_b['fee_model']['pct']:g}% of paid-subscription revenue (Stripe fees still apply); for paid newsletters, run your numbers in the <a href="index.html">cost calculator</a>.</p>
{cta(_b, DATA['verified_on'])}
<p class="fine">Our beehiiv links are partner (affiliate) links, marked *. beehiiv's partner page says referred customers get the offer above; we haven't gone through beehiiv's checkout ourselves to confirm how it appears. If you'd rather not use our link, go to beehiiv's site directly: the prices on this page are the same either way.</p>
<h2>Related</h2>
<ul>
<li><a href="beehiiv-pricing.html">beehiiv pricing explained</a>: Free, Lite and Pro at every list size</li>
{"".join(f'<li><a href="{f}">{html.escape(t)} cost compared</a></li>' for f, t in COMPARISONS if "beehiiv" in f)}
<li><a href="mailerlite-discount.html">MailerLite discount and promo codes</a></li>
<li><a href="kit-discount.html">Kit (ConvertKit) discount, coupon and free trial</a></li>
<li><a href="free-plans.html">Free plans compared</a></li>
<li><a href="changelog.html">Price change log</a></li>
</ul>
{test_section(_b) or "<p>We haven't run hands-on tests of beehiiv yet, so this page covers published prices and beehiiv's published offers only.</p>"}
"""
        pages.append(("beehiiv-discount.html", f"beehiiv Discount, Coupon and Promo Codes ({DATA['verified_on'][:4]}): What Actually Saves Money",
                      f"No beehiiv promo code was shown on beehiiv's pricing page. What does save money: the free plan up to {_bf:,} subscribers, yearly billing, and beehiiv's {_pct}%-off-{_mon}-months partner referral offer, with the savings at each list size. Checked {_ro['verified_on']}.", body, None))

    # ---- MailerLite discounts (numbers from platforms.json: tiers and mailerlite.discounts)
    _ml = P["mailerlite"]
    _mld = _ml.get("discounts")
    if _mld:
        _mlf = _ml["free_plan"]["max_subscribers"]
        _np, _ap = _mld["nonprofit_pct"], _mld["annual_pct"]
        _mlc = next(pl for pl in _ml["plans"] if pl["name"] == "Comfort")
        _mlp = next(pl for pl in _ml["plans"] if pl["name"] == "Power")
        def _ml_rows(pl, sizes):
            r = ""
            for s_, y_, m_ in [t for t in pl["tiers"] if t[0] in sizes]:
                npm = m_ * (1 - _np / 100)
                r += (f"<tr><td>{s_:,}</td><td>{money(m_)}</td><td>{money(y_)}</td><td>{money((m_ - y_) * 12)}</td>"
                      f"<td>{money(npm)}</td><td>{money((m_ - npm) * 12)}</td></tr>")
            return r
        c_rows = _ml_rows(_mlc, (500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 200000))
        pw_rows = _ml_rows(_mlp, (1000, 5000, 10000, 25000, 50000, 100000))
        alt_rows = ""
        for s_ in (1000, 5000, 10000, 25000, 50000, 100000):
            c = cost(_ml, s_)
            o = cheapest_other(_ml, s_)
            if "total" in c and o:
                alt_rows += f"<tr><td>{s_:,}</td><td>{money(c['total'])}<small>{html.escape(c['plan'])}</small></td><td>{html.escape(o[0]['name'])} {html.escape(o[1]['plan'])}: {money(o[1]['total'])}</td></tr>"
        c1 = next(t for t in _mlc["tiers"] if t[0] == 1000)
        c10 = next(t for t in _mlc["tiers"] if t[0] == 10000)
        _ml_faq = [
            ("Is there a MailerLite promo code?",
             f"MailerLite's pricing page showed no promo or coupon code when we checked on {_mld['verified_on']}. {_mld['note']} The discounts MailerLite states on its pricing page are {_ap}% for annual billing and {_np}% for nonprofits."),
            ("How much does MailerLite's annual discount save?",
             f"Annual billing is {_ap}% cheaper. Comfort at {c1[0]:,} subscribers is {money(c1[1])}/month billed yearly instead of {money(c1[2])}, which saves {money((c1[2] - c1[1]) * 12)} a year; at {c10[0]:,} subscribers it's {money(c10[1])} instead of {money(c10[2])}, saving {money((c10[2] - c10[1]) * 12)} a year."),
            ("Does MailerLite have a nonprofit discount?",
             f"Yes. MailerLite says nonprofit organizations get {_np}% off its paid plans, after applying as a nonprofit and sending support a document that shows nonprofit status."),
            ("Can I combine MailerLite discounts?",
             f"No. MailerLite's pricing FAQ says it applies one discount at a time, whichever is highest. So a nonprofit gets {_np}% instead of the {_ap}% annual discount, not both."),
            ("Is MailerLite free?",
             f"Up to a point. {_ml['free_plan']['summary']} Above {_mlf:,} subscribers you need a paid plan (Comfort or Power)."),
        ]
        _ml_faq_html = "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in _ml_faq)
        _ml_faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _ml_faq]}
        body = f"""
<h1>MailerLite discounts and promo codes: what actually lowers the price</h1>
<p class="lede">Before you upgrade from MailerLite's free plan, here is every discount MailerLite's own pricing page stated when we checked on {html.escape(_mld['verified_on'])}, and how much each one saves at your list size. Every price comes from MailerLite's <a href="{html.escape(_ml['pricing_url'])}" rel="noopener" target="_blank">pricing page</a>.</p>
{disclosure_box('')}
<div class="answer"><p><strong>Is there a MailerLite discount code?</strong> MailerLite's pricing page showed no promo code when we checked. The ways to pay less are: stay on the free plan (up to {_mlf:,} subscribers), pay yearly ({_ap}% off), or, if you're a nonprofit, MailerLite's {_np}% nonprofit discount. MailerLite applies only one discount at a time, whichever is highest.</p></div>
<h2>The short version</h2>
<ul>
<li><strong>Free plan:</strong> {html.escape(_ml['free_plan']['summary'])} Under {_mlf:,} subscribers the cheapest MailerLite is $0.</li>
<li><strong>Annual billing ({_ap}% off):</strong> MailerLite's pricing FAQ says: &ldquo;{html.escape(_mld['annual_text'])}&rdquo; Comfort at {c1[0]:,} subscribers is {money(c1[1])}/month billed yearly instead of {money(c1[2])}.</li>
<li><strong>Nonprofits ({_np}% off):</strong> {html.escape(_mld['nonprofit_text'])}</li>
<li><strong>Promo codes:</strong> {html.escape(_mld['note'])} We only list offers shown on MailerLite's own pages; we can't vouch for codes posted elsewhere.</li>
</ul>
<h2>What each discount saves on MailerLite Comfort</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>Annual billing (per month)</th><th>Annual billing saves / year</th><th>Nonprofit price (per month, {_np}% off)</th><th>Nonprofit saves / year</th></tr></thead><tbody>{c_rows}</tbody></table></div>
<p class="fine">Nonprofit prices are calculated as {_np}% off the month-to-month price, because MailerLite applies only one discount at a time and the {_np}% is the higher one. MailerLite's page doesn't say whether the nonprofit price is billed monthly or yearly, so confirm with MailerLite. Taxes not included.</p>
<h2>Same numbers for MailerLite Power</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>Annual billing (per month)</th><th>Annual billing saves / year</th><th>Nonprofit price (per month)</th><th>Nonprofit saves / year</th></tr></thead><tbody>{pw_rows}</tbody></table></div>
<h2>Is MailerLite the cheapest option at your size?</h2>
<p>A discount matters less than picking the right platform. For a free newsletter on yearly billing, here is MailerLite's cheapest plan next to the cheapest plan on any other platform we track (Substack excluded):</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(_ml)}</th><th>Cheapest elsewhere</th></tr></thead><tbody>{alt_rows}</tbody></table></div>
<p class="fine">Plans differ in features, so the cheapest price isn't automatically the best fit. Every platform's price at any list size: <a href="index.html">cost calculator</a>.</p>
{cta(_ml, DATA['verified_on'])}
<h2>Questions</h2>
{_ml_faq_html}
<h2>Related</h2>
<ul>
<li><a href="mailerlite-pricing.html">MailerLite pricing explained</a>: Free, Comfort and Power at every list size</li>
{"".join(f'<li><a href="{f}">{html.escape(t)} cost compared</a></li>' for f, t in COMPARISONS if "mailerlite" in f)}
<li><a href="beehiiv-discount.html">beehiiv discount and promo codes</a></li>
<li><a href="kit-discount.html">Kit (ConvertKit) discount, coupon and free trial</a></li>
<li><a href="free-plans.html">Free plans compared</a></li>
<li><a href="changelog.html">Price change log</a></li>
</ul>
<p>We haven't run hands-on tests of MailerLite, so this page covers published prices and MailerLite's published discounts only.</p>
"""
        pages.append(("mailerlite-discount.html", f"MailerLite Discount and Promo Codes ({DATA['verified_on'][:4]}): {_ap}% Yearly, {_np}% Nonprofit, and What Each Saves",
                      f"No MailerLite promo code was shown on its pricing page. What does save money: the free plan up to {_mlf:,} subscribers, {_ap}% off with annual billing and {_np}% off for nonprofits (one discount at a time), with the savings at each list size. Checked {_mld['verified_on']}.", body, _ml_faq_ld))

    # ---- Kit discounts (numbers from platforms.json: kit tiers, annual_totals and kit.discounts)
    _k = P["kit"]
    _kdd = _k.get("discounts")
    if _kdd:
        _kf = _k["free_plan"]["max_subscribers"]
        _k_tot = {pl["name"]: dict((n, t) for n, t in pl.get("annual_totals", [])) for pl in _k["plans"]}
        def _k_rows(pl, sizes):
            r = ""
            for s_, y_, m_ in [t for t in pl["tiers"] if t[0] in sizes]:
                tot = _k_tot[pl["name"]].get(s_)
                if tot is None:
                    continue
                r += (f"<tr><td>{s_:,}</td><td>{money(m_)}</td><td>{money(m_ * 12)}</td><td>${tot:,}<small>{money(y_)}/mo</small></td>"
                      f"<td>${m_ * 12 - tot:,}</td></tr>")
            return r
        _kcr, _kpr = _k["plans"][0], _k["plans"][1]
        kc_rows = _k_rows(_kcr, (1000, 3000, 5000, 10000, 25000, 55000, 105000, 205000, 400000))
        kp_rows = _k_rows(_kpr, (1000, 5000, 10000, 25000, 105000, 400000))
        kc1 = _kcr["tiers"][0]
        kc1_tot = _k_tot[_kcr["name"]][kc1[0]]
        kc10 = next(t for t in _kcr["tiers"] if t[0] == 10000)
        kc10_tot = _k_tot[_kcr["name"]][10000]
        # after the free plan: first paid size above the free limit
        _kn = cost(_k, _kf + 1)
        _kn_m = cost(_k, _kf + 1, billing="monthly")
        alt_rows = ""
        for s_ in (1000, 5000, 10000, 15000, 25000, 50000, 100000):
            c = cost(_k, s_)
            o = cheapest_other(_k, s_)
            if "total" in c and o:
                alt_rows += f"<tr><td>{s_:,}</td><td>{money(c['total'])}<small>{html.escape(c['plan'])}</small></td><td>{html.escape(o[0]['name'])} {html.escape(o[1]['plan'])}: {money(o[1]['total'])}</td></tr>"
        _plan_and = " and ".join(pl["name"] for pl in _k["plans"])
        _k_faq = [
            ("Is there a Kit (ConvertKit) coupon or promo code?",
             f"{_kdd['note']} We only list offers shown on Kit's own pages. What does lower the price: the free plan (up to {_kf:,} subscribers), annual billing, and trying {_plan_and} free for {_kdd['trial_days']} days before paying."),
            ("How much does Kit's annual billing save?",
             f"Kit labels annual billing \"save {_kdd['annual_pct_claim']}%\". On its pricing page the yearly total is 10 months of the month-to-month price, so you get about two months free: {_kcr['name']} at {kc1[0]:,} subscribers is ${kc1_tot:,} a year instead of {money(kc1[2])} a month (${kc1[2] * 12:,} a year), saving ${kc1[2] * 12 - kc1_tot:,}; at {kc10[0]:,} subscribers it's ${kc10_tot:,} instead of ${kc10[2] * 12:,}, saving ${kc10[2] * 12 - kc10_tot:,}."),
            ("Does Kit have a free trial?",
             f"Yes. Kit's pricing FAQ says the free trial of {_plan_and} lasts {_kdd['trial_days']} days and needs no credit card to start. When it ends, you add a card to keep the paid plan or carry on with the free plan."),
            ("Can I get a refund from Kit?",
             f"Kit's pricing FAQ says it refunds monthly and annual plans within the first {_kdd['refund_days']} days after you sign up for your account."),
            ("Is Kit free?",
             f"Up to {_kf:,} subscribers. {_k['free_plan']['summary']} Above that, the cheapest plan is {_kn['plan']} at {money(_kn['total'])}/month billed yearly ({money(_kn_m['total'])} month to month)."
             if "total" in _kn and "total" in _kn_m else f"Up to {_kf:,} subscribers. {_k['free_plan']['summary']}"),
            ("Is ConvertKit the same as Kit?",
             f"Yes. {_k['name']} was formerly called {_k['formerly']}; the prices on this page are from {_k['pricing_url'].replace('https://', '')}."),
        ]
        _k_faq_html = "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in _k_faq)
        _k_faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _k_faq]}
        body = f"""
<h1>Kit (ConvertKit) discount, coupon and free trial: what actually lowers the price</h1>
<p class="lede">Before you pay for Kit, here is every way to pay less that Kit's own pricing page showed when we checked on {html.escape(_kdd['verified_on'])}, and how much each one saves at your list size. Every price comes from Kit's <a href="{html.escape(_k['pricing_url'])}" rel="noopener" target="_blank">pricing page</a>.</p>
{disclosure_box('')}
<div class="answer"><p><strong>Is there a Kit discount code?</strong> Kit's pricing page showed no coupon or promo code when we checked. The ways to pay less are: stay on the free plan (up to {_kf:,} subscribers), pay yearly (Kit says &ldquo;save {_kdd['annual_pct_claim']}%&rdquo;, which works out to about two months free), and use the {_kdd['trial_days']}-day free trial of {_plan_and} before you commit. Kit also refunds monthly and annual plans within {_kdd['refund_days']} days of sign-up.</p></div>
<h2>The short version</h2>
<ul>
<li><strong>Free plan:</strong> {html.escape(_k['free_plan']['summary'])} Under {_kf:,} subscribers the cheapest Kit is $0{", and you can still charge readers" if _k["free_plan"]["paid_subscriptions"] else ""}.</li>
<li><strong>Annual billing:</strong> {_kcr['name']} at {kc1[0]:,} subscribers is ${kc1_tot:,} a year instead of {money(kc1[2])} a month; Kit shows &ldquo;Save ${kc1[2] * 12 - kc1_tot:,} per year&rdquo;.</li>
<li><strong>Free trial:</strong> {_kdd['trial_days']} days of {_plan_and}, no credit card required to start.</li>
<li><strong>Refunds:</strong> within the first {_kdd['refund_days']} days, on monthly or annual plans, according to Kit's pricing FAQ.</li>
<li><strong>Promotions:</strong> Kit sometimes runs a first-year discount on Pro; none was shown when we checked. Coupon sites: we can't vouch for codes posted elsewhere.</li>
</ul>
<h2>What annual billing saves on Kit {html.escape(_kcr['name'])}</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>12 months, month to month</th><th>Billed annually (per month)</th><th>Annual billing saves / year</th></tr></thead><tbody>{kc_rows}</tbody></table></div>
<p class="fine">{html.escape(_kdd['annual_rule'])} Taxes not included. Every list size Kit lists, on both billings: <a href="kit-pricing.html">Kit pricing explained</a>.</p>
<h2>Same numbers for Kit {html.escape(_kpr['name'])}</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers up to</th><th>Monthly price</th><th>12 months, month to month</th><th>Billed annually (per month)</th><th>Annual billing saves / year</th></tr></thead><tbody>{kp_rows}</tbody></table></div>
<h2>Is Kit the cheapest option at your size?</h2>
<p>A discount matters less than picking the right platform. For a free newsletter on yearly billing, here is Kit's cheapest option next to the cheapest plan on any other platform we track (Substack excluded):</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Subscribers</th><th>{platform_link(_k)}</th><th>Cheapest elsewhere</th></tr></thead><tbody>{alt_rows}</tbody></table></div>
<p class="fine">Plans differ in features, so the cheapest price isn't automatically the best fit. Kit charges {_k['fee_model']['pct']}% + ${_k['fee_model']['fixed']:.2f} per transaction on paid subscriptions; for paid newsletters, run your numbers in the <a href="index.html">cost calculator</a>.</p>
{cta(_k, DATA['verified_on'])}
<p class="fine">Our Kit links are affiliate links, marked *. We don't know of any extra discount through our link, and the prices on this page are Kit's published prices either way. If you'd rather not use our link, go to Kit's site directly.</p>
<h2>Questions</h2>
{_k_faq_html}
<h2>Related</h2>
<ul>
<li><a href="kit-pricing.html">Kit pricing explained</a>: Free, Creator and Pro at every list size</li>
{"".join(f'<li><a href="{f}">{html.escape(t)} cost compared</a></li>' for f, t in COMPARISONS if f != "substack-fees.html" and "kit" in f.replace("-cost.html", "").split("-vs-"))}
<li><a href="beehiiv-discount.html">beehiiv discount and promo codes</a></li>
<li><a href="mailerlite-discount.html">MailerLite discount and promo codes</a></li>
<li><a href="free-plans.html">Free plans compared</a></li>
<li><a href="changelog.html">Price change log</a></li>
</ul>
{test_section(_k) or "<p>We haven't run hands-on tests of Kit yet, so this page covers published prices and Kit's published offers only.</p>"}
"""
        pages.append(("kit-discount.html", f"Kit (ConvertKit) Discount, Coupon and Free Trial ({DATA['verified_on'][:4]}): What Actually Saves Money",
                      f"No Kit coupon code was shown on Kit's pricing page. What does save money: the free plan up to {_kf:,} subscribers, annual billing (about two months free, e.g. ${kc1_tot:,} a year instead of {money(kc1[2])}/month) and the {_kdd['trial_days']}-day free trial, with the savings at each list size. Checked {_kdd['verified_on']}.", body, _k_faq_ld))

    # ---- cheapest at 10,000 subscribers
    def rank_rows(s, paid=0, price=0, billing="annual", include_substack=True):
        res = []
        for q in DATA["platforms"]:
            if not include_substack and q["id"] == "substack":
                continue
            c = cost(q, s, paid, price, billing)
            if "total" in c:
                res.append((q, c))
        res.sort(key=lambda r: (r[1]["total"], r[0]["name"].lower()))
        return res

    def rows_html(res, show_fees=False):
        out = ""
        for i, (q, c) in enumerate(res):
            fee = f"<td>{money(c['fees'])}</td>" if show_fees else ""
            out += f"<tr{' class=\"best\"' if c['total'] == res[0][1]['total'] else ''}><td>{platform_link(q)}</td><td>{html.escape(c['plan'])}</td><td>{money(c['base'])}</td>{fee}<td>{money(c['total'])}</td></tr>"
        return out

    def names_and(names):
        names = list(names)
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    def cheapest_page(S, over, paid_n, paid_price, lede, over_note, extra_html="", desc=None):
        free_y = rank_rows(S)
        free_m = rank_rows(S, billing="monthly")
        paid_y = rank_rows(S, paid_n, paid_price)
        over_y = rank_rows(over, include_substack=False)
        nosub = [r for r in free_y if r[0]["id"] != "substack"]
        low = nosub[0][1]["total"]
        tied = [r for r in nosub if r[1]["total"] == low]
        if low == 0:
            free_txt = (f"{names_and(html.escape(r[0]['name']) for r in tied)} "
                        f"{'all have free plans that hold' if len(tied) > 1 else 'has a free plan that holds'} {S:,} subscribers, so the cheapest price is $0 a month. "
                        "Substack is also $0 if you never charge.")
        else:
            free_txt = (f"{names_and(html.escape(r[0]['name'] + ' ' + r[1]['plan']) for r in tied)} "
                        f"{'are' if len(tied) > 1 else 'is'} cheapest at {money(low)}/month (Substack is also $0 if you never charge).")
        best_paid = paid_y[0]
        olow = over_y[0][1]["total"]
        otied = [r for r in over_y if r[1]["total"] == olow]
        over_txt = (f"{names_and(html.escape(r[0]['name'] + ' ' + r[1]['plan']) for r in otied)} at {money(olow)}/month")
        skipped_paid = [q["name"] for q in DATA["platforms"] if "skip" in cost(q, S, paid_n, paid_price)]
        free_m_nosub = [r for r in free_m if r[0]["id"] != "substack"]
        paid_free_plans = [r for r in paid_y if r[1]["plan"] == "Free" and r[0]["id"] != "substack"]
        body = f"""
<h1>Cheapest newsletter platform for {S:,} subscribers</h1>
<p class="lede">{lede} This page ranks every platform we track by what it costs at exactly {S:,} subscribers, for a free newsletter and for a paid one. Prices verified on each vendor's pricing page on {DATA['verified_on']}.</p>
{disclosure_box('')}
<h2>The short version</h2>
<ul>
<li><strong>Free newsletter:</strong> {free_txt}</li>
<li><strong>Paid newsletter</strong> ({paid_n:,} readers paying ${paid_price}/month): {html.escape(best_paid[0]['name'])} {html.escape(best_paid[1]['plan'])} is cheapest at {money(best_paid[1]['total'])}/month including fees.</li>
<li><strong>Growing past {S:,}?</strong> At {over:,} subscribers the cheapest option is {over_txt}. {over_note}</li>
</ul>

<h2>Free newsletter at {S:,} subscribers, yearly billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>Plan</th><th>Plan price</th><th>Total / month</th></tr></thead><tbody>{rows_html(free_y)}</tbody></table></div>

<h2>Free newsletter at {S:,} subscribers, month-to-month billing</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>Plan</th><th>Plan price</th><th>Total / month</th></tr></thead><tbody>{rows_html(free_m)}</tbody></table></div>
<p class="fine">Free plans cost the same either way. The cheapest paid plan at this size on month-to-month billing is {html.escape(next((r[0]['name'] + ' ' + r[1]['plan'] + ' at ' + money(r[1]['total']) + '/month' for r in free_m_nosub if r[1]['total'] > 0), 'not available in our data'))}.</p>

<h2>Paid newsletter: {paid_n:,} paying readers at ${paid_price}/month</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>Plan</th><th>Plan price</th><th>Fees</th><th>Total / month</th></tr></thead><tbody>{rows_html(paid_y, True)}</tbody></table></div>
<p class="fine">Fees are the platform's cut plus card processing, assuming one payment per paying reader per month (Stripe standard {DATA['processing']['stripe_pct']}% + ${DATA['processing']['stripe_fixed']:.2f}; Kit uses its own {P['kit']['fee_model']['pct']}% + ${P['kit']['fee_model']['fixed']:.2f}). {('Free plans that allow paid subscriptions at this size: ' + html.escape(', '.join(r[0]['name'] for r in paid_free_plans)) + '. ') if paid_free_plans else ''}Not shown: {html.escape(', '.join(skipped_paid)) or 'none'} (paid newsletters not compared yet).</p>

<h2>If you'll pass {S:,} soon: prices at {over:,}</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>Plan</th><th>Plan price</th><th>Total / month</th></tr></thead><tbody>{rows_html(over_y)}</tbody></table></div>
<p class="fine">Free newsletter, yearly billing. Free plans have hard subscriber caps and paid plans are priced in tiers, so a few hundred extra subscribers can move you into the next price band.</p>
{extra_html}<p>Different list size? Use the <a href="index.html">cost calculator</a> or see the rankings for {names_and([f'<a href="cheapest-newsletter-platform-{n}-subscribers.html">{n:,}</a>' for n in CHEAPEST_SIZES if n != S])} subscribers. Only comparing two platforms? See {names_and([f'<a href="{f}">{html.escape(t)}</a>' for f, t in COMPARISONS if f != "substack-fees.html"]).replace(" and ", " or ")}. Single-platform price guides: {", ".join(f'<a href="{g}">{html.escape(t.replace(" pricing explained", ""))}</a>' for g, t in PRICING_GUIDES)}. All free-plan limits: <a href="free-plans.html">free plans compared</a>.</p>
{hands_on_line([q["id"] for q in DATA["platforms"]], what="this ranking")}
"""
        pages.append((f"cheapest-newsletter-platform-{S}-subscribers.html", f"Cheapest Newsletter Platform for {S:,} Subscribers (" + DATA["verified_on"][:4] + ")",
                      desc or (f"Every newsletter platform ranked by monthly cost at {S:,} subscribers, for free and paid newsletters, using prices verified " + DATA["verified_on"] + "."), body, None))

    CHEAPEST_SIZES = [1000, 5000, 10000, 25000, 50000, 100000]
    cheapest_page(1000, 3000, 50, 8,
                  "1,000 subscribers is a common first-year goal, and at this size several platforms are still free.",
                  f"Free plans on beehiiv (up to {P['beehiiv']['free_plan']['max_subscribers']:,}) and systeme.io (up to {P['systemeio']['free_plan']['max_subscribers']:,}) stop before that, while Kit's goes to {P['kit']['free_plan']['max_subscribers']:,}, so check where you expect to be in a year.")
    _sys_start = P["systemeio"]["plans"][0]
    cheapest_page(5000, 6000, 250, 8,
                  "5,000 subscribers is past most free plans, so this is often the first list size where you start paying.",
                  f"systeme.io {_sys_start['name']} covers up to {_sys_start['tiers'][0][0]:,} contacts, so a slightly bigger list moves you to its next plan.")
    cheapest_page(10000, 12000, 500, 8,
                  "10,000 subscribers is where many free plans end and prices start to climb.",
                  "Check the next tier before you commit.")
    cheapest_page(25000, 30000, 1250, 8,
                  "25,000 subscribers is well past every capped free plan, so here the monthly bill depends entirely on each platform's paid tiers.",
                  f"systeme.io {_s_unl} has no contact cap in our data, so its price stays the same as you grow; the other platforms step up in tiers.")
    _r50 = rank_rows(50000, include_substack=False)
    _gap50 = _r50[-1][1]["total"] - _r50[0][1]["total"]
    cheapest_page(50000, 55000, 2500, 8,
                  f"50,000 subscribers is a large list. Every free plan with a cap is long gone, and the gap between the cheapest and the most expensive plan we track is {money(_gap50)} a month on yearly billing.",
                  f"systeme.io {_s_unl} has no contact cap in our data, so its price doesn't change; the other platforms step up in tiers, some of them at 50,000.")

    # 100,000 subscribers: also says which platforms publish no price at this size, and what our data shows above it
    _big = [100000, 150000, 250000, 500000]
    _no100 = [q for q in DATA["platforms"] if "skip" in cost(q, 100000)]
    def _top(q):
        return max((t[0] for pl in q["plans"] for t in pl["tiers"]), default=0)
    _no_lines = "".join(
        f"<li><strong>{html.escape(q['name'])}:</strong> the largest list size with a published price in our data is {_top(q):,} "
        f"({money(cost(q, _top(q))['total'])}/month on yearly billing)."
        + (" " + html.escape(q["annual_note"].split(". ")[-1].rstrip(".")) + "." if "custom quote" in q.get("annual_note", "") else
           f" For a bigger list, check <a href=\"{html.escape(q['pricing_url'])}\" rel=\"nofollow noopener\" target=\"_blank\">{html.escape(q['name'])}'s pricing page</a> or ask {html.escape(q['name'])} for a quote.")
        + "</li>" for q in _no100)
    def _bigcell(q, n):
        c = cost(q, n)
        return f"{money(c['total'])} ({html.escape(c['plan'])})" if "total" in c else "No published price in our data"
    _big_rows = "".join(f"<tr><td>{platform_link(q)}</td>" + "".join(f"<td>{_bigcell(q, n)}</td>" for n in _big[1:]) + "</tr>"
                        for q in sorted(DATA["platforms"], key=lambda q: (cost(q, 500000).get("total", 1e9), cost(q, 250000).get("total", 1e9), cost(q, 150000).get("total", 1e9), q["name"].lower())))
    _with500 = [q for q in DATA["platforms"] if "total" in cost(q, 500000)]
    _upto = sorted([q for q in DATA["platforms"] if q not in _with500 and _top(q) > 100000], key=lambda q: -_top(q))
    _extra100 = f"""
<h2>Not in the 100,000 tables</h2>
<ul>
{_no_lines}
<li><strong>Paid newsletters:</strong> {html.escape(names_and([q['name'] for q in DATA['platforms'] if q['fee_model']['type'] == 'not_compared']))} aren't in the paid table because we haven't compared their paid-newsletter fees yet.</li>
</ul>

<h2>Bigger than 100,000: what our data shows at 150,000, 250,000 and 500,000</h2>
<p>In our data, the published prices of {html.escape(names_and([q['name'] for q in sorted(DATA['platforms'], key=lambda q: q['name'].lower()) if q['id'] != 'substack' and 'total' not in cost(q, 150000)]))} stop at or before 100,000 subscribers. Above that, {html.escape(names_and([q['name'] for q in _with500]))} {'have' if len(_with500) > 1 else 'has'} a published price at 500,000{(", and " + html.escape(names_and([f"{q['name']}'s published prices go up to {_top(q):,} subscribers" for q in _upto]))) if _upto else ""}.</p>
<div class="scroll"><table class="grid-table"><thead><tr><th>Platform</th><th>150,000</th><th>250,000</th><th>500,000</th></tr></thead><tbody>{_big_rows}</tbody></table></div>
<p class="fine">Free newsletter, yearly billing, plan price only. "No published price in our data" means we have no price for that list size from the vendor's pricing page (last checked {DATA['verified_on']}); it doesn't mean the platform can't handle the list. At these sizes, sending limits, deliverability support and contract terms matter as much as the list price, so ask each vendor for a quote too.</p>
"""
    cheapest_page(100000, 150000, 5000, 8,
                  f"At 100,000 subscribers the price lists of {names_and([q['name'] for q in _no100])} have already ended in our data, so fewer platforms can be ranked here.",
                  f"Apart from Substack, only {names_and([q['name'] for q in DATA['platforms'] if q['id'] != 'substack' and 'total' in cost(q, 150000)])} have a price above 100,000 in our data; see the section on bigger lists below.",
                  extra_html=_extra100,
                  desc=f"Which newsletter platform is cheapest at 100,000 subscribers, for free and paid newsletters, and which publish prices at 150,000 to 500,000. Prices verified {DATA['verified_on']}.")

    # ---- hands-on test results (only when TA has written at least one results file)
    if TESTS:
        tested = [P[k] for k in sorted(TESTS, key=lambda k: P[k]["name"].lower()) if k in P]
        secs = "".join(test_section(p) for p in tested)
        body = f"""
<h1>Hands-on newsletter platform tests</h1>
<p class="lede">We ran the same fixed tasks on each platform's plan, with the same inputs, and recorded what happened, including what went wrong. Platforms tested so far: {html.escape(', '.join(p['name'] for p in tested))}.</p>
{disclosure_box('')}
{secs}
<p>How the test works: <a href="methodology.html#lab">our method</a>. Prices for every platform: <a href="index.html">cost calculator</a>.</p>
"""
        pages.append(("hands-on-tests.html", "Newsletter Platform Hands-on Tests: Same Tasks on Every Platform",
                      "Results of running the same fixed tasks (first issue, sign-up form, inbox placement, import/export, welcome sequence) on each newsletter platform.", body, None))

    # ---- open pricing dataset (CSV + JSON), a linkable resource built only from platforms.json
    import csv, io
    _csv = io.StringIO()
    _w = csv.writer(_csv)
    _w.writerow(["platform", "plan", "subscribers_up_to", "usd_per_month_billed_yearly", "usd_per_month_billed_monthly", "paid_subscriptions_on_plan", "platform_fee", "verified_on", "source"])
    _n_rows = 0
    for q in DATA["platforms"]:
        fp = q["free_plan"]
        if fp["max_subscribers"] != 0:
            _w.writerow([q["name"], "Free", "" if fp["max_subscribers"] is None else fp["max_subscribers"], 0, 0, "yes" if fp["paid_subscriptions"] else "no", q["fee_model"]["label"], DATA["verified_on"], q["pricing_url"]])
            _n_rows += 1
        for pl in q["plans"]:
            for t in pl["tiers"]:
                _w.writerow([q["name"], pl["name"], "" if t[0] >= 10**7 else t[0], t[1], t[2], "yes" if pl["paid_subscriptions"] else "no", q["fee_model"]["label"], DATA["verified_on"], q["pricing_url"]])
                _n_rows += 1
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    with open(os.path.join(OUT, "data", "newsletter-platform-prices.csv"), "w", newline="") as f:
        f.write(_csv.getvalue())
    _sample = "".join(f"<tr><td>{html.escape(r[0])}</td><td>{html.escape(r[1])}</td><td>{html.escape(r[2])}</td><td>{html.escape(r[3])}</td><td>{html.escape(r[4])}</td></tr>"
                      for r in list(csv.reader(io.StringIO(_csv.getvalue())))[1:9])
    _plat_names = names_and([html.escape(q["name"]) for q in DATA["platforms"]])
    body = f"""
<h1>Newsletter platform pricing dataset (free CSV and JSON)</h1>
<p class="lede">Every price this site uses, in one file: {_n_rows} rows covering {_plat_names}, by plan and subscriber count, for yearly and month-to-month billing. Each number was read from the vendor's own pricing page and last checked on <strong>{DATA['verified_on']}</strong>.</p>
{disclosure_box('')}
<h2>Download</h2>
<ul>
<li><a href="data/newsletter-platform-prices.csv" download>newsletter-platform-prices.csv</a> (one row per plan and list-size tier)</li>
<li><a href="assets/platforms.json">platforms.json</a> (the full source data, including free-plan limits, fee models, sources and the change log)</li>
</ul>
<h2>What's in it</h2>
<div class="scroll"><table class="grid-table"><thead><tr><th>platform</th><th>plan</th><th>subscribers_up_to</th><th>usd_per_month_billed_yearly</th><th>usd_per_month_billed_monthly</th></tr></thead><tbody>{_sample}</tbody></table></div>
<p class="fine">First rows shown. Other columns: whether the plan allows paid subscriptions, the platform's fee on paid subscriptions, the date checked, and the vendor page the price came from. A tier's price applies up to that subscriber count. An empty subscribers_up_to means no cap. Prices are in US dollars, before tax.</p>
<h2>How it's kept up to date</h2>
<p>Prices are re-checked against each vendor's pricing page every week, and the files above are regenerated each time. Every change is listed in the <a href="changelog.html">price change log</a>. How we read the prices: <a href="methodology.html">our method</a>.</p>
<h2>Using the data</h2>
<p>You're welcome to use this data in articles, spreadsheets, tools or research under <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener" target="_blank">CC BY 4.0</a>: credit {SITE_NAME} with a link to this page. Please mention the "verified on" date, because vendors change prices without notice.</p>
<p>Spotted a wrong number? <a href="contact.html">Tell us</a> and we'll fix it and log the correction.</p>
<p>Want the numbers for your own list? Use the <a href="index.html">cost calculator</a>.</p>
"""
    _ld = {"@context": "https://schema.org", "@type": "Dataset", "name": "Newsletter platform pricing dataset",
           "description": f"Monthly prices for {', '.join(q['name'] for q in DATA['platforms'])} by plan and subscriber count, yearly and month-to-month billing, read from each vendor's pricing page.",
           "url": base + "newsletter-pricing-data.html", "license": "https://creativecommons.org/licenses/by/4.0/",
           "dateModified": DATA["verified_on"], "creator": {"@type": "Organization", "name": SITE_NAME},
           "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": base + "data/newsletter-platform-prices.csv"},
                            {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": base + "assets/platforms.json"}]}
    pages.append(("newsletter-pricing-data.html", "Newsletter Platform Pricing Dataset (Free CSV, Updated Weekly)",
                  f"Download every price for {', '.join(q['name'] for q in DATA['platforms'])} by plan and subscriber count as CSV or JSON. Checked against each vendor's pricing page, last on {DATA['verified_on']}. Free to reuse with credit.", body, _ld))

    # ---- methodology
    srcs = "".join(f"<li>{html.escape(p['name'])}: <a href='{html.escape(p['pricing_url'])}' rel='noopener' target='_blank'>{html.escape(p['pricing_url'])}</a></li>" for p in DATA["platforms"])
    body = f"""
<h1>How we verify prices (and how we'll test platforms)</h1>
<h2>Price verification</h2>
<ol>
<li>Prices are read from each vendor's own public pricing page, at every list size the page's own slider offers, for both yearly and monthly billing where shown.</li>
<li>Each price is stored with the date it was checked. The current data was checked on <strong>{DATA['verified_on']}</strong>.</li>
<li>Where a vendor only states a discount (for example "2 months free" on yearly billing), we calculate the other price and say so.</li>
<li>Where we couldn't verify a number, we show "–" instead of guessing.</li>
<li>Prices are re-checked regularly, and every change is recorded in the <a href="changelog.html">price change log</a>.</li>
</ol>
<p>Sources used:</p><ul>{srcs}</ul>
<p>All the prices are available as a <a href="newsletter-pricing-data.html">free CSV and JSON download</a>.</p>
<h2 id="lab">Fixed-task platform tests{"" if TESTS else " (coming soon)"}</h2>
<p>Price is only half of the decision. We're preparing a repeatable test that runs the same tasks on each platform's free plan, with the same inputs, and publishes the raw results:</p>
<ol>
<li>Time to go from sign-up to a sent first issue.</li>
<li>Build and embed a sign-up form on a test page.</li>
<li>Send an identical issue to a fixed set of test inboxes (Gmail, Outlook, Yahoo) and record inbox, promotions or spam placement.</li>
<li>Import and export a test list of 100 addresses, and check what's kept.</li>
<li>Set up a 3-email welcome sequence where the free plan allows it.</li>
</ol>
<p>Results will be dated, repeated on a schedule, and published with what went wrong as well as what worked. We won't claim to have tested anything until a test has actually been run.{(' Results so far: <a href="hands-on-tests.html">hands-on test results</a>.') if TESTS else ''}</p>
"""
    pages.append(("methodology.html", "How We Verify Newsletter Platform Prices", "Our method for checking newsletter platform prices and the fixed-task tests we run on each platform.", body, None))

    # ---- changelog (from data/platforms.json "changelog", newest first)
    entries = "".join(f"<h2>{html.escape(e['date'])}</h2><ul>" + "".join(f"<li>{html.escape(c)}</li>" for c in e["changes"]) + "</ul>" for e in DATA.get("changelog", []))
    body = f"""
<h1>Price change log</h1>
<p>Every time we re-check prices, changes are recorded here, newest first. The current prices are also available as a <a href="newsletter-pricing-data.html">CSV/JSON download</a>.</p>
{entries}
"""
    pages.append(("changelog.html", "Newsletter Platform Price Change Log", "A dated log of price changes we've found on newsletter platform pricing pages.", body, None))

    # ---- about / disclosure / contact
    pages.append(("about.html", "About " + SITE_NAME, "Who runs Newsletter Cost Lab and why.", f"""
<h1>About {SITE_NAME}</h1>
<p>{SITE_NAME} is an independent site run by one developer based in Japan. It isn't owned by, or paid by, any of the platforms it covers.</p>
<p>The aim is simple: help people starting a newsletter see what each platform will really cost, using numbers anyone can check against the vendor's own pricing page, and, from our upcoming tests, how each one performs on the same tasks.</p>
<p>The site's source and data are public on GitHub, so you can see exactly where each number comes from.</p>
<p>Found a wrong price? Please <a href="contact.html">tell us</a>. Corrections are logged in the <a href="changelog.html">change log</a>.</p>
""", None))
    aff_list = "".join(f"<li>{html.escape(p['name'])}</li>" for p in DATA["platforms"] if p.get("affiliate_url")) or "<li>None at the moment.</li>"
    pages.append(("disclosure.html", "Affiliate Disclosure", "How Newsletter Cost Lab makes money and how affiliate links are marked.", f"""
<h1>Affiliate disclosure</h1>
<p>Some platforms we cover run affiliate programs. If we join one, links to that platform may become affiliate links: if you sign up or buy through them, we may earn a commission, at no extra cost to you.</p>
<p>Affiliate links are always marked with an asterisk (*) right next to the link, and they carry <code>rel="sponsored"</code>.</p>
<p><strong>Affiliate links currently on this site:</strong></p><ul>{aff_list}</ul>
<p><strong>What commissions never change:</strong> the numbers. The calculator and tables sort platforms purely by price from the vendor's own pricing page. A platform that pays us more doesn't rank higher, and a platform with no affiliate program is still included.</p>
""", None))
    aff_names = [p["name"] for p in DATA["platforms"] if p.get("affiliate_url")]
    pages.append(("privacy.html", "Privacy Policy", "What Newsletter Cost Lab collects (very little), how affiliate links work, and how to contact us.", f"""
<h1>Privacy policy</h1>
<p class="fine">Last updated: 2026-12-06</p>
<p>{SITE_NAME} is a small independent site. We don't ask for your name, email address or any other personal details, and we don't run ads.</p>
<h2>What this site collects</h2>
<ul>
<li><strong>No accounts, forms or newsletters.</strong> There is nothing to sign up for here.</li>
<li><strong>Privacy-friendly visit counts only.</strong> We count page views and clicks on links to other websites with GoatCounter (details below). We don't use Google Analytics, advertising pixels or similar tools, and no cookies are set.</li>
<li><strong>The cost calculator runs in your browser.</strong> The numbers you type are not sent to us or stored anywhere.</li>
</ul>
<h2>Hosting</h2>
<p>The site is hosted on GitHub Pages. Like most web hosts, GitHub may log technical data such as your IP address when your browser requests a page, for security and to run the service. We don't receive or use those logs. See <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener" target="_blank">GitHub's privacy statement</a>.</p>
<h2>Visit statistics (GoatCounter)</h2>
<p>We use <a href="https://www.goatcounter.com/" rel="noopener" target="_blank">GoatCounter</a> to count how many times each page is viewed and how often links to other websites (including affiliate links) are clicked, so we know which pages are useful. GoatCounter doesn't use cookies or store anything in your browser, and doesn't store IP addresses or the full browser User-Agent. It records totals such as the page, the referring site, browser and operating system, screen size and an approximate country. See <a href="https://www.goatcounter.com/help/privacy" rel="noopener" target="_blank">GoatCounter's privacy notes</a>. Blocking the script with a content blocker doesn't affect how the site works.</p>
<h2>Search statistics</h2>
<p>We use Google Search Console to see which search terms bring people to the site. It shows only totals (for example, how many times a page appeared in Google results), not who visited.</p>
<h2>Affiliate links</h2>
<p>Some links are affiliate links, marked with an asterisk (*){(': currently ' + ', '.join(html.escape(n) for n in aff_names)) if aff_names else ''}. If you click one, you leave this site, and the platform or its affiliate partner may set a cookie on its own website to record that you came from us. That cookie is governed by that company's privacy policy, not ours. Read more in our <a href="disclosure.html">affiliate disclosure</a>.</p>
<h2>Contact and GitHub</h2>
<p>The <a href="contact.html">contact page</a> points to the site's public GitHub repository. Anything you post there is public and handled under GitHub's terms.</p>
<h2>Changes</h2>
<p>If this policy changes, we'll update this page and the date at the top.</p>
""", None))
    pages.append(("contact.html", "Contact", "How to contact Newsletter Cost Lab.", """
<h1>Contact</h1>
<p>To report a wrong price, suggest a platform or ask a question, open an issue on the site's GitHub repository:</p>
<p><a href="https://github.com/__GH_USER__/__GH_REPO__/issues" rel="noopener" target="_blank">github.com/__GH_USER__/__GH_REPO__/issues</a></p>
<p>Please include the platform, the price you saw and the date.</p>
""", None))

    gh_user = os.environ.get("GH_USER", "")
    gh_repo = os.environ.get("GH_REPO", "")
    for path, title, desc, body, ld in pages:
        out = page(path, title, desc, body, base, ld).replace("__GH_USER__", gh_user).replace("__GH_REPO__", gh_repo)
        with open(os.path.join(OUT, path), "w") as f:
            f.write(out)

    with open(os.path.join(OUT, "404.html"), "w") as f:
        f.write(page("404.html", "Page not found", "Page not found.", '<h1>Page not found</h1><p><a href="index.html">Go to the cost calculator</a>.</p>', base))
    today = DATA["verified_on"]
    urls = "".join(f"<url><loc>{base}{'' if p[0]=='index.html' else p[0]}</loc><lastmod>{today}</lastmod></url>" for p in pages)
    with open(os.path.join(OUT, "sitemap.xml"), "w") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    # Plain-text copy of the same URL list (Search Console kept showing "Couldn't fetch" for sitemap.xml; added 2026-12-14)
    with open(os.path.join(OUT, "sitemap.txt"), "w") as f:
        f.write("".join(f"{base}{'' if p[0]=='index.html' else p[0]}\n" for p in pages))
    with open(os.path.join(OUT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\nSitemap: {base}sitemap.txt\n")
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    print("built", len(pages) + 1, "pages into", OUT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.environ.get("BASE_URL", "https://example.github.io/newsletter-cost-lab/"))
    a = ap.parse_args()
    build(a.base_url if a.base_url.endswith("/") else a.base_url + "/")
