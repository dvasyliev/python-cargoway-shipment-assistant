"""The three pilot numbers the sponsor asks for, with the baseline measured before the pilot."""

from pathlib import Path
from statistics import median

from app import db

STATEMENT = Path(__file__).resolve().parent.parent / "docs" / "problem-statement.md"


def read_baseline() -> dict:
    """The numbers measured before the pilot: the table "Baseline numbers" of the problem statement.

    They are read, not typed here, so the dashboard and the report always show what the sponsor signed.
    """
    values = {}
    for line in STATEMENT.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[1].isdigit():
            values[cells[0]] = int(cells[1])
    return {
        "first_answer": f"{values['Time to first answer in minutes']} min",
        "solved": f"{values['Solved by the customer in percent']}%",
        "handed_over": f"{values['Handed to a person in percent']}%",
    }


BASELINE = read_baseline()


def summarize(rows: list[tuple]) -> dict:
    """rows: (outcome, resolved, first_answer_ms) of every conversation in the period."""
    total = len(rows)
    if total == 0:
        return {"total": 0, "solved_pct": None, "handed_over_pct": None, "median_first_answer_s": None}
    solved = sum(1 for outcome, resolved, _ in rows if outcome == "answered" and resolved is True)
    handed = sum(1 for outcome, _, _ in rows if outcome == "handed over")
    times = [ms for _, _, ms in rows if ms is not None]
    return {
        "total": total,
        "solved_pct": round(100 * solved / total),
        "handed_over_pct": round(100 * handed / total),
        "median_first_answer_s": round(median(times) / 1000, 1) if times else None,
    }


def load(days: int = 7) -> dict:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT outcome, resolved, first_answer_ms FROM conversations "
            "WHERE created_at >= now() - make_interval(days => %s)",
            (days,),
        ).fetchall()
    return summarize(rows)
