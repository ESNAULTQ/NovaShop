import argparse
import json
import sys

from etl.config import Settings
from etl.pipeline import run_lot


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Charge un lot CSV NovaShop dans l'OLTP")
    parser.add_argument("--lot", required=True, help="Nom du répertoire de lot, par exemple lot1")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        summary = run_lot(Settings.from_env(), args.lot)
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    except Exception as error:
        print(f"ETL failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

