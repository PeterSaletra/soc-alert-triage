# Llama 3.2 1B — pomiar adaptera notatek przeglądowych

**Zakres:** syntetyczne statusy administracyjne; eksperyment nie obejmuje
klasyfikacji ruchu, ataków ani decyzji o zamknięciu alertu.

## Metodyka

- Sprzęt: AMD Radeon RX 9070 XT, model bazowy GGUF F16, obliczenia FP16.
- Zapisany adapter LoRA z [eksperymentu 08](08_review_notes_report.json).
- Sześć odłożonych kombinacji wcześniej niewykorzystanych w uczeniu.
- Dla każdej wersji: sześć prób rozgrzewkowych, następnie trzy pomiary na
  przypadek przy batch size 1 i deterministycznym generowaniu. Razem 18
  pomiarów czasowych na wariant, ale tylko sześć niezależnych przykładów jakości.
- Czas obejmuje generowanie po przygotowaniu wejścia na GPU, z synchronizacją
  urządzenia na granicach pomiaru. Nie obejmuje wczytania modelu.
- Maksymalna długość generacji: 60 nowych tokenów.

## Wyniki

| Miara | Llama bazowa | Llama + LoRA |
|---|---:|---:|
| Pełna zgodność z formatem | 4/6 | 6/6 |
| Pełna zgodność wartości | 6/6 | 6/6 |
| Mediana generowania | 377,0 ms | 516,3 ms |
| P95 generowania (najbliższa ranga) | 430,8 ms | 562,4 ms |
| Tokeny generowane/s | 54,76 | 39,56 |
| Szczyt alokowanej pamięci GPU w czasie generacji | 2,385 GiB | 2,388 GiB |

## Interpretacja i ograniczenia

LoRA poprawiła ścisłe dopasowanie formatu. W dwóch przypadkach baza użyła
nagłówka `Source documentation` zamiast `Source`, lecz zachowała prawidłowe
wartości. Nie wykazano zatem wzrostu wierności faktów. W pomiarze adapter
zwiększył medianę czasu generacji o około 37%.

Wyniki pochodzą z małego zadania formatowania o zamkniętym słowniku. Nie są
podstawą wnioskowania o detekcji ataków, bezpieczeństwie operacyjnym, odporności
na halucynacje w rzeczywistych danych ani użyteczności priorytetów biznesowych.
Notatki wymagają potwierdzenia przez człowieka. Raport metryk nie zastępuje
ewaluacji docelowego klasyfikatora.

Źródło wyników: [09_review_notes_benchmark.json](09_review_notes_benchmark.json).
Prezentacja: [demo offline](../demo/review_notes/index.html).
