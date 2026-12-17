import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

from demo_data import PRIORITIES, STATUSES, load_alerts
from demo_review_notes import load_demo_review_notes


DEMO_ALERTS = Path(__file__).with_name("alerts_demo.jsonl")
DEMO_REVIEW_NOTES = Path(__file__).with_name("llm_review_notes.jsonl")
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
PROCESSED_DIR = REPORTS_DIR.parent / "data" / "processed"


def parse_args():
    parser = argparse.ArgumentParser(description="Wczytaj zapisane wyniki do demonstracji SOC.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--triage", action="store_true", help="Wczytaj test pierwszego adaptera LoRA.")
    mode.add_argument("--optimized", action="store_true", help="Wczytaj test adaptera wybranego na walidacji.")
    parser.add_argument("--alerts", type=Path, help="Eksport alertów IDS w formacie JSONL.")
    parser.add_argument("--reports", type=Path, default=REPORTS_DIR, help="Katalog raportów Random Forest.")
    parser.add_argument("--llm", type=Path, help="Predykcje i opisy Llamy w formacie JSONL.")
    parser.add_argument("--llm-report", type=Path, help="Raport z testu Llamy w formacie JSON.")
    args = parser.parse_args()
    if args.triage or args.optimized:
        if args.alerts or args.llm or args.llm_report:
            parser.error("Dla własnych ścieżek pomiń --triage i --optimized.")
        stem = "llm_optimized_test" if args.optimized else "llm_test"
        args.alerts = PROCESSED_DIR / "alerts_test.jsonl"
        args.llm = PROCESSED_DIR / f"{stem}.jsonl"
        args.llm_report = PROCESSED_DIR / f"{stem}.json"
    if not args.alerts and (args.llm or args.llm_report):
        parser.error("--llm i --llm-report wymagają --alerts")
    return args


def show_dashboard(alerts):
    st.header("Dashboard")
    classes = Counter(alert.ids_pred for alert in alerts)
    priorities = Counter(alert.priority[0] for alert in alerts)
    statuses = Counter(alert.status for alert in alerts)
    columns = st.columns(4)
    columns[0].metric("Alerty IDS", len(alerts))
    columns[1].metric("Wysoki priorytet", priorities["Wysoki"])
    columns[2].metric("Do weryfikacji", statuses["Do weryfikacji"])
    columns[3].metric("Z predykcją Llamy", sum(alert.llm_pred is not None for alert in alerts))

    left, right = st.columns(2)
    with left:
        st.subheader("Kategorie IDS")
        st.bar_chart(pd.Series(classes, name="Alerty"), y_label="Liczba alertów", color="#3577c2")
    with right:
        st.subheader("Priorytety demonstracyjne")
        counts = {priority: priorities[priority] for priority in PRIORITIES}
        st.bar_chart(pd.Series(counts, name="Alerty"), y_label="Liczba alertów", color="#1e8a77")


def show_alerts(alerts, synthetic, review_notes=None):
    st.header("Alerty")
    first, second, third = st.columns(3)
    categories = first.multiselect("Kategoria IDS", sorted({alert.ids_pred for alert in alerts}))
    priorities = second.multiselect("Priorytet", PRIORITIES)
    statuses = third.multiselect("Status", STATUSES)
    predictions = sorted({a.llm_pred for a in alerts if a.llm_pred})
    labels = st.multiselect("Predykcja Llamy", predictions) if predictions else []
    query = st.text_input("Szukaj po ID").strip().casefold()
    matches = {
        alert.id: alert
        for alert in alerts
        if (not categories or alert.ids_pred in categories)
        and (not priorities or alert.priority[0] in priorities)
        and (not statuses or alert.status in statuses)
        and (not labels or alert.llm_pred in labels)
        and query in alert.id.casefold()
    }
    if not matches:
        st.info("Brak alertów pasujących do filtrów.")
        return

    st.caption(f"Alerty spełniające filtry: {len(matches)} z {len(alerts)}")
    st.dataframe(
        [
            {
                "ID": alert.id,
                "Kategoria IDS": alert.ids_pred,
                "Llama": alert.llm_pred or "Brak wyniku",
                "Pewność IDS": f"{alert.confidence:.1%}",
                "Priorytet": alert.priority[0],
                "Status": alert.status,
            }
            for alert in matches.values()
        ],
        hide_index=True,
    )
    selected_id = st.selectbox("Wybierz alert", tuple(matches))
    show_alert_details(matches[selected_id], synthetic, (review_notes or {}).get(selected_id))


def show_alert_details(alert, synthetic, review_note=None):
    st.subheader(f"Alert {alert.id}")
    priority, reason = alert.priority
    left, middle, right = st.columns(3)
    left.metric("Predykcja IDS", alert.ids_pred)
    left.caption(f"Pewność IDS: {alert.confidence:.1%}")
    middle.metric("Llama · symulacja" if synthetic else "Predykcja Llamy", alert.llm_pred or "Brak wyniku")
    right.metric("Priorytet demonstracyjny", priority)
    right.caption(reason)
    st.caption(f"Status: {alert.status}")

    st.markdown("**Obserwacje przepływu**")
    st.dataframe(
        [{"Pole": name, "Wartość": str(value)} for name, value in alert.observations.items()],
        hide_index=True,
    )
    st.markdown("**Opis do weryfikacji przez analityka**")
    st.text(alert.description or "Brak zapisanego opisu.")
    if synthetic and review_note is not None:
        st.markdown("**Notatka administracyjna Llama + LoRA**")
        provenance = ("Wygenerowana przez zapisany adapter LoRA" if review_note["generation_status"] == "lora"
                      else "Jawny szablon zastępczy — odpowiedź modelu nie przeszła kontroli formatu")
        st.caption(f"{provenance}. Dane syntetyczne; nie jest to predykcja ani ocena incydentu.")
        st.text(review_note["note"])


def read_report(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_triage_exports(args):
    report = read_report(args.llm_report)
    for path, key in ((args.alerts, "alerts_sha256"), (args.llm, "predictions_sha256")):
        if hashlib.sha256(path.read_bytes()).hexdigest() != report.get(key):
            raise ValueError(f"{path.name} nie odpowiada raportowi z testu LoRA.")
    return report


def show_experiment(alerts, reports_dir, llm_report_path):
    st.header("Wyniki eksperymentu")
    split = st.radio(
        "Zbiór", ("test", "val"),
        format_func={"test": "Test", "val": "Walidacja"}.get,
        horizontal=True, key="experiment_split",
    )
    try:
        rf_report = read_report(reports_dir / "03_rf_report.json")[split]
        summary = read_report(reports_dir / "04_alert_cards_summary.json")[split]
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Nie udało się odczytać raportów IDS: {error}")
        return

    st.subheader("Random Forest · wszystkie przepływy")
    st.caption("Źródło: raport bazowy Random Forest (03_rf_report.json).")
    first, second, third = st.columns(3)
    first.metric("Macro-F1", f"{rf_report['macro_f1']:.4f}")
    second.metric("Accuracy", f"{rf_report['accuracy']:.4f}")
    third.metric("Ataki pominięte przez IDS", rf_report["alerts"]["missed_attack"])
    st.dataframe(
        [
            {
                "Klasa": label,
                "Precision": f"{metrics['precision']:.4f}",
                "Recall": f"{metrics['recall']:.4f}",
                "F1": f"{metrics['f1']:.4f}",
                "Przepływy": metrics["support"],
            }
            for label, metrics in rf_report["per_class"].items()
        ],
        hide_index=True,
    )

    st.subheader("Triage · alerty wygenerowane przez IDS")
    st.caption(f"Alerty w raporcie: {summary['n_alerts']:,}".replace(",", " "))
    rows = []
    for rule, metrics in summary["confidence_threshold_baseline"].items():
        rows.append({
            "Metoda": f"Pewność IDS < {rule.rsplit('_', 1)[-1]}",
            "Fałszywe alarmy odrzucone": f"{metrics['false_alarms_rejected']} / {metrics['false_alarms_total']}",
            "Alerty dotyczące ataku odrzucone": f"{metrics['other_alerts_rejected']} / {metrics['other_alerts_total']}",
        })
    if split == "test" and llm_report_path:
        try:
            report = read_report(llm_report_path)
            overall = report["overall"]
            baseline = next(iter(summary["confidence_threshold_baseline"].values()))
            if (
                overall["false_alarms_total"] != baseline["false_alarms_total"]
                or overall["attack_alerts_total"] != baseline["other_alerts_total"]
            ):
                raise ValueError("liczebności alertów różnią się od raportu bazowego dla testu")
            method = "Llama 3.2 1B Instruct + LoRA"
            if "base_llama" in report and "unthresholded_lora" in report:
                previous = reports_dir / "14_triage_test.json"
                if previous.is_file():
                    original = read_report(previous)
                    if original.get("alerts_sha256") == report.get("alerts_sha256"):
                        rows.append(llm_metrics_row("LoRA · 8 pól", original["overall"]))
                rows.append(llm_metrics_row("Llama bez adaptera · 17 pól", report["base_llama"]["overall"]))
                rows.append(llm_metrics_row("LoRA · 17 pól, najwyższy wynik", report["unthresholded_lora"]["overall"]))
                method = f"LoRA · 17 pól, próg {report['benign_threshold']:.3f}"
            llm_row = llm_metrics_row(method, overall)
            by_attack = [llm_metrics_row(label, counts) for label, counts in report["by_ids_pred"].items()]
            rows.append(llm_row)
        except (OSError, ValueError, KeyError, TypeError) as error:
            st.error(f"Nie udało się odczytać raportu Llamy: {error}")
            by_attack = []
    else:
        by_attack = []
        if split == "test":
            st.info("Oczekujemy na wyniki testu Llamy.")
    st.dataframe(rows, hide_index=True)
    if by_attack:
        st.markdown("**Wyniki Llamy według klasy przewidzianej przez IDS**")
        st.dataframe(by_attack, hide_index=True)
        if "classification" in report and "ids_on_same_alerts" in report:
            st.markdown("**Klasyfikacja na tych samych alertach testowych**")
            st.caption("Wynik BENIGN oznacza propozycję odrzucenia alertu. Aplikacja zachowuje wszystkie alerty.")
            st.dataframe([
                {"Model": name, "Macro-F1": f"{metrics['macro_f1']:.4f}",
                 **{f"F1 · {label}": f"{values['f1']:.4f}" for label, values in metrics["per_class"].items()}}
                for name, metrics in (("IDS", report["ids_on_same_alerts"]), ("Llama + LoRA", report["classification"]))
            ], hide_index=True)

    st.markdown("**Ograniczenia eksperymentu**")
    st.markdown(
        "- Mała liczba fałszywych alarmów zwiększa niepewność oszacowania skuteczności triage.\n"
        "- Triage obejmuje przepływy zgłoszone przez IDS. Ataki pominięte na pierwszym etapie są liczone osobno.\n"
        "- CIC-IDS2017 dostarcza etykiety typu ruchu. Priorytet demonstracyjny wynika z reguł aplikacji."
    )
    references = {alert.id: alert.reference for alert in alerts if alert.reference is not None}
    if references:
        with st.expander("Etykieta referencyjna zapisanego alertu"):
            alert_id = st.text_input("ID alertu z eksportu").strip()
            if alert_id in references:
                st.text(f"Klasa referencyjna: {references[alert_id]['label']}")
            elif alert_id:
                st.info("Brak etykiety referencyjnej dla tego ID.")


def llm_metrics_row(method, counts):
    pairs = (
        (counts["false_alarms_rejected"], counts["false_alarms_total"]),
        (counts["attack_alerts_rejected"], counts["attack_alerts_total"]),
    )
    for rejected, total in pairs:
        if type(rejected) is not int or type(total) is not int or not 0 <= rejected <= total:
            raise ValueError(f"{method}: oczekiwano liczników całkowitych od 0 do liczby alertów")
    return {
        "Metoda": method,
        "Fałszywe alarmy odrzucone": f"{pairs[0][0]} / {pairs[0][1]}",
        "Alerty dotyczące ataku odrzucone": f"{pairs[1][0]} / {pairs[1][1]}",
    }


def main():
    args = parse_args()
    synthetic = args.alerts is None
    st.set_page_config(page_title="SOC · Triage alertów", layout="wide")
    st.title("Triage alertów SOC")
    if synthetic:
        st.info("Tryb demonstracyjny · syntetyczne alerty i symulowane predykcje Llamy. Notatki administracyjne mogą pochodzić z zapisanego adaptera LoRA.")
    elif args.llm is None:
        st.info("Zapisane alerty IDS · oczekujemy na plik predykcji Llamy.")
    else:
        st.caption("Zapisane alerty IDS i predykcje Llamy z eksperymentu.")
    page = st.sidebar.radio("Widok", ("Dashboard", "Alerty", "Wyniki eksperymentu"))
    try:
        if args.triage or args.optimized:
            report = verify_triage_exports(args)
            if args.optimized:
                st.caption(f"17 pól · LoRA r={report['rank']} · epoka {report['selected_epoch']} · "
                           f"próg wyniku BENIGN ≥ {report['benign_threshold']:.3f}")
        alerts = load_alerts(args.alerts or DEMO_ALERTS, args.llm, synthetic)
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.error(f"Nie udało się wczytać alertów: {error}")
        return

    review_notes = {}
    if synthetic and DEMO_REVIEW_NOTES.is_file():
        try:
            review_notes = load_demo_review_notes(DEMO_REVIEW_NOTES, alerts)
        except (OSError, ValueError, KeyError) as error:
            st.warning(f"Notatki LoRA nie zostały wczytane: {error}")

    if page == "Wyniki eksperymentu":
        show_experiment(alerts, args.reports, args.llm_report)
    elif not alerts:
        st.info("W pliku nie ma alertów.")
    elif page == "Alerty":
        show_alerts(alerts, synthetic, review_notes)
    else:
        show_dashboard(alerts)


if __name__ == "__main__":
    main()
