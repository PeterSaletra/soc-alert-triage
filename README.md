# soc-alert-triage

Triage alertów IDS: klasyczny Random Forest generuje alerty, a Llama 3.2 1B Instruct dostrojona metodą LoRA ocenia, które z nich są prawdziwe. Opcjonalny eksperyment to porównanie z Llamą z trenowaną głowicą klasyfikacyjną i zamrożoną bazą. Zakres i uzasadnienia: [.github/PROJECT_OVERVIEW.md](.github/PROJECT_OVERVIEW.md). Lista zadań: [TASKS.md](TASKS.md).

## Dane

CIC-IDS2017, oryginalne CSV (MachineLearningCVE, 8 plików dziennych, 2 830 743 przepływy). Zostają trzy klasy: `BENIGN`, `DoS Hulk`, `FTP-Patator`.

Oficjalny link UNB z bezpośrednim pobraniem już nie działa. Korzystamy z publicznego mirrora HF `c01dsnap/CIC-IDS2017`, rewizja `4e9edfa727f800b6f595bc2ee7420527156562b2`. Skrypt pobierania sprawdza rozmiar i SHA-256 wszystkich ośmiu CSV, wznawia nieukończone pobrania i nie wymaga konta HF.

Po przygotowaniu środowiska Python:

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/00_download_data.py
```

Na Linux/macOS: `.venv/bin/python -I scripts/00_download_data.py`.

`data/` i `models/` są w `.gitignore`.

## Model bazowy LLM

1. Pobierz plik [Llama-3.2-1B-Instruct-f16.gguf](https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/blob/main/Llama-3.2-1B-Instruct-f16.gguf) (wariant F16, 2,48 GB) z publicznego repozytorium bartowski. Pobranie nie wymaga konta Hugging Face; obowiązuje licencja Llama 3.2.
2. Utwórz katalog `llm/` w głównym katalogu projektu, jeśli jeszcze nie istnieje.
3. Umieść pobrany plik pod dokładną ścieżką `llm/Llama-3.2-1B-Instruct-f16.gguf`.

Pliki `llm/*.gguf` są wykluczone przez `.gitignore`. Nie dodawaj wag modelu do repozytorium.

## Uruchomienie

### Windows 11 (AMD Radeon RX 9070 XT)

Do etapu LLM używamy oddzielnego środowiska `.venv` z Pythonem 3.12.
PyTorch należy zainstalować w wariancie ROCm dla Windows (nie domyślnym
wariancie z PyPI). Instrukcja AMD: [PyTorch 2.9.1 / ROCm 7.2.1](https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.2.1/docs/install/installrad/windows/install-pytorch.html).

Po zainstalowaniu PyTorch w `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e . "transformers==4.57.6" "accelerate>=1,<2" "peft==0.17.1" "gguf==0.19.0" safetensors sentencepiece pytest
.\.venv\Scripts\python.exe scripts/00_check_environment.py --require-gpu
```

Skrypt kontrolny sprawdza wersje bibliotek, dostępność GPU oraz pojedynczy
krok uczenia głowicy na małej Llamie o losowych wagach, bez logowania i bez
pobierania modelu. To test środowiska, nie test jakości klasyfikatora.

W lokalnym środowisku zweryfikowano również wczytanie modelu GGUF F16 oraz
inferencję na RX 9070 XT z `gguf==0.19.0`. Wersja PEFT 0.17.1 poprawnie
dołącza adapter; PEFT 0.18.0 powoduje błąd związany z brakiem obsługi
`torch.distributed.tensor` w tym wydaniu PyTorch ROCm na Windows.

### Scalone modele GGUF

Obie wersje klasyfikatora można zapisać jako odrębne kompletne modele
Llama 3.2 1B Instruct w formacie GGUF F16. Każdy plik zawiera model
bazowy, tokenizer i wagi po scaleniu z jednym adapterem LoRA.
Skrypt wykorzystuje `merge_and_unload(safe_merge=True)` z PEFT,
zachowuje oryginalny układ tensorów Llamy oraz sprawdza ponowne wczytanie.

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/19_merge_lora.py
```

Wyniki zostają w `models/merged/`:

- `Llama-3.2-1B-Instruct-SOC-r8-f16.gguf` — pierwszy adapter, 8 pól.
- `Llama-3.2-1B-Instruct-SOC-r16-f16.gguf` — wybrany drugi adapter, 17 pól.
- Pliki JSON o tych samych nazwach przechowują sumy kontrolne i reguły
  klasyfikacji, w tym próg BENIGN 0,55 drugiej wersji.

Do swobodnej generacji tekstu wystarczy odpowiedni GGUF w zgodnym programie.
Do odtworzenia klasyfikacji SOC potrzebne są też format karty i reguła
wyboru spośród trzech tokenów. Funkcje `load_merged_model(path)` i
`predict()` z `socalert.triage_llm` odtwarzają tę procedurę na podstawie
towarzyszącego JSON-a. Wyniki weryfikacji zapisano w
[raporcie scalania](reports/19_merge_report.json).

Obydwa pliki zajmują po 2 479 595 360 bajtów. Przy wczytaniu bez adaptera
wyniki są zgodne z modelem scalonym w pamięci. Na kontrolnych 840 alertach
walidacyjnych żadna decyzja nie zmieniła się względem oddzielnych
adapterów, mimo niewielkich różnic logitów wynikających z zaokrąglenia F16.

Interaktywny chat w terminalu (wymaga GPU):

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/20_chat_merged.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/20_chat_merged.py --model models/merged/Llama-3.2-1B-Instruct-SOC-r16-f16.gguf
```

Polecenia `/reset` i `/exit` czyszczą rozmowę i kończą program.
Adaptery były uczone wyboru klasy, więc swobodna rozmowa może dawać
odpowiedzi gorszej jakości niż bazowa Llama. Chat nie stanowi ewaluacji
klasyfikatora SOC.

Skrypt nie nadpisuje modelu bazowego, adapterów ani wcześniejszych eksportów.
Do powtórki podaj nowe `--output-dir` i `--report`. Wagi nadal pozostają poza Git.

### Porównanie adapterów LoRA

Pierwszy adapter korzysta z 8 pól karty i reguły największego wyniku.
Drugi eksperyment obejmuje 17 pól, rangi 8, 16 i 32 oraz próg dla BENIGN.
Oba tryby pozostawiają ostateczną decyzję analitykowi. Wyniki zestawia
[raport porównawczy](reports/17_triage_comparison.json).

Gotowy eksport drugiego eksperymentu można otworzyć na CPU.

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py --server.address 127.0.0.1 -- --optimized
```

### Pierwszy adapter LoRA do klasyfikacji alertów

Llama 3.2 1B Instruct korzysta z osobnego adaptera PEFT w `models/lora_triage/`.
Baza GGUF pozostaje zamrożona. Do klasyfikacji służą wyłącznie wyniki dla
trzech tokenów z oryginalnej głowicy językowej. Token `A` oznacza `BENIGN`,
`B` oznacza `DoS Hulk`, a `C` oznacza `FTP-Patator`. Model wybiera token
z najwyższym wynikiem. Swobodne generowanie tekstu nie odtwarza tej procedury.

Po przygotowaniu danych skryptami 01–06 oraz lokalnej Llamy można odtworzyć trening i test.

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/13_train_triage.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/14_eval_triage.py
```

1. Skrypt 13 sprawdza pochodzenie predykcji OOF i rozłączność grup treningowych
   i walidacyjnych. Wykorzystuje klasę IDS, jej wynik i przedział pewności oraz
   osiem pól karty (port, czas, pakiety, bajty i początkowe okna TCP w obu
   kierunkach). Identyfikatory, metadane i etykieta referencyjna pozostają poza promptem.
2. Próbkowanie zachowuje wszystkie pomyłki IDS i alerty z pewnością poniżej 0,9.
   Z pozostałych dobieramy do 512 kart na klasę w treningu i do 256 w walidacji.
   Każdy treningowy przykład BENIGN występuje osiem razy w epoce. Walidacja
   służy wyłącznie do wyboru epoki według macro-F1, przy remisie według niższej
   straty. Po zapisie skrypt ponownie wczytuje bazę, adapter i tokenizer oraz
   porównuje wyniki dla całej próbki walidacyjnej.
3. Skrypt 14 sprawdza sumę SHA-256 wag i format zadania, klasyfikuje pełny
   `alerts_test.jsonl` i zapisuje `llm_test.jsonl` oraz `llm_test.json`
   w `data/processed/`. Test zachowuje naturalny rozkład klas wśród alertów IDS.
   Opisy w eksporcie powstają z jawnego szablonu. Priorytet wylicza aplikacja.

Wagi i pełne eksporty pozostają lokalne. Powtórzenie wymaga nowych ścieżek
(`--output` w skrypcie 13 oraz `--adapter`, `--output` i `--report` w skrypcie 14).
Raporty z przebiegu w repozytorium obejmują [trening](reports/13_triage_train.json)
i [test](reports/14_triage_test.json).

Uruchomienie z gotowymi wynikami po instalacji `demo/requirements.txt` nie wymaga GPU.

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py --server.address 127.0.0.1 -- --triage
```

W kodzie Pythona można wczytać bazę i adapter raz, a następnie klasyfikować
kolejne karty bez etykiet referencyjnych. Poniższy przykład korzysta z lokalnej
karty testowej i wymaga środowiska GPU.

```python
import json
from socalert.config import PROCESSED_DIR
from socalert.triage_llm import ADAPTER, load_model, predict

model, tokenizer = load_model(ADAPTER)
with (PROCESSED_DIR / "alerts_test.jsonl").open(encoding="utf-8") as stream:
    record = json.loads(next(stream))
card = {key: record[key] for key in ("ids_pred", "ids_proba", "observations")}
labels, seconds = predict(model, tokenizer, [card])
print(labels[0])
```

### Trening i wybór drugiego adaptera

Po odtworzeniu pierwszego adaptera i jego testu uruchom poniższe polecenia
z głównego katalogu projektu. Skrypty 15, 16 i 14 wymagają lokalnych danych
i GPU. Skrypty 17 i 18 działają na CPU. Katalog `data/reproduced_reports` chroni
wersjonowane raporty przed nadpisaniem przy powtórce.

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/15_validate_baseline.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/16_optimize_triage.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/14_eval_triage.py --selection models/triage_search/selection.json --batch-size 32
.\.venv\Scripts\python.exe -X utf8 -I scripts/17_compare_triage.py --reports data/reproduced_reports
.\.venv\Scripts\python.exe -X utf8 -I scripts/18_pack_triage.py
```

- Skrypt 15 mierzy wynik pierwszego adaptera na wszystkich kartach walidacyjnych.
- Skrypt 16 wykorzystuje 4 180 kart OOF. Utrzymuje ten sam podział, kolejność,
  ziarno 42, pięć epok i osiem wystąpień każdego treningowego BENIGN na epokę.
  LoRA obejmuje projekcje Q i V w czterech ostatnich warstwach Llamy.
  Zamrożone pierwsze 12 warstw obliczamy raz i sprawdzamy zgodność z pełnym modelem.
- Dla pewności IDS od 0,9 dodatnie czasy, bajty, przepływności i średnie rozmiary
  pakietów trafiają do przedziałów o dolnej granicy `2^floor(log2(x))`.
  Pozostałe wartości zachowują zapis z karty. Identyczne prompty model ocenia
  raz, po czym skrypt przywraca osobny wynik dla każdego ID. Metryki liczą
  wszystkie alerty. Raport porównawczy zawiera także wyniki ograniczone do
  treści niewystępujących w próbce treningowej drugiego adaptera.
- Wynik BENIGN pochodzi z softmax trzech tokenów. Gdy osiąga próg, model
  wybiera BENIGN. Poniżej progu wybiera wyższy wynik z dwóch klas ataku.
  Próg to parametr decyzji, bez interpretacji jako wiarygodność biznesowa.
  Na pełnej walidacji maksymalizujemy F1 dla BENIGN. Przy remisie preferujemy
  mniej odrzuconych ataków, a dla ustalonej epoki wyższy próg. Między epokami
  i rangami rozstrzygają dalej niższa strata i mniejsza ranga.
- Skrypt 14 czyta zweryfikowany wybór z `selection.json`. Dodatkowo ocenia
  bazową Llamę i wybrany adapter bez progu na identycznych promptach.
  Pliki wynikowe mają nazwy `data/processed/llm_optimized_test.jsonl` i
  `data/processed/llm_optimized_test.json`. Pierwszy eksport pozostaje osobny.
- Skrypt 18 tworzy lokalny plik `models/lora_triage_selected.zip`. Po rozpakowaniu
  w katalogu projektu podaj `MODELS_DIR / "lora_triage_selected"` do `load_model`.
  Na tym komputerze można od razu użyć wyniku treningu bez rozpakowywania.

```python
import json
from socalert.config import MODELS_DIR, PROCESSED_DIR
from socalert.triage_llm import load_model, predict

folder = MODELS_DIR / "triage_search"
selection = json.loads((folder / "selection.json").read_text(encoding="utf-8"))
model, tokenizer = load_model(folder / f"r{selection['selected_rank']}")
with (PROCESSED_DIR / "alerts_test.jsonl").open(encoding="utf-8") as stream:
    record = json.loads(next(stream))
card = {key: record[key] for key in ("ids_pred", "ids_proba", "observations")}
labels, seconds = predict(model, tokenizer, [card])
print(labels[0])
```

Wyniki przebiegu zapisano w raportach [pełnej walidacji pierwszej wersji](reports/15_triage_baseline_val.json),
[wyboru rangi](reports/16_triage_selection.json) i [testu drugiej wersji](reports/17_triage_test.json).

### Neutralny pilotaż LoRA na pełnym checkpointcie

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/07_lora_smoke.py --output models/lora_smoke_run
```

Skrypt uruchamia cztery kroki optymalizatora na pełnej Llamie 1B FP16,
na neutralnych przykładach klasyfikacji owoców i warzyw. Kontroluje tokeny
graniczne Llama 3, maskowanie promptu, skończoność straty i gradientów,
aktualizację wyłącznie adaptera oraz zgodność logitów po ponownym wczytaniu
adaptera do świeżo załadowanego modelu bazowego. Zapisuje adapter,
tokenizer (sam format fast, bez kopiowania pliku GGUF) i `smoke_report.json`
w katalogu podanym przez `--output`.
Katalog nie może wcześniej istnieć. Jest to test techniczny, nie trening
na kartach SOC ani ocena jakości modelu.

Testy jednostkowe formatu tokenizacji nie wymagają GPU ani checkpointu:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_llm_format.py -q
```

### Adapter LoRA do notatek przeglądowych (eksperyment syntetyczny)

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/08_train_review_notes.py
```

Osobny, ograniczony eksperyment generowania notatek na potrzeby analityka.
Model przepisuje trzy jawne statusy administracyjne do czterowierszowego
formatu, kończącego się informacją o konieczności potwierdzenia przez
człowieka. Nie wykorzystuje ruchu sieciowego, etykiet ataków ani wyników
detektora i nie podejmuje decyzji o zamknięciu alertu.
Zbiór składa się z 48 syntetycznych, unikalnych kombinacji (36/6/6).
Najlepsza epoka wybierana jest na podstawie straty walidacyjnej, a końcowe
porównanie formatu odpowiedzi bazowej Llamy i adaptera odbywa się po
ponownym wczytaniu adaptera, na sześciu odłożonych kombinacjach.
Domyślny katalog wynikowy to `models/lora_review_notes/`; do powtórki
wybierz nowy katalog za pomocą `--output`. Nie jest to docelowy klasyfikator
alertów ani dowód skuteczności w rzeczywistym SOC.

### Ewaluacja notatek i demonstracja offline

Ponowne wczytanie modelu z adapterem oraz pomiar jakości i wydajności:

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/09_eval_review_notes.py --output reports/09_review_notes_benchmark_v2.json
.\.venv\Scripts\python.exe -X utf8 -I scripts/10_export_review_demo.py --report reports/09_review_notes_benchmark_v2.json --output-dir demo/review_notes_v2
```

Gotowy, samodzielny widok: [`demo/review_notes/index.html`](demo/review_notes/index.html).
Nie wymaga GPU ani serwera, działa również bez internetu. Format pliku
integracyjnego i instrukcję dla zespołu opisano w [demo/README.md](demo/README.md).
Raport porównawczy: [reports/09_review_notes_benchmark.json](reports/09_review_notes_benchmark.json).
Pomiar obejmuje osobno ścisły format, zgodność wartości i czas generowania
na sześciu syntetycznych przypadkach, nie klasyfikację incydentów.

### Kontrola danych IDS

Kompletność plików przekazywanych z etapu IDS można sprawdzić bez uruchamiania
modelu ani modyfikacji danych:

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/00_check_training_inputs.py
```

Skrypt kontroluje obecność modelu i podstawową strukturę lokalnych plików
`alerts_train.jsonl`, `alerts_val.jsonl` oraz `alerts_test.jsonl`. Nie zastępuje
kontroli podziału danych, etykiet ani testów gotowego treningu.

Przygotowanie danych i uruchomienie IDS na Windows:

```powershell
.\.venv\Scripts\python.exe -X utf8 -I scripts/00_download_data.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/01_prepare_data.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/02_split.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/03_train_rf.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/04_alert_cards.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/05_oof_alerts.py
.\.venv\Scripts\python.exe -X utf8 -I scripts/06_verify.py
```

### Dane i IDS (Linux / macOS)

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -I scripts/01_prepare_data.py   # liczebności, NaN, Inf, duplikaty
.venv/bin/python -I scripts/02_split.py          # czyszczenie, dedup, podział grupowy 60/20/20
.venv/bin/python -I scripts/03_train_rf.py       # Random Forest, metryki, predykcje
.venv/bin/python -I scripts/04_alert_cards.py    # alerty i karty alertów (val, test)
.venv/bin/python -I scripts/05_oof_alerts.py     # karty treningowe OOF
.venv/bin/python -I scripts/06_verify.py         # kontrola artefaktów i podziału
```

Raporty z ostatniego uruchomienia: `reports/`. Całość trwa kilka minut (12 rdzeni, 17 GB RAM).

## Demonstracja SOC zespołu

Właściwa aplikacja demonstracyjna przygotowana przez zespół znajduje się w `demo/app.py`. Instrukcja uruchomienia i kontrakt integracji: [demo/README.md](demo/README.md). Pomocniczy statyczny widok notatek jest odrębnym eksperymentem, a nie zamiennikiem aplikacji Streamlit.

W trybie syntetycznym aplikacja wyświetla także zapisane notatki administracyjne
z rzeczywistej inferencji adaptera (`demo/llm_review_notes.jsonl`). Eksport:
`scripts/11_generate_demo_notes.py`. Notatki nie są predykcjami klasy alertu
i nie zmieniają reguł priorytetu.

## Decyzje o danych

- Przepływy `±Inf` → `NaN`; braki uzupełniane medianą z treningu (wiersze zostają: 949 przepływów Hulk ma NaN/Inf, usunięcie wycięłoby ich wzorzec).
- Duplikaty (ten sam wektor cech i etykieta) usuwane globalnie przed podziałem: -25% Hulk, -25% FTP-Patator. Wiersze z tym samym wektorem i różnymi etykietami (260) usuwane.
- To wydanie CSV nie ma IP, portu źródłowego ani czasu, więc „bliskie przepływy” przybliża blok 2000 kolejnych wierszy jednego pliku dziennego (pliki są w kolejności przechwycenia). Cały blok trafia do jednej części. Przybliżenie: wiersze na granicy bloków mogą być podobne po obu stronach, a podział nie jest losowy po sesjach.
- Dobór cech (stałe → korelacja |r|>0.98 → top-30 wg ważności RF) i mediany liczone wyłącznie na treningu.
