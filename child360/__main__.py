"""Command line: python -m child360 demo | serve | export"""

from __future__ import annotations

import argparse
import sys

from .i18n import date_text, month_text
from .knowledge import EMIRATI, NATIONALITIES, PARTIES, RESIDENT
from .scenario import run_scenario, text_summary


def _summarizer(use_llm: bool):
    if not use_llm:
        return None
    from .summarizer import ClaudeSummarizer

    return ClaudeSummarizer()


def demo(args) -> None:
    from datetime import date

    lang = args.lang
    snapshot = run_scenario(_summarizer(args.llm))
    agents = {a["key"]: a["label"][lang] for a in snapshot["agents"]}
    print("Ishraqa (Sharjah Child 360) - Birth -> Autism diagnosis -> Nursery transition -> SCHS annual forecast")
    print(f"Synthetic registry: {snapshot['meta']['registry_size']} profiles. "
          f"Summaries by: {snapshot['meta']['summarizer']}\n")
    for step in snapshot["steps"]:
        when = date_text(date.fromisoformat(step["date"]))[lang]
        print(f"[{step['index']}] {step['title'][lang]} - {when} - {step['trigger']['label'][lang]}")
        for action in step["actions"]:
            print(f"     {agents[action['agent']]}: {action['action'][lang]}")
        for note in step["notifications"]:
            to = (note["facility"] or PARTIES[note["recipient"]])[lang]
            print(f"     -> {to}: {note['body'][lang]}")
        print()

    print("Output 1 - Individual child summary")
    print(text_summary(snapshot["steps"][-1]["profile"], lang))
    forecast = snapshot["steps"][-1]["forecast"]
    month = month_text(date.fromisoformat(forecast["target_date"]))[lang]
    print(f"\nOutput 2 - Annual demand forecast for SCHS, {month} (synthetic)")
    print(f"{forecast['total']} children")
    for row in forecast["by_condition"]:
        count = row["total"]
        print(f"  {row['label'][lang]:<22} {'<' + str(forecast['min_cell']) if count is None else count:>4}"
              f"  {'#' * ((count or 0) // 2)}")
    split = forecast["by_nationality"]
    print(f"  {NATIONALITIES[EMIRATI][lang]}: {split[EMIRATI]}   {NATIONALITIES[RESIDENT][lang]}: {split[RESIDENT]}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="child360", description=__doc__)
    parser.add_argument("--llm", action="store_true",
                        help="draft summaries with Claude (needs the anthropic package and credentials)")
    sub = parser.add_subparsers(dest="command", required=True)
    p_demo = sub.add_parser("demo", help="play the scenario in the terminal")
    p_demo.add_argument("--lang", choices=("en", "ar"), default="en")
    p_serve = sub.add_parser("serve", help="run the dashboard with a live backend")
    p_serve.add_argument("--port", type=int, default=8360)
    p_export = sub.add_parser("export", help="write the dashboard as one self-contained HTML file")
    p_export.add_argument("--out", default="docs/demo.html")
    args = parser.parse_args(argv)

    if args.command == "demo":
        demo(args)
    elif args.command == "serve":
        from .server import serve

        serve(args.port, _summarizer(args.llm))
    else:
        from .export import export

        path = export(args.out, _summarizer(args.llm))
        print(f"Wrote {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
