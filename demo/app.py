import argparse
import json
from collections import Counter
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from demo_data import CLASSES, PRIORITIES, STATUSES, load_alerts


DEMO_ALERTS = Path(__file__).with_name("alerts_demo.jsonl")
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
STYLE_PATH = Path(__file__).with_name("style.css")
PRIORITY_COLORS = {"Wysoki": "#F192A4", "Średni": "#E8BD70", "Niski": "#6DCAC3"}
NAVIGATION = {
    "Dashboard": ":material/dashboard: Dashboard",
    "Alerty": ":material/notifications: Alerty",
    "Wyniki eksperymentu": ":material/monitoring: Wyniki eksperymentu",
}


def parse_args():
    parser = argparse.ArgumentParser(description="Wczytaj zapisane wyniki do demonstracji SOC.")
    parser.add_argument("--alerts", type=Path, help="Eksport alertów IDS w formacie JSONL.")
    parser.add_argument("--reports", type=Path, default=REPORTS_DIR, help="Katalog raportów Random Forest.")
    parser.add_argument("--llm", type=Path, help="Predykcje i opisy Llamy w formacie JSONL.")
    parser.add_argument("--llm-report", type=Path, help="Raport z testu Llamy w formacie JSON.")
    args = parser.parse_args()
    if not args.alerts and (args.llm or args.llm_report):
        parser.error("--llm i --llm-report wymagają --alerts")
    return args


def format_count(count):
    return f"{count:,}".replace(",", " ")


def show_distribution(title, counts, colors):
    st.subheader(title, anchor=False)
    total = sum(counts.values())
    rows = []
    for label, count in counts.items():
        share = count / total
        rows.append({
            "Kategoria": label,
            "Liczba alertów": count,
            "Udział": f"{share:.1%}".replace(".", ","),
            "Wartość": format_count(count),
        })

    chart = alt.Chart(pd.DataFrame(rows)).encode(
        x=alt.X("Liczba alertów:Q", axis=None, scale=alt.Scale(domain=[0, max(counts.values()) * 1.32])),
        y=alt.Y(
            "Kategoria:N",
            sort=list(counts),
            axis=alt.Axis(title=None, ticks=False, domain=False, labelPadding=10, labelFontSize=13),
        ),
    )
    bars = chart.mark_bar(size=16, cornerRadiusEnd=4).encode(
        color=alt.Color("Kategoria:N", scale=alt.Scale(domain=list(colors), range=list(colors.values())), legend=None),
        tooltip=["Kategoria:N", alt.Tooltip("Wartość:N", title="Liczba alertów"), "Udział:N"],
    )
    values = chart.mark_text(align="left", dx=8, fontSize=14, color="#EDF3FC").encode(text="Wartość:N")
    st.altair_chart(
        (bars + values)
        .properties(height=144, description=title, background="#0D1420")
        .configure_axisY(labelColor="#EDF3FC")
        .configure_view(stroke=None)
    )


def show_dashboard(alerts):
    classes = Counter(alert.ids_pred for alert in alerts)
    priorities = Counter(alert.priority[0] for alert in alerts)
    statuses = Counter(alert.status for alert in alerts)
    with st.container(key="dashboard_summary"):
        columns = st.columns(4)
        columns[0].metric("Alerty IDS", format_count(len(alerts)), border=True)
        columns[1].metric("Wysoki priorytet", format_count(priorities["Wysoki"]), border=True)
        columns[2].metric("Do weryfikacji", format_count(statuses["Do weryfikacji"]), border=True)
        coverage = sum(alert.llm_pred is not None for alert in alerts)
        columns[3].metric("Z predykcją Llamy", format_count(coverage), border=True)

    left, right = st.columns(2)
    with left.container(border=True):
        counts = {label: classes[label] for label in CLASSES[1:]}
        show_distribution("Kategorie IDS", counts, {"DoS Hulk": "#77A9FF", "FTP-Patator": "#A99AFF"})
    with right.container(border=True):
        counts = {priority: priorities[priority] for priority in PRIORITIES}
        show_distribution("Priorytety demonstracyjne", counts, PRIORITY_COLORS)


def show_alerts(alerts, synthetic):
    with st.container(border=True):
        first, second, third, fourth = st.columns(4)
        categories = first.multiselect("Kategoria IDS", sorted({alert.ids_pred for alert in alerts}), placeholder="Wszystkie")
        priorities = second.multiselect("Priorytet", PRIORITIES, placeholder="Wszystkie")
        statuses = third.multiselect("Status", STATUSES, placeholder="Wszystkie")
        query = fourth.text_input("Szukaj po ID").strip().casefold()
    matches = {
        alert.id: alert
        for alert in alerts
        if (not categories or alert.ids_pred in categories)
        and (not priorities or alert.priority[0] in priorities)
        and (not statuses or alert.status in statuses)
        and query in alert.id.casefold()
    }
    if not matches:
        st.info("Brak alertów pasujących do filtrów.")
        return

    left, right = st.columns([1.2, 1])
    with left.container(border=True):
        st.subheader("Lista alertów", anchor=False)
        st.caption(f"Alerty spełniające filtry: {format_count(len(matches))} z {format_count(len(alerts))}")
        st.dataframe(
            [
                {
                    "ID": alert.id,
                    "Kategoria IDS": alert.ids_pred,
                    "Priorytet": alert.priority[0],
                    "Status": alert.status,
                    "Pewność IDS": alert.confidence,
                }
                for alert in matches.values()
            ],
            hide_index=True,
            column_config={
                "ID": st.column_config.TextColumn(width=176),
                "Kategoria IDS": st.column_config.TextColumn(width=94),
                "Priorytet": st.column_config.TextColumn(width=82),
                "Status": st.column_config.TextColumn(width=83),
                "Pewność IDS": st.column_config.NumberColumn(width=96, format="percent"),
            },
        )
    with right.container(border=True):
        st.subheader("Szczegóły alertu", anchor=False)
        selected_id = st.selectbox("Wybierz alert", tuple(matches))
        show_alert_details(matches[selected_id], synthetic)


def show_alert_details(alert, synthetic):
    priority, reason = alert.priority
    left, middle = st.columns(2)
    left.metric("Predykcja IDS", alert.ids_pred)
    left.caption(f"Pewność IDS: {alert.confidence:.1%}")
    middle.metric("Llama · symulacja" if synthetic else "Predykcja Llamy", alert.llm_pred or "Brak wyniku")
    st.metric("Priorytet demonstracyjny", priority)
    st.caption(reason)
    st.caption(f"Status: {alert.status}")

    st.markdown("**Obserwacje przepływu**")
    st.dataframe(
        [{"Pole": name, "Wartość": str(value)} for name, value in alert.observations.items()],
        hide_index=True,
    )
    st.markdown("**Opis do weryfikacji przez analityka**")
    st.text(alert.description or "Brak zapisanego opisu.")


def read_report(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def show_experiment(alerts, reports_dir, llm_report_path):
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
    first.metric("Macro-F1", f"{rf_report['macro_f1']:.4f}", border=True)
    second.metric("Accuracy", f"{rf_report['accuracy']:.4f}", border=True)
    third.metric("Ataki pominięte przez IDS", format_count(rf_report["alerts"]["missed_attack"]), border=True)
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
    st.caption(f"Alerty w raporcie: {format_count(summary['n_alerts'])}")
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
            llm_row = llm_metrics_row("Llama 3.2 1B Instruct + LoRA", overall)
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
    st.html(STYLE_PATH)
    with st.sidebar:
        st.header("Triage SOC", anchor=False)
        page = st.radio("Widok", tuple(NAVIGATION), format_func=NAVIGATION.get, key="soc_navigation")
    st.title("Pulpit alertów" if page == "Dashboard" else page, anchor=False)
    if synthetic:
        st.info("Tryb demonstracyjny · syntetyczne alerty i symulowane odpowiedzi Llamy.", icon=":material/science:")
    elif args.llm is None:
        st.info("Zapisane alerty IDS · oczekujemy na plik predykcji Llamy.", icon=":material/database:")
    else:
        st.caption("Zapisane alerty IDS i predykcje Llamy z eksperymentu.")
    try:
        alerts = load_alerts(args.alerts or DEMO_ALERTS, args.llm, synthetic)
    except (OSError, ValueError) as error:
        st.error(f"Nie udało się wczytać alertów: {error}")
        return

    if page == "Wyniki eksperymentu":
        show_experiment(alerts, args.reports, args.llm_report)
    elif not alerts:
        st.info("W pliku nie ma alertów.")
    elif page == "Alerty":
        show_alerts(alerts, synthetic)
    else:
        show_dashboard(alerts)


if __name__ == "__main__":
    main()
