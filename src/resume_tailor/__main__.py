from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from resume_tailor import __version__


def cmd_render(args: argparse.Namespace) -> None:
    from resume_tailor.config import load_config
    from resume_tailor.profile import load_profile, validate_unique_ids
    from resume_tailor.render import AVAILABLE_THEMES, build_rendercv_yaml, render_pdf

    cfg = load_config()
    theme = args.theme or cfg.default_theme
    profile_path = args.profile if hasattr(args, "profile") and args.profile else None
    profile = load_profile(profile_path)

    errors = validate_unique_ids(profile)
    if errors:
        print("Profile validation errors:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    output = Path(args.output) if args.output else Path("rendercv_output")

    data = build_rendercv_yaml(profile, draft=None, theme=theme, paper_size=cfg.paper_size)
    pdf_path = render_pdf(data, output)
    print(f"PDF rendered: {pdf_path}")


def cmd_tailor(args: argparse.Namespace) -> None:
    from resume_tailor.config import load_config, has_api_key
    from resume_tailor.pipeline import run_pipeline

    cfg = load_config()
    jd_path = Path(args.jd)
    if not jd_path.exists():
        print(f"File not found: {jd_path}")
        sys.exit(1)

    jd_text = jd_path.read_text()
    theme = args.theme or cfg.default_theme
    demo = args.demo

    if not demo and not has_api_key():
        print("No API key found. Use --demo for demo mode, or add your key in .env or the Settings page.")
        sys.exit(1)

    result = run_pipeline(jd_text=jd_text, theme=theme, demo=demo)
    print(f"Run saved to: {result['run_dir']}")
    if result.get("pdf_path"):
        print(f"PDF: {result['pdf_path']}")
    if result.get("cost"):
        print(f"Estimated cost: ${result['cost'].total_cost:.4f}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="resume_tailor",
        description="Turn a job description into a tailored one-page resume PDF.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    sub = parser.add_subparsers(dest="command")

    render_p = sub.add_parser("render", help="Render the full master profile to PDF")
    render_p.add_argument("--theme", default=None, help="RenderCV theme")
    render_p.add_argument("--profile", default=None, help="Path to master profile YAML")
    render_p.add_argument("--output", "-o", default=None, help="Output directory")

    tailor_p = sub.add_parser("tailor", help="Generate a tailored resume from a job description")
    tailor_p.add_argument("jd", help="Path to the job description text file")
    tailor_p.add_argument("--theme", default=None, help="RenderCV theme")
    tailor_p.add_argument("--demo", action="store_true", help="Run in demo mode (no API key needed)")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)
    elif args.command == "render":
        cmd_render(args)
    elif args.command == "tailor":
        cmd_tailor(args)


if __name__ == "__main__":
    main()
