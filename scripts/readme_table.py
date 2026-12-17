"""Print the README's TOI check table as markdown, generated from results/toi_check.json.

Usage: python scripts/readme_table.py   (paste output between the TOI TABLE markers in README.md;
tests/test_readme_numbers.py fails if the README copy differs from this output)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def table(root: Path = ROOT) -> str:
    r = json.loads((root / "results" / "toi_check.json").read_text("utf-8"))
    lines = ["| Shelter (article name) | NS code | Listed | Reporter counted | Peak seen | Peak closer than listed | Within 25 percent |",
             "|---|---|---|---|---|---|---|"]
    for row in r["rows"]:
        name = row["id"].replace("_", " ").title()
        code = "/".join(row["ns_codes"])
        if not row["scored"]:
            lines.append(f"| {name} | {code} | {row['listed_in_article']} | {row['beds_counted_by_reporter']} | not scored | not scored | not scored |")
            continue
        yn = lambda b: "yes" if b else "no"  # noqa: E731
        lines.append(f"| {name} | {code} | {row['listed_in_article']} | {row['beds_counted_by_reporter']} | "
                     f"{row['estimator_peak_seen']} | {yn(row['peak_closer_than_listed'])} | {yn(row['peak_within_25pct_of_beds'])} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())
