"""Content CLI.

    python -m app.content validate [--only SLUG] [--mode local|docker]
    python -m app.content sync     [--only SLUG] [--mode local|docker] [--force]
    python -m app.content lld validate|sync [--only SLUG] [--force]
    python -m app.content fill     [--only SLUG] [--mode local|docker]   (authoring: compute expected values)
"""
from __future__ import annotations

import argparse
import sys
import time

from app.config import get_settings


def _print_report(rep) -> None:
    status = "OK  " if rep.ok else "FAIL"
    extra = f" (+{len(rep.generated)} generated tests)" if rep.generated else ""
    print(f"[{status}] {rep.path.name}{extra}")
    for e in rep.errors:
        print(f"         error: {e}")
    for w in rep.warnings:
        print(f"         warn:  {w}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.content")
    sub = parser.add_subparsers(dest="cmd", required=True)
    lld = sub.add_parser("lld", help="LLD interview questions (content/lld)")
    lld.add_argument("action", choices=["validate", "sync"])
    lld.add_argument("--only", help="only files whose name contains this text")
    lld.add_argument("--force", action="store_true", help="rewrite unchanged files")
    fill = sub.add_parser("fill", help="compute missing expected values from the brute force")
    fill.add_argument("--only", help="only files whose name contains this text")
    fill.add_argument("--mode", choices=["local", "docker"], help="override SANDBOX_MODE")
    for name in ("validate", "sync"):
        p = sub.add_parser(name)
        p.add_argument("--only", help="only files whose name contains this text")
        p.add_argument("--mode", choices=["local", "docker"], help="override SANDBOX_MODE")
        if name == "sync":
            p.add_argument("--force", action="store_true", help="re-validate unchanged files")
    args = parser.parse_args(argv)
    settings = get_settings()
    t0 = time.time()

    if args.cmd == "fill":
        from app.content.author import fill_all

        results = fill_all(settings.content_dir, only=args.only, mode=args.mode)
        for r in results:
            if r.errors or r.filled:
                print(f"[{'FAIL' if r.errors else 'OK  '}] {r.path.name}: filled {r.filled}")
            for e in r.errors:
                print(f"         error: {e}")
        return 1 if any(r.errors for r in results) else 0

    if args.cmd == "lld":
        return _lld(args, settings, t0)

    if args.cmd == "validate":
        from app.content.validator import validate_all

        reports = validate_all(settings.content_dir, mode=args.mode, only=args.only)
        for rep in reports:
            _print_report(rep)
        bad = [r for r in reports if not r.ok]
        print(f"\n{len(reports) - len(bad)}/{len(reports)} problems valid  ({time.time() - t0:.1f}s)")
        return 1 if bad else 0

    from app.content.sync import sync_all
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        s = sync_all(db, settings.content_dir, mode=args.mode, force=args.force, only=args.only)
    for rep in s.failed:
        _print_report(rep)
    for slug, warns in s.warnings.items():
        for w in warns:
            print(f"warn {slug}: {w}")
    print(
        f"added {len(s.added)}, updated {len(s.updated)}, unchanged {len(s.unchanged)}, "
        f"deactivated {len(s.deactivated)}, failed {len(s.failed)}  ({time.time() - t0:.1f}s)"
    )
    return 1 if s.failed else 0


def _lld(args, settings, t0) -> int:
    from app.content.lld import sync_lld, validate_lld_all

    def show(rep) -> None:
        print(f"[{'OK  ' if rep.ok else 'FAIL'}] {rep.path.name}")
        for e in rep.errors:
            print(f"         error: {e}")

    if args.action == "validate":
        reps = validate_lld_all(settings.content_dir, args.only)
        for r in reps:
            show(r)
        bad = [r for r in reps if not r.ok]
        print()
        print(f"{len(reps) - len(bad)}/{len(reps)} LLD questions valid  ({time.time() - t0:.1f}s)")
        return 1 if bad else 0

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        s = sync_lld(db, settings.content_dir, force=args.force, only=args.only)
    for r in s.failed:
        show(r)
    print(f"added {len(s.added)}, updated {len(s.updated)}, unchanged {len(s.unchanged)}, failed {len(s.failed)}")
    return 1 if s.failed else 0


if __name__ == "__main__":
    sys.exit(main())
