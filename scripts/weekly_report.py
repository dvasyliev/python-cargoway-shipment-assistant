"""Print the weekly pilot report for the sponsor, from the same functions as /admin/dashboard.

Usage: uv run python -m scripts.weekly_report [--days 7]
"""

import argparse

from app.metrics import BASELINE, load


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=7)
    week = load(parser.parse_args().days)
    if week["total"] == 0:
        print("No conversations in this period.")
        return
    print(f"Conversations: {week['total']}")
    print(f"Solved by the customer: {week['solved_pct']}% (baseline {BASELINE['solved']})")
    print(f"Median time to first answer: {week['median_first_answer_s']} s (baseline {BASELINE['first_answer']})")
    print(f"Handed to a person: {week['handed_over_pct']}% (baseline {BASELINE['handed_over']})")


if __name__ == "__main__":
    main()
