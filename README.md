# IEEE 802.11 calendar — filtered

Filtered copy of the public IEEE 802.11 meetings calendar, keeping only
TGbt, AIO SG, WIN SG and the 802.11 plenaries.

A GitHub Action runs [`filter_ics.py`](filter_ics.py) every 6 hours and commits
[`802.11-filtered.ics`](802.11-filtered.ics). Subscribe to its raw URL from
Google Calendar ("Add calendar → From URL").

To change which meetings are kept, edit `KEEP_PATTERNS` / `DROP_PATTERNS` in
`filter_ics.py` (run `python filter_ics.py --list` to preview).
