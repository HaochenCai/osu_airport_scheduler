"""Entry point: read Excel, solve the operations ILP, write a schedule workbook."""

from __future__ import annotations

import argparse
from pathlib import Path

from excel_io import load_model_data, write_input_template, write_solution
from model import solve


ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data" / "input_template.xlsx"
DEFAULT_OUTPUT = ROOT / "data" / "output_schedule.xlsx"


def main() -> None:
    parser = argparse.ArgumentParser(description="OSU Airport operations ILP")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Input Excel workbook")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output Excel workbook")
    parser.add_argument(
        "--write-template",
        action="store_true",
        help="Write an empty input template and exit",
    )
    args = parser.parse_args()

    if args.write_template:
        path = write_input_template(args.input)
        print(f"Wrote empty template: {path}")
        return

    if not args.input.exists():
        raise SystemExit(
            f"Input workbook not found: {args.input}\n"
            "Create one with: python run.py --write-template"
        )

    data = load_model_data(args.input)
    for note in data.notes:
        print(f"[note] {note}")
    print(
        f"Loaded {len(data.slots)} slots, {len(data.users)} users, "
        f"{len(data.aircraft)} aircraft, {len(data.instructors)} instructors, "
        f"{len(data.simulators)} simulators, {len(data.operations)} operation types."
    )

    result = solve(data)
    write_solution(args.output, data, result.status, result.objective, result.assignments)
    print(
        f"Status={result.status}  Q={result.objective}  "
        f"assignments={len(result.assignments)}  "
        f"vars={result.n_variables}  cons={result.n_constraints}"
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
