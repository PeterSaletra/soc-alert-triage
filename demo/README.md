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
