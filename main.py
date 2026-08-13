from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def cmd_redact(args: argparse.Namespace) -> int:
    from pii_redactor.engine import redact_document

    src = Path(args.input)
    if not src.exists():
        print(f"input not found: {src}", file=sys.stderr)
        return 1
    dst = Path(args.output) if args.output else Path("output") / f"redacted-{src.name}"
    mapping = Path(args.mapping) if args.mapping else dst.with_suffix(".mapping.json")
    result = redact_document(src, dst, seed=args.seed, use_ner=not args.no_ner, mapping_path=mapping)
    print(f"wrote {dst}")
    print(f"wrote {mapping}")
    print("counts:")
    for kind, n in sorted(result.counts.items()):
        print(f"  {kind:12s} {n}")
    print(f"  {'TOTAL':12s} {sum(result.counts.values())}")
    print(f"unique originals mapped: {len(result.mapping)}")
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    from eval.run_eval import run as run_eval

    report = run_eval(sample_size=args.sample, seed=args.seed, use_ner=not args.no_ner, out_path=args.out)
    print(json.dumps(report["overall"], indent=2))
    if args.out:
        print(f"wrote {args.out}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("app.server:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="PII redaction tool")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("redact", help="redact a .docx or .txt file")
    r.add_argument("input")
    r.add_argument("-o", "--output")
    r.add_argument("--mapping")
    r.add_argument("--seed", type=int, default=42)
    r.add_argument("--no-ner", action="store_true")
    r.set_defaults(func=cmd_redact)

    e = sub.add_parser("eval", help="score detectors on ai4privacy sample")
    e.add_argument("--sample", type=int, default=1500)
    e.add_argument("--seed", type=int, default=42)
    e.add_argument("--no-ner", action="store_true")
    e.add_argument("--out", default="EVALUATION.md")
    e.set_defaults(func=cmd_eval)

    s = sub.add_parser("serve", help="start the upload UI")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--reload", action="store_true")
    s.set_defaults(func=cmd_serve)
    return p


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
