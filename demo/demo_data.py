"""Load saved IDS alerts and join saved Llama predictions for the demo."""

import json
from dataclasses import dataclass
from pathlib import Path


CLASSES = ("BENIGN", "DoS Hulk", "FTP-Patator")
STATUSES = ("Nowy", "Do weryfikacji", "Sprawdzony")
PRIORITIES = ("Wysoki", "Średni", "Niski")
CONFIDENCE_THRESHOLD = 0.7


@dataclass(frozen=True)
class Alert:
    id: str
    observations: dict
    ids_pred: str
    ids_proba: dict
    status: str
    llm_pred: str | None
    description: str | None
    reference: dict | None

    @property
    def confidence(self):
        return self.ids_proba[self.ids_pred]

    @property
    def priority(self):
        if self.llm_pred == self.ids_pred and self.confidence >= CONFIDENCE_THRESHOLD:
            return "Wysoki", "Modele wskazują tę samą klasę ataku, a pewność IDS wynosi co najmniej 70%."
        if self.llm_pred == "BENIGN" and self.confidence < CONFIDENCE_THRESHOLD:
            return "Niski", "Llama wskazuje BENIGN, a pewność IDS jest poniżej 70%."
        if self.llm_pred is None:
            return "Średni", "Brakuje predykcji Llamy."
        return "Średni", "Wyniki modeli wymagają dodatkowej weryfikacji."


def read_jsonl(path: Path):
    records = {}
    with path.open(encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                alert_id = record["id"]
                if not isinstance(alert_id, str) or not alert_id.strip():
                    raise ValueError("ID musi być niepustym tekstem")
                if alert_id in records:
                    raise ValueError(f"powtórzone ID {alert_id}")
            except (TypeError, KeyError, ValueError) as error:
                raise ValueError(f"{path.name}, wiersz {line_number}: {error}") from error
            records[alert_id] = record
    return records


def load_alerts(alerts_path: Path, predictions_path: Path | None, synthetic: bool):
    records = read_jsonl(alerts_path)
    predictions = read_jsonl(predictions_path) if predictions_path else {}
    unknown_ids = predictions.keys() - records.keys()
    if unknown_ids:
        raise ValueError(f"Predykcja Llamy dla nieznanego ID: {min(unknown_ids)}.")

    alerts = []
    for alert_id, record in records.items():
        prediction = record if synthetic else predictions.get(alert_id)
        try:
            ids_pred = record["ids_pred"]
            scores = record["ids_proba"]
            observations = record["observations"]
            reference = record.get("reference")
            status = record.get("status", "Nowy")
            if ids_pred not in CLASSES[1:] or status not in STATUSES:
                raise ValueError("nieznana klasa alertu IDS lub status")
            if not isinstance(observations, dict) or not observations:
                raise ValueError("brak obserwacji przepływu")
            if not all(0 <= scores[label] <= 1 for label in CLASSES):
                raise ValueError("wyniki IDS muszą mieścić się w zakresie 0–1")
            if reference is not None and reference["label"] not in CLASSES:
                raise ValueError("nieznana etykieta referencyjna")
            label = prediction["llm_pred"] if prediction is not None else None
            description = prediction["description"] if prediction is not None else None
            if prediction is not None and (
                label not in CLASSES or not isinstance(description, str) or not description.strip()
            ):
                raise ValueError("oczekiwano klasy Llamy i niepustego opisu")
        except (TypeError, KeyError, ValueError) as error:
            raise ValueError(f"Alert {alert_id}: {error}") from error
        alerts.append(Alert(alert_id, observations, ids_pred, scores, status, label, description, reference))
    return alerts
