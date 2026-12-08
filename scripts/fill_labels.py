"""Set the intent of the five validation rows that have none. The labels are fixed: no model is called."""

import csv
from pathlib import Path

CSV_PATH = Path(__file__).parent.parent / "data" / "conversations.csv"

LABELS = {
    "m065": "track_shipment",
    "m094": "track_shipment",
    "m075": "policy_question",
    "m085": "policy_question",
    "m108": "policy_question",
}


def main() -> None:
    with CSV_PATH.open(newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    filled = 0
    for row in rows:
        if row["id"] in LABELS and not row["intent"]:
            row["intent"] = LABELS[row["id"]]
            filled += 1
    with CSV_PATH.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"labels set: {filled}")


if __name__ == "__main__":
    main()
