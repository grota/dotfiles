---
name: retail-listing-extraction
description: "Use when scraping retailer listings and prices."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Shopping, Prices, Retail, Scraping]
    related_skills: [product-price-monitor, regional-product-sourcing, citation-freshness]
---

# Retail Listing Extraction

Get authoritative product and price data out of a storefront's filtered listing, then
answer the buying question honestly. `product-price-monitor` owns the alert contract
(target, cooldown, state, silence); this skill owns how the numbers are obtained and
how the recommendation is framed. Upstream's `product-price-monitor` is read-only and
still scaffolds an **agent-mode** tick whose condition alerts on drops only — for a pure
price report wire a `no_agent` script (recipe in the `hermes-agent-local` skill's
cron-jobs reference) and take the change-detection rules from §4 below.

## When to Use

- The user pastes a store URL with filters applied and asks what qualifies, what it
  costs, or whether something is worth buying.
- A recurring watch needs a data source (a script the cron tick can run headless).
- Not for: reading a single product page (`web_extract` is enough), or catalogue
  research with no live prices.

## Procedure

### 1. Read the filter URL before trusting it

Parse every query parameter and classify it: exact match, range, or multi-value. A
parameter that reads like a dimension or price filter is very often a **maximum
bound**, so the returned set is wider than the user's ask.

Then check the set against the user's actual hard requirements in code, and report
both numbers: "N items, M of which actually qualify", naming which filter is not
doing what the user assumes. This is the single highest-value thing you say in the
first reply — the user built that URL and believes it means something it doesn't.

### 2. Try plain HTTP before reaching for a browser

`curl` the listing with a desktop UA, `Accept-Language`, and a realistic referer.
Most modern storefronts server-render the first page, so the products are already in
the HTML — a headless browser is only for the "load more" tail if a page parameter
does not exist.

Look for embedded state: `window.__PRELOADED_STATE__`, `__NEXT_DATA__`,
`__APOLLO_STATE__`, or a `<script type="application/json">` blob.

- Extract the object by **brace-matching** from the `=` after the variable name; a
  greedy regex will end at an inner object.
- The embedded JSON can contain bare JS `undefined`, which `json.loads` rejects.
  Neutralize it first: `re.sub(r'(?<=[:,\[])undefined', 'null', raw)`.
- Build a node index by typename / key prefix (products, prices, availability and
delivery are separate node families in an Apollo-style cache) and join by product id.

### 3. Paginate the way the site does, then reconcile the count

Find the site's own page parameter (usually `&page=N`) and walk until a page
contributes no new ids. Reconcile the union against the count the site prints itself
("N artículos", "N results") — **that number is the acceptance test**. If they
disagree, the extraction is wrong; do not report the subset.

An `/api/...` GraphQL or REST endpoint returning 403 to curl while the same site's
HTML returns 200 is ordinary bot protection on the API, not a blocked site.

### 4. Normalize, then persist

Keep current price, reference/strike price and discount percentage as **separate
fields**; never re-derive the discount from page text. Keep availability and shipping
as their own fields.

Write one script that does fetch → parse → compare, so the same code serves the
foreground answer and the cron tick. Keep a state file beside it with the last good
observation plus a short per-item price history, and abort under a sane minimum item
count rather than saving a short/empty result over good data.

**What counts as a change** — a watcher that only alerts on drops lies by omission:

- **A rise is a change.** With a trigger of `drops or new or gone`, an in-range price
  increase prints nothing. Put rises in the trigger and print old → new with the delta
  and an upward arrow. The question being asked is "is this still the price", not "did
  it get cheaper".
- **Leaving the set is not the same as sold out.** An item vanishes because it crossed
  the price cap, because the buybox flipped to a marketplace seller at a higher price,
  or because stock genuinely ended. Fetch its product page and report which — never
  print the stale price alone and call it "no longer available".
- **Watch the SKUs, not only the listing.** A filtered listing is a subset, so anything
  priced above its own cap is structurally invisible there: a capped item's rise *and*
  its restock can never appear. Keep an explicit list of the models the user is
  actually weighing and read each one's product page every tick, independent of the
  filters. The listing is discovery; the watchlist is monitoring.
- **Prove the trigger before scheduling.** Seed the state with an older value, run once
  and require the alert; run again and require silence. Then remove the seeded history
  so a fabricated entry does not sit in the state file.

### 5. Answer the buying question, don't dump the list

- **Cross-check the price at a second source** (another retailer, or the
  manufacturer's own shop) before calling anything a deal. Promo strike prices are
  frequently the seller's own inflated reference.
- **Compute the landed cost.** List what is not in the box — charger/PSU, operating
  system, cable, subscription — and add the site's own price for it. Note store
  service upsells too: they often cost more than the next SKU up.
- **Pick one and say why.** State the trade-off in one line, then recommend. A ranked
  table with no verdict is not an answer.
- **Lead with the verdict, then correct the premise.** When the user arrives with a
  belief ("it is 30€ more for the same machine, so avoid the risky option, right?"),
  answer yes/no first, then name which of their premises is wrong and what the real
  trade-off is. Quantify only the delta that matters for the workload they stated — a
  spec upgrade they will never perceive is not a reason to spend. Keep legal /
  licensing / compliance risk separate from "the thing will break", and say which
  failure mode is actually plausible instead of echoing their fear back at them.

### 6. A second retailer's page: prove identity before comparing price

When the user brings another vendor's listing of "the same" product, settle whether it
is the same machine **before** any price comparison: compare the manufacturer part
number (MPN), not the retail model code and not the chassis. A shared chassis proves
nothing — one 16" shell ships as an Intel and an AMD variant under different model
prefixes (`F1607CA` vs `M1607KA`) with different MPNs and identical weight, dimensions,
battery and panel, which is exactly what makes the two listings look interchangeable.
When the shells do match, the platform (cores/threads, iGPU, NPU) is the entire
difference, so that is what you compare and quantify: see
`references/laptop-spec-and-benchmark-checks.md`.

A spec field **missing from one retailer's sheet is not evidence the hardware lacks
it** — sheets are filled unevenly per chain. Confirm from the sheet that does list it,
or from the manufacturer, before telling the user "this one may not have X".

Then compare fully landed cost on both, including the seller behind each buybox.

## Pitfalls

- Trusting the filter URL: a size/price parameter that is really a max bound silently
  pads the list with smaller or cheaper variants the user did not ask for. Recount
  against the ask and say so unprompted.
- Concluding "this site can't be scraped" from an API 403 — the HTML usually carries
  the same data. The same goes for a **page** 403 that appears only after a burst of
  requests: keep the plain-HTTP path and fall back to headless Chromium `--dump-dom`
  (the dumped DOM carries the same JSON-LD/embedded state), instead of letting a
  recoverable block become a failed watch tick.
- Parsing the SSR payload with a regex instead of brace-matching, and forgetting that
  `undefined` is not JSON.
- `json.loads` failing at a random offset is almost always a JS literal or a duplicate
  key in the payload, not corruption — read the offset before blaming the fetch.
- A field that comes back empty when the page plainly shows it is a **parse bug, not a
  missing offer**: `&nbsp;` before the € sign (`704,99&nbsp;€`), `1.234,56` vs `1,234.56`
  decimals, and € before vs after the number all defeat a regex written from the
  rendered page. The failure is silent — the script then compares a worse price (the
  marketplace buybox instead of the store's own offer) and reports it as fact. Normalise
  first (`re.sub(r'\s+', ' ', ...)`, strip `&nbsp;`/`&#160;`) and assert the field is
  populated before trusting a comparison built on it.
- Treating the strike price as market value. A "-27%" badge on a store's own promo
  page means nothing until a second retailer agrees.
- Reading a product price off a page that resolved to the wrong delivery address. A
  geo-priced store serves an **export** price to a default or foreign location — VAT
  stripped and international shipping added as its own line — while the same SKU shows
  a different, VAT-inclusive number for the buyer's postcode. Confirm the address the
  page thinks it has, fix it, then re-read the price before quoting anything.
- Forgetting the missing-accessory adder: a laptop without a charger is not a 699€
  laptop, and the cheap OS-less SKU is not cheaper than the OS-included one when the
  gap is smaller than the cost of doing the install yourself. Licence routes, the
  install-day traps and how to state the risk: `references/os-less-and-windows-licensing.md`.
- Matching an accessory on wattage instead of connector standard: a "universal 65W
  laptop charger" with DC barrel tips cannot charge a machine that takes only USB-C
  Power Delivery. Check the charging port first — wattage is necessary, not
  sufficient, and the wrong-standard part is a refund, not a purchase.
- Quoting the buybox price as "the store's price" without naming the seller. A
  marketplace puts a third party in the buybox while the store's own offer sits lower
  down ("Vendido también por <store> … desde X€"); warranty, returns and delivery all
  follow the seller, so name it and prefer store-direct when the gap is cents.
- Guessing catalogue slugs (they 404) or retrying a Cloudflare-gated search endpoint.
  Find product URLs with a `site:` web search and fetch the product pages, which are
  usually still served fine to plain curl.
- Quoting an aggregator's "lowest price" as if it were buyable. A comparison site's
  cheapest offer is often a dead promo, and its own search snippet can lag its live
  page: open the retailer's own store and confirm the SKU is still listed before
  presenting it. If it is gone, say the lead is dead — do not leave it standing as an
  option the user can act on.
- Inventing friction you have not checked. Before telling the user they need a second
  order, a separate trip or an extra delivery for a missing accessory, look for that
  accessory in the same store: a charger sold on the same site with next-day delivery
  is one basket. An unverified "you will have to go back" costs credibility on every
  number in the same answer.
- Overwriting last-good state from a partial fetch — a failed scrape is unknown state,
  never a price of zero.

## Verification

- [ ] Extracted count equals the count the site prints for that filtered set.
- [ ] Each user hard requirement checked against parsed fields, not eyeballed from titles.
- [ ] A second retailer's SKU confirmed by manufacturer P/N, not by model code.
- [ ] Top pick price cross-checked at a second source, read with the buyer's own
      delivery address (no export / VAT-excluded number).
- [ ] Performance delta taken from one benchmark source applied to both chips, with the
      thin-chassis caveat stated — not from marketing copy or two different sources.
- [ ] Buybox seller named, and the store-direct offer compared.
- [ ] Landed cost includes missing accessories and service add-ons.
- [ ] The comparison alerts on rises as well as drops, and the watched SKUs are
      tracked from their own pages rather than only through the filtered listing.
- [ ] Any aggregator-sourced low was re-verified at the retailer's own listing.
- [ ] The script aborts rather than saving on a short or empty fetch.

## Site notes

- MediaMarkt ES: `references/mediamarkt-es.md`.
- Amazon.es and PcComponentes: `references/amazon-es-and-pccomponentes.md` —
  Amazon blocks curl (drive headless Chromium `--dump-dom`, default profile, no
  temp `--user-data-dir`), facet codes, no IPS filter exists, and facet data lies;
  PcComponentes search is Cloudflare-gated while product pages serve plain-curl
  JSON-LD until a request burst flips them to 403 (keep the chromium fallback ready).
- PcComponentes ES: `references/pccomponentes-es.md`.
- Comparing two laptop SKUs (identity, spec grid, benchmark line, answer shape):
  `references/laptop-spec-and-benchmark-checks.md`.
- OS-less SKUs, Windows licensing and install-day traps:
  `references/os-less-and-windows-licensing.md`.
