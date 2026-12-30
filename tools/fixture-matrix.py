#!/usr/bin/env python3
"""Build docs/fixtures.md: every amaran fixture the app knows, what amble-home maps
for it, and what has actually been tested.

Sources: the amaran Desktop app's own tables (product.json: model code -> name and
series; fixture_config.json: model code + hardware version -> capabilities). They
ship inside the app bundle and carry no user data. The TESTED table below is
maintained by hand from hardware evidence on issues; everything else is derived.

  python3 tools/fixture-matrix.py [--config <dir with product.json + fixture_config.json>] [--out docs/fixtures.md]
"""
import argparse, datetime, json, os, sys

DEFAULT_CONFIG = "/Applications/amaran Desktop.app/Contents/Resources/config"

# Hand-maintained. Keyed by model code. Each entry: status, note (issue/date).
# "tested"      = driven from Home Assistant through amble-home, with status read-back.
# "reported"    = a user reports it does not work; the note says what and where.
# "option"      = ignores a box at its own address; obeys with the experimental "Send as the amaran app" option on (Edit page, Advanced).
# "production"  = drives the author's studio daily through an amble-home box since 2026-10-27; every mapped command in daily HA use.
TESTED = {
    "40015": ("tested", "P60c: on/off, brightness, CCT, HSI, green/magenta, status read-back; milestone 2–4 acceptance, 2026-10-26"),
    "40095": ("production", "studio tubes (two); daily HA use since 2026-10-27"),
    "40025": ("tested", "two units ran the author's studio daily through an amble-home box from 2026-10-27 to 2026-11-22; since replaced"),
    "400J5": ("tested", "ran the author's studio daily through an amble-home box from 2026-10-27 to 2026-11-16; since replaced"),
    "40085": ("production", "studio hair light; daily HA use since 2026-10-27"),
    "400U5": ("production", "in the author's studio; daily HA use since 2026-10-27 (two units until 2026-11, one since); a unit updated to the latest fixture firmware (Control 1.7, BLE 2.01 on BLE hardware 4.0) still obeys the box, on/off and brightness read back, 2026-12-03"),
    "04005": ("production", "studio bulb (Aputure Accent B7c); paired in the amaran app after the studio was live, imported through the account door with Refresh on the running production box, then from HA on/off, brightness across the range and a range of colors; 2026-11-04"),
    "40145": ("production", "studio Ray 60c; paired in the amaran app, imported through the account door on the running production box, then from HA on/off, brightness 1–100 %, CCT 2300–10000 K and HSI colors, each read back from the fixture; green/magenta sent; 2026-11-16"),
    "401C5": ("production", "studio key (Halo 100x); imported through the account door on the running production box, then from HA on/off, brightness 1–100 %, CCT 2700–6500 K, each read back from the fixture; 2026-11-22"),
    "401B5": ("production", "studio fill (Halo 60x); imported through the account door on the running production box, then from HA on/off, brightness 1–100 %, CCT 2700–6500 K, each read back from the fixture; 2026-11-22"),
    "400Z5": ("tested", "Verge Max: imported through the account door, then from HA on/off, brightness 1–100 %, CCT 2700/5000/6500 K, each read back; 2026-10-29"),
    "40035": ("tested", "reported by a user (#4, 2026-11-29): release 1.1.5 on a Freenove ESP32-S3, imported through the account door, then from HA on/off, brightness 1–100 %, CCT 2700–6500 K and a quick run of brightness changes, each read back from the fixture"),
    "400C5": ("tested", "reported by a user (#24, 2026-12-30): release 1.2.1, imported through the account door, works from the box and from Home Assistant; no per-function read-back was reported"),
    "05008": ("tested", "reported by a user (#4, 2026-11-29): release 1.1.5 on a Freenove ESP32-S3, imported through the account door, then from HA on/off, brightness 1–100 %, CCT 3200–6500 K, HSI colors and a quick run of brightness changes, each read back from the fixture"),
    "05010": ("option", "ignores a box that sends from its own address and obeys once *Send as the amaran app* is on: on/off, brightness, HSI color and status read-back on the author's bench (#22, 2026-12-06; factory firmware Control 2.5, BLE 1.69), alongside the amaran app, through two re-pairings. First reported on #18; that user's plain MC works without the option"),
    "000F5": ("reported", "a user reports (#18, 2026-12-01) that an MT Pro on current fixture firmware answers status requests but ignores every command from the box, while other models on the same mesh obey; not confirmed on a second unit. The MC Pro behaves the same way and obeys with the experimental *Send as the amaran app* option (#22); that option is the thing to try, and nobody has yet reported an MT Pro with it"),
}
EXPECTED_SOON = {  # exact model name -> note; on order or arriving, a row people can watch
}


def flag(v):
    return str(v) in ("1", "true", "True")


def kelvin(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n * 100 if n < 1000 else n


def family(c):
    if c is None:
        return "unknown"
    pix = int(c.get("pixel_num") or 0)
    if flag(c.get("hsi_support")) or flag(c.get("rgb_support")):
        return "pixel color" if pix > 1 else "color (HSI)"
    if flag(c.get("cct_support")):
        lo, hi = kelvin(c.get("product_cct_min")), kelvin(c.get("product_cct_max"))
        return "bi-color (CCT)" if lo != hi else "single color"
    return "single color"


def mapped(c):
    if c is None:
        return "on/off, brightness (capabilities unknown to the app table)"
    out = ["on/off", "brightness"]
    if flag(c.get("cct_support")):
        lo, hi = kelvin(c.get("product_cct_min")), kelvin(c.get("product_cct_max"))
        out.append(f"CCT {lo}–{hi} K" if lo and hi and lo != hi else "CCT (fixed)")
    if flag(c.get("hsi_support")):
        out.append("HSI color")
    if flag(c.get("gm_support")):
        out.append("green/magenta")
    return ", ".join(out)


def not_mapped(c):
    if c is None:
        return ""
    skipped = []
    if any(flag(v) for k, v in c.items() if k.startswith(("systemfx", "pixelfx", "magic_pixelfx", "manualfx", "musicfx", "programfx", "pickerfx"))):
        skipped.append("effects")
    if int(c.get("pixel_num") or 0) > 1 or flag(c.get("partition_support")):
        skipped.append("per-pixel/partition control")
    if flag(c.get("xy_support")):
        skipped.append("xy color")
    if flag(c.get("gel_support")) or flag(c.get("adv_gel_support")):
        skipped.append("gels")
    if flag(c.get("motion_support")):
        skipped.append("motion")
    return ", ".join(skipped)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "docs", "fixtures.md"))
    a = ap.parse_args()
    products = json.load(open(os.path.join(a.config, "product.json")))
    caps = json.load(open(os.path.join(a.config, "fixture_config.json")))
    fixtures = [p for p in products if p.get("attr_tag") == "fixture"]
    by_code = {}
    for key, c in caps.items():
        parts = key.split("_")
        if len(parts) >= 3 and parts[0] == "fixture":
            by_code.setdefault(parts[1], {})[parts[2]] = c

    rows = []
    for p in sorted(fixtures, key=lambda x: (x.get("vendor_name") != "amaran", x.get("vendor_name") or "", x.get("series_name") or "", x.get("name") or "")):
        code = p["hex"]
        versions = by_code.get(code, {})
        c = versions[max(versions)] if versions else None  # newest hardware version
        fam = family(c)
        brand = p.get("vendor_name") or "–"
        st = TESTED.get(code)
        if st:
            status = {"tested": "**Tested**", "production": "**Production**", "reported": "**Reported not working**", "option": "**Works with the experimental option**"}[st[0]]
            note = st[1]
        else:
            soon = EXPECTED_SOON.get(p["name"].strip())
            if soon:
                status, note = "Arriving", soon
            elif c is None:
                status, note = "Unknown", "no capability entry in the app table; the importer falls back to on/off + brightness"
            else:
                if brand != "amaran":
                    status, note = "Untested", f"{brand}-branded, outside the amaran range the project is built and tested for; the app's table gives it the same capability flags as a tested fixture, so it may work; nobody has driven one"
                else:
                    status, note = "Expected", "same mesh protocol and capability flags as a tested fixture; not yet driven"
        rows.append((brand, p.get("series_name") or "", p["name"], code, ", ".join(sorted(versions)) or "–", fam, mapped(c), not_mapped(c), status, note))

    counts = {}
    for r in rows:
        counts[r[8]] = counts.get(r[8], 0) + 1
    today = datetime.date.today().isoformat()
    lines = [
        "# Fixture support matrix",
        "",
        f"Generated {today} by `tools/fixture-matrix.py` from the amaran Desktop app's own tables (`product.json`, `fixture_config.json`, app bundle v1.1.03). Regenerate after an app update or a new test; edit the `TESTED` table in the script, never this file.",
        "",
        "**Scope.** amble-home is built and tested for **amaran** lights with Home Assistant (decision 2026-12-01). The amaran app also pairs Aputure and SGC lights, and they share many of the same commands, so they may work: two Aputure models do (the Accent B7c and the MC). Two obey only the amaran app's own mesh address and ignore a box at its own: the MC Pro, which works once the experimental *Send as the amaran app* option is turned on (#22), and the MT Pro, which a user reports not working (#18) and which nobody has yet tried with that option. The cause is not known. It is not the Bluetooth module: both report BLE firmware 1.69 on BLE hardware 2.0 in the amaran app, and so does the amaran P60c on the author's bench, which works. The rest are listed as *Untested*, with no promise either way. A report from anyone who runs one is welcome on an issue.",
        "",
        "**How to read it.** amble-home speaks the mesh's generic light commands (on/off, brightness, color temperature, HSI color, green/magenta, status). An amaran fixture that the app table says supports one of those should work the same way the tested ones do: across the amaran range the protocol has not changed per model, only the capability flags. Effects, per-pixel control, gels and motion are app features and are not mapped (standing rule 3: the amaran app stays the source of truth for the mesh; HA scenes cover the rest).",
        "",
        "| Status | Meaning |",
        "|---|---|",
        "| **Tested** | driven from Home Assistant through amble-home with status read-back; evidence on the issue named |",
        "| Production | drives the author's studio daily through an amble-home box since 2026-10-27 |",
        "| Arriving | a unit is on its way; tested on arrival |",
        "| Expected | an amaran light whose capability flags match a tested fixture; nobody has driven one through amble-home yet |",
        "| Untested | an Aputure or SGC light the amaran app can pair; its capability flags match a tested fixture, so it may work, but it is outside the range the project is built for and nobody has driven one |",
        "| **Reported not working** | a user reports the box cannot drive it; the note says what was seen and names the issue |",
        "| **Works with the experimental option** | ignores a box that sends from its own address; obeys when *Send as the amaran app* is turned on under Advanced on the box's Edit page. The option is experimental and applies to every light on that box |",
        "| Unknown | the app table has no capability entry; the importer falls back to on/off and brightness |",
        "",
        "Counts: " + ", ".join(f"{k.replace('**', '')} {v}" for k, v in sorted(counts.items())) + f" ({len(rows)} fixtures).",
        "",
        "| Brand | Series | Model | Code | HW | Family | amble-home maps | Not mapped | Status | Note |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    lines += [
        "",
        "## Families, for buying one of each",
        "",
        "- **color (HSI)**: full color plus CCT; the P60c is this family and is tested.",
        "- **bi-color (CCT)**: warm-to-cool white only, some with green/magenta; the studio keys are this family.",
        "- **pixel color**: tubes and bars with many pixels; amble-home drives them as one color (no per-pixel control). Nobody has driven one that works yet: the only one tried, the MT Pro, ignores the box's commands (#18). The MC Pro, which is not a pixel light, did the same until *Send as the amaran app* was turned on (#22), so the family is probably not the cause and that option is the thing to try.",
        "- **single color**: daylight-only COBs; on/off and brightness only.",
        "",
        "## Facts carried from the studio bridge (`docs/origin.md`)",
        "",
        "- Commands are Telink vendor-model opcodes: on/off, brightness 0–1000, CCT (Kelvin + intensity), HSI (hue, saturation, intensity), status request. Fixtures reply to the app's address `0x0001`; the box overhears.",
        "- HSI and CCT are exclusive modes on the fixture; the last one sent wins, and a fixture remembers its look while off.",
        "- Group `0xC000` and broadcast `0xFFFF` reach every fixture; amble-home never uses them outside an explicit production build, and nothing today needs them.",
        "",
    ]
    with open(a.out, "w") as f:
        f.write("\n".join(lines))
    print(f"wrote {os.path.normpath(a.out)}: {len(rows)} fixtures; " + ", ".join(f"{k.replace('**', '')} {v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    sys.exit(main())
