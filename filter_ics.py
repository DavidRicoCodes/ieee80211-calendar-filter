#!/usr/bin/env python3
"""
Filter the public IEEE 802.11 Google Calendar (.ics) down to the meetings I attend.

An event is kept when its SUMMARY matches any regex in KEEP_PATTERNS.
Decisions are made per UID, so a recurring series and all of its exceptions
(moved / cancelled occurrences) are kept or dropped together; dropping only an
exception would make the cancelled occurrence reappear.

Usage:
    python filter_ics.py                    # fetch from SOURCE_URL, write 802.11-filtered.ics
    python filter_ics.py -i in.ics -o out.ics
    python filter_ics.py --list             # show which titles are kept / dropped
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
import urllib.request
from pathlib import Path

SOURCE_URL = "https://calendar.google.com/calendar/ical/802.11calendar%40gmail.com/public/basic.ics"

# Case-insensitive, matched anywhere in the (unescaped) title.
KEEP_PATTERNS = [
    r"\bTGbt\b",                          # 802.11 TGbt
    r"\bAIO\b|AI\s*Offload",              # 802.11 AIO SG
    r"\bWIN\b",                           # 802.11 WIN SG
    r"Opening Plenary|Closing Plenary|Mid[- ]?Week Plenary",
    r"IEEE 802 (Plenary|Wireless Interim)",   # all-day session markers
    # r"New Members",                     # newcomer orientation, uncomment if wanted
]

# Titles matching these are dropped even if they match KEEP_PATTERNS.
DROP_PATTERNS = [
    r"\bTAG\b",                           # RR TAG / REG TAG plenaries (802.18), not 802.11
]

CAL_NAME = "802.11 (mis grupos)"


def unfold(lines: list[str]) -> list[str]:
    out: list[str] = []
    for ln in lines:
        if ln[:1] in (" ", "\t") and out:
            out[-1] += ln[1:]
        else:
            out.append(ln)
    return out


def prop(block: list[str], name: str) -> str:
    for ln in unfold(block):
        key = ln.split(":", 1)[0].split(";", 1)[0].upper()
        if key == name and ":" in ln:
            return ln.split(":", 1)[1].replace("\\,", ",").replace("\\;", ";").strip()
    return ""


def split_ics(text: str):
    """Return (header_lines, vevent_blocks, footer_lines). Lines keep folding as-is."""
    lines = text.replace("\r\n", "\n").split("\n")
    header, events, footer = [], [], []
    cur: list[str] | None = None
    seen_event = False
    for ln in lines:
        if ln == "BEGIN:VEVENT":
            cur, seen_event = [ln], True
        elif ln == "END:VEVENT" and cur is not None:
            cur.append(ln)
            events.append(cur)
            cur = None
        elif cur is not None:
            cur.append(ln)
        elif not seen_event:
            header.append(ln)
        else:
            footer.append(ln)
    return header, events, footer


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", "--input", help="local .ics (default: download SOURCE_URL)")
    ap.add_argument("-o", "--output", default=str(Path(__file__).with_name("802.11-filtered.ics")))
    ap.add_argument("--list", action="store_true", help="print kept/dropped titles and exit")
    args = ap.parse_args()

    if args.input:
        text = Path(args.input).read_text(encoding="utf-8")
    else:
        req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ics-filter"})
        with urllib.request.urlopen(req, timeout=120) as r:
            text = r.read().decode("utf-8")

    header, events, footer = split_ics(text)
    keep_re = re.compile("|".join(f"(?:{p})" for p in KEEP_PATTERNS), re.I)

    drop_re = re.compile("|".join(f"(?:{p})" for p in DROP_PATTERNS), re.I)

    def wanted(title: str) -> bool:
        return bool(keep_re.search(title)) and not drop_re.search(title)

    keep_uids = {prop(e, "UID") for e in events if wanted(prop(e, "SUMMARY"))}
    kept = [e for e in events if prop(e, "UID") in keep_uids]

    if args.list:
        k, d = collections.Counter(), collections.Counter()
        for e in events:
            (k if prop(e, "UID") in keep_uids else d)[prop(e, "SUMMARY")] += 1
        print("== KEPT ==")
        for t, n in k.most_common():
            print(f"{n:5d}  {t}")
        print("\n== DROPPED (top 40) ==")
        for t, n in d.most_common(40):
            print(f"{n:5d}  {t}")
        return 0

    # Rename the calendar so it is distinguishable from the original subscription.
    new_header = []
    for ln in unfold(header):
        if ln.startswith("X-WR-CALNAME:"):
            ln = f"X-WR-CALNAME:{CAL_NAME}"
        elif ln.startswith("X-WR-CALDESC:"):
            ln = "X-WR-CALDESC:Filtered copy of the IEEE 802.11 calendar"
        new_header.append(ln)

    # Google silently drops events of a subscribed calendar whose UID already
    # belongs to an existing Google event (the original calendar's). Give each
    # event a UID of our own; the same transform keeps series/exceptions linked.
    def own_uid(ln: str) -> str:
        if ln.upper().startswith("UID:"):
            uid = ln[4:].strip()
            return "UID:" + re.sub(r"@google\.com$", "", uid) + "@80211-filter"
        return ln

    out_lines = new_header + [own_uid(ln) for e in kept for ln in unfold(e)] + footer
    Path(args.output).write_text("\r\n".join(out_lines), encoding="utf-8", newline="")
    print(f"{len(kept)} of {len(events)} VEVENTs kept -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
