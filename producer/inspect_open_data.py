
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
OPEN_DATA_DIR = ROOT_DIR / "data" / "open_data"
REPORT_DIR = ROOT_DIR / "data" / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_FILE = REPORT_DIR / "open_data_inspection.txt"

FILES = [
    "liste-des-hopitaux-2025.xlsx",
    "repartition-des-hopitaux-par-region-et-province-2020.xlsx",
    "essp-2025.xlsx",
    "liste-des-centres-de-sante-2011.xls",
]


def inspect_file(file_path):
    lines = []

    lines.append("=" * 90)
    lines.append(f"FILE: {file_path.name}")
    lines.append("=" * 90)

    if not file_path.exists():
        lines.append("ERROR: File not found")
        return lines

    try:
        # Read every sheet without assuming where headers start.
        excel = pd.ExcelFile(file_path)

        lines.append(f"Sheets: {excel.sheet_names}")

        for sheet_name in excel.sheet_names:
            lines.append("")
            lines.append(f"--- SHEET: {sheet_name} ---")

            raw = pd.read_excel(
                file_path,
                sheet_name=sheet_name,
                header=None
            )

            lines.append(f"Rows: {len(raw)}")
            lines.append(f"Columns: {len(raw.columns)}")

            lines.append("")
            lines.append("FIRST 15 ROWS (raw, without header interpretation):")

            preview = raw.head(15).fillna("")
            lines.append(preview.to_string(index=False, header=False))

            # Also test the usual first-row header interpretation.
            standard = pd.read_excel(
                file_path,
                sheet_name=sheet_name
            )

            lines.append("")
            lines.append("COLUMNS IF FIRST ROW IS HEADER:")
            lines.append(str([str(c) for c in standard.columns]))

            lines.append("")
            lines.append("NON-EMPTY VALUES PER COLUMN:")
            lines.append(str(standard.notna().sum().to_dict()))

            lines.append("")
            lines.append("MISSING VALUES PER COLUMN:")
            lines.append(str(standard.isna().sum().to_dict()))

    except Exception as exc:
        lines.append(f"ERROR: {type(exc).__name__}: {exc}")

    return lines


def main():
    report = []

    for filename in FILES:
        file_path = OPEN_DATA_DIR / filename
        report.extend(inspect_file(file_path))
        report.append("")

    REPORT_FILE.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("Inspection completed.")
    print(f"Report: {REPORT_FILE}")

    for filename in FILES:
        path = OPEN_DATA_DIR / filename
        print(
            f"{filename}: "
            f"{'FOUND' if path.exists() else 'MISSING'}"
        )


if __name__ == "__main__":
    main()
