# Comparing two laptop SKUs: identity, specs, performance, verdict

For "are these the same machine / which do I buy" between two listings. Prices,
availability and charger inclusion come from the retailer references; this file is how
to build the spec grid, the performance line and the answer.

## 1. Identity before price

Compare `Manufacturer Part Number`. Not the model code, not the chassis. The same shell
routinely ships as an Intel and an AMD variant with different MPNs — identical weight,
dimensions, battery and panel — and that is precisely why the two listings look
interchangeable. Worked example (ASUS Vivobook 16, both 1.88 kg / 42 Wh / 1920x1200 IPS
300 nits 45% NTSC 60 Hz / 2x USB-C 3.2 Gen1 + 2x USB-A + HDMI, neither with a charger):

| | F1607CA-MB312W | M1607KA-MB171W |
|---|---|---|
| MPN | 90NB15A2-M00PJ0 | 90NB15F2-M00BE0 |
| CPU | Core Ultra 5 225H, 14C/14T (4P+8E+2LPE), 4.9 GHz, 18 MB L3 | Ryzen AI 5 330, 4C/8T (1x Zen5 4.5 GHz + 3x Zen5c), 8 MB L3 |
| iGPU | Arc 130T, 7-8 Xe cores | Radeon 820M, 2 CU / 128 shaders |
| NPU | 13 TOPS -> not Copilot+ | 50 TOPS -> Copilot+ |

When the shells match, the platform is the entire difference: say so in one line and
spend the rest of the answer on price and on the workload.

## 2. Fill the grid from both sheets

CPU cores/threads/P-E split + L3, iGPU model, NPU TOPS, RAM type and slots, SSD
interface, panel (resolution, IPS/OLED, nits, colour gamut, Hz), battery Wh, charger in
the box + wattage + connector, weight/dimensions, port list, webcam (IR = Windows Hello
face unlock), Wi-Fi/BT, OS, warranty. A blank cell is blank on *that* sheet — not proof
the hardware lacks the feature.

## 3. Performance: one source, both chips

`https://www.cpubenchmark.net/cpu.php?cpu=<Name>&id=<id>` — read `Average CPU Mark`
(= the Multithread Rating shown next to it) and `Single Thread Rating`, and note the
sample count. Same methodology on both sides, so the ratio is defensible: 225H
28,098 / 4,257 vs AI 5 330 12,721 / 3,505 = ~2.2x multithread, ~1.21x single.

- Present the ratio as **peak**, and in the same breath say a ~1.8 kg / 42 Wh chassis
  cannot hold a 115 W-PL2 part at its benchmark clock. That caveat is also the argument
  against paying for cores the body cannot feed.
- Core/thread counts come from a CPU database (Intel ARK, notebookcheck), not the
  retailer sheet: the identical `Nº de procesadores: 4` field means "4 cores" on one
  part and "4 P-cores out of 14" on another.
- notebookcheck `.net` 404s on recently launched parts; the `.nl` mirror serves the same
  spec table (core split, cache, TDP, GPU CUs, NPU TOPS, process node).
- **Copilot+ needs a 40+ TOPS NPU.** "Total/platform TOPS" (CPU + GPU + NPU) is marketing
  arithmetic: 13 NPU TOPS is not Copilot+ no matter how large the total, and a marketplace
  listing's "Copilot+ PC" in the title is a reseller string, not a certification.

## 4. Which deltas matter for the stated workload

- Video calls/hosting, browsing, Office: panel, webcam/mic, battery, weight and keyboard
  decide the experience; cores past ~4 are not perceived. Do not sell an upgrade the user
  will never notice.
- Recording or streaming alongside the call (OBS, screen capture), video editing, VMs:
  threads and iGPU become real, and the multithread delta deserves naming — this is the
  case where the peak ratio overstates least.

## 5. Answer shape

Verdict sentence first ("No — different machines"), then the identity/spec table with the
MPN row, then a **"what is identical"** list (it kills the same-machine confusion faster
than any argument), the performance line with its source, landed cost on both sides with
the missing charger added from each store's own catalogue, and finally one trade-off plus
one pick. Mention a store's strike price only when it is doing work in the argument — an
uncorroborated "-30%" reference price is a reason to distrust the listing, not a deal.
