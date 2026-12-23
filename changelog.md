# Changelog poszukiwania tematu

Dziennik prób znalezienia nowej metody. Najnowsze wpisy na dole. Każdy wpis: co sprawdzono, na czym, wynik, wniosek.
Skrypty analiz (jednorazowe, Python, tylko biblioteka standardowa): `scratch/explore/`. Dane generowane na GPU: `output/explore/`.

## 2026-12-21 (sesja 1)

### Odrzucone pomysły z zewnątrz (sprawdzone na istniejących danych, bez GPU)

| pomysł | wynik | dlaczego |
|---|---|---|
| 1. Scout-Think & Tail-Handoff | odrzucony | zwiadowca Q4_K_M/Q3_K_M z myśleniem nie jest szybszy (250/275 s vs 294 s, MMLU-Pro, te same 100 pytań); Q8_0 bez myślenia przepisuje ogon śladu, nie poprawia go (naprawia 0/4, 2/22, 1/49 błędów; psuje 1, 6, 4); „86,4% vs 84,5%" to różne podzbiory (na tym samym: 86,4 vs 88,5) |
| 2. Structural-Analogy Cache | odrzucony | na GSM-Symbolic bez myślenia 90,0% / 248 tok. vs z myśleniem 92,1% / 2092: brak miejsca na zysk; 136,5 tok/s to 1 slot i przepisywanie odpowiedzi parafrazy, przy zmienionych liczbach n-gram przewiduje 8,3% tokenów |
| 3. Pin-and-Focus | słaby | zyski F1 z kompresji promptu przy n=50 nieistotne (2Wiki +0,08, 95% CI [-0,02; +0,19]; HotpotQA -0,04); LongBench ma 1 pytanie na dokument |

### Własne szybkie testy offline (votedata, 5400 + 4794 przebiegów)

| hipoteza | wynik | liczby |
|---|---|---|
| watchdog pętli: powtórzenia n-gramów / kompresowalność śladu przewidują obcięcie | PADŁA | AUC 0,39-0,61 w punktach 1000-4000 tokenów |
| „2 próby bez myślenia; zgodne -> serwuj, inaczej myśl" | słabe | 1,6-2,6x mniej tokenów, ale -1 do -4 pkt na odłożonych problemach |
| długość odpowiedzi bez myślenia przewiduje długi przebieg z myśleniem | sygnał jest | AUC 0,79 (GSM-Sym), 0,92 (MMLU-Pro); korelacja log-długości 0,60 / 0,68 |
| myślenie pomaga rzadko | potwierdzone | wyraźnie pomaga w 2,8% / 9,0% wariantów, wyraźnie szkodzi w 1,5% / 5,8% |

### WAŻNE: błąd w interpretacji danych etapu B

`cmd/research/votedata` ma domyślne `-max-tokens 8192`, a baseline 16384. Wszystkie „obcięte" przebiegi w `output/votedata`
kończą się na 8192 tokenach (64 + 227 przebiegów). W baseline z limitem 16k przebiegi dłuższe niż 8k, które się skończyły,
mają trafność 18/22 (MATH-500) i 8/13 (MMLU-Pro). Czyli „obcięty = prawie zawsze źle" (Q10, pamięć kosztu, retry
70,5 -> 73,1) jest w dużej części skutkiem niskiego limitu, a nie „ucieczki" modelu. Do sprawdzenia na GPU: dokończyć
obcięte przebiegi do 16k.

### Plan sesji

1. Agenci kopią równolegle w istniejących danych (4 tory): anatomia śladu, struktura wariancji i darmowe sygnały,
   konfiguracje krzyżowo (kwantyzacja x budżet x podpowiedzi), długi kontekst i strumienie cache.
2. GPU (tmux `explore`): dane, których nie mamy: trajektoria odpowiedzi (wymuszona odpowiedź w punktach 250..8000 tokenów
   myślenia), dokończenie obciętych przebiegów do 16k, krzywa przepustowości vs liczba slotów.
3. Dla kandydatów, którzy przeżyją: przegląd literatury, potem kill-test.

### Kolejka GPU (tmux `explore`, skrypt `logs/explore.sh`, log `logs/explore.log`, wznawialna)

Nowe narzędzie: `cmd/research/trajectory` (surowy endpoint `/completion`, blok myślenia piszemy sami). Obraz dockera
llama.cpp był skasowany, przebudowany (`make image`). Do `cmd/bench/promptcompress` dodana flaga `-only`.

| krok | co generuje | po co |
|---|---|---|
| probe | wymuszona odpowiedź po 250/500/1000/2000/4000 tokenach nagranego myślenia i po całym śladzie (seed 1, potem 2), z logprobami | krzywa „ile myślenia naprawdę trzeba" per pytanie; czy długie przebiegi miały dobrą odpowiedź wcześniej |
| LongBench z myśleniem | full, embedding-0.25, embedding-0.10, bm25-0.25, n=50, limit 4096 | luka w danych (długi kontekst tylko bez myślenia); hipoteza: szum w kontekście wydłuża myślenie, więc kompresja promptu skraca myślenie |
| continue | 291 przebiegów obciętych na 8192 myśli dalej do 16384 | naprawa błędu interpretacji: ile z nich skończyłoby dobrze |
| scale | przepustowość przy 1..48 slotach | ile kosztuje dodatkowy równoległy strumień (wyścigi, głosy, sondy) |
| prefill | blok myślenia zaczyna się od: szkicu bez myślenia (review), samej odpowiedzi (guess), instrukcji „krótko" (brief), niczego (plain = kontrola) | czy myślenie da się zamienić z wyprowadzania na sprawdzanie |

Smoke test prefill `review` (2 pytania GSM-Sym, szkic poprawny): model od razu zamknął blok myślenia (0 tokenów) i przepisał szkic.

### Literatura (szybkie wyszukiwanie, do pogłębienia)

- „szkic, potem myślenie nad szkicem": COPT (2605.20075), ThoughtMani (2504.13626, zewnętrzny CoT wklejony między tagi think),
  CoThink (2505.22017), DART (EMNLP Findings 2026), JointThinking (2508.03363). Czyli prefill `review` NIE jest nowością,
  zostaje jako baseline.
- „odbicie" po limicie myślenia: Thinking Inertia (2610.11765), ThinkDial (2508.18773, „reasoning length hacking"). Znane.

### Wyniki agentów (pełne raporty: `scratch/explore/{signals,trace,cross}/findings.md`; liczby główne sprawdzone ponownie)

Tor „sygnały i wariancja":
- 4 tanie odpowiedzi bez myślenia (1 greedy + 3 próbki) zawierają poprawną w 79,4% (MMLU-Pro) / 93,8% (GSM-Sym);
  jeden przebieg z myśleniem trafia w 70,6% / 92,1%. Tam, gdzie tanie odpowiedzi się różnią (174 warianty MMLU-Pro):
  poprawna jest w zbiorze w 73,0%, myślenie trafia w 50,8%. Wąskie gardło to WYBÓR, nie wygenerowanie odpowiedzi.
- Dwa identyczne zapytania greedy (T=0) na serwerze z batchem dają inną odpowiedź w 14,8% (MMLU-Pro, n=474);
  trafność 71,0% gdy zgodne, 22,9% gdy różne. Darmowy sygnał niepewności (przyczyna do potwierdzenia na 1 slocie).
- Zysk z myślenia siedzi w długich przebiegach (2000-8000 tokenów: +7 do +11 pkt), nie w krótkich (+1 do +3 pkt).
- Sygnały sprzed zapytania (cechy promptu, kNN po innych problemach, kategoria): AUC 0,43-0,59. Nic.
- Przepisanie pytania, wyścig seedów, logproby: nic.

Tor „anatomia śladu":
- „Model jeszcze nie zadeklarował odpowiedzi po 2000 tokenach" przewiduje przebieg > 8192: 35,8% vs 1,8% (MMLU-Pro),
  AUC 0,80-0,85. (Powtórzenia n-gramów dawały 0,5.) Przewiduje długość, nie błąd.
- Po dwóch deklaracjach tej samej odpowiedzi dalsze myślenie nic nie daje: wyjście w tym punkcie oszczędza 14% / 20%
  tokenów przy +0,0 / +0,4 pkt. Znana rodzina (early exit), ale bez sond i logitów.
- W 39,5% błędnych przebiegów MMLU-Pro poprawna opcja była w śladzie zadeklarowana; idealny wybór spośród kandydatów
  śladu: 82,3% vs 55,4%. Ten sam wniosek co wyżej: wybór jest wąskim gardłem.
- Pierwszy kandydat w śladzie jest poprawny dużo częściej niż drugi (53,4% vs 28,7%, MMLU-Pro).

Tor „konfiguracje krzyżowo":
- PRAWO KOSZTU: czas kroku dekodowania = 35,8 ms + 0,87 ms na aktywny strumień + 1,14 ms na 1000 tokenów kontekstu
  trzymanych przez wszystkie sloty (11 277 zapytań, R2 0,74; symulator odtwarza czas 40 przebiegów z błędem 6,4%).
  Token na pozycji 16 000 kosztuje 5,5x więcej niż na pozycji 100. W MATH-500 z myśleniem 52% czasu to czytanie
  własnych śladów myślenia. 9 obciętych przebiegów = 14,9% tokenów, ale 23,5% czasu GPU.
  Moja kontrola fizyczna: KV Qwen3-8B to ok. 147 KB na token; 48 tys. tokenów w slotach = 7 GB czytane co krok,
  55 ms => ok. 130 GB/s, czyli przepustowość pamięci GB10. Wagi Q8_0 (8,7 GB) / 36 ms => ok. 240 GB/s. Spójne:
  krok dekodowania jest ograniczony pasmem pamięci, a przy wielu slotach dominuje czytanie KV.
- „Odbicie" po limicie myślenia to mieszanka dwóch trybów (czysta odpowiedź albo przeciek myślenia do odpowiedzi).
- Szum powtórki: ta sama konfiguracja zmienia wynik 5-8% pytań. Poprawka do summary.txt: Q4_K_M z myśleniem 80% vs
  Q8 74,5% na MMLU-Pro to różne n; na tych samych 100 pytaniach 80,0 vs 80,0.
- Tanie zespoły konfiguracji nie biją pełnego myślenia; wybór polityki na połowie pytań nie przenosi się na drugą.

### Kolejka GPU v2 (priorytety zmienione po raportach; stara kolejka zatrzymana, sondy wznowią się same)

1. deep: szybkość dekodowania przy kontekście 8k na slot, KV f16 / q8_0 / q4_0 (czy kwantyzacja KV przyspiesza myślenie?).
2. window: myślenie z przesuwanym oknem (llama-server `--context-shift --keep -1`, okno 2048 i 1024 tokeny na slot),
   kontrola `full` z tym samym limitem 16384. Hipoteza: stare myśli można wyrzucać z KV bez straty trafności, a krok
   dekodowania tanieje. Smoke: okno 1024, 4/4 poprawne.
3. probe (seed 1), 4. continue, 5. adjudicate (myślenie / bez myślenia wybiera spośród tanich kandydatów: shortlist = opcje
   przycięte do kandydatów, hint = kandydaci wypisani), 6. scale, 7. LongBench z myśleniem, 8. prefill, 9. probe (seed 2).

### Testy GPU: koszt głębokiego kontekstu (22:00-22:10)

`deep` (12 strumieni, każdy z 8,3 tys. tokenów myślenia w kontekście, `output/explore/scale.jsonl`):

| KV cache | tok/s na strumień (12 strumieni) |
|---|---|
| f16 | 6,32 |
| q8_0 | 6,83 |

- Kwantyzacja KV NIE przyspiesza dekodowania przy głębokim kontekście (+8%). Hipoteza „KV q8_0 = 2x szybsze myślenie" PADŁA.
- Prawo kosztu potwierdzone bezpośrednio: 158 ms na krok przy 100 tys. tokenów w slotach (prawo przewiduje 160 ms).

`scratch/explore/depth/pollute.py` (NP=12, sloty przypinane przez `id_slot`):

| układ | płytkie strumienie tok/s | głębokie tok/s |
|---|---|---|
| 11 płytkich | 20,2 | - |
| 11 płytkich + 1 głęboki (8k) | 16,1 | 18,9 |
| 2 płytkie na sąsiednich slotach (1,2) | 23,5 | - |
| 2 płytkie na slotach (1,11) albo (5,7) | 11,9 | - |
| 1 głęboki sam | - | 20,4 |

- Głęboki slot kosztuje tylko własny kontekst (+12,6 ms na krok za 8,4k tokenów = 1,5 ms / 1000 tokenów). Nie „zatruwa" batcha.
- PUŁAPKA SILNIKA: llama-server (b12444, KV nieunifikowane) dekoduje razem tylko sloty o kolejnych numerach. Dwa aktywne
  sloty, które nie sąsiadują, idą w osobnych przebiegach: 11,9 zamiast 23,5 tok/s. To tłumaczy też wynik `deep` dla
  4 strumieni (5,2 tok/s). Przy pełnym obłożeniu (workers = NP, jak w benchmarkach) problemu nie ma; przy częściowym
  obłożeniu przepustowość spada nawet 2x i więcej. Obejście po stronie bramki: przypinać zapytania do slotów tak, żeby
  zajęte sloty były ciągłym blokiem. To praktyczna obserwacja inżynierska, nie temat artykułu.
- Uwaga operacyjna: `tmux kill-session` nie zabija kolejki (nohup). Zatrzymanie: `pkill -f logs/explore.sh` i potem
  `pkill -f bin/trajectory`.

### Literatura (cd.)

- Wyrzucanie starych myśli z KV: R-KV (2505.24133, NeurIPS 2025: ~100% trafności przy 10% KV), ThinKV (2510.01290, ICLR 2026).
  Czyli „okno myślenia" jako metoda NIE jest nowe; nasz test `window` (stock `--context-shift`) to najprostszy baseline.
- Prawo kosztu (krok = wagi + suma KV wszystkich sekwencji, ograniczenie pasmem pamięci): znane (model roofline,
  2601.21351). Nowe mogłoby być tylko zastosowanie: liczenie kosztu metod „efficient reasoning" w GPU-sekundach
  zależnych od głębokości zamiast w tokenach.
- Niedeterminizm przy T=0 w batchu: mechanizm znany (2601.06118, „background temperature" 2604.22411); użycia „flip =
  sygnał niepewności" nie znalazłem.

### Wyniki agenta „strumienie cache i długi kontekst" (`scratch/explore/cache/findings.md`)

- BENCHMARK vCache MA BŁĘDNE ETYKIETY (sprawdzone ponownie przeze mnie: 9 781 zapytań LmArena powtarza wcześniejszy prompt
  co do znaku, 872 z nich (8,9%) ma inny identyfikator klasy; przykład: „Alice has 4 sisters and 1 brother..." jest w klasach
  1044 i 652). Cache z dokładnym dopasowaniem dostaje więc 8,9% „błędów". 326 z 3500 klas zawiera prompt identyczny
  z promptem innej klasy.
  Po scaleniu identycznych promptów: statyczny próg 0,99: błąd 1,95% -> 0,06%; 0,95: 4,96% -> 0,81%; vCache 0,05:
  0,47% -> 0,22%. Wniosek A11 z summary.txt („vCache dominuje statyczne progi") w dużej części wynika z szumu etykiet:
  po korekcie statyczny 0,97 daje 51,8% trafień przy 0,44% błędu, vCache 62,2% przy 0,47%.
  Search: 76,5% „błędnych" trafień progu 0,99 ma ten sam zbiór słów. Możliwa wcześniejsza praca: 2611.40702 (do przeczytania).
- vCache: zimny start to stały podatek: 27% / 61% / 38% zapytań idzie do modelu tylko dlatego, że wpis ma < 4 obserwacje.
- Głosowanie K najbliższych wpisów (Classification): +9 do +20 pkt trafień nad vCache przy równym błędzie > 0,8%;
  jeden strumień, recenzent powie „kNN".
- Margines s1-s2 jako sygnał trafienia: AUC 0,97 na LmArena, ale nie przenosi się na Search (0,67) ani GSM-Sym (0,61).
- Bramka na GSM-Symbolic: zwykłe porównanie liczb przyjmuje 87-94% parafraz i 0 z 1765 near-missów. Nasze near-missy są
  za łatwe, żeby dowodzić, że bramka LLM jest potrzebna (osłabia „temat 1").
- Strumienie vCache nie mają struktury czasowej (odstępy = losowe przetasowanie). Nic o admission/eviction.
- Długi kontekst: nic istotnego przy n=50; „lost in the middle" nie widać.

## 2026-12-22 (wyniki nocnej kolejki GPU)

Stan kolejki o 14:30: kroki 5a, 5b, 2, 3 skończone; krok 4 (continue) w toku dla MMLU-Pro (56 z 227); dalej 6-9.

### Adjudykacja: myślenie wybiera spośród tanich kandydatów. PADŁA

Warianty, gdzie 4 tanie odpowiedzi się różnią (MMLU-Pro n=172, GSM-Sym n=65), `output/explore/trajectory/*/adjudicate.jsonl`:

| wariant | MMLU-Pro acc / tokeny | GSM-Sym acc / tokeny |
|---|---|---|
| hint, bez myślenia | 46,5 / 1214 | 49,2 / 439 |
| shortlist (opcje przycięte), bez myślenia | 40,7 / 826 | - |
| hint, myślenie (limit 16k) | 61,0 / 6773 | 67,7 / 6153 |
| shortlist, myślenie | 53,5 / 5262 | - |
| zwykłe myślenie, limit 8k (te same warianty) | 50,2 | 63,4 |
| zwykłe myślenie do 16k (nagrane + dokończone, częściowo) | 59,8 / 5592 | 68,0 / 4722 |

Kandydaci na stole nie pomagają (61,0 vs 59,8; 67,7 vs 68,0), a kosztują więcej tokenów. Przycinanie opcji szkodzi, bo
w 27% przypadków poprawnej nie ma w zbiorze. „Zysk" 50,8 -> 61 widziany wcześniej to był efekt limitu 8192.

### Okno myślenia (`--context-shift`). PADŁO

| ustawienie | GSM-Sym acc / tok/s strumień | MMLU-Pro acc / tok/s strumień | MMLU-Pro, długie przebiegi (n=40) |
|---|---|---|---|
| pełny kontekst, limit 16k | 92,0 / 14,7 | 73,3 / 11,4 | 67,5 |
| okno 2048 | 92,5 / 16,2 | 70,0 / 15,4 | 57,5 |
| okno 1024 | 90,0 / 18,1 | 64,2 / 17,4 | 42,5 |

Okno przyspiesza strumień o 10-35%, ale traci 10-25 pkt dokładnie na długich przebiegach, czyli tam, gdzie myślenie ma wartość.

### Dokończenie przebiegów obciętych na 8192 (`continue`)

GSM-Sym: 64 z 64 kończy się w kolejnych 8192 tokenach, 40,6% poprawnych; bez myślenia na tych samych 27,1%.
MMLU-Pro (56 z 227): 45 kończy, 30,4% poprawnych; bez myślenia 23,8%.
Wniosek: „obcięty = błędny, lepiej powtórzyć bez myślenia" (etap B: Q10, pamięć kosztu, retry) to efekt limitu 8192.
Przy 8k lepiej myśleć dalej niż wracać do odpowiedzi bez myślenia.

### Trajektoria odpowiedzi (`probe`, seed 1, 1080 przebiegów)

- Odpowiedź wymuszona po 250 tokenach myślenia jest już ostateczna (i się nie zmienia) w 514/600 przebiegów GSM-Sym
  i 299/480 MMLU-Pro. Średnio 72% / 65% myślenia przypada po punkcie, od którego odpowiedź się nie zmienia.
- Symulacja wczesnego wyjścia (sondy po 250/500/1000/2000/4000 tokenach, koszt odpowiedzi sond doliczony,
  czas GPU z prawa kosztu):

| reguła | GSM-Sym acc / tokeny / GPU-s | MMLU-Pro acc / tokeny / GPU-s |
|---|---|---|
| pełne myślenie (limit 8192) | 92,0 / 2098 / 12,2 | 70,8 / 3199 / 22,1 |
| bez myślenia | 90,5 / 264 / 1,1 | 64,4 / 649 / 3,4 |
| wyjście, gdy dwie kolejne sondy dają tę samą odpowiedź | 92,0 / 1124 / 5,3 | 70,4 / 1629 / 8,9 |
| jw., odpowiedź bez myślenia jako sonda zerowa | 92,2 / 916 / 4,2 | 68,8 / 1804 / 9,7 |

  Czyli 1,9-2,3x mniej tokenów i 2,3-2,9x mniej czasu GPU przy tej samej trafności (95% CI różnicy: +-1 pkt GSM-Sym,
  +-3,5 pkt MMLU-Pro). Progi nie były strojone. ALE: to znana rodzina (Dynasor-CoT: sondy i zgodność kolejnych
  odpowiedzi; „answer convergence"). Działa, nie jest nowe.

### Literatura (cd.)

- Szum etykiet w benchmarku vCache: 2611.40702 opisuje nierzetelne etykiety LmArena przy podobieństwie >= 0,97 (ślepa
  ocena ludzi); projekt gmm-semantic-cache na GitHubie podaje 350 tekstów występujących w więcej niż jednej klasie.
  Czyli samo zjawisko jest już zauważone; nasz dodatek to rozmiar wpływu na ranking vCache vs próg statyczny.

### Sloty: pomysł zapisany (`ideas/slots.md`), sprawdzony w literaturze i zmierzony (2026-12-22, 14:40-15:10)

Literatura: NIE jest nowością. Ten sam efekt, przyczyna i poprawki są w publicznych zgłoszeniach: Ollama #20398 (~43% spadku),
Kronk #1050 (243 vs 414 tok/s, `split_equal(sequential=true)`), fork dashline/llama.cpp PR #4 („najpierw najniższe sloty").

Test `scratch/explore/depth/slots.py` na drugim serwerze (:8102), GPU dzielone z nocną kolejką, więc liczy się stosunek
(`output/explore/slots.jsonl`, tok/s na zapytanie, dwa powtórzenia):

| zajęte sloty | domyślnie | `--kv-unified` |
|---|---|---|
| 2 sąsiednie (1,2) | 11,5 | 11,6 |
| 2 rozrzucone (1,11) | 6,0 | 12,0 |
| 4 sąsiednie (0-3) | 10,6 | 12,2 |
| 4 rozrzucone (0,3,6,9) | 2,9 | 11,4 |
| 6 sąsiednich (0-5) | 8,8 | 11,0 |
| 6 rozrzuconych | 2,0 | 11,0 |
| 12 (wszystkie) | 8,0 | 10,3 |
| 1 głęboki (8k) + 11 płytkich | 8,0 | 8,9 |

- Pułapka rośnie z liczbą rozrzuconych zapytań: 2x, 3,7x, 4,4x wolniej.
- `--kv-unified` usuwa ją całkowicie i nie jest wolniejsze w żadnym układzie (także z głębokim slotem i przy pełnym
  obłożeniu: 10,3 vs 8,0, do potwierdzenia na pustym GPU). Rekomendacja praktyczna dla repo: dodać `--kv-unified` do
  docker-compose. Uwaga: zmienia podział kontekstu (wspólna pula zamiast CTX/NP na slot).
- Dużego benchmarku nie robiłem, bo warunek „pomysł niezajęty" nie jest spełniony.

### Stan wiedzy na 2026-12-22 15:45 (podsumowanie przed nową rundą szukania)

Działa i jest zmierzone u nas (klocki do składania):
1. Wczesne wyjście przez sondy: ~2x mniej tokenów, ~2,4x mniej GPU-s, ta sama trafność (znane: Dynasor-CoT).
2. Prawo kosztu: krok = 35,8 ms + 0,87 ms/strumień + 1,14-1,5 ms/1000 tokenów kontekstu (znane: roofline); symulator 6,4% błędu.
3. `--kv-unified`: do 4,4x przy częściowym obłożeniu (znane obejście).
4. Q4_K_M z myśleniem = trafność Q8_0, ~1,2-1,4x szybciej.
5. Bramka LLM „ten sam problem?" dla cache: 99,3% parafraz, 0,6% near-missów (ale near-missy łatwe: regex liczb też je odrzuca).
6. Dokończenie zamiast restartu przy 8k: 40,6% vs 27,1% (GSM-Sym), 30,4% vs 23,8% (MMLU-Pro, częściowe).
7. Odpowiedź po 250 tokenach myślenia jest już ostateczna w 86% / 62% przebiegów.
8. Dwa zapytania T=0 na serwerze z batchem różnią się w 14,8%; zgodne: 71% trafności, różne: 23% (użycie jako sygnału: nie znalezione w literaturze).
9. 4 tanie odpowiedzi bez myślenia zawierają poprawną w 79,4% vs 70,6% trafności myślenia (obserwacja prawdziwa, ale wykorzystanie przez adjudykację padło).

Padło: scout/tail-handoff, cache szablonów, pin-and-focus, watchdog pętli, routing sondą bez myślenia (-1..-4 pkt), kwantyzacja KV
dla szybkości, okno myślenia, adjudykacja, wyścig seedów, przepisywanie pytania, sygnały sprzed zapytania, „obcięty = błędny".

Zajęte w literaturze: szkic-potem-sprawdzanie (COPT, ThoughtMani, JointThinking, DART), wyrzucanie myśli z KV (R-KV, ThinKV),
odbicie po limicie (Thinking Inertia, ThinkDial), prawo kosztu (roofline), pułapka slotów (zgłoszenia), szum etykiet vCache (2611.40702).

Plan rundy 2: agenci (a) dwie niezależne burze pomysłów na KOMPOZYCJE z powyższych klocków + mały własny dodatek + benchmark
konfiguracji + sweet spot, (b) weryfikacja moich kandydatów: wrogi przegląd literatury + kill-test na nagranych danych.

### Runda 2 uruchomiona (2026-12-22 16:00): 6 agentów, wspólny brief `scratch/explore/BRIEF.md`

Wymagania wobec tematu: kompozycja znanych technik + mały własny element + benchmark konfiguracji + rekomendacja sweet spotu
+ realna szansa, że liczby potwierdzą tezę. Każdy agent: wrogi przegląd literatury (z linkami) + kill-test na nagranych danych.

| agent | folder | zadanie |
|---|---|---|
| burza pomysłów: systemy | `scratch/explore/ideas-systems/` | min. 8 kompozycji od strony serwowania (batch, sloty, wolna moc, cache, prawo kosztu) |
| burza pomysłów: sterowanie myśleniem | `scratch/explore/ideas-control/` | min. 8 kompozycji od strony sond, reguł stopu, zaufania do odpowiedzi |
| weryfikacja: cache progresywny | `scratch/explore/vet-progressive/` | „odpowiedz od razu, myśl później": wpis w cache pogłębiany w wolnych slotach / przy powtórkach, stop przy zbieżności |
| weryfikacja: reguła stopu w GPU-sekundach | `scratch/explore/vet-stopping/` | harmonogram sond z prawa kosztu, punkt „poddaj się", ranking metod w GPU-s zamiast tokenów |
| weryfikacja: szum batcha | `scratch/explore/vet-flips/` | niezgodność dwóch przebiegów T=0 jako darmowy sygnał błędu vs zwykłe próbkowanie |
| weryfikacja: konfigurator | `scratch/explore/vet-configurator/` | model kosztu wybiera liczbę slotów / precyzję / limit / wczesne wyjście; przewidywane sweet spoty |

GPU: nocna kolejka dalej liczy (krok 4 continue na MMLU-Pro, potem scale, LongBench z myśleniem, prefill, sondy seed 2).

### Runda 2, wynik: „szum batcha jako darmowy zespół". PADŁ (`scratch/explore/vet-flips/findings.md`)

- Obserwacja jest prawdziwa i powtarza się na 4 zadaniach (pytania, na których dwa przebiegi T=0 się różnią, są trafne ok. 2x rzadziej).
- Ale jako sygnał przegrywa ze zwykłą parą próbek T=0,7 przy tym samym koszcie: AUC 0,623 vs 0,691 (różnica -0,068
  [-0,102; -0,036], MMLU-Pro, 474 warianty); bramka „para zgodna -> serwuj, inaczej myśl": 67,9% vs 71,3% (-3,4 pkt [-6,5; -0,4]).
  To po prostu próbkowanie o niższej temperaturze.
- Szum powtórki pojedynczego przebiegu T=0 (n=200): GSM8K +-1,5 pkt, MATH-500 +-3,7, MMLU +-3,9, MMLU-Pro +-3,5.
  W tym paśmie mieści się 27 z 34 porównań bez myślenia i 32 z 39 z myśleniem w naszym repo. Opublikowane już na Qwen3
  (Ronan 2612.01085; Rane 2611.29663), więc to nie nowość, ale warto podawać to pasmo w naszych tabelach.
- Możliwy „zabójca" nieprzeczytany w całości: Tan i in., NeurIPS 2026 workshop (flipy przy T=0 pod dynamicznym batchem).
- Praktyczne: jako sondę używać próbki T=0,7, nie drugiego przebiegu greedy.

### Runda 2, wynik: „kiedy przestać myśleć, w GPU-sekundach". W WIĘKSZOŚCI PADŁ (`scratch/explore/vet-stopping/findings.md`)

POPRAWKI do moich wcześniejszych wpisów:
- „Wczesne wyjście trzyma trafność" było prawdą tylko wobec baseline z limitem 8192. Wobec pełnego myślenia do 16k
  (GSM-Sym 93,0; MMLU-Pro 73,3) reguła „dwie sondy zgodne" traci -0,8 pkt [-2,3; +0,3] i -2,5 pkt [-6,7; +1,7].
- „Sonda na MMLU-Pro kosztuje ~5 tokenów" było błędem. Nagrane sondy to swobodna odpowiedź po `</think>` (limit 1024):
  średnio 265-492 tokeny na MMLU-Pro, 10-15% dobija do limitu (myślenie przecieka do odpowiedzi). Sonda jest więc
  „krótszą drugą próbą rozwiązania", a nie odczytem. Większość oszczędności i cała strata trafności wczesnego wyjścia
  na MMLU-Pro pochodzi z sond o długości 512-1024 tokenów.

Wyniki:
- (i) Harmonogram sond z prawa kosztu: PADŁ. Najgęstszy nagrany harmonogram jest najtańszy przy równej trafności dla każdej
  długości sondy; czynnik głębokości się skraca (sonda i zaoszczędzone myślenie są wyceniane na tej samej głębokości).
  Literatura zajęta: 2606.30852 „When Does Learning to Stop Help?" (Qwen3-8B, vLLM, harmonogramy, cena sondy), RAPS
  2612.12491, Dynasor 2412.20993, „probe tax" 2609.09989.
- (ii) Punkt „poddaj się": słaby. Kontynuacja wygrywa na każdej głębokości do 8192; przecięcie z odpowiedzią bez myślenia
  wypada przy 10-14k tokenów, nigdy istotne statystycznie (5-14 problemów), wart najwyżej 1,05-1,11x GPU. Rama zajęta:
  „Stop or Restart?" (NeurIPS 2026), Re-FORC 2511.02130, 2604.10739 (ujemna użyteczność po 12k).
- (iii) Ranking metod w GPU-s vs w tokenach: brak trwałej zamiany kolejności (0 par stabilnych w bootstrapie).
  Systematyczne jest tylko to, że oszczędność metod tnących ogon rośnie z liczbą slotów (1,9-2,1x w tokenach
  -> 2,4-2,7x przy 12 slotach -> 2,8-3,0x przy 32), a metod tnących płytkie tokeny nie (2,6x -> 2,8x).
  Kontrprzykład z literatury: 2606.30852 na H100 nie widzi efektu (czas proporcjonalny do tokenów).
- (iv) Łączny sweet spot (harmonogram x limit x sloty): otwarty, ale tylko jako studium konfiguracji.
- Fakt poboczny: wymuszona odpowiedź na limicie 8192 nie jest lepsza niż restart bez myślenia (20,0 vs 30,0; 17,1 vs 17,1).
  Podniesienie limitu z 8192 do 16384 daje +0,7 / +1,2 pkt.
- Nowy trop (50% szans wg agenta): „sonda jako interwencja": limit długości odpowiedzi sondy decyduje o oszczędności
  i o stracie (MMLU-Pro: limit 8-512 trzyma pełną trafność przy 1,2x; limit 1024 daje 2,08x przy -2,5 pkt).

### Runda 2, wynik: burza pomysłów „sterowanie myśleniem" (`scratch/explore/ideas-control/findings.md`)

10 kandydatów: 1 słaby ocalały z własnym mechanizmem, 1 ocalały tylko jako benchmark, 8 martwych.

Fakty zmieniające czytanie sond:
- Wymuszona odpowiedź to drugi kanał rozumowania, nie odczyt (97% sond GSM to pełne rozwiązania; sonda ucięta do 16 tokenów
  nigdy nie kończy na GSM).
- Trochę myślenia jest gorsze niż brak: stały budżet 250/500/1000 na GSM daje 87,7/88,5/90,2% vs 90,5% bez myślenia.
- Wycena głębokością nie zmienia żadnej rekomendacji, tylko skaluje oszczędności.
- Sondy są tylko dla seeda 1.

Ocalałe:
1. „Cache jako dowód do zatrzymania" (słabe, 25% szans na „nowość" wg agenta): przy trafieniu w cache odpowiedź z cache NIE jest
   pokazywana modelowi ani serwowana; porównuje się ją z pierwszą świeżą odpowiedzią i zgodność kończy myślenie. Serwowana jest
   zawsze odpowiedź właśnie wygenerowana, więc fałszywe trafienie nie poda cudzej odpowiedzi.
   MMLU-Pro: weryfikacja sondą na 500: 72,7% (+2,3 [+0,9; +3,8] nad wczesnym wyjściem bez cache) przy 0,85x GPU-s;
   GSM-Sym: „odpowiedź bez myślenia == cache": 92,8% przy 0,42x. Przy fałszywych trafieniach klasyczny cache ma 0,2% / 10,7%
   trafności, weryfikacja trzyma 92,0% / 69,8%. Sweet spot: głębokość weryfikacji (0/250/500/1000) vs udział fałszywych trafień.
   Najbliżej: LaCache 2608.01718 (regeneruje pierwsze k tokenów i porównuje), vCache, 2611.40702.
   Ryzyko: przy poprawnej bramce klasyczny cache daje to samo za 0 tokenów; opłaca się tylko w szarej strefie.
2. Mapa „precyzja wag x obłożenie x wczesne wyjście" (tylko benchmark): Q4_K_M najtańszy na poprawną odpowiedź przy 12 slotach
   (1,33-1,61x lepiej niż Q8); Q2_K przegrywa na długim myśleniu. Literatura bliska: 2606.00206, 2606.02011, RAPS 2612.12491.
3. Wczesne wyjście z twardym limitem (pierwsza sonda f x limit D): znana rodzina (2606.30852, RAPS, LASER 2606.31580);
   limit 2000-4000 nie kosztuje trafności i oszczędza 10-21% GPU-s. Strojenie na połowie pytań się nie przenosi.

Martwe (z liczbą): łączona reguła stopu (-3,7 / -4,2 pkt), cache głębokości (-2,8 / -3,9 pkt), trajektoria jako pewność
(AUC 0,53 / 0,71), admisja do cache po stabilności myśli (bez zysku), harmonogram wyceniany głębokością, triage
kontynuuj/odpowiedz/restart (restart nigdy nie wygrywa), zbieżność między zapytaniami, flip batcha.
Dwa wnioski dla starych pomysłów: vote cache po dwóch zgodnych odpowiedziach daje +1,0 / +0,7 pkt za 2,2-2,6x GPU-s
klasycznego cache; po zatrzymaniu regułą zgodności trajektoria sond już nie przewiduje poprawności.
Najtańszy brakujący pomiar: zwięzła sonda („Answer:" + limit 16 tokenów) na nagranych cięciach, ok. 1 h GPU.

### Runda 2, wynik: „konfigurator z modelu kosztu". NIE jest tematem (`scratch/explore/vet-configurator/findings.md`)

- Prawo, symulator na nim i „rozmiar batcha z celu latencji" są opublikowane (LIMINAL 2507.14397, 2601.21351, SLIM 2607.29575,
  Vidur 2405.05465, AIConfigurator 2601.06288). Otwarte zostaje tylko wspólne studium sloty x precyzja x limit x wczesne
  wyjście na ruchu z myśleniem i dopasowane prawo dla GB10 / llama.cpp.
- W otwartej części NIE MA sweet spotu: w modelu przepustowość rośnie ze slotami w 110 z 110 wierszy, a p95 nigdy się nie
  pogarsza (497 z 497). Wygrywa zawsze „najkrótsza polityka, na jaką pozwala trafność + Q4 + najwięcej slotów".
- Prawo dopasowane na 1-16 slotach nie ekstrapoluje do 40 slotów (9-21% za wolno dla myślenia, 4-16% za szybko bez myślenia).
  Wewnątrz 1-16 slotów trzyma: błąd 7,2% [5,5; 9,9] poza próbą.
- Interakcje są, ale w jedną stronę: zysk wczesnego wyjścia rośnie ze slotami (GSM-Sym 1,89x -> 2,31x -> 2,61x przy 1/16/64),
  zysk Q4 maleje (1,50x -> 1,30x -> 1,14x). Jedyna reguła z liczbą: największa liczba slotów przy >= 10 tok/s na strumień
  (bez myślenia ~45-56, GSM-Sym z myśleniem ~21, MMLU-Pro / MATH-500 z myśleniem ~12-13).
- „Poprawne odpowiedzi na GPU-godzinę" jest zdegenerowane: maksimum to brak myślenia.
- Potwierdzenie poprawki: wczesne wyjście vs baseline 16k na MMLU-Pro: 71,0 vs 73,8 (-2,7 pkt [-6,7; +1,5]).
  Wymuszona odpowiedź po 2000 tokenach myślenia daje to samo co reguła sond (71,3 vs 71,0) przy podobnych tokenach.
- Poprawka do raportu „cross": „więcej slotów nie pomaga ruchowi z myśleniem" było zbyt pesymistyczne (GSM-Sym ~150 tok/s
  przy 16 slotach, ~294 przy 40).
- INCYDENT: `scratch/explore/cross/stepmodel.json` był chwilowo nadpisany błędnym dopasowaniem (a=45,4; b=0,009) ok. 16:00-16:05,
  bo import `cross/s5b_stepmodel.py` go przepisuje. Przywrócony. Dwóch pracujących agentów ostrzeżonych, żeby wpisali prawo na
  sztywno i przeliczyli liczby z tego okna.

### Runda 2, wynik: „cache progresywny: odpowiedz od razu, myśl później". ODRZUCONY (`scratch/explore/vet-progressive/findings.md`)

Symulacja na nagranych przebiegach (12 slotów, prawo kosztu, strumień stacjonarny, 20 seedów, bootstrap po problemach).
MMLU-Pro, obciążenie 1,0, 9 powtórek pytania: trafność % / średni czas do odpowiedzi s / tokeny na zapytanie:

| polityka | wynik |
|---|---|
| cache + pełne myślenie | 72,5 / 298 / 393 |
| cache + wczesne wyjście | 71,0 / 23,8 / 192 |
| cache + bez myślenia | 64,7 / 6,5 / 76 |
| kandydat (bez myślenia, potem pogłębianie w tle) | 68,5 / 8,8 / 268 |
| „pomyśl 500 tokenów i odpowiedz" (bez żadnej maszynerii) | 69,3 / 6,5 / 92 |
| 500 tokenów + kontynuacja w tle | 71,5 / 8,6 / 242 |

- Kandydat jest istotnie mniej trafny niż cache + wczesne wyjście (-2,4 pkt [-4,6; -0,5]); jedyna przewaga to czas do pierwszej odpowiedzi.
- Trywialny baseline „500 tokenów myślenia i wymuszona odpowiedź" bije kandydata na MMLU-Pro bez pracy w tle.
- Reguła priorytetu (jedyny własny element) nie ma mierzalnego efektu: żadna z 11 reguł nie bije FIFO.
- Forma „krótka myśl + kontynuacja w tle" dorównuje wczesnemu wyjściu przy 0,38x czasu, ale zysk nad samym „500 tokenów" to
  +1,7..+2,2 pkt z CI obejmującym 0; na GSM-Sym gorsza niż start bez myślenia.
- Literatura: każdy składnik ma właściciela (Cambazoglu WWW 2010 odświeżanie cache w wolnych cyklach, Krites 2602.13165,
  ThinkJev 2610.37732, ConServe 2410.01228, Stint 2611.20106, Sleep-time Compute 2504.13171, CLEAR 2606.03092).
- Obserwacje poboczne bez opublikowanego odpowiednika: pułapka 250 tokenów (wymuszona odpowiedź po 250 tokenach myślenia jest
  GORSZA niż brak myślenia: -2,8 / -2,1 pkt); najlepsza głębokość pierwszej odpowiedzi zależy od zadania (500 na MMLU-Pro,
  0 na GSM-Sym); praca w tle wydłuża zapytania pierwszoplanowe o +15% / +35% / +58% przy obciążeniu 0,5 / 1,0 / 1,5.
- Zysk z myślenia nad brakiem myślenia: +1,8 pkt [-0,2; +4,0] GSM-Sym, +7,7 [+2,3; +13,5] MMLU-Pro. GSM-Sym nie ma zapasu, żeby cokolwiek pokazać.

### Runda 2, wynik: burza pomysłów „serwowanie" (`scratch/explore/ideas-systems/findings.md`)

Uwaga: agentowi skończył się limit wyszukiwarki; literatura sprawdzana 71 zapytaniami do API arXiv (bez Scholar / GitHub).

10 kandydatów. Martwe lub zajęte: myślenie wyceniane obciążeniem (LASER 2606.31580, 2601.10274), sondy w wolnych slotach
(Dynasor-CoT, SpecExit 2509.24248, Cadence 2612.04294; a wąskim gardłem jest długość sondy, nie miejsce), odroczone myślenie,
spec. decoding pod obciążeniem (MagicDec 2408.11049 i in.), okres kompakcji myśli (InftyThink 2503.06692, Delethink
2510.06557), rozliczanie w GPU-s (Kinetics 2506.05333, Tokenomics 2612.19087), flipy T=0.

Ocalałe:
1. PODATEK OD PONOWNEGO CZYTANIA PROMPTU (najlepszy kandydat rundy). Na serwerze z batchem każdy wygenerowany token czyta
   KV promptu każdego zajętego slotu. Model myślący z długim promptem (12,7 tys. tokenów, LongBench) spędza wg prawa kosztu
   72-78% czasu GPU na ponownym czytaniu promptu. Prefix cache usuwa tylko prefill, nie to; kompresja promptu usuwa oba.
   Przewidywane spowolnienie dekodowania pełnego promptu względem kompresji 0,25: 1,27x przy 1 slocie, 1,81x przy 4, 2,45x przy 12.
   Przewidywany koszt 1000 wygenerowanych tokenów (12 slotów, ciepły prefix cache): pełny 18,9 GPU-s; 0,50: 11,7; 0,25: 8,2;
   0,10: 6,0; ekstrakcja LLM 0,03: 4,6. F1 bez myślenia (n=50): 0,431 / 0,470 / 0,464 / 0,454 / 0,494 (różnice nieistotne).
   Literatura: 2604.02985 (batch 1: „latencja dekodowania nie zależy od kompresji"), Kinetics 2506.05333 (wzór ma człon
   czytania KV promptu), 2611.41720 (dla modeli myślących zysk TTFT z reużycia KV nie przenosi się na czas całości),
   EdgeReasoning 2511.01866 (1 strumień: 3,1% zmiany od 1k do 4k tokenów wejścia). Konsekwencji dla kompresji przy batchu
   nie znaleziono (11 zapytań arXiv).
   Sweet spot: stopień kompresji jako funkcja liczby zajętych slotów i długości myślenia.
   NIE potwierdzone na długich promptach (w nagranych przebiegach LongBench prefill innych slotów dominuje czas) i nie
   zmierzone z myśleniem. Smoke test: 10 minut.
2. Cache profilu kosztu: odrzucone trafienie (ten sam szablon, inne liczby) przewiduje długość myślenia (Spearman 0,65,
   AUC 0,83); jako planista daje 0,76x średniej latencji względem FIFO dopiero przy obciążeniu 0,95; poniżej 0,7 nic.
3. Prawo konfiguracji: zysk Q4 nad Q8 maleje z kontekstem batcha (1,40 -> 1,27 -> 1,12); brak optimum w środku.

Produkt uboczny: sondy wczesnego wyjścia powinny mieć limit ok. 20 tokenów (22-29% niższa latencja), o ile krótka sonda
daje tę samą odpowiedź co długa; do sprawdzenia na GPU.

### Decyzja (16:25): zatrzymuję nocną kolejkę (krok continue na MMLU-Pro ma już >150 wierszy) i odpalam smoke test
„podatku od czytania promptu" na pustym GPU.

### Smoke test „podatku od czytania promptu": POTWIERDZONY (2026-12-22 16:35-17:00, pusty GPU)

`scratch/explore/reread/smoke2.py`, `output/explore/reread-smoke2.jsonl`. HotpotQA z LongBench, prompt ~14 tys. tokenów skracany do
50/25/10/2% (pierwsze słowa; tu liczy się tylko szybkość), myślenie włączone, 350 generowanych tokenów. Szybkość liczona tylko
w oknie, w którym WSZYSTKIE zajęte sloty generują (prefill innych slotów nie wpływa). Pierwsza wersja testu była
zanieczyszczona prefillem i jest odrzucona.

Q8_0, `--kv-unified`, tok/s na strumień:

| zajęte sloty | pełny (14k) | 50% | 25% | 10% | 2% | pełny vs 25% |
|---|---|---|---|---|---|---|
| 1 | 22,3 | 24,9 | 26,3 | 27,2 | 27,8 | 1,18x |
| 2 | 18,3 | 21,9 | 24,3 | 26,0 | 27,2 | 1,32x |
| 4 | 13,4 | 17,6 | 21,1 | 24,2 | 26,4 | 1,58x |
| 8 | 8,9 | 13,3 | 17,4 | 21,2 | 24,7 | 1,97x |
| 12 | 7,0 | 10,8 | 14,8 | 19,0 | 22,8 | 2,12x |

- Przewidywanie z prawa kosztu: 1,27x / 1,81x / 2,45x przy 1 / 4 / 12 slotach; pomiar: 1,18x / 1,58x / 2,12x. Kierunek i skala
  potwierdzone, efekt ok. 13% mniejszy. Nachylenie: 0,61 ms na 1000 tokenów kontekstu (prawo: 1,14; dla promptu zawyżone).
- Przepustowość serwera przy 12 slotach: 84 tok/s z pełnym promptem vs 274 tok/s prawie bez promptu (3,3x).
- Domyślny układ KV (bez `--kv-unified`): to samo (12 slotów: 6,3 vs 13,8 tok/s = 2,2x).
- Q4_K_M: 12 slotów 7,6 vs 18,1 (2,4x); 1 slot 32,2 vs 38,6 (1,2x).
- INTERAKCJA z kwantyzacją: przy pełnym prompcie i 12 slotach Q4_K_M daje tylko +9% nad Q8_0 (7,6 vs 7,0), a przy krótkim
  prompcie +39% (31,7 vs 22,8). Długi prompt zjada zysk z kwantyzacji wag; kompresja promptu go przywraca
  (razem 2,60x, osobno 2,12x i 1,09x).
- Prefill 12 x 14k tokenów na zimno: 113 s do pierwszego tokenu.

Następny krok (tmux `reread`, `logs/reread-grid.sh`): strona trafności. LongBench (HotpotQA, 2WikiMQA, MuSiQue), n=100 na zadanie,
full / embedding 0,50 / 0,25 / 0,10 / 0,05 / bm25 0,25, bez myślenia i z myśleniem (limit 4096), wyniki w
`output/explore/reread/<tag>/{nothink,think}/`. Pytania: czy kompresja trzyma F1 z myśleniem i jak zmienia długość myślenia.
Do `cmd/bench/promptcompress` dodane: flaga `-name` (folder wyjściowy) i stopień 0,05.

## Podatek od czytania promptu: strona trafności i sweet spot (2026-12-23)

Siatka skończona (`logs/reread-grid.log`, `GRID DONE`). Analiza: `python3 -I scratch/explore/reread/sweet.py think|nothink`.
LongBench (HotpotQA + 2WikiMQA + MuSiQue), 300 tych samych pytań w każdym wariancie, 12 workerów, Q8_0, `--kv-unified`.
Różnica F1 względem pełnego dokumentu z 95% CI (bootstrap po pytaniach).

Z myśleniem (limit 4096):

| dokument | F1 | różnica [95% CI] | tokeny promptu | tokeny myślenia | czas ściany (s) |
|---|---|---|---|---|---|
| pełny | 0,642 | — | 12 598 | 639 | 5556 |
| embedding 50% | 0,648 | +0,6 [−2,6; +3,9] | 6352 | 663 | 3026 |
| embedding 25% | 0,612 | −3,0 [−6,9; +1,1] | 3238 | 744 | 2193 |
| embedding 10% | 0,552 | −9,0 [−13,8; −4,3] | 1342 | 871 | 1737 |
| embedding 5% | 0,450 | −19,2 [−24,4; −14,1] | 701 | 873 | 1551 |
| bm25 25% | 0,584 | −5,8 [−10,0; −1,5] | 3193 | 873 | 2219 |

Bez myślenia: pełny 0,502; 50% +1,0 [−2,4; +4,3]; 25% −0,8 [−4,9; +3,5]; 10% −1,8 [−6,3; +2,8]; 5% −8,2 [−13,4; −2,9];
bm25 25% −2,7 [−7,1; +1,6].

Wnioski:
- 50% nie kosztuje trafności w żadnym trybie. 25% z myśleniem: −3,0 pkt, CI obejmuje zero (nierozstrzygnięte przy n=300).
- Myślenie jest WRAŻLIWSZE na skracanie niż odpowiedź bez myślenia: przy 10% traci 9,0 pkt, bez myślenia 1,8 pkt. Zysk z
  myślenia topnieje: +14,0 pkt na pełnym dokumencie, +3,0 pkt na 5%.
- Skracanie WYDŁUŻA myślenie: 639 → 663 → 744 → 871 tokenów (+36% przy 10%). Cała strata i całe wydłużenie siedzą w 2WikiMQA
  (F1 0,740 → 0,693 → 0,638 → 0,506; myślenie 475 → 602 → 793 → 1089). HotpotQA i MuSiQue trzymają się do 10%.
- BM25 25% jest gorsze od embedding 25% (−5,8 vs −3,0) i wydłuża myślenie mocniej (873 vs 744).

Sweet spot. Koszt = sekundy serwera na pytanie: tokeny wyjścia x krok(k, kontekst) / k, plus przy zimnym prompcie prefill
i 1,56 s kompresji. Prawo kroku dopasowane na `reread-smoke2.jsonl`: 36,2 ms + 0,32 ms x k + 0,619 ms x k na 1000 tokenów
kontekstu (błąd średni 1,1%, maks. 2,4%, w próbie). Długości promptu i myślenia z pomiaru, pytanie po pytaniu.

Przyspieszenie względem pełnego dokumentu, prompt ciepły (prefix cache, samo generowanie):

| dokument | k=1 | k=2 | k=4 | k=8 | k=12 |
|---|---|---|---|---|---|
| 50% | 1,07x | 1,15x | 1,27x | 1,41x | 1,50x |
| 25% | 1,00x | 1,12x | 1,32x | 1,59x | 1,78x |
| 10% | 0,88x | 1,02x | 1,25x | 1,63x | 1,92x |
| 5% | 0,89x | 1,04x | 1,30x | 1,75x | 2,10x |

- ODWRÓCENIE: przy 1 zajętym slocie mocne skracanie (10%) jest WOLNIEJSZE niż pełny dokument (0,88x), bo dłuższe myślenie
  zjada zysk; przy 12 slotach jest 1,92x szybsze. Ta sama kompresja szkodzi na pustym serwerze i pomaga na pełnym.
- Najlepsze F1 na sekundę serwera, prompt ciepły: k=1, 2, 4 → 50%; k=8, 12 → 25%. Prompt zimny: k=1, 2 → 50%; k=4 → 25%;
  k=8, 12 → 10%. Stabilność (2000 losowań pytań, udział wygranych), ciepły: 50% wygrywa 86% / 87% / 61% przy k=1/2/4,
  25% wygrywa 74% / 61% przy k=8/12. Przejście 50% → 25% między 4 a 8 slotami jest więc widoczne, ale nie ostre.
- Reguła z ograniczeniem jakości „strata ≤ 2 pkt": zawsze 50%, zysk rośnie z 1,07x (k=1) do 1,50x (k=12).
- Model kontra pomiar przy 12 workerach (s na pytanie, zimny): pełny 16,4 vs 18,5; 50% 11,1 vs 10,1; 25% 8,2 vs 7,3;
  10% 6,6 vs 5,8. Zmierzone przyspieszenia (1,84x / 2,53x / 3,20x) są WIĘKSZE niż z modelu (1,47x / 2,00x / 2,48x).

Ograniczenia: koszt dla k<12 pochodzi z modelu, nie z osobnych przebiegów siatki; jeden model, jedna maszyna, jeden rodzaj
zadań; 100 pytań na zadanie; efekt trafności napędza jedno zadanie z trzech; metryka „F1 na sekundę" to jeden z możliwych
wyborów.

## „Wersja mocniejsza": skracanie dobierane do pytania (2026-12-23)

Pytanie: czy da się przed odpowiedzią rozpoznać pytania, którym skracanie szkodzi, i tylko im dać więcej dokumentu?
Dane: 300 pytań siatki, myślenie, etykieta „szkoda" = F1 z myśleniem spada o co najmniej 0,3 względem pełnego dokumentu.
Skrypty: `scratch/explore/route/{common,signals,ladder,route}.py`; narzędzie `cmd/research/ladder` (werdykt A/B „czy fragmenty
wystarczają", odpowiedź bez myślenia z logprobami, wyniki retrievalu), dane `output/explore/ladder/probe-seen/`.

- Górna granica (wyrocznia): najmocniejsze skrócenie, które nie pogarsza odpowiedzi, wybrane per pytanie daje F1 0,703
  (stałe: pełny 0,642); 204 z 300 pytań wystarcza 5% dokumentu. Zapas jest duży.
- Sygnał w trakcie myślenia (model pisze, że czegoś brakuje; długość myślenia): AUC 0,73 / 0,66. Drabinka „zacznij od 10%,
  dołóż dokument po sygnale" daje +2,0 pkt przy tym samym koszcie, CI [−0,3; +5,0], eskaluje 52–84% pytań. Za słabe.
- Sygnał przed myśleniem: werdykt modelu (1 token) AUC 0,59–0,65; pewność odpowiedzi bez myślenia 0,55–0,67; niezgodność
  odpowiedzi bez myślenia między stopniami 0,53–0,68; wyniki retrievalu 0,41–0,51 (brak sygnału). Model mówi „wystarcza"
  przy 5% dokumentu w 54% pytań.
- Drabinka na werdykcie, koszt z modelu, porównanie z otoczką wypukłą stałych skróceń: w próbie +1,7…+2,7 pkt z CI
  obejmującym zero; przy wyborze konfiguracji na połowie pytań i ocenie na drugiej połowie −1,3…−2,5 pkt. ODRZUCONE.
- Błąd po drodze: pierwszy przebieg sondy padł na `json: unsupported value: +Inf` (próg bez dopasowanego fragmentu) i GPU
  stało bezczynnie ok. 5 h; poprawione, sonda na pytaniach „held" przerwana jako już niepotrzebna.

Co z tego wyszło: o stracie decyduje BEZWZGLĘDNA liczba zostawionych tokenów, nie procent. Zmiana F1 z myśleniem względem
pełnego dokumentu, wszystkie skrócenia razem, według liczby tokenów promptu:

| tokeny promptu | 0–400 | 400–800 | 800–1600 | 1600–3200 | 3200–6400 | ponad 6400 |
|---|---|---|---|---|---|---|
| zmiana F1 (pkt) | −34,7 | −20,0 | −11,7 | −3,7 | +0,8 | +2,2 |
| n | 69 | 153 | 287 | 255 | 258 | 178 |

- 2WikiMQA „źle znosi skracanie" głównie dlatego, że ma krótsze dokumenty (średnio 7950 tokenów vs 13 402 i 16 442),
  więc 10% zostawia mu ok. 800 tokenów. Przy tej samej liczbie tokenów jest nadal trochę gorsze, ale różnica maleje.
- Wniosek: sweet spot trzeba wyrażać w tokenach (ok. 3000+), a nie w procentach.

Test (tmux `budget`, `logs/budget-grid.sh`, log `logs/budget-grid.log`): `cmd/bench/promptcompress` dostał warianty
`embedding-bN` (najlepsze fragmenty do ok. N tokenów; `promptcompress.KeepChars`) i flagę `-part held` (pytania spoza siatki).
A: budżety 1000 / 2000 / 3000 / 4500 na pytaniach siatki. B: 300 nowych pytań: pełny, b3000, b2000, 25%, 50%, 10%.
