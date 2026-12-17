# Prezentacja projektu — scenariusz roboczy

Temat: **Triage alertów IDS z wykorzystaniem Llama 3.2 i LoRA**

Proponowany czas prezentacji wynosi 8–10 minut.

## 1. Problem i cel (45 s)

- Klasyczny IDS generuje alerty, które wymagają przeglądu analityka.
- Badamy wykorzystanie modelu językowego jako dodatkowego modułu.
- Zakres: eksperyment offline oraz demonstracja, bez automatycznych decyzji.

**Do powiedzenia:** celem jest ocena użyteczności LLM w odtwarzalnym badaniu,
nie zastąpienie analityka ani działającego IDS.

## 2. Architektura i podział pracy (60 s)

- Osoba 1: Llama, trening i test klasyfikatora LoRA, notatki oraz integracja.
- Osoba 2: dane CIC-IDS2017, Random Forest, alerty i OOF.
- Osoba 3: aplikacja Streamlit i warstwa demonstracyjna.

**Wizualizacja:** diagram z [sekcji 2 sprawozdania](12_project_summary.md#2-architektura).
Zaznaczyć, że zapisany adapter notatek i klasyfikator to odrębne zadania.

## 3. Dane i kontrola ich podziału (60 s)

| Etap | Liczba rekordów |
|---|---:|
| Wybrane rekordy CIC-IDS2017 | 2 512 108 |
| Po czyszczeniu i deduplikacji | 2 275 006 |
| Trening | 1 364 600 |
| Walidacja | 455 437 |
| Test | 454 969 |

**Do powiedzenia:** podział był grupowy przy wykorzystaniu dostępnych
metadanych; w zweryfikowanym podziale nie ma wspólnych grup ani identycznych
wektorów cech między zbiorami. OOF ogranicza przeciek z etapu IDS.

## 4. Klasyczny IDS — Random Forest (60 s)

| Miara | Walidacja | Test |
|---|---:|---:|
| Accuracy | 0,999822 | 0,999857 |
| Macro-F1 | 0,998483 | 0,999534 |

**Do powiedzenia:** są to wyniki dla konkretnego podziału historycznego
zbioru. Nie wolno ekstrapolować ich na każdą rzeczywistą sieć.

## 5. Trening Llamy z adapterem LoRA (60 s)

- Pierwszy adapter korzystał z 8 pól i 2 132 kart OOF.
- Drugi eksperyment objął 17 pól i 4 180 kart OOF. Obie próbki zawierały 55 FA.
- Porównaliśmy rangi 8, 16 i 32 oraz 21 progów na 36 126 kartach walidacyjnych.
- Wygrała ranga 16 z epoki 3, z progiem 0,55 i 425 984 trenowalnymi parametrami.
- Na walidacji F1 dla BENIGN wzrosło z 0,629 do 0,774.

**Do powiedzenia** — dobór próbki podniósł udział trudnych przypadków.
Do oceny końcowej użyliśmy wszystkich alertów ze zbioru testowego.

## 6. Test na wszystkich 35 654 alertach (60 s)

| Metoda | Odrzucone FA z 11 | Błędnie odrzucone ataki z 35 643 |
|---|---:|---:|
| Próg IDS 0,6 | 4 | 34 |
| Próg IDS 0,7 | 8 | 68 |
| Pierwsza LoRA, 8 pól | 5 | 11 |
| Druga LoRA, 17 pól | 1 | 0 |

Druga wersja wyeliminowała 11 błędnych odrzuceń, ale wykryła o cztery
fałszywe alarmy mniej. F1 dla BENIGN spadło z 0,370 do 0,167.

## 7. Osobny eksperyment notatek administracyjnych (60 s)

- 48 syntetycznych kombinacji: 36 / 6 / 6.
- Dwie epoki, 36 kroków optymalizatora.
- Zadanie: wiernie przedstawić wartości statusów i wymóg potwierdzenia.
- Wybrano epokę drugą na podstawie straty walidacyjnej.

Do tego eksperymentu użyto odrębnego adaptera. Jego wejściem były syntetyczne statusy.

### Wyniki formatowania notatek

| Miara | Llama | Llama + LoRA |
|---|---:|---:|
| Format | 4/6 | 6/6 |
| Wartości pól | 6/6 | 6/6 |
| Mediana czasu | 377 ms | 516 ms |

**Wniosek:** lepszy format, porównywalna poprawność wartości, koszt czasu
wyższy o około 37%. Sześć przykładów jakości to bardzo mała próba.

## 8. Demonstracja aplikacji (90 s)

Uruchomić [demo w trybie --optimized](../demo/README.md).

1. Na dashboardzie pokazać komplet 35 654 predykcji.
2. W „Alertach” wybrać `BENIGN` w filtrze „Predykcja Llamy”.
3. Pokazać wykryty FA (`test-Monday-WorkingHours:194346`). Wyczyścić filtr
   i pokazać nierozpoznany FA (`test-Monday-WorkingHours:46453`).
4. W „Wynikach eksperymentu” sprawdzić etykiety obu ID i porównać progi IDS.
   Zaznaczyć, że opis alertu jest szablonowy.

## 9. Ograniczenia (45 s)

- Historyczny i ograniczony zbiór danych.
- Grupowanie stanowi przybliżenie sesji.
- Mała próba syntetyczna w eksperymencie notatek.
- Wśród 35 654 alertów testowych było tylko 11 fałszywych alarmów.
- Pominiętych przez IDS 54 ataków Llama nie mogła ocenić.

**Do powiedzenia:** nie porównujemy macro-F1 IDS z adekwatnością formatu
notatek. To różne zadania, wymagające różnych miar.

## 10. Podsumowanie (30 s)

- Działający IDS, odtwarzalne przygotowanie danych i środowisko LoRA.
- Działający adapter notatek oraz integracja z aplikacją.
- Lepszy wynik walidacyjny drugiej wersji nie powtórzył się na teście.

**Zdanie końcowe** — propozycje odrzucenia wymagają kontroli człowieka,
ponieważ 11 fałszywych alarmów to za mało, aby potwierdzić skuteczność automatyzacji.
