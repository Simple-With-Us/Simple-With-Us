#!/usr/bin/env python3
"""Render the simplewithus.com catalog from apps/index.json.

Usage:
  python3 scripts/build_catalog.py          # rewrite the generated regions of index.html
  python3 scripts/build_catalog.py --check  # exit 1 if index.html is stale or a rule fails

Standard library only.  The generated regions sit between
<!-- catalog:<name>:start --> and <!-- catalog:<name>:end --> markers.
Everything outside the markers is hand-written and left alone.

Rules enforced (see docs/DESIGN-BRIEF.md sections 5 and 9):
  * a link is either null or a real URL of the right shape (no bare testflight.apple.com)
  * every page, support page, and icon named in the data exists in the repo
  * no committed image is over 200 KB, except the legacy files listed below
  * the AASA file is valid JSON and lists every app that sets associatedDomains
  * index.html and each product availability region match the public manifest
  * generated links do not point to private repositories or generic store pages
"""
import html
import hashlib
from datetime import date
import json
import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "apps" / "index.json"
PAGE = ROOT / "index.html"
AASA = ROOT / ".well-known" / "apple-app-site-association"
IMAGE_BUDGET = 200 * 1024
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg"}
# Oversize files that predate the budget.  Delete or re-encode them, then drop them from this list.
LEGACY_OVERSIZE = {
    "assets/app-icons/ar.png",
    "assets/app-icons/bf.png",
    "assets/app-icons/ct.png",
    "assets/app-icons/dd.png",
    "assets/app-icons/st.png",
    "assets/app-icons/um.png",
}
NBSP_GAP = "  "  # FLEET-UI-COPY: U+00A0 plus a space between sentences in HTML

LINK_RULES = {
    "website": re.compile(r"^https://[a-z0-9.-]+\.[a-z]{2,}(/.*)?$"),
    "github": re.compile(r"^https://github\.com/Simple-With-Us/[A-Za-z0-9._-]+$"),
    "appStore": re.compile(r"^https://apps\.apple\.com/app/id\d+$"),
    "testFlight": re.compile(r"^https://testflight\.apple\.com/join/[A-Za-z0-9]+$"),
    "brew": re.compile(r"^brew install (--cask )?[a-z0-9/_-]+$"),
}
LINK_RULES["source"] = LINK_RULES["github"]
LINK_RULES["download"] = re.compile(
    r"^https://github\.com/Simple-With-Us/(?:"
    r"[A-Za-z0-9._-]+/releases/latest/download/[A-Za-z0-9._-]+\.dmg"
    r"|Clutch/releases/latest/download/Clutch-mac-arm64\.zip"
    r"|BotFleet/releases/latest)$"
)
PUBLIC_SOURCE_REPOS = {
    "CodeCaps", "Usage-Monitor", "Clutch", "HogHunter", "BotFleet",
    "Socratic-Trade", "Congress.Trade", "ContactLogo", "DealDex", "Autorotate",
    "FleetLink", "AI-Fleet-Coordinator",
}
PRIVATE_DESTINATIONS = (
    "github.com/jaywedgeworth22/Fleet-OPS",
    "github.com/Simple-With-Us/Fleet-OPS",
)
AVAILABILITY_STATUSES = {"live", "beta", "source", "unverified"}
CHANNELS = {"website", "source", "appStore", "testFlight", "download"}


def gap(text: str) -> str:
    """Escape, then turn a two-ASCII-space sentence gap into U+00A0 plus a space."""
    out = html.escape(text, quote=True)
    for mark in ".?!":
        out = out.replace(mark + "  ", mark + NBSP_GAP)
    return out


def attr(text: str) -> str:
    return html.escape(text, quote=True)


def app_store_url(url: str, slug: str, provider_token, placement: str) -> str:
    params = {"ct": f"swu-{slug}-{placement}"}
    if provider_token:
        params = {"pt": provider_token, **params}
    return f"{url}?{urlencode(params)}"


def primary_link(app: dict):
    """Return the app's primary link, or None if it has none.

    Never raises: lint() is what enforces that every app has a primary
    link, so this just reports the fact instead of assuming it holds.
    """
    links = app.get("links") or {}
    return app.get("page") or links.get("website") or links.get("github")


def offers_contact(app: dict) -> bool:
    """True when the app should offer a link out to its support page.

    An app whose page already carries its support details does not need a
    second link out of it: the reader would press Contact and land on the
    same words a scroll away.  The standalone support page stays published
    either way, because App Store Connect records point at its URL.
    """
    return bool(app.get("support")) and not app.get("supportInline")


def card(app: dict, provider_token) -> str:
    primary = primary_link(app)
    actions = [v for v in app["availability"].values() if v["url"]]
    chosen = next((v for v in actions if v["status"] == "live"), None)
    chosen = chosen or next((v for v in actions if v["status"] == "beta"), None)
    chosen = chosen or next((v for v in actions if v["status"] == "source"), None)
    chosen = chosen or ({"url": app["links"]["github"], "channel": "source"} if app["links"].get("github") else None)
    if chosen and chosen["url"] == primary:
        chosen = None

    out = [f'<li class="card" style="--card-accent: {attr(app["accent"])}">']
    out.append('  <div class="card-head">')
    out.append(f'    <img class="card-icon" src="{attr(app["icon"])}" alt="" width="48" height="48" decoding="async">')
    out.append("    <div>")
    if primary:
        rel = "" if primary.startswith("/") else ' rel="noopener"'
        out.append(f'      <h4><a href="{attr(primary)}"{rel}>{gap(app["name"])}</a></h4>')
    else:
        out.append(f'      <h4>{gap(app["name"])}</h4>')
    pills = "".join(f'<li class="pill">{gap(p)}{" · source" if app["availability"][p]["status"] == "source" else " · beta" if app["availability"][p]["status"] == "beta" else ""}</li>' for p in app["platforms"])
    out.append(f'      <ul class="pills" aria-label="Platforms">{pills}</ul>')
    out.append("    </div>")
    out.append("  </div>")
    out.append(f'  <p>{gap(app["tagline"])}</p>')
    out.append(f'  <span class="status status-{attr(app["status"])}">{gap(app["statusText"])}</span>')
    if chosen or offers_contact(app):
        out.append('  <div class="card-links">')
        if chosen:
            label = {"website": "Visit website", "source": "View public source", "download": "Download Mac beta", "testFlight": "Open TestFlight beta", "appStore": "Open App Store listing"}[chosen["channel"]]
            url = (app_store_url(chosen["url"], app["slug"], provider_token, "card")
                   if chosen["channel"] == "appStore" else chosen["url"])
            # A card carries one badge, sized for a single-column grid on a phone.
            mark = badge(chosen["channel"], url, app["slug"], provider_token, None)
            out.append(f'    {mark}' if mark
                       else f'    <a href="{attr(url)}" rel="noopener">{label}<span aria-hidden="true"> ↗</span></a>')
        if offers_contact(app):
            out.append(f'    <a href="{attr(app["support"])}">Contact</a>')
        out.append("  </div>")
    out.append("</li>")
    return "\n".join(out)


def family_card(apps: list) -> str:
    rows = ['<li class="card family-card">', '<h4>Usage Monitor</h4>',
            '<p>Usage monitoring for a server you manage or directly on your iPhone.</p>',
            '<ul class="editions" aria-label="Usage Monitor editions">']
    for app in apps:
        edition = "Client" if app["slug"] == "usage-client" else "Local"
        summary = "Connect to your own server" if edition == "Client" else "Track usage on your iPhone"
        rows.append(f'<li><a href="{attr(app["page"])}"><img src="{attr(app["icon"])}" alt="" width="40" height="40"><span><strong>{edition}</strong><small>{summary}</small></span><span aria-hidden="true">→</span></a></li>')
    return "\n".join(rows + ['</ul>', '</li>'])


def app_count(apps: list) -> int:
    return len({app.get("catalogGroup") or app["slug"] for app in apps})

def render(data: dict) -> dict:
    apps = data["apps"]
    token = data.get("appStoreProviderToken")
    grid = []
    visible = [a for a in apps if not a.get("archived")]
    for shelf, title in data["shelves"].items():
        subset = [a for a in visible if a["shelf"] == shelf]
        grid += [f'<section class="catalog-group" aria-labelledby="shelf-{attr(shelf)}">',
                 f'  <h3 id="shelf-{attr(shelf)}">{gap(title)}</h3>',
                 '  <ul class="grid" role="list">']
        rendered_groups = set()
        for app in subset:
            group = app.get("catalogGroup")
            if group:
                if group not in rendered_groups:
                    grid.append(family_card([a for a in subset if a.get("catalogGroup") == group]))
                    rendered_groups.add(group)
            else:
                grid.append(card(app, token))
        grid += ['  </ul>', '</section>']
    facts = f'<p class="facts">{app_count(visible)} apps</p>'
    archived = [a for a in apps if a.get("archived")]
    archive = ""
    if archived:
        archive = '\n'.join([
            '<section class="section" id="archived" aria-label="Archived apps">',
            '  <div class="wrap"><details class="archived-apps">',
            '    <summary>Archived</summary>',
            '    <ul class="grid" role="list">',
            *[card(a, token) for a in archived],
            '    </ul>', '  </details></div>', '</section>'])
    return {"facts": facts, "grid": "\n".join(grid), "archived": archive}


# Availability badges (SWU-11).  Three shapes, one system:  our two share a
# measured 161px width and invert with the theme, and Apple's is embedded
# unmodified at its native 119.66 x 40 because their guidelines forbid it.
_DOWNLOAD_GLYPH = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M12 3.4v11.2m0 0 4.3-4.3M12 14.6 7.7 10.3"/>'
    '<path d="M4.2 17.4v1.4a1.8 1.8 0 0 0 1.8 1.8h12a1.8 1.8 0 0 0 1.8-1.8v-1.4"/>'
    '</svg>')


def badge(channel: str, url: str, slug: str, provider_token, platform: str) -> str:
    """One badge element, or '' when the channel has no badge."""
    if channel == "appStore":
        store = (app_store_url(url, slug, provider_token, "hero") if provider_token else url)
        return (f'<a class="badge-store" href="{attr(store)}" rel="noopener" '
                f'aria-label="Download on the App Store">'
                f'<img src="/assets/badges/app-store-badge.svg" width="119.66407" height="40" '
                f'alt="Download on the App Store"></a>')
    if channel == "testFlight":
        return (f'<a class="badge" href="{attr(url)}" rel="noopener" '
                f'aria-label="Join the beta on Apple TestFlight">'
                f'<span class="badge-tile"><img src="/assets/badges/testflight-icon.png" alt="" width="30" height="30"></span>'
                f'<span class="badge-lines"><span class="badge-l1">Join the beta on</span>'
                f'<span class="badge-l2">Apple TestFlight</span></span></a>')
    if channel == "download" and not url.endswith("/releases/latest"):
        return (f'<a class="badge" href="{attr(url)}" rel="noopener" '
                f'aria-label="Download the macOS beta">'
                f'<span class="badge-tile">{_DOWNLOAD_GLYPH}</span>'
                f'<span class="badge-lines"><span class="badge-l1">Download the</span>'
                f'<span class="badge-l2">macOS Beta</span></span></a>')
    return ""

def availability_region(app: dict, provider_token=None) -> str:
    rows = ['<section class="availability" aria-labelledby="availability-title">',
            '  <h2 id="availability-title">Availability</h2>',
            '  <ul class="availability-list">']
    linked = set()
    for platform, fact in app["availability"].items():
        label = gap(fact["label"])
        if fact["url"]:
            url = (app_store_url(fact["url"], app["slug"], provider_token, "hero")
                   if fact["channel"] == "appStore" else fact["url"])
            linked.add(fact["url"])
            mark = badge(fact["channel"], url, app["slug"], provider_token, platform)
            label = mark or f'<a href="{attr(url)}" rel="noopener">{label}<span aria-hidden="true"> ↗</span></a>'
        rows.append(f'    <li><strong>{gap(platform)}</strong><span>{label}</span></li>')
    rows.append('  </ul>')
    buttons = []
    website = app["links"].get("website")
    if website and website not in linked:
        buttons.append(f'    <a class="btn btn-primary" href="{attr(website)}">Visit website</a>')
    if offers_contact(app):
        buttons.append(f'    <a class="btn btn-secondary" href="{attr(app["support"])}">Contact</a>')
    # An app with no website and no Contact link has no buttons at all, so the
    # row goes with them rather than shipping an empty div.
    if buttons:
        rows.append('  <div class="btn-row">')
        rows += buttons
        rows.append('  </div>')
    rows.append('</section>')
    return "\n".join(rows)


HEADER = """<header class="site-header">
  <div class="wrap">
    <a class="wordmark" href="/" aria-label="Simple With Us - Jay Wedgeworth home"><picture><source media="(prefers-color-scheme: dark)" srcset="/assets/logos/swu-wordmark-dark.webp 1x, /assets/logos/swu-wordmark-dark-2x.webp 2x" type="image/webp"><img src="/assets/logos/swu-wordmark-light.webp" srcset="/assets/logos/swu-wordmark-light.webp 1x, /assets/logos/swu-wordmark-light-2x.webp 2x" alt="Simple With Us - Jay Wedgeworth" width="480" height="50" decoding="async"></picture></a>
    <nav class="site-nav" aria-label="Primary">
      <a href="/#apps">Apps</a><a href="/#status">Status</a><a href="/support.html">Contact</a><a class="nav-github" href="https://github.com/Simple-With-Us" rel="noopener" aria-label="Simple With Us on GitHub"><svg viewBox="0 0 16 16" width="20" height="20" fill="currentColor" aria-hidden="true" focusable="false"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg><span class="nav-github-label">GitHub<span aria-hidden="true"> ↗</span></span></a>
    </nav>
  </div>
</header>"""
FOOTER = """<footer class="site-footer">
  <div class="wrap">
    <p>Apps by <a href="https://jays.services/">Jay Wedgeworth</a>.</p>
    <nav aria-label="Footer"><a href="/#apps">Apps</a><a href="/#status">Status</a><a href="/support.html">Contact</a><a href="/privacy.html">Privacy</a><a href="/terms.html">Terms</a></nav>
    <p class="legal">© 2026 Simple With Us.</p>
  </div>
</footer>"""


def chrome(page: str) -> str:
    page = re.sub(r'<header class="site-header">.*?</header>', lambda _: HEADER, page, flags=re.S)
    page = re.sub(r'<footer class="site-footer">.*?</footer>', lambda _: FOOTER, page, flags=re.S)
    def asset_version(match):
        path = match[2]
        digest = hashlib.sha256((ROOT / path.lstrip("/")).read_bytes()).hexdigest()[:12]
        return f'{match[1]}="{path}?v={digest}"'
    return re.sub(r'(href|src)="(/assets/(?:site\.css|status\.mjs))(?:\?v=[a-f0-9]+)?"', asset_version, page)


def identity_region(app: dict) -> str:
    return f'''<div class="app-identity">
    <img class="app-icon" src="{attr(app["icon"])}" alt="" width="80" height="80">
    <h1>{gap(app["name"])}</h1>
  </div>'''

def splice(page: str, name: str, body: str, filename="index.html") -> str:
    pat = re.compile(rf"(<!-- catalog:{name}:start -->)(.*?)(\s*<!-- catalog:{name}:end -->)", re.S)
    if not pat.search(page):
        raise SystemExit(f"{filename} is missing the catalog:{name} markers")
    # An empty body must not add a newline: group 3 already holds the whitespace before the end marker,
    # so adding one here would grow the region on every run and keep --check failing.
    return pat.sub(lambda m: m.group(1) + (("\n" + body) if body else "") + m.group(3), page, count=1)


def exists(path: str) -> bool:
    p = ROOT / path.lstrip("/")
    return p.is_file() or (p / "index.html").is_file()


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs += [value for key, value in attrs if key == "href" and value]


class AssetRefs(HTMLParser):
    """Every local file a page pulls in: images, sources, icons, stylesheets.

    An anchor href can be a page, so a missing one is a dead link and the
    existing check covers it.  An image src is a file, and a missing one is
    a broken image that still renders a page: the header wordmark vanished in
    dark mode on every page because its 1x source was never in the repo.
    """

    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("src", "srcset"):
            if values.get(key):
                self.refs += _srcset_urls(values[key])
        if tag == "link" and values.get("href"):
            self.refs.append(values["href"])


def _srcset_urls(value: str) -> list:
    """The URLs in a srcset, which may carry a width or density descriptor."""
    urls = []
    for candidate in value.split(","):
        candidate = candidate.strip()
        if not candidate:
            continue
        urls.append(candidate.split()[0])
    return urls


def local_asset_refs(page: str) -> list:
    """The local file paths a page references, without duplicates."""
    parsed = AssetRefs()
    parsed.feed(page)
    refs = set()
    for ref in parsed.refs:
        if not ref.startswith("/") or ref.startswith("//"):
            continue
        path = ref.split("#")[0].split("?")[0]
        if path:
            refs.add(path)
    return sorted(refs)


def missing_local_assets(page: str) -> list:
    """The local files a page references that are not in the repo."""
    return [ref for ref in local_asset_refs(page) if not (ROOT / ref.lstrip("/")).is_file()]


def lint(data: dict) -> list:
    errors = []
    seen = set()
    if data.get("schema") != 2:
        errors.append("apps/index.json: expected schema 2")
    for app in data["apps"]:
        slug = app["slug"]
        if slug in seen:
            errors.append(f"{slug}: duplicate slug")
        seen.add(slug)
        if app.get("shelf") not in data.get("shelves", {}):
            errors.append(f"{slug}: shelf must name a declared catalog shelf")
        if app.get("page") and not app.get("support"):
            errors.append(f"{slug}: detail page needs a support destination")
        for key, rule in LINK_RULES.items():
            val = app["links"].get(key)
            if val is not None and not rule.fullmatch(val):
                errors.append(f"{slug}: links.{key} does not match {rule.pattern}")
        github = app["links"].get("github")
        if github and github.rsplit("/", 1)[-1] not in PUBLIC_SOURCE_REPOS:
            errors.append(f"{slug}: source repository has not been verified public")
        availability = app.get("availability", {})
        if set(availability) != set(app["platforms"]):
            errors.append(f"{slug}: availability must cover exactly the listed platforms")
        for platform, fact in availability.items():
            state, channel, url = fact.get("status"), fact.get("channel"), fact.get("url")
            if state not in AVAILABILITY_STATUSES:
                errors.append(f"{slug}/{platform}: invalid availability status")
            if channel not in CHANNELS | {None} or bool(channel) != bool(url):
                errors.append(f"{slug}/{platform}: channel and URL must appear together")
            if state == "unverified" and url:
                errors.append(f"{slug}/{platform}: unverified availability must have no public URL")
            if state == "beta" and url and channel not in {"download", "testFlight", "appStore"}:
                errors.append(f"{slug}/{platform}: beta URL must be a product download, an invite, or an App Store listing")
            if state in {"live", "source"} and not url:
                errors.append(f"{slug}/{platform}: available platform needs a destination")
            if channel and url and (not LINK_RULES[channel].fullmatch(url)):
                errors.append(f"{slug}/{platform}: destination does not match its channel")
            if channel == "source" and url != github:
                errors.append(f"{slug}/{platform}: source destination differs from verified public repository")
            if channel == "website" and url != app["links"].get("website"):
                errors.append(f"{slug}/{platform}: web destination differs from website link")
            try:
                date.fromisoformat(fact.get("verifiedOn", ""))
            except (ValueError, TypeError):
                errors.append(f"{slug}/{platform}: verifiedOn must be a date")
            if not fact.get("verification") or not fact.get("label"):
                errors.append(f"{slug}/{platform}: label and verification are required")
        for key in ("page", "support", "icon"):
            val = app.get(key)
            if val and not exists(val):
                errors.append(f"{slug}: {key} {val} does not exist in the repo")
        if not (app.get("page") or app["links"].get("website") or app["links"].get("github")):
            errors.append(f"{slug}: needs at least one of page, links.website, links.github")
        if app.get("page"):
            page = ROOT / app["page"].lstrip("/") / "index.html"
            text = page.read_text()
            if "<!-- catalog:availability:start -->" not in text:
                errors.append(f"{slug}: detail page lacks generated availability region")
            # An inline support section and the Contact link it replaced have to
            # agree: otherwise the reader either gets a link back to the page
            # they are already on, or a page with no way to ask for help.
            inline = "<!-- catalog:support:start -->" in text
            if inline and not app.get("supportInline"):
                errors.append(f"{slug}: detail page carries an inline support section but supportInline is not set")
            if app.get("supportInline") and not inline:
                errors.append(f"{slug}: supportInline is set but the detail page has no inline support section")
    for page in (p for p in ROOT.rglob("*.html") if "_template" not in p.parts and ".git" not in p.parts):
        parsed = Links()
        parsed.feed(page.read_text())
        for href in parsed.hrefs:
            if any(private in href for private in PRIVATE_DESTINATIONS):
                errors.append(f"{page.relative_to(ROOT)}: private repository destination")
            target = urlsplit(href)
            if target.hostname == "github.com" and target.path.startswith("/jaywedgeworth22/"):
                errors.append(f"{page.relative_to(ROOT)}: stale jaywedgeworth22 GitHub link (use Simple-With-Us org)")
            if target.hostname == "github.com" and target.path.startswith("/Simple-With-Us/"):
                repo = target.path.strip("/").split("/")[1]
                allowed = {name.lower() for name in PUBLIC_SOURCE_REPOS | {"Simple-With-Us"}}
                if repo.lower() not in allowed:
                    errors.append(f"{page.relative_to(ROOT)}: GitHub repository is not on the verified public list")
            if href.rstrip("/") in {"https://testflight.apple.com", "https://apps.apple.com", "https://apps.apple.com/app"}:
                errors.append(f"{page.relative_to(ROOT)}: generic store destination")
            if href.startswith("/") and not href.startswith("//") and not exists(href.split("#")[0].split("?")[0]):
                errors.append(f"{page.relative_to(ROOT)}: missing local destination {href}")
        for ref in missing_local_assets(page.read_text()):
            errors.append(f"{page.relative_to(ROOT)}: missing local asset {ref}")
    for img in ROOT.rglob("*"):
        rel = img.relative_to(ROOT).as_posix()
        if rel.startswith(".git/") or img.suffix.lower() not in IMAGE_EXTS or not img.is_file():
            continue
        if img.stat().st_size > IMAGE_BUDGET and rel not in LEGACY_OVERSIZE:
            errors.append(f"{rel} is {img.stat().st_size} bytes, over the 200 KB image budget")
    try:
        aasa = json.loads(AASA.read_text())
        listed = {i for d in aasa["applinks"]["details"] for i in d["appIDs"]}
        for app in data["apps"]:
            scoped_bundles = app.get("associatedDomainBundleIds")
            if scoped_bundles is not None and (
                not isinstance(scoped_bundles, list)
                or not all(isinstance(bid, str) and bid in app["bundleIds"] for bid in scoped_bundles)
                or bool(scoped_bundles) != bool(app.get("associatedDomains"))
            ):
                errors.append(f"{app['slug']}: associatedDomainBundleIds must match declared bundle IDs and association status")
                continue
            if app.get("associatedDomains"):
                for bid in scoped_bundles if scoped_bundles is not None else app["bundleIds"]:
                    if f'{data["teamId"]}.{bid}' not in listed:
                        errors.append(f"{app['slug']}: {bid} declares associated domains but is not in the AASA file")
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f"AASA file invalid: {exc}")
    return errors


def main() -> int:
    check = "--check" in sys.argv
    data = json.loads(DATA.read_text())
    errors = lint(data)
    if errors:
        # Never call render() on data lint has already rejected: card() assumes
        # each app has a primary link, and lint() is what guarantees that.
        for e in errors:
            print("error:", e, file=sys.stderr)
        return 1
    page = PAGE.read_text()
    new = page
    for name, body in render(data).items():
        new = splice(new, name, body)
    changed = []
    if new != page:
        if check:
            errors.append("index.html is stale: run python3 scripts/build_catalog.py and commit the result")
        else:
            PAGE.write_text(new)
            changed.append("index.html")
    for app in data["apps"]:
        if not app.get("page"):
            continue
        detail = ROOT / app["page"].lstrip("/") / "index.html"
        original = detail.read_text()
        rendered = splice(original, "availability", availability_region(app, data.get("appStoreProviderToken")), detail.relative_to(ROOT))
        rendered = splice(rendered, "identity", identity_region(app), detail.relative_to(ROOT))
        if rendered != original:
            if check:
                errors.append(f"{detail.relative_to(ROOT)} is stale: run python3 scripts/build_catalog.py")
            else:
                detail.write_text(rendered)
                changed.append(str(detail.relative_to(ROOT)))
    for path in ROOT.rglob("*.html"):
        if ".git" in path.parts:
            continue
        original = path.read_text()
        rendered = chrome(original)
        app = next((a for a in data["apps"] if a.get("support") == "/" + path.relative_to(ROOT).as_posix()), None)
        if app and "<!-- catalog:identity:start -->" in rendered:
            rendered = splice(rendered, "identity", identity_region(app))
        if rendered != original:
            if check:
                errors.append(f"{path.relative_to(ROOT)}: shared header or footer is stale")
            else:
                path.write_text(rendered)
                changed.append(str(path.relative_to(ROOT)))
    if changed:
        print("regenerated:", ", ".join(changed))
    for e in errors:
        print("error:", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
