#!/usr/bin/env python3
"""Put each Noctalia bar's configured auto-hide mode back, output by output.

The niri-position service switches auto-hide off on every bar while its overlay
shows. This restores, on each connected output, the mode that output's bar is
configured with: a matching [bar.<name>.monitor.<match>] override wins over the
bar's own setting, first match in file order. Smart auto-hide takes precedence
over plain auto-hide, as in Noctalia.
"""

import json
import re
import subprocess
import tomllib


def run(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def outputs():
    """(connector, description) for each enabled Niri output."""
    try:
        data = json.loads(run("niri", "msg", "-j", "outputs"))
    except json.JSONDecodeError:
        return []
    result = []
    for connector, out in data.items():
        if out.get("logical") is None:
            continue
        parts = [out.get("make") or "", out.get("model") or "", out.get("serial") or "Unknown"]
        result.append((connector, " ".join(p for p in parts if p)))
    return result


def matches(selector, connector, description):
    if selector == connector:
        return True
    return re.search(r"(?<!\w)" + re.escape(selector) + r"(?!\w)", description) is not None


def override(bar, connector, description):
    for key, table in (bar.get("monitor") or {}).items():
        if isinstance(table, dict) and matches(table.get("match", key), connector, description):
            return table
    return {}


def mode(bar, monitor):
    def field(name):
        return monitor.get(name, bar.get(name, False))

    if field("smart_auto_hide"):
        return "smart"
    return "on" if field("auto_hide") else "off"


def main():
    try:
        config = tomllib.loads(run("noctalia", "msg", "config-get", "bar"))
    except tomllib.TOMLDecodeError:
        return
    connected = outputs()
    for name in config.get("order") or []:
        bar = config.get(name)
        if not isinstance(bar, dict):
            continue
        for connector, description in connected:
            monitor = override(bar, connector, description)
            if monitor.get("enabled", bar.get("enabled", True)) is False:
                continue
            run("noctalia", "msg", "bar-auto-hide-set", mode(bar, monitor), name, connector)


if __name__ == "__main__":
    main()
