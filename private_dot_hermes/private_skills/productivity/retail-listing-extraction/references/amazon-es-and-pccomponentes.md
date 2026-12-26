# Amazon.es and PcComponentes — scraping notes

Verified 2026-11. Reuse the param codes; they are stable for months at a time.

## Amazon.es

- **curl gets a 200 with an interstitial**, not products (no product markup, no ASINs).
  Do not read that 200 as success. Drive the headless Chromium that ships in
  `~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome` with
  `--headless=new --dump-dom --virtual-time-budget=12000`.
- **Do NOT pass a fresh `--user-data-dir`**: a clean profile lands on the cookies
  consent interstitial and yields zero results. The default profile carries the
  accepted consent and returns the full result page. (Profile lock is the trade-off:
  a run while a browser holds that profile fails — fail loudly, retry once.)
- When browsing the site directly, the banner can still be up: a search page that
  returns zero results while `document.body.innerText` opens with `Cookies y opciones
  de publicidad` is that interstitial, not an empty result set. Click the submit/button
  whose text starts `Aceptar` (or `Rechazar`), then **navigate again** — the click alone
  does not refill the results.
- Facet codes (`rh=` param, comma-separated, URL-encoded):

| Meaning | Param | Value |
|---|---|---|
| Price in cents | `p_36` | `50000-80000` = 500–800 € |
| RAM 16 GB | `p_n_feature_thirty-nine_browse-bin` | `8178996031` |
| SSD 500 GB & above | `p_n_g-101014849667111` | `88216693031` |
| Screen 40 cm & above (16") | `p_n_feature_three_browse-bin` | `212642737031` (34cm and below = `212642740031`, 35–39cm = `212642735031`) |
| Brand | `p_123` | ASUS `219979`, HP `308445`, Lenovo `391242`, Acer `247341`, Dell `241862` — join with `%7C` |
| Seller | `p_6` | `A1AT7YVPFBWXBL` = Amazon.es |
| Condition | `p_n_condition-type` | `15144009031` = New (renewed `15144011031`) |
| OS | `p_n_g-1004198069091` | `27413245031` = Win 11 Home (`27413244031` Pro, `949831031` DOS) |

- **There is no IPS/panel filter.** "Display Type" offers only LCD/LED, which is
  useless (all laptop panels are LCDs). Panel type must be read off each product page.
- **Facet data is unreliable.** With a 16 GB RAM filter applied the page still
  returns 8 GB machines — post-check the title (`8\s*GB\s*(?:de\s*)?(?:RAM|DDR)`,
  `, 8 GB,`) and drop them, and say how many you dropped.
- Parsing the dumped DOM: split on the marks for
  `data-component-type="s-search-result"`, then slice **back to the enclosing `<div`** —
  the `data-asin` attribute sits in the same tag *before* that mark, so a naive split
  on the mark loses every ASIN.
- Prices in the dumped HTML are `€749.00` (dot decimals), not the `749,00 €` the
  rendered page shows. Handle both.
- Unfiltered or lightly filtered sets at this price band are dominated by no-name
  marketplace brands (bvate, Elvatek, KANGQI TECH) and renewed 2019 MacBooks.
  Pin brands + `p_6` Amazon.es + condition New or the result set is noise.

## Amazon product page (dp) — per-SKU watchlist

The listing is for discovery; a specific model's price and stock come from its own
`/dp/<ASIN>` page, parsed from the same `--dump-dom` output:

| Field | Selector / string |
|---|---|
| Title | `id="productTitle"` (strip tags) |
| Buybox price | `id="corePrice_feature_div"` → first `a-offscreen` (`€699.00`) |
| Stock | plain text `In stock` / `Temporarily out of stock` (also `No disponible`) |
| Seller | the buybox's `Vendido por` / `Sold by`; a marketplace vendor in the buybox is the normal shape once the store's own batch sells out |
| Specs | the `<tr><td>key</td><td>value</td></tr>` details table: `Screen Size`, `Display Type` (sometimes literally `IPS`), `Native Resolution`, `Maximum Display Brightness`, `Item Weight`, `Lithium Battery Energy Content`, `Box Contents` (proves charger absence), `Product Warranty`, `Manufacturer Part Number` |

- The details table comes back in **English** even on amazon.es (the `--lang` flag only
  changes the UI chrome), so match English keys.
- A buybox taken over by a marketplace seller is the "deal is over" signal: price jumps
  and stock reads unavailable while the ASIN stays alive. Report it as a rise plus a
  stock change, not as the model being delisted.
- `Box Contents` / `Sin cargador incluido` is the fastest proof that a charger is not in
  the box, without opening a single image. amazon.es also prints a bare `Sin cargador`
  label in the `Recursos de seguridad y productos` block, and puts its own 65W USB-C
  charger in the "Compra junto con" slot — that is the landed-cost adder, not a guess.
- **The dp price is destination-dependent — check the address before quoting.** A plain
  `web_extract` (or a browser with no address set) resolves the page to a default or
  foreign location and returns an **export** price: VAT removed, international shipping
  added as its own line (`€40.65 delivery …`, `Deliver to United States`). The same SKU
  rendered `598,00€` with free delivery once the page carried
  `Entrega en <town> <postcode>`. Read `#glow-ingress-line2` first; if it is not the
  buyer's address, set it and re-read `#corePrice_feature_div`. The export figure is
  wrong by more than a rounding error (500€ vs 600€ class), and it silently becomes the
  headline number of the comparison.

## PcComponentes

- **Search pages are Cloudflare-gated** (`/buscar/?query=` → 403 `Just a moment...`,
  same in a browser). Category and product pages are not.
- Product pages carry JSON-LD (`id="microdata-product-script"`) with `offers.price`,
  `availability`, `seller` and `mpn` — much cheaper than a browser.
- **Plain curl works until it doesn't.** After a burst of requests (a watcher running
  hourly, or hand-testing the same page repeatedly) the WAF starts answering
  **403 Forbidden** to an otherwise identical request. Keep the curl path as the cheap
  default and fall back to the same headless-Chromium `--dump-dom` used for Amazon: the
  dumped DOM still carries the JSON-LD, so the parser does not change. A watchdog that
  only retries curl turns a recoverable block into a failed tick.
- The JSON-LD `seller` is the **buybox** seller, which is often a marketplace vendor.
  The store's own competing offer appears only in the page text:
  `Vendido también por PcComponentes (y otros vendedores) desde 704,99&nbsp;€`. Parse
  both and take the minimum when the user wants the store itself.
- That line renders with a **`&nbsp;`** between the number and the € sign. A regex
  written from the visible page (`([\d.]+,\d{2})\s*€`) matches nothing and returns
  `None` **silently**, so the comparison quietly falls back to the more expensive
  marketplace buybox. Allow `(?:&nbsp;|&#160;|\s)*` before the €, and treat an
  unexpected `None` on a field you expect to exist as a parse bug, not a missing offer.
- Charger/PSS inclusion is stated in the spec table as `*Cargador no incluido` — grep for it.

## Script-only (cron) jobs that need JS pages

- Shelling out to the `browser-harness` CLI (`browser-harness <<PY`) failed to bring up
  its daemon (`daemon default didn't come up`) while a browser session was live, so it is
  not a reliable base for a cron script. Spawn headless Chromium with `--dump-dom`
  instead — no daemon, no extra Python packages, and it returns the server-plus-JS DOM.
- A cron job's `script` must sit in `~/.hermes/scripts/` and be named by bare filename;
  absolute paths are rejected when the job is created.
