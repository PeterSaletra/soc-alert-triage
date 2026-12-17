import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


APP = Path(__file__).with_name("app.py")
PROCESSED = APP.resolve().parents[1] / "data" / "processed"


class DemoSmokeTest(unittest.TestCase):
    def assert_no_app_errors(self, app):
        self.assertFalse(app.exception, [item.message for item in app.exception])
        self.assertFalse(app.error, [item.value for item in app.error])

    @unittest.skipUnless((PROCESSED / "llm_test.json").is_file(), "Run scripts/14_eval_triage.py first")
    def test_triage_exports(self):
        self.check_saved_exports("--triage", "llm_test.json")

    @unittest.skipUnless((PROCESSED / "llm_optimized_test.json").is_file(), "Run the optimized evaluation first")
    def test_optimized_exports(self):
        self.check_saved_exports("--optimized", "llm_optimized_test.json")

    def check_saved_exports(self, option, filename):
        report = json.loads((PROCESSED / filename).read_text(encoding="utf-8"))
        with patch.object(sys, "argv", [str(APP), option]):
            app = AppTest.from_file(str(APP), default_timeout=30).run()
            self.assert_no_app_errors(app)
            if option == "--optimized":
                self.assertTrue(any(f"r={report['rank']}" in item.value for item in app.caption))
            self.assertEqual(app.metric[0].value, str(report["n_alerts"]))
            self.assertEqual(app.metric[3].value, app.metric[0].value)
            app.sidebar.radio[0].set_value("Alerty").run()
            self.assert_no_app_errors(app)
            self.assertIn("Opis szablonowy", app.text[0].value)
            rejected = sum(report["overall"][key] for key in ("false_alarms_rejected", "attack_alerts_rejected"))
            if rejected:
                app.multiselect[3].set_value(["BENIGN"]).run()
                self.assert_no_app_errors(app)
                self.assertEqual(len(app.selectbox[0].options), rejected)
            app.sidebar.radio[0].set_value("Wyniki eksperymentu").run()
            self.assert_no_app_errors(app)
            self.assertEqual(app.dataframe[-1].value.iloc[-1]["Macro-F1"], f"{report['classification']['macro_f1']:.4f}")

    def test_saved_lora_administrative_notes(self):
        with patch.object(sys, "argv", [str(APP)]):
            app = AppTest.from_file(str(APP)).run()
            self.assert_no_app_errors(app)
            app.sidebar.radio[0].set_value("Alerty").run()
            self.assert_no_app_errors(app)
            self.assertTrue(any("Human confirmation required." in item.value for item in app.text))
            self.assertTrue(any("Wygenerowana przez zapisany adapter LoRA" in item.value for item in app.caption))

    def test_synthetic_views(self):
        with patch.object(sys, "argv", [str(APP)]):
            app = AppTest.from_file(str(APP)).run()
            self.assert_no_app_errors(app)
            self.assertEqual(app.metric[0].value, "6")
            self.assertIn("symulowane", app.info[0].value)

            app.sidebar.radio[0].set_value("Alerty").run()
            app.multiselect[0].set_value(["DoS Hulk"])
            app.multiselect[1].set_value(["Niski"])
            app.multiselect[2].set_value(["Sprawdzony"])
            app.run()
            self.assert_no_app_errors(app)
            self.assertEqual(app.selectbox[0].options, ["DEMO-003"])
            self.assertEqual(app.metric[1].value, "BENIGN")
            self.assertEqual(app.metric[2].value, "Niski")
            app.text_input[0].set_value("brak-takiego-id").run()
            self.assertFalse(app.selectbox)

            app.sidebar.radio[0].set_value("Wyniki eksperymentu").run()
            self.assert_no_app_errors(app)
            self.assertIn("Oczekujemy", app.info[-1].value)
            self.assertEqual(len(app.dataframe), 2)
            app.radio(key="experiment_split").set_value("val").run()
            self.assert_no_app_errors(app)

    def test_saved_predictions_and_reference(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            alerts = Path(temp_dir) / "alerts.jsonl"
            predictions = Path(temp_dir) / "predictions.jsonl"
            report = Path(temp_dir) / "llm_report.json"
            alerts.write_text(json.dumps({
                "id": "test-001",
                "card": "IDS prediction (model output, not confirmed): DoS Hulk",
                "observations": {"Destination port": "80"},
                "ids_pred": "DoS Hulk",
                "ids_proba": {"BENIGN": 0.3, "DoS Hulk": 0.7, "FTP-Patator": 0},
                "reference": {"label": "BENIGN", "outcome": "false_alarm"},
                "meta": {
                    "split": "test", "uid": "001", "group": "g1", "ids_source": "fit_on_train",
                    "oof_fold": None, "sample_weight": 1.0,
                },
            }), encoding="utf-8")
            predictions.write_text(json.dumps({
                "id": "test-001",
                "llm_pred": "DoS Hulk",
                "description": "Zapisany opis.",
            }), encoding="utf-8")
            reports_dir = APP.resolve().parents[1] / "reports"
            baseline_path = Path(temp_dir) / "04_alert_cards_summary.json"
            shutil.copyfile(reports_dir / baseline_path.name, baseline_path)
            test_summary = json.loads(baseline_path.read_text(encoding="utf-8"))["test"]
            rf_path = Path(temp_dir) / "03_rf_report.json"
            rf_report = json.loads((reports_dir / rf_path.name).read_text(encoding="utf-8"))
            rf_report["test"]["macro_f1"] = 0.1234
            rf_path.write_text(json.dumps(rf_report), encoding="utf-8")
            overall = {
                "false_alarms_rejected": 0,
                "false_alarms_total": test_summary["outcomes"]["false_alarm"],
                "attack_alerts_rejected": 0,
                "attack_alerts_total": test_summary["n_alerts"] - test_summary["outcomes"]["false_alarm"],
            }
            report.write_text(json.dumps({"overall": overall, "by_ids_pred": {}}), encoding="utf-8")

            ids_arguments = [str(APP), "--alerts", str(alerts), "--reports", temp_dir]
            with patch.object(sys, "argv", ids_arguments):
                app = AppTest.from_file(str(APP)).run()
                app.sidebar.radio[0].set_value("Alerty").run()
                self.assert_no_app_errors(app)
                self.assertIn("oczekujemy na plik", app.info[0].value)
                self.assertEqual(app.metric[1].value, "Brak wyniku")
                self.assertEqual(app.metric[2].value, "Średni")

            arguments = [*ids_arguments, "--llm", str(predictions), "--llm-report", str(report)]
            with patch.object(sys, "argv", arguments):
                app = AppTest.from_file(str(APP)).run()
                app.sidebar.radio[0].set_value("Alerty").run()
                self.assert_no_app_errors(app)
                self.assertEqual(app.metric[1].label, "Predykcja Llamy")
                self.assertEqual(app.metric[2].value, "Wysoki")
                self.assertEqual([item.value for item in app.text], ["Zapisany opis."])
                app.sidebar.radio[0].set_value("Wyniki eksperymentu").run()
                app.text_input[0].set_value("test-001").run()
                self.assert_no_app_errors(app)
                self.assertEqual(app.metric[0].value, "0.1234")
                self.assertEqual(app.text[0].value, "Klasa referencyjna: BENIGN")
                self.assertEqual(app.dataframe[1].value.iloc[-1]["Metoda"], "Llama 3.2 1B Instruct + LoRA")


if __name__ == "__main__":
    unittest.main()
