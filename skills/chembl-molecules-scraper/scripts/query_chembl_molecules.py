#!/usr/bin/env python3
"""Run the ChEMBL Molecules Scraper Apify Actor from the command line.

Standard library only. Prints compound rows as JSON. Use --dry-run to see the
exact request and charge cap without making a paid call. Local filters run
after the Actor returns rows and do not add cost.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~chembl-molecules-scraper"
API_BASE = "https://api.apify.com/v2"
# Live Store pricing record effective 2026-08-02: tiered pay per event. The
# Free-plan rate is used for the default cap; paid plans pay less.
# shortcut: fixed Free-plan rate, refresh when the live pricing record changes.
PRICE_PER_RESULT_USD = 0.002
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000


def build_payload(args: argparse.Namespace) -> dict:
    query = (args.query or "").strip()
    if not query:
        raise ValueError(
            "--query must be non-empty; an omitted or blank query falls back to "
            "the Actor default 'aspirin' and is easy to mistake for an exact match"
        )
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}; the "
            "Actor clamps values outside that range"
        )
    if args.min_weight is not None and args.max_weight is not None and args.min_weight > args.max_weight:
        raise ValueError("--min-weight must not be greater than --max-weight")
    if args.min_alogp is not None and args.max_alogp is not None and args.min_alogp > args.max_alogp:
        raise ValueError("--min-alogp must not be greater than --max-alogp")
    if args.approval_after is not None and args.approval_before is not None and args.approval_after > args.approval_before:
        raise ValueError("--approval-after must not be greater than --approval-before")
    return {
        "query": query,
        "maxResults": args.max_results,
    }


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    estimate = payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD
    return round(max(START_PRICE_USD, estimate), 5)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _phase(row: dict):
    value = row.get("max_phase")
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _sort_metric(row: dict, sort: str):
    if sort == "name":
        name = str(row.get("preferred_name") or "").upper()
        return (0, name) if name else (1, "")
    if sort in ("weight", "weight-desc"):
        value = row.get("molecular_weight")
        if not _number(value):
            return (True, 0)
        return (False, value if sort == "weight" else -value)
    if sort in ("alogp", "alogp-desc"):
        value = row.get("alogp")
        if not _number(value):
            return (True, 0)
        return (False, value if sort == "alogp" else -value)
    if sort == "phase":
        value = _phase(row)
        return (True, 0) if value is None else (False, -value)
    if sort == "approval":
        value = row.get("first_approval")
        if not _number(value):
            return (True, 0)
        return (False, -value)
    return (0, "")


def local_filters(
    rows: list,
    contains: str = "",
    molecule_type: str = "",
    min_phase: float | None = None,
    approved: bool = False,
    min_weight: float | None = None,
    max_weight: float | None = None,
    min_alogp: float | None = None,
    max_alogp: float | None = None,
    approval_after: int | None = None,
    approval_before: int | None = None,
    has_smiles: bool = False,
    sort: str = "",
) -> list:
    needle = (contains or "").strip().lower()
    wanted_type = (molecule_type or "").strip().lower()
    kept = []
    for row in rows:
        if wanted_type and str(row.get("molecule_type") or "").lower() != wanted_type:
            continue
        if needle:
            haystack = " ".join(
                str(row.get(key) or "")
                for key in (
                    "chembl_id",
                    "preferred_name",
                    "molecular_formula",
                    "canonical_smiles",
                    "inchi_key",
                )
            ).lower()
            if needle not in haystack:
                continue
        phase = _phase(row)
        if approved and phase != 4.0:
            continue
        if min_phase is not None and (phase is None or phase < min_phase):
            continue
        weight = row.get("molecular_weight")
        if min_weight is not None and (not _number(weight) or weight < min_weight):
            continue
        if max_weight is not None and (not _number(weight) or weight > max_weight):
            continue
        alogp = row.get("alogp")
        if min_alogp is not None and (not _number(alogp) or alogp < min_alogp):
            continue
        if max_alogp is not None and (not _number(alogp) or alogp > max_alogp):
            continue
        approval = row.get("first_approval")
        if approval_after is not None and (not _number(approval) or approval < approval_after):
            continue
        if approval_before is not None and (not _number(approval) or approval > approval_before):
            continue
        if has_smiles and not row.get("canonical_smiles"):
            continue
        kept.append(row)
    if sort:
        kept = sorted(kept, key=lambda row: _sort_metric(row, sort))
    return kept


def run_request(
    payload: dict,
    cap: float,
    timeout: int,
    token: str,
    base: str = API_BASE,
) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "chembl-molecules-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the ChEMBL Molecules Scraper Apify Actor and print compound rows as JSON.",
        epilog=(
            "Cost: $0.002 per returned compound on the Apify Free plan plus a "
            "$0.00005 Actor Start event; lower tiers on paid plans."
        ),
    )
    p.add_argument("--query", default="aspirin",
                   help="Preferred-name substring or CHEMBL ID such as CHEMBL25 (default: aspirin).")
    p.add_argument("--max-results", type=int, default=3,
                   help="Number of records to request, 1 to 1000 (default: 3).")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap; defaults to maxResults * $0.002 + $0.00005.")
    p.add_argument("--contains", default="",
                   help="Keep rows whose id, name, formula, SMILES or InChI key contains this text.")
    p.add_argument("--molecule-type", default="",
                   help="Exact molecule type to keep, e.g. 'Small molecule' (case-insensitive).")
    p.add_argument("--approved", action="store_true",
                   help="Keep only rows with max_phase 4.0 (approved drug phase).")
    p.add_argument("--min-phase", type=float,
                   help="Keep rows whose max_phase is at least this value.")
    p.add_argument("--min-weight", type=float, help="Minimum molecular_weight.")
    p.add_argument("--max-weight", type=float, help="Maximum molecular_weight.")
    p.add_argument("--min-alogp", type=float, help="Minimum ALogP.")
    p.add_argument("--max-alogp", type=float, help="Maximum ALogP.")
    p.add_argument("--approval-after", type=int,
                   help="Keep rows first approved in this year or later.")
    p.add_argument("--approval-before", type=int,
                   help="Keep rows first approved in this year or earlier.")
    p.add_argument("--has-smiles", action="store_true",
                   help="Keep rows with a non-empty canonical_smiles.")
    p.add_argument("--sort", default="",
                   choices=["name", "weight", "weight-desc", "alogp", "alogp-desc", "phase", "approval"],
                   help="Sort returned rows locally.")
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--token")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--output", help="Write rows to this path instead of stdout (still prints a summary).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        estimate = payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD
        print(json.dumps({
            "dry_run": True,
            "method": "POST",
            "url": f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?timeout={args.timeout}&maxTotalChargeUsd={cap}",
            "headers": {"Authorization": "Bearer <APIFY_TOKEN>", "Content-Type": "application/json"},
            "body": payload,
            "estimated_cost_usd": round(estimate, 5),
            "max_total_charge_usd": cap,
            "local_filters": {
                "contains": args.contains,
                "molecule_type": args.molecule_type,
                "min_phase": args.min_phase,
                "approved": bool(args.approved),
                "min_weight": args.min_weight,
                "max_weight": args.max_weight,
                "min_alogp": args.min_alogp,
                "max_alogp": args.max_alogp,
                "approval_after": args.approval_after,
                "approval_before": args.approval_before,
                "has_smiles": bool(args.has_smiles),
                "sort": args.sort,
            },
            "pricing_note": (
                "Apify Free plan: $0.002 per result plus $0.00005 Actor Start; "
                "lower tiers on paid plans. The live Store page shows from $1.60 / 1,000 results."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    rows = local_filters(
        rows,
        contains=args.contains,
        molecule_type=args.molecule_type,
        min_phase=args.min_phase,
        approved=bool(args.approved),
        min_weight=args.min_weight,
        max_weight=args.max_weight,
        min_alogp=args.min_alogp,
        max_alogp=args.max_alogp,
        approval_after=args.approval_after,
        approval_before=args.approval_before,
        has_smiles=bool(args.has_smiles),
        sort=args.sort,
    )

    text = json.dumps(rows, indent=2)
    if args.output:
        import pathlib
        pathlib.Path(args.output).write_text(text, encoding="utf-8")
        print(json.dumps({"rows": len(rows), "output": args.output, "max_total_charge_usd": cap}))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
