
from __future__ import annotations

import argparse
import json
import random
import sys
import time

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


# ============================================================
# Configuration
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

HOSPITALS_FILE = (
    ROOT_DIR / "data" / "reference" / "hospitals_2025.json"
)

DEFAULT_OUTPUT = (
    ROOT_DIR / "data" / "urgences_history.jsonl"
)

# Catégories hospitalières générales retenues pour la simulation.
# Les centres spécialisés et psychiatriques sont exclus par défaut.
TRANSFER_ELIGIBLE_CATEGORIES = {"HP", "HPr", "HR", "HIR"}

STATUSES = [
    "ARRIVED",
    "TRIAGED",
    "CARE_STARTED",
]

DEPARTMENTS = [
    "Urgences générales",
    "Traumatologie",
    "Médecine générale",
    "Pédiatrie",
    "Cardiologie",
    "Chirurgie",
]

TRANSFER_RATE = 0.08

# Nombre de patients synthétiques réutilisables.
PATIENT_POOL_SIZE = 6000


# Paramètres de qualité des données synthétiques.
LATE_EVENT_RATE = 0.05
DUPLICATE_EVENT_RATE = 0.02
MAX_LATENESS_MINUTES = 15


# ============================================================
# Chargement et validation du référentiel
# ============================================================

def load_hospitals(path: Path) -> list[dict]:
    """Charge et valide le référentiel hospitalier 2025."""

    if not path.exists():
        raise FileNotFoundError(
            f"Référentiel introuvable : {path}\n"
            "Exécute d'abord producer/prepare_facilities.py."
        )

    with path.open("r", encoding="utf-8") as file:
        hospitals = json.load(file)

    if not isinstance(hospitals, list) or not hospitals:
        raise ValueError("Le référentiel hospitalier est vide ou invalide.")

    required_fields = {
        "facility_id",
        "facility_name",
        "facility_type",
        "category",
        "region",
        "province",
        "commune",
    }

    seen_ids = set()

    for hospital in hospitals:
        missing = required_fields - hospital.keys()

        if missing:
            raise ValueError(
                f"Champs manquants dans un établissement : {missing}"
            )

        facility_id = hospital["facility_id"]

        if facility_id in seen_ids:
            raise ValueError(
                f"Identifiant hospitalier dupliqué : {facility_id}"
            )

        seen_ids.add(facility_id)

    return hospitals


def select_emergency_hospitals(hospitals: list[dict]) -> list[dict]:
    """Sélectionne les catégories hospitalières retenues."""

    eligible = [
        hospital
        for hospital in hospitals
        if hospital["facility_type"] == "HOSPITAL"
        and hospital["category"] in TRANSFER_ELIGIBLE_CATEGORIES
    ]

    if len(eligible) < 2:
        raise ValueError(
            "Il faut au moins deux hôpitaux admissibles "
            "pour simuler les transferts."
        )

    return eligible


# ============================================================
# Index géographique des hôpitaux
# ============================================================

def build_geographic_index(hospitals: list[dict]) -> dict:
    by_province_delegation = defaultdict(list)
    by_region = defaultdict(list)

    for hospital in hospitals:
        by_province_delegation[hospital["province"]].append(hospital)
        by_region[hospital["region"]].append(hospital)

    return {
        "province_delegation": by_province_delegation,
        "region": by_region,
    }



def choose_transfer_destination(
    source: dict,
    hospitals: list[dict],
    geographic_index: dict,
) -> dict:
    """
    Choisit une destination différente de la source.

    Priorité :
    1. Même province.
    2. Même région.
    3. Autre hôpital admissible.
    """

    candidates = [
        hospital
        for hospital in geographic_index["province_delegation"].get(
            source["province"], []
        )
        if hospital["facility_id"] != source["facility_id"]
    ]

    if not candidates:
        candidates = [
            hospital
            for hospital in geographic_index["region"].get(
                source["region"], []
            )
            if hospital["facility_id"] != source["facility_id"]
        ]

    if not candidates:
        candidates = [
            hospital
            for hospital in hospitals
            if hospital["facility_id"] != source["facility_id"]
        ]

    if not candidates:
        raise ValueError(
            f"Aucune destination possible pour {source['facility_id']}"
        )

    return random.choice(candidates)


# ============================================================
# Génération des événements
# ============================================================

def iso_utc(value: datetime) -> str:
    """Convertit une date en chaîne ISO 8601 UTC."""

    return (
        value.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )



def build_event(
    visit_id: str,
    patient_id: str,
    hospital: dict,
    status: str,
    event_time: datetime,
    priority: int | None = None,
    wait_minutes: int | None = None,
    department: str | None = None,
    desk_id: str | None = None,
    transfer_to: str | None = None,
) -> dict:
    """Construit un événement avec une granularité géographique explicite."""

    return {
        "visit_id": visit_id,
        "patient_id": patient_id,

        "facility_id": hospital["facility_id"],
        "facility_name": hospital["facility_name"],
        "facility_category": hospital["category"],

        "region": hospital["region"],
        "province_delegation": hospital["province"],
        "commune": hospital["commune"],

        "status": status,
        "priority": priority,
        "wait_minutes": wait_minutes,
        "department": department,
        "desk_id": desk_id,
        "transfer_to": transfer_to,
        "event_time": iso_utc(event_time),
    }



def generate_visit_events(
    visit_number: int,
    hospitals: list[dict],
    geographic_index: dict,
    patient_ids: list[str],
    start_time: datetime,
) -> list[dict]:
    """Génère les quatre événements cohérents d'une visite."""

    source = random.choice(hospitals)

    visit_id = f"VISIT_{visit_number:08d}"
    patient_id = random.choice(patient_ids)

    arrived_at = start_time

    # Priorité : 1 = plus urgente ; 5 = moins urgente.
    priority = random.choices(
        [1, 2, 3, 4, 5],
        weights=[5, 15, 35, 30, 15],
        k=1,
    )[0]

    # L'attente dépend de la priorité.
    wait_ranges = {
        1: (5, 30),
        2: (10, 60),
        3: (20, 90),
        4: (30, 120),
        5: (45, 180),
    }

    min_wait, max_wait = wait_ranges[priority]
    wait_minutes = random.randint(min_wait, max_wait)

    # Le triage intervient après l'arrivée et avant le début des soins.
    triage_duration = random.randint(
        1,
        min(15, wait_minutes - 1),
    )

    triaged_at = arrived_at + timedelta(minutes=triage_duration)

    # wait_minutes = délai total ARRIVED -> CARE_STARTED.
    care_started_at = arrived_at + timedelta(minutes=wait_minutes)

    department = random.choice(DEPARTMENTS)

    desk_number = random.randint(1, 5)
    desk_id = f"DESK_{source['facility_id']}_{desk_number:02d}"

    events = [
        build_event(
            visit_id=visit_id,
            patient_id=patient_id,
            hospital=source,
            status="ARRIVED",
            event_time=arrived_at,
        ),
        build_event(
            visit_id=visit_id,
            patient_id=patient_id,
            hospital=source,
            status="TRIAGED",
            event_time=triaged_at,
            priority=priority,
            department=department,
            desk_id=desk_id,
        ),
        build_event(
            visit_id=visit_id,
            patient_id=patient_id,
            hospital=source,
            status="CARE_STARTED",
            event_time=care_started_at,
            wait_minutes=wait_minutes,
            department=department,
        ),
    ]

    # Fin de visite : sortie ou transfert.
    is_transferred = random.random() < TRANSFER_RATE

    if is_transferred:
        destination = choose_transfer_destination(
            source,
            hospitals,
            geographic_index,
        )

        terminal_status = "TRANSFERRED"
        terminal_time = care_started_at + timedelta(
            minutes=random.randint(10, 60)
        )
        transfer_to = destination["facility_id"]

    else:
        terminal_status = "DISCHARGED"
        terminal_time = care_started_at + timedelta(
            minutes=random.randint(20, 180)
        )
        transfer_to = None

    events.append(
        build_event(
            visit_id=visit_id,
            patient_id=patient_id,
            hospital=source,
            status=terminal_status,
            event_time=terminal_time,
            transfer_to=transfer_to,
        )
    )

    return events



def prepare_file_events(
    events: list[dict],
    seed: int,
) -> list[dict]:
    """
    Prépare les événements JSONL.

    - 5 % d'événements réellement livrés en retard.
    - Retard maximal inférieur à 15 minutes.
    - 2 % de doublons physiques.
    - event_time reste inchangé.
    """

    rng = random.Random(seed)

    if not events:
        return []

    buckets = defaultdict(list)

    for index, event in enumerate(events):
        event_time = datetime.fromisoformat(
            event["event_time"].replace("Z", "+00:00")
        )

        timestamp = int(event_time.timestamp())
        bucket_number = timestamp // (
            MAX_LATENESS_MINUTES * 60
        )

        buckets[bucket_number].append((index, event))

    late_count = round(len(events) * LATE_EVENT_RATE)
    duplicate_count = round(len(events) * DUPLICATE_EVENT_RATE)

    # Un événement tardif doit avoir un événement plus récent
    # dans la même fenêtre de 15 minutes.
    late_candidates = []

    for bucket in buckets.values():
        ordered = sorted(
            bucket,
            key=lambda item: (
                item[1]["event_time"],
                item[0],
            ),
        )

        if len(ordered) < 2:
            continue

        latest_time = ordered[-1][1]["event_time"]

        for index, event in ordered[:-1]:
            if event["event_time"] < latest_time:
                late_candidates.append(index)

    if len(late_candidates) < late_count:
        raise RuntimeError(
            "Impossible de sélectionner suffisamment "
            "d'événements réellement tardifs."
        )

    late_indexes = set(
        rng.sample(late_candidates, late_count)
    )

    # Les doublons sont choisis parmi les événements non tardifs.
    duplicate_candidates = [
        index
        for index in range(len(events))
        if index not in late_indexes
    ]

    if len(duplicate_candidates) < duplicate_count:
        raise RuntimeError(
            "Impossible de sélectionner suffisamment de doublons."
        )

    duplicate_indexes = set(
        rng.sample(duplicate_candidates, duplicate_count)
    )

    prepared = []

    for bucket_number in sorted(buckets):
        bucket = sorted(
            buckets[bucket_number],
            key=lambda item: (
                item[1]["event_time"],
                item[0],
            ),
        )

        normal_events = [
            item for item in bucket
            if item[0] not in late_indexes
        ]

        late_events = [
            item for item in bucket
            if item[0] in late_indexes
        ]

        # Les événements normaux sont livrés avant les tardifs.
        for index, event in normal_events + late_events:
            prepared.append(event)

            if index in duplicate_indexes:
                prepared.append(event.copy())

    expected_total = len(events) + duplicate_count

    if len(prepared) != expected_total:
        raise RuntimeError(
            f"Volume final incorrect : {len(prepared)} "
            f"au lieu de {expected_total}."
        )

    print(f"Événements de base : {len(events)}")
    print(f"Événements tardifs sélectionnés : {late_count}")
    print(f"Doublons ajoutés : {duplicate_count}")
    print(f"Total des lignes JSONL : {len(prepared)}")

    return prepared


# ============================================================
# Mode FILE
# ============================================================


def generate_file(
    hospitals: list[dict],
    output_path: Path,
    event_count: int,
    seed: int,
) -> None:
    """Génère un historique JSONL avec retards et doublons contrôlés."""

    if event_count <= 0 or event_count % 4 != 0:
        raise ValueError(
            "--n doit être un nombre positif divisible par 4 "
            "(quatre événements par visite)."
        )

    random.seed(seed)

    geographic_index = build_geographic_index(hospitals)

    patient_ids = [
        f"PATIENT_{number:06d}"
        for number in range(1, PATIENT_POOL_SIZE + 1)
    ]

    number_of_visits = event_count // 4

    output_path.parent.mkdir(parents=True, exist_ok=True)

    base_time = datetime(
        2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc
    )

    current_time = base_time
    all_events = []
    transfer_count = 0

    print(f"Nombre de visites : {number_of_visits}")
    print(f"Nombre d'événements de base : {event_count}")
    print(f"Fichier de sortie : {output_path}")

    for visit_number in range(1, number_of_visits + 1):

        current_time += timedelta(
            seconds=random.randint(20, 180)
        )

        events = generate_visit_events(
            visit_number=visit_number,
            hospitals=hospitals,
            geographic_index=geographic_index,
            patient_ids=patient_ids,
            start_time=current_time,
        )

        all_events.extend(events)

        if events[-1]["status"] == "TRANSFERRED":
            transfer_count += 1

        if visit_number % 1000 == 0:
            print(
                f"Visites générées : "
                f"{visit_number}/{number_of_visits}"
            )

    # Vérification du volume de base.
    if len(all_events) != event_count:
        raise RuntimeError(
            f"Volume incorrect : {len(all_events)} "
            f"événements générés au lieu de {event_count}."
        )

    # Ajout contrôlé des événements tardifs et doublons.
    prepared_events = prepare_file_events(
        events=all_events,
        seed=seed + 1,
    )

    with output_path.open("w", encoding="utf-8") as file:
        for event in prepared_events:
            file.write(
                json.dumps(event, ensure_ascii=False) + "\n"
            )

    print("\nGénération terminée.")
    print(f"Visites : {number_of_visits}")
    print(f"Événements de base : {len(all_events)}")
    print(f"Transferts : {transfer_count}")
    print(f"Sorties : {number_of_visits - transfer_count}")
    print(f"Lignes finales : {len(prepared_events)}")


# ============================================================
# Mode KAFKA
# ============================================================

def generate_kafka(
    hospitals: list[dict],
    bootstrap_servers: str,
    topic: str,
    rate: float,
    seed: int,
    max_events: int | None,
) -> None:
    """Publie les événements synthétiques dans Kafka."""

    try:
        from kafka import KafkaProducer
    except ImportError:
        raise RuntimeError(
            "Le package kafka-python est absent. "
            "Installe-le avec : pip install kafka-python"
        )

    if rate <= 0:
        raise ValueError("--rate doit être supérieur à zéro.")

    random.seed(seed)

    geographic_index = build_geographic_index(hospitals)

    patient_ids = [
        f"PATIENT_{number:06d}"
        for number in range(1, PATIENT_POOL_SIZE + 1)
    ]

    producer = KafkaProducer(
        bootstrap_servers=bootstrap_servers.split(","),
        acks="all",
        retries=5,
    )

    print(f"Kafka : {bootstrap_servers}")
    print(f"Topic : {topic}")
    print(f"Débit cible : {rate} événements/seconde")
    print("Publication en cours. Ctrl+C pour arrêter.")

    base_time = datetime.now(timezone.utc)
    current_time = base_time

    visit_number = 0
    published = 0
    delay = 1.0 / rate

    try:
        while max_events is None or published < max_events:

            visit_number += 1

            current_time += timedelta(
                seconds=random.randint(20, 180)
            )

            events = generate_visit_events(
                visit_number=visit_number,
                hospitals=hospitals,
                geographic_index=geographic_index,
                patient_ids=patient_ids,
                start_time=current_time,
            )

            for event in events:
                if max_events is not None and published >= max_events:
                    break

                producer.send(
                    topic,
                    key=event["visit_id"].encode("utf-8"),
                    value=json.dumps(
                        event,
                        ensure_ascii=False,
                    ).encode("utf-8"),
                )

                published += 1

                if published % 100 == 0:
                    print(f"Événements publiés : {published}")

                time.sleep(delay)

        producer.flush()

    except KeyboardInterrupt:
        print("\nArrêt demandé par l'utilisateur.")

    finally:
        producer.flush()
        producer.close()

    print(f"Total publié : {published}")


# ============================================================
# Arguments CLI
# ============================================================

def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Générateur de données synthétiques UrgenceNet.ma"
        )
    )

    parser.add_argument(
        "--mode",
        choices=["file", "kafka"],
        required=True,
        help="Mode de génération.",
    )

    parser.add_argument(
        "--n",
        type=int,
        default=50000,
        help="Nombre d'événements en mode file.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Chemin du fichier JSONL.",
    )

    parser.add_argument(
        "--bootstrap-servers",
        default="localhost:9092",
        help="Adresse du broker Kafka.",
    )

    parser.add_argument(
        "--topic",
        default="urgences",
        help="Topic Kafka.",
    )

    parser.add_argument(
        "--rate",
        type=float,
        default=20,
        help="Débit Kafka en événements par seconde.",
    )

    parser.add_argument(
        "--max-events",
        type=int,
        default=None,
        help="Limite d'événements Kafka. Sans limite par défaut.",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Graine aléatoire pour la reproductibilité.",
    )

    return parser.parse_args()


# ============================================================
# Main
# ============================================================

def main():
    args = parse_arguments()

    try:
        print("Chargement du référentiel hospitalier 2025...")

        all_hospitals = load_hospitals(HOSPITALS_FILE)

        hospitals = select_emergency_hospitals(all_hospitals)

        print(f"Hôpitaux dans le référentiel : {len(all_hospitals)}")
        print(
            "Hôpitaux admissibles à la simulation : "
            f"{len(hospitals)}"
        )

        if args.mode == "file":
            generate_file(
                hospitals=hospitals,
                output_path=args.output,
                event_count=args.n,
                seed=args.seed,
            )

        elif args.mode == "kafka":
            generate_kafka(
                hospitals=hospitals,
                bootstrap_servers=args.bootstrap_servers,
                topic=args.topic,
                rate=args.rate,
                seed=args.seed,
                max_events=args.max_events,
            )

    except Exception as error:
        print(f"\nERREUR : {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
