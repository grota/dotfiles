# MediaMarkt ES (mediamarkt.es)

Verified working recipe. No login, no browser needed for the product list.

## Listing page

`https://www.mediamarkt.es/es/list/<slug>?query=...&<filters>&page=N`

- **12 products per page.** Append `&page=1`, `&page=2`, … — this works with plain
  curl and is the same parameter the client uses. Walk until a page adds no new ids.
- The DOM path (browser) needs the button `Mostrar 12 productos más` (text varies with
  the remaining count) — click it once per 12.
- Filter params are plain query keys, e.g. `capacityES=512 GB`,
  `currentprice=9.0-800.0`, `displayInInch=6.0-16.0`, `marketplace=MediaMarkt`,
  `panelType=IPS (In-Plane Switching)`, `promotions=Semanas Black`, `ramES=16 GB RAM`.
  `currentprice` and `displayInInch` are **ranges (lo-hi), i.e. upper bounds** —
  `displayInInch=6.0-16.0` returns 13", 14" and 15.6" machines, not 16" ones.

## Payload

`window.__PRELOADED_STATE__ = {...}` → `.apolloState`, a flat map keyed
`Type:locale:id`. Replace bare `undefined` with `null` before `json.loads`.

| Key prefix | Fields used |
|---|---|
| `GraphqlProduct:` | `id`, `title`, `url` (relative, prefix with the host), `manufacturer`, `breadcrumbs` |
| `CofrPriceFeature:` | `price.amount`, `promoPrice.amount`, `strikePrice.amount` (+`type`, `XOP` = reference), `discountPercentage`, `shippingCost`, `vatRate` |
| `CofrOnlineStatusFeature:` | `isAvailableAndBuyable`, `isAvailableForDelivery`, `onlineStatus` |
| `CofrDeliveryFeature:` / `CofrPickupFeature:` | delivery dates / store pickup |

Id join: the `GraphqlProduct:` key ends with the product id; `CofrPriceFeature.id` is
`Media:es:<productId>`. Use `promoPrice.amount` when present, else `price.amount`.

`/api/v1/graphql?operationName=SearchV4&extensions={persistedQuery...}` returns **403
to curl** (bot protection) — the HTML path above returns 200. Don't fight the API.

## Product page (one plain-curl fetch, no browser)

One `/es/product/_…-<id>.html` at 200 carries price, availability and the full spec
sheet. Two independent sources inside it:

- **JSON-LD** block with `"@type": "BuyAction"`: `object.name` / `object.gtin13` /
  `object.sku`, `object.offers.price`, `offers.availability`,
  `offers.shippingDetails.shippingRate.value`, and `offers.priceSpecification[]` — the
  entry whose `priceType` ends in `StrikethroughPrice` is the strike price.
  `offers.addOn[]` is the service upsell list with prices (configuración, garantía,
  antivirus). Use this for the quote; it is far less error-prone than the rendered price
  block.
- **`__PRELOADED_STATE__.apolloState`** for specs. `GraphqlProduct:Media:es-ES:<id>`
  (`rawTitle`, `ean`, `url`, `variants`) → `featureGroupsWithProductId.__ref` →
  `GraphqlProductFeatureGroups:<id>.featureGroups[]`, each group a `featureGroupName`
  plus `features[]` of inline `{name, value, unit}`. Name→value is direct, no tab
  splitting. High-value keys: `Procesador`, `Número de núcleos de procesador`,
  `Modelo de tarjeta gráfica`, `Tipo de panel`, `Tipo de pantalla`, `Brillo`, `Resolución`,
  `Características Pantalla` (nits / gamut / Hz in one string), `Tipo de RAM`,
  `Max. Memoria RAM`, `Ranuras RAM totales`, `Autonomía`, `Capacidad batería`,
  `Capacidad de alimentación`, `Cargador USB-C incluido`, `Contenido de la caja`,
  `Conexiones`, `Peso (según el fabricante)`, `Dimensiones / Peso`, and under
  `Características generales` the `Manufacturer Part Number (MPN)`.

`Contenido de la caja` + `Cargador USB-C incluido` settle the charger question without
images, and the MPN is what answers "is this the same machine as the other shop's?".

Traps:

- The rendered spec table (`Características técnicas` as `key\tvalue` lines) is **not in
the plain-curl HTML on every page** — it is client-rendered on some layouts, so a
  fetch returns the heading three times and no table. That is a missing render, not a
  missing spec sheet: parse `apolloState` instead of concluding "no specs", and only use
  the tab-separated table when it actually appears.
- If you do use the rendered table: above it sits a `Muestra solo las diferencias`
  comparison table that is also tab-separated, with the **compared product in the
  right-hand column**. Reading that table attributes another machine's OS/weight to the
  one you are looking at. Slice from the *last* `Características técnicas` to stay in the
  single-column part.
- The same page's state can carry a second `GraphqlProduct:` for the same model — an
  `assortmentType: MARKETPLACE` reseller listing with the same `ean` but a rewritten
  title (`Copilot+ PC`, `Windows 11 Home, idioma del teclado: ES`, …). Its
  `CofrPriceFeature.price` is `null` and `CofrOnlineStatusFeature.onlineStatus` is
  `NO_VALID_MP_OFFER_PRICE`: it is an "otros vendedores" placeholder, not a cheaper
  offer. Do not quote it, and do not read the reseller title as a real second SKU or as
  a Copilot+ badge on the machine you are looking at.

## Laptop purchase quirks worth stating to the user

- **Many SKUs ship without a charger** (EU common-charger directive; the page carries
  a `No olvides tu cargador` upsell). 65W USB-C units on the same site run ~20–31€
  (Lenovo 19,99€ / HP 29,99€ / Hama GaN 30,99€). Add it to the comparison.
- The brand-original charger is a catalogue item too and can be priced exactly from the
  same `apolloState` by product id — e.g. ASUS AC68-00 68W USB-C at 29,90€ — instead of
  estimating. Prefer the original for an ASUS/HP/Lenovo machine and say which one you
  added, since a generic 65W USB-C PD unit is the cheaper option worth naming.
- **`Sin sistema operativo` / `SSO` / `FreeDOS`** = no OS in the box. MediaMarkt sells
  `Sistema Operativo + Instalación` at ~59,99€ — often more than the price gap to the
  Windows-included SKU of the same chassis, so check before recommending the service.
- FreeDOS units on a Core Ultra platform are fine to install Windows on (fTPM present)
  but have **no Ethernet port** — prepare the Wi-Fi driver on the install USB, since
  OOBE wants a network.
- Campaign strike prices are the seller's own reference. Cross-check one candidate at
  another Spanish retailer (El Corte Inglés, PcComponentes) before calling it a deal.
- Campaign windows are dated on the product page (`Semanas Black` runs in weekly slabs)
  and prices can rebound between slabs — a daily watch is enough, not hourly.
