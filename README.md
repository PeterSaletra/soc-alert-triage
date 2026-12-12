# soc-alert-triage

<<<<<<< HEAD
Triage alertów IDS: klasyczny Random Forest generuje alerty, a Llama 3.2 1B Instruct dostrojona metodą LoRA ocenia, które z nich są prawdziwe. Opcjonalny eksperyment to porównanie z Llamą z trenowaną głowicą klasyfikacyjną i zamrożoną bazą. Zakres i uzasadnienia: [.github/PROJECT_OVERVIEW.md](.github/PROJECT_OVERVIEW.md). Lista zadań: [TASKS.md](TASKS.md).
=======
Triage alertów IDS: klasyczny Random Forest generuje alerty, Llama 3.2 1B Instruct z nową głowicą klasyfikacyjną ocenia, które z nich są prawdziwe. Zakres i uzasadnienia: [.github/PROJECT_OVERVIEW.md](.github/PROJECT_OVERVIEW.md). Lista zadań: [TASKS.md](TASKS.md).
>>>>>>> main

## Dane

CIC-IDS2017, oryginalne CSV (MachineLearningCVE, 8 plików dziennych, 2 830 743 przepływy). Zostają trzy klasy: `BENIGN`, `DoS Hulk`, `FTP-Patator`.

<<<<<<< HEAD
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
```

### Dane i IDS (Linux / macOS)

=======
Oficjalny link UNB z bezpośrednim pobraniem już nie działa. Pliki pobrano z mirrora HF `c01dsnap/CIC-IDS2017`; liczebności wszystkich 15 etykiet zgadzają się z opublikowanymi (suma 2 830 743).

```bash
mkdir -p data/raw/cicids2017_ml && cd data/raw/cicids2017_ml
for f in Monday-WorkingHours Tuesday-WorkingHours Wednesday-workingHours \
         Thursday-WorkingHours-Morning-WebAttacks Thursday-WorkingHours-Afternoon-Infilteration \
         Friday-WorkingHours-Morning Friday-WorkingHours-Afternoon-PortScan Friday-WorkingHours-Afternoon-DDos; do
  curl -L --fail -O "https://huggingface.co/datasets/c01dsnap/CIC-IDS2017/resolve/main/$f.pcap_ISCX.csv"
done
```

`data/` i `models/` są w `.gitignore`.

## Uruchomienie

>>>>>>> main
```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -I scripts/01_prepare_data.py   # liczebności, NaN, Inf, duplikaty
.venv/bin/python -I scripts/02_split.py          # czyszczenie, dedup, podział grupowy 60/20/20
.venv/bin/python -I scripts/03_train_rf.py       # Random Forest, metryki, predykcje
.venv/bin/python -I scripts/04_alert_cards.py    # alerty i karty alertów (val, test)
```

Raporty z ostatniego uruchomienia: `reports/`. Całość trwa kilka minut (12 rdzeni, 17 GB RAM).

## Decyzje o danych

- Przepływy `±Inf` → `NaN`; braki uzupełniane medianą z treningu (wiersze zostają: 949 przepływów Hulk ma NaN/Inf, usunięcie wycięłoby ich wzorzec).
- Duplikaty (ten sam wektor cech i etykieta) usuwane globalnie przed podziałem: -25% Hulk, -25% FTP-Patator. Wiersze z tym samym wektorem i różnymi etykietami (260) usuwane.
- To wydanie CSV nie ma IP, portu źródłowego ani czasu, więc „bliskie przepływy” przybliża blok 2000 kolejnych wierszy jednego pliku dziennego (pliki są w kolejności przechwycenia). Cały blok trafia do jednej części. Przybliżenie: wiersze na granicy bloków mogą być podobne po obu stronach, a podział nie jest losowy po sesjach.
- Dobór cech (stałe → korelacja |r|>0.98 → top-30 wg ważności RF) i mediany liczone wyłącznie na treningu.
