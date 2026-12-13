
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

FILE = Path("data/urgences_history.jsonl")
WINDOW_SECONDS = 15 * 60

rows = []
with FILE.open("r", encoding="utf-8") as f:
    for line_number, line in enumerate(f, start=1):
        try:
            event = json.loads(line)
            event["_parsed_time"] = datetime.fromisoformat(
                event["event_time"].replace("Z", "+00:00")
            )
            rows.append(event)
        except Exception as exc:
            raise ValueError(
                f"Erreur JSON/événement à la ligne {line_number}: {exc}"
            )

print(f"Lignes JSON valides : {len(rows)}")

# 1. Compter les événements uniques par visite et statut
events_by_key = defaultdict(list)
for event in rows:
    key = (event["visit_id"], event["status"])
    events_by_key[key].append(event)

duplicate_count = sum(
    len(events) - 1 for events in events_by_key.values()
)

# Les copies doivent être identiques à l'événement original.
non_identical_duplicates = sum(
    1
    for events in events_by_key.values()
    if any(event != events[0] for event in events[1:])
)

# 2. Vérifier les quatre étapes du cycle de vie
visits = defaultdict(dict)

for event in rows:
    visits[event["visit_id"]][event["status"]] = event["_parsed_time"]

expected_statuses = {
    "ARRIVED", "TRIAGED", "CARE_STARTED"
}

incomplete_visits = 0
invalid_sequences = 0

for visit_id, events in visits.items():
    terminal = set(events).intersection({"DISCHARGED", "TRANSFERRED"})

    if (
        not {"ARRIVED", "TRIAGED", "CARE_STARTED"}.issubset(events)
        or len(terminal) != 1
        or len(events) != 4
    ):
        incomplete_visits += 1
        continue

    terminal_status = next(iter(terminal))
    ordered_statuses = [
        "ARRIVED", "TRIAGED", "CARE_STARTED", terminal_status
    ]
    times = [events[status] for status in ordered_statuses]

    if times != sorted(times):
        invalid_sequences += 1


# 3. Reconstituer les événements tardifs par fenêtre de 15 minutes.
events_by_bucket = defaultdict(list)

for event in rows:
    timestamp = event["_parsed_time"].timestamp()
    bucket = int(timestamp // WINDOW_SECONDS)
    events_by_bucket[bucket].append(event)

late_count = 0

for bucket_events in events_by_bucket.values():
    latest_seen = None

    for event in bucket_events:
        event_time = event["_parsed_time"]

        if latest_seen is not None and event_time < latest_seen:
            late_count += 1

        if latest_seen is None or event_time > latest_seen:
            latest_seen = event_time

# 4. Comptages sur les événements uniques (sans doublons)
unique_events = [events[0] for events in events_by_key.values()]
status_counts = Counter(e["status"] for e in unique_events)

print("\n--- Résultats de validation ---")
print(f"Visites distinctes : {len(visits)}")
print(f"Événements uniques : {len(unique_events)}")
print(f"Doublons détectés : {duplicate_count}")
print(f"Doublons non identiques : {non_identical_duplicates}")
print(f"Événements tardifs détectés : {late_count}")
print(f"Visites incomplètes : {incomplete_visits}")
print(f"Séquences temporelles invalides : {invalid_sequences}")
print(f"Répartition des statuts uniques : {dict(status_counts)}")

# 5. Assertions finales
assert len(rows) == 51000
assert len(visits) == 12500
assert len(unique_events) == 50000
assert duplicate_count == 1000
assert non_identical_duplicates == 0
assert late_count == 2500
assert incomplete_visits == 0
assert invalid_sequences == 0

assert status_counts["ARRIVED"] == 12500
assert status_counts["TRIAGED"] == 12500
assert status_counts["CARE_STARTED"] == 12500
assert status_counts["DISCHARGED"] + status_counts["TRANSFERRED"] == 12500

print("\nVALIDATION RÉUSSIE : fichier prêt pour Spark.")
