# Triage alertów IDS z wykorzystaniem LLM — sprawozdanie robocze

**Stan realizacji: 16.12.2026**

## 1. Cel i zakres

Celem projektu jest wykorzystanie modelu językowego Llama 3.2 1B Instruct
w procesie analizy alertów IDS. Random Forest pełni funkcję źródła alertów,
a zaprojektowana platforma demonstracyjna służy do prezentacji ich wyników
i informacji przeznaczonych do weryfikacji przez analityka SOC. Metoda LoRA
umożliwia dostrojenie niewielkiej części parametrów modelu bez modyfikowania
oryginalnego checkpointu.

Wykonane etapy obejmują przygotowanie zbioru CIC-IDS2017, eksperyment
Random Forest, generowanie zapisanych kart alertów, weryfikację środowiska
LoRA na karcie AMD, eksperyment generowania ustrukturyzowanych notatek
administracyjnych oraz trening osobnego adaptera LoRA do klasyfikacji alertów.

## 2. Architektura

Random Forest klasyfikuje przepływy CIC-IDS2017. Tylko zgłoszone alerty
trafiają do Llamy z adapterem klasyfikacyjnym. Aplikacja Streamlit łączy
zapisane predykcje obu modeli po identyfikatorze i wyznacza priorytet
według jawnej reguły. Osobny adapter tworzy notatki dla trybu syntetycznego.

Moduły korzystają z lokalnych, zapisanych artefaktów. Aplikacja nie wymaga
dostępu do GPU i nie monitoruje rzeczywistej sieci. Notatki LLM są wyświetlane
oddzielnie od wyników klasyfikacji i wymagają potwierdzenia przez człowieka.

## 3. Dane i metodyka klasycznego IDS

Z publicznego zbioru CIC-IDS2017 wybrano trzy klasy. W wybranym podzbiorze
znalazło się 2 512 108 rekordów. Po usunięciu powtórzeń i rekordów o
sprzecznych etykietach pozostało 2 275 006 rekordów. Obsługa wartości
nieskończonych i braków oraz selekcja cech zostały uwzględnione w potoku
przetwarzania danych.

| Część zbioru | Liczba przepływów | Liczba kart alertów przekazanych do etapu LLM |
|---|---:|---:|
| Trening | 1 364 600 | 30 000 (podzbiór OOF) |
| Walidacja | 455 437 | 36 126 |
| Test | 454 969 | 35 654 |

Zastosowano grupowy podział z przybliżeniem grup przez bloki 2000 kolejnych
wierszy, ponieważ wykorzystywane wydanie CSV nie zawiera identyfikatorów
sesji. Kontrola wykazała zerowy wspólny zbiór identyfikatorów grup oraz
wektorów cech między częściami danych. Nie jest to dowód pełnej niezależności
sesji ani reprezentatywności dla współczesnych sieci.

Predykcje dla kart treningowych pochodzą z eksperymentu out-of-fold, dzięki
czemu nie są wynikami IDS dopasowanego do dokładnie tych samych rekordów.
Wśród 30 000 przygotowanych kart treningowych jest 55 fałszywych alarmów.
Wszystkie weszły do próbki treningowej adaptera. Walidacja i test pozostają oddzielne.

Źródła: [raport danych](01_data_report.json), [podział](02_split_report.json),
[karty](04_alert_cards_summary.json), [OOF](05_oof_report.json).

## 4. Wyniki Random Forest

| Zbiór | Accuracy | Macro-F1 |
|---|---:|---:|
| Walidacja | 0,999822 | 0,998483 |
| Test | 0,999857 | 0,999534 |

Model osiągnął wysokie wyniki w opisanym, ograniczonym eksperymencie
klasyfikacji przepływów. Liczby pochodzą z [raportu Random Forest](03_rf_report.json).
Nie stanowią gwarancji skuteczności w innych środowiskach ani wyników Llamy.

## 5. Środowisko oraz pilotaż LoRA

- Windows 11, Python 3.12, AMD Radeon RX 9070 XT (16 GB pamięci GPU).
- PyTorch 2.9.1 + ROCm 7.2.1, Transformers 4.57.6, PEFT 0.17.1.
- Llama 3.2 1B Instruct, lokalny checkpoint GGUF F16.

W neutralnym pilotażu na pełnym modelu wykonano cztery kroki optymalizatora.
Adapter z 851 968 trenowalnymi parametrami został zapisany i ponownie
wczytany na świeżo załadowanej bazie. Maksymalna różnica logitów dla
sprawdzanego promptu wyniosła 0,0, a szczytowa alokacja GPU 2,56 GiB.
Potwierdza to techniczną wykonalność dostrajania w lokalnym środowisku,
nie jakość klasyfikacji alertów.

Źródło: [raport pilotażu](07_lora_smoke_report.json).

### 5.1. Pierwszy adapter klasyfikacyjny

Trening obejmował 2 132 z 30 000 przygotowanych kart OOF. Użyto 1 530
przypadków DoS Hulk, 547 FTP-Patator i wszystkich 55 fałszywych alarmów.
Zachowano pomyłki i alerty o pewności IDS poniżej 0,9, pozostałe karty
wylosowano z limitem 512 na klasę. Na walidacji ten limit wynosił 256.
Próbka walidacyjna liczyła 840 alertów, w tym 19 fałszywych alarmów.
Taki dobór celowo zwiększa udział trudnych przypadków.

Model otrzymywał osiem obserwacji przepływu i wynik IDS. Oryginalna
głowica Llamy wyznaczała wyniki trzech tokenów odpowiedzi.
Funkcja straty to entropia krzyżowa ograniczona do tokenów A (BENIGN),
B (DoS Hulk) i C (FTP-Patator). Trenowano 851 968 parametrów LoRA
w projekcjach Q i V przy randze 8 i współczynniku alfa 16.

W pierwszej próbie z czterema wystąpieniami każdego BENIGN na epokę
model przez trzy epoki nie rozpoznał żadnego z 19 fałszywych alarmów
na walidacji. W drugim przebiegu zwiększono liczbę wystąpień do ośmiu,
dodano słowny przedział pewności IDS i zmieniono kolejność pól okna TCP.
Przeprowadzono sześć epok (474 kroki AdamW, partia 32, tempo uczenia 0,0001).
Zmiany wprowadzono łącznie, więc nie da się przypisać poprawy pojedynczej z nich.

| Epoka | Macro-F1 na próbce walidacyjnej | Poprawnie odrzucone FA z 19 | Błędnie odrzucone ataki z 821 |
|---|---:|---:|---:|
| 1 | 0,7643 | 5 | 8 |
| 2 | 0,7561 | 16 | 62 |
| 3 | 0,8142 | 9 | 11 |
| 4 | 0,8471 | 10 | 7 |
| **5** | **0,8723** | **11** | **5** |
| 6 | 0,8586 | 10 | 5 |

Zapisano epokę o najwyższym macro-F1. Maksymalna różnica wyników trzech
tokenów po ponownym wczytaniu na świeżej bazie wyniosła 0,0 na wszystkich
840 kartach walidacyjnych. Drugi przebieg wraz z wczytaniem i weryfikacją
trwał ok. 195 s. Szczyt alokacji podczas treningu wyniósł 6,72 GiB.

Źródło danych o treningu i walidacji to [raport 13](13_triage_train.json).

### 5.2. Pełny test pierwszego klasyfikatora

Po wyborze adaptera oceniono wszystkie 35 654 alerty. Etykieta BENIGN
oznacza w tym porównaniu propozycję odrzucenia alertu. Pierwsza kolumna
wyników pokazuje korzyść, druga jej koszt.

| Metoda | Rozpoznane fałszywe alarmy z 11 | Błędnie odrzucone alerty o ataku z 35 643 |
|---|---:|---:|
| Pewność IDS poniżej 0,6 | 4 | 34 |
| Pewność IDS poniżej 0,7 | 8 | 68 |
| Pewność IDS poniżej 0,8 | 10 | 146 |
| Pewność IDS poniżej 0,9 | 10 | 262 |
| **Llama + LoRA** | **5** | **11** |

Spośród 16 wskazań BENIGN tylko 5 było poprawnych (precision 31,25%,
recall 45,45%). Wszystkie 11 błędnie odrzuconych ataków należało do klasy
DoS Hulk. Llama poprawnie rozpoznała 34 346 z 34 357 alertów tej klasy
oraz wszystkie 1 286 alertów FTP-Patator. IDS pominął wcześniej 54 ataki,
które nie weszły do tego porównania.

| Klasa referencyjna | Predykcja BENIGN | Predykcja DoS Hulk | Predykcja FTP-Patator |
|---|---:|---:|---:|
| BENIGN | 5 | 6 | 0 |
| DoS Hulk | 11 | 34 346 | 0 |
| FTP-Patator | 0 | 0 | 1 286 |

Na tych samych alertach macro-F1 wyniosło 0,7900 dla adaptera i 0,6666
dla oryginalnych predykcji IDS. Ten podzbiór z definicji nie zawiera
predykcji IDS typu BENIGN, więc F1 tej klasy dla IDS wynosi 0.
Liczba błędnych klasyfikacji wzrosła z 11 do 17. Wyniki na alertach
mają inny mianownik niż wyniki na wszystkich przepływach w sekcji 4.

Przetworzenie partii po 64 karty zajęło łącznie 132,05 s bez ładowania
modelu i tokenizacji (ok. 270 alertów/s). Szczyt alokacji GPU wyniósł
2,73 GiB. Przepustowość partii nie określa opóźnienia pojedynczego żądania.

W [raporcie testowym](14_triage_test.json) zapisano metryki, macierze
pomyłek, wyniki według klasy IDS i sumy kontrolne eksportów.

### 5.3. Optymalizacja adaptera na pełnej walidacji

Drugi eksperyment objął 4 180 rekordów OOF, w tym 2 554 DoS Hulk, 1 571
FTP-Patator i te same 55 fałszywych alarmów. Każdy fałszywy alarm wystąpił
osiem razy na epokę. Wszystkie trzy konfiguracje widziały identyczne dane
w tej samej kolejności. Użyto 17 pól karty i wyniku IDS. Dla alertów z pewnością
IDS co najmniej 0,9 dodatnie czasy, liczby bajtów, przepływności i średnie rozmiary
pakietów pogrupowano w przedziały między kolejnymi potęgami dwóch.

LoRA zmieniała wyłącznie projekcje Q i V w ostatnich czterech warstwach.
Wyniki 12 zamrożonych warstw obliczono raz. Sprawdzono zgodność z pełnym
modelem na kontrolnej partii. Dla każdej rangi zastosowano alfa równe
dwukrotności rangi, pięć epok, partię 32 i optymalizator AdamW z tempem
uczenia 0,0002.

Wynik BENIGN jest udziałem tego tokenu w softmax trzech możliwych odpowiedzi.
Przetestowano 21 progów od 0,05 do 0,95 co 0,05 oraz 0,99 i 0,999. Po
osiągnięciu progu model wybiera BENIGN, a poniżej wybiera wyżej ocenioną
klasę ataku. Kryterium wyboru stanowiło F1 dla BENIGN na pełnych 36 126
alertach walidacyjnych, w tym 19 fałszywych alarmach. Dla porównania
ponownie oceniono pierwszy adapter na tym samym zbiorze.

| Wariant | Epoka | Próg | Poprawnie rozpoznane FA z 19 | Błędnie odrzucone ataki z 36 107 | F1 BENIGN |
|---|---:|---:|---:|---:|---:|
| Pierwszy, 8 pól | 5 | argmax | 11 | 5 | 0,6286 |
| 17 pól, r=8 | 4 | 0,80 | 10 | 0 | 0,6897 |
| **17 pól, r=16** | **3** | **0,55** | **12** | **0** | **0,7742** |
| 17 pól, r=32 | 2 | 0,50 | 11 | 1 | 0,7097 |

Wybrano r=16 z 425 984 trenowalnymi parametrami. Ze względu na dobór
progu, epoki i rangi na tych samych 19 fałszywych alarmach wyniki
walidacyjne mogą być optymistyczne. Między pierwszym i drugim
eksperymentem zmieniono jednocześnie format karty, próbkę treningową,
zakres dostrajanych warstw i regułę decyzji. Efektu tych zmian nie
można przypisać wyłącznie randze.

Źródłami są [ponowna walidacja pierwszego adaptera](15_triage_baseline_val.json)
i [wyniki wszystkich epok](16_triage_selection.json).

**Kontrola odtwarzalności.** W pierwszym przebiegu wyliczania zamrożonych
warstw walidacja zaczynała się po 21 kartach treningowych w partii 32.
Karty miały oddzielne maski i nie wymieniały informacji. Przesunięcie kart
między pozycjami partii w FP16 zmieniło surowe logity maksymalnie o 0,13086.
Odtworzono pierwotną stratę i porównano decyzję dla każdego rekordu.
Próg pozostał równy 0,55, a liczba zmienionych decyzji wyniosła 0 z 36 126.
Po rozpoczęciu walidacji od pełnej nowej partii i ponownym wczytaniu modelu
maksymalna różnica logitów wyniosła 0,0. Skrypt 16 stosuje teraz taki podział.

### 5.4. Wynik optymalizacji na 35 654 alertach testowych

| Model i reguła | Rozpoznane FA z 11 | Błędnie odrzucone ataki z 35 643 | F1 BENIGN | Macro-F1 |
|---|---:|---:|---:|---:|
| Pierwszy adapter, 8 pól | 5 | 11 | 0,3704 | 0,7900 |
| Llama bez adaptera, 17 pól | 11 | 35 643 | 0,0006 | 0,0002 |
| Drugi adapter, 17 pól, argmax | 1 | 0 | 0,1667 | 0,7222 |
| Drugi adapter, 17 pól, próg 0,55 | 1 | 0 | 0,1667 | 0,7222 |

Przy tej instrukcji i ograniczeniu odpowiedzi do trzech tokenów bazowa
Llama wskazała BENIGN dla wszystkich kart. Wynik dotyczy tego formatu
zadania. Drugi adapter rozpoznał wszystkie 34 357 alertów DoS Hulk i 1 286
FTP-Patator. Spośród 11 fałszywych alarmów jeden oznaczył jako BENIGN,
a pozostałe 10 jako DoS Hulk. Próg 0,55 dał te same liczby co argmax.
W stosunku do pierwszej wersji poprawiono 11 błędów i wprowadzono 4 nowe.
F1 dla BENIGN spadło mimo spadku łącznej liczby błędów z 17 do 10.

Grupowanie wartości dało 1 525 unikalnych wejść z 4 180 rekordów treningowych
i 1 941 z 35 654 testowych. Identyczną treść z treningiem miało 30 848 kart
walidacyjnych i 29 840 testowych. Wśród 5 814 kart testowych o treści
niewystępującej w drugim treningu pierwszy adapter rozpoznał 5 z 10 FA,
drugi 1 z 10. Błędnie odrzuciły odpowiednio 11 i 0 z 5 804 alertów o ataku.
Wspólne treści wynikają z reprezentacji kart, przy rozłącznych grupach danych.

Przetworzenie 1 941 różnych wejść z przywróceniem predykcji do wszystkich
rekordów zajęło ok. 12,88 s bez ładowania i kodowania. Szczyt alokacji GPU
wyniósł 2,66 GiB. Bezpośrednie porównanie czasu z pierwszym adapterem
obejmowałoby również wpływ łączenia powtarzających się wejść.

Pełne wyniki zawierają [raport testu](17_triage_test.json) oraz
[porównanie obu wersji](17_triage_comparison.json).

## 6. Eksperyment pomocniczy LLM — notatki administracyjne

Zdefiniowano zadanie generowania krótkiej notatki na podstawie jawnych,
syntetycznych statusów administracyjnych. Oczekiwany format wymaga zachowania
wartości pól oraz jawnej informacji o konieczności potwierdzenia przez
analityka. W eksperymencie nie wykorzystywano etykiet ataków, treści
przepływów ani wyników detektora.

Zbiór zawierał 48 unikalnych kombinacji (36 trening, 6 walidacja, 6 test).
Przeprowadzono dwie epoki, 36 kroków optymalizatora. Wybrano drugą epokę
na podstawie walidacji; strata zmniejszyła się z 0,158830 do 0,000139.
Na końcu porównano bazową Llamę z zapisanym adapterem na odłożonych
przykładach.

| Miara | Llama bazowa | Llama + LoRA |
|---|---:|---:|
| Ścisła zgodność formatu | 4/6 | 6/6 |
| Zgodność wartości pól | 6/6 | 6/6 |
| Mediana generowania | 377,0 ms | 516,3 ms |
| P95 generowania | 430,8 ms | 562,4 ms |
| Szczyt alokacji GPU przy generowaniu | 2,385 GiB | 2,388 GiB |

Trzy powtórzenia pomiaru na wariant i przykład dały 18 próbek czasowych na
wariant. Liczba niezależnych przykładów jakości pozostaje równa sześć.
Wyniki wykazują poprawę przestrzegania formatu, ale nie poprawę poprawności
wartości. Mediana generowania zwiększyła się o około 37%. Oba modele
odtworzyły poprawne wartości na wszystkich sześciu przykładach.

Źródła: [trening notatek](08_review_notes_report.json),
[niezależny benchmark](09_review_notes_benchmark.md).

## 7. Integracja z platformą demonstracyjną

W trybach `--triage` i `--optimized` aplikacja sprawdza sumy kontrolne pliku alertów
i pliku predykcji względem raportu testowego. Operator może przefiltrować
alerty według wyniku Llamy i sprawdzić etykietę referencyjną w osobnym
widoku ewaluacji. Opis szablonowy pokazuje obserwacje i wyniki obu modeli.
Klasyfikacja BENIGN oznacza propozycję odrzucenia. Żaden rekord nie znika
z aplikacji.

Zespół przygotował aplikację Streamlit z dashboardem, listą alertów,
szczegółami i widokiem raportów eksperymentalnych. W syntetycznym trybie
demonstracji predykcje klasyfikatora LLM pozostają symulowane. Do tych samych
sześciu przypadków podłączono osobno autentyczne wygenerowane notatki
administracyjne, zapisane w `demo/llm_review_notes.jsonl`.

Wszystkie sześć notatek przeszło walidację formatu, bez wykorzystania
szablonu zastępczego. Przykłady odpowiadają trzem różnym kombinacjom
statusów; nie są sześcioma różnymi testami klasyfikacji. Aplikacja weryfikuje
zgodność pliku z syntetycznymi przypadkami i jednoznacznie oznacza pochodzenie
notatek. Nie zmienia klasy, priorytetu ani statusu alertu.

Źródło: [raport integracji](11_demo_notes_report.json),
[instrukcja demonstracji](../demo/README.md).

## 8. Testy i odtwarzalność

Główny zestaw testów obejmuje 64 zaliczone przypadki (dwa wcześniejsze ostrzeżenia
scikit-learn). Przeszło też pięć testów Streamlit AppTest, w tym wczytanie
kompletu predykcji i filtrowanie wyników BENIGN. Osobno sprawdzono 35 654
unikalne identyfikatory, macierz pomyłek i zgodność progów z raportem IDS. Wagi modelu i duże zbiory nie są
przechowywane w Git; wymagane artefakty lokalne i sposób uruchomienia zostały
udokumentowane w [README](../README.md).

## 9. Ograniczenia i dalsza praca

- Dane CIC-IDS2017 są historyczne, zakres obejmuje trzy klasy, a grupowanie
  jest przybliżeniem ograniczonym przez dostępne metadane.
- Eksperyment generowania notatek wykorzystuje mały zamknięty słownik
  syntetycznych statusów. Nie bada odporności na halucynacje na zróżnicowanych
  rzeczywistych danych i nie jest porównaniem klasyfikatorów.
- Skrócenie karty do ośmiu obserwacji i wyniku IDS sprawia, że różne
  przepływy mogą mieć identyczny prompt. Wśród 2 132 kart treningowych
  było 2 029 różnych promptów. Identyczną treść z treningiem miało 59 kart
  walidacyjnych i 329 testowych (311 FTP-Patator i 18 DoS Hulk).
  Żaden testowy fałszywy alarm nie miał identycznego promptu w treningu.
- Test zawiera tylko 11 fałszywych alarmów. Wszystkie dotyczą klasy IDS
  DoS Hulk, co ogranicza możliwość uogólnienia wyniku.
- Nie należy porównywać macro-F1 osiągniętego przez Random Forest z dokładnością
  formatu notatek, ponieważ mierzą inne zadania.
- Model ma wspierać pracę analityka. Żaden wynik generowany przez LLM nie
  stanowi samodzielnego potwierdzenia incydentu ani decyzji operacyjnej.

## 10. Wnioski

Drugi adapter uzyskał lepsze F1 dla BENIGN na walidacji, ale gorsze
na teście. Jego jedyna propozycja odrzucenia była trafna. Na podstawie
jednego przypadku nie można uznać tej reguły za bezpieczną w użyciu
automatycznym. Pozostawiono oba warianty do porównania przez analityka.

W porównaniu z progiem IDS 0,6 pierwszy adapter wykrył o jeden fałszywy alarm
więcej i błędnie odrzucił o 23 prawdziwe alerty mniej. Próg 0,7 wykrył
o trzy fałszywe alarmy więcej niż adapter, kosztem dodatkowych 57 błędnie
odrzuconych prawdziwych alertów. Wyniki uzasadniają pozostawienie decyzji
analitykowi. Spośród 16 propozycji odrzucenia aż 11 dotyczyło ataków.

Osobny adapter notatek poprawił zgodność formatu w małej próbie syntetycznej.
Poprawność wartości pozostała taka sama, a czas generowania wzrósł.
