# Newsletter Cost Lab

Static site comparing newsletter platform costs, with prices verified against each vendor's own pricing page.

- `data/platforms.json` — all prices, limits and sources (edit this when prices change; bump `verified_on`)
- `build.py` — generates `site/` (run `GH_USER=... GH_REPO=... python3 build.py --base-url https://USER.github.io/REPO/`)
- `assets/` — CSS and the calculator script
- `publish.sh` — builds and force-pushes `site/` to the `gh-pages` branch, which GitHub Pages serves

## Visit and click statistics (GoatCounter)

- Every page loads GoatCounter (`https://newsletter-cost-lab.goatcounter.com`, no cookies). Dashboard: https://newsletter-cost-lab.goatcounter.com (TA's account).
- Clicks on links to other sites are counted as events named `<aff|out>-<platform id or host>:<page path>`, e.g. `aff-kit:/kit-pricing.html` (affiliate link to Kit clicked on the Kit pricing page) or `out-ghost:/ghost-pricing.html` (non-affiliate link). The code is `TRACKING` in build.py.
- In the sandbox, `gc.zgo.at` is unreachable, so Playwright checks show "Failed to load resource" console errors unless that host is stubbed: `await ctx.route('**/gc.zgo.at/**', r => r.fulfill({contentType: 'application/javascript', body: ''}))`.
- Visits from a browser that opened any page with `#toggle-goatcounter` once are not counted (used to exclude TA's and Claude's own checks).
