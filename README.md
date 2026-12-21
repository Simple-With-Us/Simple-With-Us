<p><img src="assets/logos/swu-logo.png" alt="Simple With Us logo" width="96" height="96"></p>

# Simple With Us

Marketing pages for tools published at [SimpleWithUs.com](https://simplewithus.com).

This repository hosts the static catalog and product pages at
`/<slug>/` on the Simple With Us site.  It has no runtime service.
Products retain their own source repositories and product sites.

## What lives here

```
index.html             public app directory
privacy.html           site privacy notice and scoped product data overview
support.html           general support landing
terms.html             catalog terms; product-specific licenses may differ
assets/site.css        shared catalog, product and support stylesheet
<slug>/                per-app marketing (index.html) + support (support.html)
assets/                shared visual assets (logos, favicons, og images)
LICENSE                Apache 2.0
```

## URL scheme

The catalog details use apex paths:

* `https://simplewithus.com/`                family directory
* `https://simplewithus.com/codecaps/`       CodeCaps catalog details

Existing product domains retain their current roles.  Unclaimed wildcard
subdomains are not public app destinations.

## Hosting

Deployed via GitHub Pages on the `main` branch root, exposed at
`simplewithus.com` through the `simplewithus.com` Cloudflare DNS
zone.  Apex maps via Cloudflare CNAME flattening to GitHub Pages;
the repo root carries a `CNAME` file so the Pages build serves the
apex directly.

## Conventions

* Use sentence case for prose, buttons, headings, and
  the page `<title>`.
* A real U+00A0 plus a normal space between sentences in every
  human-readable surface, including this README (owner ruling 2026-10-23).
  The one exception is `apps/index.json` data strings, where two ASCII
  spaces are the generator's input marker (see `docs/DESIGN-BRIEF.md`).
* Default UI theme follows the system preference, never a hard-coded
  light or dark mode.
* Keep images under the 200 KB build budget unless listed as legacy assets
  in `scripts/build_catalog.py`.

## Local preview

```
cd Simple-With-Us
python3 -m http.server 8080
```

Open `http://localhost:8080/` for the homepage,
`http://localhost:8080/codecaps/` for the CodeCaps landing,
etc.

## License

Apache 2.0.  See [LICENSE](LICENSE).

## Public release manifest

The catalog and per-product availability sections are generated from [`apps/index.json`](apps/index.json).  Its schema and anonymous destination evidence are documented in [`docs/PUBLIC-CATALOG.md`](docs/PUBLIC-CATALOG.md).  Run `python3 scripts/build_catalog.py --check` before opening a PR.

## Product identity and release facts

`apps/index.json` records each edition separately. See [BotFleet](https://simplewithus.com/botfleet/) for self-hosted bots, model fallbacks, and routines; [AI Fleet Coordinator](https://simplewithus.com/ai-fleet-coordinator/) for work intake, reviews, and fleet tooling; and [Muster](https://simplewithus.com/muster/) for Mac fleet administration and the iPhone and iPad companion source.  The two Usage Monitor editions share a catalog family, with distinct Client and Local pages, icons, and invitations.  AI Fleet Coordinator and Muster link to public source without claiming a public binary release.

The generator maintains the shared logo, header, footer, app identity, and release actions across pages.  Platform labels distinguish public downloads, invitation-only testing, and source builds.  A product record or HTTP 200 does not by itself establish a usable store listing.

The homepage reads the [public service-status feed](https://status.simplewithus.com/index.json) supplied by Better Stack, with a permanent link to incident history.
