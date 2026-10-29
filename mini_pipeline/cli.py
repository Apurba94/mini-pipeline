"""Command-line interface for mini-pipeline."""
import argparse

from .core import load_pipeline


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mini-pipeline", description="Run a pipeline, skipping up-to-date steps.")
    ap.add_argument("targets", nargs="*", help="steps to bring up to date (default: all)")
    ap.add_argument("-f", "--file", default="pipeline.json")
    ap.add_argument("--force", action="store_true", help="re-run even if up to date")
    ap.add_argument("-n", "--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true", help="show the status of every step")
    ap.add_argument("--graph", action="store_true", help="print the dependency graph in Graphviz DOT")
    args = ap.parse_args(argv)
    p = load_pipeline(args.file)
    if args.status:
        for name in p.order():
            st, why = p.status(name)
            print("%-12s %-20s %s" % (st, name, why))
        return 0
    if args.graph:
        print("digraph pipeline {")
        for s in p.steps.values():
            for d in s.deps:
                print('  "%s" -> "%s";' % (d, s.name))
        print("}")
        return 0
    res = p.run(args.targets or None, args.force, args.dry_run)
    return 1 if any(v in ("failed", "blocked") for v in res.values()) else 0
