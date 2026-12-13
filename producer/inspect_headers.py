
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "open_data"

FILES = [
    "liste-des-hopitaux-2025.xlsx",
    "repartition-des-hopitaux-par-region-et-province-2020.xlsx",
    "essp-2025.xlsx",
    "liste-des-centres-de-sante-2011.xls",
]


def inspect_headers(filename):
    path = DATA_DIR / filename

    print("\n" + "=" * 100)
    print(f"FILE: {filename}")
    print("=" * 100)

    excel = pd.ExcelFile(path)

    for sheet in excel.sheet_names:
        df = pd.read_excel(
            path,
            sheet_name=sheet,
            header=None
        )

        print(f"\nSHEET: {sheet}")
        print(f"Dimensions: {df.shape}")

        for index, row in df.head(15).iterrows():
            values = row.astype("string").fillna("").tolist()

            non_empty = [
                f"Col {col}: {value.strip()}"
                for col, value in enumerate(values)
                if value.strip()
            ]

            if non_empty:
                print(f"Row index {index}:")
                for value in non_empty:
                    print("  ", value)


if __name__ == "__main__":
    for filename in FILES:
        inspect_headers(filename)
