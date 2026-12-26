# PcComponentes ES (pccomponentes.com)

Product pages read fine over plain curl. Search, category pages and the API do not —
see "Finding products" below for the working route.

## Product page

`https://www.pccomponentes.com/<slug>` returns 200 to curl with a desktop UA (~1 MB).
Two JSON-LD blocks carry the authoritative data. Match on the **`id`**, not on
`type="application/ld+json"`: the tag also carries `data-rh`, so an attribute-order
regex silently matches nothing.

| id | Holds |
|---|---|
| `microdata-product-script` | `name`, `brand`, `model` / `mpn` (= the manufacturer **P/N**, the key to cross-retailer identity), `productID`, `description`, `image[]` |
| `microdata-breadcrumblist-script` | breadcrumb path (category chain) |

Inside the Product block, `offers` carries the buying facts:

- `price` (string), `priceCurrency`, `availability` (`…/InStock`, `…/OutOfStock`).
- `seller` and `offeredBy.name` — **who actually sells it**. That is the buybox
  seller, and on marketplace listings it is not PcComponentes.
- `priceValidUntil` — usually tomorrow. It is a feed-validity date, not the end of a
  campaign; never present it as one.
- `shippingDetails.shippingRate.value`.

The rendered page adds facts the JSON-LD lacks: `P/N: <mpn> | Cod. Artículo: <id>`,
the delivery window, a per-product returns date, `Vendido y enviado por <seller>`, and
— whenever a marketplace seller holds the buybox — `Vendido también por PcComponentes
(y otros vendedores) desde X€`. Always pull that store-direct offer: it is often a few
cents cheaper and it puts warranty and returns with the store instead of a third party.

A price that looks absurdly low, or a `null` seller, means you parsed a related-product
card or an out-of-stock block. Check `availability` before trusting any price.

## Spec table

The page body renders specs as `Campo | valor` lines (pipe-rendered from a definition
list):

```
Pantalla | 16" IPS-Level, WUXGA (1920 x 1200), 16:10, 300 nits, antirreflejo
Cámara   | Full HD, infrarroja IR, privacy shutter, Windows Hello
Batería  | 42 Wh, 3 celdas, no extraíble
*Cargador no incluido
```

The charger exclusion is a bare `*Cargador no incluido` line after the battery — grep
the whole spec block, not only the `key | value` pairs, or you will report a
charger-less laptop as charger-included. This sheet also states the camera module
plainly (infrared / Windows Hello), which is often exactly the field another retailer
leaves out.

## Finding products (the gate)

`/buscar/?query=…` answers **HTTP 403 "Just a moment..."** to curl, and the same
challenge shows up as a Turnstile checkbox in a headless browser. Guessed catalogue
slugs (`/cargadores`, `/categorias/cargadores`, `/accesorios-portatiles/cargadores`)
all 404.

Working route: `web_search` with `site:pccomponentes.com <brand> <model> <attribute>`
— the result snippets already carry price, seller and spec fragments — then curl the
product URL. Product pages are not gated, so a price watch must key on **product
URLs** and never on a search query.

## Purchase quirks

- **Charging standard beats wattage.** These thin laptops take 65 W **USB-C PD**.
  `Tech One Tech PD TEC2273` (65 W, includes a 1.2 m USB-C→USB-C 5 A cable) and
  `PcCom Essential` 65 W are the sane picks; `dbramante1928` and `Aisens` units often
  ship body-only, so add a cable. The `Nox NXPWR65NB` / `NXPWR90NB` "cargador para
  portátil" are universal **DC barrel-tip** supplies (15–20 V plugs for older
  machines) — useless here despite the wattage, and buyers say so in the reviews.
- Reviews on a new SKU are single-digit counts. A 3.6/5 from 7 opinions is not a
  quality signal in either direction; say it is thin rather than leaning on it.
- Per-product "Devolución gratis y hasta <date>" is a promotional window, not the
  statutory one — quote the date from the page if you cite it.
