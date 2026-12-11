# Zadania

## Aktualna decyzja dotycząca LLM (11.12.2026)

- **Wariant podstawowy:** Llama 3.2 1B Instruct dostrojona metodą LoRA, z oryginalną głowicą generatywną (bez dodatkowej głowicy klasyfikacyjnej na tym etapie).
- **Opcjonalne rozszerzenie badawcze:** porównanie `Llama + głowica klasyfikacyjna (zamrożona baza)` z `Llama + LoRA` na identycznych danych i etykietach, jeśli pozwolą na to czas oraz wyniki.
- Random Forest pozostaje źródłem alertów i klasycznym punktem odniesienia. Porównanie wariantów Llamy nie jest warunkiem ukończenia pierwszej wersji.

## Podział pracy w zespole (3 osoby)

Każda osoba pracuje niezależnie na własnej gałęzi. Nie czekamy z budową demonstracji na zakończenie treningu Llamy. Osoba odpowiedzialna za LLM korzysta z RX 9070 XT i zajmuje się środowiskiem, modelem bazowym oraz LoRA.

### Osoba 2 — Random Forest i przygotowanie danych

Proponowana gałąź: `feature/ids-data`.

- [ ] Odtworzyć eksperyment bazowy Random Forest na aktualnym kodzie i zweryfikowanym podziale danych.
- [ ] Sprawdzić zgodność raportów, liczb rekordów i cech oraz brak przecieku informacji między zbiorami.
- [ ] Zrealizować przygotowanie danych treningowych dla LLM opisane w punkcie 3 (alerty out-of-fold), z zachowaniem oddzielenia walidacji i testu.
- [ ] Zapewnić spójny format kart alertów we wszystkich częściach danych; etykiety referencyjne pozostawić wyłącznie do treningu i ewaluacji.
- [ ] Udokumentować liczebności klas, ograniczenia zbioru oraz sposób odtworzenia wyników.
- [ ] Dodać testy poprawności przygotowania danych i aktualizować raporty eksperymentalne.

**Rezultat:** powtarzalny eksperyment bazowy, raporty i gotowe dane do przekazania osobie trenującej LLM. Do Git trafiają kod, dokumentacja i niewielkie raporty, a nie surowe dane ani wagi modeli.

### Osoba 3 — platforma demonstracyjna SOC

Proponowana gałąź: `feature/soc-demo`.

Zbudować prostą lokalną aplikację demonstracyjną, np. w Streamlit. Ma prezentować analizę zapisanych alertów, nie monitorować rzeczywistych sieci ani podejmować automatycznych działań.

- [ ] Przygotować szkielet aplikacji w `demo/` oraz instrukcję uruchomienia w `demo/README.md`.
- [ ] Stworzyć przykładowe, syntetyczne dane demonstracyjne i jawnie oznaczyć symulowane odpowiedzi LLM. Dzięki temu nie trzeba czekać na trening modelu.
- [ ] **Dashboard:** liczba alertów, rozkład kategorii, priorytety i podstawowe statystyki.
- [ ] **Lista alertów:** filtrowanie według kategorii, priorytetu i statusu; wybór alertu do wyświetlenia.
- [ ] **Szczegóły alertu:** karta obserwacji, przewidywanie IDS, przewidywanie LLM, priorytet oraz krótki opis do weryfikacji przez analityka.
- [ ] **Wyniki eksperymentu:** zestawienie metryk modeli i ograniczeń eksperymentu na podstawie dostarczonych raportów.
- [ ] Opracować prostą, jawną politykę priorytetyzacji demonstracyjnej. Nie przedstawiać jej jako zweryfikowanej oceny ryzyka biznesowego.
- [ ] Po otrzymaniu wyników eksperymentu podłączyć je do widoków zamiast symulowanych danych i przygotować przykłady demonstracyjne do prezentacji.

**Rezultat:** aplikacja uruchamiana lokalnie, działająca z przykładowymi danymi jeszcze przed ukończeniem modelu, z przygotowaną możliwością prezentacji końcowych wyników bez dostępu do GPU.

### Ustalenia wspólne i integracja

- Uzgodnić minimalny format eksportu na potrzeby demonstracji: identyfikator alertu, obserwacje, przewidywana klasa IDS i LLM, priorytet, opis oraz oznaczenie, czy wynik jest rzeczywisty czy symulowany.
- Platforma korzysta z zapisanych wyników, więc nie wymaga bezpośredniego uruchamiania treningu ani modelu LLM. Ocenę referencyjną pokazywać osobno, w widoku ewaluacji.
- Każdy moduł ma własne pliki, instrukcję uruchomienia oraz krótki test działania. Zmiany łączymy po przeglądzie na osobnych gałęziach; nie dodajemy dużych artefaktów do repozytorium.
- Po integracji wspólnie przygotować sprawozdanie, ocenę jakości modeli i opisów, pomiary wydajności oraz prezentację końcową.

## 1. Przygotować dane CIC-IDS2017 i uruchomić bazowy Random Forest dla trzech klas — GOTOWE

Kod: `scripts/01…04`, `src/socalert/`. Raporty: `reports/`. Jak uruchomić: [README.md](README.md).

**Odtworzenie lokalne (Windows, 11.12.2026):** zweryfikowano SHA-256 wszystkich 8 CSV i ponownie wygenerowano `cic3_raw.parquet` oraz `train/val/test.parquet`. Raporty 01 i 02 są zgodne z wcześniejszymi wynikami. Następny krok: ponownie uruchomić skrypty 03 i 04 po poprawce wykluczającej `fold` z cech IDS.

- [x] Pobrane CSV, trzy klasy: BENIGN 2 273 097 · DoS Hulk 231 073 · FTP-Patator 7 938 ([reports/01_data_report.md](reports/01_data_report.md)).
- [x] Braki / Inf / duplikaty zbadane i obsłużone (NaN w `Flow Bytes/s`, Inf w `Flow Bytes/s` i `Flow Packets/s`; po dedup Hulk 172 719, FTP-Patator 5 933, BENIGN 2 096 354).
- [x] Podział grupowy, stratyfikowany po klasach, 60/20/20; brak wspólnych grup i wektorów cech między częściami ([reports/02_split_report.md](reports/02_split_report.md)).
- [x] Dobór cech tylko na treningu (78 → 30).
- [x] Random Forest: macierz pomyłek, precision, recall ([reports/03_rf_report.md](reports/03_rf_report.md)).
- [x] Alerty i karty alertów dla val i test, w tym próbka kart z fałszywymi alarmami ([reports/04_alert_cards_sample.md](reports/04_alert_cards_sample.md)).

Wynik na teście (454 969 przepływów):

| klasa | precision | recall |
|---|---:|---:|
| DoS Hulk | 0.9995 | 0.9987 |
| FTP-Patator | 1.0000 | 0.9992 |

IDS wygenerował 35 670 alertów: 35 652 prawdziwe, **18 fałszywych alarmów** (BENIGN uznany za DoS Hulk), 45 ataków przeoczonych (nie stają się alertem). Walidacja: 36 131 alertów, 19 fałszywych.

### Co wynika dla etapu z Llamą

1. **Fałszywych alarmów jest mało** (18 test + 19 val). Odsetek odrzuconych FA z Llamy będzie miał szeroki przedział niepewności. Trzeba zebrać więcej: alerty z walidacji, out-of-fold na treningu (i tak potrzebne, patrz niżej), ewentualnie słabszy IDS.
2. **Jest prosta linia odniesienia do pobicia**: odrzucanie alertów, w których sam IDS jest niepewny. Na teście próg `confidence < 0.7` odrzuca 15/18 FA i traci 59 z 35 652 prawdziwych alertów (reszta progów w `reports/04_alert_cards_summary.json`). Llama ma sens, jeśli wypada lepiej niż to, albo coś dodaje (opis).
3. Wszystkie FA to przepływy na porcie 80 o niskiej pewności (0.51–0.92); 13 z 18 bez żadnych bajtów w obu kierunkach, 11 trwa poniżej 1 ms. Same karty ich nie odróżnią, jeśli karta nie zawiera cech, które IDS widział (w karcie jest 17 pól; RF używa 30).
4. Różnica między wariantami RF na walidacji (macro-F1 0.99765 / 0.99766 / 0.99768) to szum; wybór `rf_leaf5` jest arbitralny.
5. Usunięcie `Destination Port` pogarsza wynik tylko trochę (test macro-F1 0.9987 vs 0.9995), więc port nie jest jedynym skrótem.

## 2. Sprawdzić PyTorch + RX 9070 XT i uruchomić Llama 3.2 1B Instruct na karcie - W TRAKCIE

Środowisko Windows 11 z RX 9070 XT: Python 3.12.16, PyTorch 2.9.1+rocm7.2.1,
Transformers 4.57.6. Skrypt `scripts/00_check_environment.py --require-gpu`
zakończył się pomyślnie: GPU wykryte oraz krok treningowy głowicy FP32 z
zamrożoną, małą Llamą FP16 o losowych wagach. Nie testowano jeszcze pełnego
checkpointu 1B.

- [x] `torch.cuda.is_available()` / ROCm, wersja PyTorch, `torch.version.hip`.
- [x] Test offline: obliczenia na GPU i aktualizacja samej głowicy.
- [ ] Llama-3.2-1B-Instruct ładuje się na GPU, generuje krótki tekst, zapisany czas i zajęta pamięć.
- [ ] Dostęp do właściwych wag modelu (licencja Meta, bezpośrednio lub przez HF) potwierdzony.

## 3. IDS out-of-fold dla zbioru treningowego — DO ZROBIENIA

Do dostrajania Llamy wynik IDS na treningu musi pochodzić z modelu niewidzącego tych przepływów ([PROJECT_OVERVIEW.md](.github/PROJECT_OVERVIEW.md), punkt 5).

- [ ] Grupowy K-fold po kolumnie `group` na `train.parquet`, `IDSModel.fit` osobno w każdym foldzie (selekcja cech też).
- [ ] Alerty OOF i karty dla treningu, z tym samym `build_card`.
- [ ] Zdecydować o próbkowaniu BENIGN/Hulk do budżetu kilka–kilkadziesiąt tysięcy kart, z zachowaniem wszystkich fałszywych alarmów.

## 4. Llama + LoRA — DO ZROBIENIA (po 2 i 3)

- [ ] Przygotować etykietowane przykłady instrukcja–odpowiedź na podstawie kart alertów, z ustalonym formatem klasyfikacji.
- [ ] Zweryfikować środowisko PEFT i wykonać mały pilotaż treningu adaptera LoRA na GPU.
- [ ] Dostroić adapter LoRA, zachowując zamrożone wagi bazowe; konfigurację wybrać na walidacji.
- [ ] Zweryfikować zapis i ponowne wczytanie adaptera.
- [ ] Opcjonalnie: wytrenować samą głowicę klasyfikacyjną na zamrożonej bazie i porównać z LoRA.

## 5. Porównanie: ile FA Llama odrzuca, ile prawdziwych ataków przy tym przeocza — DO ZROBIENIA (po 4)

- [ ] Metryki na `alerts_test.jsonl`, razem z linią odniesienia „próg pewności IDS”.
- [ ] Wyniki osobno dla DoS Hulk i FTP-Patator.
