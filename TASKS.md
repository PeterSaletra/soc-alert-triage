# Zadania

## Aktualna decyzja dotycząca LLM (11.12.2026)

- **Wariant podstawowy:** Llama 3.2 1B Instruct dostrojona metodą LoRA, z oryginalną głowicą generatywną (bez dodatkowej głowicy klasyfikacyjnej na tym etapie).
- **Opcjonalne rozszerzenie badawcze:** porównanie `Llama + głowica klasyfikacyjna (zamrożona baza)` z `Llama + LoRA` na identycznych danych i etykietach, jeśli pozwolą na to czas oraz wyniki.
- Random Forest pozostaje źródłem alertów i klasycznym punktem odniesienia. Porównanie wariantów Llamy nie jest warunkiem ukończenia pierwszej wersji.

## Podział pracy w zespole (3 osoby)

Każda osoba pracuje niezależnie na własnej gałęzi. Nie czekamy z budową demonstracji na zakończenie treningu Llamy. Osoba odpowiedzialna za LLM korzysta z RX 9070 XT i zajmuje się środowiskiem, modelem bazowym oraz LoRA.

### Osoba 2 — Random Forest i przygotowanie danych

Gałąź: `feature/ids-data`. **Status: ukończone przez zespół; kod i artefakty scalone.**

- [x] Odtworzyć eksperyment bazowy Random Forest na aktualnym kodzie i zweryfikowanym podziale danych.
- [x] Sprawdzić zgodność raportów, liczb rekordów i cech oraz brak przecieku informacji między zbiorami.
- [x] Zrealizować przygotowanie danych treningowych dla LLM opisane w punkcie 3 (alerty out-of-fold), z zachowaniem oddzielenia walidacji i testu.
- [x] Zapewnić spójny format kart alertów we wszystkich częściach danych; etykiety referencyjne pozostawić wyłącznie do treningu i ewaluacji.
- [x] Udokumentować liczebności klas, ograniczenia zbioru oraz sposób odtworzenia wyników.
- [x] Dodać testy poprawności przygotowania danych i aktualizować raporty eksperymentalne.

**Rezultat:** powtarzalny eksperyment bazowy, raporty i gotowe dane do przekazania osobie trenującej LLM. Do Git trafiają kod, dokumentacja i niewielkie raporty, a nie surowe dane ani wagi modeli.

### Osoba 3 — platforma demonstracyjna SOC

Gałąź: `feature/soc-demo`. **Status: aplikacja obsługuje wyniki docelowego adaptera w trybie `--triage`.**

Zbudować prostą lokalną aplikację demonstracyjną, np. w Streamlit. Ma prezentować analizę zapisanych alertów, nie monitorować rzeczywistych sieci ani podejmować automatycznych działań.

- [x] Przygotować szkielet aplikacji w `demo/` oraz instrukcję uruchomienia w `demo/README.md`.
- [x] Stworzyć przykładowe, syntetyczne dane demonstracyjne i jawnie oznaczyć symulowane odpowiedzi LLM. Dzięki temu nie trzeba czekać na trening modelu.
- [x] **Dashboard:** liczba alertów, rozkład kategorii, priorytety i podstawowe statystyki.
- [x] **Lista alertów:** filtrowanie według kategorii, priorytetu i statusu; wybór alertu do wyświetlenia.
- [x] **Szczegóły alertu:** karta obserwacji, przewidywanie IDS, przewidywanie LLM, priorytet oraz krótki opis do weryfikacji przez analityka.
- [x] **Wyniki eksperymentu:** zestawienie metryk modeli i ograniczeń eksperymentu na podstawie dostarczonych raportów.
- [x] Opracować prostą, jawną politykę priorytetyzacji demonstracyjnej. Nie przedstawiać jej jako zweryfikowanej oceny ryzyka biznesowego.
- [x] Po otrzymaniu wyników eksperymentu podłączyć je do widoków zamiast symulowanych danych i przygotować przykłady demonstracyjne do prezentacji.

**Rezultat:** aplikacja uruchamiana lokalnie, działająca z przykładowymi danymi jeszcze przed ukończeniem modelu, z przygotowaną możliwością prezentacji końcowych wyników bez dostępu do GPU.

### Ustalenia wspólne i integracja

- Uzgodnić minimalny format eksportu na potrzeby demonstracji: identyfikator alertu, obserwacje, przewidywana klasa IDS i LLM, priorytet, opis oraz oznaczenie, czy wynik jest rzeczywisty czy symulowany.
- Platforma korzysta z zapisanych wyników, więc nie wymaga bezpośredniego uruchamiania treningu ani modelu LLM. Ocenę referencyjną pokazywać osobno, w widoku ewaluacji.
- Każdy moduł ma własne pliki, instrukcję uruchomienia oraz krótki test działania. Zmiany łączymy po przeglądzie na osobnych gałęziach; nie dodajemy dużych artefaktów do repozytorium.
- Po integracji wspólnie przygotować sprawozdanie, ocenę jakości modeli i opisów, pomiary wydajności oraz prezentację końcową.

## 1. Przygotować dane CIC-IDS2017 i uruchomić bazowy Random Forest dla trzech klas — GOTOWE

Kod: `scripts/01…04`, `src/socalert/`. Raporty: `reports/`. Jak uruchomić: [README.md](README.md).

**Odtworzenie lokalne (Windows, 11.12.2026):** zweryfikowano SHA-256 wszystkich 8 CSV i ponownie wygenerowano `cic3_raw.parquet` oraz `train/val/test.parquet`. Raporty 01 i 02 są zgodne z wcześniejszymi wynikami. Poniższe wyniki uwzględniają ponowny przebieg po wykluczeniu `fold` z cech IDS.

- [x] Pobrane CSV, trzy klasy: BENIGN 2 273 097 · DoS Hulk 231 073 · FTP-Patator 7 938 ([reports/01_data_report.md](reports/01_data_report.md)).
- [x] Braki / Inf / duplikaty zbadane i obsłużone (NaN w `Flow Bytes/s`, Inf w `Flow Bytes/s` i `Flow Packets/s`; po dedup Hulk 172 719, FTP-Patator 5 933, BENIGN 2 096 354).
- [x] Podział grupowy, stratyfikowany po klasach, 60/20/20; brak wspólnych grup i wektorów cech między częściami ([reports/02_split_report.md](reports/02_split_report.md)).
- [x] Dobór cech tylko na treningu (78 → 30).
- [x] Random Forest: macierz pomyłek, precision, recall ([reports/03_rf_report.md](reports/03_rf_report.md)).
- [x] Alerty i karty alertów dla val i test, w tym próbka kart z fałszywymi alarmami ([reports/04_alert_cards_sample.md](reports/04_alert_cards_sample.md)).

Wynik na teście (454 969 przepływów):

| klasa | precision | recall |
|---|---:|---:|
| DoS Hulk | 0.9997 | 0.9985 |
| FTP-Patator | 1.0000 | 0.9992 |

W aktualnym podziale IDS wygenerował 35 654 alerty. Wśród nich było 35 643 prawdziwych alertów i **11 fałszywych alarmów**. IDS pominął 54 ataki, których Llama nie mogła ocenić. Na walidacji było 36 126 alertów, w tym 19 fałszywych.

### Co wynika dla etapu z Llamą

1. Każdy z 11 fałszywych alarmów zmienia oszacowanie odsetka odrzuconych FA o ok. 9,1 punktu procentowego.
2. Próg `confidence < 0.7` odrzuca 8 z 11 FA i traci 68 z 35 643 prawdziwych alertów. Pozostałe progi zestawiono w [raporcie kart](reports/04_alert_cards_summary.json).
3. Wszystkie testowe FA to alerty IDS klasy DoS Hulk. W tej próbie nie można oszacować odsetka odrzuconych FA dla FTP-Patator.
4. Usunięcie `Destination Port` pogarsza wynik tylko trochę (test macro-F1 0.9987 vs 0.9995), więc port nie jest jedynym skrótem.

## 2. Sprawdzić PyTorch + RX 9070 XT i uruchomić Llama 3.2 1B Instruct na karcie - GOTOWE

Środowisko Windows 11 z RX 9070 XT: Python 3.12.16, PyTorch 2.9.1+rocm7.2.1,
Transformers 4.57.6. Skrypt `scripts/00_check_environment.py --require-gpu`
zakończył się pomyślnie: GPU wykryte oraz krok treningowy głowicy FP32 z
zamrożoną, małą Llamą FP16 o losowych wagach. Pełny checkpoint GGUF F16
również wczytano offline na RX 9070 XT: inferencja działa, wczytanie modelu
w teście trwało 23,86 s, a wagi zajmowały około 2,3 GiB pamięci GPU.

- [x] `torch.cuda.is_available()` / ROCm, wersja PyTorch, `torch.version.hip`.
- [x] Test offline: obliczenia na GPU i aktualizacja samej głowicy.
- [x] Llama-3.2-1B-Instruct ładuje się na GPU, generuje krótki tekst, zapisany czas i zajęta pamięć.
- [x] Wagi GGUF F16 pobrane do `llm/` i zweryfikowane przez SHA-256.

## 3. IDS out-of-fold dla zbioru treningowego — GOTOWE

**Integracja (12.12.2026):** kod osoby 2 z `feature/ids-data` został scalony z `llm-triage` (merge `4b1baad`). Artefakty są dostępne lokalnie. Kontrola struktury: 30 000 rekordów treningowych, 36 126 walidacyjnych i 35 654 testowych, bez niepoprawnych rekordów lub powtórzonych identyfikatorów. Pełny zestaw testów po otrzymaniu danych: 32 zaliczone (dwa ostrzeżenia scikit-learn dotyczące przyszłej wersji API).

Do dostrajania Llamy wynik IDS na treningu musi pochodzić z modelu niewidzącego tych przepływów ([PROJECT_OVERVIEW.md](.github/PROJECT_OVERVIEW.md), punkt 5).

- [x] Grupowy K-fold po kolumnie `group` na `train.parquet`, `IDSModel.fit` osobno w każdym foldzie (selekcja cech też).
- [x] Alerty OOF i karty dla treningu, z tym samym `build_card`.
- [x] Ustalone próbkowanie zbioru treningowego (30 000 kart), zweryfikowane przez testy artefaktów.

## 4. Llama + LoRA — GOTOWE

**16.12.2026** • Klasyfikator zapisano w `models/lora_triage/`. Trening
objął 2 132 karty OOF, w tym 55 fałszywych alarmów. Z sześciu epok wybrano
piątą na podstawie macro-F1 na 840 kartach walidacyjnych. Ponowne wczytanie
na świeżej bazie dało identyczne logity trzech klas dla wszystkich 840 kart.
[Raport treningu](reports/13_triage_train.json) · [instrukcja](README.md).

### Wcześniejsze testy środowiska

Stan testu zgodności: PEFT 0.18.0 nie działa z ograniczoną obsługą `torch.distributed` w tej wersji ROCm pod Windows. PEFT 0.17.1 z `gguf==0.19.0` poprawnie dołącza adapter do pełnego modelu. Wcześniejszy pilotaż zatrzymał się na kontroli tokenizacji promptu i odpowiedzi, przed krokiem optymalizatora.

Dodatkowa diagnostyka: neutralny test na małym modelu o losowych wagach zakończył się pomyślnie. Wcześniejsza kontrola prefiksu identyfikatorów tokenów GGUF nie przeszła (0/3), ponieważ pełny tekst tokenizowany razem nie gwarantuje identycznego prefiksu. Nowy moduł `src/socalert/llm_format.py` buduje segmenty oddzielnie, z jawnymi tokenami granicznymi Llama 3, i maskuje prompt oraz padding w funkcji straty.

**Aktualizacja 12.12.2026:** neutralny pilotaż na pełnym checkpointcie 1B FP16 (`scripts/07_lora_smoke.py`) zakończony pomyślnie. Poprawne maski i odczyt odpowiedzi 4/4; 851 968 trenowalnych parametrów, cztery kroki optymalizatora, skończone gradienty, 64 zmienione tensory LoRA. Szczytowe użycie pamięci GPU 2,56 GiB, czas kroków 4,25 s. Ponowne wczytanie adaptera na świeżo załadowanym modelu bazowym oraz tokenizera z dysku dało identyczne logity dla jednego neutralnego promptu (maks. różnica 0,0). Raport: [reports/07_lora_smoke_report.json](reports/07_lora_smoke_report.json). To potwierdzenie działania środowiska, nie trening na kartach SOC ani ewaluacja jakości modelu.

Skrypt `scripts/00_check_training_inputs.py` potwierdza obecność modelu i wszystkich trzech plików kart alertów. Kontrola ta sprawdza wyłącznie strukturę i kompletność plików.

Po dodaniu pięciu testów formatu tokenizacji pełen zestaw testów: **37 zaliczonych**, dwa dotychczasowe ostrzeżenia scikit-learn. Zapis tokenizera wyłącznie w formacie fast zapobiega kopiowaniu całego GGUF do katalogu adaptera; potwierdzono odczyt zapisanego tokenizera bez tego zbędnego pliku.

- [x] Przygotować etykietowane przykłady instrukcja–odpowiedź na podstawie kart alertów, z ustalonym formatem klasyfikacji.
- [x] Zweryfikować wczytanie modelu oraz możliwość dołączenia adaptera w PEFT 0.17.1.
- [x] Niezależny test działania LoRA na GPU oraz zapisu/odczytu na małym modelu losowym.
- [x] Zweryfikować poprawność tokenizacji i zakończenie neutralnego pilotażu treningu na pełnej Llamie 1B.
- [x] Zweryfikować zapis i ponowne wczytanie neutralnego adaptera oraz tokenizera na świeżo załadowanej bazie.
- [x] Dostroić adapter LoRA, zachowując zamrożone wagi bazowe; konfigurację wybrać na walidacji.
- [x] Zweryfikować zapis i ponowne wczytanie docelowego adaptera.
- [ ] Opcjonalnie: wytrenować samą głowicę klasyfikacyjną na zamrożonej bazie i porównać z LoRA.

### Eksperyment pomocniczy — generowanie notatek dla analityka (GOTOWE)

Na syntetycznych statusach administracyjnych uruchomiono niezależny trening
adaptera LoRA do wiernego zapisu notatki przeglądowej (`scripts/08_train_review_notes.py`).
Zestaw: 36/6/6 rozłącznych kombinacji, dwie epoki, 36 kroków optymalizatora.
Strata walidacyjna: 0,15883 (baza) → 0,000139 (epoka 2). Po ponownym
wczytaniu adaptera dokładna zgodność formatu na sześciu odłożonych
przykładach wyniosła 6/6 wobec 4/6 dla bazy. Szczyt pamięci GPU: 3,12 GiB.
Adapter: `models/lora_review_notes/`; [raport](reports/08_review_notes_report.json).
To mały eksperyment formatowania notatek, nie klasyfikacja ataków, ocena
ryzyka ani decyzja o odrzuceniu alertu. Nie zalicza docelowych zadań klasyfikacji.

- [x] Niezależny pomiar notatek na zapisanym adapterze: format 4/6 → 6/6,
  wierność wartości 6/6 → 6/6, mediana generowania 377 → 516 ms (18 pomiarów
  na wariant, 6 unikalnych syntetycznych przypadków). Różnica formatu nie
  oznacza poprawy klasyfikacji ani dokładności wartości.
- [x] Eksport wyników notatek i statyczny widok porównawczy offline:
  `demo/review_notes/index.html`, kontrakt w `demo/README.md`.
- [x] Podłączenie rzeczywiście wygenerowanych notatek administracyjnych do
  syntetycznych alertów w aplikacji Streamlit zespołu. `scripts/11_generate_demo_notes.py`
  wygenerował 6/6 zaakceptowanych notatek (3 różne kombinacje statusów), bez
  szablonów zastępczych. Raport: [11_demo_notes_report.json](reports/11_demo_notes_report.json).
  Notatki pozostają niezależne od klasyfikacji alertów i reguł priorytetu.
  Weryfikacja integracji notatek: test Streamlit AppTest zaliczony; główny
  zestaw testów projektu 49/49 (dwa wcześniejsze ostrzeżenia scikit-learn).

## 5. Porównanie: ile FA Llama odrzuca, ile prawdziwych ataków przy tym przeocza — GOTOWE

- [x] Metryki na `alerts_test.jsonl`, razem z linią odniesienia „próg pewności IDS”.
- [x] Wyniki osobno dla DoS Hulk i FTP-Patator.

[Pełny test](reports/14_triage_test.json) obejmuje 35 654 alerty. Adapter
zaproponował odrzucenie 5 z 11 fałszywych alarmów i 11 z 35 643 prawdziwych
alertów.

### Optymalizacja LoRA • 16.12.2026

- [x] Zachować pierwszy adapter i zmierzyć go na pełnej walidacji.
- [x] Porównać rangi 8, 16 i 32 na 4 180 kartach OOF z 17 polami.
- [x] Wybrać rangę 16, epokę 3 i próg 0,55 na walidacji, zweryfikować ponowne wczytanie.
- [x] Porównać obie wersje, bazową Llamę i wariant bez progu na pełnym teście.
- [x] Udostępnić tryb `--optimized` oraz lokalny pakiet `models/lora_triage_selected.zip`.

Drugi adapter rozpoznał 1 z 11 FA i błędnie odrzucił 0 z 35 643 alertów
o ataku. F1 dla BENIGN na teście spadło z 0,370 do 0,167, dlatego zachowano
obie wersje. [Raport porównawczy](reports/17_triage_comparison.json).
Zaliczono 64 testy pytest i 5 testów aplikacji.

### Scalenie obu adapterów

- [x] Połączyć pierwszy adapter r=8 i drugi r=16 osobno z oryginalnym GGUF.
- [x] Zapisać dwa samodzielne pliki F16 w `models/merged/`.
- [x] Zweryfikować ponowne wczytanie bez adaptera oraz decyzje na 840 kartach walidacyjnych.
- [x] Zachować reguły klasyfikacji w towarzyszących plikach JSON.

Oba modele zachowały wszystkie decyzje na próbce walidacyjnej. Maksymalne
różnice logitów względem oddzielnych adapterów wyniosły 0,0625 oraz 0,0546875
po zaokrągleniu scalonych wag do F16. Ponowne wczytanie GGUF dało identyczne
logity ze scalonym modelem przed zapisem. Oryginalny plik bazowy pozostał
niezmieniony. [Raport](reports/19_merge_report.json). Zaliczono 67 testów pytest.

## 6. Dokumentacja końcowa — W TRAKCIE

- [x] Robocze sprawozdanie na podstawie faktycznych raportów, z rozdzieleniem
  wyników IDS, technicznego pilotażu LoRA i eksperymentu notatek:
  [reports/12_project_summary.md](reports/12_project_summary.md).
- [x] Roboczy scenariusz prezentacji (10 slajdów, ok. 8–10 min):
  [reports/12_presentation_outline.md](reports/12_presentation_outline.md).
- [x] Uzupełnić sprawozdanie i scenariusz prezentacji o wyniki klasyfikacji.
