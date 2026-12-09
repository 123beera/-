"""Command line: python -m child360 demo | serve | export | programmes | pack"""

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


def programmes(args) -> None:
    from datetime import date

    from .programmes import (PILOT_IDS, PILOT_NAMES, RULES, family_digest, load_programmes,
                             organiser_demand, pilot_registry)

    lang = args.lang
    on = date.fromisoformat(args.on) if args.on else date.today()
    progs = load_programmes()
    registry = pilot_registry()
    title = {"ar": f"فعاليات الشارقة لكل طفل - {date_text(on)['ar']}",
             "en": f"Sharjah programmes for every child - {date_text(on)['en']}"}[lang]
    print(title)
    print({"ar": f"{len(progs)} برنامجاً حقيقياً، لكل واحد مصدر منشور.",
           "en": f"{len(progs)} real programmes, each with a public source."}[lang] + "\n")
    pilots = [registry[i] for i in PILOT_IDS]
    for d in family_digest(pilots, on, set(PILOT_IDS), progs, PILOT_NAMES):
        print(f"{d['child_id']} ({d['age_months']} {'شهراً' if lang == 'ar' else 'months'})")
        for x in d["now"]:
            print(f"  [{'إشعار' if lang == 'ar' else 'notify'}] {x['headline'][lang]}")
            print(f"      {' · '.join(r[lang] for r in x['reasons'])} | {x['when'][lang]}")
        for x in d["watch"]:
            print(f"  [{'متابعة' if lang == 'ar' else 'watch'}] {x['programme'][lang]} | {x['when'][lang]}")
        if not d["now"] and not d["watch"]:
            print("  -")
    print("\n" + {"ar": "للجهات المنظمة: عدد الأطفال الذين تناسبهم كل فعالية", "en": "For organisers: children each programme fits"}[lang])
    for r in organiser_demand(registry.values(), on, progs):
        n = r["children"] if r["children"] is not None else ("أقل من 5" if lang == "ar" else "under 5")
        print(f"  {r['programme'][lang]}: {n}")
    print("\n" + {"ar": "القواعد", "en": "Rules"}[lang])
    for rule in RULES:
        print(f"  - {rule[lang]}")


def pack(args) -> None:
    from datetime import date
    from pathlib import Path

    from .pack import render_pack
    from .programmes import PILOT_NAMES, pilot_registry

    on = date.fromisoformat(args.on) if args.on else date.today()
    child = pilot_registry()[args.child]
    name = args.name or PILOT_NAMES.get(args.child, {}).get("ar", "طفلكم")
    out = Path(args.out or f"docs/pack_{args.child}_ar.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_pack(child, on, name), encoding="utf-8")
    print(f"Wrote {out}", file=sys.stderr)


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
    p_prog = sub.add_parser("programmes", help="match real Sharjah programmes to the pilot children")
    p_prog.add_argument("--lang", choices=("en", "ar"), default="ar")
    p_prog.add_argument("--on", default=None, help="the day to plan for, YYYY-MM-DD (default: today)")
    p_pack = sub.add_parser("pack", help="write one family's monthly letter of Sharjah programmes")
    p_pack.add_argument("--child", default="CH001")
    p_pack.add_argument("--name", default=None, help="the child's first name for the letter")
    p_pack.add_argument("--on", default=None, help="YYYY-MM-DD (default: today)")
    p_pack.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    if args.command == "demo":
        demo(args)
    elif args.command == "programmes":
        programmes(args)
    elif args.command == "pack":
        pack(args)
    elif args.command == "serve":
        from .server import serve

        serve(args.port, _summarizer(args.llm))
    else:
        from .export import export

        path = export(args.out, _summarizer(args.llm))
        print(f"Wrote {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
