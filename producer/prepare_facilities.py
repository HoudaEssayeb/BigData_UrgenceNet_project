from pathlib import Path
import hashlib
import json
import re
import unicodedata

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent

OPEN_DATA_DIR = ROOT / "data" / "open_data"
REFERENCE_DIR = ROOT / "data" / "reference"
REPORT_DIR = ROOT / "data" / "reports"

REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------
# Nettoyage et normalisation
# ---------------------------------------------------------

def clean_value(value):
    """Nettoie une valeur Excel sans modifier son contenu utile."""
    if pd.isna(value):
        return ""

    value = str(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def normalize_key(value):
    """Normalisation utilisée uniquement pour comparer et générer les IDs."""
    value = clean_value(value).lower()

    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = re.sub(r"[^a-z0-9]+", " ", value)
    return value.strip()


def make_facility_id(prefix, identity):
    """Génère un identifiant stable à partir de l'identité de l'établissement."""
    normalized = "|".join(normalize_key(part) for part in identity)

    digest = hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()[:12]

    return f"{prefix}_{digest.upper()}"


def read_excel(path, **kwargs):
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    return pd.read_excel(path, **kwargs)


def clean_dataframe(df):
    """Nettoie les cellules textuelles et supprime les lignes vides."""
    df = df.copy()

    for column in df.columns:
        df[column] = df[column].map(clean_value)

    df = df.replace("", pd.NA)
    df = df.dropna(how="all")

    return df


# ---------------------------------------------------------
# Hôpitaux 2025
# ---------------------------------------------------------

def prepare_hospitals():
    path = OPEN_DATA_DIR / "liste-des-hopitaux-2025.xlsx"

    df = read_excel(path, sheet_name="Hopitaux_2025", header=0)
    df = df.iloc[:, 0:5].copy()

    df.columns = [
        "region",
        "province",
        "commune",
        "facility_name",
        "category",
    ]

    df = clean_dataframe(df)

    records = []

    for row in df.to_dict(orient="records"):
        region = clean_value(row["region"])
        province = clean_value(row["province"])
        commune = clean_value(row["commune"])
        name = clean_value(row["facility_name"])
        category = clean_value(row["category"])

        if not all([region, province, commune, name, category]):
            continue

        identity = [
            region,
            province,
            commune,
            name,
            category,
        ]

        records.append({
            "facility_id": make_facility_id("HOSP", identity),
            "facility_name": name,
            "facility_type": "HOSPITAL",
            "category": category,
            "region": region,
            "province": province,
            "commune": commune,
            "source_file": path.name,
            "source_year": 2025,
        })

    return records


# ---------------------------------------------------------
# Établissements de soins de santé primaire 2025
# ---------------------------------------------------------

def prepare_primary_care():
    path = OPEN_DATA_DIR / "essp-2025.xlsx"

    # En-tête à la ligne Excel 5 => index pandas 4.
    # Les colonnes 0 à 4 contiennent le tableau principal.
    df = read_excel(
        path,
        sheet_name="RESSP 2025",
        header=4,
        usecols="A:E",
    )

    df.columns = [
        "region",
        "province",
        "commune",
        "facility_name",
        "category",
    ]

    df = clean_dataframe(df)

    records = []

    for row in df.to_dict(orient="records"):
        region = clean_value(row["region"])
        province = clean_value(row["province"])
        commune = clean_value(row["commune"])
        name = clean_value(row["facility_name"])
        category = clean_value(row["category"])

        if not all([region, province, commune, name, category]):
            continue

        identity = [
            region,
            province,
            commune,
            name,
            category,
        ]

        records.append({
            "facility_id": make_facility_id("PC", identity),
            "facility_name": name,
            "facility_type": "PRIMARY_CARE",
            "category": category,
            "region": region,
            "province": province,
            "commune": commune,
            "source_file": path.name,
            "source_year": 2025,
        })

    return records


# ---------------------------------------------------------
# Contrôle des sources historiques
# ---------------------------------------------------------

def inspect_historical_sources():
    results = []

    # Hôpitaux 2020 : en-tête ligne Excel 3.
    path_2020 = (
        OPEN_DATA_DIR
        / "repartition-des-hopitaux-par-region-et-province-2020.xlsx"
    )

    df_2020 = read_excel(
        path_2020,
        sheet_name="Hôpitaux",
        header=2,
        usecols="B:F",
    )

    df_2020.columns = [
        "region",
        "province",
        "facility_name",
        "category",
        "commune",
    ]

    df_2020 = clean_dataframe(df_2020)

    results.append(
        f"Hôpitaux historiques 2020 : {len(df_2020)} lignes exploitables"
    )

    # Centres de santé 2011 : en-tête ligne Excel 2,
    # colonnes D à G.
    path_2011 = OPEN_DATA_DIR / "liste-des-centres-de-sante-2011.xls"

    df_2011 = read_excel(
        path_2011,
        sheet_name="Feuil1",
        header=1,
        usecols="D:G",
    )

    df_2011.columns = [
        "province",
        "commune",
        "facility_name",
        "category",
    ]

    df_2011 = clean_dataframe(df_2011)

    results.append(
        f"Centres de santé historiques 2011 : {len(df_2011)} lignes exploitables"
    )

    return results


# ---------------------------------------------------------
# Export JSON
# ---------------------------------------------------------

def export_json(records, filename):
    path = REFERENCE_DIR / filename

    with path.open("w", encoding="utf-8") as file:
        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2,
        )

    return path


# ---------------------------------------------------------
# Rapport qualité
# ---------------------------------------------------------

def write_quality_report(hospitals, primary_care, historical_info):
    report_path = REPORT_DIR / "facilities_quality_report.txt"

    lines = [
        "URGENCENET.MA - RAPPORT DE PREPARATION DES REFERENTIELS",
        "=" * 65,
        "",
        "1. SOURCES 2025",
        f"Nombre d'hôpitaux : {len(hospitals)}",
        f"Nombre d'établissements de soins primaires : {len(primary_care)}",
        "",
        "2. CATEGORIES DES HOPITAUX",
    ]

    hospital_categories = {}
    for item in hospitals:
        category = item["category"]
        hospital_categories[category] = hospital_categories.get(category, 0) + 1

    for category, count in sorted(hospital_categories.items()):
        lines.append(f"  {category}: {count}")

    lines.extend([
        "",
        "3. CATEGORIES DES ETABLISSEMENTS DE SOINS PRIMAIRES",
    ])

    primary_categories = {}
    for item in primary_care:
        category = item["category"]
        primary_categories[category] = primary_categories.get(category, 0) + 1

    for category, count in sorted(primary_categories.items()):
        lines.append(f"  {category}: {count}")

    lines.extend([
        "",
        "4. CONTROLE DES IDENTIFIANTS",
        f"IDs hôpitaux uniques : {len({x['facility_id'] for x in hospitals})}",
        f"IDs soins primaires uniques : {len({x['facility_id'] for x in primary_care})}",
        "",
        "5. SOURCES HISTORIQUES (NON FUSIONNEES)",
    ])

    lines.extend(historical_info)

    lines.extend([
        "",
        "6. LIMITES DES DONNEES",
        "- Les données de passages aux urgences ne proviennent pas de ces fichiers.",
        "- Les patients, visites, temps d'attente et transferts seront synthétiques.",
        "- Les coordonnées GPS, capacités et nombres de lits ne sont pas déduits.",
        "- Les sources 2020 et 2011 sont conservées pour comparaison historique.",
    ])

    report_path.write_text("\n".join(lines), encoding="utf-8")

    return report_path


# ---------------------------------------------------------
# Programme principal
# ---------------------------------------------------------

def main():
    print("\nPreparation des referentiels UrgenceNet.ma\n")

    hospitals = prepare_hospitals()
    primary_care = prepare_primary_care()
    historical_info = inspect_historical_sources()

    hospitals_path = export_json(
        hospitals,
        "hospitals_2025.json",
    )

    primary_path = export_json(
        primary_care,
        "primary_care_2025.json",
    )

    report_path = write_quality_report(
        hospitals,
        primary_care,
        historical_info,
    )

    print("Preparation terminee.")
    print(f"Hopitaux 2025 : {len(hospitals)}")
    print(f"Soins primaires 2025 : {len(primary_care)}")
    print(f"\nFichier : {hospitals_path}")
    print(f"Fichier : {primary_path}")
    print(f"Rapport : {report_path}")


if __name__ == "__main__":
    main()