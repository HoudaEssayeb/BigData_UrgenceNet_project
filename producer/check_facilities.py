
from pathlib import Path
from collections import Counter
import json
import unicodedata
import re

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "data" / "reference" / "hospitals_2025.json"


def normalize(value):
    value = str(value).strip().lower()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        c for c in value if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", value)


with PATH.open(encoding="utf-8") as file:
    hospitals = json.load(file)

# Doublons exacts selon l'identité géographique et administrative
identities = [
    (
        normalize(h["region"]),
        normalize(h["province"]),
        normalize(h["commune"]),
        normalize(h["facility_name"]),
        normalize(h["category"]),
    )
    for h in hospitals
]

identity_counts = Counter(identities)
duplicates = {
    key: count
    for key, count in identity_counts.items()
    if count > 1
}

# Noms identiques dans une même commune
name_locations = [
    (
        normalize(h["commune"]),
        normalize(h["facility_name"]),
    )
    for h in hospitals
]

name_counts = Counter(name_locations)
repeated_names = {
    key: count
    for key, count in name_counts.items()
    if count > 1
}

# Répartition par catégorie
categories = Counter(h["category"] for h in hospitals)

print("=== CONTROLE DES HOPITAUX 2025 ===")
print("Total :", len(hospitals))
print("IDs uniques :", len({h["facility_id"] for h in hospitals}))
print("Identités exactes répétées :", len(duplicates))

print("\n=== NOMS REPETES DANS UNE COMMUNE ===")
print("Nombre de groupes :", len(repeated_names))

for (commune, name), count in repeated_names.items():
    print(f"{name} | {commune} : {count}")

print("\n=== CATEGORIES ===")
for category, count in sorted(categories.items()):
    print(f"{category}: {count}")
