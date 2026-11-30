"""CLI entry point: ``python -m factory <command>``."""

import argparse


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="factory", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("analyze", help="Check out click at the base commit and write .work/surface.json")
    sub.add_parser("build-image", help="Build the base Docker image")
    sub.add_parser("baseline", help="Run the full suite in Docker -> .work/baseline_p2p.json")
    sub.add_parser("pin-image", help="Resolve the python base image to a sha256 digest (image.lock.json)")

    for name, helptext in (("generate", "Create a draft in generations/<id>/"),
                           ("package", "generations/<id> -> tasks/<id> (Harbor layout)"),
                           ("validate", "nop/oracle/mutation/novelty/lint -> reports/<id>/"),
                           ("harbor", "Run the official `harbor run` nop + oracle checks")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("task_id")
        if name == "generate":
            p.add_argument("--backend", choices=("claude-code", "anthropic", "replay"), default="claude-code")
            p.add_argument("--model", default=None)
        if name == "validate":
            p.add_argument("--max-mutants", type=int, default=40)

    args = ap.parse_args(argv)

    if args.command == "analyze":
        from factory.analyze import analyze
        analyze()
    elif args.command == "build-image":
        from factory.baseline import build_image
        build_image()
    elif args.command == "baseline":
        from factory.baseline import run_baseline
        run_baseline()
    elif args.command == "pin-image":
        from factory.baseline import pin_image
        pin_image()
    elif args.command == "generate":
        from factory.generate import generate
        generate(args.task_id, args.backend, args.model)
    elif args.command == "package":
        from factory.package import package
        package(args.task_id)
    elif args.command == "validate":
        from factory.validate import validate
        return 0 if validate(args.task_id, args.max_mutants) else 1
    elif args.command == "harbor":
        from factory.harbor import run_harbor
        return 0 if run_harbor(args.task_id) else 1
    return 0
