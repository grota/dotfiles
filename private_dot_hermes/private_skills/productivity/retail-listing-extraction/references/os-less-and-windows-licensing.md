# OS-less SKUs, and getting Windows onto one

Advisor notes for the "this laptop is 150 € cheaper because it ships with FreeDOS"
question, and for what happens after the user buys it.

## 1. Licence maths belongs in the landed-cost table

An OS-less SKU is only cheaper if the OS you put on it is cheaper than the gap:

| Route | Typical cost | Consequence |
|---|---|---|
| Windows SKU included | 0 extra | OEM licence tied to that machine forever |
| Retail licence | ~120–150 € | transferable to a future machine; OEM is not |
| Cheap OEM key from a reseller | ~15–30 € | grey, sometimes revoked |
| Activation script (MAS / HWID) | 0 € | circumvention, not a licence |
| Unactivated install | 0 € | fully functional; watermark + locked personalisation; no lockout |

- A gap under ~30 € means buy the Windows SKU: that is the only way to a legitimate
  licence at that price, and it removes the install afternoon.
- A store's own "OS + installation" service is often priced above the next SKU up —
  quote it before recommending either (a 60 € install service against a 30 € gap is a
  clear no).
- The saving worth protecting is usually the machine *being available*, not the licence:
  the real cost of the OS-less route is an afternoon plus downtime on a working day.

## 2. Install-day traps that have nothing to do with licensing

Activation never affects drivers, boot or compatibility. The risks are these:

- **No Ethernet port + an unrecognised Wi-Fi card strands OOBE** with no network and no
  way to fetch a driver. Put the Wi-Fi driver on the installation USB first, or have a
  USB-C→RJ45 adapter.
- **No PSU in the box** (ordinary in the EU under the common-charger rule) — Setup refuses
  to install on a low battery, so buy the 65 W USB-C PD charger at the same time.
- **OOBE requires internet and a Microsoft account.** Bypasses decay: `oobe\bypassnro` was
  removed in March 2025, `start ms-cxh:localonly` still works on current stable builds but
  is being closed in newer ones. Plan the fallback (throwaway MS account), don't depend on
  a trick.
- **Auto device encryption** switches on once the machine signs in with a Microsoft
  account: save the BitLocker recovery key or a later firmware change locks the user out.
- Secure Boot on and fTPM/PTT enabled; an OS-less unit can ship with Secure Boot off.

## 3. Stating the risk of an activation script without editorialising

- It is licence circumvention, not a licence. There is no evidence of account bans or mass
  revocation of HWID licences, and activation does not gate OS access — an unlicensed
  Windows still boots, so "they will lock the machine" is not a real mechanism.
- Realistic costs: antivirus flags the script (use the project's manual steps or a
  temporary exclusion, not a permanent one on a working machine), and a self-employed or
  business user faces an audit/compliance question a personal user does not.
- The licence is bound to the hardware ID, so it survives updates and re-arms after a
  reinstall on the same machine.

## 4. x86 versus ARM64 when the machine is a work tool

An ARM64 Windows laptop is excellent for browsing and native apps and can refuse legacy
x86 utilities, some printers/scanners and older corporate VPN clients. Check the one
specific program the user depends on before recommending it; when the workload is
"browser plus video calls", say so plainly and prefer x86 if the price gap is small.
