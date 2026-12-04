"""retell-call-qa: score Retell calls and write an HTML report.

    python -m callqa.cli samples/calls --rubric rubric/roofing_inbound.json --out report.html
    python -m callqa.cli --fetch 25 ...        # pull your last 25 calls from Retell (needs RETELL_API_KEY)
    python -m callqa.cli --fetch-vapi 25 ...   # pull your last 25 calls from Vapi (needs VAPI_API_KEY)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

from .load import call_from_retell, call_from_vapi, load_calls
from .report import render
from .rubric import load_rubric
from .score import score_call


def fetch_recent(n: int) -> list:
    """Last n ended calls from Retell's list-calls API."""
    key = os.environ.get("RETELL_API_KEY")
    if not key:
        sys.exit("Set RETELL_API_KEY to fetch calls from Retell.")
    req = urllib.request.Request(
        "https://api.retellai.com/v2/list-calls",
        data=json.dumps({"limit": n, "sort_order": "descending"}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return [call_from_retell(c) for c in json.load(r) if c.get("transcript_object")]


def fetch_recent_vapi(n: int) -> list:
    """Last n calls from Vapi's list-calls API (GET /call), ended calls only."""
    key = os.environ.get("VAPI_API_KEY")
    if not key:
        sys.exit("Set VAPI_API_KEY (a private key from the Vapi dashboard) to fetch calls from Vapi.")
    req = urllib.request.Request(f"https://api.vapi.ai/call?limit={int(n)}",
                                 headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    rows = data if isinstance(data, list) else data.get("results") or data.get("data") or []
    return [call_from_vapi(c) for c in rows if c.get("status") == "ended"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("calls", nargs="?", help="a call JSON file, a list of calls, or a folder of them")
    ap.add_argument("--fetch", type=int, metavar="N", help="fetch the last N calls from Retell instead")
    ap.add_argument("--fetch-vapi", type=int, metavar="N", help="fetch the last N calls from Vapi instead")
    ap.add_argument("--rubric", default=str(Path(__file__).parent.parent / "rubric" / "roofing_inbound.json"))
    ap.add_argument("--out", default="report.html")
    a = ap.parse_args(argv)

    if a.fetch:
        calls = fetch_recent(a.fetch)
    elif a.fetch_vapi:
        calls = fetch_recent_vapi(a.fetch_vapi)
    else:
        calls = load_calls(a.calls or "samples/calls")
    rubric = load_rubric(a.rubric)
    scores = [score_call(c, rubric) for c in calls]
    Path(a.out).write_text(render(scores, rubric))
    for cs in sorted(scores, key=lambda c: c.score):
        flag = "booked" if cs.booked else "NOT booked"
        print(f"{cs.score:>3}/100  {flag:<10}  {cs.call.call_id}  " + "; ".join(t for _, t in cs.worst[:2]))
    print(f"\nreport -> {a.out}")


if __name__ == "__main__":
    main()
