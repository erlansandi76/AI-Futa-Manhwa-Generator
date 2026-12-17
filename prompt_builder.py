#!/usr/bin/env python3
"""Build picture and clip requests for AI character generators from prompts.json.

Examples:
  python prompt_builder.py                      one random request
  python prompt_builder.py -n 5                 five requests
  python prompt_builder.py --seed 7 -n 3        the same three requests every time
  python prompt_builder.py --list               templates and every slot's options
  python prompt_builder.py --template NAME      use another template from prompts.json
  python prompt_builder.py --set outfit="black evening dress"
  python prompt_builder.py --json -n 2          machine-readable output

Slots listed under "fixed" or "locked" in prompts.json keep every character an adult
and cannot be changed with --set.
"""
import argparse
import json
import random
import string
import sys
from pathlib import Path

BANK_PATH = Path(__file__).with_name("prompts.json")


class BankError(Exception):
    pass


def slots_in(template):
    return [field for _, field, _, _ in string.Formatter().parse(template) if field]


def load_bank(path):
    try:
        bank = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BankError(f"{path.name} not found next to the script")
    except json.JSONDecodeError as err:
        raise BankError(f"{path.name} is not valid JSON: {err}")
    templates = bank.get("templates") or {}
    if not templates:
        raise BankError(f"{path.name} has no templates")
    known = set(bank.get("slots", {})) | set(bank.get("fixed", {}))
    for name, template in templates.items():
        missing = [s for s in slots_in(template) if s not in known]
        if missing:
            raise BankError(f"template '{name}' uses unknown slots: {', '.join(missing)}")
    for slot, options in bank.get("slots", {}).items():
        if not options:
            raise BankError(f"slot '{slot}' has no options")
    return bank


def parse_overrides(pairs, bank):
    protected = set(bank.get("fixed", {})) | set(bank.get("locked", []))
    known = set(bank.get("slots", {}))
    overrides = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or not key or not value:
            raise SystemExit(f"--set expects SLOT=value, got: {pair}")
        if key in protected:
            raise SystemExit(f"slot '{key}' cannot be changed: it keeps every character an adult")
        if key not in known:
            raise SystemExit(f"unknown slot '{key}'. Run with --list to see the slots")
        overrides[key] = value
    return overrides


def build(bank, template_name, rng, overrides):
    template = bank["templates"][template_name]
    values = {}
    for slot in slots_in(template):
        if slot in bank.get("fixed", {}):
            values[slot] = bank["fixed"][slot]
        elif slot in overrides:
            values[slot] = overrides[slot]
        else:
            values[slot] = rng.choice(bank["slots"][slot])
    return template.format(**values)


def print_list(bank):
    print(bank.get("name", "prompt bank"))
    if bank.get("note"):
        print(bank["note"])
    print("\ntemplates:")
    for name, template in bank["templates"].items():
        print(f"  {name}: {template}")
    for slot, value in bank.get("fixed", {}).items():
        print(f"\n{slot} (fixed): {value}")
    for slot, options in bank.get("slots", {}).items():
        lock = " (locked)" if slot in bank.get("locked", []) else ""
        print(f"\n{slot}{lock}:")
        for option in options:
            print(f"  - {option}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build requests for AI character generators from prompts.json.")
    parser.add_argument("-n", "--count", type=int, default=1, help="how many requests (default 1)")
    parser.add_argument("--template", help="template name from prompts.json (default: the first one)")
    parser.add_argument("--set", action="append", default=[], metavar="SLOT=VALUE",
                        help="fix a slot to your own value; repeatable")
    parser.add_argument("--seed", type=int, help="random seed for repeatable output")
    parser.add_argument("--list", action="store_true", help="show templates and slot options")
    parser.add_argument("--json", action="store_true", help="print a JSON array")
    parser.add_argument("--bank", type=Path, default=BANK_PATH, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        bank = load_bank(args.bank)
    except BankError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    if args.list:
        print_list(bank)
        return 0
    if args.count < 1:
        parser.error("--count must be 1 or more")
    template_name = args.template or next(iter(bank["templates"]))
    if template_name not in bank["templates"]:
        parser.error(f"unknown template '{template_name}'. Available: {', '.join(bank['templates'])}")

    overrides = parse_overrides(args.set, bank)
    rng = random.Random(args.seed)
    results = [build(bank, template_name, rng, overrides) for _ in range(args.count)]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
