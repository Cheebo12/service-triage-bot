#!/usr/bin/env python3
"""
Sends the labelled sample requests to the triage webhook and scores the result.
Doubles as an evaluation: run it after every prompt or model change.

Usage:
  python3 scripts/send_samples.py                       # uses .env (DOMAIN, TRIAGE_WEBHOOK_TOKEN)
  python3 scripts/send_samples.py --url http://localhost:5678/webhook/service-request --token XYZ
  python3 scripts/send_samples.py --only S01,S21 --report docs/eval-results.md
  python3 scripts/send_samples.py --delay 20      # free API tiers: stay under rate limits

Exit code 1 if category accuracy is below --min-accuracy (default 0.8) or if any
critical (urgency 1) sample was rated below "high" (2). Use it in CI.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> dict[str, str]:
    env = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def post(url: str, token: str, payload: dict, insecure: bool) -> tuple[int, dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Webhook-Token": token},
        method="POST",
    )
    ctx = None
    if insecure:
        import ssl
        ctx = ssl._create_unverified_context()  # local self-signed certificate only
    try:
        with urllib.request.urlopen(req, timeout=180, context=ctx) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, {"raw": body[:300]}


def main() -> int:
    env = load_env()
    domain = env.get("DOMAIN", "localhost")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=os.environ.get("TRIAGE_URL", f"https://{domain}/webhook/service-request"))
    ap.add_argument("--token", default=os.environ.get("TRIAGE_WEBHOOK_TOKEN", env.get("TRIAGE_WEBHOOK_TOKEN", "")))
    ap.add_argument("--file", default=str(ROOT / "sample-data" / "requests.json"))
    ap.add_argument("--only", help="comma-separated sample IDs, e.g. S01,S21")
    ap.add_argument("--report", help="write a Markdown report to this path")
    ap.add_argument("--min-accuracy", type=float, default=0.8)
    ap.add_argument("--delay", type=float, default=0,
                    help="seconds to wait between requests (use 10-30 on free API tiers)")
    ap.add_argument("--insecure", action="store_true", default=domain == "localhost",
                    help="skip TLS verification (default for DOMAIN=localhost)")
    args = ap.parse_args()

    samples = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        samples = [s for s in samples if s["id"] in wanted]

    rows, cat_ok, urg_ok, urg_close, under_rated = [], 0, 0, 0, []
    confusion: Counter = Counter()
    provider = "?"
    started = time.time()

    print(f"Sending {len(samples)} requests to {args.url}\n")
    print(f"{'ID':4} {'expected':22} {'got':22} {'cat':3} {'urg':3}  ms     ticket")
    for i, s in enumerate(samples):
        if i and args.delay:
            time.sleep(args.delay)
        payload = {**s["request"], "external_id": None}
        t0 = time.time()
        status, res = post(args.url, args.token, payload, args.insecure)
        ms = int((time.time() - t0) * 1000)
        if status != 201:
            print(f"{s['id']:4} HTTP {status}: {res}")
            rows.append((s, None, ms))
            continue
        provider = res.get("provider", provider)
        exp = s["expected"]
        c_ok = res["category"] == exp["category"]
        u_ok = res["urgency"] == exp["urgency"]
        cat_ok += c_ok
        urg_ok += u_ok
        urg_close += abs(res["urgency"] - exp["urgency"]) <= 1
        confusion[(exp["category"], res["category"])] += 1
        if exp["urgency"] == 1 and res["urgency"] > 2:
            under_rated.append(s["id"])
        rows.append((s, res, ms))
        print(f"{s['id']:4} {exp['category'] + '/' + str(exp['urgency']):22} "
              f"{res['category'] + '/' + str(res['urgency']):22} "
              f"{'✓' if c_ok else '✗':3} {'✓' if u_ok else '✗':3}  {ms:<6} #{res['ticket_id']}"
              f"{'  (review)' if res.get('needs_human_review') else ''}")

    n = sum(1 for _, r, _ in rows if r)
    if n == 0:
        print("\nNo successful responses. Is the workflow active and the token correct?")
        return 1
    acc_c, acc_u, acc_u1 = cat_ok / n, urg_ok / n, urg_close / n
    print(f"\nProvider: {provider}   Requests: {n}/{len(samples)}   Time: {time.time() - started:.1f} s")
    print(f"Category accuracy:        {acc_c:.0%}")
    print(f"Urgency exact:            {acc_u:.0%}")
    print(f"Urgency within ±1 level:  {acc_u1:.0%}")
    print(f"Critical rated too low:   {', '.join(under_rated) or 'none'}")

    if args.report:
        lines = [
            f"# Evaluation – {datetime.now():%Y-%m-%d %H:%M}",
            "",
            f"Provider: **{provider}** · {n} labelled requests from `sample-data/requests.json`",
            "",
            "| Metric | Result |", "|---|---|",
            f"| Category accuracy | {acc_c:.0%} |",
            f"| Urgency exact | {acc_u:.0%} |",
            f"| Urgency within ±1 | {acc_u1:.0%} |",
            f"| Critical requests rated below 'high' | {', '.join(under_rated) or 'none'} |",
            "",
            "| ID | Subject | Expected | Got | Review | ms |", "|---|---|---|---|---|---|",
        ]
        for s, r, ms in rows:
            exp = f"{s['expected']['category']} / {s['expected']['urgency']}"
            got = f"{r['category']} / {r['urgency']}" if r else "error"
            mark = "" if r and r["category"] == s["expected"]["category"] and r["urgency"] == s["expected"]["urgency"] else " ⚠️"
            lines.append(f"| {s['id']} | {s['request']['subject']} | {exp} | {got}{mark} | "
                         f"{'yes' if r and r.get('needs_human_review') else ''} | {ms} |")
        Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nReport written to {args.report}")

    if acc_c < args.min_accuracy or under_rated:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
