<<<<<<< HEAD
# Demonstracja notatek przeglądowych SOC

Ten moduł jest niezależnym, statycznym dodatkiem do docelowej platformy zespołu.
Nie wymaga modelu, GPU, Streamlit, serwera ani dostępu do sieci.

Otwórz `review_notes/index.html` w przeglądarce. Dane są osadzone w HTML;
filtry i widok porównania działają lokalnie. Wszystkie przypadki są syntetyczne,
a wyświetlane odpowiedzi pochodzą z rzeczywistego pomiaru obu wariantów Llamy.

## Odtworzenie

Z głównego katalogu projektu (Windows):

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/09_eval_review_notes.py --output reports/09_review_notes_benchmark_v2.json
.\.venv\Scripts\python.exe -X utf8 -I scripts/10_export_review_demo.py --report reports/09_review_notes_benchmark_v2.json --output-dir demo/review_notes_v2
```

Pierwszy skrypt wymaga lokalnego modelu i adaptera. Drugi nie wymaga GPU.
Skrypty odmawiają nadpisania istniejących wyników.

## Kontrakt integracyjny

`review_notes/review_notes.json` jest gotowy do wczytania przez przyszłą
aplikację. `schema_version` identyfikuje wersję formatu. `metrics` zawiera
zbiorcze wyniki ścisłego formatowania, wierności wartości, czasu i pamięci
GPU. Każdy rekord `cases` ma:

- `id` — syntetyczny identyfikator;
- `origin` — zawsze `synthetic`;
- `human_review_required` — zawsze `true`;
- `source`, `material`, `review` — jawne statusy administracyjne;
- `expected_note` — notatkę referencyjną;
- `variants.baseline` i `variants.adapter` — notatki wygenerowane przez
  obie wersje modelu oraz sprawdzenia `strict` i `grounding`.

Nie ma pola oznaczającego decyzję o incydencie, rodzaju ataku lub odrzuceniu
alertu. Należy prezentować ograniczenia eksperymentu i zachować oznaczenie
syntetycznego pochodzenia. Moduł nie zastępuje docelowego klasyfikatora IDS.
=======
# Triage alertów SOC

Aplikacja Streamlit prezentuje zapisane alerty IDS, predykcje Llamy i raporty eksperymentalne. Do uruchomienia wystarczy CPU i Python 3.10 lub nowszy.

## Uruchomienie lokalne

Z katalogu głównego repozytorium, w PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r demo/requirements.txt
.\.venv\Scripts\python.exe -m streamlit run demo/app.py --server.address 127.0.0.1
```

Otwórz adres wskazany w terminalu, zwykle `http://127.0.0.1:8501`. Domyślnie aplikacja wczytuje sześć syntetycznych kart z `demo/alerts_demo.jsonl` i oznacza ich odpowiedzi Llamy jako symulowane. Widok eksperymentu wczytuje dotychczasowe raporty Random Forest z `reports/`.

### Krótki test działania

```powershell
.\.venv\Scripts\python.exe demo/smoke_test.py
```

Test otwiera widoki przez Streamlit AppTest, sprawdza filtrowanie i uruchamia aplikację z przykładowym eksportem IDS połączonym z zapisanym wynikiem Llamy. Przykładowa ścieżka na prezentację w trybie demo obejmuje `DEMO-001` (zgodność modeli), `DEMO-003` (niski priorytet) i `DEMO-004` (rozbieżność przy wyższej pewności IDS).

## Polityka priorytetu demonstracyjnego

| Priorytet | Reguła |
|---|---|
| Wysoki | IDS i Llama wskazują tę samą klasę ataku, a pewność IDS wynosi co najmniej 0,7. |
| Niski | Llama wskazuje `BENIGN`, a pewność IDS jest poniżej 0,7. |
| Średni | Pozostałe przypadki, w tym brak zapisanej predykcji Llamy. |

Pewność IDS to wynik dla wybranej przez IDS klasy. Reguła służy wyłącznie do prezentacji. Opis pozostaje sugestią do weryfikacji przez analityka. Status pochodzi z zapisanego rekordu i domyślnie ma wartość `Nowy`.

## Podłączenie wyników eksperymentu

Umieść `alerts_test.jsonl` w `data/processed/`. Dashboard i lista mogą korzystać z eksportu IDS już przed otrzymaniem predykcji Llamy. Widok eksperymentu domyślnie czyta raporty RF z repozytorium. Dla lokalnie odtworzonego eksperymentu użyj `--reports data/reproduced_reports`, jeśli w tym katalogu zapisano raporty 03 i 04 z tego samego przebiegu co eksport.

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py --server.address 127.0.0.1 -- --alerts data/processed/alerts_test.jsonl
```

Gdy będą dostępne predykcje Llamy i raport z testu, uruchom aplikację z dodatkowymi plikami:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py --server.address 127.0.0.1 -- --alerts data/processed/alerts_test.jsonl --llm data/processed/llm_test.jsonl --llm-report reports/llm_test.json
```

- `--alerts` przyjmuje JSONL generowany przez `scripts/04_alert_cards.py` z polami `id`, `observations`, `ids_pred` i `ids_proba`. Opcjonalne `reference.label` jest dostępne w widoku ewaluacji. Opcjonalny `status` to `Nowy`, `Do weryfikacji` lub `Sprawdzony`.
- `--llm` jest opcjonalny. Każdy wiersz JSONL zawiera `id` z eksportu IDS, `llm_pred` (`BENIGN`, `DoS Hulk` lub `FTP-Patator`) i tekst `description`. Przy braku predykcji dla danego ID aplikacja pokazuje „Brak wyniku”. Wartości priorytetu wylicza lokalnie według tabeli powyżej.
- `--llm-report` jest opcjonalny. Porównanie wymaga tego samego testowego zbioru alertów co `04_alert_cards_summary.json` w wybranym katalogu raportów. Obiekt `overall` oraz wpisy w `by_ids_pred` (według klasy przewidzianej przez IDS) zawierają liczniki opisane poniżej. Eksporty i raport powinny pochodzić z tego samego przebiegu.

| Pole licznika w raporcie Llamy | Znaczenie |
|---|---|
| `false_alarms_rejected` | Alerty z etykietą referencyjną `BENIGN`, które Llama klasyfikuje jako `BENIGN`. |
| `false_alarms_total` | Wszystkie alerty IDS z etykietą referencyjną `BENIGN`. |
| `attack_alerts_rejected` | Alerty z referencyjną klasą ataku, które Llama klasyfikuje jako `BENIGN`. |
| `attack_alerts_total` | Wszystkie alerty IDS z referencyjną klasą ataku. |
>>>>>>> main
