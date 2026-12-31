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

## Budżet tokenów zamiast procentów: część A (2026-12-23)

Budżety na 300 pytaniach siatki, myślenie, 12 workerów (`output/explore/reread/embedding-b*/think/`):

| wariant | tokeny promptu | F1 | zmiana vs pełny [95% CI] | myślenie | czas ściany |
|---|---|---|---|---|---|
| pełny | 12 598 | 0,642 | — | 639 | 5556 s |
| b4500 | 4772 | 0,650 | +0,9 [−2,3; +4,0] | 622 | 2256 s |
| b3000 | 3271 | 0,659 | +1,7 [−1,9; +5,4] | 709 | 2122 s |
| b2000 | 2227 | 0,593 | −4,9 [−9,2; −0,7] | 792 | 1890 s |
| b1000 | 1158 | 0,530 | −11,2 [−16,0; −6,4] | 885 | 1775 s |

- b3000 kontra 25% przy tej samej wielkości promptu (3271 vs 3237 tokenów): +4,7 pkt [+1,1; +8,4].
- Najlepsze F1 na sekundę serwera (prompt ciepły): b4500 przy k=1–4 (wygrywa 88% / 87% / 77% losowań), przy k=8 remis
  (54% vs 45%), przy k=12 b3000 (59%). Kierunek zależności od obłożenia się utrzymuje, granica jest rozmyta.
- Próg 2000–3000 został wypatrzony na tych samych pytaniach; rozstrzyga część B (`output/explore/held/`, w toku).

## Stan tez i plan szukania metody (2026-12-23)

Stan: pomiar podatku (szybkość) broni się; odwrócenie z obłożeniem broni się; gateway per pytanie upadł; budżet tokenów
czeka na część B. Mamy pomiar i regułę, nie mamy metody. `ideas/reread-tax.md` (pomiar + reguła), `ideas/read-once.md`
(kandydat na metodę).

Plan:
1. Kandydat główny, „przeczytaj raz, myśl na notatkach" (`ideas/read-once.md`): model czyta cały dokument, pisze krótkie
   notatki, dokument zostaje zwolniony, myślenie idzie na samych notatkach. Łączy prefix cache (którego kompresja pod
   pytanie nie może użyć) z brakiem podatku przy myśleniu. Test na GPU po części B.
2. Agent „literatura": czy 1. jest zajęte; czy zajęte jest planowanie kolejki z uwzględnieniem długości kontekstu.
3. Agent „kolejka": symulacja z prawa kroku. Długi kontekst spowalnia wszystkich sąsiadów w partii; czy gateway, który
   układa żądania według znanej z góry długości kontekstu, skraca średnie i ogonowe opóźnienie względem FCFS.
4. Agent „dane": szukanie metody w istniejących wynikach (zgodność odpowiedzi między budżetami jako sygnał, głosowanie
   między budżetami, co odróżnia pytania, którym wystarcza 5%).

## Sprawdzenie literatury dla trzech pomysłów (2026-12-23, agent, `scratch/explore/lit3/findings.md`)

Istnienie czterech kluczowych prac sprawdziłem sam w API arXiv (tytuły i streszczenia się zgadzają).

- A, „przeczytaj raz, myśl na notatkach": RDZEŃ ZAJĘTY. „Closed-Book Thinking: Cutting the Decoding Cost of Long-Context
  Reasoning with Notes" (2612.28085, 17.12.2026, sześć dni temu): wywołanie narzędzia zapisuje notatki, silnik ukrywa dokument
  i pomija jego bloki KV, myślenie idzie na notatkach; ta sama obserwacja wyjściowa, modele myślące, prefix cache bez zmian.
  Ich słabości: koszt modelowany, nie mierzony zegarem; wtyczka do vLLM; najlepsza trafność wymaga dotrenowania (83,5% bez
  treningu vs 87,3% zwykły model). Blisko też: CoMem (2605.30842, zysk rośnie ze współbieżnością), METIS (2412.10543, wybór
  „wszystko w prompt" vs „streść i odpowiedz" według wolnej pamięci GPU), Chain-of-Note, RECOMP, CompAct.
  Wolne zostaje: pomiar zegarem na żywym serwerze z batchingiem, wersja z dwóch zwykłych żądań bez wtyczki i treningu,
  reguła zależna od zajętych slotów. To praca następcza, nie nowa metoda.
- B, kolejka według długości kontekstu: ZAJĘTE. Aladdin (2405.06856) ma nasz wzór na krok (liniowy w wielkość partii x średni
  kontekst) i używa go jako ograniczenia przy rozmieszczaniu; CascadeInfer (2512.19179) grupuje żądania według długości z
  powodu kosztu attention; Andes, Medha, PEACE. Wolny tylko wąski wariant na jednym serwerze.
- C, wynik benchmarkowy: W WIĘKSZOŚCI ZAJĘTE. Mechanizm i jego zależność od wielkości partii są opublikowane (Aladdin, CoMem,
  SLIM, Tokenomics, Hydragen). Wolne: kompresja promptu mierzona pod współbieżnością (jedyne systematyczne badanie opóźnień,
  2604.02985, jest przy partii 1), budżet kontekstu jako funkcja zajętych slotów z trafnością na drugiej osi, długi prompt
  kasujący zysk z kwantyzacji wag jako pomiar.
- Ograniczenia przeglądu: Semantic Scholar zwracał 429 na większość zapytań; część prac oceniona po streszczeniu.

Decyzja: test notatek na GPU zostaje w kolejce (mierzy dokładnie to, czego Closed-Book nie zmierzył: zegar, zwykły serwer,
bez treningu), ale nie jest już kandydatem na „naszą metodę". Poprawka do wcześniejszego wpisu: „efekt rośnie z liczbą
zajętych slotów" nie jest nasz; nasze pozostają trzy punkty z C.

## Kolejka według długości kontekstu: symulacja (2026-12-23, agent, `scratch/explore/sched/findings.md`)

MARTWE jako metoda. Symulator z prawa kroku (odtwarza 15 nagranych przebiegów z błędem −12%…0%), realne kształty żądań
(długi dokument: 12,6k promptu, 653 wyjścia; krótkie z myśleniem: 131 promptu, 2405 wyjścia), 40 ziaren, ok. 225 tys. przebiegów.

- „Najkrótszy kontekst najpierw" kontra FCFS, średnie opóźnienie: 0% przy obciążeniu ≤0,5; −2% przy 0,8; −7…−10% przy 0,9;
  −12…−20% przy 0,95. Zysk ≥20% dopiero, gdy czekanie w kolejce to ponad połowa opóźnienia; p95 bywa wtedy gorsze.
- To zwykłe „najkrótsze zadanie najpierw": po wyzerowaniu kosztu kontekstu zostaje 73% zysku, po usunięciu prefillu 3–15%.
  Segregacja slotów: 0…+1,9% (gorzej). Klasa długich dokumentów płaci do 2,4x średniego opóźnienia przy 0,9.
- Sama kompresja do ok. 3000 tokenów daje −25% / −33% / −50% / −66% średniego opóźnienia przy obciążeniu 0,7 / 0,8 / 0,9 / 0,95
  i bije nawet wyrocznię na pełnych dokumentach; kolejka na wierzchu dodaje 0,0–0,3 pkt.
- Produkt uboczny: symulator (`scratch/explore/sched/sim.py`) nadaje się do liczenia opóźnień pod ruchem Poissona.

## Szukanie metody w istniejących danych (2026-12-23, agent, `scratch/explore/mine/findings.md`)

Żaden wybór wielkości kontekstu per pytanie nie przechodzi walidacji. Zyski w pkt F1 ponad otoczkę stałych wariantów
(z budżetami), w nawiasie wynik przy wyborze konfiguracji na połowie pytań i ocenie na drugiej:

- Kaskada zgodności odpowiedzi (b1000 + b2000, inaczej większy): −1,3 (−2,6). MARTWE. Zgodność odróżnia dobre od złych
  (b3000 i b4500 zgodne w 87%: F1 0,700 vs 0,310), ale nie ma do czego eskalować: na niezgodnych pełny dokument ma 0,393.
  Niezgodność oznacza pytania, których model nie umie, a nie pytania, którym brakuje kontekstu.
- Głosowanie po 2–4 budżetach: 0,626–0,657, poniżej najlepszego pojedynczego (0,659). MARTWE.
- Router przed odpowiedzią (forma pytania, długość dokumentu, retrieval): +6,2 przy k=12 to tożsamość zadania; (−1,4…+3,9),
  na trzecim zadaniu po treningu na dwóch −3,5…−0,6. MARTWE.
- Kaskada po cechach myślenia: +1,7 (+0,2…−0,7). MARTWE.
- „Kompresja poprawia odpowiedź": szum (liczba „poprawionych" pytań to 19–24 na każdym poziomie skrócenia).
- Wyścig b3000 + b4500 na wolnych slotach, pierwsza skończona wygrywa: +3,0 / +2,5 / +2,0 przy 1 / 2 / 4 pytaniach naraz
  (+2,3 / +1,6 / +1,4); koszt 0,84x b3000 przy 1 pytaniu, 1,19x przy 4, 1,44–1,66x na pełnym serwerze. MARGINALNE.
  Moja uwaga: „zwróć pierwszą skończoną próbę" to znana technika (First Finish Search, 2025; do potwierdzenia), więc
  nowością byłyby co najwyżej różne budżety kontekstu w wyścigu.

Poprawki do moich wcześniejszych wniosków:
- „Zapas wyroczni 0,703 / 0,759" to głównie maksimum z zaszumionych przebiegów: cztery równie dobre warianty dają 0,706 dla
  najlepszego z 2, 0,735 z 3 i 0,753 z 4. Zapasu „do wzięcia" przez router w praktyce nie ma.
- Małe konteksty nie są tanie: b1000 kosztuje 35,9 s vs 30,9 s (b3000) przy k=1 i jest tańsze dopiero przy k=12.
- Czas serwera siedzi w ogonie, którego żaden kontekst nie naprawia: na b3000 94 pytania z myśleniem ponad 700 tokenów
  zabierają 67% / 61% / 53% czasu (k = 1 / 4 / 12) i mają F1 0,43 (b4500: 0,44, pełny: 0,48).
- Opis: pytania „A czy B" i tak/nie (52 z 300) nic nie tracą przy b1000; daty i liczby tracą 28,6 pkt, łańcuchy dwóch
  relacji 23,9 pkt.

Stan po trzech agentach: wolnej metody nie znaleziono. Zostaje praca pomiarowa (trzy wolne pomiary + reguła budżetu) albo
zmiana obszaru poszukiwań.

## Mapa: co sprawdzone, co nie (stan na 2026-12-23 wieczór)

Sprawdzone i odrzucone (M = martwe w danych, Z = zajęte w literaturze, S = słabe / na granicy szumu):

| obszar | pomysł | wynik |
|---|---|---|
| mały model + duży | zwiad małym modelem, ogon myślenia dużemu (tail handoff) | M |
| cache | cache szablonów / analogii strukturalnej | M |
| cache | pin-and-focus | S |
| cache | progresywny cache, cache jako dowód do przerwania myślenia | M / S (ok. 25% szans na nowość) |
| cache | szum etykiet w benchmarku vCache | Z częściowo |
| myślenie | strażnik pętli (n-gram, gzip) | M |
| myślenie | sonda bez myślenia jako router | M |
| myślenie | arbitraż między tanimi kandydatami | M |
| myślenie | okno kontekstu (context shift) w trakcie myślenia | M |
| myślenie | wczesne wyjście „dwie sondy zgodne" | Z (Dynasor) |
| myślenie | przerwanie według kosztu, harmonogram z prawa kosztu | M / Z |
| myślenie | przewidywanie odwróceń z szumu batcha | M |
| serwer | kwantyzacja KV dla szybkości | M (brak przyspieszenia w llama.cpp) |
| serwer | sąsiedztwo slotów | Z (znany problem silnika, `--kv-unified`) |
| serwer | konfigurator (precyzja x obciążenie x wyjście) | nie na artykuł |
| serwer | kolejka według długości kontekstu | Z + M |
| kontekst | podatek od czytania promptu jako zjawisko | Z w większości |
| kontekst | dobór skrócenia do pytania: werdykt modelu, pewność, retrieval, frazy w myśleniu, drabinki | M |
| kontekst | kaskada zgodności, głosowanie między budżetami, router po cechach pytania | M |
| kontekst | notatki zamiast dokumentu | Z (Closed-Book Thinking, 17.12.2026) |
| kontekst | wyścig dwóch budżetów na wolnych slotach | S, a sam wyścig znany |

Potwierdzone i wolne (pomiary, nie metoda): kompresja promptu pod współbieżnością (odwrócenie 0,88x → 1,92x), budżet tokenów
zamiast procentów i jego zależność od obłożenia (czeka na część B), długi prompt kasujący zysk z kwantyzacji wag.

Nie sprawdzone:
- termin myślenia zależny od długości kolejki (ogon: 1/3 pytań zjada 53–67% czasu serwera przy F1 0,43); dotąd liczyliśmy
  tylko koszt jednego żądania przy pełnym serwerze, nie opóźnienia w kolejce;
- zamknięcie luki „Closed-Book" bez treningu (u nich 83,5% vs 87,3%) na zwykłym serwerze; test notatek stoi w kolejce GPU;
- wolne sloty jako budżet na spekulację (koszt krańcowy strumienia 0,32 ms przy 36 ms kroku): szkice n-gramowe z dokumentu,
  równoległe hipotezy; ruch wieloturowy i agentowy (wspólny prompt systemowy, narzędzia); dekodowanie spekulacyjne pod
  obciążeniem; energia; inne modele i sprzęt;
- szerokie przeszukanie literatury z 2026 r. pod kątem luk, które autorzy sami przyznają.

Wnioski o sposobie szukania: (1) pomysły „z pierwszych zasad" trafiają na prace sprzed tygodni, więc literatura idzie przed
GPU; (2) różnice poniżej ok. 3 pkt F1 przy 300 pytaniach to szum; każdą konfigurację wybieramy na połowie pytań i oceniamy
na drugiej; (3) „wyrocznia" z kilku przebiegów zawyża zapas (maksimum z szumu); (4) nowe pytania trzymamy do potwierdzeń.

## Runda 3: plan (2026-12-23)

Każdy agent sam próbuje zabić swój pomysł literaturą, zanim go odda; bez GPU; wynik w `scratch/explore/<nazwa>/findings.md`.
1. `r3-closedbook`: pełna lektura „Closed-Book Thinking", CoMem, METIS; co przyznają jako słabość; mechanizm bez treningu
   i bez wtyczki, który zamyka lukę trafności; projekt testu na naszym serwerze.
2. `r3-deadline`: termin myślenia zależny od kolejki. Literatura (Dynasor, RAPS, 2606.30852, budżety myślenia pod SLO) +
   symulacja: opóźnienia z `scratch/explore/sched/sim.py`, trafność z sond wymuszonej odpowiedzi
   (`output/explore/trajectory/*/probe.jsonl`) i z siatki LongBench.
3. `r3-idle`: wolne sloty na sprzęcie ograniczonym przepustowością pamięci jako budżet na spekulację; literatura
   (SmartSpec, First Finish Search, prompt lookup decoding, sleep-time compute) + szacunek z prawa kroku.
4. `r3-gaps`: szerokie sito po pracach z ostatnich 6 miesięcy o serwowaniu LLM i wydajnym rozumowaniu: luki przyznane przez
   autorów, do zamknięcia bez treningu, na llama.cpp, z naszymi danymi; 5 kandydatów ze sprawdzoną nowością.
Potem: wspólna lista, test offline na danych, dopiero wtedy GPU. Twardy limit: ta runda i jeszcze jedna.

## Runda 3, agent `r3-closedbook` (2026-12-23, `scratch/explore/r3-closedbook/findings.md`)

Czystej nowej metody w tym zakresie nie ma; trzy kandydaty, najlepszy ok. 15% szans na „nowe i potwierdzone".

- Wersja z dwóch zwykłych żądań (nasze `self-*` w kolejce GPU) była już mierzona przez tę samą grupę (LookAway, 2611.24259,
  dodatek G) i przegrywa o 3,5–4,8 pkt z ukrywaniem w silniku: KV pytania i notatek policzone „z dokumentem w polu widzenia"
  niesie informację. Spodziewać się straty F1 w `self-*`; trzymać je jako baseline.
- Nasze ślady tłumaczą lukę zero-shot: myślenie nie „zbiera, potem rozumuje". Ostatni nowy fakt z dokumentu wchodzi w 76%
  śladu (mediana), tylko 27% [24; 31] tokenów myślenia jest po nim; 90 z 300 śladów ciągnie 3+ nowe fakty po tokenie 300
  i trzyma 65% wszystkich tokenów myślenia przy F1 0,45.
- Ślad dowodowy jest mały: myślenie cytuje 4 zdania dokumentu (mediana; 14 w p90) z ok. 550; z sąsiadami to 254 tokeny
  (mediana), 986 (p90). Złota odpowiedź pada w myśleniu w tokenie 149 (mediana).
- Małe konteksty tracą dowody, nie rozumowanie: gdy odpowiedź pada w myśleniu, F1 to 0,74–0,80 przy każdej wielkości kontekstu.
- Zwykły llama-server ma opcję `n_cache_reuse` (`--cache-reuse`): wycina środek kontekstu i zachowuje KV ogona bez
  przeliczania, czyli operację, do której Closed-Book potrzebuje wtyczki. Przeczytane w źródle upstream, NIE sprawdzone na
  b12444 ani z `--kv-unified` (uwaga: odmawia, gdy slot dzieli komórki KV z innym).
- Closed-Book, przeczytane w całości: notatki zero-shot mają medianę 18 słów i pokrywają 35% dowodów w pytaniach wieloźródłowych;
  cztery piąte ich pozostałego kosztu to pisanie notatek przy pełnym dokumencie; opłaca się dopiero, gdy odczyty KV to ponad
  32% czasu dekodowania (u nas 18% / 45% / 70% przy 1 / 4 / 12 slotach).

Kandydaty:
1. „Zawężona książka": model bez myślenia pisze ok. 20 tokenów wskaźników do potrzebnych zdań, gateway kopiuje te zdania
   dosłownie z sąsiadami, myślenie idzie tylko na nich; druga runda wskaźników na drugi skok. Szacunek: 0,43x pełnego przy
   12 slotach, 0,64x przy 4, 0,89x przy 1 (dokument w cache). Ryzyko: wskazywanie bez myślenia na 2WikiMQA / MuSiQue
   (odpowiednik w LookAway tracił 4–7 pkt). Nowość ok. 40%, potwierdzenie ok. 35%.
2. Closed-Book na zwykłym serwerze przez `n_cache_reuse`, z zegarem i regułą obciążenia: metoda cudza, pomiar nasz (ok. 10%).
3. Dopytania do dokumentu w cache na drugi skok: tylko argument kosztowy (ok. 5%).
Zabite: powrót do otwartej książki, ucięcie dokumentu w stałym punkcie, notatki z myśleniem, zamknięcie książki na budżecie 3000,
decyzja per pytanie. Koszt zimny: wszystko, co czyta cały dokument, przegrywa z budżetem 3000, dopóki dokument nie jest
pytany 2–3 razy.
Uwaga do oceniania: F1 karze rozwlekłe odpowiedzi (złoto „no", odpowiedź „No. Duke Energy is…" = 0,08).

## Runda 3, agent `r3-idle` (2026-12-23, `scratch/explore/r3-idle/findings.md`)

Żaden kierunek nie ma jednocześnie wolnej niszy i zysku ponad szum. Wszystko opublikowane, zwykle już z regulatorem obciążenia.

- llama-server b12444 (przeczytane w źródłach wydania, nie uruchamiane): szkice n-gramowe są wbudowane (`--spec-type ngram-*`);
  pola spekulacji per żądanie są wykompilowane (`#if 0`), więc gateway nie zmieni długości szkicu; `n_cmpl` daje n odpowiedzi
  na jeden prompt po jednym wczytaniu, ale każde dziecko i tak czyta wspólne komórki co krok (brak efektu Hydragen);
  `--cache-idle-slots` domyślnie czyści bezczynne sloty; `--spec-synth-len` pozwala zmierzyć koszt tokenu szkicu bez draftera.
- Interpretacja prawa kroku: człon kontekstu to jeden odczyt KV każdej sekwencji na krok (147 KB/token przy ok. 240 GB/s =
  0,61 ms na 1000 tokenów; dopasowane 0,619). „Głębokość" (więcej tokenów tej samej sekwencji w kroku) jest tania, „szerokość"
  (kolejna sekwencja z długim kontekstem) nie. Wniosek z kodu i prędkości prefillu, nie z pomiaru.
- Spekulacja pod obciążeniem i kontekstem: jako metoda zajęte (TurboSpec/SmartSpec 2406.14066, Nightjar 2512.22420, MagicDec
  2408.11049, Hybrid Spark 2611.05611, STAND 2506.04708). Model z 8 nagranych przebiegów (błąd ≤9%) przewiduje dla draftera
  0.6B, 4 tokeny szkicu, przy 1 / 4 / 12 slotach: krótki kontekst 2,41 / 2,11 / 1,67x; budżet 3000: 2,25 / 1,77 / 1,33x; pełny
  dokument 1,88 / 1,34 / 1,07x. Reguła długości szkicu od obciążenia dodaje najwyżej 0,08x. Idealny lookup n-gramowy na
  śladach LongBench: 1,59 tokena na krok, 37% myślenia to kopia (górna granica; realny `ngram-simple` na GSM8K dał 1,01x).
  Możliwy trzeci wiersz „długi prompt kasuje zysk X": spekulacja z drafterem (ok. 55% szans na czysty pomiar, 2 h GPU).
- Wyścig ziaren przez `n_cmpl`: zajęte (First Finish Search 2505.18149, short-m@k 2505.17813, SART 2505.13326). Na naszych
  danych: pierwszy z 2 daje +0,6 pkt (GSM-Sym) i +2,3 pkt (MMLU-Pro), głównie dzięki uniknięciu limitu 8192; długości myślenia
  dwóch ziaren korelują 0,88–0,90, więc oszczędność to 11% kroków; czas serwera 0,91–0,94x przy 1 pytaniu, strata od ok. 4.
- Zabite: lookup jako metoda, głosowanie (+0,5…+1,0 pkt za 1,24–1,49x czasu), map-reduce na wolnych slotach (METIS), praca
  z wyprzedzeniem (sleep-time compute), szkic z tego samego modelu na skróconym kontekście (RAPID 2502.20330).

## Runda 3, agent `r3-gaps` (2026-12-23, `scratch/explore/r3-gaps/findings.md`)

Szerokie sito: 74 zapytania do arXiv, 1724 unikalne prace od 2026-03-01, 50 PDF-ów z przeczytanymi ograniczeniami, tabela 46 luk.
Wniosek: wolnej metody typu gateway bez treningu nie ma; każdy mechanizm ma właściciela na poziomie silnika, zwykle z ostatnich
3–6 miesięcy. Otwarte zostają pomiary na niezmienionym silniku, pod współbieżnością, z modelem myślącym.

Dwa kandydaty na tani test:
1. „Ciepły budżet": KV dokumentu zapisane raz do pliku slotu; per pytanie przywrócenie (0,16 s) i wysłanie tylko wybranych
   3000–4500 tokenów dokumentu + pytania; z `--cache-reuse` serwer zachowuje KV tych fragmentów i wyrzuca resztę, więc nic nie
   jest czytane ponownie, a myślenie idzie na krótkim kontekście. Koszt z prawa kroku (s serwera na pytanie, k = 1 / 4 / 12):
   pełny + prefix cache 29,6 / 11,9 / 7,93; budżet 3000 tekstem 29,3 / 10,1 / 6,40; podzbiór KV 3000: 28,3 / 8,79 / 4,47.
   Najbliżej: Portal (2612.19499, bity widoczności, prymityw w SGLang), Closed-Book, PIC (2611.41720, fragmenty kodowane osobno
   tracą trafność i wydłużają rozumowanie; u nas fragmenty są kodowane w prawdziwym dokumencie). F1 nieznane offline.
   Szanse: mechanizm działa na naszym buildzie 75%, F1 w szumie 60%, uznane za nowe 25–30%.
2. „Hamulec znaczników": po ok. 300 tokenach myślenia ujemny `logit_bias` na słowa nawrotu („wait", „but", „alternatively"…),
   siła rośnie z obłożeniem. Dane: 94 długie przebiegi trzymają 90% takich słów (39,2 vs 10,8 na 1000 tokenów), AUC 0,72 dla
   błędnej odpowiedzi. Zajęte w dużej części (NoWait 2506.08343, AlphaOne, CALM, 2606.00206). Szanse ok. 7%.

Wolne pomiary (potwierdzone drugi raz): kompresja pod współbieżnością; budżet w tokenach i jego zależność od obłożenia; długi
prompt kasujący zysk z kwantyzacji; gdzie idzie czas serwera modelu myślącego na długich dokumentach; brak „Reasoning Shift"
przy równej trafności (myślenie 622 / 663 / 639 tokenów dla 4,8k / 6,4k / 12,6k promptu); pierwszy zegar dla rodziny
„ukryj dokument" na niezmienionym silniku.

Dla innych wątków: ślady pełnego dokumentu nazywają średnio 3,0 pasaże (44% dokumentu); do tokenu 150 / 300 / 500 nazwane
jest 81% / 94% / 98% końcowego zbioru; złota odpowiedź leży w nazwanych pasażach w 94,8% pytań (BM25 przy tych samych tokenach
84,3%). Niesprawdzone: czy dzieci `n_cmpl` dzielą odczyt wspólnych komórek (r3-idle twierdzi z kodu, że nie).

## Część B i notatki: wyniki (policzone 2026-12-24, opisane 2026-12-25)

Część B, 300 NOWYCH pytań (`output/explore/held/`, myślenie, 12 workerów):

| wariant | tokeny promptu | F1 | zmiana vs pełny [95% CI] | myślenie | czas ściany |
|---|---|---|---|---|---|
| pełny | 12 252 | 0,596 | — | 627 | 5269 s |
| 50% | 6201 | 0,616 | +2,0 [−1,0; +4,9] | 740 | 3189 s |
| 25% | 3170 | 0,587 | −0,9 [−5,0; +3,2] | 907 | 2466 s |
| 10% | 1313 | 0,464 | −13,2 [−18,2; −8,0] | 1007 | 2021 s |
| b3000 | 3282 | 0,596 | −0,0 [−3,7; +3,6] | 764 | 2154 s |
| b2000 | 2241 | 0,583 | −1,3 [−5,0; +2,2] | 859 | 2037 s |

- POTWIERDZONE: budżet 3000 tokenów trzyma F1 pełnego dokumentu na nowych pytaniach przy 2,45x krótszym czasie ściany.
- NIE potwierdzone w tej sile: przewaga budżetu nad procentem. b3000 vs 25%: +0,9 pkt (na pytaniach siatki +4,7); próg
  „2000 już traci" też słabszy (−1,3 zamiast −4,9). Mocne skrócenie (10%) traci wyraźnie na obu zbiorach.
- Skracanie znów wydłuża myślenie (627 → 764 → 907 → 1007).

Notatki na zwykłym serwerze, dwa zwykłe żądania, 300 pytań siatki (`output/explore/reread/self*-w*/think/`):

| wariant | F1 | zmiana vs pełny [95% CI] | tokeny notatek | kontekst fazy 2 | myślenie fazy 2 | czas ściany (zimny) | s serwera / pytanie, dokument w cache, k = 1 / 4 / 12 |
|---|---|---|---|---|---|---|---|
| pełny | 0,642 | — | — | 12 598 | 639 | 5556 s | 29,6 / 11,9 / 7,9 |
| b3000 | 0,659 | +1,7 [−1,9; +5,4] | — | 3271 | 709 | 2122 s | 29,3 / 10,1 / 6,4 |
| notatki 150 słów, bez myślenia | 0,634 | −0,8 [−4,1; +2,6] | 142 | 194 | 320 | 3203 s | 18,6 / 5,8 / 3,0 |
| notatki 150 słów, z myśleniem | 0,659 | +1,7 [−1,2; +4,7] | 627 (492 myślenia) | 437 | 304 | 5928 s | 40,4 / 14,8 / 9,2 |
| notatki 300 słów, bez myślenia | 0,629 | −1,3 [−5,2; +2,6] | 202 | 254 | 362 | 3633 s | 22,9 / 7,3 / 3,9 |

- Notatki bez myślenia nie tracą istotnie F1 (przedział obejmuje jednak także −4 pkt, czyli stratę raportowaną przez
  Closed-Book / LookAway), a myślenie na notatkach jest o połowę krótsze (320 vs 639). Dzięki temu wariant jest tańszy od
  pełnego dokumentu nawet przy 1 slocie (18,6 vs 29,6 s), nie tylko pod obciążeniem.
- Notatki z myśleniem: najlepsze F1 (MuSiQue 0,576 vs 0,481), ale faza 1 płaci pełny podatek: drożej niż pełny dokument.
- Na zimno (każdy dokument nowy) przy 12 workerach wygrywa b3000 (2122 s vs 3203 s).

## Prymityw „podzbiór KV" na niezmienionym serwerze: DZIAŁA (2026-12-25)

`scratch/explore/kvsubset/check.py` na osobnym serwerze testowym (Qwen3-0.6B, b12444, `--kv-unified`, `--cache-ram 0`):
- żądanie z `n_cache_reuse: 16` i promptem złożonym z dokładnych ciągów tokenów wybranych fragmentów: 1 token do
  przeliczenia zamiast 754 (bez `n_cache_reuse`: 754); działa też po `save` / `restore` slotu (0,05–0,36 s) i gdy drugi
  slot trzyma ten sam dokument; flaga serwera `--cache-reuse` nie jest potrzebna.
- pułapka: dopasowanie idzie tylko do przodu i tylko dla ciągów ≥ `n_cache_reuse`; jeden krótszy zachowany fragment blokuje
  wszystko po nim (w pierwszej próbie część żądań przeliczała cały podzbiór). Naprawa: krótkie ciągi są pomijane.
- domyślny `--cache-ram` (pamięć promptów w RAM hosta) potrafi sam przywrócić stary stan slotu; w teście wyłączony.
- anegdota (1 pytanie, model 0.6B): podzbiór KV odpowiedział poprawnie tam, gdzie ten sam podzbiór jako tekst i pełny
  dokument się myliły; KV pytania i fragmentów było liczone „z całym dokumentem w polu widzenia".

Test na 8B (tmux `kv`, `logs/kvsubset.sh`, narzędzie `cmd/research/kvsubset`): jedno czytanie dokumentu, zapis slotu, dla
budżetów 3000 / 2000 / 1000 / 0 przywrócenie i myślenie na podzbiorze KV. Te same fragmenty co `embedding-bN`, więc różnica
względem wariantów tekstowych to czysty efekt KV policzonego w pełnym dokumencie. Wyniki: `output/explore/reread/kv-bN/`.

## Runda 3, agent `r3-deadline` (2026-12-25, `scratch/explore/r3-deadline/findings.md`)

MARTWE jako nowa metoda (ok. 5%). Termin myślenia zależny od obciążenia jest opublikowany: LASER (2606.31580, próg wyjścia
i budżet jako funkcja liczby aktywnych żądań), CALM-MAS (APSys 2026, prawdziwy vLLM, tnie budżet nowo przyjętych żądań),
Weir (2612.28028), teoria: Hopp i in. 2007. Niepublikowane: cięcie żądań już biegnących i test przy równej trafności
względem najlepszego stałego budżetu. Ten test zrobiony offline (ok. 0,8 mln przebiegów symulacji, wybór na połowie
problemów, ocena na drugiej) i jest NEGATYWNY:

- Stała polityka sama usuwa kolejkę: wczesne wyjście trzyma 57 s przy obciążeniu 0,95 (bez terminu 360 s) przy trafności
  0,828 vs 0,835; czekanie to 0% opóźnienia do obciążenia 1,1. Nie ma czego skracać regułą kolejkową.
- Ruch równomierny (Poisson): mediana stosunku opóźnień 0,99–1,22 względem najlepszej stałej polityki, czyli brak zysku.
- Ruch z falami: zysk głównie w p95 (mediana −13% do −24%), tylko tam, gdzie stała polityka ma jeszcze kolejkę.
- Cięcie biegnących żądań przegrywa z przełączaniem przy przyjęciu (0 wygranych, 19 przegranych na 31 przy Poissonie).
- Próg nie wynika z prawa kroku: dostrojone progi rozrzucone od 4 do 48.
- Wynik uboczny (pomiar, nie metoda): LASER raportuje 17–38% przy Poissonie względem stałych progów; z najlepszym stałym
  budżetem jako punktem odniesienia wychodzi 0% przy Poissonie i 4–27% przy falach.
- Warte 30 min GPU niezależnie od pomysłu: wymuszona odpowiedź na LongBench (kontekst 3000) po 350 / 500 / 700 tokenach
  myślenia; dolna granica mówi −2,1…−2,8 pkt za 4–8x mniejsze opóźnienie blisko nasycenia.

Podsumowanie rundy 3: cztery obszary, zero wolnych metod z samych pomysłów; jedyny trop z potwierdzonym mechanizmem na
naszym silniku to „ciepły budżet" (podzbiór KV), w teście na 8B.

## „Ciepły budżet" (podzbiór KV) na 8B: ODRZUCONY jako metoda (2026-12-25)

Test: te same 300 pytań, 12 workerów, myślenie; dokument czytany raz, potem dla każdego budżetu przywrócenie slotu i
myślenie na podzbiorze KV (`n_cache_reuse`). Fragmenty te same co w wariantach tekstowych `embedding-bN`.
Analiza: `scratch/explore/kvsubset/result.py`. Czas całości 2 h 56 min.

| budżet | KV | ten sam tekst | KV − tekst (95% CI) | KV − pełny dokument | myślenie KV / tekst |
|---|---|---|---|---|---|
| 3000 | 0,618 | 0,659 | −4,1 [−7,9; −0,4] | −2,4 [−6,4; +1,7] | 811 / 709 |
| 2000 | 0,576 | 0,593 | −1,7 [−5,3; +1,8] | −6,6 [−10,5; −2,6] | 863 / 792 |
| 1000 | 0,523 | 0,530 | −0,7 [−4,4; +3,0] | −11,9 [−16,2; −7,4] | 935 / 885 |
| 0 (samo pytanie) | 0,252 | – | – | −39,0 | 1196 / – |

Reguła ustalona przed testem: sukces, jeśli przy 1000 lub 2000 tokenów KV jest w granicy 3 pkt od pełnego dokumentu
(0,642) i ponad 3 pkt nad tekstem. Wynik: ani jedno, ani drugie.

- KV policzone „z całym dokumentem w polu widzenia" NIE niesie dodatkowej wiedzy: przy 1000 i 2000 wynik jak dla tekstu,
  przy 3000 nawet trochę gorzej (granica szumu) i model myśli o ok. 100 tokenów dłużej. Anegdota z modelu 0.6B
  (1 pytanie) się nie powtórzyła.
- Budżet 0: z samego KV pytania zostaje 0,252, czyli komórki pytania nie „pamiętają" dokumentu.
- Mechanizm działa technicznie: mediana 1 token przeliczony zamiast 1100–3300; ale 17–23 żądań na 300 przeliczyło ponad
  100 tokenów. Po odrzuceniu tych żądań wynik ten sam (−3,7 / −1,4 / −0,2).
- Co zostaje: oszczędność samego czytania podzbioru, 1,69 s → 0,46 s na pytanie przy budżecie 3000, przy ok. 70 s
  generowania. Koszt: zapis slotu 2,4 s, przywrócenie 0,9 s. Czyli zysk znika, chyba że do jednego dokumentu pada wiele
  pytań, a i wtedy to ok. 1 s na pytanie.
- Czasu całkowitego nie porównuję z wariantami tekstowymi: w tym teście inne sloty czytały w tle pełne dokumenty.

Wniosek: to nie jest metoda. Jedyny trop rundy 3 z działającym mechanizmem nie daje zysku w trafności, a zysk w czasie
jest pomijalny. Zgodnie z limitem z planu rundy 3 kończę szukanie metody w obszarze „długi dokument + myślenie".

## Stan po trzech rundach (2026-12-25)

Potwierdzone i wolne (materiał na pracę pomiarową, nie metodę):
1. Prawo kroku: `krok_ms = 36,2 + 0,32·k + 0,619·k·C`, błąd 1,1%; pamięć podręczna prefiksu usuwa tylko czytanie.
2. Reguła ok. 3000 tokenów dla modelu myślącego, potwierdzona na 300 nowych pytaniach (0,596 vs 0,596), z zyskiem
   zależnym od liczby zajętych slotów (1,05x / 1,39x / 1,88x przy 1 / 4 / 12).
3. Negatywne wyniki z wyborem na połowie i oceną na drugiej: dobór skrótu do pytania, kolejka według kontekstu, termin
   myślenia zależny od obciążenia, notatki (jak budżet, drożej na zimno), podzbiór KV (jak tekst).

Sprawdzone pomysły na metodę: 22, żaden nie przeszedł. Nieruszone obszary: pamięć podręczna odpowiedzi dla modeli
myślących, spekulacja pod obciążeniem, „długi prompt kasuje zysk z kwantyzacji wag" (oba ostatnie to pomiary).

## Runda 4: nowy plan (2026-12-25 wieczór)

Powód: promotorka oczekuje nowości dowolnego rodzaju. Trzy rundy sprytnych sztuczek przed serwerem dały 0 z 22, więc
runda 4 nie powtarza tego sposobu szukania. Dwie nogi:

Noga 1, pewna (nowość, która nie jest algorytmem, ale da się jej bronić): spakować to, co już zmierzone.
- prawo kroku na nowej klasie sprzętu i silniku ze slotami oraz poprawka do opublikowanych modeli „ruchu bajtów":
  kwantyzacja KV powinna dawać ok. 2x, zmierzyliśmy +8%. Test czysty w toku (tmux `kvprec`, `logs/kvprec.sh`,
  wynik `output/explore/kvprec.jsonl`, przy okazji pobór mocy GPU co sekundę w `logs/kvprec-power.csv`);
- reguła 3000 tokenów z zyskiem zależnym od obłożenia, potwierdzona na nowych pytaniach;
- „sprawdzian uczciwości": żadna z ok. 20 polityk dobieranych do pytania nie bije najlepszej stałej konfiguracji przy
  równym koszcie serwera, gdy wybór robi się na połowie pytań. Do sprawdzenia, czy to samo wychodzi dla metod już
  zaimplementowanych w benchmarku (kaskada, vCache, router myślenia, cache semantyczny) i czy taki protokół jest wolny.

Noga 2, loteria (metoda): nowe rodzaje ruchu, których nie ruszaliśmy (rozmowy wieloturowe i agenci z narzędziami,
wiele pytań do jednego dokumentu, długie odpowiedzi), bo wszystko dotąd było „jedno pytanie, jedna odpowiedź".

Agenci (brief: `scratch/explore/BRIEF4.md`):

| agent | zakres |
|---|---|
| `r4-workloads` | nowe rodzaje ruchu na silniku ze slotami + model myślący: luki w literaturze, do 3 kandydatów na metodę, tanie testy GPU |
| `r4-realitycheck` | z istniejących wyników metod benchmarku: zysk polityki ponad najlepszą stałą konfigurację przy równym koszcie serwera przy 1 / 4 / 12 slotach; czy taki protokół i wynik są wolne w literaturze |
| `r4-mechanism` | czym fizycznie jest składnik kontekstu w kroku (bajty czy obliczenia), co robi silnik z kwantyzowanym KV, czy pomiar przeczy opublikowanym modelom i czy wynika z tego dźwignia dostępna flagą |

Moja ocena szans: metoda z nogi 2 ok. 10–15%; noga 1 jako obroniona nowość ok. 60–70% po sprawdzeniu literatury.
Limit: to ostatnia runda szukania metody; potem piszemy z tego, co jest.

## Runda 4, agent `r4-realitycheck` (2026-12-25, `scratch/explore/r4-realitycheck/findings.md`)

Teza „polityki dobierane do pytania nie biją najlepszej stałej konfiguracji przy równym koszcie serwera" broni się tylko
w węższej postaci, a większość protokołu jest opublikowana. Koszt serwera w tabelach jest modelowany, nie mierzony.

- TRZYMA się dla polityk, które tylko przesuwają obliczenia (routery myślenia, drabinki, kaskady), ale tylko wobec
  PEŁNEJ granicy stałych konfiguracji (kwantyzacja + budżet myślenia + budżet kontekstu): 8 rodzin, zyski −8…+3 pkt,
  żaden przedział nie leży nad zerem.
- NIE trzyma się wobec zwykłej granicy z dwóch końców: kaskada Q3 → Q8 z myśleniem +1,5 [+0,1; +2,9] przy 12 slotach,
  kaskada 1.7B na GSM8K +4,5 [+2,3; +7,0]. Zysk znika dopiero, gdy do granicy dołożyć np. stały budżet 512 tokenów.
- NIE trzyma się dla cache: vCache +3,3 [+2,8; +3,7] (LmArena) i +3,0 (Classification) nad stałymi progami;
  podpowiedź z cache +13,6 [+7,1; +20,7] na MMLU-Pro przy trafnym sąsiedzie.
- Definicja kosztu zmienia werdykt tylko tam, gdzie konfiguracje różnią się niesionym kontekstem: na krótkich promptach
  różnica do 0,5 pkt; na długich dokumentach kolejność kosztu 10 stałych wariantów prawie się odwraca (korelacja rang
  −0,82 między tokenami a 12 slotami). Budżet 1000 jest droższy od 4500 przy 1 slocie (34,3 s vs 27,1 s) i tańszy przy
  12 (4,9 s vs 7,4 s). Najtańszy wariant w granicy 2 pkt od najlepszego: 4500 przy 1 slocie, 3000 przy 12.
- Szum: trzy powtórki tej samej konfiguracji bez myślenia zmieniają 1,0–1,5% odpowiedzi (GSM8K), 5,2–9,9% (MATH-500),
  4,5–8,1% (MMLU-Pro). Wyrocznia nad 7 budżetami: prawdziwy zapas ok. +0,5 i +1,6 pkt, reszta to szum.
- Literatura: koszt w czasie serwera pod współbieżnością, wybór na połowie, próg szumu i zawyżona wyrocznia są zajęte
  (CRE-Router 2606.27457, 2608.23023, 2606.26836, RouterBench, 2606.30852). Wolne: jedna maszyna ze wspólnym batchem,
  granica stałych konfiguracji mierzona w funkcji zajętych slotów, rodziny inne niż routing modeli.
- Szanse według agenta: ok. 40% jako sekcja artykułu (replikacja + rozszerzenie), 10–15% jako osobny artykuł.
- Tanie testy GPU do domknięcia: prawo kroku dla Q3 i 1.7B (20 min), sondy bez myślenia na nowych pytaniach (10 min),
  embeddingi pod router kNN (2 min); droższy: router z sondami na żywo z ponownym użyciem prefiksu (ok. 5,5 h).

## Runda 4, agent `r4-workloads` (2026-12-25, `scratch/explore/r4-workloads/findings.md`)

Czystej nowej metody nie ma; jeden protokół wart 40 minut GPU, dwie rzeczy to pomiary.

1. „Rozwidlenie slotów" (ok. 13–15% na „nowe i potwierdzone"). Wiele osób pyta o ten sam dokument (albo ma ten sam
   prompt systemowy). Dziś każdy slot trzyma własną kopię i każdy płaci składnik kontekstu. Pomysł: jedno żądanie
   „podkładowe" ze wspólnym prefiksem i `n_cmpl` = liczba wolnych slotów czyta dokument raz, a sloty wskazują te same
   komórki; kolejne pytania idą do tych slotów i liczą tylko końcówkę. Z kodu (nie uruchomione): przy zmiennej
   środowiskowej `LLAMA_KV_ROWS_DISABLE=1` uwaga idzie gęstą maską po całej puli i wspólne komórki byłyby czytane raz
   na krok. Model: krok 137 ms → 51 ms przy 12 slotach (2,7x), pierwszy token dla 12 osób 102 s → 5,5 s.
   Zajęte na poziomie silnika z własnym jądrem (Hydragen, Read Once Answer Many 2611.15130, PAT 2511.22333); wolne:
   ten sam efekt na niezmienionym llama.cpp. Ryzyko: składnik kontekstu może być pracą na zapytanie, nie bajtami.
   Test etapu 0 w kolejce: tmux `fork`, `logs/fork-smoke.sh`, wynik `output/explore/fork-smoke.jsonl`.
   Reguła: odrzucamy, jeśli w gęstej ścieżce krok „fork" przy 12 slotach > 0,67 x krok osobnych kopii.
2. Pomiar: kurs wymiany „czytać ponownie czy pamiętać" w rozmowach wieloturowych względem modelu z „Think or Remember"
   (2611.10982); u nas ranking się odwraca (0,97 / 0,90 / 0,80 zamiast 1,17). Wymaga narzędzia do odtwarzania rozmów.
3. Ustawienie silnika: `--cache-idle-slots` (domyślnie włączone) w pętlach agentów; nie jest tematem badawczym.

Odrzucone przez agenta (15 pomysłów, wszystkie zajęte lub z zyskiem poniżej 0,2 s na turę): tabela w raporcie.

## Precyzja KV a składnik kontekstu: pomiar czysty (2026-12-25, `output/explore/kvprec.jsonl`)

Qwen3-8B Q8_0, `--kv-unified`, 1 / 4 / 12 slotów, pięć długości kontekstu, ten sam skrypt co prawo kroku.

| KV | dopasowane prawo kroku (ms) | średni błąd |
|---|---|---|
| f16 | 36,1 + 0,37·k + 0,611·k·C | 1,4% |
| q8_0 | 36,2 + 0,33·k + 1,586·k·C | 2,5% |
| q4_0 | 34,8 + 0,83·k + 1,447·k·C | 2,9% |

- Prawo dla f16 powtórzyło się po trzech dniach (było 36,2 + 0,32·k + 0,619·k·C).
- Kwantyzacja KV NIE przyspiesza, tylko SPOWALNIA: składnik kontekstu rośnie 2,6x (q8_0) i 2,4x (q4_0). Przy 12 slotach
  i pełnym dokumencie krok 310 ms zamiast 144 ms; przy 1 slocie i krótkim prompcie różnicy nie ma (1,03x).
- Opublikowane modele „ruchu bajtów" przewidują kierunek odwrotny (mniej bajtów KV = szybszy krok). Wcześniejszy pomiar
  „+8%" był bez `--kv-unified` i na innym ruchu; do wyjaśnienia przez agenta `r4-mechanism`.
- Moc GPU podczas generowania jest prawie stała: 35–43 W niezależnie od slotów, kontekstu i typu KV. Energia na token
  to czas razy stała: 1,5–1,8 J przy 1 slocie, 0,15–0,43 J przy 12 (f16). Osobnego „sweet spotu energii" nie ma.
- Błąd organizacyjny: test rozwidlenia slotów czekał 1,5 h na GPU przez błąd w moim skrypcie kolejki (warunek czekania
  łapał proces tmux). Naprawione, test ruszył 17:48 UTC (tmux `fork2`).

## Runda 4, agent `r4-mechanism` (2026-12-25, `scratch/explore/r4-mechanism/findings.md`)

POPRAWKA do wpisu wyżej: spowolnienie przy kwantyzowanym KV NIE jest nowością.
- Składnik kontekstu to ruch bajtów przy przepustowości pamięci (ok. 240 GB/s), nie obliczenia i nie maska po całej puli.
- W b12444 z `--kv-unified` silnik w każdej warstwie każdego kroku przepisuje CAŁĄ pulę KV do f16 (także wolne sloty) i
  dopiero czyta kopię: 373 KB ruchu na komórkę dla q8_0 zamiast 147 KB dla f16. Stąd 2,6x; współczynnik da się
  przewidzieć bez dopasowania (1,555 przewidziane, 1,586 zmierzone; q4_0 1,402 vs 1,447).
- To znany błąd wydajności, naprawiony w llama.cpp 2026-12-01 (b12889 / b12902), opisany publicznie. Wynik „+8%"
  pochodził ze ścieżki bez `--kv-unified`. Zasada praktyczna: nie łączyć kwantyzowanego KV z `--kv-unified` w b12059–b12888.
- Co zostaje dla nas: prawo kroku dla każdego typu KV ze współczynnikiem przewidzianym bez dopasowania i reguła „licz
  bajty przesuwane, nie przechowywane". Sekcja artykułu (ok. 85%), nie nowość sama w sobie (ok. 15%).
- Dźwigni dla niezależnych żądań przy f16 w b12444 nie ma (batch, wątki, flash attention nie ruszają składnika).
  Jedyna: komórki wspólne dla kilku sekwencji.

## Rozwidlenie slotów, etap 0: pierwsze wiersze (2026-12-25, `output/explore/fork-smoke.jsonl`)

12 slotów, jeden dokument 11,5 tys. tokenów, domyślna ścieżka:

| układ | krok | czas do pierwszego tokenu |
|---|---|---|
| 12 własnych kopii, 12 różnych pytań | 125,0 ms | 82,5 s |
| jedno żądanie `n_cmpl`=12 (to samo pytanie, wspólne komórki) | 63,3 ms | 4,4 s |
| „podkład" + 12 różnych pytań | 125,4 ms | 79,7 s |

- Wspólne komórki DZIAŁAJĄ na niezmienionym serwerze: krok 2x krótszy, dokument czytany raz. Obala to wcześniejszą
  notatkę, że dzieci `n_cmpl` czytają wspólne komórki osobno.
- Sztuczka z podkładem NIE działa na niezmienionym serwerze: slot rodzica użył pamięci (27 tokenów doliczonych), ale 11
  slotów-dzieci przeczytało dokument od nowa. Przyczyna w kodzie: `server-context.cpp` przy zwalnianiu slotu-dziecka
  robi `prompt_clear()` („do not keep context of the child slots"). Agent `r4-workloads` tego nie zauważył.
- Wniosek: różne pytania na wspólnych komórkach wymagają zmiany jednej linii silnika. Test z obrazem próbnym
  (`scratch/explore/fork/Dockerfile.fork`, tag `:fork`, główny obraz nietknięty) w kolejce: tmux `forkpatch`,
  `logs/fork-patched.sh`, wynik `output/explore/fork-patched.jsonl`. To wychodzi poza zasadę „silnik bez zmian",
  więc przyjęcie takiej zmiany do repo jest decyzją użytkownika.

Etap 0 dokończony (niezmieniony serwer, krok w ms; „gęsta" = `LLAMA_KV_ROWS_DISABLE=1`):

| slotów | ścieżka | własne kopie | `n_cmpl` (wspólne komórki, to samo pytanie) | podkład + różne pytania |
|---|---|---|---|---|
| 12 | domyślna | 125,0 | 63,3 | 125,4 |
| 12 | gęsta | 130,8 | 47,9 | 130,8 |
| 4 | domyślna | 67,1 | 46,4 | 66,7 |
| 4 | gęsta | 67,2 | 45,2 | 66,6 |
| 1 | obie | 44,4 / 45,1 | 44,4 / 45,3 | 44,5 / 45,1 |

- Gęsta ścieżka czyta wspólne komórki raz: 47,9 ms przy 12 slotach, czyli 2,7x szybciej niż własne kopie i prawie tyle,
  ile jeden slot (44,4 ms). Agent przewidział ok. 49 ms przed pomiarem.
- Gęsta ścieżka bez wspólnych komórek: krok +5%, ale czytanie na zimno dużo wolniejsze (pierwszy token 145 s vs 82 s).
- Podkład + różne pytania: bez zysku w obu ścieżkach (serwer kasuje prompt slotów-dzieci), jak opisano wyżej.

## Rozwidlenie slotów z jedną zmienioną linią silnika: DZIAŁA w teście szybkości (2026-12-25, `output/explore/fork-patched.jsonl`)

Obraz próbny `inferenceoptimizationbench-llama:fork` (`scratch/explore/fork/Dockerfile.fork`): w `server-context.cpp`
usunięty warunek `task->is_child()` przy `prompt_clear()`, czyli sloty-dzieci zachowują prompt po żądaniu `n_cmpl`.
Główny obraz i `Dockerfile` repo nietknięte. Jeden dokument 11,5 tys. tokenów, krok w ms:

| slotów | ścieżka | własne kopie | `n_cmpl`, to samo pytanie | podkład + RÓŻNE pytania | druga runda na tych samych slotach |
|---|---|---|---|---|---|
| 12 | domyślna | 125,5 | 63,5 | 66,0 | 66,2 |
| 12 | gęsta | 130,6 | 48,3 | 50,8 | 50,7 |
| 4 | domyślna | 67,5 | 47,0 | 47,9 | 47,6 |
| 4 | gęsta | 66,7 | 44,6 | 45,2 | 45,4 |

- Różne pytania na wspólnych komórkach: 1,9x (domyślna) i 2,6x (gęsta) szybsze generowanie przy 12 slotach; każde
  żądanie dolicza tylko 23–54 tokeny zamiast 11,5 tys.; pierwszy token po 0,2–0,3 s (plus 4,4 s podkładu) zamiast 83 s.
- Stan ustalony trzyma (druga runda innych pytań na tych samych slotach: te same liczby).
- Nie sprawdzone jeszcze: czy odpowiedzi są tak samo dobre (trafność) i czas całkowity na prawdziwych pytaniach.

Etap 1 w toku (tmux `fork1`, `logs/fork-stage1.sh`, narzędzie `cmd/research/fork`, wyniki `output/explore/fork/<wariant>/`):
LongBench NarrativeQA i QMSum (po kilka–kilkanaście pytań na dokument), myślenie, pytania jednego dokumentu przychodzą
razem. Warianty: `fork-rows` (zmieniony serwer, ścieżka domyślna), `fork-dense` (gęsta), `separate` (niezmieniony
serwer, własne kopie). Reguła: sukces, jeśli czas całkowity wariantu fork ≤ 0,67 x `separate`, a wynik w granicy 3 pkt.
Równolegle agent `r4-forkprior` próbuje obalić nowość (Hydragen, PAT, Read Once Answer Many, vLLM / SGLang).

## Runda 4, agent `r4-forkprior`: rozwidlenie slotów jako METODA jest zajęte (2026-12-25, `scratch/explore/r4-forkprior/findings.md`)

- Wspólny prefiks czytany raz na krok dla różnych kontynuacji: Hydragen (2402.05099), RelayAttention (2402.14808),
  PAT (2511.22333, ASPLOS'26, vLLM online, Qwen3-8B, TPOT −17…−93%), Read Once Answer Many (2611.15130, „wiele pytań,
  jeden dokument", SGLang, offline; na modelach GQA tylko 1,3–1,9x i zysk maleje z długością odpowiedzi).
- W samym llama.cpp: stary serwer dzielił prompt systemowy przez `seq_cp` (2023–2024); PR #30970 (otwarty) dzieli
  komórki między sesjami; PR #32358 „shared-prefix prompt across slots" WŁĄCZONY 2026-12-17, domyślnie przy
  `--kv-unified`. Nasz b12444 jest z 2026-11-16, więc „jedna linia" jest już nieaktualna w nowszych wersjach.
- vLLM miał ścieżkę „czytaj raz" (cascade attention, v0.7.0) i usunął ją w v0.32.0 (problemy numeryczne).
- Szanse według agenta: nowa metoda ok. 5%; nowy pomiar / wkład inżynierski w artykule benchmarkowym ok. 55%.
- Wolne (wąsko): pomiar dwóch poziomów na silniku ze slotami (125 / 66 / 51 ms przy 44 ms dla jednego slotu) z przyczyną
  w kodzie; prawo kroku ze składnikiem „unikalnych komórek" na maszynie z pamięcią zunifikowaną; długie myślenie przy
  wspólnych komórkach; próg „dziel cały dokument czy wybieraj fragmenty" w funkcji liczby pytających (ok. 4).
- Do zrobienia, jeśli idziemy w pomiar: powtórzyć na aktualnym llama.cpp (oczekiwany poziom 66 ms bez żadnej zmiany),
  drugi model lub długość dokumentu. Ścieżka 51 ms opiera się na zmiennej diagnostycznej, która cofa celową zmianę
  silnika i spowalnia czytanie na zimno.

Wniosek: runda 4 nie dała nowej metody. Etap 1 (trafność + czas) zostaje jako pomiar.

## Runda 5: plan (2026-12-25 wieczór)

Decyzja użytkownika: szukamy dalej (mój limit „runda 4 jest ostatnia" uchylony). Wersji llama.cpp nie podnosimy.

Przegląd tego, co mamy (pełny, pisemny robi agent `r5-review`): ok. 40 pomysłów na metodę, 0 nowych i potwierdzonych.
Trzy przyczyny porażek: (1) opublikowane w ostatnich miesiącach, (2) zysk w szumie, (3) silnik już to robi. Stoją
pomiary: prawo kroku (powtórzone, współczynniki przewidziane z bajtów), reguła 3000 tokenów (nowe pytania), granica
stałych konfiguracji zależna od obłożenia, wspólne komórki dokumentu (125 → 66 → 51 ms).

Runda 5 ma trzy tory, każdy z innym sposobem szukania niż dotąd:

| tor | kto | co |
|---|---|---|
| „dziel albo wybieraj" | ja (GPU) + agent `r5-sharevsselect` | jedyna rzecz, której agent od literatury nie znalazł: próg między „wszyscy dzielą cały dokument" a „każdy dostaje własne 3000 tokenów" w funkcji liczby pytających; do tego trzeci wariant: wspólna suma wybranych fragmentów. To połączenie znanych technik z własną regułą i sweet spotem |
| nowe możliwości silników | agent `r5-upstream` | funkcje dodane do llama.cpp / vLLM / SGLang w ostatnich 3 miesiącach, na których nikt nie zdążył zbudować polityki ani artykułu |
| przegląd całości | agent `r5-review` | księga wszystkich pomysłów, lista potwierdzonych faktów z siłą dowodu, sprzeczności w changelogu, niewykorzystane sygnały i dane, co wolno twierdzić w artykule |

GPU: etap 1 (wspólny dokument vs własne kopie, tmux `fork1`) kończy ostatni wariant; etap 2 w kolejce (tmux `fork2b`,
`logs/fork-stage2.sh`): `select-b3000` (własne 3000 tokenów na pytanie, niezmieniony serwer) i `union-b3000` (wspólna
suma fragmentów, obraz próbny). Narzędzie: `cmd/research/fork` (warianty separate / fork / select / union).
Brief dla agentów: `scratch/explore/BRIEF5.md`.

Reguła dla „dziel albo wybieraj" (ustalona przed wynikami): kandydat żyje, jeśli (a) trafność wariantów dzielonych jest
w granicy 3 pkt od wybierania, (b) istnieje liczba pytających, od której dzielenie jest szybsze w czasie całkowitym, i
(c) agent nie znajdzie tej reguły w literaturze.

## Runda 5, agent `r5-sharevsselect` (2026-12-25, `scratch/explore/r5-sharevsselect/findings.md`)

„Dziel albo wybieraj" jako reguła decyzyjna nie jest opublikowana, ale jest za cienka na metodę: ok. 4% jako nowa
metoda, ok. 55% jako zmierzona sekcja w artykule benchmarkowym. Warianty `select` i `union` jeszcze nie skończyły, więc
porównania dzielenia z wybieraniem poniżej pochodzą z modelu, nie z pomiaru.

- Ten sam kształt reguły jest w dwóch pracach o cenach API: Cache-Aware Prompt Compression (2607.15516, próg w liczbie
  pytań i stopniu kompresji) i „Inject or Navigate?" (2607.05764, „ok. siedem powtórzonych pytań"). Prawo kosztu, z
  którego próg wynika w jednej linii, jest w RelayAttention (2402.14808). Nie znaleziono: decyzji według liczby
  jednocześnie pytających ani progu zmierzonego na czasie dekodowania.
- Model z „unikalnymi komórkami" trafia w zmierzony czas: gęsta ścieżka 1,002 (błąd 1,3% na dokument, 41 dokumentów),
  własne kopie 1,015 (3,1%). To mocny wynik walidacyjny prawa kroku na prawdziwych seriach pytań.
- Ścieżka gęsta czyta wspólną część raz przy każdej liczbie pytających 1–12. Ścieżka domyślna jest schodkowa
  (1,1–1,7 odczytu do 8 pytających, ok. 3 przy 9–12) i ma DZIURĘ: przy dokładnie 7 pytających 6,4 odczytu
  [5,75; 6,86], czyli brak zysku (11 odcinków, 9 dokumentów). Przyczyna nieznana.
- Zysk jest mały: przy stosunku dokument / budżet ok. 4 dzielenie bije wybieranie dopiero od ok. 7 pytających, o
  4–16% czasu całkowitego (opóźnienie 10–28% niższe od 5 pytających). Suma fragmentów to już 60–85% dokumentu przy
  4 pytających, więc trzeci wariant nic nie wnosi.
- Trafność etapu 1 (te same prompty, więc różnice to szum): NarrativeQA separate 0,230 / fork-rows 0,245 /
  fork-dense 0,260; QMSum 0,240 / 0,236. 7 z 619 odpowiedzi dobiło do limitu 4096 tokenów i zaburza surowe czasy.
- Słabości wskazane przez agenta: reguła to arytmetyka; czysta ścieżka wymaga zmiennej diagnostycznej; wersja silnika
  sprzed 5 tygodni; „kto ma 6+ jednocześnie pytających o jeden dokument na maszynie z 12 slotami?".
- Proponowany najtańszy test: przemiatanie 2–10 pytających na ścieżce domyślnej (25 min), żeby potwierdzić dziurę przy 7.

Moja wcześniejsza ocena (25–35% na obronioną regułę) była za wysoka; przyjmuję ocenę agenta.

## Runda 5, agent `r5-upstream` (2026-12-25, `scratch/explore/r5-upstream/findings.md`)

Nowej metody NIE MA. Między 2026-08-15 a 2026-12-25 llama.cpp, vLLM i SGLang nie dostały żadnej funkcji serwera, za
którą nie stałby już artykuł: silniki wdrażają literaturę. Benchmark nie musi schodzić z b12444.

Niepublikowane jest węższe: jak jądra tego silnika czytają wiersze, których w jednym kroku chce kilku czytelników.
Trzy kandydaty rangi pomiaru:

1. Prawo kroku z „czynnikiem czytelników" rho(n) (ok. 30% jako sekcja, 8% jako główna nowość): wiersze potrzebne n
   sekwencjom kosztują od 1 do n odczytów zależnie od ścieżki jądra (zmierzone: 1,0 przy 1; 1,15–1,26 przy 4;
   2,7–3,1 przy 12; gęsta ścieżka ok. 1). Jedna krzywa przewiduje zysk z dzielenia prefiksu, szybkość KV czytanego
   bez konwersji i różnicę między ścieżkami. Uwaga: przy dzieleniu wobec własnych 3,2 tys. tokenów sam krok remisuje
   od 4 pytających; zysk bierze się z czytania promptu (czas całkowity 0,81x / 1,02x / 1,45x przy 1 / 4 / 12).
2. Szkice n-gramowe jako przełącznik na poziom „czytaj raz" bez zmiennej diagnostycznej (ok. 10%): z kodu, nie uruchomione.
3. KV kwantyzowane czytane w miejscu jako dźwignia dla niezależnych żądań (ok. 5%); warto zmierzyć niezależnie, bo
   obecne liczby benchmarku dla kwantyzacji KV opisują okno regresji silnika (b12059–b12888).

Odrzucone przez agenta (13): sondy rozwidlane z żywej myśli, wyścig / głosowanie na wspólnych komórkach (długości
myślenia ziaren korelują 0,88–0,90, zysk 5–9%), przyjmowanie według dokumentu, podkład w bramce, nadsubskrypcja puli
KV, podział czasu, reguła dla cache dyskowego, długość szkicu według obciążenia, model decyzyjny jako router, cięcie
myślenia największego slotu, późne dzielenie embeddingów, mniejszy kawałek prefill, tabela między silnikami.

GPU, etap 3 w kolejce po etapie 2 (tmux `stage3`, `logs/stage3.sh`, ok. 1,7 h): krzywa czytelników dla 1–12 sekwencji
na obu ścieżkach (`output/explore/readers.jsonl`; sprawdza też „dziurę przy 7"), KV f16 / q8_0 / q4_0 bez
`--kv-unified` (`kvprec-nounified.jsonl`), szkice na wspólnych komórkach (`spec-share.jsonl`).

## Runda 5, agent `r5-review`: przegląd całości (2026-12-25, `scratch/explore/r5-review/findings.md`, 493 linie)

Księga: 171 pomysłów (z wariantami ponad 200), ZERO nowych i potwierdzonych metod. Podział: martwe w danych 60,
opublikowane 40, w szumie 26, „nie na artykuł" 18, otwarte i nietestowane 18, silnik już to robi 5, potwierdzone 4
(wszystkie cztery to pomiary). Agent przeliczył z surowych wierszy wszystkie główne liczby i się zgadzają.

Errata do wcześniejszych wpisów tego changelogu (stan obowiązujący):
- „Składnik kontekstu to nie ruch bajtów": BŁĄD. To ruch bajtów przy ok. 240 GB/s; liczyć bajty przesuwane, nie przechowywane.
- „Kwantyzacja KV nie przyspiesza": zależy od ścieżki. Bez `--kv-unified` ok. remis (jeden słaby pomiar); z nim na
  b12444 składnik kontekstu 2,4–2,6x większy (regresja naprawiona 2026-12-01).
- „Dzieci `n_cmpl` czytają wspólne komórki osobno": obalone pomiarem (63 vs 125 ms).
- „Budżet bije procent": nie powtórzyło się (+4,7 na siatce, +0,9 na nowych pytaniach). Poprawione w `ideas/reread-tax.md`.
- Stare prawo kroku (35,8 / 0,87 / 1,14) było dopasowane na średnich z czytaniem promptów innych slotów i bez
  `--kv-unified`; raporty rundy 2 liczą nim sekundy GPU (koszt kontekstu ok. 1,85x za wysoki). Ich werdykty o
  trafności stoją, przeliczniki sekund GPU nie. „Prawo łamie się przy 40 slotach" dotyczy starego prawa.
- „Efekt rośnie z liczbą slotów" nie jest nasz (Aladdin, CoMem).
- Nowe: „kontynuacja lepsza niż restart" jest nieistotna po grupowaniu po zadaniu; „brak wydłużenia myślenia przy
  równej trafności" nie trzyma się na nowych pytaniach (+113 i +137 tokenów); `--kv-unified` jest szybsze tylko w
  dekodowaniu, a czytanie na zimno 12 długich promptów trwa 113 s vs 74,5 s; „+3,3 vCache" liczone na zaszumionych
  etykietach; `goal.md` wciąż opisuje martwą „bramkę z cache" jako nowość.

Co wolno twierdzić (nowe według raportów): kompresja promptu pod współbieżnością z odwróceniem (odwrócenie
modelowane), reguła 3000 tokenów na nowych pytaniach, najtańsza stała konfiguracja zależna od obłożenia (koszt
modelowany), długi prompt kasuje zysk z kwantyzacji wag (+9% vs +39%), prawo kroku ze współczynnikiem przewidzianym bez
dopasowania dla trzech typów KV, dwa poziomy dzielenia prefiksu w llama.cpp, negatywne wyniki na odłożonych pytaniach,
ogon myślenia (pytania z myśleniem > 700 tokenów: F1 0,305 vs 0,748 i 75% tokenów myślenia, także na nowych pytaniach).
Czego NIE twierdzić: lista w sekcji 5 raportu.

Niewykorzystane pary faktów (agent): stały limit myślenia na kontekście 3000 (szacunek offline dla limitu 700: tokeny
myślenia 0,60x, F1 od −2,9 do +0,1); „najpierw utnij, potem kwantyzuj" (trafność Q4 z myśleniem nigdy nie zmierzona);
notatki w teście wielu pytających; układ KV dla zimnych serii.

Rekomendacja agenta: pisać pracę pomiarową; żadnych kolejnych routerów, drabinek, kaskad, głosowań ani reguł kolejki
dla pojedynczych pytań.

GPU, etap 4 w kolejce po etapie 3 (tmux `stage4`, `logs/stage4.sh`, ok. 5 h, noc): limit myślenia 350 / 500 / 700 na
kontekście 3000 (siatka i nowe pytania; nowa flaga `-think-budget` w `cmd/bench/promptcompress`), warianty bez myślenia
i notatki na nowych pytaniach, pełny / 3000 / 1000 przy 1 i 4 workerach (zegar zamiast modelu), Q4_K_M na kontekście
3000 i pełnym. Wyniki: `output/explore/{cap*,held-cap*,held,w1,w4,q4}/`.

## „Dziel albo wybieraj": wyniki zegarem, etap 1 i wariant `select` (2026-12-25 21:50 UTC)

NarrativeQA (9 dokumentów, 85 pytań) + QMSum (32 dokumenty, 182 pytania), myślenie, pytania jednego dokumentu naraz.
Analiza: `scratch/explore/r5-sharevsselect/score.py`. Przedziały: bootstrap po dokumentach.

| wariant | F1 (oba zadania) | czas NarrativeQA | czas QMSum | średnie opóźnienie N / Q |
|---|---|---|---|---|
| `separate` (dziś: własne kopie) | 0,238 | 2105 s | 3018 s | 153 s / 83 s |
| `fork-rows` (wspólny dokument, ścieżka domyślna) | 0,242 | 1112 s | 1260 s | 52 s / 30 s |
| `fork-dense` (wspólny dokument, „czytaj raz") | 0,244 | 798 s | 1311 s | 36 s / 27 s |
| `select-b3000` (własne 3000 tokenów na pytanie) | 0,227 | 1074 s | 1382 s | 67 s / 34 s |

- Dzielenie wobec dzisiejszego zachowania: czas 0,53x / 0,42x, trafność bez zmian (+0,4 [−0,7; +1,7]).
- Wybieranie wobec dzisiejszego zachowania: czas 0,51x / 0,46x, trafność −1,1 [−2,3; +0,2]; na NarrativeQA −3,1
  [−5,8; −0,6] względem wariantów z pełnym dokumentem. Reguła 3000 tokenów jest tu na granicy.
- Dzielenie wobec wybierania: czas 1,04x / 0,91x (domyślna) i 0,74x / 0,95x (gęsta); trafność +1,5 [+0,4; +2,6]
  i +1,7 [+0,4; +3,0] na korzyść dzielenia. Czyli remis w czasie i mała przewaga w trafności; wyniki F1 są niskie
  (ok. 0,24), więc te punkty to luźna miara.
- Model kosztu z prawdziwymi długościami odpowiedzi: zmierzone / model 1,00 (gęsta), 1,03 (własne kopie),
  1,06–1,07 (domyślna i wybieranie).
- „Dziura przy 7" na ścieżce domyślnej widoczna w danych (krok 88 ms przy 7 aktywnych, 51–55 ms przy 6 i 8).
- Wariant `union` w toku.

## Runda 5: wyniki nocnych pomiarów (2026-12-26; skrypty `scratch/explore/r5-night/stage3.py`, `stage4.py`)

Wszystkie kolejki skończone (etap 2: 22:25, etap 3: 23:14, etap 4: 06:52 UTC). Nowej metody nie ma; to pomiary zegarem.

1. Wariant `union-b3000` (wspólna suma fragmentów): F1 0,237 / 0,241, czas 952 s / 1352 s. Jak pozostałe dwa sposoby
   (dzielenie 1112 / 1260, wybieranie 1074 / 1382). Trzeci wariant nic nie wnosi.

2. Limit myślenia na kontekście 3000 tokenów (wymuszona odpowiedź), 600 pytań łącznie, względem braku limitu:

   | limit | F1 | różnica | myślenie | średnie opóźnienie |
   |---|---|---|---|---|
   | brak | 0,628 | – | 737 | 74,0 s |
   | 700 | 0,593 | −3,5 [−5,5; −1,6] | 426 | 51,2 s |
   | 500 | 0,590 | −3,8 [−5,7; −1,9] | 361 | 46,8 s |
   | 350 | 0,597 | −3,1 [−5,3; −1,0] | 294 | 41,6 s |

   Limit kosztuje ok. 3 pkt niezależnie od tego, czy to 350, czy 700 tokenów, i skraca opóźnienie 1,45–1,78x. Na samych
   nowych pytaniach strata jest mniejsza i nieistotna (−0,8 … −2,3). Szacunek offline (−2,9 … +0,1 dla 700) był za
   optymistyczny. Technika znana; to punkt na granicy stałych konfiguracji.

3. Notatki (`self-w150`) na nowych pytaniach: F1 0,582 wobec 0,596 pełnego dokumentu (−1,4 [−4,9; +2,2]), myślenie 377
   zamiast 764 tokenów. Wynik z siatki się powtórzył. Na zimno przy 12 workerach wolniejsze niż budżet 3000
   (3223 s vs 2154 s), jak poprzednio.

4. Bez myślenia, nowe pytania: budżet 3000 +0,7 [−2,8; +4,2], 25% −0,2, 10% −7,0 [−11,4; −2,6] względem pełnego
   dokumentu. Zysk z myślenia +14,4 [+9,2; +19,7] (powtórzony).

5. Wagi Q4_K_M z myśleniem (siatka): pełny dokument 0,641 (−0,1 wobec Q8), budżet 3000 0,622 (−3,7 [−6,9; −0,7] wobec
   Q8 z budżetem 3000; −2,0 [−5,4; +1,6] wobec Q8 z pełnym dokumentem). Czas przy 12 workerach: Q8 pełny 5556 s,
   Q4 pełny 4869 s (1,14x), Q8 + 3000 2122 s, Q4 + 3000 1723 s (1,23x; łącznie 3,2x wobec Q8 pełnego). „Długi prompt
   kasuje zysk z kwantyzacji wag" widać zegarem: +14% przy pełnym dokumencie, +23% przy 3000 tokenów.

6. Zegar przy 1 i 4 workerach (48 pytań, jeden przebieg): budżet 3000 wobec pełnego dokumentu 1,11x przy 1 workerze i
   1,31x przy 4 (model: 1,05x i 1,39x); budżet 1000: 1,07x i 1,39x. „Odwrócenia" (wolniej przy 1 slocie) zegar nie
   pokazał; zostaje wynikiem modelu, nie twierdzić bez większej próby.

7. Krzywa czytelników wspólnych komórek (`n_cmpl`, dokument 11,5 tys.): ścieżka domyślna 44 / 44 / 46 / 47 / 50 / 51
   / 88 / 51 / 62 / 63 / 63 / 64 ms dla 1…12 sekwencji, czyli schodki (ok. 1,0–1,2 odczytu do 4, ok. 1,6 przy 5–8,
   ok. 3,1 przy 9–12) i DZIURA przy 7 (6,9 odczytu) POTWIERDZONA; przy dokumencie 5,7 tys. dziura jest łagodna
   (46 ms wobec 44–45). Ścieżka gęsta: 44–49 ms, jeden odczyt przy każdej liczbie.

8. KV kwantyzowane BEZ `--kv-unified` (czytane w miejscu): prawo kroku f16 35,8 + 0,43·k + 0,684·k·C; q8_0 …
   0,472·k·C; q4_0 … 0,384·k·C. Przy 12 slotach i pełnym dokumencie krok 156,5 → 122,8 → 107,1 ms. Czyli tutaj
   kwantyzacja KV PRZYSPIESZA dekodowanie (1,27x i 1,46x), a q4_0 bez unifikacji jest 1,35x szybsze od dotychczas
   najlepszego układu (f16 z unifikacją, 144 ms) i czyta zimne prompty szybciej (76 s vs 114 s). To dźwignia dla
   niezależnych żądań na b12444; trafność z myśleniem przy KV q4_0 na długich dokumentach niezmierzona. Sam efekt
   „mniej bajtów KV czytanych w miejscu = szybciej" jest opublikowany (GAAC 2610.38210).

9. Szkice n-gramowe na wspólnych komórkach: +22% (12 sekwencji) i +31% (4) tokenów na sekundę dla identycznych
   promptów dzięki przyjętym szkicom (ok. 27%), ale krok nie spada do poziomu „czytaj raz" (67 ms), więc hipoteza
   „szkice jako przełącznik" odrzucona. Jeden przebieg.

# Pętla v2 (od 2026-12-26)

Krok 0 (czytanie projektu) zrobiony. Uwaga uboczna: serwer embeddingów odrzuca fragmenty dłuższe niż 2048 tokenów, a
`ScoreEmbedding` pomija ten błąd po cichu; dotyczy 2 z 600 dokumentów, więc wcześniejszych wyników to nie zmienia.

## Runda 1: „drugie spojrzenie przy limicie myślenia" - odpada (offline)

Myślenie dobija do limitu -> jego treść jest zapytaniem -> nowe fragmenty -> odpowiedź bez myślenia. Literatura: części
zajęte, wolny tylko moment uruchomienia. Test offline na 107 obciętych pytaniach: złota odpowiedź w kontekście 68,2%;
z 1500 nowymi tokenami wg pytania 73,8%; wg śladu myślenia 78,5%. Górne oszacowanie zysku +1,7 pkt na całości wobec
potrzebnych ok. 2,6. Wpis w `failedcompositions.md`.

## Runda 2: „najpierw przytnij, potem spekuluj" - zajęte

TurboSpec (2406.14066) ma to samo prawo kroku i dobór długości szkicu; AsymSpec (2608.26004) nazywa złożenie trywialnym.
Wpis w `occupiedideas.md`.

## Runda 3: „cytuj, potem odpowiedz" (rozumowanie tanie do spekulacji)

Pomysł: bez myślenia model najpierw przepisuje dosłownie potrzebne zdania, potem odpowiada; przepisywane tokeny zgaduje
z promptu `ngram-simple`, więc koszt liczy się w krokach, nie w tokenach. Oś: trafność przy równym czasie serwera.
Fakt: powtórka offline daje 1,4-1,6 słowa na krok nawet na zwykłym myśleniu nad dokumentem (na GSM8K 1,0x).
Literatura: zasada opublikowana dla naprawy kodu (QiMeng-PRepair 2604.05963), dla pytań do dokumentu wolna w wąskiej wersji.

Kryteria testu dymnego (zapisane PRZED liczbami): siatka 300 pytań, kontekst 3000, bez myślenia, dwa ramiona: odpowiedź
wprost i cytaty. Przechodzi, gdy (a) cytaty - wprost >= +5 pkt F1 i przedział 95% powyżej zera, (b) powtórka szkiców daje
>= 2 słowa na krok, (c) punkt leży >= 3 pkt nad linią „wprost - limit 350" przy równej liczbie kroków. Inaczej odpada.

Wynik (300 pytań siatki): wprost 0,508, cytaty 0,542 (+3,4 [-0,3; +7,2]), limit 350 0,620, bez limitu 0,659. Cytaty 143
tokeny w ok. 41 krokach (3,5 słowa na krok, powtórka offline). Nad linią stałych konfiguracji +2,2 [-1,4; +5,8]. Warunki
(a) i (c) niespełnione -> odpada, wpis w `failedcompositions.md`. Zostaje fakt: wskazanie dowodów kosztuje ok. 41 kroków.

## Runda 4: cytaty jako wskaźniki, potem myślenie na wąskim kontekście

Pomysł: wyszukiwanie do 3000 tokenów -> model bez myślenia cytuje potrzebne zdania (tanie szkice) -> bramka zamienia
cytaty na fragmenty źródłowe z sąsiadami -> myślenie tylko na nich. Oś: czas serwera przy równej trafności.
Fakty: notatki z pełnego dokumentu skracały myślenie do 320 tokenów (F1 0,634), ale kosztowały zimne czytanie całości.
Offline (243 pytania, gdzie odpowiedź jest w 3000 tokenów): fragmenty wskazane cytatami trzymają ją w 76,5% przy 422
tokenach, wyszukiwanie tej samej wielkości w 53,9%; z sąsiadami 84,4% wobec 74,5% przy 909 tokenach.

Kryteria (PRZED liczbami): ramiona `q` (same cytaty) i `n` (fragmenty z sąsiadami), 300 pytań siatki, myślenie bez
limitu. Koszt w sekundach serwera z prawa kroku przy 12 slotach, cytowanie liczone bez szkiców i ze szkicami (powtórka).
Przechodzi, gdy któreś ramię leży >= 3 pkt nad linią „limit 350 - bez limitu" przy równym koszcie i przedział 95% jest
powyżej zera. Najpierw literatura.

Wynik: zajęte, bez testu na GPU. ParSer (2609.06702): czytelnicy bez myślenia zwracają dosłowne cytaty, model myślący
widzi tylko je, także bez treningu i z pomiarem przy 1/16/32 równoległych. Wpis w `occupiedideas.md`.

## Runda 5: „potwierdź i skończ" na dokumentach (stop, gdy ślad myślenia dojdzie do odpowiedzi bez myślenia)

Pomysł: odpowiedź bez myślenia (ok. 7 tokenów, ten sam przeczytany prompt), potem myślenie; gdy tekst myślenia sam
stwierdzi tę odpowiedź, przerwij i ją podaj. Na krótkich zadaniach odpadło (kaskada zgodności tańsza), na dokumentach
nieliczone. Fakt: złota odpowiedź pada w śladzie w medianie przy tokenie 149, a myślenie trwa średnio ok. 710.
Oś: czas przy równej trafności. Test: symulacja na zapisanych śladach, kontekst 3000.

Kryteria (PRZED liczbami): reguła wybrana na siatce (300), oceniona na świeżych (300). Przechodzi do literatury i GPU,
gdy na świeżych leży >= 3 pkt nad linią stałych konfiguracji (wprost, limit 350 / 500 / 700, bez limitu) przy równej
liczbie tokenów i przedział 95% jest powyżej zera. Inaczej odpada.

Wynik: najlepsza reguła (zdanie ze słowem „answer" + limit 350) siatka +0,6 [-0,7; +1,8], świeże +1,1 [+0,2; +1,9] pkt nad
linią; luźniejsze reguły -2 do -6. Próg 3 pkt niespełniony -> odpada, wpis w `failedcompositions.md`.

## Runda 6: tryb bez myślenia uczony w prompcie na skrótach własnego myślenia

Pomysł: kilka własnych śladów myślenia (z innych pytań, wybranych bez etykiet: krótkie i zgodne między przebiegami) model
skraca do 2-3 kroków; te przykłady są stałym prefiksem w pamięci podręcznej, a model odpowiada BEZ myślenia, naśladując
krótkie rozumowanie. Oś: czas serwera przy trafności limitu 350. Fakt: przy 12 slotach i 3000 tokenów czytanie kosztuje
ok. 2,2 s serwera, a token ok. 5,6 ms, więc 80 tokenów zamiast 327 to ok. 2,65 s wobec 4,0 s (z prawa kroku, nie z zegara).
Najpierw literatura.

Literatura: części zajęte (2608.00437 własne ślady -> stały prompt trybu bez myślenia; 2608.21265 skróty śladów i rachunek
czytanie/generowanie; Chain of Draft 2502.18600; COSP 2305.14106). Wolne wąsko: własne skróty bez etykiet w trybie bez
myślenia na pytaniach wieloskokowych wobec pełnej linii limitów. Liczby z literatury raczej przeciw.

Kryteria testu dymnego rundy 6 (PRZED liczbami): siatka 300, przykłady z pytań świeżych, ramiona `cot0` (sama prośba o
krótkie kroki) i `cotd` (z przykładami). Koszt = czytanie + tokeny z prawa kroku przy 12 slotach. Przechodzi, gdy `cotd`
leży >= 3 pkt nad linią stałych konfiguracji przy równym koszcie z przedziałem 95% powyżej zera ORAZ `cotd` - `cot0` >= 2
pkt. Gdy działa samo `cot0`, to jest znane zwięzłe rozumowanie, a nie nasza metoda.

## Runda 7: szerokość zamiast głębokości na wspólnych komórkach

Pomysł: `n_cmpl` na niezmienionym serwerze współdzieli prompt między k próbkami, więc k krótkich odpowiedzi bez myślenia
i głos kosztują jedno czytanie i dzielony odczyt KV. Oś: trafność przy równym czasie. Najpierw literatura.

Wynik: zajęte, bez testu. Kinetics (2506.05333) ma rachunek wspólnego odczytu promptu, NoThinking (2504.09858) głos
krótkich odpowiedzi bez myślenia. Wpis w `occupiedideas.md`.

## Wynik rundy 6 i korekta linii odniesienia

Siatka 300, kontekst 3000 (F1 / tokeny / s serwera z modelu): wprost 0,509 / 7 / 2,24; `cot0` 0,624 / 50 / 2,47; `cotd`
0,635 / 49 / 2,48; limit 350 0,620 / 327 / 3,98; bez limitu 0,659 / 722 / 6,14. `cotd` - `cot0` +1,1 [-1,7; +4,2] < 2 pkt ->
runda 6 odpada, wpis w `failedcompositions.md`.

KOREKTA: dotychczasowa „pełna" linia stałych konfiguracji nie miała krótkiego rozumowania bez myślenia. Jedno zdanie w
prompcie leży +10,0 [+6,1; +14,1] pkt nad nią i dorównuje limitowi 350 przy 6,5 raza mniejszej liczbie tokenów. Zegar:
średnie opóźnienie 21,9 s wobec 42,0 s przy 12 pracownikach (osobne przebiegi). To znana technika, ale od teraz każdy test
musi ją mieć w linii odniesienia. Przewaga myślenia nad brakiem myślenia (+14 pkt) dotyczyła odpowiedzi WPROST.
Do potwierdzenia na świeżych pytaniach (skrypt `logs/r8-base.sh`), razem z `cot0` na 1000 i 2000 tokenach siatki.

## Runda 8: czytanie na raty

Fakt: przy krótkim rozumowaniu ok. 90% kosztu to czytanie 3000 tokenów, a w 19% pytań tych 3000 tokenów nie zawiera odpowiedzi.
Pomysł: przeczytaj ok. 1000 tokenów, napisz jeden krótki krok (co wiem, czego brakuje), krok jest zapytaniem o następną
porcję, porcje są tylko DOKLEJANE, więc pamięć podręczna prefiksu liczy każdy token raz; koniec, gdy model poda odpowiedź.
Oś: czas (mniej czytania) i trafność (drugi skok wyszukiwania). Najpierw literatura (IRCoT, Search-o1, FLARE).

Literatura rundy 8: mechanizm prawie zajęty. PECAN (2410.04790) dokleja węzły, aż model powie „dość", i liczy stany raz;
TASR (2606.13814) po akapicie na rundę z pamięcią prefiksu; IRCoT (2212.10509) krok jako zapytanie. Wolne: wielkość porcji
i próg stopu z ceny czytania do pisania oraz pomiar przy równym czasie serwera. Przeciw: małe modele źle oceniają, kiedy
przestać (2502.01025).

Kryteria testu dymnego (PRZED liczbami): siatka 300, porcje 1000 + 700 + 700 + 700, najwyżej 4 rundy, bez myślenia. Koszt =
tokeny niewzięte z pamięci + tokeny pisane, prawo kroku przy 12 slotach. Linia odniesienia: krótkie kroki na 1000 / 2000 /
3000, limity 350 / 500 / 700, pełne myślenie. Przechodzi, gdy (a) >= 3 pkt nad linią przy równym koszcie, przedział 95%
powyżej zera, albo (b) koszt <= 0,85 krótkich kroków na 3000 przy różnicy F1 nie gorszej niż -1 pkt. Odpada też, gdy > 40%
odpowiedzi pada, zanim złota odpowiedź jest w kontekście.

Uzupełnienie linii odniesienia (300 świeżych pytań, 3000 tokenów): krótkie kroki bez myślenia 0,574 przy 54 tokenach; wprost
0,460 (+11,4 [+7,0; +15,9]); limit 350 0,573 (+0,1 [-3,0; +3,4]) przy 312; limit 700 0,587 (-1,3 [-4,4; +1,9]); pełne
myślenie 0,596 (-2,2 [-5,4; +0,9]) przy 781. Korekta potwierdzona na drugim zbiorze: krótkie kroki dorównują limitom 350-700,
koszt z modelu 2,52 s wobec 3,87-4,66 s i 6,39 s. Siatka, krótkie kroki na mniejszym kontekście: 1000 tokenów 0,538
(-8,6 [-12,8; -4,4]), 2000 tokenów 0,593 (-3,2 [-7,0; +0,8]), 3000 tokenów 0,624.

Wynik testu dymnego rundy 8 (siatka 300): na raty F1 0,608 przy 1,40 s z modelu; krótkie kroki 1000 / 2000 / 3000: 0,538 /
0,593 / 0,624 przy 1,01 / 1,76 / 2,49 s. Nad linią +4,1 [+0,2; +7,5]; koszt 0,56 [0,53; 0,60] krótkich kroków na 3000 przy
-1,7 [-5,3; +2,2] pkt. Rundy 1/2/3/4: 229/39/10/22. 19% odpowiedzi pada bez złotej odpowiedzi w przeczytanym tekście. Warunek
(a) spełniony, (b) nie (-1,7 < -1) -> przechodzi. Zastrzeżenia: koszt z modelu, dolny kraniec tuż nad zerem, porcje wzięte z
głowy (1000 + 700), a nie z ceny czytania.

Pełny przebieg (kryteria PRZED liczbami): 300 świeżych pytań, ustawienia bez zmian, 12 pracowników, każde ramię osobno, pół
pytań w kolejności ramion A..F, pół F..A, w prompcie znacznik ramienia, żeby pamięć prefiksu nie mieszała ramion. Ramiona:
`inst`; `instq` (następna porcja wg samego pytania, czyli kontrola w stylu TASR); krótkie kroki na 1000 / 1500 / 2000 / 3000.
Koszt = zegar (opóźnienie / 12). Potwierdza, gdy `inst` leży >= 3 pkt nad linią krótkich kroków przy równym czasie z przedziałem
95% powyżej zera. Własny element (krok jako zapytanie) liczy się tylko, gdy `inst` jest lepsze od `instq`.

Wynik pełnego przebiegu rundy 8 (300 świeżych, zegar): na raty F1 0,542 przy 1,07 s; krótkie kroki 1000 / 1500 / 2000 / 3000:
0,497 / 0,529 / 0,536 / 0,589 przy 0,68 / 0,91 / 1,19 / 1,72 s. Nad linią +0,1 [-4,3; +3,8] -> NIE potwierdzone, wpis w
`failedcompositions.md`. Krok jako zapytanie wobec samego pytania +1,1 [-2,3; +4,4]. Zysk z siatki (+4,1) był szumem na
granicy. Przyczyna: 24% odpowiedzi pada bez potrzebnego tekstu. Zegar jest ok. 1,45 raza szybszy od modelu przy krótkich
odpowiedziach (stała 1500 tokenów/s czytania była za niska dla promptów 1-3 tys.).

Decyzja właściciela (2026-12-26): progi 3 pkt i 10-15% są wskazówką, nie bramką; zasada szumu zostaje (zapisane w CLAUDE.md).

## Runda 9: stop w punkcie stałym wyszukiwania

Pomysł: o końcu czytania decyduje wyszukiwarka, nie model. Po krótkiej odpowiedzi osadź (pytanie + kroki + odpowiedź) i
uszereguj fragmenty; jeśli najlepsze są już przeczytane, koniec; jeśli nie, doklej nieprzeczytane i zapytaj znowu. Koszt
decyzji to jedno osadzenie, bez wywołania modelu. Fakt: runda 8 przegrywa na przedwczesnym stopie, a dodatkowa porcja działa.

Kryteria etapu offline (PRZED liczbami), siatka, pierwsza runda z `inst.jsonl`, pytania z odpowiedzią po 1. porcji i złotą
odpowiedzią w dokumencie: sygnał rozpoznaje brak złotej odpowiedzi w przeczytanym tekście z AUC >= 0,70, a przy wyzwoleniu
na <= 40% pytań łapie >= 60% braków. Inaczej odpada przed literaturą i GPU.

Wynik (203 pytania, 42 braki): najlepszy sygnał AUC 0,710 i 57% złapanych braków, wariant „sama odpowiedź" 0,707 i 60%, reszta
0,59-0,69. Na granicy, i to po wyborze z siedmiu; szacowany zysk ok. +2,4 pkt za 0,25 s wobec ok. +1,8 pkt za zwykłe dłuższe
czytanie -> odpada bez GPU, wpis w `failedcompositions.md`. Zostaje fakt: następne 700 tokenów wg pytania + kroków + odpowiedzi
zawiera brakującą odpowiedź w 71% braków, wg samego pytania w 33%.

## Runda 10: drugi skok w samym wyszukiwaniu, bez modelu językowego

Pomysł: osadź (pytanie + każdy z K najlepszych fragmentów) i część budżetu oddaj fragmentom bliskim tym zapytaniom. Koszt to
kilka osadzeń, czytanie spada. Oś: czas serwera przy trafności krótkich kroków na 3000 (cel: 1500 tokenów, zegar 0,91 zamiast
1,72 s). Kontrole: samo pytanie, pytanie + BM25, fragmenty z tytułem dokumentu.

Kryteria etapu offline (PRZED liczbami): wariant wybrany na siatce, sprawdzony na świeżych; odsetek pytań ze złotą odpowiedzią
w tekście przy 1500 tokenach nie gorszy niż samo pytanie przy 3000 minus 2 pkt, i lepszy od najlepszej kontroli przy 1500 o
>= 3 pkt. Wtedy literatura i GPU, inaczej odpada.

Wynik rundy 10 (269 pytań siatki / 261 świeżych, złota odpowiedź w 1500 tokenach): samo pytanie 0,803 / 0,739; najlepszy
drugi skok 0,810 / 0,762; pytanie + BM25 0,803 / 0,755; z tytułem 0,747 (siatka); samo pytanie na 3000 tokenów 0,903 / 0,874.
Oba warunki niespełnione -> odpada bez GPU, wpis w `failedcompositions.md`.

## Stan po 10 rundach pętli v2 (2026-12-26)

Zajęte 3 (rundy 2, 4, 7), odpadły 7 (rundy 1, 3, 5, 6, 8, 9, 10), metody brak. Najcenniejszy wynik: krótkie kroki bez
myślenia dorównują limitom myślenia 350-700 na dwóch zbiorach; każda metoda musi teraz bić tę linię. Surowe wiersze:
`output/explore/loop2/`.

# Rundy 11-20: wiele pytań do jednego dokumentu (od 2026-12-26, zgoda właściciela)

Fakt wyjściowy: przy krótkich krokach ok. 90% kosztu to czytanie, a dokument w pamięci prefiksu czyta się raz.

## Runda 11: leniwe czytanie (kontekst slotu rośnie o nieprzeczytane fragmenty)

Pomysł: kolejne pytania do dokumentu idą na ten sam slot; dla każdego wyszukiwarka wskazuje ok. 3000 tokenów, a doklejane są
tylko fragmenty, których w slocie jeszcze nie ma. Przeczytane tokeny <= min(m x 3000, dokument), bez znajomości liczby pytań
m. Oś: czas przy równej trafności wobec lepszego z dwojga: „cały dokument raz" i „3000 na pytanie". Najpierw literatura,
równolegle symulacja przeczytanych tokenów bez GPU.

## Runda 12: próba na dokumencie

Pomysł: decyzje na poziomie pytania zawsze przegrywały z szumem; dokument ma wiele pytań, więc pierwsze 2-3 pytania (krótkie
kroki i myślenie) mogą wybrać tryb dla reszty. Wymaga, żeby zysk z myślenia był wspólny dla pytań jednego dokumentu.

## Runda 13: notatki rosnące z pytań

Pomysł: krótkie kroki z poprzednich odpowiedzi to gęste fakty (ok. 15 tokenów wobec 130 we fragmencie); następne pytanie
wyszukuje także wśród nich, więc wystarcza mniejszy kontekst.

Zbiór: QuALITY v1.0.1 (dev 115 dokumentów, 2086 pytań; train 150 / 2523; ok. 6,2 tys. tokenów i 18 pytań wyboru na dokument),
`datasets/nyu-mll/quality/`. Linia odniesienia (pomiar, nie test pomysłu): 40 dokumentów dev, wszystkie pytania, dokument
przypięty do slotu, pytania po kolei, 12 dokumentów naraz; ramiona: cały dokument wprost / krótkie kroki / myślenie, oraz krótkie
kroki na 1500 i 3000 wyszukanych tokenów. Decyzje na dev, potwierdzenie na train.

Wynik rundy 11: zajęte, bez testu na GPU. ContextPilot (2511.03475) dokleja tylko nieprzeczytane fragmenty, LazySweep (2612.28038) ma
regułę resetu. Symulacja (model kosztu, 40 dokumentów QuALITY, porcja 1500): 17 / 32 / 18 / 2% taniej od lepszego z „cały dokument
raz" i „osobno na pytanie" przy 2 / 4 / 8 / 18 pytaniach. Wpis w `occupiedideas.md`.

Wynik rundy 13: zajęte, bez testu. Thought-Retriever (2604.12231) wyszukuje w mieszance fragmentów i myśli z poprzednich pytań.
Wpis w `occupiedideas.md`.

Literatura rundy 12: wolne wąsko (tryb myślenia wybierany na dokument z 2-3 par próbnych, bez etykiet); składniki znane: Smoothie
(2412.04692), LOTUS (2407.11418), CSV (2603.04799). Test offline na `quality.jsonl`, kryteria PRZED liczbami: zysk (myślenie -
krótkie kroki) różni się między dokumentami bardziej niż przy losowym przemieszaniu pytań (p < 0,05), ORAZ reguła „3 pytania
próbne z etykietami, reszta wg nich" (górna granica, bo etykiet w praktyce brak) leży nad linią stałych konfiguracji z
przedziałem powyżej zera. Inaczej odpada.

## Runda 14: jedno wspólne myślenie nad wątpliwymi pytaniami dokumentu

Pomysł: dokument leży w pamięci prefiksu, więc odpowiedź wprost (ok. 4 tokeny) i krótkie kroki (ok. 50) są prawie darmowe. Pytania, w
których się różnią, idą RAZEM do jednego przebiegu z myśleniem; jego koszt dzieli się na wszystkie. Dotąd routery przegrywały, bo
myślenie płaciło się osobno za każde pytanie. Oś: trafność przy równym czasie. Najpierw literatura.

Uwaga pomiarowa (b12444): domyślne `--cache-idle-slots` czyści slot, gdy ten czeka choć chwilę, a inny zaczyna zadanie; przy pytaniach
po kolei do jednego dokumentu ok. połowa pytań czytała dokument od nowa. Linia odniesienia QuALITY puszczona ponownie z
`--no-cache-idle-slots` (stare wiersze: `quality-idle-slots-cleared.jsonl`, ich czasy są nieważne). Teraz 0 powtórnych czytań.

Literatura rundy 14: wolne wąsko. Znane: bramka zgodności (DART 2606.23181), kaskada z grupowaną eskalacją w dodatku (2310.03094),
myślenie dzielone na wiele pytań (2511.04108). Przeciw: wspólne myślenie szkodzi pytaniom wymagającym długich śladów (2610.27190:
66,7 -> 56,4%). Nikt nie mierzył tego na jednym wspólnym dokumencie z modelem myślącym.

Kryteria testu dymnego rundy 14 (PRZED liczbami, 40 dokumentów dev): ramiona `gate5` (pytania, gdzie wprost i krótkie kroki się
różnią, po najwyżej 5 w jednym myśleniu) i kontrola `all5` (wszystkie pytania po 5, bez bramki). Koszt = zegar, bramka płaci za obie
tanie odpowiedzi. Przechodzi, gdy `gate5` leży nad linią stałych konfiguracji RAZEM z `all5`, z przedziałem 95% (losowanie
dokumentów) powyżej zera; potem potwierdzenie na train. Gdy wygrywa samo `all5`, to znane grupowanie, a nie nasza metoda.

Linia odniesienia QuALITY (dev, 40 dokumentów, 723 pytania, 12 dokumentów naraz, zegar; dokument w pamięci prefiksu):

| ramię | trafność | tokeny wyjścia | s na pytanie |
|---|---|---|---|
| cały dokument, wprost | 0,755 | 5 | 0,22 |
| cały dokument, krótkie kroki | 0,766 | 47 | 0,56 |
| 1500 wyszukanych, krótkie kroki | 0,730 | 44 | 0,81 |
| 3000 wyszukanych, krótkie kroki | 0,740 | 47 | 1,30 |
| cały dokument, myślenie | 0,806 | 786 | 5,85 |

Myślenie minus krótkie kroki +4,0 [+1,2, +6,8]. Wyszukiwanie na pytanie przegrywa tu z całym dokumentem w pamięci: jest i
droższe, i nie lepsze (1500: -3,6 [-6,9, +0,1]; 3000: -2,6 [-5,6, +0,3]).

Wynik rundy 12: odpada offline. Zysk z myślenia różni się między dokumentami ledwo ponad los (p = 0,045), ale reguła z 3 pytaniami
próbnymi, nawet z prawdziwymi etykietami, daje 0,779 przy 2,63 s, czyli -0,3 pkt [-1,9, +1,3] względem linii. Wpis w
`failedcompositions.md`.

## Runda 15: myśl na małym kontekście, odpowiedz na całym

Pomysł: token myślenia płaci za cały kontekst (prawo kroku: przy 12 slotach ok. 80 ms na krok przy 5,5 tys. tokenów, ok. 52 ms przy
1,5 tys.), a sama odpowiedź to ok. 5 tokenów. Tani przebieg na całym dokumencie z pamięci (krótkie kroki) wskazuje fragmenty, długie
myślenie idzie na ok. 1500 tokenach, a ostateczną odpowiedź wybiera slot z całym dokumentem, który dostaje wniosek z myślenia. Oś:
czas myślenia przy równej trafności. Fakt z danych: zapytanie z krótkimi krokami znajduje brakujący tekst w 71% przypadków wobec 33%
dla samego pytania. Najpierw literatura.

Kryteria testu dymnego rundy 15 (PRZED liczbami, 40 dokumentów dev, tylko jeśli literatura wolna): ramiona `b1500-think` (samo
pytanie jako zapytanie, znana technika, wchodzi do linii odniesienia), `d1500-think` (zapytanie z krótkimi krokami) i `d1500-commit`
(jak wyżej, ostatnia litera z całego dokumentu). Koszt = zegar, metoda płaci za tani przebieg, czytanie fragmentów i odpowiedź.
Przechodzi, gdy `d1500-commit` leży nad linią stałych konfiguracji RAZEM z `b1500-think`, z przedziałem 95% powyżej zera, albo ma
trafność w granicach 1,5 pkt od myślenia na całym dokumencie przy czasie krótszym o co najmniej 15% i lepszą niż `b1500-think`.

Wynik rundy 15: zajęte, bez testu na GPU. Closed-Book Thinking (2612.28085, 17.12.2026) robi notatki na całym dokumencie, chowa go na
czas myślenia i uzasadnia to tak samo: ruchem pamięci przy każdym tokenie. Declarative Attention (2609.02737) przełącza widok
dokumentu bez treningu. Została tylko ostatnia litera z całego dokumentu, za mało na metodę. Wpis w `occupiedideas.md`.

Sprawdzone offline przy okazji (bramki zgodności, znane jako DART, myślenie osobno na pytanie): wprost ≠ krótkie kroki +0,7 [-0,6,
+2,1] ponad linię; krótkie kroki na całym dokumencie ≠ na 1500 tokenach +1,0 [-0,1, +2,2]. Czyli sama bramka nie wystarcza;
runda 14 może zyskać tylko na wspólnym koszcie myślenia.

## Runda 16: korekta całego arkusza odpowiedzi

Pomysł: najpierw krótkie kroki dla wszystkich ok. 18 pytań dokumentu (0,56 s na pytanie). Potem JEDEN przebieg z myśleniem dostaje
cały dokument z pamięci i cały arkusz (pytania, szkice odpowiedzi, krótkie fakty, znacznik „szybkie odpowiedzi się różnią") i
wypisuje tylko poprawki. Myślenie dzieli się na 18 pytań, a model sam wybiera, czemu się przyjrzeć. Szacunek (model kosztu): ok. 1,5 s
na pytanie wobec 5,85 s; linia w tym miejscu to 0,773. Najpierw literatura.

Literatura rundy 16: rdzeń zajęty, skład wolny wąsko. Batch-of-Thought (2601.02950, EMNLP 2026) ma wspólną ocenę wielu szkiców jednym
wywołaniem i ponowne odpowiadanie na oznaczone. Thinking Hard, Not Smart (2608.07968, m.in. Qwen3-8B): przy 20 pytaniach w jednym
myśleniu wysiłek idzie wg pozycji, 51% pytań dostaje zero tokenów. Do obrony zostaje jedno twierdzenie: szkice z faktami i znaczniki
wątpliwości naprawiają ten podział wysiłku na wspólnym dokumencie. Test jest tani, więc go robię.

Kryteria testu dymnego rundy 16 (PRZED liczbami, 40 dokumentów dev, zegar, metoda płaci za krótkie kroki i odpowiedź wprost): ramiona
`sheet` (cały arkusz), `sheet9` (grupy po najwyżej 10 pytań), `nodraft9` (te same grupy bez szkiców i znaczników, znane grupowanie).
Przechodzi, gdy `sheet` albo `sheet9` leży nad linią stałych konfiguracji RAZEM z `all5` i `nodraft9`, z przedziałem 95% powyżej zera
(losowanie dokumentów); potem potwierdzenie jednego wybranego ramienia na train. Zapisuję też poprawki dobre i złe wg pozycji.

Wynik rundy 14: odpada w teście dymnym. `gate5` 0,780 przy 1,37 s, `all5` 0,779 przy 1,74 s, bramka z osobnym myśleniem 0,784 przy
2,04 s. Nad linią +0,5 pkt [-1,6, +1,9], czyli szum. Wspólne myślenie jest 2,6x krótsze na wątpliwe pytanie (489 wobec 1262
tokenów) i traci tam ok. 3 pkt (0,557 wobec 0,588). Powód: szybkie odpowiedzi różnią się tylko w 13% pytań, a myślenie pomaga też tam,
gdzie są zgodne. Wpis w `failedcompositions.md`.

Wniosek z rund 12-16 na QuALITY: krótkie kroki (0,766) dzielą od pełnego myślenia (0,806) tylko 4 pkt, więc bramki i grupowanie mogą
dać najwyżej ok. 1-2 pkt nad linią, a przedział ma ±2 pkt. Kolejne rundy muszą brać zadania, gdzie jest więcej do zyskania.

## Runda 17: krawędzie skoków z ruchu

Pomysł: przy pytaniach wieloskokowych do wspólnego korpusu drugi fragment trudno znaleźć po samym pytaniu (33% wobec 71% z krótkimi
krokami i odpowiedzią). Każda odpowiedź modelu i tak pokazuje, które dwa fragmenty połączyła. Zapisujemy tę parę jako krawędź w
indeksie, bez dodatkowych wywołań; następne pytanie, które trafi w pierwszy fragment, dostaje drugi od razu. Oś: mniej czytanych
tokenów i brak drugiej rundy przy równej trafności. Wymaga, żeby pytania w ruchu dzieliły skoki. Najpierw literatura i sprawdzenie
offline, jak często pytania dzielą pary fragmentów.

Wynik rundy 17: zajęte, bez testu na GPU. LivingRAG (2608.25960) ma indeks, który uczy się z odpowiedzi bez dodatkowych wywołań. Do tego
policzone na MuSiQue dev (2417 pytań, 21 100 fragmentów, złote pary): po 1000 pytań wszystkie potrzebne pary były widziane w 6%
przypadków, choć jedna w 32%. Wpis w `occupiedideas.md`.

## Runda 18: myślenie na krokach sąsiednich pytań zamiast na dokumencie

Pomysł: tani przebieg z krótkimi krokami przechodzi wszystkie ok. 18 pytań na dokumencie z pamięci (0,56 s na pytanie). Same kroki
wszystkich pytań to ok. 800 tokenów faktów, czyli streszczenie dokumentu ułożone pod pytania, bez żadnego dodatkowego generowania.
Potem myślenie na każde pytanie idzie na tym arkuszu, wspólnym prefiksie dla całego dokumentu, a dokument jest schowany. Closed-Book
Thinking płaci za osobne notatki na każde pytanie. Szacunek (prawo kroku): 49 zamiast 89 ms na krok, razem 2,2-3,8 s wobec 5,85 s.
Ryzyko: fakty są dobrane pod odpowiedź, którą model już wybrał, więc myślenie może ją tylko powtórzyć. Najpierw literatura.

Literatura rundy 18: wolne wąsko. Closed-Book Thinking (2612.28085) robi notatki osobno na pytanie, Chain of Summaries (2511.15719)
jedno streszczenie z pytań syntetycznych, Log-Augmented Generation (2505.14398) używa rozumowań innych pytań, ale dokument widać.
Ostrzeżenie: błędny szkic w kontekście mocno ciągnie Qwen3-8B w dół (2602.04288), więc arkusz nie zawiera liter odpowiedzi.

Kryteria testu dymnego rundy 18 (PRZED liczbami, 40 dokumentów dev, zegar, metoda płaci za przebieg z krótkimi krokami): ramiona
`sib` (kroki wszystkich pytań), `own` (tylko własne kroki), `notes` (notatki po ok. 150 słów na pytanie, znana technika) i
`b1500-think` (wyszukiwanie po pytaniu, znane). Przechodzi, gdy `sib` leży nad linią stałych konfiguracji RAZEM z `all5`,
`nodraft9`, `notes` i `b1500-think`, z przedziałem 95% powyżej zera, ORAZ `sib` jest lepsze od `own` (przedział różnicy powyżej zera).
Potem potwierdzenie na train.

Wynik rundy 16: odpada. Cały arkusz 0,752 przy 1,73 s, grupy po najwyżej 10 pytań 0,758 przy 2,03 s; nad linią -4,5 [-7,4, -2,0] i -4,0
[-6,7, -1,4]. Szkice kotwiczą model: w całym arkuszu 20 poprawek na dobre, 30 na złe. Kontrola bez szkiców (`nodraft9`, znane
grupowanie) wypadła najlepiej ze wszystkiego: 0,797 przy 1,34 s, wobec 0,806 przy 5,85 s dla osobnego myślenia (różnica -1,0
[-3,6, +1,5]), +2,2 [+0,1, +4,0] nad linią pozostałych ramion. To jeden przebieg i ramię kontrolne, więc wymaga powtórzenia.

Wynik rundy 18: odpada. Kroki wszystkich pytań 0,759 przy 3,93 s, własne kroki 0,736 przy 3,39 s, notatki na pytanie 0,768 przy 3,47 s,
myślenie na 1500 wyszukanych tokenach 0,758 przy 4,85 s. Kroki sąsiadów pomagają względem własnych (+2,4 [+0,8, +4,0]), ale żadne
ramię bez pełnego dokumentu nie bije zwykłych krótkich kroków. Wpisy obu rund w `failedcompositions.md`.

## Runda 19: grupowanie pytań według miejsca dowodu

Pomysł: jedno myślenie nad grupą pytań jest 4x tańsze przy podobnej trafności, a grupy były składane po kolei. Zamiast tego układamy
pytania według miejsca w dokumencie, na które wskazuje wyszukiwanie (embedding pytania, bez dodatkowych wywołań modelu), i łączymy
sąsiadów: pytania w grupie korzystają wtedy z tych samych fragmentów, więc myślenie może je przeczytać raz. Najpierw literatura.

Równolegle (pomiar linii odniesienia, nie test pomysłu): grupa z całym dokumentem naraz na dev, a na świeżych 40 dokumentach train
krótkie kroki, odpowiedź wprost, grupy po 5 i po najwyżej 10 oraz osobne myślenie.

Literatura rundy 19: wolne wąsko i cienko. APT-RAG (2609.04981) łączy podpytania ze wspólnym fragmentem w jedno wywołanie, Batch-of-Thought
testuje grupy z klastrów embeddingów (+4,83 wobec +3,87%), Batch Prompting nie widziało zysku z podobieństwa. Nikt nie podał trafności
i liczby tokenów dla wspólnego myślenia nad pytaniami do jednego dokumentu ani wpływu składu grupy na tokeny myślenia.

Kryteria testu dymnego rundy 19 (PRZED liczbami, 40 dokumentów dev, zegar, grupy po najwyżej 10): `g10s` (według miejsca dowodu),
`g10r` (losowo), `g10` (kolejność zbioru, powtórzenie `nodraft9`). Przechodzi, gdy `g10s` względem `g10r` ma trafność wyższą z
przedziałem 95% powyżej zera, ALBO czas krótszy o co najmniej 10% z przedziałem poniżej zera i trafność niegorszą niż -1,5 pkt.
Potem to samo na train. Rozrzut między `nodraft9` i `g10` pokaże szum samego powtórzenia.

Powtórzenie zwykłego grupowania na świeżych dokumentach (QuALITY train, 40 dokumentów, 680 pytań, zegar):

| ramię | trafność | tokeny | s na pytanie | minus osobne myślenie |
|---|---|---|---|---|
| wprost | 0,709 | 5 | 0,26 | -6,3 [-8,8, -3,8] |
| krótkie kroki | 0,732 | 48 | 0,58 | -4,0 [-5,7, -2,0] |
| grupy do 10 pytań | 0,747 | 173 | 1,50 | -2,5 [-4,7, -0,1] |
| grupy do 5 pytań | 0,747 | 230 | 1,88 | -2,5 [-4,5, -0,4] |
| osobne myślenie | 0,772 | 822 | 6,05 | |

Korekta: „ok. 4x taniej przy podobnej trafności" z dev (-1,0 [-3,6, +1,5]) nie potwierdziło się w całości. Czas 0,25x [0,23, 0,27]
tak, ale trafność spada o 2,5 pkt. Cały dokument w jednej grupie (dev, ok. 18 pytań): 0,759 przy 0,91 s, -4,7 [-7,6, -1,8].

## Runda 20: wspólne myślenie jako tani sprawdzający

Pomysł: wspólne myślenie nad grupą do 10 pytań kosztuje 0,25x osobnego i czyta dokument naprawdę, więc jest lepszym drugim głosem niż
odpowiedź wprost. Krótkie kroki i wspólne myślenie zgodne: koniec. Niezgodne: osobne myślenie nad tym pytaniem. Dane już są, więc
najpierw rachunek offline na obu zbiorach (dev z `nodraft9`, train z `g10`), literatura tylko gdy przejdzie.

Kryteria (PRZED liczbami): reguła leży nad linią stałych konfiguracji (wprost, krótkie kroki, grupy, osobne myślenie) z przedziałem 95%
powyżej zera na dev i train razem ORAZ punktowo powyżej zera na każdym z nich. Koszt = suma zegarów wszystkich użytych przebiegów.

Wynik rundy 20: kryterium niespełnione, ale to najlepszy trop. Reguła 0,788 przy 3,61 s wobec 0,790 przy 5,95 s dla osobnego myślenia:
-0,1 pkt [-1,4, +1,1] przy czasie 0,61x [0,57, 0,64]. Nad linią stałych konfiguracji +0,7 pkt [-0,2, +1,7] (dev +0,4, train +1,2),
więc przedział obejmuje zero. Oba tanie głosy są zgodne w 83% pytań i tam osobne myślenie nic nie dodaje (0,832 wobec 0,830).
Rachunek offline na zmierzonych przebiegach, nie puszczony na żywo. Wpis w `failedcompositions.md`.

Literatura rundy 20 (po rachunku): cały łańcuch wolny wąsko, wszystkie części znane. 2310.03094 (dodatek H) ma słaby model odpowiadający na
4 pytania naraz i zgodność dwóch promptów jako bramkę; Batch-of-Thought osądza grupę i ponawia oznaczone; 2309.00384 zdejmuje pewne
pytania z kolejnych grup. DART podaje 0,44x czasu na MATH-500 dla Qwen3-8B, więc 0,61x samo w sobie nie jest wynikiem na nagłówek.
Na naszych danych (1403 pytania) bramka z dwóch szkiców w stylu DART daje 0,775 przy 2,14 s, -0,1 [-1,6, +1,5] nad linią; reguła
rundy 20 nad linią razem z tą bramką +0,7 [-0,4, +1,5].

Wynik rundy 19: odpada w teście dymnym. Według miejsca dowodu 0,791 przy 1,39 s, losowo 0,787 przy 1,41 s, kolejność zbioru 0,787 przy
1,36 s; różnica +0,4 pkt [-1,9, +2,6], czas 0,99x [0,86, 1,16]. Skład grupy nie ma znaczenia, całą oszczędność daje samo grupowanie.
Powtórzenie `nodraft9` jako `g10`: 0,787 zamiast 0,797, czyli wcześniejszy wynik był na górnym skraju szumu.

Stabilność reguły z rundy 20 (dev z trzema innymi przebiegami grup, train bez zmian, razem 1403 pytania): nad linią +1,1 [+0,3, +2,0]
(`g10`), +0,8 [-0,2, +1,7] (`g10r`), +1,3 [+0,4, +2,2] (`g10s`), wobec +0,7 [-0,2, +1,7] w przebiegu z kryterium. Względem osobnego
myślenia od -0,4 do +0,3 pkt przy czasie 0,59-0,61x. Znak jest stały, wielkość ok. 1 pkt. To sprawdzenie po fakcie na tych samych
pytaniach, więc nie zmienia wyniku rundy; rozstrzygnęłyby świeże dokumenty.

# Status po 20 rundach

Rundy 11-20: zajęte 4 (11, 13, 15, 17), odpadło 6 (12, 14, 16, 18, 19, 20). Razem 20 rund: 7 zajętych, 13 odpadło, metody brak.
Najlepszy trop: runda 20 (krótkie kroki + wspólne myślenie, osobne myślenie tylko przy niezgodności). Niewykorzystane w QuALITY: 75
dokumentów dev i 110 train, ok. 3200 pytań. Pętla zatrzymana, czeka na decyzję właściciela.

# Rundy 21-40

Właściciel: „szukamy dalej" (2026-12-27). Od tej pory postój co 20 rund (decyzja właściciela), więc następny po rundzie 40. Długi test rundy 20 (ok. 8 h) odłożony; najpierw szukam zadań, gdzie myślenie daje dużo więcej
niż krótkie kroki, bo na QuALITY różnica to tylko 4 pkt.

Przegląd własnych danych: na zadaniach krótkich myślenie też daje mało (GSM-Symbolic 0,92 wobec 0,90 bez myślenia, MMLU-Pro 0,71 wobec
0,67, przy 6-8x więcej tokenów; MATH-500 obcięte na 4096, więc nieporównywalne). Największy zmierzony zapas jest gdzie indziej: przy
zimnych długich dokumentach ok. 90% czasu odpowiedzi z krótkimi krokami to CZYTANIE, a 1000 zamiast 3000 wyszukanych tokenów jest 2,5x
tańsze i traci 9 pkt F1 (0,497 wobec 0,589). Lepszy wybór tego, co czyta duży model, wygrywa więc na obu osiach naraz.

## Runda 21: mały model czyta szeroko, jego krótkie kroki wybierają, co przeczyta duży

Pomysł: Qwen3-1.7B czyta 3000 wyszukanych tokenów (czytanie kilka razy tańsze) i pisze 2-3 krótkie kroki z odpowiedzią. Kroki stają się
zapytaniem, które wybiera z całego dokumentu 1000-1500 tokenów dla Qwen3-8B. Fakt z danych: takie zapytanie znajduje brakujący tekst w
71% przypadków wobec 33% dla samego pytania (kroki pisał wtedy model 8B). Oś: czas przy równej trafności. Najpierw literatura.

Kryteria testu dymnego rundy 21 (PRZED liczbami, 300 pytań siatki, 12 równocześnie, zegar, oba modele na tym samym GPU, metoda płaci za
czytanie i kroki małego modelu oraz za embedding zapytania): ramiona 8B na 1000, 1500, 2000 i 3000 tokenów wybranych samym pytaniem
(linia odniesienia), `d1000` i `d1500` (zapytanie z krokami i odpowiedzią modelu 1,7B po przeczytaniu 3000 tokenów) oraz sam 1,7B na
3000. Przechodzi, gdy `d1000` albo `d1500` leży nad linią wszystkich ramion bez metody z przedziałem 95% powyżej zera. Potem dochodzi
znany mocny punkt odniesienia (reranker cross-encoder) i świeże pytania.

Literatura rundy 21: wolne wąsko, nowość słaba. Grounded-Bridge Reranking (2612.06892) czyta ok. 3200 tokenów, pisze łańcuch skoków i nim
wybiera 5 fragmentów, ale tym samym modelem i bez pomiaru czasu; SlimPLM (2402.12052) używa szkicu 7B jako zapytania dla 70B.
Liczby do pobicia na Qwen3-8B: AtFree (2612.14279), ok. 3,2 tys. tokenów bez straty. Zostaje układ mały czyta, duży odpowiada,
mierzony zegarem. Test jest tani, więc go robię.

Wynik rundy 21: odpada w teście dymnym. `d1000` 0,588 przy 1,26 s, `d1500` 0,612 przy 1,51 s; sam 8B na 1500 tokenach 0,602 przy 0,94 s,
na 3000 0,610 przy 1,73 s. Względem linii -1,7 [-5,6, +1,5] i +0,5 [-3,3, +3,3]. Wybór się poprawia (tekst odpowiedzi w 1000 tokenach:
73 wobec 63%), ale czytanie małym modelem kosztuje 0,55 s, tyle co 1000 tokenów więcej dla dużego. Wpis w `failedcompositions.md`.

## Runda 22: prompt dopisywany jak dziennik (log-structured prompt)

Pomysł: gdy dokument w pamięci prefiksu się zmienia (edycja w środku), silnik czyta od nowa wszystko od miejsca zmiany. Zamiast
tego stary dokument zostaje, a na końcu dopisujemy krótką łatkę: „akapit 12 brzmi teraz: ...". Pytania czytają tylko łatkę. Gdy łatek
jest dużo, dokument składamy na nowo w momencie, który wynika ze zmierzonego kosztu (czytanie całości wobec doczytywania łatek przy
każdym kroku i spadku trafności). Oś: czas do odpowiedzi po zmianie przy równej trafności. Najpierw literatura.

Wynik rundy 22: zajęte, bez testu na GPU. 2606.17107 dopisuje erratę po starym prefiksie i mierzy to także na Qwen3-8B (czas do pierwszego
tokenu 53-398x krótszy), 2611.22238 ma regułę opłacalności przepisania. Wpis w `occupiedideas.md`.

## Runda 23: odświeżanie zapamiętanych odpowiedzi po zmianie dokumentu

Pomysł: serwer pamięta odpowiedzi na pytania do dokumentu. Po edycji zwykle wyrzuca wszystkie i liczy od nowa. Przy każdej odpowiedzi
są już krótkie kroki, czyli fakty, na których stoi. Po edycji jeden krótki przebieg dostaje samą zmianę oraz listę pytań z faktami i
odpowiedziami (bez dokumentu) i wypisuje, które odpowiedzi mogą się zmienić. Tylko te liczymy od nowa. Wzór z baz danych:
przyrostowe odświeżanie widoków zmaterializowanych. Oś: czas serwera na utrzymanie świeżych odpowiedzi, przy równej trafności.
Szacunek: 1-3 zamiast 18 pytań liczonych od nowa po małej edycji. Najpierw literatura.

Literatura rundy 23: wolne wąsko. Impact Is Not Invalidation (2609.25130) pyta model „czy to stwierdzenie nadal obowiązuje po zmianie",
ale dla kodu, po jednym stwierdzeniu na wywołanie, i przepuszcza 28% nieaktualnych; FinCacheServe (2607.26076) unieważnia po skrótach
fragmentów; SemMV (2612.05260) odświeża wiersze widoków. Nasze: cała lista odpowiedzi osądzona jednym wywołaniem z samej zmiany, na
podstawie zapisanych kroków.

Test dymny rundy 23: QuALITY dev, 40 dokumentów. Edycje: dla 4 pytań na dokument, na które krótkie kroki odpowiadają dobrze, model 8B
przepisuje akapit z dowodem tak, żeby poprawna stała się inna wskazana opcja; zostają edycje, po których ponowna odpowiedź z całego
dokumentu daje tę opcję. Do tego jedna edycja obojętna na dokument (parafraza losowego akapitu). Kryteria (PRZED liczbami): osąd z
krokami (`facts`) wyłapuje co najmniej 90% zmienionych odpowiedzi, każe liczyć od nowa najwyżej 25% pytań, ORAZ wyłapuje więcej niż
podobieństwo embeddingów (zmieniony akapit do pytania z krokami) przy tej samej liczbie pytań liczonych od nowa, przedział 95%
(losowanie dokumentów) powyżej zera. Kontrola `nofacts`: ta sama lista bez kroków. Czas wszystkich wywołań z zegara.

Wynik rundy 23 (dev, 40 dokumentów, 57 ważnych edycji celowanych i 40 obojętnych; zegar): NIE przechodzi. Osąd z krokami wyłapuje
94,7% [89,1; 100] zmienionych odpowiedzi, ale każe liczyć od nowa 43,6% pytań (próg 25%), a nad podobieństwem ma +5,3 [-3,8; +16,4].
Osąd bez kroków: 100% przy 43,4%. Osąd z myśleniem: 91,2% przy 8,1%, ale kosztuje 13,5 s na edycję, a policzenie wszystkiego od nowa
6,3 s. Samo podobieństwo (5 najbliższych pytań, bez wywołania modelu) daje 94,7% przy ok. 28%. Przyczyna: bez myślenia model nie
odróżnia parafrazy od zmiany faktu (po parafrazie wskazuje 70% pytań), a z myśleniem osąd jest droższy niż to, co oszczędza. Zapisane
kroki nic nie dają. Zastrzeżenie: ważnych edycji było 57, nie ok. 100, jak planowałem. Wpis w `failedcompositions.md`.

## Runda 24: te same pytania do wielu dokumentów, dowody z poprzednich jako zapytanie do następnych

Pomysł: przy przeglądzie umów czy raportów ten sam zestaw pytań (np. 41 pól) idzie do setek zimnych dokumentów. Pierwsze dokumenty
czytamy w całości i zapisujemy zdania, na których stanęła odpowiedź. Dla następnych dokumentów szukamy fragmentów podobnych do tych
zdań, a nie do samego pytania, a z pozycji dowodu w rankingu na poprzednich dokumentach wyznaczamy dla każdego pytania osobno, ile
fragmentów trzeba przeczytać. Suma fragmentów dla wszystkich pytań idzie w jednym przebiegu. Oś: czas serwera na dokument przy równej
trafności. Podstawa: na zimnym dokumencie ok. 90% kosztu to czytanie (runda 21, LongBench), a poniżej ok. 2000 tokenów wybranych samym
pytaniem trafność spada. Najpierw literatura; główne ryzyko: systemy analizy dokumentów, które już używają dowodów z próbki.

Literatura rundy 24: ZAJĘTE. QUEST (2507.06515) robi oba główne kroki: zdania z dowodami z ok. 5% dokumentów są zapytaniami do reszty, a
próg odległości jest liczony osobno dla każdego pola. Wolny zostaje tylko dokładny przepis, recenzent nazwałby go drobną zmianą. Bez
testu na GPU. Wpis w `occupiedideas.md`.

## Runda 25: pytanie dołącza do myślenia, które już trwa

Pomysł: do jednego dokumentu pytania przychodzą w różnym czasie. Wspólne myślenie nad grupą kosztuje ok. 0,25x osobnego (zmierzone:
rundy 14-20), ale trzeba czekać, aż grupa się zbierze. Zamiast czekać, nowe pytanie wchodzi do trwającego przebiegu: serwer przerywa
generowanie na końcu akapitu, dopisuje „przyszło jeszcze pytanie 7: ..." i wznawia; dokument i dotychczasowe myślenie są w pamięci
prefiksu, więc doczytuje się tylko nowe pytanie. To ciągłe grupowanie na poziomie myśli zamiast na poziomie kroków. Oś: czas serwera
przy opóźnieniu nie gorszym niż osobne myślenie i trafności w granicach szumu. Najsilniejszy prosty rywal: grupuj to, co zebrało się w
kolejce, gdy poprzednia grupa się liczyła (bez przerywania). Najpierw literatura.

Literatura rundy 25: wolne wąsko. Dopisywanie do trwającego myślenia jest znane, ale dla jednego zadania (AsyncReasoning 2512.10931,
AsyncLLM 2609.35427, 2510.11713: spadek do 60%, gdy dopisek przychodzi późno). Oszczędność wspólnego myślenia jest znana (2511.04108,
tylko zbiory gotowe z góry), a zbieranie zapytań w oknie czasu opisuje zgłoszenie EP 4571531. Nikt nie dołącza niezależnych pytań do
trwającego przebiegu, żeby oszczędzić czas serwera.

Górna granica bez GPU (symulacja z prawem kroku i zmierzonymi długościami grup; zakłada, że dołączone pytanie kosztuje i trafia jak
pytanie obecne od początku): przebieg kosztuje ok. 910 tokenów + 48 na pytanie, a osobne pytanie 803. Przy 12 dokumentach i pytaniu co
25 s na dokument średnie czekanie 56 s wobec 126-131 s dla najlepszego zbierania kolejki, tokenów 256 wobec 270-293. Jest o co grać.

Próby składni (12 dokumentów dev, pytania co 3-4 s, tylko czy mechanizm działa): dopisek wstawiony jako własny tekst modelu sprawia, że
model sam wymyśla kolejne „nadeszłe" pytania; dopisek jako nowa wiadomość użytkownika tego nie robi, ale po kilku przerwaniach model
gubi miejsce i pomija pytania. Wersja do testu: serwer przerywa tylko wtedy, gdy model zaczyna nagłówek kolejnego pytania („Question 4:")
albo zamyka myślenie, dopisuje nowe pytania jako wiadomość i sam zaczyna wznowienie od „Question 4:".

Test dymny rundy 25: QuALITY dev, 36 dokumentów, 12 naraz, każde pytanie przychodzi średnio 25 s po poprzednim (ten sam rozkład
przyjść w obu ramionach), na dokument jeden przebieg naraz, najwyżej 10 pytań w przebiegu. Ramiona: `one` (następna grupa bierze to, co
zebrało się w kolejce) i `join`. Kryteria (PRZED liczbami), wszystkie naraz: (1) średnie czekanie od przyjścia do odpowiedzi co najmniej
25% krótsze niż `one`, przedział 95% (losowanie dokumentów) poza zerem, p95 nie dłuższe; (2) tokeny i zajęty czas slotu na pytanie nie
większe niż 1,05x `one`; (3) trafność co najwyżej 2 pkt niżej niż `one`, a dołączone pytania co najwyżej 3 pkt niżej niż te same pytania w
`one`; (4) trafność co najmniej 0,78, czyli powyżej krótkich kroków bez myślenia (0,766 przy 0,56 s), które są znacznie tańsze i szybsze.

Próba działania (12 dokumentów dev, pytania co 8 s, 215 pytań): dopisywanie dopiero tam, gdzie model chce zamknąć myślenie (`tail`), daje
0,749, tyle co grupy do 10 gotowe z góry na tych samych pytaniach (0,749); dołączone pytania 0,752 wobec 0,752. Przerywanie między
pytaniami (`join`) dało 0,702, z czego większość to jeden przebieg, który się zapętlił. Myślenie i tak idzie pytanie po pytaniu, więc
przerywanie wcześniej nic nie przyspiesza. Czasy z tej próby są nieważne: dwie wcześniejsze próby działały dalej w tle (`nohup` ignoruje
zamknięcie sesji tmux), więc serwer liczył trzy naraz. Od teraz zatrzymuję proces, nie sesję.
Zmiana przed testem dymnym: metodą jest `tail`, a kryteria zostają te same. Dochodzi rywal `chat`: przebieg się zamyka i odpowiada, a
czekające pytania są następną wiadomością w tej samej rozmowie, z zachowanym myśleniem. Jeśli `chat` jest nie gorszy, to dołączanie nie
wnosi nic ponad zwykłą rozmowę i runda odpada.

Wynik rundy 25 (dev, 36 dokumentów, 657 pytań; zegar): NIE przechodzi. `tail` 0,758 wobec 0,807 dla `one` (-4,9 [-9,4; -0,5]), średnie
czekanie 134 s wobec 159 s (0,84x [0,63; 1,16]), czas slotu 0,88x. Zwykła rozmowa (`chat`) wygrywa z dołączaniem na każdej osi: 0,784,
czekanie 81 s (0,51x [0,38; 0,70]), czas slotu 0,79x [0,73; 0,88]. Dwa przebiegi `tail` się zapętliły (25 straconych odpowiedzi).
Przyczyna: model rozważa pytania po kolei, więc dołączenie nie przyspiesza odpowiedzi, a wstrzymuje te już gotowe. Wpis w
`failedcompositions.md`.

Obserwacja z tych danych (po fakcie, 98 pytań): gdy w rozmowie zostaje myślenie nad wcześniejszym pytaniem do tego samego dokumentu,
następne pojedyncze pytanie zużywa średnio 168 tokenów, a te same pytania myślane osobno 708, przy tej samej trafności 0,837 (krótkie
kroki 0,806). Przy kilku nowych pytaniach naraz trafność spada (4 i więcej: 0,691 wobec 0,782).

## Runda 26: jedno myślenie jako rozgrzewka dla wszystkich następnych pytań

Pomysł: pierwsze pytanie do dokumentu dostaje zwykłe myślenie. Dokument razem z tym pytaniem, myśleniem i odpowiedzią zostaje w pamięci
prefiksu jako wspólny pień. Każde następne pytanie startuje od razu, równolegle, jako osobna gałąź od pnia i samo z siebie myśli
krótko, bo ma przed sobą przykład i dokument już „omówiony". Bez czekania na grupę i bez kolejności. Oś: czas serwera i opóźnienie przy
trafności myślenia. Podstawa: obserwacja wyżej (168 zamiast 708 tokenów). Główne pytania: czy działa sam pień z tego samego dokumentu,
czy wystarczy dowolny przykład krótkiego myślenia albo samo rozpoczęcie myślenia od „Question 2:" (wtedy to znane sztuczki).
Najpierw literatura.

Literatura rundy 26: wolne wąsko, a resztę recenzent nazwałby drobną zmianą. Samo skracanie myślenia przez wcześniejsze tury lub pytania
jest znane (Reasoning Shift 2604.01161, ConPress 2602.01472, 2511.04108), zostawianie myślenia w rozmowie też (Qwen3.6
`preserve_thinking`, 2611.10982). Wolne: jedno pełne myślenie nad dokumentem jako wspólny pień równoległych gałęzi, z zegarem. Do obrony
tylko wtedy, gdy ślad niesie wiedzę o tym dokumencie, a nie samą zwięzłość.

Test dymny rundy 26: QuALITY dev, 40 dokumentów, pytania od drugiego wzwyż (683), 12 dokumentów naraz, zegar; koszt pnia (myślenie nad
pytaniem 1) wliczony i rozłożony na pytania dokumentu. Ramiona: `prime` (pień z tego samego dokumentu), `other` (pytanie, myślenie i
odpowiedź z innego dokumentu), `noth` (pytanie 1 i odpowiedź bez myślenia), `pre` (bez pnia, tylko myślenie zaczęte od „Question 1:").
Kryteria (PRZED liczbami), wszystkie naraz: (1) `prime` najwyżej 0,5x czasu osobnego myślenia, trafność najwyżej 1,5 pkt niżej; (2) nad
linią ramion stałych (direct, terse, myślenie) z przedziałem 95% powyżej zera; (3) wobec wspólnego myślenia w grupach (`g10`) trafność
najwyżej 1 pkt niżej przy czasie do 1,15x, bo zysk to brak czekania; (4) lepszy od KAŻDEJ z trzech kontroli: co najmniej 2 pkt więcej
albo co najwyżej 0,8x tokenów, z przedziałem poza zerem. Gdy zawiedzie tylko (4), efekt jest znany i runda odpada.
Rozliczenie czasu w rundzie 26: wczytanie zimnego dokumentu pomijam we wszystkich ramionach (dokument jest w pamięci prefiksu), a czas
myślenia nad pytaniem 1 doliczam do pnia.

# Pętla v3 (od 2026-12-28): zmiana sposobu pracy, nie badań

Przegląd sesji 26-28.12 (39 h, rundy 1-26): agent stał 27 h w trzech przerwach, GPU było puste ok. 21 h. Dwa razy proces `claude`
zginął razem z połączeniem ssh (joby w tmux przeżyły, ale nikt nie odebrał wyniku), raz czekał na zgodę po 20 rundach. Krok 0 czytał
ok. 340 tys. tokenów i kończył się kompakcją, po której pliki pamięci trzeba było czytać drugi raz. Zmiany (gałąź `research-v3`):

* Krok 0 czyta tylko `failedcompositions.md`, `occupiedideas.md`, `ideas/leads-and-facts.md` i ten plik od ostatniego nagłówka
  `# Status` (razem ok. 40 tys. tokenów). Reszta projektu jest materiałem do zaglądania przez `grep`.
* Agent działa w tmux: `make agent` (cel w `goal.md`, limit rund tam), podgląd `make agent-attach`. Koniec joba budzi go przez proces
  czekający w tle; po restarcie `make agent` zaczyna świeżą sesję, stan jest w plikach.
* Postój co 20 rund zastąpiony blokiem `# Status po N rundach` tutaj i powiadomieniem, bez czekania na odpowiedź.
* Literaturę sprawdza subagent `prior-art` (`.claude/agents/prior-art.md`) z werdyktem TAKEN / NARROW / FREE. Kandydaci idą partiami
  po 3-5, sprawdzani równolegle, także wtedy, gdy GPU liczy poprzedni test.
* NARROW idzie na GPU tylko wtedy, gdy wolny element obroni się w recenzji i rachunek offline zostawia mu zapas ponad szum. Powód: na 22
  sprawdzenia w rundach 1-26 było 9 zajętych, 13 „wolne wąsko" i 0 czysto wolnych, a żaden z 12 rozstrzygniętych wąskich nie przeszedł.
* Skrypty jednorazowe leżą w `scratch/` (poza repozytorium), nie w `/tmp`. Skrypty rund 1-26 skopiowane z katalogu tymczasowego sesji
  do `scratch/loop2/`; pamięci embeddingów (`emb`, `emb1`, `hop`, `qemb`, ok. 800 MB) zostały w `/tmp` i w razie czego trzeba je policzyć od nowa.

Stan do podjęcia: test dymny rundy 26 skończył się 2026-12-28 10:07 (`logs/r26.log` kończy się słowem `finished`, wiersze w
`output/explore/loop2/prime.jsonl`). Wynik NIE jest policzony ani zapisany. Skrypt: `scratch/loop2/r26.py`. Kontenery `llm` i `embed`
działają, na GPU nic nie liczy.

Wynik rundy 26 (dev, 40 dokumentów, 683 pytania; zegar; policzony 2026-12-28 po południu): NIE przechodzi, zawodzą cztery kryteria.
`prime` 78,0 przy 2,48 s na pytanie, osobne myślenie 81,1 przy 5,74 s (-3,1 [-6,0; -0,1], czas 0,43x), wspólne myślenie w grupach po 10
79,2 przy 1,34 s. Nad linią ramion stałych -0,4 [-2,9; +2,1]. Kontrole: pień z innego dokumentu 76,1 (różnica +1,9 [-0,7; +4,7]), samo
„Question 1:" na początku myślenia 77,3 (+0,7 [-2,3; +3,9]). Przyczyna: krótsze myślenie bierze się z formatu, nie z wiedzy o dokumencie, a
skrócone myślenie traci zysk z myślenia. Wpis w `failedcompositions.md`.

# Rundy 27-31: partia 1 (2026-12-28), każda z innego sąsiedztwa

Kandydaci czekają na literaturę (pięć subagentów `prior-art` równolegle); na GPU nic nie liczy.

* Runda 27 (zadania krótkie, matematyka): bramka „słowa i program". Bez myślenia model rozwiązuje zadanie raz słowami i raz programem, który
  wykonuje interpreter. Zgodne wyniki podajemy od razu, przy niezgodnych dopiero myślimy. Fakt: dwie próbki tego samego rodzaju mylą się razem
  (phi 0,51-0,79), a program myli się inaczej. Oś: czas przy trafności myślenia. Rywal: ta sama bramka na dwóch próbkach słownych.
* Runda 28 (sterowanie myśleniem): gramatyka GBNF, która ogranicza długość linii w myśleniu (np. 12 słów), a nie liczbę linii. Fakt: każde
  ucięcie głębokości traci ok. 3 pkt, a nikt nie sprawdził u nas cięcia rozwlekłości. Oś: tokeny. Rywal: limit myślenia, prośba o zwięzłość.
* Runda 29 (pytania do dokumentu w pamięci): cały dokument zostaje w prefiksie, a przy pytaniu powtarzamy kilka wyszukanych fragmentów. Fakt:
  każde ukrycie dokumentu traci (runda 18), a tu nic nie znika. Oś: trafność krótkich kroków za ok. 0,3 s. Rywal: grupy po 10, samo powtórzenie
  pytania.
* Runda 30 (zadania krótkie): dwa tanie rozwiązania się różnią, więc bramka znajduje pierwszy krok, w którym się rozchodzą, i myśli tylko nad
  nim. Fakt: osąd całych odpowiedzi nie pomaga i kosztuje tyle co myślenie. Rywal: myślenie od zera przy niezgodności.
* Runda 31 (precyzja wag): Q8 czyta kontekst, stan slotu przechodzi do serwera Q4, który myśli. Fakt: Q4 traci 3,7 pkt na 3000 tokenów, a
  czytanie jest ograniczone obliczeniami, więc Q4 nic tam nie daje. Oś: czas. Rywal: całe Q4 i całe Q8.

## Runda 27: bramka „słowa i program" - rachunek bez GPU

Górna granica z nagranych wierszy (200 pytań na zadanie, linia: bez myślenia, limity 0-2048 i pełne myślenie, koszt w tokenach;
`scratch/r27bound.py`). Doskonała bramka, która podaje tanią odpowiedź dokładnie wtedy, gdy jest dobra, i płaci za dwa szkice, leży nad linią
o +2,6 [-0,1; +4,4] (MATH-500), +4,4 [+1,6; +6,6] (MMLU-Pro) i do +2,0 (GSM8K). Bardzo dobra bramka (podaje 80% dobrych i 10% złych) ma już
tylko +0,7 [-1,9; +1,9] i +1,9 [-0,5; +3,7]. Przyczyna: samo ograniczenie myślenia do 128-512 tokenów jest mocnym punktem stałym (MATH-500 83,0
przy 2554 tokenach wobec 84,5 przy 4943; MMLU-Pro 71,0 przy 1485 wobec 74,5 przy 3359). Zysk mieści się w szumie, więc rundy 27 nie puszczam na GPU.

## Runda 29: powtórzenie fragmentów przy pytaniu - ZAJĘTE

ReContext (2607.02509) robi dokładnie to, także na Qwen3-8B bez myślenia. Wpis w `occupiedideas.md`, bez testu na GPU.

Poboczny rachunek (powtórka na 24 nagranych śladach na ramię, `scratch/ngram.py`): szkice n-gramowe z dokumentu, pytań i własnego tekstu dają
najwyżej 1,44 tokena na krok przy wspólnym myśleniu, 1,34 przy osobnym i 1,14 przy krótkich krokach (dopasowanie 2, szkic 4). Za mało na metodę.

## Runda 31: Q8 czyta, Q4 myśli - ZAJĘTE

PMPD (2410.13461) ma ten podział i to samo uzasadnienie, a w llama.cpp ktoś już przeniósł stan slotu z Q8 do Q5-Q2. Na Qwen3-8B odzyskuje to
tylko połowę straty (Mix-Quant 2605.20315). Wpis w `occupiedideas.md`, bez testu na GPU.

Poboczny rachunek: stop wspólnego myślenia po omówieniu ostatniego pytania grupy oszczędziłby ok. 2% (dev) i 3-5% (train) śladu
(`scratch/cover.py`, 511 śladów), więc nie jest kandydatem.

Literatura rundy 27: ZAJĘTE (Yue i in. 2310.03094, DART 2606.23181). Zgadza się z rachunkiem. Runda 27 zamknięta.

## Runda 30: myślenie tylko nad pierwszym rozjazdem - wolne wąsko, bez GPU

LMAD (2608.01463) lokalizuje pierwszy konflikt i naprawia tylko ten odcinek, także na Qwen3-8B; wolne zostaje samo „rozstrzyga tryb myślenia".
Rachunek dla MATH-500: przy zgodności 78% z trafnością 90,8% (liczby DART) i przy tym, że pełne myślenie trafia u nas 48% pytań, na których
tania odpowiedź jest zła, wychodzi najwyżej 81,4 przy 1592 + 0,22·X tokenach (X = długość myślenia lokalnego). Linia stałych ramion ma tam
78,6, więc zapas to +2,8 przy X = 0 i +1,8 przy X = 1000, czyli w szumie dla 200-500 pytań. Nie idzie na GPU.

Poboczny rachunek (QuALITY, zegarowane wiersze, `scratch/gvote.py`): głosowanie 3-4 wspólnych przebiegów w różnej kolejności i przekazanie
niezgodnych do osobnego myślenia daje od -1,3 do +1,2 pkt nad linią, każdy przedział obejmuje zero. To sąsiedztwo jest wyczerpane.

## Runda 28: krótkie linie w myśleniu (gramatyka) - test dymny

Literatura: wolne wąsko (structured-cot ma gramatykę w myśleniu, Chain of Draft prosi o krótkie kroki). Puszczam, bo teza „tnij rozwlekłość, nie
głębokość" da się obronić, jeśli zysk będzie duży, rachunku offline nie da się zrobić, a GPU stoi puste.
Test: MMLU-Pro, te same 200 pytań co ramiona stałe (bez myślenia 62,5 przy 600 tokenach, limit 512 71,0 przy 1485, limit 2048 71,5 przy 2156,
myślenie 74,5 przy 3359), Qwen3-8B Q8_0, 12 slotów. Ramiona: `line12` (gramatyka: linia najwyżej 80 znaków, liczba linii dowolna), `ask12`
(ta sama prośba słowami, bez gramatyki; kontrola, która usuwa nasz element) i nowe `think` (ta sama sesja, zegar).
Kryteria (PRZED liczbami): `line12` co najmniej 3 pkt nad linią ramion stałych przy równych tokenach, przedział 95% powyżej zera, ORAZ nad linią
z dołączonym `ask12`. Odpada, gdy tokenów myślenia ubywa mniej niż 20% albo gdy `ask12` daje to samo.

# Rundy 32-33: dołożone do partii (2026-12-28)

* Runda 32: „pytanie-wabik". Model myśli krócej, gdy w prompcie jest kilka pytań; dla jednego pytania dokładamy sztuczne, banalne drugie. Oś:
  tokeny przy trafności myślenia. Rywale: limit myślenia, prośba o zwięzłość, prawdziwe grupowanie. Literatura w toku.
* Runda 33: drugi skok w małym rerankerze (Qwen3-Reranker-0.6B ocenia fragmenty jeszcze raz, znając najlepszy fragment z pierwszego
  przebiegu), żeby duży model czytał 1000-1500 zamiast 3000 tokenów. ZAJĘTE: SAG2 (2610.22588), wpis w `occupiedideas.md`.

# Rundy 34-35: nowe sąsiedztwo - podatek tokenowy języków (2026-12-28)

Pomiar tokenizera Qwen3 na równoległych tekstach Belebele (488 fragmentów), wielokrotność tokenów angielskich: bengalski 4,99, grecki 4,94, hindi
4,45, ukraiński 2,51, suahili 1,93, polski 1,76, arabski 1,63, turecki 1,61, wietnamski 1,42. Przy krótkich odpowiedziach czytanie to ok. 90%
czasu serwera, więc podatek płaci się przy każdym pytaniu. Romanizacja tabelą liter (bez modelu, `scratch/roman.py`): grecki 2,16, hindi 2,26,
bengalski 2,26, ukraiński 2,23; samo usunięcie znaków diakrytycznych pogarsza polski (1,83), turecki i wietnamski.

* Runda 34: leniwe tłumaczenie fragmentów na angielski w indeksie, dopiero po n-tym wyszukaniu (n z kosztu pisania do czytania). Literatura w toku.
* Runda 35: czytanie romanizowanych fragmentów (darmowe), pytanie w piśmie oryginalnym, ew. najlepsze fragmenty w oryginale. Literatura w toku.

Test rozpoznawczy (tmux `bele2`, `scratch/bele.py`, log `logs/bele.log`, wiersze `output/explore/loop3/bele.jsonl`): Belebele, 300 pytań na
język, odpowiedź jedną literą bez myślenia; tekst w oryginale, romanizowany, po angielsku i brak tekstu. Decyduje, czy romanizacja ma sens:
odpada, gdy traci ponad 5 pkt do oryginału w greckim, hindi i bengalskim.

Runda 28, stan: limit w znakach tylko zawija wiersze, więc potrzebna jest gramatyka na słowach zakończona kropką (`scratch/gram2.py`); próba
przerwana na rzecz powyższego testu, wraca po nim.

Literatura rundy 34: ZAJĘTE (LLM Proxy Babylon, 2608.26175, CrossRAG). Wolny zostaje tylko próg „po n-tym wyszukaniu", za mało. Bez GPU.

Runda 35: ZAJĘTE (Nag i in., EMNLP Findings 2024) i u nas nie działa: Belebele, 300 pytań na język, tekst w oryginale / romanizowany / po
angielsku z pytaniem w języku oryginału / bez tekstu: grecki 75,7 / 59,7 / 71,0 / 40,3; hindi 69,3 / 57,7 / - / - (test przerwany po tych
ramionach). Romanizacja traci 12-16 pkt, a angielski fragment nie pomaga greckiemu pytaniu.

## Runda 36: bezstratne szkice „do końca słowa" dla języków z podatkiem - ZAJĘTE

Pomysł: po pierwszym tokenie słowa reszta jest prawie pewna, więc statyczny słownik zgaduje ją za darmo, a model potwierdza. Rachunek (tekst ludzki
Belebele, tabela z 7 mln tokenów Wikipedii, `scratch/wordspec.py`): grecki 2,01 i hindi 2,02 tokena na krok przy 4 zgadywanych tokenach,
sam kontekst 1,15-1,18. Zajęte: DictSpec (UNLP 2026) robi dokładnie to, zegar u nich 1,06x sam słownik. Bez GPU.

Poboczny rachunek (`scratch/workload.py`): konfiguracja dobrana do zadania (GSM8K, MATH-500, MMLU-Pro) na połowie pytań i oceniona na drugiej
leży od -1,1 do 0,0 pkt względem linii jednej konfiguracji dla całego ruchu. Rozdzielanie obliczeń nie działa ani na poziomie pytania, ani zadania.

Teraz na GPU: przegląd czasu czytania (`scratch/readsweep.py`, tmux `reads`, log `logs/reads.log`, `output/explore/loop3/readsweep.jsonl`):
3000 tokenów + krótkie kroki przy różnych ustawieniach serwera (z i bez `--kv-unified`, 2-12 równoczesnych, `-ub` 512 i 2048). Rozstrzyga,
czy linia odniesienia dla długich dokumentów jest tańsza niż zmierzone 1,72 s na pytanie; to nie jest runda.

# Rundy 37-39: partia 3 (2026-12-28), literatura w toku

Soczewki wpisane po fakcie (partię ułożyłem jeszcze sam, przed zmianą zasad): 37 obciążenie, 38 silnik, 39 odwrócenie założenia.

* Runda 37: fragmenty w językach z podatkiem tokenowym podane jako OBRAZ (token obrazu zależy od pikseli, nie od alfabetu), model
  wizyjno-językowy na zwykłym serwerze. Podstawa: 4,5-5,0x tokenów dla hindi, bengalskiego i greckiego. Oś: czas czytania. Rywal: tekst
  w oryginale i tłumaczenie. Wymaga pobrania innego modelu (np. Qwen3-VL-8B).
* Runda 38: odświeżanie odpowiedzi po edycji dokumentu przez „odtworzenie": stara odpowiedź jest szkicem spekulatywnym, więc wynik jest taki sam
  jak przy liczeniu od nowa, a niezmienione odpowiedzi kosztują kilka kroków. Rywal: 5 najbliższych pytań (runda 23), liczenie od nowa.
* Runda 39: wyścig konfiguracji serwera - najtańsza nie gorsza niż o epsilon, sekwencyjny test na parach z szumem powtórzeń. Oś: godziny GPU
  na dobór konfiguracji. Można sprawdzić bez GPU na nagranych wierszach.

Od następnej partii pomysły podają podagenci „ideator" (pięć soczewek; w tej sesji typ nie jest załadowany, więc uruchomiłem ich jako agentów
ogólnych z instrukcją z `.claude/agents/ideator.md`). Na GPU: przegląd czytania `logs/reads.sh`.

Literatura rundy 37: ZAJĘTE (The Pixel Tax 2612.35654, 21.12.2026: Qwen3-VL-8B, Belebele, 30 wariantów językowych; w hindi obraz traci 19 pkt, w
bengalskim 27, w greckim 13). Bez pobierania modelu i bez GPU.

Literatura rundy 39: ZAJĘTE (Pairwise Elimination, ICLR 2025, i test nie-gorszości kwantyzacji Qwen3-8B na llama-server, listopad 2026). Bez
rachunku i bez GPU.

Literatura rundy 38: ZAJĘTE (LiveDraft 2612.40183, 24.12.2026, i SSBD na llama.cpp). Partia 3 (rundy 37-39) w całości zajęta, bez GPU.

# Rundy 40-42 (partia 4, pomysły podagentów „ideator", 2026-12-28): literatura w toku

* Runda 40 (soczewka: obciążenie): „piaskownica w myśleniu". Zadania programistyczne z przykładami (LiveCodeBench): brama uruchamia każdy
  kompletny blok kodu z TOKU MYŚLENIA na przykładach z zadania; przechodzi - przerwij i podaj, nie przechodzi - dopisz prawdziwy błąd i kontynuuj.
  Podstawa: wyjścia bez dokładnego sprawdzenia tracą 0,8-2,5 pkt, a odpowiedź pada w śladzie wcześnie (token 149 z 639-764, dane QA). Oś: czas;
  prognoza -40% przy stracie do 2 pkt. Rywal: kod bez myślenia + 3 poprawki po błędzie. Przedtem pomiar zapasu (szacunek 15-25 pkt).
* Runda 41 (soczewka: obciążenie): „skompiluj arkusz raz". AR-LSAT (jedna sytuacja, 5-7 pytań): jedno myślenie zapisuje reguły jako program,
  przyjęty tylko gdy dokładnie jedna opcja pytania o dopuszczalny układ przechodzi; każde pytanie to krótki JSON bez myślenia. Oś: trafność i czas;
  prognoza +15 pkt przy 0,3x czasu. Rywal: formalizacja osobno na pytanie (Logic-LM, SatLM). Podstawa: tylko koszt (0,22-0,56 s bez myślenia
  wobec 5,85 s). Test: 20 sytuacji, 5 min; odpada, gdy mniej niż połowa programów przechodzi sprawdzenie.
* Runda 42 (soczewka: anomalia): „najpierw spis". Spis fragmentów bez modelu, model wskazuje do 3 fragmentów, potem krótka odpowiedź. Podstawa:
  fragmenty nazwane do 300. tokenu myślenia zawierają odpowiedź w 94,8%. Oś: czas; prognoza F1 >= 0,58 przy <= 1,0 s (3000 tokenów: 0,589 przy
  1,72 s). Rywal: 2000 tokenów z wyszukiwarki. Zapas: 0,497 -> 0,589, ok. 9 pkt.
Kolejne rundy partii dojdą z soczewek analogia, odwrócenie i silnik. Na GPU: `logs/reads.sh`, po nim `logs/r28b.sh` (próba gramatyk rundy 28).

Pomiar zapasu dla rund 40 i 41: tmux `gap`, `logs/gap.sh` -> `scratch/gap.py`, wiersze `output/explore/loop3/{lsat,lcb}.jsonl` (rusza po
`reads.sh` i `r28b.sh`). AR-LSAT dev, 20 sytuacji: krótko, krok po kroku, myślenie do 4096 tokenów. LiveCodeBench test6, 95 zadań łatwych i średnich:
bez myślenia i myślenie do 8192. Ocena kodu: `scratch/lcb.py` + `scratch/judge/judge.py` (kontener bez sieci). Kryterium: zapas poniżej
8 pkt - runda odpada bez dalszych testów. Dla rundy 40 dodatkowo, z zapisanych myśli: odpada, gdy pierwszy przechodzący blok leży (mediana) za
75% tokenów myślenia albo gdy blok przechodzący przykłady za często nie przechodzi testów ukrytych (strata ponad 2 pkt).

Literatura rundy 41: WĄSKO, blisko zajęte (VERUS-LM 2501.14540: jedna formalizacja na wiele pytań, AR-LSAT; Draft-and-Prune 2603.17233: test
„dokładnie jedna opcja" na pytanie). Wolne: pytanie-siostra jako jednorazowe świadectwo programu i zmierzony czas serwera. Ostrzeżenie:
Qwen3-8B z Logic-LM ma na AR-LSAT 26,0. Decyzja: tylko tani test (ok. 10 min GPU), i tylko gdy zapas terse -> myślenie na AR-LSAT wyjdzie >= 8 pkt.
Odpada, gdy mniej niż połowa programów przechodzi świadectwo albo gdy przyjęte programy odpowiadają na pozostałe pytania poniżej 80%.
Ramię kontrolne: ten sam program przyjęty bez świadectwa (wystarczy, że się uruchamia i ma rozwiązanie).

Literatura rundy 40: ZAJĘTE (interwhen 2602.11202; Babbling Suppression 2604.06755). Bez testu. Pomiar LiveCodeBench zostaje na końcu kolejki tylko
jako zapas nowego zadania dla dalszych rund. Kolejka `gap`: AR-LSAT -> (zapas >= 8 pkt) test rundy 41 `scratch/sheet41.py`, wiersze
`output/explore/loop3/sheet41*.jsonl` -> LiveCodeBench.

Literatura rundy 42: ZAJĘTE (ReadAgent 2402.09727, A-RAG 2602.03442 na tych samych zbiorach). Bez testu.

Rozstrzygnięcia zaległe. Runda 32 (pytanie-wabik): WĄSKO, blisko zajęte (2610.27190 ma już liczby dla Qwen3-8B: MATH-500 -49% tokenów przy
-0,3 pkt, MMLU-Redux -67% przy -3,2 pkt); wolny element nie do obrony, bez testu. Runda 30: bez testu, rachunek daje najwyżej +2,8 pkt.

Przegląd czytania (`logs/reads.sh`, sekundy serwera na pytanie, 3000 tokenów + krótkie kroki, 1/2/4/8/12 zapytań naraz): `--kv-unified`
3,57 / 2,49 / 1,98 / 1,78 / 1,80; bez tej flagi 3,57 / 3,20 / 3,10 / 2,46 / 1,78; z `-ub 2048` 2,29 (2), 1,89 (4), 2,12 (12). Domyślne
ustawienie jest najlepsze, linia odniesienia (1,72 s) stoi. Hipoteza „mniej czytających naraz = taniej" nie potwierdza się dla całych zapytań.

# Status po 40 rundach

Data: 2026-12-28. Rundy 21-40: zajęte 13 (22, 24, 27, 29, 31, 33-40), odpadły w teście 4 (21, 23, 25, 26), wąsko wolne bez udanego testu 3
(28 - próba na GPU w kolejce, 30 - odpadła w rachunku, 32 - nie do obrony). Razem 40 rund: 20 zajętych, 17 odpadło, 3 wąskie, metody brak.
Rundy 41 (wąsko, test warunkowy) i 42 (zajęta) są już otwarte w partii 4.

Soczewki (wprowadzone 2026-12-28; rundy 21-36 ich nie mają, 37-39 przypisane po fakcie), sprawdzone pomysły z rund 37-42:
| soczewka | wybrane | zajęte | wąsko | wolne | testy |
|---|---|---|---|---|---|
| obciążenie | 3 (37, 40, 41) | 2 | 1 | 0 | 0 |
| silnik | 1 (38) | 1 | 0 | 0 | 0 |
| odwrócenie | 1 (39) | 1 | 0 | 0 | 0 |
| anomalia | 1 (42) | 1 | 0 | 0 | 0 |
| analogia | 0 | 0 | 0 | 0 | 0 |

Trzy sygnały:
1. Werdykty „wolne": 0.
2. Testy dymne z przedziałem wyraźnie powyżej zera: 0.
3. Najlepszy trop: runda 20, +0,7 pkt [-0,2; +1,7] ponad linię stałych konfiguracji. Runda 26: -0,4 [-2,9; +2,1].

W toku (dla nowej sesji):
* GPU, kolejno: `logs/reads.sh` (końcówka) -> `logs/r28b.sh` (24 pytania MMLU-Pro, wybór gramatyki rundy 28, `output/explore/loop3/gram-try3.jsonl`)
  -> `logs/gap.sh` (zapas na AR-LSAT, przy >= 8 pkt test rundy 41, potem zapas na LiveCodeBench). Kryteria wyżej, w rundach 28, 40 i 41.
* Pomysły: podagenci z soczewkami analogia, odwrócenie i silnik; z nich rundy od 43.

# Rundy 43-44 (partia 4, soczewka: silnik, 2026-12-28): literatura w toku

* Runda 43: „czytanie na grubych aktywacjach". Te same wagi, ale niższa precyzja AKTYWACJI przy czytaniu promptu (`GGML_CUDA_MMQ_PREC=q4`, przełącznik
  jest w binarce, znaczenie do potwierdzenia w źródłach), normalna przy pisaniu. Podstawa: ok. 90% czasu krótkiej odpowiedzi to czytanie. Oś: czas;
  prognoza czytanie >= 1,4x szybsze, <= 1,3 s na pytanie przy F1 w granicach 2 pkt. Rywal: wagi Q4_K_M. Odpada poniżej +15% szybkości czytania.
* Runda 44: „cztery krótkie odpowiedzi na jednym czytaniu". Prompt 3000 tokenów czytany raz, `n_cmpl=4`, temperatura 0,7, podajemy odpowiedź najbliższą
  pozostałym (F1). Podstawa: dodatkowe 3 x 54 tokeny kosztują 5-18% czytania. Oś: trafność; prognoza +3 pkt F1 przy <= +20% czasu. Rywale:
  jedna krótka odpowiedź na 3600 tokenach, myślenie na 3000. Odpada poniżej +2 pkt na 300 pytaniach albo gdy tyle samo daje rywal 3600 tokenów.

Uwaga do przeglądu czytania: komórka „bez `--kv-unified`, `-ub 2048`, 12 zapytań" jest skażona (przez kilka sekund liczyły się obok embeddingi
rundy 44, mój błąd); nie używać jej liczby. Skrypt testu rundy 44: `scratch/fork44.py` (serwer NP=48; `prep` liczy embeddingi), jeszcze nie uruchomiony.

Literatura rundy 43: ZAJĘTE (2609.26333 na tym samym modelu i maszynie; llama.cpp robi to domyślnie dla wag NVFP4/MXFP4). `GGML_CUDA_MMQ_PREC` na
wagach Q8_0 i Q4_K_M nie działa wcale (mmq.cu w b12444), więc pomysł w tej postaci nic by nie zrobił. Bez testu.

Literatura rundy 44: ZAJĘTE (CARET 2610.04837, SVote-2S EMNLP 2026). Test `scratch/fork44.py` (15 min) zostaje tylko jako pomiar nowego ramienia
odniesienia dla długich dokumentów.

SPROSTOWANIE przeglądu czytania: ostatnia komórka (bez `--kv-unified`, `-ub 2048`, 12 zapytań) dała 1,56 s na pytanie mimo zakłócenia, wobec 1,80 s
dla ustawienia domyślnego (-13%). Zdanie „domyślne ustawienie jest najlepsze" ze statusu jest więc niepewne. Powtórka ABAB po 144 pytania:
tmux `reads2`, `logs/reads2.sh` (po `gap.sh`), etykiety `rep*` w `readsweep.jsonl`, potem `fork44.py`. Decyduje o linii odniesienia dla
krótkich odpowiedzi: jeśli się potwierdzi, 1,72 s trzeba zastąpić niższą liczbą. Powtórka i `fork44` nie są rundami.

`rounds.csv` (decyzja właściciela, 2026-12-28) uzupełniony o zamknięte rundy 27-44; otwarte: 28 i 41. SPROSTOWANIE tabeli soczewek w statusie po
40 rundach: rundy 37-39 to `main` (ułożyłem je sam), a nie soczewki; liczby statusów od teraz tylko z `rounds.csv`. Runda 32 jest w pliku jako
zajęta (wąsko, element przyrostowy), więc po 40 rundach, bez otwartej rundy 28: 21 zajętych, 18 odpadło (z tego runda 30 w rachunku).

## Runda 45 (soczewka: odwrócenie): pamięć podręczna z kluczem z początku myślenia - odpadła w rachunku

Klucz = pytanie + pierwsze 150 tokenów myśli. Rachunek na `output/votedata` (`scratch/thoughtkey.py`): AUC „to samo pytanie wobec bliźniaka"
GSM-Symbolic: samo pytanie 0,988, z początkiem myśli 0,991 (110 słów) i 0,996 (300 słów); MMLU-Pro 1,000 w obu. Kryterium było +0,05. Samo
pytanie wystarcza, nie ma zapasu. Z tej soczewki nie biorę: łączenia podobnych pytań (GSM-Symbolic ma ok. 2 pkt zapasu) i wspólnego kończenia
długich myśli (płaci 700 tokenów za pytanie, a grupowanie wszystkiego od początku jest tańsze).

Partia 5 zamówiona (podagenci `ideator`: obciążenie, anomalia, odwrócenie); z partii 4 brakuje jeszcze soczewki analogia. Rundy od 46.

## Runda 46 (soczewka: analogia): pytania pilotowe i budżet czytania na dokument - odpadła w rachunku

Rachunek na `output/explore/fork` (`scratch/pilot46.py`, 41 dokumentów, 267 pytań): rozrzut różnicy „pełny dokument minus 3000 tokenów" między
dokumentami (0,033) nie jest większy niż po przetasowaniu pytań (0,045; p = 0,95). Budżet wybrany na połowie prawdziwych pytań: -1,0 pkt wobec
pełnego dokumentu, +0,4 wobec stałych 3000. Potrzeba kontekstu zależy od pytania, nie od dokumentu.

## Runda 47 (soczewka: analogia): fale zapytań przy małym ruchu - literatura w toku

Brama przy małym obciążeniu wstrzymuje zapytania na krótkie okno i puszcza je razem; długość okna z prawa kroku i zapasu czasu zapytania. Podstawa:
token kosztuje 38 ms GPU przy 1 slocie i 5,2 ms przy 12 (C = 3k), moc przy pisaniu stała 35-43 W. Oś: koszt (czas zajętości i energia);
prognoza >= 2x mniej przy średnio 2-3 zajętych slotach, te same odpowiedzi. Rywal: stałe opóźnienie wsadu (klasyczne „dynamic batching"). Odpada,
gdy moc bezczynna > 60% mocy pisania albo gdy stałe okno daje tyle samo (różnica < 10%).
Z tej soczewki nie biorę: wycinania porzuconych prób (tokeny są już zapłacone, zostaje tylko mały koszt kontekstu), gramatyki JSON po stronie
bramy (znane z innych silników) i nakładanych grup na QuALITY (zapas 4 pkt).

Runda 28, stan (2026-12-28): próba `gram3.py` wybrała gramatykę `w12noopen` (linia „- " zaczynająca się od wielkiej litery, cyfry lub „(", najwyżej 13
słów). W kolejce GPU, przed AR-LSAT: tmux `r28c`, `logs/r28c.sh` -> `scratch/r28.py`, wiersze `output/explore/loop3/r28.jsonl`, ramiona `gram`,
`ask12`, `think` na 200 pytaniach MMLU-Pro. Kryteria bez zmian (wyżej). Dodatkowo, zapisane przed liczbami: jeśli sama prośba `ask12` leży >= 3 pkt nad
linią stałych ramion z przedziałem powyżej zera, to jest znaną techniką (nie metodą), ale staje się nowym ramieniem odniesienia i idzie do
`ideas/leads-and-facts.md`. Kolejka po niej: `gap.sh`, `reads2.sh`.

Runda 47, wynik: literatura WĄSKO (OSR 2612.36686, 22.12.2026), symulacja z prawa kroku (`scratch/wave47.py`) - ODPADA. Przy 1,8 zajętego slotu okno z
modelu i zapasu: praca GPU x0,82 przy opóźnieniu x2,17; prosta reguła „czekaj do W s tylko, gdy serwer pusty": x0,80 przy x1,42. Nigdzie x0,5.

## Rundy 48-49 (partia 5, soczewka: odwrócenie, 2026-12-28)

* Runda 48: „środek ostro, reszta po zdaniu". Z zestawu 3000 najlepszych tokenów pierwsze ~800 w całości, z każdego dalszego fragmentu tylko zdanie
  najbliższe pytaniu, razem ~1500 tokenów, jedna krótka odpowiedź. Podstawa: F1 krótkich odpowiedzi 0,529 przy 1500 i 0,589 przy 3000 tokenach.
  Oś: czas (0,91 s zamiast 1,72 s); prognoza F1 >= 0,575. Rywal i kontrola: 1500 tokenów samych najlepszych zdań oraz 1500 i 2000 tokenów całych fragmentów.
  Najpierw rachunek: pokrycie złotej odpowiedzi w tekście na 300 pytaniach siatki. Odpada, gdy układ odzyskuje mniej niż połowę luki między 1500 a
  3000 tokenów całych fragmentów albo gdy same zdania dają tyle samo.
* Runda 49: „wymuszone tokeny się czyta, a nie pisze" po stronie bramy (JSON ze schematu). Podstawa: 36 ms stałego kosztu kroku. Prognoza 1,5-2x krótszy
  czas przy tym samym tekście. Rywal: gramatyka `json_schema` i zwarty format przepisany na JSON. Literatura w toku.
Z tej soczewki nie biorę: planu przed czytaniem (to HyDE) i myślenia bez opcji (rachunek agenta: najwyżej 11%).

Literatura rundy 49: ZAJĘTE (Guidance/SGLang; SchemaWeaver 2610.17436 w llama.cpp na Qwen3). Bez testu.

Runda 48, wynik: ODPADA w rachunku (`scratch/fovea48.py`, 300 pytań siatki, złota odpowiedź obecna w tekście): całe fragmenty 63,7 / 72,0 / 74,7 /
80,7% przy 1000 / 1500 / 2000 / 3000 tokenach; układ 800 + po zdaniu 72,0% (+0,0 [-3,3; +3,3] wobec 1500), same najlepsze zdania 74,3% (+2,3
[-1,3; +6,3]). Nie odzyskuje nic z luki 8,7 pkt.

## Rundy 50-52 (partia 5, soczewka: obciążenie, 2026-12-28): literatura w toku

* Runda 50: „bloki współużycia". Korpus z wieloma pytaniami: fragmenty układane offline w stałe bloki po ~6000 tokenów według tego, co dawne pytania
  pobierały RAZEM; blok czytany raz i trzymany w pamięci podręcznej prefiksów; pytanie to krótki dopisek do jednego bloku. Podstawa: ok. 90% czasu krótkiej
  odpowiedzi to czytanie (1,72 s przy 3000 zimnych tokenów, F1 0,589; 0,497 przy 1000). Oś: czas; prognoza <= 0,7 s przy F1 w granicach 2 pkt.
  Rywal: drzewo prefiksów (RAGCache), bloki z k-średnich. Rachunek bez LLM na MuSiQue: odpada, gdy blok trzyma komplet dowodów rzadziej niż 0,85x
  zestawu 3000 tokenów na pytaniach odłożonych albo gdy współużycie jest lepsze od k-średnich o mniej niż 5 pkt.
* Runda 51: „schemat w próbniku". W prompcie po jednej linii na narzędzie, schematy argumentów tylko w gramatyce. Podstawa: składnik kontekstu w prawie
  kroku (30k tokenów rejestru = 260 ms na krok przy 12 slotach, 4k = 70 ms). Prognoza 0,35 s na wywołanie wobec 0,66 s (5 wyszukanych schematów), trafność
  +3 pkt. Rywal: 5 wyszukanych schematów; kontrola: ten sam spis bez gramatyki.
* Runda 52: „zmaterializowany skan". Pytania „policz / wypisz wszystkie" biegną jako dopisek na każdym zapisanym bloku korpusu, wynik składa kod.
  Podstawa: zimne czytanie 1500 tokenów/s. Prognoza >= 10x szybciej niż zimny przegląd blok po bloku. Rywal: próg podobieństwa + sprawdzenie modelem.
  Odpada, gdy odtworzenie stanu 6000 tokenów kosztuje ponad 20% zimnego czytania.
Nie biorę: etykiet w gramatyce (ten sam mechanizm co 51, zysk ok. 2x na i tak tanim zapytaniu).

Literatura rundy 52: ZAJĘTE (Stretto 2602.04430). Bez testu. Uwaga ważna też dla rundy 50: stan KV f16 to ok. 147 KB na token, czyli 0,9 GB na blok 6000
tokenów; cały korpus MuSiQue (2,4 mln tokenów) to ok. 350 GB, więc w pamięci zmieszczą się tylko gorące bloki, a odtworzenie bloku pod obciążeniem to
0,9 s (wcześniejszy pomiar), czyli połowa kosztu, który runda 50 chce usunąć.

Literatura rundy 50: WĄSKO (LongRAG 2406.15319, 2606.31156, ContextPilot 2511.03475). Wolne: układ bloków z historii pytań pod dokładne trafienie
prefiksu; do obrony tylko, gdy na nowych pytaniach wyraźnie bije układ semantyczny. Rozstrzyga rachunek: `scratch/shard50e.py` (embeddingi, tmux
`shard50`) -> `scratch/judge/shard50.py`, kryteria wyżej (0,85x zestawu 3000 tokenów i +5 pkt nad k-średnimi).

Literatura rundy 51: WĄSKO (ToolDec 2310.07075, 2604.14862, Tool Attention 2604.21816). Bez testu: rywal „nazwa ze spisu, potem dopisany tylko ten
jeden schemat" kosztuje ok. 0,06-0,1 s więcej (szacunek z prawa kroku), więc sufit zysku to ok. 20% czasu, a model traci opisy argumentów.

Runda 50, wynik: ODPADA w rachunku (MuSiQue jako jeden korpus, 21 100 fragmentów, 1209 nowych pytań; komplet złotych fragmentów w tekście): 3000
tokenów z wyszukiwarki 34,2%, jeden blok współużycia 9,3% (-24,8 [-27,7; -22,0]), blok z k-średnich 10,1%, najlepszy możliwy blok 10,9%. Skoki
jednego pytania nie leżą obok siebie w żadnym stałym układzie.

Runda 28, wynik: ODPADA. 200 pytań MMLU-Pro: gramatyka 67,0% przy 1585 tokenach, sama prośba 73,0% przy 1742 (różnica -6,0 [-10,5; -1,5]); nad linią stałych
ramion: gramatyka -4,2 [-10,0; +0,3], prośba +1,5 [-3,2; +4,4]. Model skleja słowa albo przechodzi na chiński (62 z 200 śladów). Trzecie ramię
przerwane, bo nie mogło zmienić werdyktu. Prośba o krótkie linie nie jest istotnie lepsza od limitów, ale dochodzi jako zwykłe ramię odniesienia.

## Rundy 53-54 (partia 5, soczewka: anomalia, 2026-12-28): literatura w toku

* Runda 53: „trzymaj albo zrzuć" stały prefiks. Dwie klasy slotów: krótkie odpowiedzi idą na sloty z pełnym prefiksem w pamięci (schematy narzędzi,
  instrukcje), długie (myślenie) dostają prefiks przycięty, czytany na zimno. Podstawa: każdy napisany token czyta od nowa cały prefiks (0,611 ms na tokenotysiąc i
  slot). Prognoza (model, 12 slotów, prefiks 8k, 80/20 krótkie/długie): -23% czasu wobec zawsze przyciętego, -31% wobec zawsze trzymanego. Rywale:
  zawsze przycięty, zawsze trzymany. Odpada, gdy na zegarze zysk mieszanki < 10%.
* Runda 54: „etykieta zamiast kroku". Każdy artykuł dostaje jednotokenową etykietę, gramatyka wymusza 1-3 etykiety, potem odpowiedź. Podstawa: krótkie
  kroki (54 tokeny) dają +11,4 pkt nad odpowiedzią wprost. Prognoza: F1 >= 0,587 przy ok. 10 tokenach, czas -47% przy 1 zapytaniu, -13% przy 12.
  Rywal i kontrola: jeden krótki krok słowami. Odpada, gdy F1 < 0,565 albo gdy kontrola daje tyle samo przy różnicy czasu < 10%.

Literatura rundy 53: WĄSKO (Contexture 2611.26980, GraceKV 2608.07001, CAPC 2607.15516). Bez testu: przy 54 i 781 tokenach odpowiedzi próg 110 to
zwykły przełącznik myślenia, a przycięty prefiks trzymany w pamięci (nieobecny w modelu pomysłu) jest tańszy od obu ramion.

Test rundy 54 przygotowany: `scratch/bridge54.py` -> `output/explore/loop3/bridge54.jsonl` (siatka 300 pytań, 12 zapytań naraz, oraz 40 pytań po jednym).
Kontekst z etykietą i tytułem artykułu; `terse` z tytułami porównać z dawnym `terse` 3000, bo 34-48% fragmentów nie ma tytułu.

Literatura rundy 54: ZAJĘTE (DoubleDipper 2406.13632). `bridge54.py` idzie na koniec kolejki (tmux `bridge`, `logs/bridge.sh`) tylko jako pomiar ramion
odniesienia: etykiety zamiast kroków oraz tytuły artykułów w kontekście. Nie jest rundą.
Rundy zamknięte do 54 z wyjątkiem 41 (czeka na pomiar AR-LSAT).

Zapas na AR-LSAT (prawie komplet, dev, 20 sytuacji): krótko 29,8% przy 195 tokenach, krok po kroku bez myślenia 50,0% przy 1915, myślenie do 4096
72,4% przy 4720. Różnica ok. 43 pkt, największa w całym projekcie, więc warunek rundy 41 (>= 8 pkt) spełniony i następne pomysły celują w to zadanie.

## Rundy 55-57 (partia 6, soczewka: analogia, 2026-12-28)

* Runda 55: „nawigacja z poprawką". Model bez dokumentu pisze krótki łańcuch kroków (~54 tokeny), każdy krok jest osobnym zapytaniem, a nazwy z kroków są
  szukane dosłownie w dokumencie; czytane jest ~1200 tokenów. Podstawa: zapytanie z krokami znajduje brakujący dowód w 71% przypadków, samo pytanie w
  33%. Oś: czas; prognoza F1 w granicach 2 pkt od 3000 tokenów przy <= 1,1 s (1,72 s). Rywal: jedno rozszerzone zapytanie (HyDE) i samo pytanie przy tych
  samych 1200 tokenach. Odpada, gdy złota odpowiedź jest w tekście o ponad 5 pkt rzadziej niż w 3000 tokenów albo gdy HyDE daje tyle samo (różnica < 2 pkt).
* Runda 56: „sprawdź, nie czytaj". Ten sam łańcuch; jeśli pary nazw z każdego kroku występują razem w zdaniu dokumentu, podajemy odpowiedź z głowy bez
  czytania. Prognoza: 25% pytań, F1 w granicach 2 pkt od 3000 tokenów na nich. Odpada, gdy przechodzi < 15% pytań albo strata na nich > 3 pkt.
  Rywal: próg na prawdopodobieństwie odpowiedzi z głowy.
* Runda 57: „suma kontrolna". Kilka krótkich łańcuchów po jednym czytaniu, wygrywa ten, którego kroki i odpowiedź mają pokrycie w zdaniach dokumentu.
  Rachunek na `full.jsonl` (ramiona t1000-t3000, inst, instq jako lista): odpada, gdy wybór bije `t3000` o mniej niż 2 pkt albo wyrocznia o mniej niż 6.
  Kontrola: medoid odpowiedzi (runda 44).
Nie biorę: miękkiego limitu myślenia (zadania krótkie, rodzina limitów jest wyczerpana).

Runda 57, wynik: ODPADA w rachunku (`scratch/crc57.py`, 300 nowych pytań): suma kontrolna 0,555, jedna odpowiedź na 3000 tokenów 0,589 (-3,4 [-7,4; +0,6]),
medoid 0,585, wyrocznia 0,696. Złe łańcuchy też są zbudowane z prawdziwych zdań dokumentu.

Literatura rund 55 i 56: obie WĄSKO (RR 2301.00303, PAIRS 2508.04057, QuCo-RAG 2512.19134). Wolne: dosłowne trafienie nazwy jako przełącznik budżetu
(55) i współwystępowanie w podanym dokumencie jako jedyna bramka (56). Test kosztuje ok. 3 min GPU, więc rozstrzyga rachunek: `scratch/closed55.py`
(`gen`, potem `score`), wiersze `output/explore/loop3/closed55.jsonl`, 300 pytań siatki, kryteria wyżej.

Rundy 55 i 56, wynik: obie ODPADAJĄ (300 pytań siatki). 55: złota odpowiedź w tekście przy 1200 tokenach: samo pytanie 66,3%, HyDE 68,3%, kroki osobno
68,3%, kroki + nazwy 67,3%; 3000 tokenów 80,7% (-13,3 [-17,7; -9,3]). 56: ostra reguła przepuszcza 1 pytanie z 300, łagodniejsze 11-40% ze stratą
24-32 pkt F1. Odpowiedzi z głowy mają F1 0,227.

Runda 41, wynik: NIE PRZECHODZI kryterium (świadectwo ma 10 z 20 programów, ale inne pytania tych sytuacji dobre tylko w 17/45). Całe ramię 44,0% przy 1274
tokenach. Ważne: gdy dokładnie jedna opcja jest prawdziwa, odpowiedź jest dobra w 51 z 54 (94%), myślenie ma 71,6%. Zawodzi tanie tłumaczenie PYTANIA.

## Runda 58 (soczewka: wynik rundy 41): jeden program na sytuację, tłumaczenie pytań powtarzane aż do jednej opcji

Mechanizm: (1) jedno myślenie na sytuację pisze program wszystkich dozwolonych układów; (2) każde pytanie tłumaczy na kod tanie wywołanie bez myślenia;
(3) bramka uruchamia kod i przyjmuje odpowiedź tylko, gdy dokładnie jedna opcja zachodzi, inaczej prosi o poprawkę, podając wynik wykonania; (4) liczba
pytań sytuacji z jedną opcją jest świadectwem PROGRAMU: gdy jest niska, program jest pisany od nowa; (5) reszta idzie do zwykłego myślenia. Własny
element: jednoznaczność pytań-sióstr jako wspólna, darmowa kontrola wspólnego programu i tłumaczeń. Podstawa: 94% trafności przy jednej opcji.
Zbiory: strojenie tylko na 20 sytuacjach dev z rundy 41; test dymny na pozostałych 20 dev; pełny przebieg na 40 test + losowych train, nieużywanych wcześniej.
Ramiona testu dymnego: myślenie do 4096 i do 8192, jedno myślenie nad całą grupą pytań (rywal), wspólny program bez powtórek (VERUS-LM, kontrola),
program osobno na pytanie z powtórkami (Draft-and-Prune, kontrola), metoda. Koszt: wszystkie tokeny wszystkich wywołań, potem zegar.
Kryteria (przed liczbami): test dymny przechodzi, gdy metoda ma >= 8 pkt ponad linią ramion stałych (z grupowym myśleniem) przy równych tokenach,
przedział 95% (losowanie całych sytuacji) powyżej zera, i nie jest gorsza od myślenia do 8192. Odpada, gdy grupowe myślenie albo któraś kontrola
leży w granicach 3 pkt przy równym koszcie. Pełny przebieg: ten sam warunek na >= 400 nowych pytaniach.
Pomiary LiveCodeBench, `reads2` i `bridge` zatrzymane (moje procesy), do wznowienia, gdy GPU będzie wolne.

Biegnie (tmux `base58`, `logs/base58.sh` -> `scratch/base58.py`, log `logs/base58.log`, wiersze `output/explore/loop3/base58.jsonl`): ramiona stałe na dev
20-40: myślenie nad grupą (budżet 8192 i 16384), myślenie osobno 4096 i 8192, krótko, krok po kroku. Limit wyjścia podniesiony (12000 / 16000), bo w
pierwszym pomiarze 35 ze 116 odpowiedzi było uciętych na 6000 tokenów i rywal był za słaby. Wynik daje linię odniesienia rund 58-60 na AR-LSAT, bez
względu na werdykt literatury rundy 58. Metoda rundy 58 nie jest jeszcze uruchomiona: czeka na `prior-art`.

Literatura rundy 58: WĄSKO (VERUS-LM 2501.14540, Draft-and-Prune 2603.17233, NeuralExactCover 2611.03641: poprawki po braku jednoznaczności dały tam tylko
+1,5 pkt). Wolne: łączenie jednoznaczności pytań-sióstr do wyboru, co naprawiać. Testuję, bo 3 z 20 programów nie dały żadnej jednoznacznej odpowiedzi, a
ich pytania (18 ze 116) szłyby inaczej do drogiego myślenia; to daje miejsce na oszczędność.
Bramka przed testem dymnym (kryterium przed liczbami), na 20 sytuacjach strojenia, odtworzenie z zapisanych wierszy: dla każdej sytuacji dwa programy
(P1, P2), dla każdego pytania tłumaczenie i dwie poprawki. Zasada z łączeniem ma być lepsza od NAJLEPSZEJ kontroli bez łączenia (C0 bez poprawek, C1 poprawki
i dalej myślenie, C2 poprawki, potem drugi program, potem myślenie; zawsze drugi program; losowy wybór) o >= 3 pkt przy równym koszcie albo o >= 10% kosztu
przy trafności w granicach 1 pkt. Koszt modelowany: prompt/1500 + wyjście/190 sekund. Inaczej runda 58 odpada bez testu dymnego.
Skrypt `scratch/method58.py`, wiersze `output/explore/loop3/m58-dev-0-20.jsonl`; biegnie obok `base58` (nic nie jest na zegar).

Poprawka odniesienia AR-LSAT: 71,6% przy 4720 tokenach ZANIŻA myślenie. 23 z 35 uciętych odpowiedzi nie mają linii z wynikiem i były oceniane po
przypadkowej literze; gdy myślenie samo podaje wynik, pierwszy jest dobry w 49 z 51 przypadków. Kryterium rund 58-60 dostaje więc dodatkowe ramię:
myślenie zatrzymane przy pierwszym podanym wyniku (liczone z zapisanych wierszy `base58`).

## Rundy 59 i 60 (soczewka: obciążenie, AR-LSAT, 2026-12-28)

* Runda 59: „reguły z przykładów". Model nie pisze logiki, tylko jednym tokenem ocenia konkretne ustawienia (zgodne / łamie regułę); CPU dopasowuje do ocen
  najbliższy szablon ograniczenia, wylicza wszystkie dozwolone układy i odpowiada na pytania. Prognoza: +10 pkt przy połowie czasu myślenia do 4096.
  Rywal: program z rundy 41 z tym samym sprawdzeniem.
* Runda 60: „spacer z naprawą". CPU buduje pełny układ z opcją, model jednym tokenem wskazuje złamaną regułę, CPU przestawia nazwany element, do 40 kroków.
  Prognoza: rozstrzyga 70% pytań z trafnością 90%, +9 pkt przy 0,55 czasu. Rywal: myślenie do 8192 z zatrzymaniem przy pierwszym wyniku.
Wspólny test (2 min GPU, tylko gdy literatura nie zajmie obu): 60 pytań train o dozwolony układ, jeden token na parę (opcja, reguła). Obie odpadają, gdy opcja z
najwyższą najsłabszą oceną jest złotą w < 70% pytań. Runda 60 potrzebuje ponadto, by wśród układów uznanych za zgodne z wszystkimi regułami (próg wybrany
na połowie pytań, liczony na drugiej) >= 85% było naprawdę zgodnych, bo jedno fałszywe „zgodne" psuje pytanie.
Czekają na `prior-art`. Skrypt testu: `scratch/verdict59.py`, wiersze `output/explore/loop3/verdict59.jsonl`.

Literatura rundy 59: WĄSKO (L*LM 2402.07051, CAPAL ICLR 2026, VERUS-LM). Wolne: dopasowanie jednotokenowych ocen do biblioteki szablonów, obronne tylko, gdy
bije zapisanie reguły wprost jako kod; w CAPAL kod miał błąd 0,013, a oceny jednym słowem 0,156 (GPT-4o). Test kosztuje 2 min i dotyczy też rundy 60, więc biegnie:
tmux `v59`, `logs/v59.sh` -> `scratch/verdict59.py`, log `logs/v59.log`.

Literatura rundy 60: WĄSKO (Logitext 2602.18095, CORE 2609.39069). Wolne: ruch CPU wybrany z jednotokenowej oceny i wspólna pula układów. Dopisane przed
liczbami (wiersze testu jeszcze nieoglądane): spacer pyta o jedną opcję do 40 razy, więc runda 60 odpada także, gdy na drugiej połowie pytań > 5% złych
układów przechodzi jako zgodne; przy 2% fałszywych zgód na krok już ok. 55% niemożliwych opcji dostaje fałszywy dowód.

Bramka rundy 58 (20 sytuacji strojenia, 116 pytań, `scratch/replay58.py`, koszt modelowany): myślenie do 4096 71,6% / 25,0 s; C0 78,4 / 21,5; C1 (1 poprawka)
76,7 / 19,4; C2 (1 poprawka, potem drugi program) 84,5 / 21,4; C2 bez poprawek 85,3 / 22,3; zawsze dwa programy 84,5 / 23,0; ŁĄCZENIE (drugi program, gdy <= 50%
pytań sytuacji ma jedną opcję; 1 poprawka) 84,5 / 19,5. Przy równym koszcie +7,8 pkt nad najlepszą kontrolą, przy równej trafności 9% taniej od C2. Bramka
PRZECHODZI warunkiem punktowym, ale przewaga własnego elementu to głównie 9% kosztu, a próg był wybrany na tych samych 20 sytuacjach. Pierwsze poprawki
mają niższą trafność (9 z 12 i 7 z 8), drugie są bezwartościowe (1 z 3): ponawianie aż do skutku wybiera fałszywe jednoznaczności.
ZAMROŻONE przed testem dymnym: łączenie z progiem 0,50 i jedną poprawką, reszta do myślenia do 4096. Test dymny na dev 20-40 (nieużywane), kryteria z góry:
(a) metoda >= 8 pkt nad linią ramion stałych (myślenie 4096 / 8192, też z zatrzymaniem przy pierwszym wyniku, grupa 8192 / 16384) przy równym koszcie, przedział
95% z losowania całych sytuacji powyżej zera; (b) element własny: wobec C2 z jedną poprawką koszt niższy o >= 5% i trafność nie gorsza niż o 1 pkt. Gdy (a) tak, a
(b) nie, wynik to znana technika i runda odpada.
Biegnie: tmux `m58b`, `logs/m58b.sh` -> `scratch/method58.py dev 20 40`, wiersze `output/explore/loop3/m58-dev-20-40.jsonl`.

Rundy 59 i 60, wynik: obie ODPADAJĄ (60 pytań train, 1678 ocen jednym tokenem). Opcja z najwyższą najsłabszą oceną jest złotą w 41,7% [28,3; 55,0] pytań
(wymagane 70%). Na drugiej połowie wśród układów uznanych za zgodne tylko 26,8% jest zgodnych (wymagane 85%), a 52 ze 117 złych układów przechodzi (44%,
dopuszczalne 5%). 24% ocen poprawnych układów to fałszywe „łamie regułę". Runda 58 trwa, dlatego pętla nie jest skończona.
Skrypt oceny rundy 58 napisany przed liczbami testu dymnego: `scratch/eval58.py dev-20-40` (linia ramion stałych z interpolacją, losowanie całych sytuacji).

Runda 58, wynik testu dymnego (dev 20-40, 115 nowych pytań, metoda zamrożona): ODPADA. Metoda 85,2% / 25,1 s; ten sam potok bez własnego elementu
85,2% / 23,4 s (0,0 pkt [-2,6; +2,6], nasza wersja 7% droższa); C2 84,3 / 25,4; myślenie do 4096 80,9 / 28,3; zatrzymane przy pierwszym wyniku 78,3 / 23,9;
grupa 16384 70,4 / 13,5. Kryterium (a): +6,3 pkt [+1,1; +12,2] nad linią ramion stałych, wymagane 8 - nie. Kryterium (b): 1,4% taniej [-2,3; +6,3],
wymagane 5% - nie. Oszczędność 9% ze zbioru strojenia nie powtórzyła się. Przyczyna: mało jednoznacznych pytań to zwykle złe tłumaczenia, nie zły program
(11 z 20 sytuacji pod progiem). Zostaje znana technika: +4,3 pkt [+0,9; +8,5] i 17% taniej [0; 36] od myślenia, koszt modelowany. Myślenie do 8192 było
jeszcze niepełne (108 ze 115), nie ma go w linii; nie zmienia to porównania z kontrolą. Pełnego przebiegu nie ma.

Po limicie rund kończą się pomiary odłożone w rundzie 58 (nie są rundami): tmux `gap` (LiveCodeBench, `output/explore/loop3/lcb.jsonl`), potem `reads2`
(powtórka układu serwera i `fork44`), potem `bridge`. Startują po `base58`. `reads2` zmienia serwer 8101 na NP=48 i na końcu przywraca NP=12.

SPROSTOWANIE rundy 58 po domknięciu ramienia „myślenie do 8192" (115 ze 115): 90,4% / 35,8 s, a zatrzymane przy pierwszym podanym wyniku 88,7% / 26,3 s
(zatrzymanie odtworzone wyrażeniem regularnym, nie uruchomione). Wobec pełnej linii metoda ma -1,8 pkt [-8,8; +8,7], a znana technika bez naszego elementu
+0,6 [-8,6; +11,0]. Wcześniejsze +6,3 było liczone na niepełnej linii, a +4,3 pkt dotyczy tylko myślenia do 4096. Zdanie „zostaje znana technika, lepsza od
myślenia" jest więc nieprawdziwe wobec wyższego limitu. Werdykt bez zmian: runda 58 ODPADA, teraz także wyraźnie na kryterium (a).

# Status po 60 rundach

Data: 2026-12-28. Limit rund osiągnięty, wszystkie 60 rund zamkniętych: 29 zajętych, 31 odpadło, metody brak. Rundy 41-60: 8 zajętych, 12 odpadło, 96 min GPU.

Lejek z `rounds.csv` (rundy 1-60; „bez" = bez sprawdzenia literatury, odpadły w rachunku):
| soczewka | wybrane | zajęte | wąsko | wolne | bez | testowane | przeszły | GPU min |
|---|---|---|---|---|---|---|---|---|
| main | 39 | 19 | 17 | 0 | 3 | 13 | 1 (runda 8; padła w pełnym przebiegu) | 1173 |
| obciążenie | 7 | 2 | 5 | 0 | 0 | 3 | 0 | 24 |
| analogia | 5 | 0 | 3 | 0 | 2 | 0 | 0 | 3 |
| anomalia | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| odwrócenie | 3 | 1 | 0 | 0 | 2 | 0 | 0 | 0 |
| silnik | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| wynik | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 69 |

Trzy sygnały:
1. Werdykty „wolne": 0 z 53 sprawdzeń.
2. Testy dymne z przedziałem wyraźnie powyżej zera: 0.
3. Najlepszy trop: runda 20, +0,7 pkt [-0,2; +1,7]. Runda 58 (AR-LSAT): -1,8 pkt [-8,8; +8,7] wobec pełnej linii.
Pomiary: przegląd czytania (powtórka w toku), zapas na AR-LSAT (duży: krótko 30%, myślenie do 8192 90%). Kontynuacje: jedna (58 po 41), odpadła w teście dymnym.

Przegląd procesu: `ideas/review-60.md` (raport bez zmian). Część A naniesiona w `.claude/agents/ideator.md` (blok wzorców, soczewki bez zmian).
Część B CZEKA NA WŁAŚCICIELA: do `CLAUDE.md` zasada, że przewagi nad linią ramion stałych nie liczy się, zanim każde ramię skończy na pytaniach testu,
a najdroższe nie jest ucinane limitem tokenów (runda 58: +6,3 na niepełnej linii, -1,8 na pełnej).

Rekomendacja: zmiana kierunku, nie kolejne rundy w tej samej przestrzeni. Zgodna z decyzją właściciela z 2026-12-28 (commit 8517dd6): (1) własne łaty silnika,
(2) pomysły z pomiarów i anomalii oraz z publicznie zgłoszonych problemów, (3) zadania o dużym zapasie, z pełną i nieuciętą linią odniesienia.

W toku (pomiary, nie rundy; do odczytania w nowej sesji, silnik niezmieniony `latest`):
* tmux `gap`: LiveCodeBench, `output/explore/loop3/lcb.jsonl` (95 zadań x bez myślenia / myślenie 8192), ocena `lcb.judge`. Decyduje, czy zapas >= 8 pkt.
* potem tmux `reads2`: powtórka układu serwera (`rep*` w `readsweep.jsonl`) i `fork44.py`; decyduje, czy 1,72 s krótkiej odpowiedzi trzeba obniżyć. Przestawia
  serwer 8101 na NP=48 i na końcu przywraca NP=12.
* potem tmux `bridge`: `bridge54.py`, ramiona odniesienia dla długich dokumentów.

# Po rundzie 60: decyzje właściciela (2026-12-28 wieczorem)

Wpis sesji pomocniczej właściciela, nie rundy. Następna runda ma numer 61, limit w `goal.md` to 120.

* Część B przeglądu przyjęta: zasada o pełnej linii ramion stałych jest już w `CLAUDE.md` (Rules of evidence).
* Pomiary `gap` (LiveCodeBench) i `bridge` (`bridge54.py`) ZATRZYMANE na polecenie właściciela: należą do starego kierunku. Wiersze zostały:
  `output/explore/loop3/lcb.jsonl` ma 95 z 95 zadań bez myślenia i 59 z 95 z myśleniem do 8192, bez oceny (`lcb.judge`); `bridge54.py` nie ruszył.
  Wznawiać tylko, gdy potrzebuje tego nowa runda.
* `reads2` BIEGNIE (tmux `reads2`, start 21:42 UTC, `logs/reads2.sh`, log `logs/reads2.log`): powtórka układu serwera NA ZEGAR (etykiety `rep*` w
  `output/explore/loop3/readsweep.jsonl`), potem `fork44.py` na NP=48, na końcu przywraca NP=12. Decyduje, czy 1,72 s krótkiej odpowiedzi trzeba obniżyć.
  Do jego końca żadnej budowy silnika i żadnego innego obciążenia serwera.
* `scout` działa na Sonnecie (próba tańszego modelu tam, gdzie błąd jest tani). `ideas/problems.md` ma 7 problemów z próbnego przebiegu (obszar: silniki).
* Budowa silnika z łatką sprawdzona na próbnej zmianie: pierwsza 315 s, kolejna 26 s; obraz `latest` nietknięty. Źródła wydania są w `engine/src`.

# Sesja od rundy 61 (2026-12-28, wieczór)

Partia 1: pięciu ideatorów (anomalia, problem, silnik, odwrócenie, obciążenie) i trzech scoutów (sprzęt, ruch agentów, ograniczenia prac) w tle. `reads2` nadal na GPU.

## Pomiar: gdzie idzie czas kroku w silniku

Łatka `engine/trace.patch` (czasomierze, bez zmiany działania). Oczekiwanie zapisane przed pomiarem, z prawa kroku 36,1 + 0,37k + 0,611kC:
* 1 slot, krótki kontekst: 36 ms, z tego co najmniej 95% czekanie na GPU (odczyt 8,5 GB wag przy 240 GB/s = 35,5 ms).
* 12 slotów x 3 tys. tokenów: 62,5 ms; uwaga (odczyt KV) 22 ms, wagi 35 ms, praca CPU i próbkowanie nie więcej niż 0,37 ms na slot = 4,4 ms (7%).
* 48 slotów x 0,5 tys. tokenów: 68,5 ms według prawa (ekstrapolacja, zmierzone tylko do 12); praca CPU 18 ms (26%). Problem 27050 w `ideas/problems.md` mówi, że GPU stoi 59% czasu przy 32 slotach.
* Czytanie zimnego promptu: 1500 tok/s przy 12 slotach wobec 2700 przy 1-2; nie wiadomo, gdzie idzie różnica. To najbardziej podejrzana liczba.
Anomalia = odchylenie ponad szum, które powtórzy się w drugim przebiegu. W TOKU: tmux `trace61`, `logs/trace61.sh`, log `logs/trace61.log`, sterownik `scratch/trace61.py`; czeka na koniec `reads2`, buduje obrazy `stock` i `trace`, mierzy trace/stock/trace/stock i tryb per operacja, wynik `output/explore/loop3/trace61.jsonl` i katalog `trace61/`; na końcu przywraca silnik `latest`, NP=12.

## Pomiar: powtórka układu serwera (`reads2`, zakończona część `rep*`)

Krótka odpowiedź na ~3300 zimnych tokenach, 12 wątków, 144 pytania na komórkę, kolejność ABAB: domyślnie (`--kv-unified`) 1,785 / 1,774 s na pytanie, bez niego i z `-b 2048 -ub 2048` 1,487 / 1,478 s, czyli -17%.
Powtórzyło się. Skutek: punkt odniesienia dla zimnych dokumentów z krótką odpowiedzią schodzi z ok. 1,78 do 1,48 s; każdy przyszły test używa tego układu w linii ramion stałych.
Anomalia nr 1 (sekcja 4 w `ideas/leads-and-facts.md`): `-ub 2048` pomaga tylko bez `--kv-unified`, a z nim szkodzi (2,12 s). Przyczyna nieznana; `trace61` może ją pokazać.

## Runda 61: Wycinki uwagi według przebiegów w mieszanej partii (soczewka: anomalia)

Mechanizm: łatka tnie mieszaną partię (ubatch) na granicach slotów, więc każdy token czyta tylko komórki własnej sekwencji; do tego reguła składu partii z modelu kosztu (każde przejście wag niesie krok dekodowania). Wynik bez zmian.
Podstawa: anomalia nr 1; przyczyna sprawdzona w źródle (`get_n_kv_slices` zwraca 1 dla przebiegów nierównej długości). Czytanie 2528 tok/s przy 1 wątku, 1265 przy 12.
Przewidywanie ideatora: -25% czasu na pełnym dokumencie z myśleniem przy 12 wątkach (17,2 -> 12,7 s na pytanie), -7% na 3000 tokenach. Rywal: `-ub 2048` bez `--kv-unified`, najnowsze wydanie, vLLM (tam każde zapytanie ma własne KV).
Literatura: ZAJĘTE. Szkic PR #32337 w llama.cpp (15.11.2026) robi dokładnie to i podaje tę samą przyczynę; FlashInfer i POD-Attention mają to w innych silnikach. Runda zamknięta bez GPU.
Przyczyna anomalii nr 1 jest przez to potwierdzona z drugiej strony. Test silnika na mieszanym obciążeniu musi mieć rywala bez `--kv-unified` z `-ub 2048`.

## Runda 62: Czytanie w cieniu dekodowania (soczewka: anomalia)

Mechanizm: dwa konteksty na tych samych wagach i dwa strumienie CUDA naraz: jeden tylko czyta prompty (granica: obliczenia), drugi tylko dekoduje (granica: szyna pamięci). Podstawa: 72-85 W przy czytaniu, 35-41 W przy dekodowaniu (`logs/kvprec-power.csv`).
Przewidywanie: +30% przepustowości ponad rundę 61. Rywal: Semi-PD / Bullet (podział jednego GPU), dwa serwery pod MPS. Test zabijający: dwa serwery naraz, suma znormalizowanych przepustowości poniżej 1,15 = koniec.
Literatura: ZAJĘTE. Bullet (2504.19516), semi-PD (2504.19867) i MuxWise (2504.14489, był w SGLang) robią to na jednym GPU i podają ten sam argument o dwóch różnych ograniczeniach. Runda zamknięta bez GPU.

## Runda 63: Widoki sprawdzone przez bazę (soczewka: obciążenie)

Mechanizm: wiele pytań o tę samą bazę danych (text-to-SQL). Pierwsze pytania dostają myślenie, ich SQL jest wykonywany, a każde złączenie, które działa i zwraca wiersze, trafia jako widok do buforowanego opisu schematu; kolejne pytania idą bez myślenia i mogą używać widoków.
Podstawa: brak własnego pomiaru; ruch nigdy tu niemierzony. Przewidywanie: do 2 pkt od myślenia przy 0,2x czasu (BIRD mini-dev). Rywal: SQL z myślenia jako przykłady few-shot.
Literatura: WĄSKO, runda zamknięta bez GPU jako zajęta. Widoki z historii zapytań: 2606.03145; bank z drogich napraw dla modelu bez myślenia: 2608.07213 (+4,3 do +6,2 pkt, ale -2,0 bez bramki poprawności).
Wolny element (przyjęcie widoku na podstawie samego wykonania) ma więc dane przeciwko sobie, a te same odpowiedzi jako zwykłe przykłady najpewniej zremisują.

## Pomiar: zapas na BIRD mini-dev (text-to-SQL, ruch niemierzony)

500 pytań, 11 baz SQLite, schemat 0,5-5 tys. tokenów w pamięci podręcznej prefiksu, wynik liczony przez wykonanie SQL. Ramiona: sam SQL, krótko (2-3 kroki), krok po kroku, myślenie do 16384. Skrypt `scratch/bird.py`.
Oczekiwanie zapisane przed pomiarem: sam SQL ok. 45%, krótko ok. 47%, krok po kroku ok. 50%, myślenie ok. 57% (literatura: 9B z serii Qwen ok. 60% na BIRD); czyli zapas ok. 10 pkt przy ok. 20-krotnie większej liczbie tokenów. Nowa wersja zbioru ma 460 z 500 pytań „challenging”, więc wszystko może być niżej.
Decyduje: poniżej 8 pkt nie zaczynam tu rund.

## Runda 64: Myślenie bramkowane zaskoczeniem (soczewka: obciążenie)

Mechanizm: silnik podaje logarytm prawdopodobieństwa tokenów wyniku narzędzia w chwili ich czytania; krok agenta myśli tylko wtedy, gdy wynik zaskoczył model bardziej niż zwykle w tej sesji.
Podstawa: brak własnego pomiaru; bramki na pewność odpowiedzi padły, tu sygnał dotyczy wejścia. Przewidywanie: do 1,5 pkt od myślenia na każdym kroku przy 0,45x czasu (BFCL multi-turn). Rywal: myślenie tylko w pierwszym kroku tury.
Literatura: WĄSKO, zamknięta bez GPU jako zajęta. Wybór wysiłku na krok robi Ares (2603.07915), zaskoczenie wynikiem narzędzia mierzy 2608.22676 na Qwen3-8B i ostrzega, że nie widzi podmienionego statusu. Reguła „myśl po błędzie narzędzia” najpewniej zremisuje.

Bazy pobrane (`datasets/birdsql/dev/db`), 500 z 500 zapytań wzorcowych się wykonuje. W TOKU: tmux `bird`, `logs/bird.sh`, log `logs/bird.log`, wynik `output/explore/loop3/bird.jsonl` i `bird-eval.json`; czeka na koniec `trace61`.

## Pomiar: `fork44` (część `reads2`, zakończona)

Cztery próbkowane krótkie odpowiedzi na jednym odczycie, wybór medoidu: F1 0,623 wobec 0,623 dla jednej odpowiedzi (-0,0 [-1,8; +1,7]) przy 2,04 wobec 1,74 s na pytanie. 3600 tokenów zamiast 3000: -1,9 [-5,3; +1,4] przy 2,09 s. Nic nie daje; runda 44 zostaje zamknięta.

## Runda 65: Szkice pełnej szerokości pod obciążeniem (soczewka: problem)

Start: linia „Small draft model slows Qwen3 down” z `ideas/problems.md`.
Mechanizm: każdy slot w każdym kroku oddaje dokładnie tyle samo tokenów szkicu (bez bramki pewności, w razie braku trafienia wypełniacz), więc silnik czyta KV każdego slotu raz na krok. Szkice nie ruszają bajtów: n-gramy z puli własnych wcześniejszych śladów modelu i z tekstu żądania. Szerokość d wynika z prawa kroku. Wynik identyczny jak bez szkiców.
Podstawa: krok 125 -> 176 ms, gdy szkice mają różną długość (12 slotów x 11,5 tys.); pula śladów daje 1,87 tokenu na krok przy 4 i 2,0 przy 8 tokenach szkicu.
Przewidywanie: 12 slotów, C = 2,5 tys.: krok 59 ms -> 73 ms przy d = 4 (0,3 ms na token szkicu), 1,87 tokenu na krok, czyli 39 ms na token, 1,5x szybciej niż bez szkiców. Rywal: zwykłe `ngram-*` bez wyrównania; najnowsze wydanie; stała szerokość.
Test zabijający: czas kroku przy przebiegach po 1 + d tokenów dla 12 slotów (jądro dla małych partii obejmuje tylko 2-24 tokeny). Stan: sprawdzenie literatury w toku.
Z tej samej partii nie wybrane: czytanie na dwóch torach (runda 62), czyste partie promptu (runda 61).
Test zabijający rundy 65 W TOKU: `engine/width.patch` (= trace + stała szerokość szkicu z pliku), tmux `width65`, `logs/width65.sh`, `scratch/width65.py`, wynik `output/explore/loop3/width65.jsonl` i `width65-trace.jsonl`.
Kryteria zapisane przed liczbami (12 slotów x 3 tys. tokenów, przebiegi równej długości): dalej, gdy krok przy d = 4 wydłuża się najwyżej 1,30x wobec d = 0 (przewidywane 1,22x); koniec, gdy ponad 1,5x, bo wtedy 1,87 tokenu na krok daje poniżej 1,25x. Pomiędzy: liczę najlepsze d z pomiaru.
BIRD czeka teraz także na `width65`.
Runda 65, literatura: ZAJĘTE. SSSD (2411.05894) ma pulę n-gramów z wcześniejszych odpowiedzi i regułę długości z modelu sprzętu; vLLM i SGLang wyrównują szerokość szkicu; NVIDIA (09.2026) podaje regułę dla długiego kontekstu. Zostaje obejście wady llama.cpp.
Test `width65` biegnie dalej jako POMIAR (czas kroku przy 24-200 tokenach na przejście, dotąd niemierzony): jeśli d = 4 kosztuje mało, spekulacja z pulą wchodzi do linii ramion stałych dla myślenia pod obciążeniem.

## Runda 66: Spekulacja ścisła tylko w odpowiedzi (soczewka: odwrócenie)

Mechanizm: szkice n-gramowe; w ukrytym bloku myślenia token szkicu przechodzi, gdy jego logit jest blisko najlepszego (próg tau ok. 0,3), po `</think>` tylko dokładna zgodność. Podstawa: dwa przebiegi tego samego promptu zgadzają się słowo w słowo średnio przez 1,8 tokenu, więc większość odrzuceń to prawie remisy.
Przewidywanie: 2,8 zamiast 1,9 tokenu na krok, -30% czasu serwera przy 12 slotach, dokładność do 2 pkt. Rywal: ta sama budowa z tau = 1. Ryzyko: 2610.23818 podaje, że łagodna zgoda wydłuża myślenie 1,54x. Test zabijający: `n_probs=10` na 80 przebiegach, powtórka offline, poniżej 2,4 tokenu na krok = koniec.
Literatura: ZAJĘTE. TensorRT-LLM ma to jako flagę (`use_relaxed_acceptance_for_thinking`), vLLM PR #45229 miał tę samą regułę także dla n-gramów. Na Qwen3-8B łagodna zgoda zbiła dokładność AIME24 z 0,70 do 0,23-0,30 (2610.23818). Zamknięta bez GPU.

## Runda 67: Przeszczep myśli (soczewka: odwrócenie)

Mechanizm: pytania o wspólnym wstępie; pierwsze myśli w pełni, a jego myśl jest jednym przejściem oceniana pod promptem każdego następnego pytania; zostają komórki do pierwszego tokenu poniżej tau, dalej pytanie myśli samo.
Podstawa: 39% myśli na AR-LSAT (2340 tokenów) poprzedza pierwszą opcję. Przewidywanie: -15% sekund na pytanie przy 88,7% +-2. Rywal: bezwarunkowe wklejenie początku cudzej myśli. Test zabijający: mediana prawdopodobnego początku poniżej 800 tokenów.
Literatura: WĄSKO (SSBD, SPEC-RL, Retrieval-of-Thought). Ograniczenie offline na 115 myślach (`scratch/graft67.py`): własna treść pytania pojawia się po medianie 157 tokenów [129; 184], do odziedziczenia 5,5% wyjścia. Odpada bez GPU. Bez kontynuacji: przyczyną jest brak wspólnej części, a nie błąd metody.

Partia 1 zamknięta (rundy 61-67): 6 zajętych, 1 odpadła w rachunku, 0 min GPU. Wniosek: trzy soczewki naraz znalazły tę samą wadę silnika, a szkic naprawy już jest u twórców llama.cpp.

### Wynik pomiaru „gdzie idzie czas kroku” (`trace61`, dwa przebiegi na obraz, zgodność do 1%)

* Dekodowanie: 88-97% czasu to czekanie na GPU; próbkowanie 0,12 ms na slot. Wagi 36 ms, KV 22,8 ms przy 12 x 3 tys., 44,6 przy 24 x 3 tys. Prawo kroku działa do 48 slotów (72,8 wobec 71,5 ms). Oczekiwanie „praca CPU 18 ms przy 48 slotach” było błędne: jest ok. 6 ms. Brak anomalii i brak marnotrawstwa w czystym kroku.
* Czytanie: 512 tokenów jednego slotu 165 ms, z tego 143 ms to mnożenie przez wagi (0,28 ms na token). Anomalia nr 1 wyjaśniona wprost: partia mieszająca 12 slotów po 3 tys. trwa 407 ms, bo uwaga rośnie z 5 do 246 ms.
* Wniosek dla soczewki `silnik`: poza mieszanymi partiami (runda 61, zajęte) nie ma w kroku zbędnej pracy powyżej 20% udziału. Czas można skrócić tylko mniejszą liczbą tokenów, mniejszą liczbą bajtów lub większą liczbą tokenów na przejście.

# Partia 2 (soczewki: problem, analogia; potem anomalia i silnik)

## Runda 68: Ślepe kroki (soczewka: problem, linia „Low-bit KV saves bytes, not attention time")

Mechanizm: dla każdego tokenu i slotu silnik decyduje, czy krok czyta dokument. Szeroki krok tylko przy kopiowaniu z dokumentu (ostatnie 2-3 tokeny to jego n-gram), na początku zdania lub po niepewnym tokenie; w pozostałych lista komórek pomija dokument. Niczego się nie usuwa.
Podstawa: składnik kontekstu 0,611*k*C; tylko 30-31% tokenów myślenia leży w 3-gramie skopiowanym z dokumentu. Przewidywanie: ok. 70% ślepych kroków, QuALITY z pamięci podręcznej 93 -> 61 ms na krok, dokładność do 2 pkt od 0,806. Rywal: ten sam udział ślepych kroków losowo lub okresowo.
Test zabijający (serwer stock, ok. 10 min): 20 myśli x 40 miejsc, jeden token z dokumentem i bez; koniec, gdy najlepszy token zgadza się w mniej niż 60% miejsc albo wyzwalacz przeoczy ponad 20% miejsc, które się zmieniają. 
Literatura: WĄSKO. Deklaratywna uwaga (2609.02737) chowa dokument krok po kroku, ale na życzenie modelu i nie działa w myśleniu; SparseRepairer (2611.38285) ma wyzwalacz z entropii i pokazuje, że KV pisane przez ślepe kroki kosztuje 8 pkt. Wolne: wyzwalacz z samego tekstu, w myśleniu. Test jest wart 10 min, bo właśnie tam rywal zawodzi.
Test zabijający `scratch/blind68.py` (40 zapisanych myśli QuALITY x 8 bloków x 6 kolejnych tokenów; kryteria jak wyżej, na miejscach 2-6 bloku). Dodatkowo przed liczbami: wyzwalacz musi przeoczyć co najmniej 1,5x mniej zmienionych miejsc niż losowe szerokie kroki przy tym samym udziale. 
Wynik (1600 miejsc, 3 min GPU): ten sam najlepszy token bez dokumentu 0,797 [0,758; 0,836] (warunek 0,60 spełniony), ale wyzwalacze przeoczają 0,435-0,926 zmienionych miejsc (wymagane <= 0,20); najlepszy tylko 1,24x lepszy od losowania. ODPADA. Przyczyna: pierwsze słowo faktu z dokumentu pojawia się, zanim jest jakikolwiek skopiowany n-gram.

## Runda 69: Skracanie wyniku narzędzia przez świadków (soczewka: problem, linia „Eliding old tool output breaks the cached prefix", 2612.11419)

Mechanizm: wynik narzędzia jest cały przez jeden krok agenta; potem brama zostawia tylko zdania, które mają wspólny 3-gram z myślą lub akcją tego kroku, reszta zamienia się w uchwyt. Cięcie jest zawsze przy końcu promptu, więc pamięć prefiksu prawie nie cierpi.
Przewidywanie: -15% czasu serwera przy 5 wyszukiwaniach, -31% przy 10, F1 do 2 pkt. Rywale: skracanie partiami, okno ostatniego wyniku, streszczenie. Test zabijający offline: świadkowie zachowują akapit wspierający każdego skoku w co najmniej 85%. Stan: literatura w toku.
Test offline (`scratch/witness69.py`, MuSiQue, 200 zapisanych myśli nad całym dokumentem, 471 skoków, 3-gramy, zostaje 8-13% tekstu). Próg był zapisany nieprecyzyjnie, więc podaję wszystkie odczyty: jakiekolwiek zdanie akapitu wspierającego 0,862 / 0,833 skoków (dwa zbiory, wszystkie pytania), 0,925 / 0,935 przy samych poprawnych; zdanie z odpowiedzią skoku 0,806 / 0,795, przy poprawnych 0,860 / 0,883; wszystkie skoki pytania naraz tylko 0,61 / 0,58. 4-gramy wyraźnie gorsze (0,60-0,68). Wynik graniczny: nie zabija i nie potwierdza. Uwaga: to myśl nad całym dokumentem, a nie myśl jednego kroku agenta.
Literatura: WĄSKO (ContextRender 2609.37743 ma ten sam sygnał na całych wynikach, ScalableRAG i AgentDiet ten sam moment cięcia). Zamknięta bez GPU: świadek z definicji powtarza słowa myśli, która zostaje w prompcie, więc kontrola (usunięcie całego wyniku po jednym kroku) najpewniej zremisuje, a zachowanie wszystkich skoków to tylko ok. 0,6.
Nie wybrane z tej soczewki: wznawianie porzuconych myśli, praca CPU według fazy modelu.

## Runda 70: Tablica wszystkich rozwiązań jako kontekst (soczewka: analogia, końcówki szachowe)

Mechanizm: jedno myślenie na zestaw AR-LSAT pisze zasady jako program, procesor wypisuje wszystkie legalne ustawienia, a cała tabela trafia do wspólnego zapamiętanego prefiksu. Każde pytanie to zwięzłe filtrowanie wierszy; żadne pytanie nie jest tłumaczone na kod. Zwykłe myślenie, gdy tabela jest pusta, ma ponad 100 wierszy albo żaden wiersz nie pasuje.
Podstawa: mediana 12 ustawień na zestaw; w rundzie 58 zawodziło tłumaczenie pytań (56 ze 110 bez jednoznacznej opcji). Przewidywanie: 85-88% przy ok. 16 s na pytanie wobec ok. 74% linii ramion stałych. Rywal: potok rundy 58 (85,2% przy 23,4 s). Uwaga: sekundy AR-LSAT były modelowane i zaniżone, więc test musi mieć zegar.
Test zabijający: 40 zapisanych programów, zwięzłe odpowiedzi, ok. 10 min GPU; koniec poniżej 75% na zestawach z poprawnym programem.
Literatura: WĄSKO (ARM 2104.06598, Logic-LM, VERUS-LM, Sleep-time Compute). Wolne: pełna tabela rozwiązań jako kontekst dla trybu bez myślenia. Testuję, bo jest co bronić tylko wtedy, gdy tabela wyraźnie pobije tłumaczenie pytań na kod, a test kosztuje ok. 10 min.
Doprecyzowanie kryteriów przed liczbami (`scratch/table70.py`, dev 20-40, programy P1 i P2 z rundy 58, 35 z 40 ma 1-100 ustawień): dalej tylko, gdy na zestawach z poprawnym programem lepsze z ramion z tabelą (`terse`, `cot`) ma co najmniej 75% ORAZ co najmniej 3 pkt więcej niż tłumaczenie na kod bez poprawek na tych samych pytaniach. „Poprawny program" = co najmniej 2 pytania rozstrzygnięte kodem i żadne źle (używa odpowiedzi wzorcowych, więc tylko do testu). Zbiór był już użyty w rundzie 58: to test zabijający, nie potwierdzenie.
Wynik (`output/explore/loop3/table70.jsonl`, 382 odpowiedzi, 44 min GPU): na zestawach z poprawnym programem z tabelą zwięźle 0,342 / 0,441 (P1 / P2), krok po kroku 0,697 / 0,559 przy ok. 2200 tokenach; tłumaczenie na kod 0,618 / 0,603; myślenie do 4096 bez tabeli 0,868. Krok po kroku minus kod +2,1 [-17,2; +20,6]. ODPADA (wymagane 0,75 i +3). Przyczyna: bez myślenia model nie filtruje listy; zapowiada filtrowanie i go nie robi albo myli wiersze (anomalia w pliku faktów, runda 99).

## Runda 71: Niepodrabialne odwołania (soczewka: analogia, bezpieczeństwo przez uprawnienia)

Mechanizm: brama pamięta każdy identyfikator, e-mail i ścieżkę z rozmowy i wyników narzędzi; gramatyka dopuszcza w argumencie tylko wartość już widzianą, a narzędzie bez takiej wartości jest zablokowane. Prompt bez zmian.
Przewidywanie: +8 pkt bez myślenia na BFCL wieloturowym lub WorkBench przy najwyżej 1,05x czasu. Rywal: gramatyka ze schematu i ponowienie po błędzie. Test zabijający: na procesorze, co najmniej 97% wzorcowych odwołań widzianych wcześniej w sesji; potem jeden przebieg, koniec, gdy zmyślone odwołania to mniej niż 10% błędów. 
Literatura: ZAJĘTE. FactorSpec (2611.02297) ma tę listę wartości jako punkt odniesienia na Qwen3-8B bez myślenia; na BFCL wieloturowym zysk ok. 0,64 -> 0,66, czyli w szumie. Zamknięta bez GPU.

## Runda 72: Scalanie gałęzi SQL po wynikach pośrednich (soczewka: analogia, Viterbi)

Mechanizm: 12 gałęzi bez myślenia pisze SQL jako ciąg CTE na wspólnych komórkach schematu; na granicy CTE brama wykonuje każdą gałąź, równe tabele scala (prawdopodobieństwa się dodają), a wolne sloty rozgałęzia od nowa.
Przewidywanie: BIRD mini-dev +7 wobec zwykłego SQL, +3 wobec rywala (12 niezależnych próbek z głosowaniem), najwyżej 0,25x czasu myślenia. Test zabijający: najpierw zapas z pomiaru `bird`; potem koniec, gdy mniej niż 30% gałęzi powtarza się na pierwszej granicy albo styl CTE traci ponad 2 pkt. 
Literatura: ZAJĘTE. VBSiX (1811.01090) scala stany po wyniku wykonania i sumuje prawdopodobieństwa; Query and Conquer (2503.24364) głosuje na częściowym SQL na BIRD bez treningu. Zamknięta bez GPU.
Nie wybrane z tej soczewki: JIT śladów agenta (blisko spekulatywnych akcji).

# Partia 3 (soczewka silnik; anomalia w toku)

Wspólna podstawa: pomiar `trace61`: czytanie 512 tokenów to 165 ms, z tego 107 ms warstwy feed-forward, 36 ms projekcje uwagi. Token dokumentu płaci tyle samo co token pytania.

## Runda 73: Głębokość czytania na żądanie (soczewka: silnik)
Tokeny akapitów liczone tylko do warstwy L (ok. 20 z 36), stan zostaje zapamiętany; akapit, na który patrzy pytanie lub generowany tekst, dostaje resztę warstw dopiero wtedy. Przewidywanie: ok. 30% mniej czasu na zwięzłą odpowiedź z 3000 tokenów, strata najwyżej 1,5 F1. Rywale: jednorazowe odcięcie tokenów w środkowej warstwie (FastKV, GemFilter), 2000 tokenów w pełnej głębi.
Test zabijający: okno 512 w warstwach powyżej L = 18/24/30 (dolna granica „bez żadnego doliczania"); 300 pytań; gdy L = 24 traci ponad 6 F1, powtórka ze złotymi akapitami w pełnej głębi i koniec przy stracie ponad 2. 
Literatura: ZAJĘTE. LazyLLM (2407.14057) trzyma stany odciętych tokenów i wznawia je na żądanie uwagi generowanego tokenu; SlimInfer robi to blokami. Zamknięta bez GPU.

## Runda 74: Pamięć schodkowa dla długich myśli (soczewka: silnik)
Token myśli trzyma komórki w dolnych warstwach na stałe, a w górnych 18-24 tylko do wieku 1024 tokenów; prompt zawsze widoczny. Przewidywanie: AR-LSAT do 8192, 12 slotów: 15-20% mniej czasu, dokładność do 2 pkt. Rywal: to samo okno we wszystkich warstwach (już przegrało).
Test zabijający: 115 zapisanych myśli przez oba silniki; koniec, gdy najlepszy token zmienia się w ponad 3% miejsc za 2048 albo ponad 5% podanych odpowiedzi się zmienia. 
Literatura: ZAJĘTE. LightTransfer (2410.13846) robi okno w połowie warstw bez treningu, także na długim myśleniu, i traci 5-7 pkt; Prefix Sliding (2608.26070) zostawia prompt. Krótkie okna wydłużają myśli. Zamknięta bez GPU.

## Runda 75: Czytanie samą uwagą (soczewka: silnik)
Powyżej warstwy ok. 12-18 tokeny akapitów pomijają blok feed-forward; pytanie i generowany tekst idą przez całą sieć. Przewidywanie: -43% czasu czytania przy pominięciu 24 z 36 warstw, strata najwyżej 2 F1 (2000 zamiast 3000 tokenów traci ok. 5). Rywal: 2000 tokenów w pełni; to samo pominięcie dla wszystkich tokenów.
Test zabijający: szybka łatka zerująca wynik bloku, od warstwy 12/18/24, 300 pytań; koniec, gdy od warstwy 18 strata przekracza 3 F1. 
Literatura: ZAJĘTE. SlimPrefill (2612.10178, 7.12.2026), POP (2602.03295) i RidgeFill (2611.09709, łatka llama.cpp, Qwen3-8B). POP na HotpotQA: 65,5 -> 63,1 przy 1,37x i 34,7 przy 1,67x, więc nasze -43% leży za urwiskiem. Zamknięta bez GPU.
Nie wybrane z tej soczewki: wspólny zestaw neuronów dla partii.

### Wynik pomiaru `width65` (szkice równej szerokości, bez akceptacji)

12 slotów x 3 tys.: d = 0/1/2/4/8/16 -> 62,4 / 67,1 / 77 / 76,9 / 82,6 / 126,5 ms. 12 x 12 tys.: 127,5 / 133 / 141 / 146 / 156 / 188. Przy d = 4 krok rośnie 1,23x i 1,14x (przewidywane 1,22x), czyli kryterium rundy 65 byłoby spełnione. Z odtworzonym 1,87 tokenu na krok to modelowo ok. 1,5x szybsze myślenie. Metoda jest opublikowana (SSSD), więc to nowy RYWAL dla każdej metody przyspieszającej myślenie, nie nasza metoda. Zysk nie był mierzony zegarem. Część komórek ma tylko jedno okno 2,2 s.

## Runda 76: Przerwanie na luce (soczewka: anomalia nr 2)

Mechanizm: myślenie startuje na 1000 tokenów; gdy myśl sama napisze, że czegoś brakuje, brama dokłada w otwartą myśl ok. 700 tokenów znalezionych tym zdaniem. Przewidywanie: F1 jak przy 3000 tokenów, 25-30% mniej czasu.
Odtworzona anomalia: +24,5 i +22,1 F1 tam, gdzie sygnał jest, ok. zera gdzie go nie ma. Test offline zapytania (`scratch/gap76.py`): pytanie + dotychczasowa myśl znajduje brakujący tekst w 0,52 / 0,57 przypadków, samo pytanie w 0,29 / 0,26, samo zdanie o luce 0,43 / 0,34 (różnica w szumie).
ODPADA z powodu zapasu: zwięzła odpowiedź na 3000 tokenów ma 0,574 przy ok. 1,7 s, myślenie na 3000 tokenów 0,596 przy ok. 6,2 s (model), pełny dokument też 0,596. Metoda leżałaby między nimi, a luka 2 pkt jest poniżej progu 8. Literatura (zlecona przed rachunkiem): WĄSKO, blisko zajętej (ReaLM-Retrieve 2604.26649 wstrzymuje myśl i dokłada tekst). Sygnał zostaje jako anomalia dla zadania z szeroką luką.

## Runda 77: Zegar egzaminacyjny (soczewka: anomalia nr 4)

Mechanizm: jedna myśl na wszystkie pytania zestawu AR-LSAT; gdy pytanie przekroczy ok. 3000 tokenów, brama wpisuje w myśl „zostawiam pytanie k, idę do k+1", a niedokończone pytania idą osobno. Podstawa: pytania, do których wspólna myśl nie doszła, mają 0,24 zamiast 0,84.
Przewidywanie: ok. 84% przy ok. 3700 tokenach na pytanie wobec ok. 79% linii. Rywale: wspólna myśl z limitem 32k; wspólna myśl + osobne pytania głodzone (odtworzenie: 83,5% przy 4305 tokenach, dokładnie na linii). 
Literatura: WĄSKO (2608.07968 opisuje to samo głodzenie i podpowiedzi „pomiń”). Ograniczenie offline (`scratch/clock77.py`, zegar idealny, koszt z prawa kroku): najlepszy wycinek 4000 tokenów daje 0,871 przy 33,5 s, +2,6 [-4,7; +10,2] nad linią, a linii brakuje jej najlepszego punktu (stop przy pierwszym wyniku, 0,887 w odtworzeniu rundy 58; uproszczone wyrażenie w tym skrypcie dało błędnie 0,600). ODPADA bez GPU: tokeny wspólnej myśli są drogie przez długi kontekst.
Nie wybrane z tej soczewki: czytanie z głębokością według rangi (wariant rundy 75), cofanie po pętli (leży na linii ramion stałych).

Partia 3 zamknięta (rundy 73-77): 3 zajęte, 2 odpadły w rachunku.

# Partia 4 (zwiadowcy: ruch agentów, ograniczenia prac 09-12.2026, 10 nowych otwartych problemów; soczewki: obciążenie, anomalia na liczbach szybkości)

## Runda 78: Wydrukowana kostka (soczewka: obciążenie, wiele pytań do jednej tabeli)
Brama bez modelu liczy raz dla każdej wartości w kolumnie numery wierszy, liczność, sumy, min/max, kolejność; wydruk (do 2x tokenów tabeli) trafia do zapamiętanego prefiksu, a pytania idą zwięźle bez myślenia. Podstawa: w teście 70 model bez myślenia zapowiada filtrowanie, ale go nie wykonuje (zwięźle ok. 24% z tabelą).
Przewidywanie: WikiTableQuestions +8 pkt nad zwięzłą odpowiedzią przy najwyżej 1,3x czasu. Rywale: SQL z wykonaniem bez myślenia; ogólne statystyki kolumn tej samej długości. Test zabijający: 25 tabel, 200 pytań, ok. 25 min; koniec, gdy myślenie minus zwięźle < 8 pkt albo kostka minus lepsza kontrola < 3 pkt. 
Literatura: ZAJĘTE. TaCube (2205.12682) i TableRouter (2611.32006). Ostrzeżenie też dla rundy 70: 2611.13597 mierzy na Qwen3-8B bez myślenia ok. 1% z pełną listą policzonych faktów i 81% z samymi potrzebnymi. Zamknięta bez GPU.

## Runda 79: Myślenie tam, gdzie zmieni dopasowanie (soczewka: obciążenie, łączenie rekordów)
Tani werdykt jednym tokenem dla każdej pary, przydział jeden do jednego, a myślenie tylko dla par o koszcie zredukowanym bliskim zera (zmiana jednego werdyktu zmienia dopasowanie); potem ponowny przydział. Przewidywanie: F1 do 1 pkt od myślenia nad wszystkimi parami przy najwyżej 0,2x czasu. Rywale: werdykty + algorytm węgierski bez myślenia; myślenie nad najmniej pewnymi parami w tej samej liczbie.
Test zabijający: 480 par, ok. 30 min; koniec, gdy sam algorytm węgierski zamyka 70% luki albo kontrola pewności remisuje. 
Literatura: ZAJĘTE. 2611.19770 (15.11.2026) robi to na tych samych zbiorach: drogi wynik tylko tam, gdzie może zmienić przydział. Zamknięta bez GPU.

## Runda 80: Myślenie ustawia próg (soczewka: obciążenie, małe grupy pod jednym kryterium)
Tani logit tylko porządkuje grupę (np. 36 prac do jednego pytania), a myślenie szuka granicy przyjęte/odrzucone zaszumionym wyszukiwaniem binarnym: 6-8 myśli zamiast 36. Przewidywanie: SciEntsBank co najmniej 73% wobec 66% / 75% przy najwyżej 0,25x czasu. Rywale: jedna myśl na całą grupę; jeden próg globalny z tej samej liczby myśli.
Test zabijający: 12 pytań, 400 odpowiedzi, ok. 30 min; koniec, gdy AUC w pytaniu < 0,80 albo luka < 8 pkt. 
Literatura: WĄSKO (ACTIS 2611.35595, Oasis 2611.24518, zaszumione wyszukiwanie binarne 1610.09730). Wolne: małe grupy po 30-40 prac, gdzie progi z próbkowania mają za mało danych. Testuję, bo jeden przebieg pozwala policzyć wszystkie ramiona offline.
Kryteria przed liczbami (`scratch/cut80.py`, zbiór treningowy, 12 losowych pytań, werdykt / zwięźle / myślenie do 1024 na każdej pracy oraz cała grupa naraz): dalej tylko, gdy AUC >= 0,80, myślenie minus werdykt >= 8 pkt ORAZ 7 myśli z wyszukiwaniem daje >= 3 pkt nad kontrolą (te same 7 myśli przy progu globalnym) i nie jest gorsze od zwięzłej odpowiedzi na wszystkie prace.
WYNIK (17 min GPU, 434 odpowiedzi, 12 pytań): ODPADA. AUC 0,917 (spełnione), ale myślenie minus werdykt +6,2 [+0,7 +13,7] (< 8), a wyszukiwanie z 7 myślami 0,846 wobec 0,871 kontroli (-2,5 [-5,0 -0,2]) i 0,846 terse na wszystkim. Najlepsze tanie ramię nie myśli wcale: werdykt z progiem z innych pytań 0,866, +3,0 [+0,5 +6,2] nad myśleniem na każdej pracy. Przyczyna: nauczyciel (myślenie) sam jest za surowy, a granica prawie nie zależy od pytania. Bez kontynuacji (zapas i kontrola).

## Runda 81: Rozgałęzienia po obszarach z ponownym połowem (soczewka: obciążenie, wypisz wszystkie klauzule)
Gałęzie na wspólnych komórkach dokumentu zaczynają od pierwszych słów swojego obszaru; drugi zestaw ma obszary przesunięte; z pokrycia obu szacuje się, ile jeszcze brakuje, i tylko nienasycone obszary dostają kolejną gałąź. Przewidywanie: CUAD F1 co najmniej 0,58 przy najwyżej 0,3x czasu pytań o każdy typ klauzuli. Rywale: osobne kawałki dokumentu; stałe dwa zestawy gałęzi.
Test zabijający: 12 kontraktów, ok. 20 min; koniec, gdy kawałki remisują albo stałe dwa zestawy są w 2 pkt. 
Literatura: WĄSKO (extraction-recall stosuje ten sam estymator do dwóch przebiegów LLM; LangExtract ma stałą liczbę przebiegów). Zamknięta bez GPU: dwa przebiegi tego samego modelu gubią te same klauzule, więc szacunek wychodzi za niski (podawane -22% na CUAD), a w jednym obszarze jest za mało klauzul na estymator.

## Runda 82: Rozgałęzienie z eliminacją (soczewka: anomalia, cena wiersza na wspólnych komórkach)
Dodatkowy wiersz na komórkach, które slot i tak czyta, kosztuje 0,2-0,3 ms, a kolejny token myśli ok. 5,2 ms. Gdy myśl zaczyna sprawdzać opcje A-E, silnik rozdziela slot na 5 wierszy „Opcja X:"; gdy cztery są obalone, najdłuższy wiersz jest zabijany, a jego opcja wygrywa przez eliminację. Niejasny wynik wraca do zwykłego myślenia.
Przewidywanie: AR-LSAT, wobec myślenia do 8192 zatrzymanego przy pierwszym wyniku: 0,73x czasu serwera (26,4 -> 19,3 s), dokładność do 2 pkt; bez eliminacji 0,83x. Odtworzenie ideatora na dwóch zbiorach: 0,71 [0,67; 0,76] i 0,77 [0,72; 0,82] długości sekwencyjnej. Rywal: to samo rozgałęzienie czekające na wszystkie wiersze.
Test zabijający: (1) bez GPU, ręczny przegląd 20 przeglądów opcji, koniec, gdy ponad jedna trzecia korzysta z wyniku wcześniejszej opcji; (2) 40 pytań na bramie, koniec, gdy dokładność spada o ponad 5 pkt albo druga najdłuższa gałąź przekracza 60% przeglądu sekwencyjnego. 
Literatura: WĄSKO (MPLM 2607.01077, 2503.20533). Sprawdzający znalazł lukę w logice, więc nowe kryterium przed liczbami: eliminacja ma dać >= 10% czasu ponad lepszą kontrolę.
Rachunek poprawiony (`scratch/fan82.py`, dwa zbiory, bezbłędne oceny): czekanie na wszystkie 0,85 / 0,86; pierwsza możliwa opcja 0,76 / 0,81; obie reguły razem 0,72 / 0,78. Eliminacja dodaje tylko 0,940 [0,917; 0,963] i 0,957 [0,928; 0,980]. ODPADA bez GPU. Rozgałęzienie żywej myśli z regułą „pierwsza możliwa" zostaje jako trop.

## Runda 83: Notatki w cieniu (soczewka: anomalia, ta sama cena)
Co 1024 tokeny dodatkowy wiersz na komórkach myśli pisze notatkę (ok. 150 tokenów), a myśl biegnie dalej; potem stare komórki myśli znikają, zostają prompt i notatki. Przewidywanie: 0,75x / 0,66x / 0,59x czasu przy 12 / 24 / 48 slotach, dokładność do 3 pkt. Rywal: te same notatki pisane po kolei (0,85x / 0,74x / 0,66x), więc nasze jest tylko ok. 11%.
Test zabijający: notatki po kolei, 40 pytań; koniec przy stracie > 4 pkt albo myśleniu dłuższym o > 25%. 
Literatura: ZAJĘTE. Slipstream (2605.08580) streszcza równolegle na wspólnych komórkach, AsyncReasoning (2512.10931) ma dwa wątki na jednym KV. Zamknięta bez GPU.
Nie wybrane z tej soczewki: sprawdzenia w cieniu.

# Partia 5 (soczewki: problem, odwrócenie)

Wspólny element rund 84, 86, 87: silnik jednym przejściem mierzy prawdopodobieństwo ZAPISANEGO tekstu w zmienionym kontekście; nikt nie jest pytany o opinię. Potrzebna mała łatka: logity dla wskazanego odcinka promptu (b12444 zwraca je tylko dla tokenów generowanych).

## Runda 84: Podmiana pytania (soczewka: problem, pamięć podręczna na podobne pytania)
Wpis pamięta prawdopodobieństwa tokenów odpowiedzi pod WŁASNYM pytaniem. Przy trafieniu silnik czyta nowe pytanie + zapisaną odpowiedź i porównuje; odpowiedź idzie do użytkownika, gdy żadne okno tokenów nie stało się dużo mniej prawdopodobne. Podstawa: vCache trafia 13,1% przy 1,8% błędów, a sąsiad nadaje się dla 50% zapytań (150 tys. zapytań w `output/`).
Przewidywanie: 13% -> co najmniej 28% przy 1,8% błędów. Rywale: sędzia jednym tokenem; prawdopodobieństwo tylko pod nowym pytaniem. Test zabijający: 600 oznaczonych par, podobieństwo 0,80-0,99; koniec przy AUC < 0,85 albo < 0,05 nad oboma rywalami. 
Literatura: WĄSKO (NDSS 2026: perplexity odpowiedzi pod nowym pytaniem, przeciw zatruciom; 2607.04223; LaCache 2608.01718). Wolne: stare pytanie jako punkt odniesienia + maksimum po oknie tokenów. Test GPU uzasadniony: zapas ok. 35 pkt trafień, a element daje się oddzielić jedną kontrolą (samo nowe pytanie, ten sam model). Kryteria bez zmian; dochodzi średnia zamiast okna jako kontrola. 
Korekta przed testem: etykiety zbiorów vCache są zepsute w trudnym obszarze. SearchQueries: z 3274 par o tych samych słowach 1287 (39%) ma etykietę „nie nadaje się"; LmArena: 668 z 3488 (19%), w tym 633 pary o identycznym tekście. Zapas „13% -> 50%" nie jest więc wiarygodny (część błędów i część zapasu to szum etykiet), a SearchQueries nie zawiera odpowiedzi. Test przechodzi na pary oznaczone przez ludzi: Quora (GLUE, 300 par, podobieństwo bge-m3 0,80-0,99) i pytania medyczne (MQP, 300 par, 0,65-0,99).
Kryterium (bez zmian, doprecyzowane przed liczbami): okno wybrane na połowie A; na połowie B średnia AUC z dwóch zbiorów >= 0,85 oraz >= 0,05 nad KAŻDYM z rywali: samo nowe pytanie (najlepsze okno), sędzia „ta sama odpowiedź na oba pytania", sędzia „odpowiedź pasuje do pytania". Inaczej koniec.
Test: `scratch/swap84.py`, `logs/swap84.sh` (tmux `swap84`, czeka na cut80), wynik `output/explore/loop3/swap84.jsonl`, silnik `plp`, ok. 15 min. BIRD przesunięty za ten test.
WYNIK (6 min GPU, 600 par): ODPADA. AUC na odłożonej połowie 0,647 (Quora) i 0,724 (medyczne), próg 0,85. Stare pytanie jako punkt odniesienia nie wnosi nic: -0,011 [-0,042 +0,016] i -0,009 [-0,044 +0,028] wobec samego nowego pytania, bo odpowiedź zachłanna ma pod własnym pytaniem prawdopodobieństwo prawie 1. Sędzia jednym tokenem lepszy na medycznych (0,872). Bez kontynuacji (kontrola). W `rounds.csv` zysk to różnica AUC x 100 na zbiorze medycznym.

## Runda 85: Tury agenta na zakładkę (soczewka: problem)
Na końcach akapitów dodatkowy wiersz jest zmuszany do wywołania narzędzia; wynik uruchamia myślenie NASTĘPNEJ tury, zatwierdzane, gdy główna myśl skończy tym samym wywołaniem (prompt jest wtedy identyczny, bo stare myśli są usuwane). Przewidywanie: 1,4x krótszy epizod (ETA: 1,33x, 24% zadań wolniejszych). Rywale: wyjście przy pierwszym stałym wywołaniu; Speculative Actions.
Test zabijający: 50 epizodów, wymuszone wywołanie co 100 tokenów; koniec, gdy końcowe wywołanie nie jest stałe przed 65% myśli w 60% tur. 
Literatura: ZAJĘTE. Interactive Speculative Planning (2410.00079), Speculative Actions (2510.04371), SPORK (2607.03333), ETA. Poza tym szablon Qwen3 zostawia myśli wewnątrz pętli narzędzi, więc identyczność promptu nie zachodzi zawsze. Zamknięta bez GPU.

## Runda 86: Streszczenie z testem regresji (soczewka: problem, pętle po streszczeniu)
Przed usunięciem historii silnik ocenia każde dawne wywołanie po pełnej historii i po streszczeniu; wywołanie, które stało się BARDZIEJ prawdopodobne, to przyszła pętla, więc brama dokłada fragment jego wyniku i testuje ponownie. Przewidywanie: zadania z pętlą 57% -> najwyżej 35%. Groźny rywal: zwykła lista dawnych wywołań dopisana do streszczenia.
Test zabijający: 60 epizodów; koniec, gdy wzrost przewiduje powtórzenia z AUC < 0,75 albo lista daje <= 37%. 
Literatura: WĄSKO (Slipstream, SuffiCE 2611.41420, FOCUS 2609.37590). Zamknięta bez GPU: zapas skuteczności to 6,6 pkt (25,1 wobec 31,7), zwykłe obcięcie do 6 z 12 rund daje 37% pętli bez treningu, a sygnał prawdopodobieństwa jest słaby (2612.08648: rho = -0,34).

## Runda 87: Usuwanie wyników przez pominięcie jednego (soczewka: problem, przestój na streszczenie)
Dla każdego starego wyniku silnik ocenia późniejsze wywołania agenta z zasłoniętymi komórkami tego wyniku; wyniki, których brak niczego nie zmienia, znikają z KV bez ponownego czytania. Przewidywanie: przestój 15x krótszy niż przy streszczeniu przy równej skuteczności, +8 pkt nad usuwaniem najstarszych. Test zabijający: epizody z rundy 86; koniec, gdy zachowany zbiór ma złote akapity mniej niż 10 pkt częściej niż „najnowsze". 
Literatura: WĄSKO (FOCUS 2609.37590, ActKV 2609.31395). Zamknięta bez GPU: nowy jest tylko estymator, a wpływ na PRZESZŁE wywołania nie jest tym, co potrzebne: zużyty wynik ma wysoką ocenę, jeszcze nieużyty zero. FOCUS potrzebuje 2-5 s na zdarzenie, więc przewaga „15x krócej niż streszczenie” nie wystarcza.

## Runda 88: Szkic napisany programem (soczewka: odwrócenie)
Długie mechaniczne wyjście (tabela -> JSON): krótka prośba o skrypt, piaskownica go uruchamia, wynik skryptu jest szkicem oryginalnego żądania, sprawdzanym po 64-128 tokenów. Przewidywanie: <= 0,2x czasu zwykłego dekodowania i 2x szybciej niż szkice n-gramowe przy wyjściu > 1,5 tys. tokenów. Rywale: n-gramy d=16; sam wynik skryptu bez sprawdzania. Test zabijający: 20 tabel x 3 polecenia; koniec, gdy mediana odcinka między niezgodnościami < 40 tokenów albo skrypt bez sprawdzania jest równie poprawny jak wyjście dosłowne. 
Literatura: WĄSKO (AgSpec 2610.01108: szkic z reguł stałych; llama.cpp PR 14739, vLLM RFC 75611: szkic od użytkownika; 2410.08806: skrypt zamiast wyjścia). Wolne: szkic z programu napisanego na żądanie przez ten sam model. Test GPU uzasadniony, bo wyjście jest identyczne z zachłannym, a groźny rywal (skrypt bez sprawdzania) daje się zmierzyć tym samym przebiegiem.
Kryteria przed liczbami (24 tabele WikiTableQuestions x 3 polecenia: dosłowne przepisanie, odwrócona kolejność bez pierwszej kolumny, przepisanie + zdanie opisu, którego skrypt nie napisze): idzie dalej, gdy czas modelowany z kosztem skryptu <= 0,35x zwykłego dekodowania i <= 0,6x n-gramów na dwóch pierwszych, <= 0,8x n-gramów na trzecim, ORAZ skrypt bez sprawdzania ma o >= 3 pkt mniej poprawnych komórek niż wyjście dosłowne na którymś z dwóch pierwszych. Jeżeli skrypt jest równie poprawny lub lepszy, zostaje tylko trzecie polecenie (część mechaniczna + część pisana) i trzeba tam pobić „skrypt + osobne żądania na zdania".
Test: `scratch/prog88.py`, `logs/prog88.sh` (tmux `prog88`, po swap84), wynik `output/explore/loop3/prog88.jsonl`, ok. 15 min.
WYNIK (15 min GPU, 72 zadania): ODPADA według kryterium. Czas wobec zwykłego dekodowania, szkic z programu / n-gramy: przepisanie 0,24 / 0,54 (spełnione), odwrócenie 0,49 / 0,55 (niespełnione), ze zdaniem 0,43 / 0,55 (0,78x, spełnione). Komórki poprawne, wyjście dosłowne / skrypt bez sprawdzania: 0,938 / 0,711, 0,482 / 0,744, 0,914 / 0,742.
Przyczyna w metodzie: przy odwróceniu samo wyjście zachłanne jest błędne, więc dokładne sprawdzanie odrzuca lepszy szkic. `scratch/prog88b.py`: 24 skrypty o dobrej liczbie wierszy i kluczach są w 100% poprawne; „skrypt przy dobrym kształcie, inaczej dosłownie" 0,950 / 0,556 / 0,957; lepsze z dwóch 0,960 / 0,822 / 0,957. Kontynuacja: runda 116.

## Runda 89: Arkusz, który sam się etykietuje (soczewka: odwrócenie, ocenianie wsadu)
Wszystkie prace do jednego pytania w jednym arkuszu z tymczasowymi etykietami; model czyta arkusz w przód i wstecz, a logity etykiet dają nowe etykiety, cięte na stałej randze. Przewidywanie: SciEntsBank +7 pkt nad pojedynczym werdyktem, w granicach 2 od myślenia, <= 0,1x czasu. Test zabijający: 12 pytań z `cut80`; koniec, gdy myślenie - werdykt < 8 pkt albo samo ponowne cięcie bez arkusza remisuje. 
Literatura: WĄSKO, blisko zajętego (Unsupervised ICL 2504.02349: ta sama pętla, 60,1 -> 79,3). Zamknięta bez GPU: wolny jest tylko odczyt wszystkich etykiet jednym przejściem, a stały arkusz w pamięci prefiksu + werdykt jednym tokenem kosztuje prawie tyle samo. Unsupervised ICL dochodzi jako rywal do rundy 80 (ocenianie prac).

## Runda 90: Wycofane odpowiedzi (soczewka: odwrócenie, rozmowa)
Brama mierzy prawdopodobieństwo nowej wiadomości użytkownika z dawnymi odpowiedziami asystenta i bez nich; gdy odpowiedzi nie pomagają jej przewidzieć, znikają z historii. Przewidywanie: +12 pkt nad pełną historią na poleceniach podzielonych na tury, strata <= 1 pkt na pytaniach nawiązujących. Test zabijający: 100 + 100 rozmów; koniec, gdy któreś stałe ramię jest w granicach 3 pkt od najlepszego na obu zbiorach. 
Literatura: WĄSKO (2602.24287, AC3 2611.00518, ERGO). Zamknięta bez GPU: na rozmowach dzielonych sufitem jest stałe pomijanie odpowiedzi (znane), a w AC3 pomijanie pomaga właśnie w turach, które nawiązują do odpowiedzi, więc nasz sygnał wskazywałby w złą stronę.

## Runda 91: Program głosujący w czasie działania (soczewka: odwrócenie, kod)
7 programów bez myślenia w jednym złożonym, który dla każdego wejścia zwraca wynik większości. Przewidywanie: LiveCodeBench 48% -> 60% przy 0,4x tokenów myślenia, +4 pkt nad wyborem jednego programu. Test zabijający: 95 zadań x 6 próbek; koniec, gdy złożony - wybór < 3 pkt albo dołożenie go przed kaskadą nie obcina jej tokenów o 15%. 
Literatura: ZAJĘTE (programowanie N-wersyjne z LLM, 2607.02808; Pointwise-FMV 2604.15618 na LiveCodeBench z Qwen3). Zamknięta bez GPU.

# Partia 6 (soczewki: anomalia, silnik, obciążenie, problem; dwóch zwiadowców)

Ideatorzy i zwiadowcy uruchomieni 2026-12-28 ok. 23:35 UTC; czekają na nich rundy od 92.
Zwiadowcy: 6 nowych otwartych problemów w `ideas/problems.md` (dwa serwery naraz na jednej maszynie, podane fakty liczone od nowa w myśli, kolejność wielu elementów w jednym prompcie). Obraz silnika sprawdzony: budowany dla `sm_121`, więc ostrzeżenie z issue 34651 nas nie dotyczy.

## Runda 92: Suma się zgadza (soczewka: obciążenie, normalizacja pozycji sprawozdań)
Procesor odtwarza z samych liczb drzewo sum w sprawozdaniu finansowym i wybiera taki wspólny przydział znaczników US-GAAP, którego zależności sum pasują do drzewa; myślenie dostaje tylko remisy. Przewidywanie: +8 pkt nad odpowiedzią bez myślenia przy < 1,2x czasu, w granicach 2 pkt od myślenia przy 0,3x. Rywal: najczęstszy znacznik dla etykiety + bge-m3. Test zabijający (procesor): koniec, gdy < 40% błędów rywala leży w naruszonej sumie naprawialnej dokładnie jednym znacznikiem albo rywal ma > 90%. 
Literatura: WĄSKO, blisko zajętego (Lazy-k 2312.03367: to samo na fakturach; AggreCol; US10089343B2). Zamknięta bez GPU: suma nie rozróżnia składników tego samego rodzica, a poprawny znacznik jest wśród 200 kandydatów tylko w 30% przypadków (FinTagging).

## Runda 93: Każde pole musi wrócić (soczewka: obciążenie, twierdzenia o tabeli)
Model pisze po jednym krótkim zapytaniu na każdy zasłonięty element twierdzenia; wszystkie odtworzone = prawda, dokładnie jeden inny = fałsz, reszta do myślenia. Przewidywanie: w granicach 1,5 pkt od myślenia przy 0,45x czasu (TabFact). Rywal: jeden program prawda/fałsz + werdykt, myślenie przy niezgodzie. Test: 300 twierdzeń, 35 min; koniec, gdy pewnych < 45% albo ich trafność < 93%, albo rywal daje tyle samo. 
Literatura: ZAJĘTE (CEDAR, PVLDB 2025; TabVer 2411.01093; LOREN). Zamknięta bez GPU; dodatkowo fałszywy element psuje zapytania o pozostałe elementy.

## Runda 94: Pokrycie przy okazji (soczewka: obciążenie, testy dla wielu gałęzi)
Tani test bez myślenia jest oceniany na wszystkich celach programu; myślenie idzie na cel, którego spełnienie zamknie najwięcej pozostałych na sekundę. Przewidywanie: równe pokrycie przy 0,25x czasu, +5 pkt pokrycia ścieżek nad zwykłą kaskadą. Rywal: pętla typu CoverUp w kolejności pliku. Test: koniec, gdy tanie testy pokrywają > 92% celów. 
Literatura: ZAJĘTE (HLPFuzz, USENIX Security 2025; TestWeaver 2508.01255; 2611.38055). Zamknięta bez GPU.

## Runda 95: Budżet błędu formularza (soczewka: obciążenie, kalkulatory medyczne)
Myślenie raz pisze wzór kalkulatora jako kod; pola z notatki czytane bez myślenia razem z drugim kandydatem; ponownie, z myśleniem, czytane są tylko pola, których zamiana zmienia wynik ponad tolerancję. Przewidywanie: +5 pkt nad myśleniem przy 0,3x czasu; +4 nad wzorem ze zwykłym odczytem. Test: 200 notatek, 15 min; koniec, gdy < 8% notatek myli pole albo druga wartość jest poprawna w mniej niż połowie. 
Literatura: WĄSKO (2609.34112: granice wyniku + pytanie tylko o wartości, które mogą go zmienić; 2610.21477: Qwen3-8B + narzędzia raz napisane 83,7%). Zamknięta bez GPU: po znanych częściach zostaje ok. 10 pkt błędów odczytu, a w skalach punktowych niemal każda zamiana zmienia wynik, więc bramka wybrałaby prawie wszystkie pola.

## Runda 96: Kafelki wag na zakładkę (soczewka: silnik)
Duża procedura mnożenia (`mul_mat_q_process_tile`, `mmq.cuh`) wczytuje kafelek wag, czeka, liczy, czeka i powtarza całe wagi dla każdych 128 kolumn (tokenów). Nowa ma wczytywać następny kafelek w trakcie liczenia bieżącego. Wyjście identyczne co do tokena.
Podstawa: czytanie 512 tokenów 165 ms, z czego wagi 143; dopasowanie z istniejących pomiarów: 26 + 15 na kafelek + 0,14 na token. Przewidywanie: 165 -> 130 ms, -15% czasu serwera na zimnych promptach z krótką odpowiedzią wobec najlepszej stałej konfiguracji (bez `--kv-unified`, `-ub 2048`, 1,48 s na pytanie). Rywal: większe `-ub`; najnowsze wydanie upstream.
Test zabijający bez zmiany procedury (`scratch/tile96.py`, `logs/tile96.sh`, tmux `tile96`, silnik `trace`): przejścia o szerokości 64-2048 tokenów, jeden slot, zegary na operację, Q8_0 i Q4_K_M. Kryteria przed liczbami: idzie dalej, gdy skok między 128 a 136 kolumnami w czasie wag (ffn + rzuty) >= 8 ms ORAZ przy 512 tokenach część „kafelkowa" dopasowania >= 25% czasu przejścia. Koniec, gdy czas idzie za kolumnami. Uwaga: 15 ms na 7,4 GB to 490 GB/s, więcej niż pamięć (240), więc część ponownych odczytów już dziś trafia w L2; to obniża oczekiwania. 
Literatura: ZAJĘTE. llama.cpp PR 34310 (scalony 2026-12-28) robi to dla MoE i Q4_K, +6-8% na DGX Spark; wersje dla modeli gęstych odrzucone przez opiekuna; podwójne bufory to standard (CUTLASS). Runda zamknięta; test `tile96` zostaje jako POMIAR prawa czytania promptu (oczekiwane: schodki co 128 kolumn, 26 + 15 na kafelek + 0,14 na token).

## Runda 97: Wartości na żądanie (soczewka: silnik)
W procedurze uwagi wagi softmax są zaokrąglane do f16; wiersz o ponad 15,2 nata poniżej maksimum ma wagę dokładnie 0, a jego V i tak jest czytane z pamięci. Nowa procedura liczy wagi najpierw i czyta tylko potrzebne wiersze V; wynik identyczny co do bitu.
Podstawa: uwaga to 22,8 z 62 ms kroku (12 x 3 tys.) i ok. 87 ze 125 ms (12 x 12 tys.), V to połowa. Przewidywanie: krok 125 -> 100 ms przy 12 x 12 tys. Rywal: KV w q8_0 bez `--kv-unified`.
Test zabijający: tylko licznik, bez nowej procedury: udział wierszy V o zerowej wadze przy 15,2 / 12 / 10 natach na 20 myślach LongBench. Koniec trybu dokładnego poniżej 50% przy 15,2; koniec pomysłu poniżej 60% przy 10. 
Literatura: ZAJĘTE (BLASST 2512.12087, w TensorRT-LLM; llama.cpp PR 21119 na Metal: w szumie). Nasz próg to jedna stała tej samej reguły. Zamknięta bez GPU, licznik zatrzymany.

## Runda 98: Klucze w dwóch warstwach (soczewka: silnik)
K zapisane jako dwie warstwy bajtów; starszy bajt f16 jest liczbą FP8 E5M2 i służy tylko do wyboru wierszy, które potem czyta się dokładnie. Przewidywanie: przy 30% wybranych bajty x0,48; krok 144 -> 90 ms przy 12 x 14 tys. (q4_0: 107 ms). Uruchamiana tylko, gdy runda 97 przejdzie test licznika (ten sam licznik; koniec, gdy wybranych > 45%). 
Literatura: ZAJĘTE (Token-Picker 2407.15131; PADE 2512.14322: filtr na H100 tylko 8% szybciej). Zamknięta bez GPU.

## Runda 99: Wiersz spod adresu (soczewka: anomalia)
Gdy model pisze odwołanie do numerowanego wiersza („row 17:"), brama przerywa, wkleja dosłowny wiersz 17 z promptu i wznawia na tym samym slocie. Model wybiera adres, serwer dostarcza treść.
Podstawa (odpowiedzi z `table70`, sprawdzone ponownie `scratch/anom4/check.py`, 184 odpowiedzi): wiersze czytane po kolei 53 błędne z 1211 (4,4%), skok do numeru 34 z 281 (12%), a w tabelach > 30 wierszy 13 z 45 (29%); większość błędnych to inny prawdziwy wiersz tej samej listy. Przewidywanie: +5 pkt na tabelach AR-LSAT, +8 na WikiTableQuestions > 30 wierszy, <= 1,05x czasu. Rywal: polecenie „przejdź wszystkie wiersze po kolei"; program nad tabelą. Test zabijający: ramię `cot` z `table70` z wklejaniem, ok. 30 min; koniec, gdy zysk < 3 pkt albo polecenie „po kolei" remisuje. 
Literatura: WĄSKO (Copy-as-Decode 2604.18170: serwer wkleja wskazane linie; 2208.14271; 2606.32029 mierzy to na Qwen3-8B: 14% odpowiedzi WTQ z błędnym odwołaniem, połowa mimo to poprawna). Zamknięta bez GPU: na tablicach AR-LSAT nawet pełna naprawa (sufit 5-6 pkt nad 0,70 / 0,56) zostaje daleko pod myśleniem (0,868), a na zwykłych tabelach model wybiera wiersze po treści, nie po numerze.

## Runda 100: Zamknij, spójrz, otwórz (soczewka: anomalia)
Na kilku głębokościach brama zamyka myśl i generuje do 6 tokenów: litera i koniec tekstu = podaj; model chce tłumaczyć = skasuj sondę i myśl dalej. Podstawa: AR-LSAT, cięcie przy 4096: goła odpowiedź 0,892 i dalsze myślenie nic nie daje; litera + tłumaczenie 0,438 -> 1,000 (+56 [+31; +81], tylko 16 pytań). Przewidywanie: 20-25% mniej czasu niż stop przy pierwszej podanej odpowiedzi, dokładność w granicach 2 pkt. Test: odtworzenie sond na 115 nagranych myślach + świeże zestawy, 10-15 min; koniec, gdy gołe odpowiedzi bez wcześniej podanej odpowiedzi są trafne w < 80%. 
Literatura: WĄSKO (DEER 2504.15895: ta sama pętla z pewnością odpowiedzi; EAT 2509.26522: entropia pierwszego tokenu; 2508.17627 ostrzega, że wczesne krótkie odpowiedzi są zwykle złe). Wolne: koniec tekstu po literze jako reguła. Test GPU uzasadniony: sygnał zmierzony na naszych danych, a rywale (pewność, entropia, zgoda dwóch sond, stop przy pierwszej podanej odpowiedzi) liczą się z tych samych sond.
Kryteria przed liczbami (`scratch/look100.py`; zestaw b: 115 myśli do 8192, dev 20-40, na nim sygnał znaleziono; zestaw a: 116 myśli do 4096, dev 0-20): na ODŁOŻONEJ połowie zestawów reguła kształtu ma leżeć nad pełną linią rywali (progi rywali dowolne, wybrane po fakcie, czyli na ich korzyść): >= 10% mniej tokenów przy dokładności nie niższej o > 2 pkt albo >= 3 pkt więcej przy równych tokenach, ORAZ goła litera w zestawie a trafna w >= 80% przy głębokości >= 2048. Potem dopiero świeże zestawy z zegarem.
Test: tmux `look100`, `logs/look100.sh`, ok. 20 min, po `tile96`, przed BIRD; wyniki `output/explore/loop3/look100-{a,b}.jsonl`.
PIERWSZY PRZEBIEG NIEWAŻNY (13 min GPU): sonda zamykała myśl tekstem „\n</think>\n\n", a serwer przy limicie wymusza samo „</think>". Po naszym zamknięciu 97% sond zaczyna wywód („To solve this logic puzzle..."), goła litera 1 z 90 przy 4096; w zapisanych przebiegach serwera 36 ze 100. Sygnał rundy w ogóle nie został więc odtworzony. Uboczny fakt: dwa puste wiersze po zamknięciu decydują, czy model poda literę, czy zacznie liczyć od nowa.
POWTÓRKA z zamknięciem serwera: `scratch/look100c.py`, tmux `look100c`, `logs/look100c.sh`, wyniki `look100-{a2,b2}.jsonl`, te same kryteria i te same myśli (pytania nie były strojone, bo przebieg nie dał sygnału). Warunek ważności: na końcu uciętych myśli kształt sondy zgadza się z zapisanym w >= 80%. Po `ub96`, przed `bird`, ok. 15 min.
Drugi ideator (soczewka problem, linia 2612.31769) doszedł niezależnie do tego samego sygnału: 91,3% przy 5645 tokenach wobec 90,4% przy 6768 (+0,9 [-2,6; +4,3]). Jego ostrzeżenia: sygnał wybrany po obejrzeniu danych; na zestawach 0-20 goła odpowiedź trafia tylko 0,722 (n 36); na MMLU-Pro traci 2-8 pkt.
WYNIK powtórki (12 min GPU, razem 25 z nieważnym przebiegiem). Ważność: kształt sondy zgodny z zapisanym w 74 ze 100 uciętych myśli (liczba gołych liter identyczna, 32 i 32), czyli PONIŻEJ mojego warunku 80%; wyrok opieram mimo to na tym przebiegu, bo wszystkie reguły dostały te same sondy i nasza przegrywa z rywalem, a nie z zapisem. Goła litera w zestawie a jest trafna w 0,864 / 0,880 przy 2048 / 3072 (warunek 80% spełniony). Odłożona połowa: zestaw a: KSZTAŁT od 2048 0,772 przy 3351 tokenach, stop przy pierwszej podanej odpowiedzi 0,754 przy 3298 (różnica < 2 pkt, bez oszczędności); zestaw b: KSZTAŁT 0,825 przy 4220, pewność >= 0,95 od 2048 0,877 przy 4083, stop 0,912 przy 4807. Na całym zestawie b KSZTAŁT 0,748 przy 3937 wobec 0,817 przy 3880 dla pewności. ODPADA (kontrola: DEER). Bez kontynuacji. Sprawdzenie ważności dotyczy tylko zestawu a: w zestawie b zapisane myśli do 4096 i do 8192 to dwa różne losowania (0 z 87 identycznych), więc nie ma z czym porównać kształtu.

## Runda 101: Naprawa jednego potknięcia (soczewka: anomalia, kod)
Program bez myślenia, który nie przechodzi przykładów, zostaje w pamięci; brama losuje na nowo po jednym fragmencie (warunek, granica pętli), po 2 próbki, procesor sprawdza na przykładach, pierwszy dobry idzie do użytkownika, inaczej myślenie. Podstawa: ok. 10 z 14 przejrzanych błędnych programów ma jedno lokalne potknięcie; 44 z 49 błędnych nie przechodzi przykładów. Przewidywanie: ratuje 30%, kaskada tańsza o 25%. Rywal: jedna tura naprawy z pokazanym przykładem; 6 świeżych próbek. Test: 44 programy x 15 fragmentów x 2, 5-8 min; koniec przy < 20% uratowanych albo > 25% uratowanych błędnych na ukrytych testach, albo remisie z turą naprawy. 
Literatura: WĄSKO, a sam krok jest już zmierzony i przegrywa: 2609.00854 (naprawa fragmentu 3:40 wobec zwykłego losowania od nowa), FLARE 2606.03852 (Qwen3-8B, LiveCodeBench: 46,86 wobec 49,14 dla najlepszego z 10). Zamknięta bez GPU.

## Runda 102: Szkice w zatkanej paczce (soczewka: problem)
Gdy jeden slot czyta długi prompt, pozostałe dodają po 4-8 tokenów szkicu n-gramowego TYLKO do paczek z tokenami promptu; w czystym dekodowaniu nic. Przewidywanie: biegnące odpowiedzi 1,65-1,8x szybciej podczas czytania 24 tys. tokenów, <= 3% dłuższe czytanie; wyjście bez zmian. Rywal: `-b 512`; szkice stale włączone. Test: `width` z wypełniaczem 0/4/8 w 11 slotach obok czytania 24 tys., 10 min; koniec, gdy paczka rośnie > 6%. 
Literatura: ZAJĘTE. Zwykły llama.cpp dokłada szkice do paczki przed tokenami promptu; SLOs-Serve 2504.08784 i PipeLilt 2611.36722 dobierają oba naraz. Zamknięta bez GPU.

## Runda 103: Zapis KV w tle (soczewka: problem)
Gotowe komórki KV się nie zmieniają, więc każda sesja ma plik tylko do dopisywania, a kopiowanie biegnie w czasie czytania promptów (szyna pamięci wolna), nie dekodowania. Przewidywanie: 24 sesje agentów po 50 tys. tokenów: połowa czasu serwera na turę mniej. Rywal: wiele slotów z `--no-cache-idle-slots`, zwykły zapis przyrostowy. Test: zegar zapisu i odczytu przy 12 i 50 tys. + dekodowanie przy kopii 1 GB/s, 15 min; koniec, gdy zapis < 20% tury. 
Literatura: ZAJĘTE (ConServe 2410.01228, Tutti 2605.03375, FlatCake 2610.38355; llama.cpp PR 32303 próbował zapisu w tle i z niego zrezygnował). Zamknięta bez GPU.

## Runda 104: Przetnij przewód (soczewka: problem)
Gdy brama podaje wyliczony wynik, usuwa z promptu dane, z których powstał; model nie może liczyć od nowa tego, czego nie widzi. Podstawa: `table70`: 34-37% tekstu odpowiedzi krok po kroku odtwarza reguły mimo gotowej listy. Przewidywanie: 25-30% mniej tokenów przy równej dokładności; z myśleniem +5 pkt. Rywal: polecenie „nie sprawdzaj reguł". Test: 93 pytania `P1cot` bez reguł, 35 min; koniec, gdy tokeny spadną o < 15%. 
Literatura: WĄSKO (Chain-of-Table 2401.04398; 2611.02395; Focused CoT 2511.22176). Zamknięta bez GPU: ukrycie danych oszczędza w druku ok. 16% tokenów, a u Qwena w jednym teście wydłużyło myśl o 54%; rywal (wynik + dane, bez myślenia) jest tańszy.

# Partia 7 (soczewki: współdziałanie [nowa, zamiast obciążenia], anomalia, analogia)

Soczewka `obciążenie` ma 21 sprawdzonych pomysłów i ani jednego „wolne", więc zastępuje ją `współdziałanie`: dwie znane techniki, których wspólny efekt na tym silniku NIE jest iloczynem efektów osobnych; przyczyna tej różnicy jest naszym elementem. Powód: w tej sesji prawie każdy werdykt to „znana część A ze znaną częścią B", a zadanie z definicji szuka kompozycji, więc bronić może się tylko zmierzone i wyjaśnione współdziałanie. Ideatorzy uruchomieni 2026-12-28 23:53 UTC; rundy od 105.

## Runda 105: Tłumaczenie z ryglem (soczewka: analogia, sygnalizacja kolejowa)
AR-LSAT: program z jednego myślenia wylicza wszystkie układy; procesor zbiera z nich każdą parę (klucz, wartość) i buduje GRAMATYKĘ, w której tłumaczenie pytania bez myślenia może użyć tylko istniejących atomów; predykat stały albo równy sąsiadowi jest losowany od nowa. Podstawa: ze 190 nieudanych tłumaczeń rundy 58 73% jest zdegenerowanych (55 błędów wykonania, 83 ta sama wartość dla pięciu opcji). Przewidywanie: obsłużone bez myślenia 48% -> 66%, 17,6 s wobec 26,3 s (-33%), dokładność w granicach 2 pkt od 88,7%. Rywal: potok rundy 58 z dwiema poprawkami; myślenie do 8192 ze stopem. Test zabijający: 190 nieudanych tłumaczeń od nowa pod gramatyką, ok. 5 min; koniec, gdy odzyskanych < 40% albo ich trafność < 88%. 
Literatura: WĄSKO (KB-Plugin 2402.01619, Decode-Time Grammars 2607.18357, Draft-and-Prune 2603.17233, VERUS-LM 2501.14540). Wolne: atomy zebrane z programu samego modelu i kontrola linii. Wada wykazana przez sprawdzającego: predykat stały bywa POPRAWNY (w „must be true" dobra opcja jest zawsze prawdziwa), więc wolno odrzucać tylko „nie dokładnie jedna prawdziwa".
WSTRZYMANA do wyniku `short110`: przewidywane 17,6 s na pytanie ma sens tylko, gdy myślenie z krótkim promptem („Chain of Draft") nie schodzi poniżej ok. 15 s przy tej samej dokładności; inaczej koniec bez GPU (kontrola).
`short110`: krótkie myślenie schodzi do ok. 19-26 s na pytanie (przy 190 tok/s) i traci 2-10 pkt, nie poniżej 15 s, więc runda NIE kończy się bez GPU; biegnie test zabijający.
Test zabijający (`scratch/lock105.py`, 190 nieudanych tłumaczeń, 64 programy, dev 0-40, ok. 10 min GPU): ramię `lock` (gramatyka z atomów zebranych z układów programu) i kontrola `free` (TEN SAM prompt i te same trzy próby, bez gramatyki), obok zapisane dwie poprawki rundy 58. Odrzucane jest tylko „nie dokładnie jedna opcja". KONIEC, przed liczbami: odzyskane < 40% albo trafne < 88% odzyskanych, ALBO `lock` nie bije `free` o >= 10 pkt w odsetku dobrych odpowiedzi z przedziałem powyżej zera (wtedy działa prompt i losowanie, nie rygiel).
W KOLEJCE: `logs/look100c.sh` (tmux `look100e`) po `retry118`, przed testem 2 rundy 117; log `logs/lock105.log`, wynik `output/explore/loop3/lock105.jsonl`.
WYNIK (25 min GPU, 190 nieudanych tłumaczeń): `lock` odzyskał 57 (30,0%), trafnych 43 z 57 (75,4%); `free` (ten sam prompt bez gramatyki) 66 (34,7%), trafnych 56 (84,8%); dawne poprawki 40 (21,1%), trafnych 32. `lock` minus `free` w dobrych odpowiedziach -6,8 pkt [-15,4; +0,5]. Oba progi końca spełnione (< 40% i < 88%), a rygiel przegrywa z kontrolą. ODPADA (kontrola). Przyczyna: gramatyka usuwa błędy wykonania (22 zamiast 100 we wszystkich próbach), ale nie błędy znaczenia; model dostaje poprawny składniowo, zły warunek.

## Runda 106: Karta dewiacji (soczewka: analogia, nawigacja)
Wagi 2-3-bitowe wydłużają myśl: na tych samych 100 pytaniach MMLU-Pro (`scratch/anom5/wait.py`) „wait" na 1000 słów: Q6 7,8, Q4 8,3, Q3 9,6, Q2 12,9; Q2_K 0,70 przy 5033 tokenach, Q4_K_M 0,80 przy 3449. 40 zapisanych myśli modelu dokładnego ocenia model skwantyzowany i odwrotnie; stałe przesunięcia tokenów trafiają na kartę wysyłaną jako `logit_bias`. Przewidywanie: Q2_K + karta 0,77-0,80 przy <= 3300 tokenach, 15-25% mniej czasu niż Q4_K_M. Rywal: Q4_K_M; sam minus na „Wait". Test: samo ocenianie, 5 min; koniec, gdy karta z połowy myśli usuwa < 25% różnicy na drugiej połowie. 
Literatura: ZAJĘTE (RATIO 2609.39801 robi dokładnie to: te same prefiksy, stałe przesunięcia, statyczna kara na token). Zamknięta bez GPU.

## Runda 107: Krótkie linie x wspólna myśl (soczewka: współdziałanie)
Myśl na T tokenów czyta własne komórki, koszt rośnie z T^2/2, więc łączenie pytań w jedną myśl ma optimum; krótkie linie skracają myśl o połowę i podwajają opłacalną liczbę pytań, a do tego usuwają głodzenie ostatnich pytań przez limit. Przewidywanie: AR-LSAT 80-84% przy 4,8 s na pytanie; same krótkie linie 8,3 s. Rywal: same krótkie linie; stop przy pierwszej odpowiedzi. Test: 20 grup, limit 14 tys., 15 min; koniec, gdy > 5 z 20 dobija do limitu albo < 78%. 
Literatura: WĄSKO i do zamknięcia (2612.29871, 2610.27190: tokeny na pytanie ~ k^-0,56 na Qwen3-8B). Przy tym wykładniku koszt ponownego czytania na pytanie to k^-0,12, czyli wzór nie ma optimum: wolny element znika. Zamknięta; ramię grupowe w `short110` zostaje tylko jako linia odniesienia.

## Runda 108: Limit przecieka (soczewka: współdziałanie)
Po przymusowym zamknięciu myśli model myśli dalej w widocznej odpowiedzi: na 200 pytaniach MMLU-Pro limit 512 kosztuje 507 + 978 tokenów, limit 128 razem 1433, bez myślenia 1027 (sprawdzone, `scratch/anom5/leak.py`). Krótkie linie w myśli I w odpowiedzi zatykają przeciek. Przewidywanie: 0,70 przy ok. 900 tokenach wobec 0,710 przy 1485 (limit 512) i 0,730 przy 1742 (krótkie linie bez limitu). Rywal: najtańsza znana naprawa przecieku (sama litera po zamknięciu). Test: 200 pytań, limit 768, 12 min; koniec, gdy odpowiedź > 400 tokenów średnio albo < 0,68. 
Literatura: ZAJĘTE (2608.03401: krótki prompt x limit; przeciek i lekarstwa w 2609.03633; llama.cpp `--reasoning-budget-message`). Zamknięta bez GPU.

## Runda 109: Pień bez pytania (soczewka: współdziałanie)
Model najpierw myśli o samych regułach (<= 1500 tokenów), potem każde pytanie rozgałęzia się na tych komórkach. Przewidywanie: AR-LSAT 85% przy 4,6 s, 28% mniej niż pień jako zwykły prefiks. Ostrzeżenie: runda 67 znalazła tylko 157 wspólnych tokenów na początku myśli. Test bez łatki: 115 pytań, 14 min; koniec, gdy mediana ogona > 3000 tokenów albo < 83%. 
Literatura: ZAJĘTE (2612.00191: badanie bez pytania jako wspólny prefiks, koszt P/n + T; llama.cpp PR 32358 dzieli komórki prefiksu między zajętymi slotami). Zamknięta bez GPU.

## Runda 110: Ignorowane polecenie w dawkach (soczewka: anomalia)
Prośba „podczas myślenia pisz bardzo krótkie linie, najwyżej 12 słów; myśl, ile trzeba" nie jest wykonywana ani razu (0 z 200 myśli, 0 wzmianek), a myśl skraca się z 3359 do 1742 tokenów (krótsza na 186 z 200 par, dokładność 73,0 wobec 74,5; sprawdzone w `scratch/anom5/check110.py`). Gramatyka wymuszająca krótkie linie nie skracała i kosztowała 6 pkt. Metoda: bramka dodaje prośby o FORMĘ, których model nie wykonuje, aż długość przestaje spadać; prośby wykonywane albo omawiane w myśli odrzuca. Przewidywanie: MMLU-Pro 73% przy ok. 1000 tokenach; AR-LSAT 87% przy ok. 13 s wobec 26 s. Rywal: „think briefly"; samo `ask12`. Test: AR-LSAT dev, 60 pytań, dwa ramiona po 20 min; koniec, gdy tokeny spadają < 30% albo „think briefly" remisuje. 
Literatura: ZAJĘTE (Whisper 2510.10528 i Chain of Draft na Qwen3-8B; 2503.01141 zauważa, że model nie słucha, a długość i tak się zmienia). Zamknięta bez GPU.

## Runda 111: Próg z darmowych negatywów (soczewka: anomalia)
Werdykt jednym tokenem przy ocenie odpowiedzi uczniów: zwykły próg 0,774, próg wybrany na innych pytaniach (-14,8 w log-szansach) 0,866, terse 0,846; na 385 odpowiedziach z myślą: myślenie 0,852, próg 0,878, różnica +2,6 [-0,3 +6,1], a koszt ok. 1/50. Metoda: próg bez etykiet, z ocen rzeczy na pewno złych (odpowiedzi na inne pytania, wzorzec z usuniętym członem), wysoki kwantyl ich log-szans. Rywal: jeden próg globalny z etykiet; centrowanie średnią. Test: 12 pytań x 20 negatywów, 240 zapytań po jednym tokenie, < 1 min; koniec, gdy < 85%. Uwaga: przeciw progowi globalnemu zapas to najwyżej 4 pkt (wyrocznia na pytanie 0,906), więc wygrana może być tylko kosztowa i „bez etykiet". 
Literatura: WĄSKO (Christie i in., AIME-Con 2026: ten sam zbiór, jeden token, próg na pytanie z odpowiedzi „[REDACTED]"; 2309.04992 dopasowanie do rozkładu). Wolne: prawdziwe złe odpowiedzi zamiast pustej i kwantyl. Test tylko dlatego, że kosztuje minutę.
Rywale policzeni na gotowych wierszach (`scratch/neg111.py eval`): próg z innych pytań 0,866, prawdziwy udział poprawnych 0,862, „połowa przyjęta" 0,783, wyrocznia 0,906, terse 0,846, myślenie 0,836.
Kryteria przed liczbami: najlepszy z góry ustalony wariant (kwantyl 0,95 negatywów z innych pytań ALBO maksimum wzorca z wyciętą 1/3 słów) ma mieć >= 0,86 ORAZ >= 2 pkt nad progiem z „[REDACTED]" i nie być gorszy od progu z innych pytań o więcej niż 1 pkt. Dopiero wtedy drugi zbiór. W KOLEJCE: pierwsza minuta `logs/short110.sh` -> `output/explore/loop3/neg111.jsonl`.
WYNIK (1 min GPU): ODPADA. Negatywy z innych pytań, kwantyl 0,95: 0,823; wzorzec bez 1/3 słów 0,652; „[REDACTED]" 0,772; próg z innych pytań 0,866 (-4,4 [-8,8 +0,7]). Darmowe negatywy leżą w złym miejscu skali. Bez kontynuacji (kontrola).

## Pomiar: krótkie linie na AR-LSAT (`short110`)
Rundy 107 i 110 wskazały brak w linii ramion stałych: „Chain of Draft" („Keep a minimum draft for each thinking step, with 5 words at most.") skraca myśl Qwen3-8B o 37-65% bez straty na GSM8K i MATH-500 (2510.10528). Każda metoda skracająca myślenie na AR-LSAT musi to pobić. `scratch/short110.py`, dev 20-40 (pary z `base58`): `ask12` i `cod` z limitem 8192 na 115 pytaniach oraz cała grupa w jednej myśli z `ask12` (runda 107). Oczekiwanie: ok. 0,55x tokenów przy dokładności w granicach 3 pkt od 90,4%; grupa: z 12 z 20 dobijających do limitu zostaje najwyżej 5.
W KOLEJCE: tmux `short110`, `logs/short110.sh` -> `output/explore/loop3/short110.jsonl`; po `look100`, przed `bird`; potem `python3 -I scratch/short110.py eval`. Rozstrzyga test zabijający rundy 107 i nowe ramię stałe dla rund 100, 105, 107.
WYNIK (144 min GPU bez zegara, 115 pytań): `ask12` 4755 tokenów i 0,861, `cod` 4887 i 0,870, wobec 6768 i 0,904 bez prośby: -4,3 [-10,3; +0,9] i -3,5 [-8,5; +0,9] pkt przy 0,70-0,72x tokenów (oczekiwane 0,55x i strata do 3 pkt: nie spełnione). Stop przy pierwszej podanej odpowiedzi (`scratch/stop110.py`) na zwykłej myśli daje 0,887 przy 4955, więc krótkie linie NIE leżą nad linią; stop na krótkiej myśli traci jeszcze więcej (0,826 przy 3693, 0,791 przy 3909). Cała grupa w jednej myśli z `ask12`: przy limicie 4 z 20 przebiegów (było 12), ale trafność 0,652 wobec 0,704. Na trudnych łamigłówkach prośba o krótkie linie kosztuje dokładność, inaczej niż na GSM8K i MATH-500 z literatury.

# Status po 80 rundach

Data: 2026-12-29. Rundy 61-80 zamknięte (część późniejszych też: 81-83, 85-87, 89-99, 101-104, 106, 108-110). Metody brak. Rundy 61-80: 14 zajętych, 6 odpadło, 64 min GPU w rundach. Razem 1-80: 43 zajęte, 37 odpadło.

Lejek rund 61-80 z `rounds.csv`:
| soczewka | wybrane | zajęte wprost | wąsko | wolne | testowane na GPU | przeszły | GPU min |
|---|---|---|---|---|---|---|---|
| obciążenie | 5 | 2 | 3 | 0 | 1 | 0 | 17 |
| anomalia | 4 | 2 | 2 | 0 | 0 (2 w rachunku) | 0 | 0 |
| analogia | 3 | 2 | 1 | 0 | 1 | 0 | 44 |
| silnik | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| problem | 3 | 1 | 2 | 0 | 1 (1 w rachunku) | 0 | 3 |
| odwrócenie | 2 | 1 | 1 | 0 | 0 (1 w rachunku) | 0 | 0 |

Pomiary: czas kroku wewnątrz silnika (`trace`), szerokość paczki (`width`), powtórka czytania; w kolejce kafelki czytania (`tile96`), linia krótkich promptów (`short110`), zapas na BIRD. Anomalie: sekcja 4 pliku faktów (m.in. przeciek limitu myślenia, ignorowane polecenie skraca myśl o połowę, próg werdyktu przy log-szansach -14,8 zamiast 0). Kontynuacje: żadnej, bo każda przegrana leżała w zapasie, kontroli albo literaturze.

Trzy sygnały:
1. Werdykty „wolne": 0 (także wśród zamkniętych rund po 80).
2. Testy dymne z przedziałem wyraźnie powyżej zera na korzyść metody: 0.
3. Najlepszy trop: bez zmian runda 20, +0,7 pkt [-0,2; +1,7]. Nowy trop poboczny z rundy 80: werdykt jednym tokenem z przeniesionym progiem +3,0 [+0,5; +6,2] nad myśleniem przy ok. 1/50 czasu (znana technika; własny element sprawdza runda 111).

Soczewki: `obciążenie` ma ok. 21 sprawdzonych pomysłów bez „wolne", zastępuje ją `współdziałanie` (od partii 7).
Otwarte: 84, 88, 100 (kolejka GPU), 105, 107, 111 (literatura).

# Partia 8 (soczewki: silnik; po zwiadowcach problem; potem anomalia, odwrócenie)

Uruchomione 2026-12-29 ok. 0:05 UTC: ideator `silnik`, dwaj zwiadowcy (masowe etykietowanie małym modelem; ograniczenia przyznane w pracach o wydajnym rozumowaniu z IX-XII 2026). Rundy od 112.

## Runda 112: Podtrzymane czytanie (soczewka: silnik)
Wkład starych komórek (dokument, dawna myśl) do uwagi, D = F - R (F: uwaga po wszystkich komórkach, R: po ostatnich 256), nie jest liczony co krok, tylko PODTRZYMANY: krok zwraca R(teraz) + D(z ostatniego pełnego czytania); pełne czytanie, gdy poprzedni token był niepewny (p < 0,9) albo po 4 krokach. Podstawa: uwaga do KV to 22,8 z 62 ms przy 12 x 3 tys. i ok. 70% przy 12 x 12 tys.; UKRYCIE dokumentu zachowuje token w 0,797 pozycji (runda 68), a tam, gdzie krok bez dokumentu ma p >= 0,9 (51% pozycji), w 0,961 (`scratch/held112/`).
Przewidywanie: 12 x 12 tys. 127 -> 64-77 ms na krok (1,65-2,0x), QuALITY z myśleniem 5,85 -> ok. 4,0 s, 12 x 3 tys. tylko 1,28x; dokładność w granicach 1,5 pkt. Rywale: q4_0 KV bez wspólnego układu (1,46x), najnowszy upstream z kwantyzowanym KV, ten sam rozkład z UKRYTYM dokumentem (kontrola naszego elementu), podtrzymanie samych pozycji.
Test zabijający: łatka ok. 80 linii na `plp`, 40 myśli QuALITY czytanych z wymuszonym tekstem, m = 2 / 4 / 8, ok. 10 min; koniec, gdy zgodność przy m = 4 < 0,95. Uwaga własna: zgodność z wymuszonym tekstem jest liczona względem pełnego czytania TEGO samego silnika, a błąd narasta przy swobodnym pisaniu, więc po zdaniu testu konieczny jest test dokładności. 
Literatura: ZAJĘTE (MAC-Attention 2604.00235, MLSys 2026: ten sam podział, to samo okno 256, wtyczka do SGLang; SparseRepairer 2611.38285 ma wyzwalacz niepewności i ostrzega, że KV zapisane w krokach oszczędnych zostaje uszkodzone). Zamknięta bez GPU.

## Runda 113: Kreślarz z podtrzymanym czytaniem (soczewka: silnik)
To samo podtrzymanie tylko w modelu 0,6B, który pisze szkice; 8B czyta wszystko i sprawdza 4 szkice na slot, więc wynik jest bez strat. Podstawa: 0,6B trzyma 114,7 KB KV na token wobec 147,5 KB dla 8B, więc przy 12 zajętych slotach zwykły kreślarz spowalnia (149 wobec 127 ms przy 12 x 12 tys.). Przewidywanie: 12 x 12 tys. 127 -> ok. 62 ms, 15-20% nad szkicami n-gram równej szerokości. Rywal: te szkice; kreślarz widzący tylko ostatnie komórki. Koniec, gdy podtrzymanie traci > 10% przyjętych szkiców albo < 5 pkt nad „tylko ostatnie komórki". 
Literatura: WĄSKO (RIFT 2610.31098: kreślarz z oknem i wybranymi starymi komórkami; MAC-Attention; HiDraft 2612.14420; MagicDec 2408.11049). Wolne: podtrzymany WYNIK uwagi w osobnym kreślarzu.
Sufit przed łatką (`scratch/draft113.py`, 3 min GPU, 0,6B na silniku `plp`, 40 myśli QuALITY modelu 8B): podtrzymanie nie może dać więcej niż różnica między kreślarzem z pełnym dokumentem a kreślarzem z pytaniem i ostatnimi 256 tokenami. Kryterium: ta różnica >= 5 pkt zgodności ORAZ >= 10% tokenów na cykl; inaczej koniec. W KOLEJCE: początek `logs/short110.sh` -> `output/explore/loop3/draft113.jsonl`.
WYNIK (2 min GPU): zgodność / tokenów na cykl: pełny dokument 0,744 / 2,95; pytanie + ostatnie 256 0,648 / 2,45; + ostatnie 1024 0,696 / 2,67. Kryterium wobec okna 256 spełnione (+9,6 pkt, 1,21x), ale okno 1024 kosztuje tyle samo bajtów co podtrzymanie z odświeżaniem (ok. 5,7 ms na krok przy 12 x 12 tys.) i w modelu czasu remisuje nawet z podtrzymaniem bez strat (2,0x wobec 2,01x). ODPADA w rachunku (kontrola), bez łatki.

## Runda 114: Wiersze boczne (soczewka: silnik)
Etykiety zdań dokumentu: po jednym przeczytaniu tekstu do 240 tymczasowych sekwencji rozgałęzia się W MIEJSCU każdego zdania, na każdej ten sam krótki dopisek, wynik jednym tokenem. Podstawa: wiersz na przeczytanych komórkach 0,2-0,3 ms wobec 5,2 ms za token; model myli numery wierszy w 12% skoków. Przewidywanie: 3,6 -> 1,15 s na dokument (100 zdań), 1,4x wobec najnowszego upstreamu ze 100 zapytaniami na wspólnym prefiksie, makro-F1 >= 3 pkt nad listą. Rywal: te 100 zapytań (ta sama dokładność). Słabość: gdy dokładność tylko remisuje, to funkcja silnika, nie metoda. 
Literatura: WĄSKO (Parallel Decision Probes 2612.24258: sonda na każde słowo w jednym przebiegu, ale douczana; Read Once 2611.15130; llama.cpp PR 32358 dzieli prefiks). Wolne: niedouczane rozgałęzienie w miejscu zdania jako jego ADRES. Testuję samą dokładność, bez łatki, bo tylko ona może to obronić.
Test (`scratch/side114.py`, 12 dokumentów po 8 streszczeń PubMed RCT, ok. 1100 zdań, 5 ról): `side` (tekst do końca zdania, „ostatnie zdanie powyżej"), `quote` (cały dokument + cytat zdania), `alone` (samo zdanie), `list` (numerowane zdania, jedna lista).
Kryterium przed liczbami: makro-F1 `side` >= 3 pkt nad `list` ORAZ >= 3 pkt nad `quote` i `alone`, przedziały powyżej zera; remis z `quote` albo `alone` = koniec (adres nie jest potrzebny). Zbiór dokumentów prawnych niedostępny, więc bez niego. W KOLEJCE: `logs/short110.sh`, ok. 5 min.
WYNIK (3 min GPU, 1160 zdań): ODPADA. Makro-F1 `side` 0,296, `quote` 0,720, `alone` 0,669, `list` 0,776; -48,0 [-53,0 -43,4] wobec listy. Model czyta „ostatnie zdanie" jako miejsce w streszczeniu i w 865 z 1160 przypadków odpowiada CONCLUSIONS. Bez kontynuacji: zwykła lista wygrywa też z cytatem, więc problemu adresowania tu nie ma.

## Runda 115: Kotwica z własnych odpowiedzi (soczewka: anomalia)
Sędzia jednym tokenem jest za surowy na każdym zadaniu „to samo znaczenie / pełna odpowiedź", jakie dało się sprawdzić (oceny uczniów, pary medyczne i Quora; NIE na regułach AR-LSAT), i odrzuca ok. 20% WŁASNYCH odpowiedzi modelu na własne pytania. Bramka pyta sędziego o zapisane odpowiedzi modelu i bierze 5% kwantyl ich log-szans jako próg przyjęcia dla późniejszych osądów tak/nie tego pliku wag; bez etykiet, mierzone od nowa po zmianie wag. Podstawa: próg z `swap84` (-12,9) na ocenach, których nie widział: 0,850 wobec 0,774, +7,6 [+3,7 +12,7].
Przewidywanie: na Qwen3-1.7B i 8B Q2_K co najmniej +5 pkt nad stałym -14,8 przy równym koszcie. Rywale: stały próg -14,8 (na 8B Q8_0 wygrywa), pusta odpowiedź „[REDACTED]", 50 etykiet.
Test zabijający: 600 par + 434 oceny na obu modelach, ok. 10 min; kwantyl 5% ZAMROŻONY; koniec, gdy -14,8 jest w granicach 2 pkt albo pusta odpowiedź remisuje. 
Literatura: WĄSKO (EB-Tail, Appl. Sci. 2026, 16, 12154: próg z samych znanych poprawnych, źle się przenosi; ConformalGuard 2610.14365; LaCache 2608.01718). Nie testuję: wolny element to tylko inny zbiór do kalibracji, złe własne odpowiedzi psują kwantyl, a na 8B stały próg już wygrywa. Zamknięta bez GPU.

## Runda 116: Sprzeciw zamiast przepisywania (po 88) (soczewka: wynik)
Zmiana wobec rundy 88: model nie sprawdza szkicu względem WŁASNEGO tekstu, tylko czyta wynik skryptu jako swoją odpowiedź (jeden przebieg, 0,28 ms na token) i zgłasza sprzeciw tam, gdzie token skryptu jest dla niego mało prawdopodobny. Bez sprzeciwu wynik skryptu idzie do użytkownika; przy sprzeciwie wynik skryptu do miejsca sprzeciwu zostaje, a reszta idzie dosłownie ze szkicem (albo druga próba skryptu z cytatem miejsca). To usuwa przyczynę: lepszy szkic nie przegrywa z gorszym tekstem zachłannym, a brak wierszy lub zły klucz ma dać sprzeciw.
Zapas na zużytych tabelach: wyrocznia „lepsze z dwóch" 0,960 / 0,822 / 0,957 wobec dosłownego 0,938 / 0,482 / 0,914.
Krok 1 (strojenie, zużyte 24 tabele, 1-2 min GPU, `scratch/score116.py`): czy sprzeciw odróżnia wyniki w pełni poprawne od błędnych? Kryterium przed liczbami: AUC >= 0,90 ORAZ >= 0,05 nad rywalem, sędzią jednym tokenem („czy to wyjście dokładnie spełnia prośbę?"). Inaczej koniec.
Krok 2 (tylko po kroku 1 i literaturze): 40 NOWYCH tabel x 3 prośby; komórki poprawne >= 3 pkt nad każdym rywalem („kształt dobry, inaczej dosłownie"; „skrypt z jedną poprawką po błędzie wykonania"; dosłownie z n-gramami) i czas <= najtańszego z nich o zbliżonej dokładności, przedział powyżej zera.
W KOLEJCE: `logs/short110.sh` po `draft113` -> `output/explore/loop3/score116.jsonl`.
Literatura: WĄSKO (HSD 2602.12957: wynik potoku jako szkic z progiem log-prawdopodobieństwa, wznowienie w miejscu niezgodności; BiLD 2302.07863; SynTQA 2409.16682). Wolne: sprzeciw, gdy program jest LEPSZY od modelu. Ostrzeżenie: 2612.01106, błędne programy „nie dziwią czytelnika". Do rywali kroku 2 dochodzi: kontrola liczby wierszy i kluczy + jedna druga próba skryptu z komunikatem kontroli (najpewniej remis). Krok 1 robię mimo to: 2 min, rozstrzyga, czy sygnał w ogóle istnieje.
WYNIK kroku 1 (5 min GPU): sygnał jest (AUC w zadaniach 0,96 / 0,88 / 1,00; sędzia 0,72), ale łącznie 0,872 < 0,90. `scratch/pol116.py`: najlepszy próg sprzeciwów, wybrany na tych samych danych, 0,825 komórek; „dobra liczba wierszy, inaczej dosłownie" 0,883 przy 0,18x czasu. ODPADA (kontrola). Drugiej kontynuacji nie ma, bo przegrana leży w kontroli.

Partia 8, ideator `problem`: ŻADNEGO pomysłu, wszystkie własne odrzucił (zapas, kontrola albo znana praca). Zostawił liczby: niskobitowe wagi prawie nie wpadają u nas w pętle (naprawa warta <= 2 pkt), pakowanie prac do jednego promptu jest wolniejsze od werdyktów po jednym (0,048 wobec 0,029 s), oraz anomalię „wynik nie pasuje do opcji" (40-48% tokenów myślenia w 23-26% pytań). Wiersze w pliku faktów.

## Pomiar: szerokość paczki 768 na prawdziwych promptach (`ub96`)
Wynik `tile96` (8 min GPU, silnik `trace` i zwykły tryb): czas czytania nie rośnie z szerokością: Q8_0 384 tok 107,6 ms, 392 146,9, 512 168,2, 640 205,9, 768 188,7, 1024 325,6, 2048 535,3; na token 512 kosztuje 0,33 ms, 768 0,25 ms. Oczekiwane schodki co 128 kolumn NIE pasują (reszta dopasowania 17 ms); przyczyna w doborze płytek w `mmq.cu`, niewyjaśniona.
Oczekiwanie przed liczbami: jeden wątek, 3,3 tys. zimnych tokenów: `-ub 768` ok. 20% krócej niż 512; przy 12 wątkach we wspólnym układzie mniej (dominuje mieszanie slotów), w osobnym układzie na poziomie `-ub 2048` albo do 6% lepiej. To flaga, nie metoda: jeśli się potwierdzi, zmienia ramię stałe każdego testu z zimnym czytaniem.
W KOLEJCE: tmux `ub96`, `logs/ub96.sh` -> etykiety `ub96-*` w `output/explore/loop3/readsweep.jsonl`; po `short110`, przed `bird` (ok. 40 min).
WYNIK (36 min GPU, ABBA, 2 x 96 pytań na ramię przy 12 wątkach, 2 x 16 przy jednym, ok. 3,3 tys. zimnych tokenów + 61 tokenów odpowiedzi; sekundy serwera na pytanie): 12 wątków: wspólny układ `-ub 512` 1,83 / 1,80, `-ub 768` 1,60 / 1,59; osobny układ 512 1,78 / 1,74, 768 1,49 / 1,50, 2048 1,55 / 1,52. Jeden wątek: 512 3,89 / 3,70 i 3,70 / 3,93, 768 3,46 / 3,44 i 3,42 / 3,50, 2048 3,45 / 3,60. Czyli 768 daje -12% we wspólnym układzie, w osobnym jest o ok. 2% szybsze od 2048 (oczekiwane 0-6%), a przy jednym wątku skraca całe pytanie o ok. 9%. Oczekiwanie potwierdzone, to flaga, nie metoda. Ramię stałe dla zimnego czytania: osobny układ z `-ub 768` albo 2048 (różnica 2% bez znaczenia); kto musi mieć `--kv-unified`, bierze `-b 2304 -ub 768`.

Partia 8, ideator `odwrócenie`: jeden pomysł (runda 117). Dwa własne obalił pomiarem na wagach, nie budować ponownie: pamięć wyników FFN między żądaniami (KL 0,034 wobec 0,046 dla naśladowanego CacheBlend, remis) i wyrzucanie powtórzonych komórek KV (na tabeli JSON zmieniło dobrą odpowiedź na złą).

## Runda 117: Bliźniacze tokeny (soczewka: odwrócenie)
Podczas zimnego czytania JEDNEGO promptu token szuka wcześniejszego wystąpienia z tymi samymi trzema ostatnimi tokenami. W każdej warstwie, gdy wejście FFN różni się od wejścia bliźniaka o mniej niż τ (względna kwadratowa odległość), wynik FFN bliźniaka jest kopiowany; uwaga, K i V liczone dla każdego tokenu. Podstawa: FFN to 107 ze 165 ms na 512 tokenów promptu; 0,6B pomija 62% wierszy na logu (KL 0,021), 39-49% na JSON, 4% na prozie; 8B na krótkim logu 27% (KL 0,020).
Przewidywanie: 20-35% mniej czasu na pytanie dla logów, śladów i wyników narzędzi od 2 tys. tokenów, dokładność w granicach 1 pkt. Rywale: wycięcie powtórzonych fragmentów tekstu (szablon logu, CSV zamiast JSON). Kontrola: te same wiersze, ale zero zamiast kopii (znane pomijanie FFN).
Test 1, bez GPU (8B Q8_0 na procesorze, `scratch/twin117/`, 4 publiczne logi Loghub po 2,5-4 tys. tokenów, ramiona full / τ 0,05 / τ 0,10 / zero przy τ 0,10). Kryteria przed liczbami: przy tym samym τ średnio >= 35% wierszy pominiętych ORAZ KL <= 0,05; inaczej koniec (35% x 0,65 x 0,9 = 20% czasu, dolna granica przewidywania). Zero ma być wyraźnie gorsze od kopii.
Test 2 (ok. 15 min GPU, tylko po teście 1 i literaturze): ok. 60 pytań o logi i JSON ze znaną odpowiedzią, ramiona full / bliźniaki / zero / wycięte powtórzenia; koniec przy -3 pkt albo remisie z wycinaniem. Test 3: zegar paczki 512 z połową wierszy FFN; koniec przy < 25% oszczędności.
Literatura: WĄSKO (RadixMLP 2601.15013: to samo zbieranie i rozrzucanie wierszy, tylko dokładnie wspólne prefiksy; ESACT 2512.02403 po douczaniu; MergeASR 2611.39333 dla dźwięku; MLP Cache 2612.02874 ostrzega: 26-27% trafień dało tylko -2% czasu). Wolne: przybliżone kopiowanie w jednym prompcie tekstowym, bliźniak po trigramie. Najgroźniejszy rywal: skrót powtórzeń w tekście (2604.13066, do 80% krótsze logi), bo skraca też uwagę i KV. Test 1 biegnie mimo to, nie wymaga GPU; test 2 tylko przy wyraźnym zdaniu.
URUCHOMIONE: tmux `twin117`, `logs/twin117.sh`, wynik `output/explore/loop3/twin117.jsonl`; działa obok `short110` (bez zegara), limit 80 min, a `ub96` (z zegarem) nie może się z nim nałożyć.
WYNIK testu 2 (ok. 33 min GPU, 192 pytania, 90 fragmentów i tabel): pełne czytanie 0,854, zwykły silnik 0,849, powtórka 0,859 (szum 1 pkt). τ 0,05 pomija 22,8% wierszy, 0,0 pkt [-3,6; +3,6]; τ 0,10 34,3%, 0,0 [-3,7; +3,7]; τ 0,20 47,7%, -2,6 [-7,8; +2,6]. Kontrola zero: przy 24,8% wierszy 0,474, przy 49,3% 0,089. Rywal tekstowy (szablony logów, CSV zamiast JSON): 0,724 przy 0,64 tokenów; bliźniaki τ 0,20 lepsze o 10,4 [+1,5; +19,1], τ 0,10 o 13,0 [+4,2; +21,9]. Modelowany czas czytania: τ 0,10 0,78, τ 0,20 0,69, rywal 0,64.
Według kryteriów ZDANE, ale na styk: jedyne ustawienie z >= 35% wierszy (τ 0,20) traci 2,6 pkt przy progu 3, a przedział sięga -7,8. Rywal jest na Zookeeper lepszy (0,83 wobec 0,33-0,38). To pierwszy test tej pętli, w którym metoda bije rywala i kontrolę z przedziałem powyżej zera.
DO TESTU 3: subagent pisze `engine/twinskip.patch` (prawdziwe pomijanie, stały udział wierszy na warstwę) i buduje obraz `twinskip`; w tym czasie na GPU biegnie `bird` (jego czasy przy budowaniu nie są zegarem). Potem: udziały na warstwę z τ na danych strojenia, zegar z najlepszym zwykłym układem (`-ub 768`, 2048) jako ramieniem do pobicia; koniec przy < 25% oszczędności na paczce, a dokładność przy stałym udziale trzeba zmierzyć od nowa.

# Partia 9 (ostatnia przed limitem; soczewki: anomalia, obciążenie, silnik)
Uruchomione 2026-12-29 ok. 1:40 UTC, po najwyżej 2 pomysły, na rundy 118-120. Soczewka `problem` pominięta: w partii 8 nie oddała żadnego pomysłu, a zostały trzy miejsca.

## Runda 118: Księga pominięć (soczewka: anomalia)
Model pisze skrypt zamiast długiego mechanicznego wyjścia. Brama przepisuje drzewo skryptu tak, że każde ciche pominięcie (`continue` pod warunkiem kształtu, `except: pass`) zapisuje rekord i jego miejsce. Gdy rekordy wejściowe = wypisane + zapisane, wynik skryptu idzie do użytkownika, a tylko zapisane rekordy przepisuje model; inaczej całość dosłownie. Podstawa: 65 z 72 skryptów ma cichy strażnik, żaden nie zgłasza błędu, a pominięcia tłumaczą większość złych liczb wierszy.
Sufit na starych wierszach (`scratch/guard2.py`, po poprawce danych): 0,966 komórek przy 0,17x czasu wobec 0,938 przy 0,37x dla „dobra liczba wierszy, inaczej dosłownie": +2,8 [-1,2; +7,1] pkt, czas 0,34-0,66x (model czasu; klucze porównane bez wielkości liter).
KOREKTA przy okazji: dwie różne tabele WikiTableQuestions nazywają się `718.tsv`, a wyniki skryptów były kluczowane nazwą, więc 3 z 72 wierszy rundy 88 miały wynik cudzej tabeli. Naprawione (`scratch/fix88.py`, wszystkie skrypty uruchomione ponownie; stary plik `prog88.jsonl.bak`). Runda 88: skrypt 0,727 / 0,755 / 0,774 (było 0,711 / 0,744 / 0,742). Runda 116: AUC 0,851 (było 0,872), „dobra liczba wierszy" 0,877 (było 0,883). Wyroki bez zmian. Błąd znalazł ideator, nie ja.
Test 1, ok. 3 min GPU (`scratch/retry118.py`): prośby z rundy 88, w których skrypt wypisał złą liczbę wierszy; dwaj rywale bez naszego elementu: (a) jedna poprawka z komunikatem „wypisano 19 z 20 wierszy", (b) jedno zdanie w poleceniu: „nie pomijaj wierszy; zgłoś błąd". KONIEC przed liczbami: gdy którykolwiek naprawia liczbę wierszy w >= 80% tych próśb (ideator: 16 z 20). Test 2 (40 nowych wejść o nieznanej liczbie rekordów: filtry i zmieszane logi) tylko po zdaniu i po literaturze; koniec przy < 3 pkt nad lepszym rywalem przy równym czasie.
Literatura: WĄSKO (SEED 2310.00749: skrypt zwraca None, gdy niepewny, i ten rekord idzie do modelu; DEEM 2024; rowguard: audyt i bilans bez modelu; ADP-MA 2602.00307). Wolne: samo przepisanie cichych pominięć, przyrostowe. Dlatego trzeci rywal w teście 1: (c) skrypt POPROSZONY, żeby wypisał `skipped` w miejscu pominiętego wiersza; ta sama reguła końca (>= 80%).
W KOLEJCE: dopisany na końcu `logs/look100c.sh` (ten sam serwer), wynik `output/explore/loop3/retry118.jsonl`.

Partia 9, ideator `silnik`: ŻADNEGO pomysłu, wszystkie pod 20% po odjęciu tego, co daje flaga. Zostawił trop do anomalii `tile96`: jądro mnożenia tnie paczkę na płytki po najwyżej 128 tokenów i każda czyta wagi od nowa; przy 4, 5 i 8 płytkach czas odpowiada 203-213 GB/s (sąsiednie płytki nie dzielą wag w L2), przy 6, 7, 10, 12, 16 potrzeba 277-290 GB/s, więc część wag idzie z L2. To wniosek, nie dowód.
WYNIK testu 1 (4 min GPU): poprawka z komunikatem naprawia 0 z 20 (18 z 20 „poprawionych" skryptów jest identycznych), zdanie „nie pomijaj" 0 z 20, prośba o `skipped` 11 z 20 (55%). Test 1 więc ZDANY (nikt nie ma 80%), ale doszedł mocniejszy rywal z rundy 119: szablon jednego wiersza wypełniany przez bramę. Rachunek na tych samych 72 prośbach (`scratch/ledger118.py`, klucze bez wielkości liter): księga z IDEALNIE przepisanymi pominiętymi wierszami 0,955, szablon 0,960; różnica -0,5 pkt [-5,0; +3,9], a szablon pisze ok. 80 tokenów zamiast ok. 170 plus wiersze. Sufit metody nie bije rywala, testu 2 nie robię. ODPADA (kontrola, w rachunku).

## Runda 119: Dosłowna głowa, wyprowadzony ogon (soczewka: obciążenie)
Model pisze dosłownie tylko 2 pierwsze wiersze wyjścia; brama dopasowuje je do wierszy wejścia i bez modelu wyprowadza regułę (kolejność, nazwy kluczy, która komórka gdzie), resztę pisze sama, a do modelu wraca przy przypadku, którego jeszcze nie widziała, i przy polach pisanych. Bez skryptu. Ideator odrzucił to sam na danych tabel: 0,835 przy 0,30x czasu wobec 0,877 przy 0,28x dla bramki ze skryptem (`scratch/ind.py`); otwarte zostają logi po 200 wierszy.
Rywal najgroźniejszy, nigdy nie mierzony: szablon jednego wiersza z polami do wstawienia, ok. 60-100 tokenów.
Literatura: WĄSKO (LILAC 2310.01796: ta sama pętla między liniami logu; SYNTRA 2509.17393, GenCache 2511.17565). Wolne: wyprowadzenie reguły bez modelu z własnych pierwszych wierszy jednej odpowiedzi; przyrostowe. Test 1 robię mimo to: 2 min, zamyka kierunek.
Test 1 (`scratch/retry118.py`, ramię `template`, 72 prośby, 2 min GPU). KONIEC przed liczbami: szablon >= 0,93 komórek na zadaniu `plain`. Test 2 (40 kawałków logów po 200 wierszy) tylko po zdaniu; koniec przy < 3 pkt nad rywalem przy równym czasie i > 0,6x czasu przy równej dokładności.
Partia 9, ideator `obciążenie`: poza tym nic do postawienia.
Czwarty ideator (soczewka `analogia`) uruchomiony ok. 2:00 UTC na jedno wolne miejsce, rundę 120.
Ideator `analogia`: nic do postawienia. Jego jedyny kandydat (audyt partii: myślenie na 2-3 losowych pytaniach decyduje o reszcie dokumentu) odpadł w jego własnym rachunku: zysk z myślenia nie skupia się w partiach (F 0,46-0,88, `scratch/icc.py`). Nie liczę tego jako rundy, bo autor go nie zgłosił. Miejsce 120 czeka na kontynuację (117-119) albo na pomysł z wierszy BIRD, gdy tam wyjdzie zapas >= 8 pkt. Uwaga na przegląd: ruch agentowy (BFCL) to jedyny obszar z dużą opublikowaną różnicą i bez naszych wierszy.
Runda 117, pierwszy z czterech logów (HDFS, 3725 tokenów): τ 0,05 25% przy KL 0,014; τ 0,10 37% przy KL 0,122; zero przy τ 0,10 pomija tylko 9% i ma KL 0,164. Na razie poniżej kryterium.
WYNIK testu 1 rundy 117 (31 min procesora, 4 logi po 2,7-3,7 tys. tokenów, 8B Q8_0): τ 0,05 pomija 31,3% wierszy przy KL 0,010; τ 0,10 46,3% przy KL 0,042 (kryterium >= 35% i <= 0,05: ZDANE, ale cienko: HDFS sam ma 0,122); zero przy τ 0,10 pomija 10,8% i ma KL 0,124 (kontrola wyraźnie gorsza). Model czasu: 0,463 x 0,65 x 0,9 = 27%. Test GPU przy WĄSKO uzasadniony: mechanizm działa na 8B daleko od kontroli, a wolny element (przybliżone kopiowanie w obrębie jednego promptu, bez douczania) da się obronić tylko liczbami, których nikt nie ma.
Test 2, kryteria przed liczbami: silnik `twin` (szorstka łatka: liczy wszystko, ale podmienia wyniki; bliźniak = wcześniejsze wystąpienie-kotwica, zawsze liczone), ok. 120 pytań o logi i rekordy JSON z odpowiedzią wyliczoną programem, także o pola różniące prawie identyczne linie. Ramiona: pełne / τ 0,05 / τ 0,10 / zero / tekst skrócony szablonami (rywal). KONIEC, gdy: bliźniaki tracą >= 3 pkt do pełnego przy ustawieniu z >= 35% pominiętych wierszy; ALBO rywal tekstowy ma dokładność nie gorszą o > 1 pkt przy modelowanym czasie czytania nie wyższym niż bliźniaki.
Test 3: zegar prawdziwego pomijania (stały limit wierszy na warstwę, bo graf ggml ma stałe kształty); koniec przy < 25% oszczędności na paczce.
Łatka `engine/twin.patch` (+157 linii, 4 pliki; subagent, diff przeczytany): kotwica = 1. i potem co 4. wystąpienie trigramu, zawsze liczona; próg i tryb z pliku `/tmp/twin.conf` w kontenerze, więc ramiona bez restartu. Na procesorze (0,6B): τ 0 co do bajtu równe zwykłemu silnikowi, τ 0,10 pomija 0,39 / 0,50 wierszy (1,2 / 3,0 tys. tokenów). Na CUDA nieuruchomiona. Kontrola „zero" przy tym samym τ pomija dużo mniej, więc porównanie po liczbie pominiętych wierszy: ramiona zero τ 0,4 i 1.
Test 2 W KOLEJCE: na końcu `logs/look100c.sh` (po `retry118`, przed `bird`), `scratch/twinqa117.py`: 192 pytania (132 o świeże fragmenty 6 logów, 60 o rekordy JSON z tabel spoza rundy 88), wyniki `output/explore/loop3/twinqa117.{jsonl,twin}`, ok. 45 min. Ramiona: full, t05, t10, t20, zero40, zero100, short (szablony / CSV), short+t10, full2 (szum), stock (zwykły silnik, kontrola łatki). Koszt rywala = udział tokenów; koszt bliźniaków = 1 - 0,65 x pominięte. Skrócenie rywala: HDFS i Linux tylko 12-15%, Spark 51%, JSON 55%.
WYNIK testu 1 (2 min GPU). Pierwsze liczenie dało szablonowi tylko 0,316 na `plain`, ale to wina wypełniania, nie modelu: 32 z 72 szablonów mają dosłownie `<<exact column name>>` z mojego polecenia przy dobrym kluczu, a inne różnią się od nagłówka tylko podkreślnikiem. Po dopasowaniu nazw bez wielkości liter i znaków (`scratch/tmpl119.py`, poprawka po obejrzeniu wierszy, na korzyść RYWALA): 0,933 / 0,932 / 0,955, średnio 0,940 przy 78 tokenach, wobec 0,778 dosłownie (1852 tokeny) i 0,877 dla bramki ze skryptem. Próg końca (>= 0,93 na `plain`) osiągnięty. ODPADA (kontrola). Szablon jednego wiersza jest od teraz ramieniem do pobicia dla długiego mechanicznego wyjścia.

## Runda 120: Umowa na jeden wiersz (soczewka: wynik, po 119)
Długie mechaniczne wyjście (tabela na rekordy): model pisze bez myślenia szablon JEDNEGO wiersza (kolejność, puste komórki, obiekt z nazwanymi polami, ok. 80 tokenów), brama wypełnia wszystkie wiersze sama, a pola pisane swobodnie (`<<?>>`) generuje krótkimi równoległymi żądaniami. Własny element: poświadczenie; model pisze też dosłownie dwa pierwsze wiersze i szablon musi je odtworzyć, inaczej idzie odpowiedź dosłowna. Podstawa: runda 119 (0,940 przy 78 tokenach wobec 0,877 dla najlepszego dotąd ramienia). Najgroźniejszy rywal: sam szablon bez poświadczenia. Te 72 prośby są danymi strojenia.
Literatura: WĄSKO, blisko zajętego (AutoScraper 2404.12753: jedna odpowiedź daje wartość i ścieżkę, ścieżka przyjęta, gdy zwraca tę wartość; Evaporate, SemBaker 2608.06677, MetaConfigurator 2508.05192). Wolne: samo poświadczenie dwoma własnymi wierszami wewnątrz jednej odpowiedzi.
RACHUNEK bez GPU na zapisanych wierszach (`scratch/cert120.py`, klucze bez wielkości liter; dwa pierwsze wiersze dosłownej odpowiedzi jako poświadczenie): sam szablon 0,960, dosłownie 0,797, szablon z poświadczeniem 0,839, czyli -12,1 pkt [-17,6; -6,2]. Poświadczenie odrzuca 16 z 72 szablonów, z tego 14 w pełni dobrych, i odsyła do gorszej odpowiedzi dosłownej, a pięć z sześciu przyjętych błędnych ma ten sam błąd w obu postaciach. Nawet idealny wybór lepszej z dwóch daje najwyżej +0,8 [0,0; +2,3]. ODPADA (kontrola: sam szablon, który jest znaną techniką). Drugiej kontynuacji nie ma: zapas nad szablonem nie istnieje.
To ostatnia runda przed limitem. Pętla NIE jest jeszcze zakończona: czeka test 3 rundy 117.

# Status po 100 rundach

Data: 2026-12-29. Rundy 1-100 zamknięte, a także 101-116, 118 i 119; otwarte 117 i 120. Metody brak. Rundy 81-100: 16 zajętych, 4 odpadły, 46 min GPU w rundach. Razem 1-100: 59 zajętych, 41 odpadło, ok. 23 h GPU.

Lejek rund 81-100 z `rounds.csv`:
| soczewka | wybrane | zajęte wprost | wąsko | wolne | testowane na GPU | przeszły | GPU min |
|---|---|---|---|---|---|---|---|
| obciążenie | 5 | 2 | 3 | 0 | 0 | 0 | 0 |
| anomalia | 4 | 1 | 3 | 0 | 1 (1 w rachunku) | 0 | 25 |
| problem | 4 | 1 | 3 | 0 | 1 | 0 | 6 |
| odwrócenie | 4 | 1 | 3 | 0 | 1 | 0 | 15 |
| silnik | 3 | 3 | 0 | 0 | 0 | 0 | 0 |

Pomiary: `short110` (prośba o krótkie myślenie traci na AR-LSAT 3-4 pkt), `tile96` i `ub96` (paczka 768 zamiast 512: -12% czasu na pytanie, flaga), `draft113`. Anomalie: czas czytania nie rośnie równo z szerokością paczki; próg werdyktu przy -14,8. Kontynuacje: 116 po 88 (odpadła na kontroli), 120 po 119 (otwarta).

Trzy sygnały:
1. Werdykty „wolne": 0.
2. Testy dymne z przedziałem wyraźnie powyżej zera: 1, runda 117: +10,4 pkt [+1,5; +19,1] nad rywalem tekstowym i 0,0 [-3,7; +3,7] do pełnego czytania; oszczędność czasu jeszcze NIE zmierzona.
3. Najlepszy trop: runda 117; dotychczasowy (runda 20) +0,7 [-0,2; +1,7].

Otwarte, wpisy wyżej w dzienniku:
* 117 (Bliźniacze tokeny): test 3, zegar. Subagent pisze `engine/twinskip.patch` i obraz `twinskip`; koniec przy < 25% oszczędności na paczce wobec najlepszego zwykłego układu.
  Łatka gotowa: `engine/twinskip.patch` (+312 linii, diff przeczytany, obraz `twinskip`; na procesorze: wyłączona = co do bajtu zwykły silnik, pomijanie = identyczne z ręcznym podstawieniem tych samych wierszy).
  BIEGNIE test 3: tmux `clock117`, `logs/clock117.sh`, log `logs/clock117.log`, wyniki `output/explore/loop3/twinclock117.jsonl` i `twin-quota-*.txt`. Najpierw udziały na warstwę z τ 0,10 i 0,20 na pytaniach testu 2, potem zegar: zwykły silnik `-ub 768 / 2048 / 4096` wobec pomijania `-ub 4096 / 2048`, 1 i 12 wątków, dwa powtórzenia. KRYTERIUM przed liczbami: przy jednym wątku najlepsze pomijanie skraca czytanie o >= 25% wobec NAJLEPSZEGO zwykłego układu; inaczej KONIEC. Ramię „tiny" (2% wierszy) mierzy koszt samego wyboru wierszy.
  Potem, tylko po zdaniu: dokładność z zamrożonymi udziałami na 227 świeżych pytaniach (`scratch/twinclock117.py qa`), 9 nieużywanych logów i nowe tabele.
  WYNIK testu 3 (45 min GPU, zegar, 60 promptów przy jednym wątku i 90 przy 12, dwa powtórzenia zgodne w 1%; ms na token promptu przy jednym wątku): zwykły silnik `-ub 768` 0,257, 2048 0,270, 4096 0,265; łatka wyłączona 0,265 (= zwykły); pomijanie z udziałami τ 0,20 (45% wierszy) 0,224, z τ 0,10 (31%) 0,245. Wobec najlepszego zwykłego układu: -12,6% [-13,4; -11,8] i -4,7% [-5,5; -3,9]. Przy 12 wątkach czas ściany na prompt 0,79 s wobec 0,88 s (najlepszy zwykły, 4096), ok. -10%. Próg 25% NIEOSIĄGNIĘTY: runda 117 ODPADA (za mały zysk).
  Przyczyna: sam wybór wierszy (ramię „tiny", 2% wierszy) kosztuje +12,0% [+11,6; +12,4], czyli prawie połowę zysku; model czasu z testu 1 tego kosztu nie liczył. Gdyby wybór był darmowy, śmiałe ustawienie dałoby ok. -25%, ostrożne ok. -17% (rachunek, nie pomiar). Na kontynuację nie ma miejsca: numer 120 był ostatni.
  POMIAR po wyroku (nie zmienia go; opis tropu dla właściciela): dokładność zamrożonych udziałów na 227 świeżych pytaniach, tmux `fresh117`, `logs/fresh117.sh`, wynik `output/explore/loop3/twinfresh117.jsonl`; obok liczy się ocena BIRD (`logs/birdeval.log`).
  WYNIK pomiaru dokładności (22 min GPU, 227 świeżych pytań, 9 nieużywanych logów i nowe tabele, zamrożone udziały): pełne 0,700, powtórka 0,696 (szum), śmiałe (τ 0,20) 0,626: -7,5 pkt [-12,7; -2,6]; ostrożne (τ 0,10) 0,674: -2,6 [-6,1; +0,9] przy oszczędności tylko 4,7%. Na pytaniach testu 2 śmiałe -2,1 [-6,8; +2,6], razem (419 pytań) -5,0 [-8,7; -1,5]. Czyli trop upada też na dokładności: zysk -12,6% czasu jest okupiony realną stratą. Przewidywanie rundy („strata w granicach 1 pkt") nieprawdziwe. Najgorzej BGL (0,88 -> 0,54) i Mac (0,89 -> 0,68). Wcześniejsze zdanie, że to najlepszy trop pętli, WYCOFUJĘ.
  BIRD mini-dev (nowa, trudna wersja: 460 z 500 pytań „challenging"), trafność wykonania: wprost 10,8%, zwięźle 14,4%, krok po kroku 11,2% (po 500 pytań, 0,90 / 1,31 / 2,39 s na pytanie); myślenie 20,7% na zaledwie 29 pytaniach, gdzie każde tanie ramię ma 6,9%. Zapas wygląda na > 8 pkt, ale 29 pytań niczego nie rozstrzyga; ramię `think` przerwane, `logs/bird.sh` je wznawia (ok. 3-4 h).
* 120 (Umowa na jeden wiersz): zamknięta po tym statusie, odpadła w rachunku (wpis wyżej).
* BIRD zatrzymany przeze mnie na czas testu 3 (trzy tanie ramiona po 500 pytań gotowe, `think` przerwane, wznawia się samo): `logs/bird.sh`. Wcześniej: tmux `bird7`, `logs/bird.sh`, wynik `output/explore/loop3/bird.jsonl` (zapas na BIRD mini-dev; runda ma sens przy zapasie >= 8 pkt). Po nim zostaje serwer bez `--kv-unified`.
* Przegląd procesu: `ideas/review-100.md` (objął też 101-116 i 118-120). Część A zastosowana w `ideator.md` (nowy blok wzorców, domyślnie 2 pomysły). Część B CZEKA NA WŁAŚCICIELA: (1) twierdzenie „równa dokładność" ma być uznane dopiero, gdy CAŁY przedział 95% leży powyżej dopuszczalnej straty (domyślnie 3 pkt); (2) soczewka po ok. 15 pomysłach bez „wolne" i bez dodatniego testu ma być naprawdę zastąpiona w pliku. Wniosek recenzenta: jeśli zegar rundy 117 zawiedzie, zmienić przestrzeń szukania.
* Runda 117: słuszna uwaga przeglądu: test 2 zdany na wartości średniej (-2,6), a przedział sięga -7,8. Dlatego sam zaostrzam pełny przebieg, przed liczbami: dolny koniec przedziału różnicy do pełnego czytania musi leżeć powyżej -3 pkt; przy szerszym przedziale liczba pytań rośnie, wynik nie jest zaliczany.

# Status po 120 rundach (KONIEC PĘTLI: limit rund)

Data: 2026-12-29. Rundy 1-120 zamknięte, żadna nie potwierdzona: 70 zajętych, 50 odpadło, 1521 min GPU w rundach. Rundy 101-120: 11 zajętych, 9 odpadło, 142 min GPU.

Lejek rund 101-120 z `rounds.csv`:
| soczewka | wybrane | zajęte wprost | wąsko | wolne | testowane na GPU | przeszły | GPU min |
|---|---|---|---|---|---|---|---|
| anomalia | 5 | 1 | 4 | 0 | 1 (1 w rachunku) | 0 | 5 |
| problem | 3 | 2 | 1 | 0 | 0 | 0 | 0 |
| współdziałanie | 3 | 2 | 1 | 0 | 0 | 0 | 0 |
| silnik | 3 | 1 | 2 | 0 | 1 (1 w rachunku) | 0 | 5 |
| analogia | 2 | 1 | 1 | 0 | 1 | 0 | 25 |
| wynik | 2 | 0 | 2 | 0 | 1 (1 w rachunku) | 0 | 5 |
| obciążenie | 1 | 0 | 1 | 0 | 1 | 0 | 2 |
| odwrócenie | 1 | 0 | 1 | 0 | 1 | 0 | 100 |

Pomiary: `ub96` i zegar rundy 117 (paczka 768 najlepsza dla jednego czytającego, 4096 dla dwunastu), BIRD (trzy tanie ramiona; myślenie przerwane na 29 pytaniach). Kontynuacje: 116 po 88 i 120 po 119, obie przegrały z kontrolą.

Trzy sygnały:
1. Werdykty „wolne": 0 ze 113 sprawdzeń.
2. Testy dymne z przedziałem wyraźnie powyżej zera: żaden się nie utrzymał. Runda 8 (+4,1 [+0,2; +7,5]) dała w pełnym przebiegu +0,1; runda 117 biła rywala tekstowego o 10,4 [+1,5; +19,1], ale na świeżych pytaniach straciła 7,5 pkt [2,6; 12,7] do pełnego czytania, a zegar pokazał -12,6% zamiast progu 25%.
3. Najlepszy trop: runda 20 (+0,7 [-0,2; +1,7]), dalej ok. 1 punktu.

REKOMENDACJA: nie robić kolejnych rund w tej przestrzeni; zmienić ograniczenie. Od najlepiej popartej danymi:
1. Rodzaj wkładu: praca pomiarowa zamiast metody (prawo kroku, koszt mieszanych paczek, szerokość paczki, przeciek limitu myślenia, próg werdyktu, protokół z kontrolą). Jedyne powtórzone zyski z zegarem to ustawienia serwera (-17%, -12%). Nowość tych wyników NIE była sprawdzana jako całość.
2. Obciążenie: najpierw zmierzyć pełną linię stałych ramion tam, gdzie może być stroma: dokończyć myślenie na BIRD (`logs/bird.sh`, ok. 3-4 h; na 29 pytaniach 20,7% wobec 6,9%) i ruch agentowy (nigdy u nas niemierzony). Sam zapas nie wystarcza: na AR-LSAT było 60 pkt zapasu i żadnej metody.
3. Model: wszystko mierzono na Qwen3-8B; przed zmianą zmierzyć tę samą linię na jednym innym modelu.

Przegląd końcowy: `ideas/review-120.md`; część A zastosowana w `ideator.md`. Część B CZEKA NA WŁAŚCICIELA (zmiany w `CLAUDE.md`): (1) „równa dokładność" tylko, gdy cały przedział leży powyżej dopuszczalnej straty; (2) twierdzenie o czasie dopiero po zmierzeniu narzutu własnej metody; (3) naprawdę zastępować soczewkę po ok. 15 nieudanych pomysłach.
Stan maszyny: zwykły silnik `latest`, NP=12, `--kv-unified`; żadne zadanie nie biegnie.

# Sesja 2026-12-29 (od 08:19 UTC, limit 18:19 UTC)

## Dochodzenie: schodki w czasie czytania promptu (`tile96`)

Start 08:21 UTC, subagent `investigator`. Anomalia: Q8_0, jeden slot, 512 tokenów 168 ms, 768 tokenów 189 ms (0,33 wobec 0,25 ms na token). Hipotezy i ich liczby dopiszę przed biegiem.
Równolegle: budowa najnowszego wydania silnika `stock-b13793` (tmux `build13793`, `logs/build13793.log`), ramię rywala dla każdej zmiany w silniku.

## Pomiar: ruch agentowy (`agent121`)

Nigdy tu niemierzony: 24 sesje, każda 8 tur; start 2000-4000 tokenów, co turę wynik narzędzia (mediana 300 tokenów, do 2000) i 40-160 tokenów odpowiedzi, 1 s przerwy; żądania dokładne co do tokenu, slot na sesję. 12 i 4 sesje naraz. Skrypt `scratch/agent121.py`, `logs/agent121.sh`, wiersze `output/explore/loop3/agent121.jsonl`.
Oczekiwanie (prawo kroku + 0,30 ms na czytany token, `sim`): przy 12 sesjach 175 s bez podatku mieszanej paczki, 256 s z podatkiem 7 ms na 1000 komórek na paczkę 512 (układ wspólny), czyli podatek = 32% czasu serwera; przy 4 sesjach 104 i 114 s (9%).
Ramiona, dwa powtórzenia: wspólny 512, wspólny 768, bez wspólnego 768, najnowsze wydanie b13793 wspólny 768; raz domyślne czyszczenie slotów. Rozstrzyga: czy ruch agentowy ma podatek ponad 20% i czy któryś układ albo nowe wydanie już go usuwa.

## Pomiar: gotowe głowice szkicujące pod obciążeniem (`stack121`)

Luka w linii stałych ramion: dla Qwen3-8B są publiczne głowice DFlash2, DSpark i DFlash (GGUF, pobrane do `models/`), a b12444 je obsługuje (`--spec-type draft-dflash2` itd.). Szkicują cały blok jednym przejściem, więc szerokość jest równa we wszystkich slotach. Nigdy tu nie mierzone.
Obciążenie: myślenie na ok. 3300 tokenach dokumentu, zachłannie, cięcie na 512 tokenach, 48 pytań przy 12 pracownikach i 6 przy jednym; układ bez `--kv-unified`, `-ub 768`. Skrypt `scratch/stack121.py`, `logs/stack121a.sh`, wiersze `output/explore/loop3/stack121.jsonl`.
Oczekiwanie z tabeli szerokości (krok 62 ms bez szkicu, 77 przy 4, 83 przy 8, 127 przy 16 dodatkowych na slot): przy przyjęciu ok. 3 tokenów na krok i darmowej głowicy 2,3x szybsze pisanie dla 7 szkicowanych, ok. 1,7x dla 15. Karta autora podaje 2,1x dla jednego użytkownika i ostrzega, że przy wielu użytkownikach zysk może zniknąć. Rozstrzyga: czy szkic wchodzi do stałej linii jako rywal wszystkiego, co przyspiesza myślenie, i ile kosztuje sama głowica pod obciążeniem.

Hipotezy dochodzenia (subagent, 08:24 UTC): H1 kolejność pracy: w `launch_mul_mat_q` (`mmq.cuh`) przy wypełnieniu ostatniej fali 48 jednostek poniżej 90% kafelki idą trybem stream-k i sąsiednie jednostki czytają te same wagi osobno z pamięci zamiast razem z L2; dotyczy `ffn_down` przy 4, 5 i 8 kafelkach. H2 narzut samego stream-k. H3 szum albo liczba kafelków. Ta sama wada jest nazwana i naprawiona w llama.cpp PR 32921 (scalony 2026-12-08, zawarty w b13793).
Pomiar rozstrzygający (`logs/tile121.sh`, 8 startów po ok. 1 min): te same szerokości na b12444 i b13793, ABBA. H1/H2: 512 spada ze 168 do ok. 138 ms, 1024 z 326 do ok. 255, 768 bez zmian (189), 392 zostaje ok. 147. H3: bez zmian. H1 od H2 nie rozdzielam (wymaga łatki), bo naprawa jest w obu przypadkach ta sama i już wydana, a koszt (5% przy jednym slocie, 10-12% przy 12, liczony) leży pod progiem 20%.
Kolejka GPU (tmux `queue1`): `tile121` -> `stack121a` -> `agent121`; logi `logs/{tile121,stack121a,agent121}.log`.

Wynik (`tile121`, 4 min GPU, mediany ms, b12444 / b13793): Q8_0 512 tok 168,6 / 136,0; 1024 323,2 / 248,8; 768 185,0 / 182,8; 392 146,5 / 147,2; Q4_K_M 512 146,0 / 136,0; 1024 290,2 / 271,7. Zgodne z H1/H2 (przewidywane 138, 255, 189, 147), H3 odpada. **Dochodzenie zamknięte, `explained: yes`**: tryb stream-k przy niepełnej ostatniej fali kafelków; koszt 17-19% czytania przy `-ub 512`, 5-12% czasu serwera (liczony); naprawione w wydaniu, więc fakt, nie runda. Flaga `-ub 768` już to zbiera.
Ten sam subagent sprawdza na sucho drugą anomalię: dziury przy szerokości 17 i przy 7 czytających.

## Dochodzenie: dziury przy szerokości 17 i przy 7 czytających

Raport na sucho (ten sam subagent, bez GPU): przyczyna w `launch_fattn` (`fattn-common.cuh:1207-1250`), nie w mnożeniu wag. Zapytania idą kafelkami po 8 albo 16 kolumn; szerokość 17 to dwa kafelki nad tymi samymi komórkami, a przy wypełnieniu poniżej 75% z 96 bloków (k = 4, 7, 8) kafelki trafiają do różnych bloków i pamięć jest czytana dwa razy. Model `P(k*w) + 0,614 * k * C * odczyty` ma medianę błędu 1,7% na wierszach `width65-trace` (k = 4 / 7 / 8: 117 / 173 / 209 ms liczone, 115 / 175 / 208 zmierzone; dziury bez dopasowanego parametru). Dziura przy 7 czytających wspólne komórki: 7,0 odczytów liczone i zmierzone, ale dla 5 i 9-12 czytających model się myli. Nie dowiedzione przełącznikiem. Koszt omija się za darmo: szkic najwyżej 15 tokenów. Nie runda.
Użyteczne: przy 12 slotach i 3,3 tys. komórek przejście o szerokości 4 / 8 / 10 / 11 / 16 na slot kosztuje (model) 74 / 82 / 86 / 106 / 114 ms: próg na 128 kolumnach łącznie.

## Dochodzenie: szkic blokowy traci zysk pod obciążeniem (`stack121`)

Pierwsze wiersze (08:37 UTC): DFlash2 ze szkicem 3 trafia 2,9 tokena na krok. Jeden slot: 38,1 -> 16,8 ms na token (2,3x). Dwanaście slotów: 99,3 -> 90,5 ms (1,10x), czyli ok. 264 ms na cykl zamiast oczekiwanych 100-130. Brakuje ok. 140 ms na cykl. Ten sam objaw jest opisany publicznie jako nierozwiązany (`ideas/problems.md`: DFlash2 na DGX Spark nie skaluje się z liczbą klientów).
Subagent `investigator` czyta drogę jednego cyklu; hipotezy z liczbami dopiszę przed pomiarem. Dalsze ramiona (`stack121a`: szkic 7 i 15, DSpark, DFlash, układ wspólny, wydanie b13793) biegną.

Hipotezy (subagent, 08:47 UTC; `scratch/inv173/`). Czysty cykl przy 12 slotach: DFlash2 ze szkicem 3 / 7 / 15 = 208 / 229 / 264 ms, z tego przejście modelu 71 / 78 / 109, reszta 13-15 ms NA SLOT, prawie niezależnie od szerokości (jeden slot: 10-13 ms). Głowica zachowuje się, jakby biegła raz na slot.
- H1: uwaga głowicy nie jest przyczynowa, więc `embd_all` = true i bez `--kv-unified` `llama_kv_cache::init_batch` woła `split_seq`: jedna mikropaczka na sekwencję; do tego `process()` w `speculative.cpp` wstrzykuje cechy modelu osobnym przejściem na slot. H2: tylko wstrzyknięcia są szeregowe. H3: praca na kolumnę (próbkowanie).
- Pomiar: silnik `onepass` (zegary + przełącznik `LLAMA_SPEC_ONEPASS`: 1 = jeden szkic na wszystkie sloty, 3 = także jedno wstrzyknięcie), `logs/onepass121.sh`, log `logs/onepass121.log`, ślady `slots/op*.jsonl`, 8 startów. Przewidywany czysty cykl dla szkicu 7: ustawienie 0 / 1 / 3: H1 229 / 140-150 / 100-110 ms; H2 229 / 229 / 95; H3 bez zmian. Liczę też tokeny na krok (dziś 3,86), bo wspólne przejście mogłoby zepsuć trafność.
- Koszt przy H1 (liczony): głowica 41% czasu serwera; najwyżej 158 -> 105 s wobec 198 s bez szkicu. Wydanie b13793 ma w kodzie to samo (zegar w kolejce). To przyczyna warta rundy, jeśli się potwierdzi.
Kolejka: `stack121a` -> `onepass121` (z budową silnika) -> `agent121real`.

## Runda 121: jedno przejście głowicy szkicującej dla wszystkich slotów

Soczewka `cause`, z dochodzenia wyżej. Stos: wagi Q8/Q4 + gotowa głowica blokowa DFlash2 + układ bez wspólnej pamięci; element własny (warianty): (a) jedno wstrzyknięcie i jeden szkic na wszystkie zajęte sloty; (b) wstrzyknięcie wprost w przejściu modelu; (c) szerokość szkicu z liczby zajętych slotów, tak by suma kolumn stała na progu sprzętu (128 na mnożenie wag, 16 na odczyt KV).
Oś: czas pisania przy 12 slotach. Rywale: ta sama głowica w zwykłym silniku (158 s na 48 pytań), z `--kv-unified`, w wydaniu b13793; brak szkicu (198 s). Górna granica (liczona): 158 -> 105 s.
Sprawdzenie literatury biegnie w tle (08:50 UTC). Kryteria testu dopiszę przed liczbami.

## Runda 122: resztki cech (stany ukryte odrzuconych kolumn)

Soczewka `odwrócenie` (ideator). Mechanizm: przejście sprawdzające liczy stany ukryte dla wszystkich 15 szkicowanych kolumn, a zostają tylko te przyjęte (ok. 3-4); reszta jest wyrzucana. Głowica dostaje je jeszcze przez jeden cykl jako dodatkowy kontekst następnego bloku. Sprawdzanie zostaje dokładne, więc wynik się nie zmienia. Podstawa: 4,36 tokena na krok przy 15 szkicowanych, ok. 11 opłaconych kolumn na slot idzie na straty.
Przewidywanie: 4,36 -> 5,4 tokena na krok; jeden slot 11,9 -> 9,6 ms na token (-19%). Rywal: ponowne podanie odrzuconych tokenów jako szkicu (Token Recycling, Jacobi).
Kryterium przed liczbami (24 pytania, jeden slot, szkic 15, przełącznik 0/1/2): koniec poniżej 4,7 tokena na krok albo gdy przedział różnicy (bootstrap po pytaniach) obejmuje zero. Łatka `engine/leftover.patch` (subagent) i literatura w toku, 08:58 UTC.
Drugi pomysł ideatora (kontrast z rzędem bez dokumentu sprawdzany tym samym szkicem) odłożony: zapas ok. 3 pkt F1, a dekodowanie kontrastowe jest opublikowane.

Wynik `stack121a` (jeden bieg na ramię; sekundy na 48 pytań / tokeny na krok / czysty cykl w ms, 12 slotów): bez szkicu 198 / 1 / 70; DFlash2 3 / 7 / 15: 182 / 2,92 / 208, 158 / 3,86 / 229, 161 / 4,36 / 264; DSpark 3 / 7: 197 / 2,57 / 206, 186 / 3,38 / 243; DFlash 7: 221 / 2,47 / 214; DFlash2 7 na b13793: 151 / 3,92 / 219; **DFlash2 7 z `--kv-unified`: 115 / 3,90 / 130**.
Wniosek: H1 potwierdzona zwykłą flagą (przewidywane 110-135). Wspólna pamięć scala szkic wszystkich slotów w jedno przejście; zostaje ok. 48 ms ponad przejście modelu (82), z tego większość to osobne wstrzyknięcia na slot. Najlepsze stałe ramię dla myślenia: `--kv-unified -b 2304 -ub 768` + DFlash2 ze szkicem 7: 1,72x szybciej niż bez szkicu. W tym ramieniu czytanie promptów to już 54% zegara.
Skutek dla rundy 121: flaga zabiera większość zysku. Na promptach 3,3 tys. tokenów jedno wstrzyknięcie może dać najwyżej ok. 10% (115 -> 103 s); na krótkich promptach z długim myśleniem ok. 20-25% cyklu (liczone). Pomiar `onepass121` to sprawdzi.
Pomysły ideatora `stos`: „czytanie pod otwarciem myśli" odrzucone rachunkiem (12 x 32 kolumny to dwa odczyty KV: ok. 146 ms zamiast 82, czyli 0,22 ms na token wobec 0,25 najlepszą flagą); „nierówne szkice na wspólnych komórkach" niewybrane (wybór szkiców w paczce pod budżetem kolumn jest opublikowany).

Runda 122 zamknięta (09:03 UTC): ZAJĘTE. ReAnchor (2610.26531) robi to bez uczenia na gotowych głowicach (+15% długości, +13% szybkości), Carryover Drafting (2609.14717) dokładnie tym mechanizmem po douczeniu. Łatka `engine/leftover.patch` jest gotowa, niezbudowana i nietestowana.

Literatura do rundy 121 (09:06 UTC): ZAJĘTE we wszystkich wariantach. vLLM wstrzykuje i szkicuje jednym przejściem dla wszystkich żądań, wzorcowy kod DFlash łączy oba w jedno, EdgeAgent i PlateauTree trzymają budżet szkicu na progu mnożenia. Bieg `onepass121` dokańcza dochodzenie (nie rundę).

## Pomiar: cały stos znanych części (`stackfull`)

Zegar przed pomysłami soczewki `stos`: te same 48 pytań, myślenie na 3,3 tys. tokenów, 12 pracowników, silnik b13793 z `--kv-unified -b 2304 -ub 768` (ma naprawę kwantowanej KV). Ramiona: bez głowicy; + DFlash2 7; + Q4_K_M; + NVFP4 (nowe wagi `models/Qwen3-8B-NVFP4.gguf`, W4A4 przy czytaniu); + KV q8_0; wszystko razem; bez jednej części. Skrypt `logs/stackfull121.sh`, log `logs/stackfull121.log`.
Oczekiwanie: sama głowica 198 -> 115 s; Q4_K_M sama ok. 1,2x; q8_0 KV sama ok. 1,1x; NVFP4 czytanie ok. 1,5x szybsze. Gdyby się mnożyły: 198 / (1,72 * 1,2 * 1,1) = 87 s. Mniejszy zysk łączny = zderzenie = wiersz anomalii.

## Runda 123: głowica szkicująca jako naprawa kwantyzacji

Soczewka `stos` (z głównej sesji, z zapasu między wagami). Mechanizm: gotowa głowica była uczona na wyjściach modelu w pełnej precyzji. Gdy model biegnie na wagach Q2_K/Q3_K_M, głowica i tak stoi obok jako szkicownik, więc jej rozkład niesie za darmo wiedzę o modelu niezepsutym. Sprawdzanie decyduje na mieszance obu rozkładów tylko tam, gdzie model niskobitowy jest niepewny. Dwa zyski naraz: więcej przyjętych tokenów i mniejsza strata jakości.
Podstawa: Q2_K na MMLU-Pro 0,70 wobec 0,80 (Q4_K_M) i 0,78 (Q6_K), myśli 1445 tokenów dłużej; zapas 10 pkt. Rywal: Q4_K_M z tą samą głowicą (zwykłe sprawdzanie).
Granica na sucho przed łatką: na tych samych prefiksach policzyć pozycje, gdzie Q2_K i Q8_0 wybierają inny token, i sprawdzić, jak często głowica stoi po stronie Q8_0. Koniec, gdy na tych pozycjach głowica wskazuje token Q8_0 nie częściej niż token Q2_K.
Literatura w toku (09:07 UTC). Równolegle ideator `problem`.

Uwaga organizacyjna (09:08 UTC): inna sesja na tej maszynie przekazała decyzję właściciela, że silnikiem odniesienia staje się wydanie b13793 zamiast b12444; to ona zmienia `Makefile`, `docker-compose.yaml` i `CLAUDE.md`. Moje skrypty w kolejce nazywają wersję jawnie (`stackfull121`: b13793; `agent121last`: b12444 i b13793; `r123a`: silnik `lean` na b12444), więc zmiana ustawień domyślnych ich nie dotyka.

### Dochodzenie stack121: wynik testu przełącznika (09:11 UTC)

Szkic 7, 12 slotów, układ bez `--kv-unified`, mediana czystego cyklu: przełącznik 0 (jak w wydaniu) 227 ms, 1 (jedno przejście szkicujące) 141 ms, 3 (jeszcze jedno wspólne wstrzyknięcie) 137 i 136 ms. Ściana 155 / 124 / 120 i 118 s. Przewidywania H1: 229 / 140-150 / 100-110. H1 potwierdzona co do przejścia szkicującego (różnica 86 ms), a jej druga część NIE: wspólne wstrzyknięcie daje 4 ms zamiast ok. 40. Zostaje ok. 50 ms cyklu ponad samo przejście modelu docelowego; na co idzie, jeszcze nie wiadomo (ślady `slots/op*.jsonl`).

## Pomiar: podstawa na b13793 (`base13793`)

Nowy silnik odniesienia. Skrypt `logs/base13793.sh`, log `logs/base13793.log`, wiersze `law13793.jsonl`, `readsweep.jsonl` (etykiety `r13793-*`), `output/baseline/Q8_0-b13793/`. Kolejka `queue1` w tmux: `onepass121` -> `base13793` -> `r123a` -> `stackfull121` -> `agent121last`.
1. Prawo kroku (12/8/4/2/1 slotów, 0,3 / 3,5 / 7 / 14 tys. komórek) dla KV f16, q8_0, q4_0, z `--kv-unified` i bez. Oczekiwanie: f16 wspólne 36,1 + 0,37k + 0,611kC jak na b12444; kwantowana KV ze wspólną pamięcią już nie wolniejsza od f16 (naprawa z 1 grudnia), współczynnik ok. 0,47 (q8_0) i 0,38 (q4_0).
2. Zimne czytanie, 72 pytania na 12 pracowników i 20 na jednego, po dwa razy. Oczekiwanie z PR 32921: 512 dogania 768, więc przewaga 768 maleje z 12% do ok. 0-3%.
3. Celność MMLU-Pro bez myślenia (200) i z myśleniem do 4096 tokenów (100), w parach z wierszami b12444. Oczekiwanie: różnica w szumie (poniżej 3 pkt bez myślenia).

### Dochodzenie stack121: zamknięte, wyjaśnione

Oś czasu jednego pełnego cyklu ze śladu (12 slotów po 8 kolumn): przejście modelu docelowego 82 ms, wstrzyknięcia 0,6 ms każde (12 osobnych 8 ms, jedno wspólne 1 ms), przejście głowicy 19 ms, wybór tokenów i obsługa ok. 8 ms; razem 119 ms (przełącznik 1) i 111 ms (przełącznik 3). Mój wcześniejszy szacunek ok. 40 ms na wstrzyknięcia był zły: kosztują 8. Przyczyna utraty zysku: bez `--kv-unified` głowica przebiega raz na każdy zajęty slot (ok. 86 ms z 227). W układzie wspólnym wydanie robi to samo jednym przejściem, więc wady do usunięcia nie ma.
Runda 121 zamknięta: ZAJĘTE (vLLM, SGLang, wzorcowy kod DFlash), 0 min GPU poza dochodzeniem.
Dochodzenia: 3 rozpoczęte, 3 wyjaśnione (schodki czytania; dziury przy szerokości 17, bez dowodu przełącznikiem; głowica pod obciążeniem).

## Runda 124: szerokie czytanie z zapasu i doklejony mostek

Soczewka `problem` (linia o ponownym użyciu KV poza przedrostkiem, 2610.15186). Każdy fragment zbioru czytany raz, osobno; przy pytaniu komórki ok. 8000 tokenów fragmentów dołączane bez czytania, a 2 najlepsze fragmenty (ok. 700 tokenów) i pytanie doklejane jeszcze raz zwykłym tekstem, więc widzą całość. Nasz element: naprawa przez doklejenie i szerokość zamiast przeliczania komórek.
Podstawa: czytanie to 54% ściany z głowicą; krótkie odpowiedzi psuje głównie brak fragmentu (F1 0,58-0,68 z nim, 0,19-0,24 bez). Przewidywanie (z prawa kroku, nie z zegara): 0,55 wobec 1,3 s na pytanie przy F1 w granicach 3 pkt. Rywal: te same sklejone bloki bez mostka; drugi: 1000 zimnych tokenów.

## Runda 125: zapomnij, co głowica i tak zgadła

Soczewka `problem` (linia o wyrzucaniu KV w długim myśleniu, 2610.20641). Każdy token myślenia ma za darmo znak: zgadnięty przez głowicę albo poprawiony przez model. Poza ostatnimi 512 tokenami serwer wyrzuca komórki zgadniętych, poprawione zostawia.
Podstawa: przy 3,9 tokena na cykl ok. 74% tokenów jest zgadniętych; KV to ok. 22% czasu na AR-LSAT przy 12 slotach. Przewidywanie: -13% czasu (AR-LSAT), ok. -20% przy myślach ok. 7 tys. komórek. Rywal: tyle samo komórek losowo albo według własnego prawdopodobieństwa modelu. Zegar najpierw: narzut powyżej 4% kończy rundę.
Literatura obu w toku.

## Runda 126: zwiadowca z dłuższym kontekstem

Soczewka `stos`. Duży model (8B z głowicą) zaczyna myśleć na 1000 tokenów. Qwen3-0.6B przeczytał 3000 i co ok. 64 tokeny ocenia bieżącą myśl. Gdy jego najlepszy ciąg dalszy zaczyna nazwę, która stoi tylko w nieprzeczytanym przez 8B fragmencie, brama dokleja ten fragment. Nasz element: niezgodność szkicownika wynikająca z nierównych kontekstów wskazuje, co doczytać.
Podstawa (300 pytań siatki, wiersze `reread`): F1 z myśleniem 0,530 / 0,593 / 0,659 przy 1000 / 2000 / 3000 tokenów, czyli 13 pkt zapasu; ok. 10 z nich niesie 45 pytań. Przewidywanie (z modelu czasu): 92 wobec 115 s przy F1 w granicach 3 pkt. Rywal: następne 700 tokenów z wyszukiwarki, bez zwiadowcy.
Test odrzucający (`scratch/r126/`, ok. 15 min GPU, bez łatki): model 0.6B czyta 3000 tokenów i dopisuje po 12 tokenów w miejscach nazw i początków zdań zapisanych myśli. Koniec, gdy wskaże brakujący fragment w mniej niż 60% pytań potrzebujących, gdy odezwie się w ponad 35% pozostałych, albo gdy następne 700 tokenów z wyszukiwarki trafia równie często.
Drugi pomysł ideatora (przerzedzenie tokenów po 14 warstwach i łączenie reszty z kilku pytań w szerokie przejście) odłożony: rdzeń pokrywa się z rundą 73 (LazyLLM, GemFilter).
Łatka zegarów przeniesiona na b13793 (`engine/trace.patch`; stara wersja: `engine/trace-b12444.patch`), niezbudowana.

Runda 124 zamknięta (09:18 UTC): ZAJĘTE. 2611.06397 przenosi najlepszy fragment (albo trzy) tuż przed pytanie i przelicza go nad sklejoną pamięcią, bez uczenia, na Qwen3-8B; APE kupuje jakość szerokością. 0 min GPU.

## Przekazanie: stan na 09:19 UTC (restart sesji na prośbę drugiej sesji; limit nadal 18:19 UTC)

Czekacze i subagenci tej sesji giną z nią. Zadania w tmux żyją dalej: sprawdź `pgrep -af '[b]ash \./logs'` i logi, potem ustaw nowy czekacz. Uwaga: czekacz z `pgrep -f 'bash ./logs/x.sh'` wewnątrz `bash -c` trafia we własny wiersz poleceń i nie kończy się nigdy; pewny jest znacznik w logu (`grep -q ALLDONE log`).

**Kolejka GPU: sesja tmux `queue1`, jedno zadanie po drugim.** Trwa `logs/onepass121.sh`, potem `logs/agent121real.sh` uruchamia po kolei (każdy log kończy się `ALLDONE`, całość `QUEUEDONE` w `logs/agent121real.log`; działającego skryptu nie edytować, bo bash czyta go w trakcie):
1. `onepass121` (log `logs/onepass121.log`): zostało ramię `op3-7-uni` (jedno przejście głowicy, układ wspólny). Tylko dopełnia zamknięte dochodzenie; porównać ze 115 s z `stack121`. Powtórka `op0-7b` dała 151,6 s (pierwsza 154,7).
2. `base13793` (`logs/base13793.log`, ok. godziny): podstawa na nowym silniku. Oczekiwania w sekcji `## Pomiar: podstawa na b13793`. Dopasowanie prawa: `python3 -I scratch/base13793/law.py fit`. Wynik idzie do sekcji 1 faktów z nazwą wydania i jest rywalem każdego testu czasu.
3. `r123a` (`logs/r123a.log`, wiersze `side123-*.jsonl`): test odrzucający rundy 123; sam buduje obraz `lean` na b12444.
4. Zaczepy `logs/hook1.sh` do `hook3.sh`, jeśli istnieją: miejsce na dopuszczony test. Teraz puste.
5. `stackfull121` (`logs/stackfull121.log`, wiersze `stack121.jsonl`, etykiety `f-*`): części stosu osobno, razem i bez jednej; dodatkowo `-b 9216` z głowicą (przewidywane -6% ściany). Zderzenie części = wiersz anomalii.
6. Zaczepy 4-6, potem `agent121last` (`logs/agent121last.log`, `agent121.jsonl`, etykiety `new-*`): ruch agentowy. Zmiana wobec planu: tylko b13793, bez ramion b12444. Rozstrzyga, czy podatek mieszanej paczki przekracza 20% czasu; wtedy dochodzenie, inaczej fakt. Zaczepy 7-9 na końcu.
Skrypty zatrzymują kontener `embed`; po kolejce przywrócić: `make up SERVICES="llm embed" ...`.

**Rundy otwarte (bez wiersza w `rounds.csv`):**
* 123 (`stos`, głowica jako naprawa Q2_K/Q3_K_M). Literatura: NARROW (CoSpec 2605.24793, CoS 2502.01662, DIVERSED 2604.07622, MARS 2601.15498, ASD 2608.03447, AASD 2505.13204). Wolne tylko pytanie, czy głowica niesie wiedzę o pełnej precyzji, którą model niskobitowy stracił. Dowody przeciw: luźne progi wydłużają myśli 1,54x (2610.23818); głowica czyta stany modelu niskobitowego, więc jej błędy mogą być te same. Test `r123a` jest tani, więc biegnie: 24 pytania MMLU-Pro, po 1024 tokeny; na pozycjach niezgody Q8_0 rozstrzyga, kto ma rację. Koniec, gdy głowica ma rację nie częściej niż model niskobitowy w każdym przedziale marginesu. Gdy przejdzie, rywalem jest ta sama reguła marginesu bez głowicy, RATIO (2609.39801) i ta sama reguła na Q8_0. Do `occupiedideas.md` jeszcze niewpisana.
* 126 (`stos`, zwiadowca z dłuższym kontekstem). Literatura: NARROW. AsymSpec (2608.26004) ma szkicownika z pełnym kontekstem i model ze skróconym na tych samych zbiorach, ale steruje rozkładem i niczego nie dokleja; pisze, że szkicowniki do 0.6B nie dają pewnego sygnału, a minimum to 1.7B. Wolne: niezgodność jako wskaźnik fragmentu, który doklejamy do otwartej myśli. Test dopuszczony, bo jest tani (ok. 20 min, bez łatki), a zapas to 13 pkt; dopisany zwiadowca 1.7B. NIE jest w kolejce: `cp scratch/r126/job.sh logs/hook1.sh` przed końcem `r123a`, później wolny numer 4-9. Skrypt nie był jeszcze uruchamiany. Progi w sekcji rundy, liczone osobno dla 0.6B i 1.7B. Gdy przejdzie, następnym rywalem jest wyszukiwarka z ostatnim zdaniem myśli jako zapytaniem w tych samych chwilach, a potem AsymSpec. Do `occupiedideas.md` jeszcze niewpisana (wiersz niżej).
Pomysłów czekających na sprawdzenie literatury nie ma. Zamknięte w tej sesji: 121, 122, 124, 125 (wszystkie zajęte). Dochodzenia: 3 rozpoczęte, 3 wyjaśnione, żadne nie dało rundy z wolnym elementem.

**Silnik.** `engine/src` czysty, nadal na b12444; po sprawdzeniu, że nikt go nie czyta: `make engine-src`. Osobny klon b13793: `scratch/port/src`. Łatki:
* `engine/trace.patch`: zegary przeniesione na b13793, sprawdzone tylko składniowo; `ggml-cuda.cu` nigdy niekompilowany, obraz niezbudowany. Po budowie: krok bez śladu ma być równy wydaniu, `in_wait_us` > 0 przy dalszych paczkach długiego promptu. Stara wersja: `engine/trace-b12444.patch` (obraz `trace` istnieje).
* `engine/onepass.patch` (b12444, zawiera zegary; `LLAMA_SPEC_ONEPASS` 0-3, tylko układ bez `--kv-unified`): zrobiła swoje, nie przenosić.
* `engine/lean.patch` (b12444, onepass + `LLAMA_SPEC_LEAN` próg marginesu i `LLAMA_SPEC_LOG`): używa jej runda 123; przenieść tylko, gdy runda przejdzie.
* `engine/leftover.patch` (b12444, `LLAMA_SPEC_LEFTOVER` 0-3): runda 122 zajęta, niebudowana, nie przenosić.

**Terminy:** blok statusu z zapisem do repozytorium najpóźniej ok. 11:20 UTC (trzy godziny od startu o 08:19) albo po 10 rundach. Przegląd `retro` na koniec: warunek trzech zamkniętych dochodzeń jest już spełniony.

Runda 125 zamknięta (po przekazaniu): NARROW, bez testu. Counter-Causal Surprise (2607.27600) wyrzuca przewidywalne tokeny bez uczenia na Qwen3-8B, a Random Attention (2609.03430) pokazuje, że przy zachowanym prompcie losowe wyrzucanie dorównuje najlepszym ocenom. Wolny jest tylko sam znak przyjęcia. Granica: KV to ok. 22% czasu na AR-LSAT, z tego do usunięcia najwyżej ok. 74%, czyli poniżej progu 20%. 0 min GPU.

Wiersz do `occupiedideas.md` dla rundy 126, gdy zostanie zamknięta (09:20 UTC):
`* [Scout with the longer context (a small model that read more scores the large model's thought; a mismatch points to the passage to append; search loop, round 126) - AsymSpec runs a full-context drafter against a compressed-context verifier, training-free, Qwen3, same LongBench sets, and steers logits by the drafter's with/without-context difference; reports that drafters of 0.6B and below fail; also SpecSteer (2603.16219), ReaLM-Retrieve (2604.26649), SlimPLM (2402.12052), SAGE (2604.15583), Streaming-VR (2501.07824), RAPID (2502.20330, inverse). Left: the mismatch as a pointer that appends the unread passage to an open thought; incremental.](https://arxiv.org/abs/2608.26004)`
Wiersz dla rundy 123:
`* [Draft head as quantisation repair (a head trained on the full-precision model overrides its Q2_K/Q3_K_M verifier at uncertain tokens by mixture or margin; search loop, round 123) - CoSpec lets the drafter override the target at mismatches and beats target-only accuracy, with a trained arbiter; p/q mixture verification is CoS (2502.01662) and DIVERSED (2604.07622), margin rules MARS (2601.15498) and ASD (2608.03447), entropy-adaptive acceptance with an accuracy gain AASD (2505.13204); 2607.26627 finds interpolation does not preserve quality; 2610.23818: lossy rules lengthen thinking; 2607.04244 runs a BF16-trained DFlash on an INT4 target losslessly. Left: only whether the head carries full-precision information the low-bit target lost; must beat the same margin rule without the head and RATIO (2609.39801).](https://arxiv.org/abs/2605.24793)`
Żaden subagent już nie pracuje.

## Wznowienie sesji (09:21 UTC)

`onepass121` zakończony: `op3-7-uni` 110,5 s (wspólny układ, jedno przejście i jedno wstrzyknięcie) wobec 115,3 s dla samej flagi `--kv-unified`: 4%, jeden bieg. Potwierdza, że po fladze nie ma czego usuwać.
`scratch/r126/job.sh` wstawiony jako `logs/hook1.sh` (po `r123a`). Biegnie `base13793` (czekacz na `ALLDONE`, limit 2 h).
Subagenci od ok. 09:22 UTC: `investigator` (niżej) oraz dwaj ideatorzy: `stos` (numery od 127) i `silnik` (od 129).

## Dochodzenie: zbyt surowy werdykt jednego tokenu (`judge127`)

Wiersze anomalii: najlepsze cięcie werdyktu tak/nie stoi przy logarytmie szans -14,8, nie przy 0 (77,4 -> 86,6% na ocenach odpowiedzi; 0,687 -> 0,813 na parach pytań medycznych). Luka 9-13 pkt, więc wolno badać mimo że to anomalia zachowania. Zapisane anomalie czasu są już wyjaśnione; nowe mogą dać `base13793`, `stackfull` i `agent121last`. Hipotezy z liczbami dopiszę przed biegiem.

## Pomiar: wyjście wymuszone schematem (`gram127`)

Nigdy tu niemierzone. Lista 12 faktów z tekstu (ok. 1500 tokenów) jako JSON do 400 tokenów; ramiona: bez schematu, prosty schemat, `maxLength` w polach, wyliczenie do 300 nazw; zachłannie i przy temperaturze 0,6; 12 i 1 slot; bez głowicy i z DFlash2 (7). Silnik b13793, wspólny układ, `-ub 768`. Skrypt `scratch/gram/gram.py`, `logs/hook2.sh`, log `logs/hook2.log`, wiersze `output/explore/loop3/gram127.jsonl`.
Oczekiwanie: gramatyka jest sprawdzana na CPU po wyborze tokenu, a pełny słownik dopiero po odrzuceniu, więc bez głowicy narzut poniżej 1 ms na token i slot (krok z prawa: ok. 55 ms przy 12 slotach); próbkowanie przy 0,6 ok. 0,1-0,3 ms na slot. Z głowicą: więcej tokenów na krok niż w myśleniu (3,9), bo format jest przewidywalny. Anomalia: narzut ponad 10% kroku albo mniej tokenów na krok ze schematem niż bez.

### Dochodzenie judge127: hipotezy przed biegiem

Rachunek na zapisanych wierszach (subagent `investigator`): liczenie tokenów, częstość klas (0,53) i skala nie tłumaczą przesunięcia; środek krzywej logistycznej -12,2 [-13,6; -10,7]; z 75 odpowiedzi między -14,8 a 0 poprawnych jest 58.
- A (słowa polecenia): przesunięte polecenia żądają kompletności („partial are incorrect", „fully satisfy"), więc każda drobna wada daje „nie". Przewiduje: środek przy neutralnym brzmieniu -5 do 0 i trafność przy cięciu 0 co najmniej 0,84; przy łagodnym powyżej -2.
- B (brak rozumowania): neutralne brzmienie nadal -9 lub niżej; werdykt po krótkich krokach -3 do +3.
- C (format): zamiana słów tak/nie daje ok. +12; bez pustego bloku myślenia przesunięcie o +8 lub więcej.
- Kontrola: ramię `g_strict` musi odtworzyć -12 (+-2), inaczej koniec.
Pomiar: `scratch/inv127/why.py run`, 6258 zapytań po jednym tokenie, ok. 5 min GPU, `logs/hook3.sh` (po `hook2`), log `logs/hook3.log`, wiersze `output/explore/loop3/why127.jsonl`. Wynik odesłać temu samemu subagentowi.
Wartość: wobec cięcia 0 +9 do +15 pkt, ale wobec najlepszego stałego ramienia tylko +2,0 (idealne cięcie na pytanie +4). Spodziewany fakt, nie runda.
Uwaga do danych: pole `lo` w `cut80.jsonl` jest obcięte przy -13,8 (stała 1e-6); cięcia brać z `content`.

## Runda 129: czytanie o precyzji zależnej od rangi fragmentu

Soczewka `silnik` (ideator, ok. 09:27 UTC). Mechanizm: jedna pamięć KV f16, dwa zestawy wag. Najlepsze ok. 800 tokenów z wyszukiwarki czyta Q8_0 (idą pierwsze, więc ich KV nie zależy od zgrubnych), ogon ok. 2500 tokenów czyta NVFP4 (arytmetyka 4-bitowa), pytanie i odpowiedź znowu Q8_0. Element własny: ranga fragmentu wybiera precyzję, z jaką jest czytany.
Podstawa: czytanie to w 87% arytmetyka wag i ok. 90% czasu przy krótkich odpowiedziach; fragment z odpowiedzią jest w pierwszych 1000 tokenów w 67% pytań, w 3000 w 87,5%.
Przewidywanie (liczone): -20% czasu serwera, gdy NVFP4 czyta 1,5x szybciej, -27% przy 1,8x; strata F1 najwyżej 1,5. Rywale: NVFP4 czyta wszystko, a Q8_0 pisze; NVFP4 do wszystkiego; najlepsza flaga Q8_0.
Kryterium pierwsze (bez dodatkowego GPU, z `stackfull`): koniec, gdy NVFP4 czyta mniej niż 1,5x szybciej od Q8_0. Kryterium drugie przed testem trafności: „NVFP4 czyta wszystko" musi tracić ponad 2 pkt, bo inaczej element nic nie wnosi. Literatura w toku (od ok. 09:27 UTC).
Drugi pomysł tego ideatora (uwaga głowicy szkicującej wybiera komórki dokumentu dla przejścia sprawdzającego) niewybrany: rdzeń mają Dustin (2606.24957) i SpecPV z wpisu rundy 125, a wobec KV q8_0 zostaje ok. 15%.

## Runda 127: niższe warstwy z półki

Soczewka `stos` (ideator, ok. 09:28 UTC). Mechanizm: zbiór dokumentów jest stały. Poza serwerem każdy fragment przechodzi sam przez warstwy 0-23; zapisujemy jego KV, stan po warstwie 23 i cechy dla głowicy (ok. 130 KB na token). Przy pytaniu silnik wczytuje to, przesuwa klucze i liczy tylko warstwy 24-35 dla wszystkich fragmentów RAZEM. Pytanie idzie pełną głębokością. Element własny: cięcie w głębokości; niższe warstwy z pamięci, wyższe przywracają uwagę między fragmentami i cechy (26, 34) potrzebne głowicy.
Podstawa: czytanie to 54% ściany z głowicą i ok. 90% przy krótkich odpowiedziach. Przewidywanie (z modelu czasu): -27% przy myśleniu, 1,50 -> 0,8 s przy krótkich odpowiedziach, strata F1 poniżej 3 pkt. Rywale: KV sklejone na wszystkich warstwach (L = 36), CacheBlend, 1500 tokenów czytanych zwyczajnie.
Test odrzucający przed kodem magazynu (sama maska, bez zysku czasu): fragmenty nie widzą się nawzajem poniżej warstwy L = 0 / 18 / 24 / 36, 300 krótkich odpowiedzi, ok. 32 min GPU i łatka. Koniec, gdy L = 24 traci ponad 3 pkt F1 do pełnego czytania albo gdy L = 36 mu dorównuje (w szumie). Wczytanie ok. 390 MB na żądanie trzeba zegarować przed jakimkolwiek twierdzeniem o czasie. Literatura w toku (od 09:28 UTC).
Drugi pomysł (fragmenty kończą po warstwie 19, cechy głowicy dopełniane) niewybrany: POP (2602.03295) robi pomijanie głębokich warstw bez uczenia i spada na HotpotQA z 65,5 do 34,7 przy 1,67x; też LazyLLM.
Rachunek ideatora na śladzie `op3-7-uni`: paczki z promptem to ok. 54 z 111 s ściany, z tego 37 s czystego czytania i ok. 12 s podatku mieszanej paczki (runda 61).

Literatura do rundy 129: NARROW (Cocktail 2503.23294: precyzja z podobieństwa fragmentu, ale dla zapisanej KV; MoBiQuant 2602.20191: precyzja wag na token przy czytaniu, z uczonym wyborem). Recenzent powie „reguła Cocktail na osi MoBiQuant", więc element jest przyrostowy. GPU na trafność nie dostaje, dopóki `stackfull` nie pokaże, że NVFP4 czyta co najmniej 1,5x szybciej od Q8_0 (to nic nie kosztuje); wtedy decyzja od nowa, z dodatkowymi rywalami: ta sama reguła z rangą losową i odwróconą oraz W8A8 wszędzie. Runda czeka na ten zegar, wiersza jeszcze nie ma.

Wynik cząstkowy `base13793` (09:33 UTC), prawo kroku na b13793, układ wspólny / osobny: f16 `36,1+0,34k+0,629kC` / `35,8+0,46k+0,632kC`; q8_0 współczynnik 0,530 / 0,460; q4_0 0,475 / 0,370. Oczekiwane 0,611, 0,47 i 0,38: f16 i układ osobny zgodne, a w układzie wspólnym kwantowana KV zyskuje mniej, niż zakładałem (0,53 i 0,48), ale nie jest już wolniejsza od f16. Wiersz w faktach dodany. Trwa zimne czytanie.

Runda 127 zamknięta: ZAJĘTE. Kamera (2606.23581) ma dokładnie „płytkie z pamięci, głębokie przeliczone" bez uczenia; żeby dorównać swojej łatce musi powtórzyć 0,89 warstw na Qwen3-VL-8B, a my chcieliśmy 1/3. DroidSpeak zapisuje stan po warstwie przejścia. 0 min GPU.

### Wynik `base13793` (10:40 UTC, zamknięty, ok. 80 min GPU)

Zimne czytanie, 12 pracowników, dwa biegi: układ wspólny 512 / 768 / 2048 = 1,57 i 1,55 / 1,59 i 1,56 / 2,11 i 2,11 s na pytanie; osobny 1,52 i 1,52 / 1,50 i 1,51 / 1,52 i 1,49. Oczekiwane 0-3% przewagi paczki 768: zgodne (różnica w szumie). Skutek: oba jedyne powtórzone zyski z rund 1-120 (flagi, -12% i -17%) na nowym silniku znikają, bo wydanie ma je domyślnie. Zostaje kara `--kv-unified -ub 2048` (+35%).
Celność MMLU-Pro: bez myślenia +2,0 [-1,5; +5,5] (n 200), z myśleniem do 4096 -3,0 [-11,0; +5,0] (n 100). Przesunięcia nie widać, ale połówka z myśleniem jest za mała, żeby wykluczyć stratę 3 pkt: „nierozstrzygnięte".
Biegnie `r123a` (czekacz na `ALLDONE`, limit 3 h), potem `hook1` (runda 126), `hook2` (`gram127`), `hook3` (`judge127`), `stackfull121`, `agent121last`.

Runda 123 zamknięta (10:48 UTC): ODPADŁA, brak zapasu; ok. 7 min GPU. Wynik częściowy: skrypt oceniający przerwał się (brak pola `completion_probabilities`) po 4 z 24 pytań dla Q2_K i 7 z 24 dla Q3_K_M. Q2_K, margines poniżej 0,5: Q8_0 staje po stronie głowicy w 55%, po stronie modelu Q2_K w 35% ze 116 przypadków; Q3_K_M: głowica przegrywa w każdym przedziale. Kryterium „głowica nie częściej w każdym przedziale" formalnie więc nie zaszło dla Q2_K, ale rachunek, który powinienem był zrobić przed testem, zamyka rundę: nawet idealna naprawa daje wobec Q4_K_M z tą samą głowicą ok. 9% cyklu przy 12 slotach i 15% przy jednym (liczone z rozmiaru wag). Powtórki oceny nie robię.

Runda 126 zamknięta (11:18 UTC): ODPADŁA, ok. 30 min GPU. Zwiadowca 0.6B / 1.7B wskazuje właściwy fragment w 31% [17; 49] / 29% [14; 46] z 35 pytań potrzebujących (próg 60%), a fałszywy alarm podnosi w 58% / 64% z 265 pozostałych (próg 35%). Następne 700 tokenów z wyszukiwarki ma ten fragment w 40%, czyli zwiadowca jest o 9 [-11; +31] i 11 [-9; +31] pkt gorszy od zwykłego doczytania. Większy zwiadowca nie pomaga.

# Status po 127 zamkniętych rundach (2026-12-29 11:19 UTC; KONIEC SESJI na prośbę drugiej sesji właściciela, nie z powodu limitu czasu)

Powód końca: właściciel zamyka otwarte poszukiwanie; następna sesja pracuje tylko nad „sweet spot" (`ideas/sweetspot.md`, nowy `CLAUDE.md`). Warunki `METHOD CONFIRMED` i `STOP: time limit` NIE zaszły.

Rundy 121-127 zamknięte: 5 zajętych, 2 odpadły, 37 min GPU w rundach. Numer 128 nieużyty. Runda 129 OTWARTA. Razem 127 zamkniętych rund: 75 zajętych, 52 odpadły, 1558 min GPU.

| soczewka | wybrane | TAKEN | NARROW | FREE | testowane na GPU | przeszły | GPU min |
|---|---|---|---|---|---|---|---|
| stos | 3 (123, 126, 127) | 1 | 2 | 0 | 2 | 0 | 37 |
| problem | 2 (124, 125) | 1 | 1 | 0 | 0 | 0 | 0 |
| odwrócenie | 1 (122) | 1 | 0 | 0 | 0 | 0 | 0 |
| przyczyna | 1 (121) | 1 | 0 | 0 | 0 | 0 | 0 |
| silnik | 1 (129, otwarta) | 0 | 1 | 0 | 0 | 0 | 0 |

Kontynuacje (`wynik`): żadna w tej sesji.

Dochodzenia: 4 rozpoczęte, 3 zakończone i wyjaśnione.
1. Schodki w czasie czytania: tryb stream-k w mnożeniu wag; 17-19% czytania przy paczce 512; naprawione w b13793.
2. Dziury przy 17 kolumnach: podwójny odczyt KV przy ponad 16 kolumnach na slot (model, bez dowodu przełącznikiem); omija się szkicem do 15 tokenów.
3. Głowica szkicująca pod obciążeniem: osobny przebieg głowicy na slot bez `--kv-unified`, ok. 86 z 227 ms cyklu; usuwa go zwykła flaga.
4. Zbyt surowy werdykt jednego tokenu (`judge127`): NIEDOKOŃCZONE. Hipotezy z liczbami zapisane wyżej, pomiar nigdy nie ruszył.

Pomiary: `tile121`, `stack121a`, `onepass121`, `base13793` (prawo kroku, zimne czytanie i celność na nowym silniku). Anomalie z nich: głowica pod obciążeniem (wyjaśniona). Nie wykonane: `gram127`, `agent121last`.

Cztery sygnały:
1. Przyczyny warte rundy: jedna (głowica raz na slot), ale zajęta i usuwana flagą. Żadnej wolnej.
2. Werdykty FREE: 0 (w tej sesji 8 sprawdzeń: 4 TAKEN, 4 NARROW).
3. Testy z przedziałem wyraźnie powyżej zera: żaden.
4. Najlepszy trop bez zmian: runda 20 (+0,7 [-0,2; +1,7]).
Wszystkie cztery puste, więc zmiana kierunku jest zgodna z danymi. Przeglądu `retro` nie uruchomiono (prośba: żadnych nowych subagentów); warunek trzech zamkniętych dochodzeń jest spełniony, więc należy się na końcu następnej sesji.

## Przekazanie (11:19 UTC)

**Co biegnie.** Sesja tmux `queue1`, skrypt `logs/agent121real.sh`. Zostało tylko `logs/stackfull121.sh` (start 11:18 UTC, 12 ramion, szacuję 30-40 min; log `logs/stackfull121.log`, koniec: `ALLDONE`; wiersze `output/explore/loop3/stack121.jsonl`, etykiety `f-*`). Potem kolejka zgłosi brak pliku `agent121last.sh` (odłożony celowo) i skończy się `QUEUEDONE` w `logs/agent121real.log`. Żaden czekacz tej sesji nie przeżyje: ustawić nowy na `ALLDONE`. Silnik w tym czasie: `stock-b13793`, `embed` zatrzymany; po kolejce `make up SERVICES="llm embed" ...`.
Co rozstrzyga `stackfull121` (48 pytań, myślenie na ok. 3300 tokenach, 12 pracowników, b13793):
* linię stałych ramion z głowicą: `f-q8`, `f-q4`, `f-nv`, każde samo i z DFlash2, z KV q8_0 i bez. Oczekiwanie: 198 -> 115 s dla samej głowicy (Q8_0), ok. 87 s, gdyby głowica, Q4_K_M i KV q8_0 się mnożyły. Mniej = zderzenie = wiersz anomalii;
* rundę 129: koniec, gdy NVFP4 czyta mniej niż 1,5x szybciej od Q8_0 (`read_ms_tok` i czas na pytanie, `f-nv` wobec `f-q8`);
* `f-q8-head-b9216` wobec `f-q8-head`: czy większa paczka zdejmuje podatek mieszania (przewidywane -6%).
Uwaga: to zegar bez pomiaru F1; myśli są cięte na 512 tokenach.

**Odłożone, nie skasowane** (`scratch/parked/`): `hook2.sh` = `gram127` (wyjście wymuszone schematem), `hook3.sh` = `judge127` (`scratch/inv127/why.py run`, ok. 5 min), `agent121last.sh` = ruch agentowy na b13793.

**Runda otwarta: 129** (`silnik`, precyzja czytania według rangi fragmentu). NARROW: reguła Cocktail (2503.23294) na osi MoBiQuant (2602.20191), przyrostowa; wpis w `occupiedideas.md` jest, wiersza w `rounds.csv` nie ma. Brakuje zegara NVFP4 (wyżej). Gdy przejdzie 1,5x: drugi warunek, zanim powstanie łatka, to że „NVFP4 czyta wszystko, Q8_0 pisze" traci ponad 2 pkt F1 na 3000 tokenów, bo inaczej ranga nic nie wnosi. Rywale: ranga losowa i odwrócona, ogon wyrzucony przy równym czasie, W8A8. Przewidywanie: -20% czasu przy 1,5x, -27% przy 1,8x, strata F1 do 1,5. Wymaga kolejności „najlepsze fragmenty pierwsze", której wpływ na F1 nie jest zmierzony.

**Silnik.** `engine/src` czysty, nadal na b12444 (`make engine-src` przenosi na wydanie); klon b13793: `scratch/port/src`. Łatki: `trace.patch` (zegary na b13793, NIEZBUDOWANA i nieskompilowana), `trace-b12444.patch`, `onepass.patch`, `lean.patch` i `leftover.patch` (wszystkie trzy na b12444, rundy zamknięte, nie przenosić; `leftover` nigdy nie budowana).

**Fakty przeniesione dziś do `ideas/leads-and-facts.md`:** prawo kroku na b13793, zimne czytanie na b13793, celność b13793 wobec b12444, głowice szkicujące w stałej linii, 35 pytań potrzebujących ponad 1000 tokenów, trzy wyjaśnione anomalie.

### Co z tej sesji dotyczy sweet spotu (ok. 3000 tokenów wybranego kontekstu)

Wybór kontekstu i budżety:
* F1 z myśleniem przy 1000 / 2000 / 3000 tokenów: 0,530 / 0,593 / 0,659 (300 pytań siatki, b12444). Zapas 13 pkt niesie mała grupa: 45 pytań daje ok. 10 pkt; przy ostrzejszym liczeniu 35 pytań idzie z F1 0,05 na 0,94. To podział według wyniku, a nie wyzwalacz.
* W tych 35 pytaniach brakujący fragment leży między 1000. a 3000. tokenem w 91% przypadków, a w następnych 700 tokenach z wyszukiwarki tylko w 40%. Szczebel „doczytaj 700" traci więc ponad połowę.
* Wszystko to na pytaniach strojeniowych; na świeżych nie sprawdzone.

Małe modele jako czytelnicy:
* Zwiadowca 0.6B / 1.7B z całymi 3000 tokenów (runda 126): 31% / 29% trafień, 58% / 64% fałszywych alarmów, gorszy od zwykłego doczytania. Większy nie jest lepszy.

Stosy na długich dokumentach:
* Głowica DFlash2 (7 tokenów) na 3300 tokenach: 1 slot 38,1 -> 12,6 ms na token (3,0x); 12 slotów 198 -> 115 s na 48 pytań z `--kv-unified -b 2304 -ub 768` (1,72x; bez tej flagi tylko 1,25x). Jeden bieg na ramię, b12444. To nowe stałe ramię dla myślenia na wybranym kontekście.
* W tym ramieniu czytanie promptów to ok. 54% ściany (w tym wg rachunku na śladzie ok. 37 s czystego czytania ze 111 s i ok. 12 s podatku mieszanej paczki). Skrócenie kontekstu działa więc teraz głównie przez czytanie, nie przez ponowne odczyty KV: argument „każdy token czyta prompt od nowa" słabnie z głowicą, bo jeden odczyt obsługuje ok. 3,9 tokena. Przewagi 3000 tokenów nad pełnym dokumentem z głowicą NIKT nie zegarował; to pierwszy pomiar, którego brakuje.
* Zajęte w literaturze: sklejone KV z doklejonym mostkiem (124), niższe warstwy z półki (127), wyrzucanie KV zgadniętych tokenów (125, granica poniżej 20%).

Podstawa na b13793:
* Prawo kroku, układ wspólny: f16 36,1+0,34k+0,629kC; q8_0 0,530; q4_0 0,475. Osobny: 0,632 / 0,460 / 0,370. Dla 12 slotów x 14 tys.: 147 / 120 / 104 ms w układzie osobnym. Celność z kwantowaną KV nie zmierzona.
* Zimne czytanie ok. 3317 tokenów + 62 pisane, 12 pracowników: 1,49-1,59 s na pytanie w każdym układzie poza `--kv-unified -ub 2048` (2,11). Na b12444 było 1,8. Zyski z flag (-12%, -17%) zniknęły, bo wydanie ma je w sobie.
* Skutek: wszystkie stare zegary sweet spotu (2,5x, 1,72 s dla krótkich odpowiedzi) są z b12444 i z `--kv-unified` przy paczce 512. Pełny dokument był tam karany podatkiem mieszanej paczki (szacunek 17-27% jego czasu), więc uczciwe 2,5x na b13793 z najlepszą flagą może być mniejsze (szacunek z faktów: ok. 1,85x). Trzeba powtórzyć.
* Celność MMLU-Pro b13793 wobec b12444: bez myślenia +2,0 [-1,5; +5,5]; z myśleniem do 4096 -3,0 [-11,0; +5,0], czyli nierozstrzygnięte. Na LongBench nie sprawdzona.

Uwaga: `ideas/sweetspot.md` pisała w tym samym czasie druga sesja; powyższych liczb z nim nie porównywałem.

# Poszukiwanie wokół sweet spotu (sesja od 2026-12-29 11:21 UTC, limit 21:21 UTC)

Start sesji: krok 0 wykonany, `stackfull121` biegnie nadal w tmux `queue1`. Ruszyły trzy ideatory (wild, signal, stack). W tmux `getwiki` pobiera się zrzut Wikipedii 20231101.en i 2WikiMultihopQA dev (`logs/getwiki.sh`, koniec `WIKIDONE`), potrzebne do nowych zestawów pytań. Pobieranie idzie obok zegara `stackfull121` (sieć i dysk, bez GPU); ramiona `f-q8` i `f-q8-head` mogą mieć z tego drobny szum.

Nowe zestawy pytań: `cmd/tools/buildsets` składa dokumenty tak jak LongBench: pełne artykuły Wikipedii tytułów złotych i mylących (HotpotQA, 2Wiki, MuSiQue dev), losowa kolejność, do 12 000 słów. Pytania z LongBench i LongBench-E są wyłączone. Wynik: `datasets/sweetspot/sealed.jsonl` (250 na zadanie) i `a1`, `a2`, ... (po 100 na zadanie). Do tego 584 nowe pytania LongBench-E (290 HotpotQA, 294 2Wiki), których stary silnik nigdy nie widział (`lbe`).

## Pomiar: mapa reguły na b13793 (wieloetapowe pytania, siatka)
Cel: zegar reguły i linii stałych ramion na silniku odniesienia, bez głowicy i z głowicą DFlash2. Skrypt `logs/map1.sh` (tmux `map1`), wspólny kod `scratch/ss/lib.py`, wiersze `output/explore/ss/map1.jsonl`. 96 pytań siatki (32 na zadanie), 12 pracowników, `--kv-unified -b 2304 -ub 768`, Q8_0.
Oczekiwanie (z prawa kroku na b13793 i zimnego czytania ok. 1,5 s na 3300 tokenów):
* myślenie na pełnym dokumencie ok. 14 s na pytanie, na 3000 tokenów ok. 5,8 s, czyli reguła daje ok. 2,3-2,4x (na b12444 było 2,45-2,6x; szacunek bez podatku mieszania 1,85x);
* z głowicą (ok. 3,5 tokena na krok przy temperaturze 0,6) ok. 10,5 s i 3,7 s, czyli reguła daje ok. 2,8x: czytanie waży więcej, a głowica go nie skraca;
* 1000 tokenów z głowicą ok. 2,6 s, czyli 30% mniej niż 3000: tyle najwyżej może oszczędzić metoda schodząca poniżej reguły;
* krótkie kroki: 3000 / 2000 / 1000 tokenów ok. 1,5 / 1,05 / 0,6 s; na pełnym dokumencie ok. 6 s.

## Pomiar: mapa innych prac z długim kontekstem (celność, b13793 z głowicą)
Skrypt `logs/map2.sh` (rusza po `MAP1DONE`), wiersze `output/explore/ss/map2.jsonl`. Zbiory: LoCoMo (rozmowa na 12-24 tys. tokenów, pytania o fakt, czas i kilka sesji naraz), CUAD (umowy 9-29 tys. tokenów, przepisanie właściwych klauzul), `long30/a1` (pytania wieloetapowe na dokumentach po ok. 26 tys. słów, dopełnionych artykułami podobnych pytań), NarrativeQA. Ramiona: krótkie kroki i myślenie na 3000 tokenów, myślenie na całości, dla dwóch pierwszych także krótkie kroki na całości. To NIE jest zegar (dokumenty w pamięci prefiksu).
Szukam miejsca, gdzie reguła traci co najmniej 8 pkt do całego dokumentu albo myślenie bije krótkie kroki o 8 pkt.
Oczekiwanie: LoCoMo -5 (odpowiedzi rozsiane po sesjach, za mało kontekstu wokół zdania), CUAD -5 do -10 (klauzule rozsiane), long30 -5 do 0 (gorszy wybór w dłuższym dokumencie, ale i model gubi się w całości), NarrativeQA -3 (tak było na b12444).

Zmiana kolejki (11:35 UTC): `map1` i `map2` zastąpione przez `logs/q1.sh` (zestawy pytań, osadzenia, mapa z głowicą, testy rund 130-133; koniec `S130DONE`), `logs/q2.sh` (inne prace; `MAP2DONE`) i `logs/q3.sh` (mapa bez głowicy; `MAP1DONE`, czeka). Sesje tmux `q1`, `q2`, `q3`, logi `logs/q1.log`, `logs/q2.log`. Zegary mają teraz też `--no-cache-idle-slots`.

Partia pomysłów 1 (ideatorzy signal i wild; stack jeszcze pracuje). Wspólny test: `scratch/ss/s130.py`, wiersze `output/explore/ss/s130.jsonl`, 300 pytań odbiorczych `a1` (nowe, 100 na zadanie), b13793 z głowicą DFlash2, 12 pracowników, Q8_0. Sekundy = ściana ramienia / pytania; zasady złożone z dwóch ramion mają czas z sumy zegarów (modelowany), żywy bieg dopiero po zaliczeniu.
Ramiona: krótkie kroki na 3000 / 2000 tokenów, `fade-2000`, `tele-2000`, `hop-1000-1000`, `hopq-1000-1000`; myślenie na 3000, 2000, połowie dokumentu i `hopt-1000-1000`.

## Runda 130: Niepotwierdzona odpowiedź kupuje myślenie
Soczewka: signal. Mechanizm: krótkie kroki na 3000 tokenów dla każdego; gdy napis odpowiedzi NIE występuje w przeczytanym tekście (tak/nie zwolnione) albo model pisze „brak informacji", pytanie dostaje myślenie na połowie dokumentu. Podstawa: na 600 pytaniach strojeniowych sygnał pada w 17%, tam F1 krótkich kroków 0,18 wobec 0,68; myślenie na połowie daje tam +13,1 / +22,2, gdzie indziej +2,0 / -1,5. Oś: czas przy równym F1 wobec reguły. Ściany 3 i 7: sygnał wskazuje, gdzie myślenie pomaga, a nie tylko gdzie trudno. Rywale: ten sam potok z wyzwalaczem „odpowiedź dłuższa niż 4 słowa" i losowym przy tym samym odsetku; mieszanka stałych ramion o równym koszcie.
Przewidywanie: F1 równe myśleniu na 3000 (+0,2 [-2,2; +2,7]) przy ok. 0,5x czasu; +2,1 pkt nad mieszanką.
Zalicza: przedział wobec myślenia na 3000 w całości powyżej -3 pkt, czas najwyżej 0,7x, i nad linią krótkie kroki - myślenie dolny koniec przedziału powyżej 0. Zabija: punkt nad linią poniżej +1 albo losowy / długościowy wyzwalacz w odległości poniżej 1 pkt.

## Runda 131: Amnestia (porzuć długą myśl)
Soczewka: wild. Mechanizm: myślenie na 3000 tokenów; myśl otwarta przy 700 tokenach jest wyrzucana, a na tym samym zapamiętanym prompcie model pisze krótkie kroki (ok. 55 tokenów). Wariant z soczewki signal: porzucić tylko wtedy, gdy krótka odpowiedź jest potwierdzona napisem w tekście. Podstawa: 600 pytań, +0,4 [-1,4; +2,0] wobec pełnego myślenia przy 455 zamiast 751 tokenów. Rywale: krótkie kroki dla wszystkich, zamknięcie myśli siłą przy 700 tokenach, mieszanka o równym koszcie.
Przewidywanie: 20-25% mniej czasu serwera (z głowicą mniej, bo pisanie to połowa ściany) przy F1 w granicach 3 pkt.
Zalicza: przedział wobec myślenia powyżej -3 pkt, co najmniej 15% czasu mniej, nad linią krótkie kroki - myślenie dolny koniec powyżej 0 (na odtworzeniu z zapisanych myśli). Zabija: punkt nad linią poniżej +1.

## Runda 132: Blaknący druk
Soczewka: wild. Mechanizm: fragmenty tracą słowa z rangą: pierwsze 40% budżetu cały tekst, następne 40% bez słów funkcyjnych, ostatnie 20% same nazwy, daty i liczby; bez modelu. Podstawa: napis odpowiedzi obecny w 88,1% przy 2000 tokenach wobec 83,3% dla całych fragmentów i 89,2% przy 3000. Oś: czas krótkich kroków (czytanie to ok. 90%). Ściany 2 i 5: rywalem jest usunięcie słów funkcyjnych wszędzie (`tele`), znane z kompresji promptu.
Zalicza: `fade-2000` powyżej -3 pkt wobec `terse-3000` (cały przedział) i co najmniej +3 pkt nad `terse-2000`; element własny wymaga jeszcze przewagi nad `tele-2000`. Zabija: `fade-2000` nie lepszy od `terse-2000`.

## Runda 133: Druga porcja dla każdego
Soczewka: result (dźwignia z briefu po rundzie 8). Mechanizm: 1000 tokenów, krótkie kroki, ich tekst jako zapytanie o następne 1000, dopisane do tego samego prefiksu, potem odpowiedź krótkimi krokami (`hop`) albo myślenie (`hopt`). Bez decyzji modelu, czy doczytać (na niej padła runda 8). Kontrola: drugą porcję wybiera samo pytanie (`hopq`). Rywal: 2000 i 3000 tokenów naraz.
Przewidywanie: F1 3000 tokenów przy 2000 przeczytanych; dla myślenia ok. 15-20% mniej czasu niż reguła.
Zalicza: `hop` / `hopt` powyżej -3 pkt wobec ramienia 3000 (cały przedział) i co najmniej 10% szybciej, a `hop` nad `hopq` o co najmniej 2 pkt. Zabija: `hop` nie lepszy od `terse-2000`.

Ideator stack (11:32 UTC) oddał trzy pomysły; pierwszy to ta sama amnestia co runda 131 (dwie soczewki niezależnie), drugi idzie jako runda 134, trzeci (cały stos: 134 + amnestia) czeka na wyniki obu. Uwaga zegarowa: jego skrypty na CPU biegły przez chwilę obok ramion `f-q8-head` - `f-q4-head`; ramię `f-q8-head-b` powtarza najważniejsze.

## Runda 134: Kroki wybierają obrzeże
Soczewka: stack. Mechanizm: 1000 tokenów całych fragmentów, krótkie kroki bez myślenia, a ich tekst jest zapytaniem BM25 o ok. 700 tokenów POJEDYNCZYCH zdań z tytułem artykułu; dopisane do tego samego prefiksu dla KAŻDEGO pytania, potem krótkie kroki (`hops`) albo myślenie (`hopst`). Podstawa (siatka / świeże, napis odpowiedzi w tekście): 1000 tokenów 0,706 / 0,674; +700 zdaniami według kroków 0,896 / 0,885; według pytania 0,825 / 0,793; 3000 tokenów całych 0,903 / 0,874. Ściany: 3 (nic nie jest decydowane, porcję dostaje każdy), 8 (zapytaniem jest tekst napisany po czytaniu), 2 (kontrole niżej). Rywale: te same 700 tokenów całymi fragmentami według kroków (`hopb`, styl ITER-RETGEN) i zdania według pytania (`hopsq`); 2000 i 3000 naraz.
Przewidywanie: F1 krótkich kroków na 3000 tokenach (w granicach 3 pkt) przy 25% mniej czasu; dla myślenia ok. 20% mniej niż reguła.
Zalicza: `hops` (albo `hopst`) wobec ramienia 3000 cały przedział powyżej -3 pkt i co najmniej 10% szybciej, `hops` nad `hopsq` i nad `hopb` co najmniej 2 pkt. Zabija: `hops` nie lepszy od `terse-2000`.

## Wynik `stackfull121` (11:45 UTC) i koniec rundy 129
Tabela w `ideas/leads-and-facts.md` (sekcja szybkości). Głowica 1,55x; NVFP4 1,19x, z głowicą 1,23x; Q4_K_M pod głowicą już tylko 1,04x; KV q8_0 pod głowicą KOSZTUJE 19-24% (nowy wiersz anomalii). Najszybszy stos: NVFP4 + głowica, 91,7 s wobec 175,5 s.
Runda 129 (czytanie według rangi): NVFP4 czyta 1,33-1,40x szybciej na token niż Q8_0, a kryterium zapisane wcześniej to 1,5x. Koniec, przyczyna: za mały zysk (`small`).
Zestawy pytań zbudowane: `sealed` 750 (250 na zadanie), `a1` 300, `a2` 262 (MuSiQue 62), dalej tylko HotpotQA i 2Wiki; `long30/a1` 300, `a2` 272. Odrzucone pytania: brak artykułu w zrzucie (20-50%), za długie złote artykuły, brak odpowiedzi w złotych artykułach.

## KOREKTA: testy poszły na starym silniku (wykryte 13:01 UTC)
Kolejka `logs/q1.sh` (od 11:57 UTC) pracowała na obrazie `latest` = b12444, a nie na b13793. Przyczyna: serwer tmux trzyma w środowisku `LLAMA=b12444` z czasu, gdy Makefile miał taką wartość domyślną, a `LLAMA ?=` słucha środowiska. `stackfull121` podawał `LLAMA=b13793` w wywołaniu, więc jego wyniki są ważne (potwierdza to KV q8_0: 175,9 s wobec 175,5; na b12444 byłaby dużo wolniejsza).
Unieważnione jako pomiar na odniesieniu: mapa z głowicą (4 ramiona) i sześć ramion testu rund 130-134. Wiersze zostają jako `output/explore/ss/{map1,s130}-b12444.jsonl`, log `logs/q1-b12444.log`. Liczby z b12444 (z głowicą, 12 pracowników):
* mapa, 96 pytań siatki, F1 / s na pytanie: myślenie na całości 0,680 / 13,06; 3000 0,665 / 3,13; 2000 0,599 / 2,91; 1000 0,528 / 2,27;
* `a1`, 300 pytań: krótkie kroki 3000 0,628 / 1,31; 2000 0,604 / 0,90; `fade-2000` 0,617 / 0,90; `tele-2000` 0,597 / 0,92; `hops-1000-700` 0,633 / 0,95; `hopsq-1000-700` 0,605 / 0,95.
Widziałem te liczby, zanim ruszyło powtórzenie. Kryteria rund 130-134 zostają bez zmian, a decyduje WYŁĄCZNIE bieg na b13793 (te same pytania `a1`, żadne ramię nie jest zmieniane ani dodane). Biegów nie łączę, choć b12444 jest niezależnym powtórzeniem: podam go obok.
Zabezpieczenie: `scratch/ss/lib.py` sprawdza obraz przed każdym ramieniem i zapisuje go w każdym wierszu (`image`); skrypty kolejki podają `ENGINE=stock LLAMA=b13793` w wywołaniu.

Biegnie (13:05 UTC): tmux `q5`, `logs/q5.sh`, log `logs/q5.log`, zamiast q1-q4. Kolejno: test rund 130-134 (`THINKDONE` po ramionach myślenia, `S130DONE` po całości), mapa z głowicą i pełny dokument na 96 pytaniach `a1` jako sprawdzenie nowych zestawów (`MAPHDONE`), inne prace (`MAP2DONE`), mapa bez głowicy (`MAP1DONE`), NVFP4 z głowicą na `a1` (`NVDONE`). Szacunek: ok. 6 h; kolejność z tyłu może się zmienić, gdy test wymaga GPU.

Partia pomysłów 2 (13:06 UTC): ideatorzy `wild`, `inversion`, `engine` w tle. `break` czeka na mapę innych prac (`MAP2DONE`).

Ideator wild (partia 2) oddał trzy pomysły; wszystkie idą dalej. Test: `scratch/ss/live.py`, zestaw `a2` (262 pytania, nieużyty), wiersze w `output/explore/ss/s130.jsonl`, b13793 z głowicą, 12 pracowników.

## Runda 135: Rzut oka na każdy artykuł
Soczewka: wild. Mechanizm: bez modelu osadzeń; połowa budżetu idzie równo na początki WSZYSTKICH artykułów (pytanie pominięte), druga połowa to najlepsze pozostałe fragmenty według BM25 z tytułem. Oś: czas krótkich kroków (mniej czytania i brak 0,42 s osadzania zimnego dokumentu). Moje sprawdzenie obecności napisu odpowiedzi (siatka / świeże, `scratch/ss/skim.py`): `skim` 2000 tokenów 0,881 / 0,870, bge-m3 na 3000 0,896 / 0,877, na 2000 0,833 / 0,828 (różnica skim 2000 - bge 3000: -1,5 [-6,3; +3,3] i -0,8 [-5,7; +4,2]).
OSTRZEŻENIE znalezione przed testem: same początki artykułów, bez pytania i bez BM25 (`lead`), mają 0,888 / 0,881 przy 2000 tokenów; mediana pierwszego wystąpienia odpowiedzi to 115. / 111. znak artykułu. To cecha pytań z Wikipedii. `lead` jest więc głównym rywalem i wchodzi do stałej linii (także na `a1`).
Ściana 8 (drugi skok niepodobny do pytania): artykuł-most jest w prompcie niezależnie od pytania. Ściana 2: rywale `lead-2000`, `terse-2000`, `terse-3000`.
Przewidywanie: F1 `terse-3000` w granicach 2 pkt przy 30% mniej czasu (z osadzaniem ok. 45%), ale `lead-2000` zremisuje.
Zalicza: `skim-2000` powyżej -3 pkt wobec `terse-3000` (cały przedział), co najmniej 10% szybciej, i nad `lead-2000` co najmniej +2 pkt z przedziałem powyżej zera. Zabija: remis z `lead-2000`.

## Runda 136: Dowody zasadzone w myśli
Soczewka: wild. Mechanizm: użytkownik zadaje samo pytanie, a wybrane 3000 tokenów wchodzi do otwartej myśli jako własna lektura modelu („przejrzałem dokument, ważne jest to: ..."). Podstawa: ok. połowa znaków myśli to przegląd fragmentów (wyrażenie regularne, 600 myśli). Oś: tokeny i czas myślenia. Rywal: pytanie przed fragmentami (`qfirst`).
Przewidywanie: 35% mniej tokenów, 15-20% mniej czasu niż reguła przy równym F1.
Zalicza: przedział F1 wobec `think-3000` powyżej -3 pkt, co najmniej 15% mniej czasu niż `think-3000` i 10% mniej niż `qfirst`. Zabija: mniej niż 20% tokenów oszczędności wobec `qfirst` albo punkt F1 poniżej -3.

## Runda 137: Formularz skoków przed fragmentami
Soczewka: wild. Mechanizm: z samego pytania model pisze 2-3 podpytania z pustymi miejscami (bez zgadywania nazw), a pytanie i formularz stoją PRZED fragmentami i są powtórzone po nich; fragmenty są czytane ze świadomością skoków. Podstawa: gdy odpowiedź jest w tekście, krótkie kroki mają F1 tylko 0,67-0,68. Oś: celność krótkich kroków na 3000 tokenów. Rywal: samo pytanie przed i po (`qboth`).
Przewidywanie: +3 F1 nad `terse-3000` za ok. 0,15 s.
Zalicza: `form-3000` nad `terse-3000` co najmniej +3 z przedziałem powyżej zera i nad `qboth-3000` co najmniej +2. Zabija: poniżej +2 nad `qboth-3000`.

Kolejka od 13:16 UTC: tmux `q6`, `logs/q6.sh`, log `logs/q6.log` (zastąpił `q5`; biegnące ramiona krótkich kroków dokańcza ten sam proces, log `logs/q5.log`). Dodane: `lead-1000/2000/3000` i `leadt-2000` na `a1` (pełna linia dla rund 130-134), rundy 135-137 na `a2` (koniec `B135DONE`), potem mapy jak wcześniej.

Ideator engine (partia 2) oddał trzy pomysły. Nie wybrane: „półpiętro" (warstwy 1-9 czytają 6000 tokenów z BM25 i ich uwaga wybiera 2000): jego zysk to brak osadzeń, a `lead-2000` daje to samo bez modelu (obecność 0,888 / 0,881 wobec progu 0,86); wybór zatrzymujący się, gdy zbiór stoi: 9% i remis ze stałym „górna połowa BM25". W zapasie: słowa funkcyjne wychodzą z modelu po warstwie 9 (test maską, gdyby `fade`/`tele` pokazały, że ich usunięcie z tekstu szkodzi).

## Pomiar: dwie flagi, których brakowało w zegarach
1. `--cache-ram 0`: przy starcie zapytania serwer kopiuje poprzedni stan slotu do pamięci hosta w pętli głównej, więc czekają wszystkie sloty (30-33 us na token poprzedniego zapytania, odczyt ideatora). Oczekiwanie: krótkie kroki na 3000 tokenów -9% (1,28 -> ok. 1,17 s), myślenie -5%. Ramiona `a1:terse-3000:head0`, `a1:think-3000:head0`.
2. Serwer osadzeń ma `-np 4`, więc jedna paczka mieści najwyżej 4 fragmenty. Z `-np 32` spodziewam się 0,42 -> ok. 0,15 s na dokument przy tych samych wektorach (cosinus powyżej 0,999). Skrypt `logs/emb.sh`, `scratch/ss/embclock.py`, 96 dokumentów siatki.
Rundy 135-137 i mapy idą już z `--cache-ram 0` (etykieta `head0`), żeby liczyć czas wobec najlepszych flag. Kolejka: tmux `q7`, `logs/q7.sh`, `logs/q7.log` (zastąpił `q6`).

Ideator inversion (partia 2) oddał trzy pomysły. Wybrane: karta z powiązaniami (138). Z niej i z rundy 134 wychodzi stos 139. Odłożone: „kupuj dowody, nie precyzję" (lekkie wagi NVFP4 na karcie; po zmierzeniu NVFP4 na `a1`), „dokument czyta pytania" (wiele pytań o jedną rozmowę; czeka na mapę LoCoMo: potrzebne 8 pkt między całością a 3000 tokenów).
Moje sprawdzenie obecności napisu odpowiedzi (`scratch/ss/t4.py`, siatka / świeże): reguła bge-m3 2970 tokenów 0,896 / 0,877; karta z powiązaniami 1140 tokenów 0,859 / 0,820; równe początki 1140 tokenów 0,818 / 0,801; 1590 tokenów 0,892 / 0,854 i 0,874 / 0,843; początki 900 + 700 tokenów wybranych przez KROKI 0,922 / 0,897 (z powiązaniami 0,929 / 0,889), przez pytanie 0,840 / 0,828; sam BM25 na 3000 0,829 / 0,805. Kroki pochodzą tu ze starych biegów na 1000 tokenów z bge-m3, więc to przybliżenie.

## Runda 138: Karta z powiązaniami tytułów
Soczewka: inversion. Mechanizm: bez modelu osadzeń; każdy artykuł daje tytuł i początek, a artykuły powiązane (tytuł w pytaniu, tytuły przez nie wymienione i te, które je wymieniają) dostają 3x dłuższy początek; razem 1150 tokenów, krótkie kroki. Oś: czas. Ściana 8: powiązanie to tytuł, a nie podobieństwo. Rywale: równe początki (`flat-1150`), BM25 na 3000 (`bm-3000`).
Przewidywanie: F1 reguły w granicach 3 pkt przy ok. 0,55 s zamiast 1,28 s (plus osadzanie).
Zalicza: `card-1150` wobec `terse-3000` cały przedział powyżej -3 pkt i co najmniej +2 pkt nad `flat-1150`. Zabija: remis z `flat-1150` (poniżej +1).

## Runda 139: Przejrzyj, zrób kroki, doczytaj
Soczewka: stack (135/138 + 134). Mechanizm: (1) 900 tokenów początków WSZYSTKICH artykułów, bez oglądania się na pytanie; (2) krótkie kroki bez myślenia; (3) ich tekst jest zapytaniem BM25 o 700 dalszych tokenów, dopisanych do tego samego prefiksu dla każdego pytania; (4) krótkie kroki jeszcze raz. Bez modelu osadzeń. Oś: czas (ok. połowy czytania, brak 0,42 s osadzania) przy F1 reguły, być może wyższym. Ściana 8: zapytanie powstaje po czytaniu; ściana 3: nic nie jest decydowane; ściana 4: druga odpowiedź to tylko ok. 50 tokenów na prefiksie z pamięci. Rywale: ta sama objętość bez kroków (`flat-1600`, `skim-1600`, gdzie drugą część wybiera pytanie), `terse-2000`, `lead-2000`, `hops-1000-700` (pierwsza porcja z bge-m3).
Przewidywanie: F1 +1 wobec `terse-3000` przy ok. 0,85 s zamiast 1,28 s.
Zalicza: `flats-900-700` (albo `cards-900-700`) wobec `terse-3000` cały przedział powyżej -3 pkt, co najmniej 15% szybciej, i nad lepszym z `flat-1600` / `skim-1600` co najmniej +2 pkt. Zabija: punkt nad nimi poniżej +1 (kroki nic nie wnoszą).

(13:20 UTC) Druga sesja właściciela naprawiła przyczynę w Makefile: `ENGINE` i `LLAMA` liczą się tylko z wiersza poleceń. Kolejka bez zmian; kontrola obrazu w `scratch/ss/lib.py` zostaje. Zmian w Makefile i CLAUDE.md nie dodaję do commitów tej sesji.

## Wynik testu rund 130-134 na `a1` (b13793 z głowicą, 300 pytań, 14:47 UTC)
F1 / sekundy na pytanie: krótkie kroki 3000 0,627 / 1,28; 2000 0,611 / 0,89; początki artykułów `lead` 1000 0,591 / 0,48, 2000 0,605 / 0,87, 3000 0,644 / 1,27; `fade` 0,616 / 0,88; `tele` 0,596 / 0,90; `hop` 0,640 / 1,05; `hopq` 0,601 / 1,06; `hops` 0,640 / 0,94; `hopsq` 0,608 / 0,94; `hopb` 0,627 / 0,94; myślenie 3000 0,664 / 3,18; myślenie na połowie 0,684 / 5,73.
* Runda 130 odpada: nad linią -0,1 [-2,7; +2,6] (miało być co najmniej +1). Sygnał działa (0,331 -> 0,506 tam, gdzie pada), ale naprawa kosztuje 9 s na oznaczone pytanie.
* Runda 131 odpada: -1,7 [-3,9; +0,3] wobec myślenia, nad linią +0,4 [-1,1; +1,9].
* Runda 132 odpada: +0,5 [-2,6; +3,7] nad `terse-2000`, a miało być +3.
* Runda 134 odpada na własnym elemencie: zdania nad całymi fragmentami +1,2 [-1,8; +4,3], a miało być +2. Zysk daje zapytanie napisane po czytaniu, czyli rzecz znana.
* Runda 133 PRZECHODZI w wersji z krótkimi krokami: `hop` wobec `terse-3000` +1,3 [-2,1; +4,6] przy 0,82x czasu, nad `hopq` +3,9 [+0,7; +7,3]. Zastrzeżenie: nad pełną linią (z `lead`) tylko +1,2 [-2,6; +4,9], więc to nie jest jeszcze zysk nad linią. Wersja z myśleniem (`hopt`) czeka w kolejce (`S130DONE`). Sprawdzenie literatury (133 i 139 razem) biegnie w tle.
* Nowe wobec briefu: na `a1` myślenie bije krótkie kroki na 3000 tokenach o 3,7 [0,8; 6,6], czyli różnica jest prawdziwa, choć mała; na 2Wiki 6,4 pkt.
Kolejka przestawiona (`logs/queue.txt`): najpierw `FLAGDONE`, potem rundy 138 i 139 na `a2` (`A2CARDDONE`), 135 i 137 (`A2TERSEDONE`), 136 (`B135DONE`), `hopst`/`hopt` (`S130DONE`), skrócone mapy innych prac (`MAP2DONE`), NVFP4, mapa siatki. Mapa bez głowicy wypadła z kolejki z braku czasu: potwierdzenie na 750 pytaniach zajmie ok. 2,5 h, więc musi ruszyć najpóźniej ok. 18:30 UTC.

# Status po 132 zamkniętych rundach (2026-12-29 14:48 UTC)

Od początku tej sesji (11:21 UTC) zamknięte: 129, 130, 131, 132, 134, wszystkie odpadły w teście; 99 min GPU w rundach. Razem 132 zamknięte rundy: 75 zajętych, 57 odpadło. Ponad godzina testów (11:57-13:01) poszła na stary silnik i została powtórzona.

| soczewka (od rundy 130) | wybrane | TAKEN | NARROW | FREE | testowane | przeszły test | GPU min |
|---|---|---|---|---|---|---|---|
| signal | 1 (130) | 0 | 0 | 0 | 1 | 0 | 34 |
| wild | 5 (131, 132, otwarte 135-137) | 0 | 0 | 0 | 2 | 0 | 25 |
| stack | 2 (134, otwarta 139) | 0 | 0 | 0 | 1 | 0 | 15 |
| inversion | 1 (otwarta 138) | 0 | 0 | 0 | 0 | 0 | 0 |
| engine | 0 z 3 pomysłów | 0 | 0 | 0 | 0 | 0 | 0 |
| result | 1 (otwarta 133) | w toku | | | 1 | 1 | 11 |

Przepis: dalej sama reguła (3000 tokenów z bge-m3 + myślenie), zysk 0, elementów własnych brak.
Zmierzone prace: pytania wieloetapowe na b13793 z głowicą (300 nowych pytań). Myślenie bije tam krótkie kroki o 3,7 [0,8; 6,6] pkt za 2,5x czasu. Inne prace (rozmowy, umowy, bardzo długie dokumenty) czekają w kolejce.
Obserwacje: 4 dopisane w tej sesji, 2 użyte (130, 135). Nowa i ważna: początki wszystkich artykułów, bez patrzenia na pytanie, dają 0,644 przy 3000 tokenów, tyle co wybór z bge-m3 (0,627).
Dochodzenia: brak nowych; jedna nowa anomalia bez wyjaśnienia (KV q8_0 zwalnia serwer z głowicą).
Kontynuacje: brak.

Cztery sygnały:
1. Przyjęte do przepisu: 0.
2. Test z przedziałem wyraźnie powyżej zera w porównaniu, o które chodzi: jeden, ale cząstkowy: zapytanie z kroków bije zapytanie z pytania o +3,9 [+0,7; +7,3] przy równym czasie (133). Nad pełną linią +1,2 [-2,6; +4,9].
3. Elementy własne: żadnego potwierdzonego; kandydat to przegląd początków + kroki + doczytanie (139).
4. Najlepszy trop: runda 133, F1 +1,3 [-2,1; +4,6] wobec krótkich kroków na 3000 tokenach przy 0,82x czasu.

Biegnie: tmux `runner`, `logs/runner.sh`, kolejka `logs/queue.txt`, log `logs/runner.log`; teraz zegar osadzeń (`EMBDONE`), potem flagi (`FLAGDONE`) i rundy 138/139 (`A2CARDDONE`).

## Dopisek do rundy 139 przed biegiem (14:52 UTC, żadnej liczby z `a2` jeszcze nie ma)
Dochodzą dwie rzeczy:
* kontrola `flatq-900-700`: te same początki 900 tokenów, a 700 tokenów wybiera BM25 według PYTANIA, w jednym zapytaniu. To jedyna kontrola, która zabiera tylko nasz element (kroki). Wymóg bez zmian, liczony wobec najlepszej z trzech kontroli: `flat-1600`, `skim-1600`, `flatq-900-700`;
* wersja z myśleniem na końcu (`flatst-900-700`, kontrola `flatqt-900-700`), liczona wobec reguły. Zalicza: `flatst` wobec `think-3000` cały przedział powyżej -3 pkt, co najmniej 15% mniej czasu i co najmniej +2 pkt nad `flatqt`. Przewidywanie: F1 równe regule przy ok. 0,75x czasu, bo prompt maleje z 3300 do 1900 tokenów.
Dokumenty bardzo długie (`long30/a1`, 150 pytań, ok. 36 tys. tokenów, 30 artykułów), sam napis odpowiedzi w tekście przy 3000 tokenów: równe początki 0,840, z powiązaniami tytułów 0,873, BM25 0,820; przy 1500: 0,707 i 0,793.

## Literatura do rund 133 i 139
* Runda 133: TAKEN (ITER-RETGEN 2305.15294; dopisywanie zamiast podmiany to konfiguracja). Zamknięta jako stałe ramię (`arm`): `hop-1000-1000` i `hops-1000-700` należą odtąd do linii.
* Runda 139: NARROW (najbliżej MemoRAG 2409.05591 oraz Inject or Navigate? 2607.05764). Wolne: przegląd bez modelu, który zostaje w prompcie jako dowód, a zapytaniem BM25 o resztę są kroki modelu, a nie wskazane numery. Zastrzeżenie: „raczej przyrostowe" dla jednego zimnego pytania, mocniejsze, gdy wspólny początek wygrywa zegarem także przy kilku pytaniach o dokument.
* Dodane kontrole, zanim padła liczba z `a2`: `pick-900-700` (ten sam przegląd, model wskazuje tytuły do otwarcia) i `bms-900-700` (pierwsza porcja z BM25 według pytania, reszta jak w 139). Element własny wymaga co najmniej +2 pkt także nad każdą z nich; remis z `pick` znaczy, że wystarcza rzecz opublikowana.

## Górnik na parach z `a1` (14:58 UTC) i nowa runda
Pięć obserwacji w briefie (sekcja 6). Najważniejsza: zysk myślenia nad krótkimi krokami na 3000 tokenach siedzi w pytaniach z relacją rodzinną (ojciec, żona, babcia...): +13,7 [5,6; 22,3] wobec +1,6 bez niej na `a1` i +13,0 [6,9; 19,6] wobec +0,3 na siatce i świeżych. To 17-20% pytań i 63-90% całej różnicy.
Poprawka: początki artykułów mają odpowiedź częściej niż bge-m3 na starych zestawach, ale rzadziej na `a1` (0,864 wobec 0,918).

## Runda 140: Myśl tylko o rodzinie
Soczewka: signal (obserwacja górnika). Mechanizm: wyrażenie regularne na tekście pytania (lista słów pokrewieństwa z `scratch/ss/ideas/miner1/p1.py`, zamrożona) wybiera myślenie na 3000 tokenach, reszta dostaje krótkie kroki na tych samych 3000. Oś: czas przy F1 reguły. Ściana 3: sygnał pokazuje, gdzie myślenie POMAGA (pytania o twórców tej samej trudności nie zyskują nic). Ściana 2: może to być sama nazwa zadania (2Wiki); kontrola: zysk wewnątrz 2Wiki i poza nim osobno oraz słowa o twórcach (reżyser, kompozytor) jako wyzwalacz.
Przewidywanie: F1 -1,3 wobec reguły przy ok. 0,5x czasu; +1,7 do +2 pkt nad linią stałych ramion.
Test: odtworzenie na zegarach `a2` (`think-3000`, `terse-3000`, `head0`), których jeszcze nie ma. Zalicza: wobec `think-3000` cały przedział powyżej -3 pkt, czas najwyżej 0,65x i nad linią dolny koniec powyżej 0. Zabija: poniżej +1 nad linią. Przy 262 pytaniach przedział ma ok. +-4 pkt, więc „nierozstrzygnięte" powiększam o `b/a1` i `b/a2` (580 pytań).
Uczciwie: nawet po zaliczeniu to reguła dopasowana do jednego typu pytań, a nie metoda. Element do obrony wymagałby ogólniejszej cechy (składanie relacji) i drugiego zbioru.

## Wynik pomiaru dwóch flag (15:20 UTC)
* `--cache-ram 0`: krótkie kroki 1,28 -> 1,154 s (-10%, oczekiwane -9%), myślenie 3,177 -> 3,134 s (-1,4% przy dłuższych myślach, ok. -5% na token). Wchodzi na stałe do flag (`head0`).
* Serwer osadzeń z `-np 32`: WOLNIEJ (0,75-0,83 s na dokument wobec 0,43), oczekiwanie 0,15 s było błędne. Zostaje `-np 4`.
Biegnie (15:20 UTC): rundy 138 i 139 na `a2`, `head0`, 11 ramion, koniec `A2CARDDONE` ok. 16:00 UTC; czekacz w tle z limitem do 16:27.

## Wynik rund 138 i 139 na `a2` (15:54 UTC, 262 pytania, `head0`)
F1 / s na pytanie: `terse-3000` 0,627 / 1,18; `cards-900-700` 0,680 / 0,82; `flats-900-700` 0,653 / 0,83; `flat-1600` 0,660 / 0,64; `pick-900-700` 0,656 / 0,71; `bms-900-700` 0,647 / 0,83; `card-1150` 0,637 / 0,49; `bm-3000` 0,631 / 1,14; `flatq-900-700` 0,623 / 0,64; `skim-1600` 0,622 / 0,65; `flat-1150` 0,619 / 0,49. (Ramiona z bge-m3 płacą jeszcze 0,42 s za zimny dokument, `card`/`flat`/`bm` nie.)
* Runda 139, `flats` (główna wersja): odpada, -0,8 [-4,7; +3,2] wobec `flat-1600`: równe początki w jednym czytaniu wystarczają.
* Runda 139, `cards` (z powiązaniami): wobec `terse-3000` +5,3 [+1,0; +9,9] przy 0,69x czasu; nad `flat-1600` +1,98 [-2,2; +6,0], nad `pick` +2,4 [-1,9; +6,8], nad `bms` +3,3 [-1,2; +8,0]; nad całą linią +3,0 [-0,7; +6,5]. Próg to +2, a jest 1,98, i wersja jest lepszą z dwóch: NIEROZSTRZYGNIĘTE.
* Runda 138: `card-1150` wobec `terse-3000` +0,9 [-3,4; +5,3] przy 0,42x czasu, nad `flat-1150` +1,7 [-1,6; +5,1]: NIEROZSTRZYGNIĘTE.
* Fakt ważny sam w sobie: 1600 tokenów początków artykułów, bez pytania i bez osadzeń, daje F1 wyboru 3000 tokenów (+3,3 [-1,0; +7,7]) za 0,54x czasu. Nowe stałe ramię i nowy główny rywal.

## Powiększenie rund 138 i 139: zestawy `b/a1` + `b/a2` (580 nowych pytań), kryteria zapisane 15:58 UTC przed biegiem
Decydują WYŁĄCZNIE te pytania, nie łączę ich z `a2`. Dochodzą dwie kontrole: `card-1600` (ta sama karta z powiązaniami, jedno czytanie, ta sama długość) i `cardq-900-700` (drugą porcję wybiera pytanie zamiast kroków).
* 139 zalicza: `cards-900-700` wobec `terse-3000` cały przedział powyżej -3 pkt i co najmniej 15% szybciej; nad każdą z kontroli `flat-1600`, `card-1600`, `cardq`, `pick` punkt co najmniej +2; nad pełną linią dolny koniec przedziału powyżej 0. Zabija: poniżej +1 nad `flat-1600` albo `card-1600`.
* 138 zalicza: `card-1150` wobec `terse-3000` cały przedział powyżej -3 pkt i nad `flat-1150` co najmniej +2; zabija poniżej +1.
* 140: `think-3000` na tych samych pytaniach (po `A2THINKDONE`).
Kolejka: `BACCDONE` (ok. 17:25), `A2THINKDONE` (`cardst`, `cardt-1600`), `BTHINKDONE` (ok. 18:30), potem potwierdzenie albo runda 136 i mapy.

## Literatura do karty z powiązaniami (rundy 138, 139): NARROW, element cienki
Najbliżej DetouR (2611.19967): te same ziarna i powiązania tytułów, ale wybierają artykuły, a reszta wypada. Wolne: powiązania ustalają DŁUGOŚĆ początku, a żaden artykuł nie wypada. Zarzuty recenzenta: pytania z Wikipedii faworyzują pierwsze zdanie (2302.05963), więc podawać każde zadanie osobno i dodać zbiór bez Wikipedii.
Przed biegiem na `b` dochodzą trzy kontrole (żadnej liczby z `b` jeszcze nie ma): `flats-900-700` (równe początki, to samo doczytanie), `detour-900-700` (powiązania wybierają artykuły, reszta wypada), `rank-900-700` (3x dłużej dla tylu samo artykułów, ale według BM25). Runda 139 zalicza tylko wtedy, gdy `cards-900-700` ma nad KAŻDĄ z nich co najmniej +2 pkt i dolny koniec nad linią powyżej 0; poniżej +1 nad którąkolwiek zabija element własny.

## Wynik rund 135 i 137 na `a2` (16:25 UTC)
F1 / s: `terse-3000` 0,627 / 1,18; `terse-2000` 0,619 / 0,80; `lead-2000` 0,669 / 0,78; `lead-3000` 0,663 / 1,17; `skim-2000` 0,648 / 0,78; `hops-1000-700` 0,643 / 0,87; `qboth-3000` 0,684 / 1,18; `form-3000` 0,715 / 1,26.
* Runda 135 (rzut oka) odpada tak, jak przewidziano: -2,1 [-5,7; +1,5] wobec samych początków (`lead-2000`).
* Runda 137 (formularz skoków) PRZECHODZI: nad `terse-3000` +8,8 [+5,0; +12,7] (próg +3 z przedziałem nad zerem), nad `qboth-3000` +3,2 [-0,2; +6,5] (próg +2 punktowo). Łagodniejsza ocena odpowiedzi daje to samo (+9,2 [+4,6; +13,7] i +3,8 [-0,4; +8,0]), 30 pytań wygranych, 4 przegrane. Przewidywałem +3. Przewaga nad samym powtórzeniem pytania nie jest jeszcze pewna.
* `qboth-3000` (pytanie przed i po fragmentach, rzecz znana) nad `terse-3000` +5,7 [+1,4; +10,0] za darmo: nowe stałe ramię linii.
* Karta (139) wobec `lead-2000` tylko +1,2 [-2,7; +5,1] przy 1,05x czasu: element coraz słabszy.

## Nowy plan (16:28 UTC): przepis z formularzem
Bieg rund 138/139 na `b` zatrzymany po ramieniu `terse-3000` na `b/a1` (`logs/stopb.sh`); pytania `b` zostają na odbiór przepisu, a karta wchodzi do niego tylko jako część do sprawdzenia.
1. DOBÓR na `a1` (dane strojeniowe od rundy 130; `EXPLDONE`): `form-3000`, `fflat-1600` (formularz + równe początki), `fcard-1600` (formularz + karta z powiązaniami), `fcards-900-700` (formularz + karta + kroki + doczytanie), `sub-3000` (zwykłe podpytania bez pustych miejsc), `fend-3000` (formularz tylko PO fragmentach).
   Reguła wyboru, zapisana przed liczbami: przepisem zostaje ramię o najwyższym F1; tańsze ramię, które traci do niego mniej niż 1 pkt, ma pierwszeństwo. Jeśli `sub` albo `fend` jest w granicach 1 pkt od `form`, element „puste miejsca" albo „przed fragmentami" nie jest nasz do obrony i mówię to.
2. Myślenie na `a2` (`A2THINKDONE`): `think-3000` i `qbotht-3000` (pytanie przed i po, z myśleniem), czyli reguła w najlepszej znanej postaci. Rozstrzyga też rundę 140.
3. ODBIÓR na `b/a1` + `b/a2` (580 nowych pytań): przepis, `terse-3000`, `qboth-3000`, `lead-2000`, przepis bez formularza. Kryterium: nad każdym z nich i nad linią dolny koniec przedziału powyżej 0.
4. POTWIERDZENIE na `sealed` (750), start najpóźniej ok. 18:40 UTC.

## Literatura do rundy 137: NARROW (16:30 UTC)
Zajęte: pytanie po obu stronach fragmentów (2307.03172, 2512.14982) i podpytania z pustymi miejscami zostawione w prompcie (2602.04853; MAGNET 2612.16618 na Qwen3-8B). Wolne: formularz napisany przez model stojący PRZED fragmentami i powtórzony PO nich, dla modelu bez treningu i bez myślenia. Najbliżej Guo 2211.03277 (wytrenowany T5, formularz tylko z przodu). Element broni się tylko wtedy, gdy przednia kopia coś daje.
Zmiana doboru na `a1`, zanim ruszył: `fend-3000` ma teraz pytanie po obu stronach, a formularz tylko po fragmentach; dochodzą `ffront-3000` (formularz tylko przed; układ Guo), `fin-3000` (formularz pisany w samej odpowiedzi, bez osobnego zapytania) i `qboth-3000`. Reguła wyboru bez zmian. Myślenie na `a2` wypada z kolejki, żeby zdążyć z potwierdzeniem: oba ramiona myślenia (`think-3000`, `qbotht-3000`) i tak idą na `sealed`. Runda 140 czeka.

## Dobór wariantów na `a1` (17:22 UTC, 300 pytań strojeniowych, `head0`) i koniec rundy 137
F1 / s: `terse-3000` 0,627 / 1,15; `qboth-3000` 0,647 / 1,18; `form-3000` 0,666 / 1,24; `fend` 0,661 / 1,24; `ffront` 0,659 / 1,24; `sub` 0,662 / 1,24; `fin` 0,640 / 1,36; `fflat-1600` 0,641 / 0,77; `fcard-1600` 0,653 / 0,76; `fcards-900-700` 0,670 / 0,95; `think-3000` 0,657 / 3,13.
* Efekt formularza jest mniejszy niż na `a2`: +3,8 [+0,2; +7,4] nad `terse-3000`, +1,9 [-0,8; +4,6] nad `qboth`.
* Element własny rundy 137 odpada: formularz tylko po fragmentach jest w granicach +0,5 [-1,9; +2,9], zwykłe podpytania +0,4 [-2,6; +3,4]. Zostaje znana rzecz (rozbicie pytania zapisane w prompcie) jako stałe ramię.
* Według zapisanej reguły przepisem jest `fcards-900-700` (najwyższe F1; `fcard-1600` traci 1,7 pkt). Wybrane na 9 ramionach, więc jego liczba na `a1` jest zawyżona.

## ODBIÓR przepisu na `b/a1` + `b/a2` (580 nowych pytań), kryteria zapisane 17:26 UTC przed biegiem
Przepis R = `fcards-900-700`: (1) z samego pytania jedna linia podpytań; (2) karta 900 tokenów: początek każdego artykułu, powiązane tytułami dostają 3x więcej; (3) krótkie kroki; (4) 700 tokenów według BM25 na pytaniu + podpytaniach + krokach, dopisane do tego samego prefiksu; (5) krótkie kroki i odpowiedź. Bez modelu osadzeń i bez myślenia. Element własny: długość początku według powiązań, żaden artykuł nie wypada.
Ramiona: R; `fflats-900-700` (R bez elementu własnego); `fdetour-900-700` (powiązania wybierają artykuły, reszta wypada: rywal opublikowany); `fcard-1600` (R bez doczytania); `fflat-1600`, `form-3000`, `qboth-3000` (linia).
* A. Przepis jako konfiguracja: R wobec `form-3000` i `qboth-3000` cały przedział powyżej -3 pkt i co najmniej 15% mniej czasu (sam zegar serwera LLM, bez doliczania 0,42 s osadzania rywalowi).
* B. Element własny: R nad `fflats-900-700` dolny koniec przedziału powyżej 0 i nad `fdetour-900-700` co najmniej +2 pkt. Zabija: poniżej +1 nad którymkolwiek.
* Potwierdzenie na `sealed` rusza tylko przy A i B razem (warunek kroku 8: co najmniej jeden element własny).
Biegnie: tmux `runner`, koniec `ACCDONE` ok. 18:35 UTC. Rundy 138 i 139 rozstrzyga ten sam bieg (część B), bo karta wchodzi już tylko jako część R.

## Runda 141: Kwit z pełnej karty (kryteria zapisane 17:28 UTC, żadnego F1 z ramion odbioru na `b` nie oglądałem)
Soczewka: signal. Mechanizm: R do pierwszej odpowiedzi. Bramka szuka napisu odpowiedzi w karcie (tak/nie zwolnione, „brak informacji" = nie ma kwitu). Jest: odpowiedź idzie do użytkownika. Nie ma: doczytanie 700 tokenów i druga odpowiedź, jak w R. Bez progu i bez dodatkowego wywołania.
Podstawa (odtworzenie na `a1` / `a2`): kwit ma 80% / 82% pierwszych odpowiedzi; doczytanie daje tam +2,1 / -1,4 pkt, a gdzie indziej +17,8 / +26,6. Czas modelowany 0,67x R, F1 -0,4 [-2,3; +1,5]. Element własny: kwit jest dobrą regułą stopu tylko dlatego, że pierwszy widok nie pomija żadnego artykułu; po fragmentach wybranych podobieństwem ta sama reguła traci 2,3-5,0 pkt w pięciu z sześciu układów. Ściana 3 (runda 8 padła na zbyt wczesnym stopie): tu decyduje nie słowo modelu, tylko obecność napisu.
Rywale: losowy stop o tym samym odsetku, stop na słowo modelu („brak informacji"), `fcard-1600` (jedno czytanie).
Zalicza (odtworzenie na 580 pytaniach `b`): wobec R cały przedział powyżej -3 pkt przy co najmniej 20% mniej czasu (model czasu, potem zegar na żywo); nad losowym stopem dolny koniec powyżej 0; wobec `fcard-1600` cały przedział powyżej -3 pkt i co najmniej 10% mniej czasu. Zabija: dolny koniec wobec R poniżej -3 albo remis z losowym stopem.

## Runda 142: Dwa alarmy, dwie naprawy
Soczewka: signal. Mechanizm: gdy artykuł z pytania nie ma żadnego powiązania tytułem (znane przed generowaniem), od razu `form-3000`; inaczej runda 141; gdy i druga odpowiedź nie ma kwitu, `form-3000`. Podstawa: +2,6 [+0,5; +4,7] nad R przy 0,96x czasu na `a1`+`a2`, ale to najlepsza z ok. 7 tras dobranych na tych samych pytaniach; spodziewam się +1,5.
Zalicza (odtworzenie na `b`): nad R co najmniej +2 pkt z dolnym końcem powyżej 0 przy czasie najwyżej 1,0x R (z 0,42 s osadzania przy `form-3000`). Zabija: poniżej +1.
Trzeci pomysł (podpytania dopiero po braku kwitu) w zapasie.

Ideator stack (partia 3) niezależnie doszedł do tego samego kwitu co runda 141 (sprawdzenie, czy odpowiedź stoi w przeczytanym tekście, przed całą drogą częścią stosu). Jego wariant: jedno czytanie równych początków 1600 tokenów, a podpytania, powiązania i doczytanie dopiero po braku kwitu; model czasu 0,74 s. Wchodzi jako wariant do odtworzenia na `b` (`fflat-1600` naprawiany przez R), ale decyduje wersja główna rundy 141. W zapasie: jedna rozmowa bez powtórzeń (-18% w modelu), wspólna karta dla kilku pytań.
Wada harnessu: zapytanie o podpytania w `formx` nie miało `id_slot` (6 z 300 pytań czytało prompt od nowa). Poprawione o 17:30 UTC; bieg odbioru używa jeszcze starej wersji (koszt poniżej 1%).

# Status po 135 zamkniętych rundach (2026-12-29 17:30 UTC)

Od poprzedniego statusu zamknięte: 133 (zajęta, nowe stałe ramię), 135 (odpadła), 137 (technika znana, nowe stałe ramię; element własny odpadł). Otwarte: 136, 138, 139, 140, 141, 142.
Od rundy 130: 7 zamkniętych, 0 przyjętych do przepisu. Sprawdzenia literatury od rundy 130: 1 TAKEN (133), 3 NARROW (137, 139 dwa razy), 0 FREE; jedno w toku (141).

Przepis: formalnie dalej sama reguła. Kandydat R (`fcards-900-700`) jest w odbiorze na 580 nowych pytaniach.
Zmierzone prace: tylko pytania wieloetapowe. Mapy innych prac przesunięte na koniec sesji.
Obserwacje: 6 nowych dziś w briefie, z tego 3 użyte (rundy 130, 137, 140).
Dochodzenia i kontynuacje: brak nowych.

Cztery sygnały:
1. Przyjęte do przepisu: 0.
2. Testy wyraźnie nad zerem: podpytania w prompcie nad krótkimi krokami +6,2 [+3,5; +8,9] i nad samym powtórzeniem pytania +2,5 [+0,4; +4,6] (562 pytania, technika znana).
3. Elementy własne: żadnego potwierdzonego; dwa kandydaty w próbie: długość początku według powiązań (139) i kwit z pełnej karty (141).
4. Najlepszy trop: R na `a1` 0,670 przy 0,95 s wobec 0,657 przy 3,13 s dla reguły (+1,3 [-3,0; +5,5] przy 0,30x czasu), wybrany na tych samych pytaniach.

Biegnie: tmux `runner`, odbiór na `b/a1` + `b/a2`, koniec `ACCDONE` ok. 18:35 UTC, czekacz w tle.

## Runda 143: Odpowiedź u siebie (kryteria zapisane 17:30 UTC; F1 z `b` nieoglądane)
Soczewka: wild. Trzeci ideator niezależnie wskazał kwit; jego wersja jest ostrzejsza: odpowiedź musi stać w artykule, którego tytuł wymienia pytanie albo kroki modelu (`home()` z `scratch/ss/ideas/wild3/f.py`, zamrożona). Podstawa: `a1`+`a2` -0,0 [-1,8; +1,8] wobec R przy ok. 0,68x czasu, dalej idzie 25% pytań zamiast 19%.
Rywal: zwykły kwit z rundy 141 (różnica w odtworzeniu tylko ok. 0,4 pkt).
Zalicza (odtworzenie na `b`): wobec R cały przedział powyżej -3 pkt przy co najmniej 20% mniej czasu i nad zwykłym kwitem dolny koniec powyżej 0. Zabija: poniżej +0,5 nad zwykłym kwitem; wtedy zostaje prostsza reguła.
W zapasie z tej partii: wspólna karta dla kilku pytań („jedna sala, wielu gości", dwaj ideatorzy), NVFP4 do pierwszego czytania.

## Literatura do rundy 141: NARROW; test 2x2 zapisany 17:33 UTC przed wynikami
Sama kontrola napisu jest zajęta (TASR 2606.13814 ma ją w kodzie jako `answer_in_evidence`). Wolne: ta kontrola jest bezpiecznym stopem tylko wtedy, gdy pierwszy widok nie pomija żadnego artykułu.
Dlatego elementem własnym jest INTERAKCJA, a nie kwit. Test na tych samych 580 pytaniach `b`: pierwszy widok pełny (`fcards-900-700`) albo wybrany (`fsel-900-700`: 900 tokenów z bge-m3, reszta potoku identyczna; nowe ramię, `FSELDONE`) x kwit albo zawsze doczytuj. Druga kontrola: `fdetour-900-700` (ta sama forma karty, ale część artykułów wypada).
Dodatkowe wymaganie dla rundy 141 (obok wcześniejszych): (kwit - zawsze) na karcie minus (kwit - zawsze) na widoku wybranym, dolny koniec powyżej 0. Przewidywanie: ok. +3 pkt. Jeśli przedział obejmie zero, interakcja jest nieudowodniona i element własny nie wchodzi, choćby sam przepis był szybki.

## Wynik ODBIORU na `b/a1` + `b/a2` (18:32 UTC, 580 nowych pytań, `head0`; `fsel` jeszcze biegnie)
F1 na `b/a1` / `b/a2`: R 0,662 / 0,673 (0,95 s); `fflats-900-700` 0,661 / 0,684 (0,95); `fdetour-900-700` 0,673 / 0,667 (0,92); `fcard-1600` 0,634 / 0,689 (0,76); `fflat-1600` 0,626 / 0,664 (0,77); `form-3000` 0,660 / 0,692 (1,26); `qboth-3000` 0,644 / 0,677 (1,17).
* A (konfiguracja): R wobec `qboth-3000` +0,7 [-2,1; +3,6] przy 0,81x, wobec `form-3000` -0,8 [-3,4; +1,8] przy 0,75x. Próg dolnego końca to -3, jest -3,4: NIEROZSTRZYGNIĘTE, nie zaliczone.
* B (długości według powiązań): nad `fflats` -0,5 [-2,8; +1,8], nad `fdetour` -0,3 [-2,9; +2,4]: ZABITE. Rundy 138 i 139 odpadają (`control`). Karta zostaje w kandydacie jako część znana; o jej usunięciu decyduje ramię `rflats` na `sealed`.
* Runda 141 (kwit, odtworzenie na tych samych wierszach): F1 0,686 przy modelowanych 0,643 s. Wobec R +1,9 [+0,0; +3,9] przy 0,68x czasu; nad losowym stopem +1,5 [+0,3; +2,8]; wobec `fcard-1600` +2,6 [+0,2; +5,0] przy 0,84x; wobec `form-3000` +1,1 [-1,6; +3,8] przy 0,51x. Wszystkie progi zapisane o 17:28 spełnione na modelu czasu; zegar na żywo (`rcards-900-700` na `b/a2`, `RCLIVEDONE`) jest w kolejce.
  Interakcja z drugą kontrolą (powiązania wybierają artykuły, reszta wypada): kwit na pełnej karcie +1,9 [+0,0; +3,9], na wybranych artykułach -2,5 [-4,3; -0,6], różnica +4,4 [+2,0; +6,8]. Dla równych początków +2,9 [+0,5; +5,2]. Główna kontrola (`fsel`, fragmenty z bge-m3) ok. 18:42.
* Runda 142: +1,0 [-1,4; +3,5] nad R, próg +2: odpada (`noise`).
* Runda 143: -0,4 [-1,4; +0,4] wobec 141, próg +0,5: odpada; zostaje prostsza reguła.

## POTWIERDZENIE na `sealed` (750 pytań, 250 na zadanie): plan i kryteria zapisane 18:33 UTC, przed wynikiem `fsel` i przed jakimkolwiek biegiem na `sealed`
Rusza tylko wtedy, gdy interakcja z `fsel` na `b` ma dolny koniec powyżej 0. Przepis P = `rcards-900-700` na żywo: podpytania z samego pytania, karta z początkiem KAŻDEGO artykułu, krótkie kroki, kwit, a bez kwitu 700 tokenów według BM25 i druga odpowiedź.
Warunek A z 17:26 dotyczył R; P jest inną, tańszą wersją i rozstrzygają o niej progi rundy 141 z 17:28.
Kryteria (wszystkie razem = METHOD CONFIRMED; czas zegarowy, bez doliczania 0,42 s osadzania rywalom):
1. Wobec reguły (`think-3000`, z głowicą): cały przedział F1 powyżej -3 pkt i co najmniej 50% mniej czasu. Spodziewane: +0,5 +-2,7 przy 0,2x.
2. Wobec najmocniejszego ramienia bez myślenia (`form-3000`): cały przedział powyżej -3 pkt i co najmniej 30% mniej czasu. Spodziewane +1 przy 0,5x.
3. Nad pełną linią stałych ramion (`flat-1600`, `fcard-1600`, `qboth-3000`, `form-3000`, `think-3000`) przy równym czasie (najlepsza mieszanka dwóch ramion): dolny koniec powyżej 0. Gdy P jest szybszy od wszystkich, porównuję z najszybszym z nich.
4. Element własny, interakcja: (kwit - zawsze doczytaj) na pełnej karcie minus to samo na widoku wybranym (`fsel`): dolny koniec powyżej 0. Spodziewane +4.
5. Kwit wobec losowego stopu o tym samym odsetku (z wierszy `fcards`): dolny koniec powyżej 0; wobec `fcards` (bez kwitu) cały przedział powyżej -3 pkt i co najmniej 20% mniej czasu.
Tabela „bez jednej części": bez kwitu `fcards`; bez doczytania (pierwsza odpowiedź z tych samych wierszy) i `fcard-1600`; bez podpytań `rqcards`; bez powiązań `rflats`; bez pełnego widoku: kwit na `fsel`.
Kolejność (min): `qboth-3000` (15 + 5 osadzania), `rcards` 8, `think-3000` 39, `fcards` 12, `fsel` 12, `form-3000` 15,5, `flat-1600` 8, `fcard-1600` 9,5, `rqcards` 7, `rflats` 8; razem ok. 140 min. Przy starcie przed 18:50 koniec ok. 21:10.

## Runda 141, interakcja z główną kontrolą (18:41 UTC, 580 pytań `b`): ZALICZONA, `sealed` rusza
`fsel-900-700` (ten sam potok, pierwszy widok = 900 tokenów z bge-m3): zawsze doczytuj 0,652 przy 0,947 s; z kwitem 0,627, czyli -2,5 [-4,6; -0,5]. Na pełnej karcie kwit daje +1,9 [+0,0; +3,9]. Interakcja +4,5 [+1,6; +7,4] (przewidywane ok. +3, próg: dolny koniec powyżej 0). Dla równych początków +2,9 [+0,2; +5,8].
Przyczyna widoczna w wierszach: kwit pada równie często (79% i 82%), ale pierwsza odpowiedź z kwitem ma na wybranym widoku 0,672 (doczytanie: 0,704), a na pełnym 0,758 (doczytanie: 0,735). Napis odpowiedzi stoi w tekście także wtedy, gdy brakuje artykułu z drugim skokiem.
Biegnie: tmux `runner`: `rcards` na żywo na `b/a2` (`RCLIVEDONE`), potem osadzenia `sealed` i 10 ramion według planu z 18:33; znaczniki `SRDONE`, `STDONE`, `SIDONE`, `SLINEDONE`, `SEALDONE` (ok. 21:05 UTC). Wynik czyta `scratch/ss/conf.py sealed` oraz `r141.py head0 sealed fcards-900-700` / `fsel-900-700` i `inter.py`. Jeśli zegar na żywo nie potwierdzi co najmniej 20% mniej czasu niż R, kolejkę zatrzymuję przed ramionami na `sealed`.

## Runda 141 na żywo (18:43 UTC, `b/a2`, 280 pytań) i PRZYJĘCIE do przepisu
`rcards-900-700` 0,685 przy 0,630 s (R: 0,673 przy 0,948 s): 0,66x czasu na zegarze (model: 0,68x), F1 +1,2 [-1,7; +4,1], stop na 80% pytań. Wszystkie progi z 17:28 i 17:33 spełnione: kwit z pełnego widoku wchodzi do przepisu jako element własny (NARROW: sama kontrola napisu jest z TASR, nasza jest zależność od pełnego widoku). Osadzenia `sealed` ruszyły o 18:43.

## Błąd w biegu potwierdzenia (19:24 UTC): 300 zamiast 750 pytań na ramię
`scratch/ss/s130.py` obcinał każdy zestaw do 300 pytań (100 na zadanie), także `sealed`. Pierwsze ramiona (`qboth`, `rcards`, `think`, `fcards`, `fsel`, `form`) objęły więc 300 z 750. Zauważone przy podglądzie w połowie biegu, czyli WIDZIAŁEM wyniki 300 pytań: `rcards` 0,677 przy 0,615 s; `think-3000` 0,665 przy 3,218 s (+1,2 [-3,4; +5,6] przy 0,19x); `fcards` 0,658 (+1,8 [-0,7; +4,5]); `qboth` 0,659; `fsel` 0,637; kwit nad losowym stopem +0,9 [-0,8; +2,7].
Plan się nie zmienia: 750 pytań, przepis, ramiona i kryteria z 18:33 (zapisane przed biegiem) zostają co do słowa; dobiegam brakujące 450 pod tymi samymi etykietami. Dla uczciwości raport poda też osobno wynik na 450 pytaniach, których nie widziałem przed tą decyzją. Wniosku z samych 300 nie wyciągam.
Kolejka: `rcards`, `think` (`ST2DONE` ok. 19:58), `fcards`, `fsel` (`SI2DONE` ok. 20:12), `form`, `flat-1600`, `fcard-1600` (`SLINEDONE` ok. 20:39), `qboth`, `rqcards`, `rflats` (`SEALDONE` ok. 21:03).

## Potwierdzenie, stan 20:14 UTC: pięć ramion z 750 pytaniami, kryterium 5 NIE przeszło
F1 / s na pytanie: przepis `rcards` 0,674 / 0,609; `fcards` (zawsze doczytuj) 0,677 / 0,931; `fsel` 0,651 / 0,948; `think-3000` (reguła) 0,663 / 3,198.
* Kryterium 1 przeszło: wobec reguły +1,1 [-1,6; +3,9] przy 0,19x czasu (na 450 niewidzianych +1,1 [-2,4; +4,6]).
* Kryterium 4 przeszło: interakcja +4,4 [+2,1; +6,8] (kwit na karcie +0,1 [-1,5; +1,7], na widoku wybranym -4,3 [-6,2; -2,5]); na 450 niewidzianych +5,0 [+1,7; +8,4].
* Kryterium 5: wobec `fcards` -0,2 [-1,9; +1,4] przy 0,65x czasu (przeszło), ale nad losowym stopem +1,1 [-0,1; +2,3], a miało być całe powyżej 0: NIE przeszło (ramię na żywo: +0,8 [-0,6; +2,2]).
Skoro kryteria miały obowiązywać wszystkie razem, METHOD CONFIRMED nie padnie w tej sesji, niezależnie od reszty tabeli. Nie zmieniam progu po fakcie.
* Co to znaczy: na pełnej karcie bezpieczny jest prawie KAŻDY stop, bo druga porcja i tak mało wnosi. Kwit dokłada swoje głównie na MuSiQue.
* Łącznie na `b` + `sealed` (1330 pytań, żadne nie kształtowało reguły; to opis, a nie próg zapisany wcześniej): nad losowym stopem +1,3 [+0,4; +2,1], nad samą pierwszą odpowiedzią (bez doczytania) +1,4 [+0,4; +2,4] za ok. 11% więcej czasu (model). Zadania: HotpotQA +0,3, 2Wiki +1,0 [-0,1; +2,1], MuSiQue +2,3 [+0,3; +4,2]. Efekt jest prawdziwy, ale mały, poniżej progu 3 pkt.
* Nowy najprostszy rywal: podpytania + karta 900 tokenów + jedna krótka odpowiedź: 0,668 przy ok. 0,56 s (model), same znane części.
* Powiększenia nie robię: zostały tylko nieużyte pytania HotpotQA i 2Wiki, gdzie efekt jest najmniejszy; MuSiQue się skończyło.
Biegną dalej (kryteria 2 i 3 oraz tabela „bez jednej części"): `form`, `flat-1600`, `fcard-1600`, `qboth`, `rqcards`, `rflats`; `SEALDONE` ok. 21:03.

# Status po 140 zamkniętych rundach (2026-12-29 20:15 UTC)

Od poprzedniego statusu zamknięte: 138, 139, 142, 143 (odpadły), 141 (przyjęta na odbiorze). Otwarte: 136 i 140 (nie biegły).
Od rundy 130: 12 zamkniętych, 1 przyjęta, 2 to nowe stałe ramiona, 9 odpadło. Literatura od rundy 130: 1 TAKEN, 4 NARROW (137, 138, 139, 141), 0 FREE.
Lejek soczewek od 130 (zamknięte / przyjęte / stałe ramię): wild 5/0/1, signal 3/1/0, stack 2/0/0, inversion 1/0/0, result 1/0/1.
Przepis: podpytania z pytania (znane) + początek każdego artykułu, dłuższy dla powiązanych (znane) + krótkie kroki (znane) + kwit na pełnym widoku (nasze, NARROW) + doczytanie według kroków (znane). Na `sealed` wobec reguły +1,1 [-1,6; +3,9] F1 przy 0,19x czasu.
Zmierzone prace: tylko pytania wieloetapowe z Wikipedii. Obserwacje: 6 nowych dziś, 3 użyte. Nowych dochodzeń i kontynuacji brak.

Cztery sygnały:
1. Przyjęte do przepisu: 1 (runda 141, na odbiorze); na `sealed` jedno z jej kryteriów nie przeszło.
2. Testy wyraźnie nad zerem: czas przepisu wobec reguły 5,3x krótszy na zegarze przy F1 w granicach 3 pkt; interakcja kwitu z pełnym widokiem +4,4 [+2,1; +6,8] na `sealed`.
3. Elementy własne: jeden (kwit jest bezpieczny tylko na widoku, który nie pomija artykułu); zjawisko potwierdzone dwa razy, ale jego wkład do przepisu jest mały.
4. Najlepszy trop: ten przepis jako konfiguracja oraz zasada „pokaż początek wszystkiego, wtedy wolno skończyć wcześnie".

Dołożone do kolejki o 20:16 UTC, poza planem potwierdzenia (nie zmienia werdyktu): `fcard-900` na `sealed` (najprostszy rywal: podpytania + karta 900 + jedna odpowiedź; dotąd tylko z modelu czasu; oczekuję 0,665 przy 0,54 s; `ONEDONE`) i próba wersji w Go (`bin/receipt`, 60 pytań LongBench; `EXTRADONE` ok. 21:11). Kod metody: `pkg/receipt`, `cmd/bench/receipt`; na 580 pytaniach `b` daje te same karty, doczytane fragmenty i decyzje kwitu co skrypt.

## Potwierdzenie, kryteria 2 i 3 (20:41 UTC, 750 pytań na ramię)
* Kryterium 2 przeszło: wobec `form-3000` (0,657 przy 1,261 s) +1,7 [-0,7; +4,3] przy 0,48x czasu.
* Kryterium 3 przeszło: przepis (0,609 s) jest szybszy od każdego stałego ramienia; nad najszybszym, `flat-1600` (0,635 przy 0,637 s), +3,9 [+1,7; +6,3].
* `fcard-1600` (podpytania + karta z powiązaniami 1600 tokenów, jedno czytanie, same znane części): 0,677 przy 0,751 s; przepis wobec niego -0,3 [-2,4; +1,8] przy 0,81x. Prosty rywal daje to samo F1, a nasz przepis oszczędza 19% czasu.
Bilans: 1-4 przeszły, 5 nie (losowy stop). Potwierdzenia nie ma.

Wiadomość od drugiej sesji właściciela (20:3x UTC): strategia się zmienia, dokończyć potwierdzenie, nie zaczynać nowych rund ani zadań GPU, nie ruszać `.claude/agents/ideator.md`, zostawić przekazanie. Zgadza się to z planem końcówki; część A przeglądu (`retro`) zostaje więc tylko w pliku.

## Potwierdzenie na `sealed`: pełny wynik (21:10 UTC) i koniec rundy 141
Ramiona miały po 750 pytań, bez błędów, obraz `stock-b13793`. Przepis `rcards-900-700`: F1 0,674 przy 0,609 s. Różnica = przepis minus ramię.

| ramię | F1 / s | różnica | czas przepisu |
|---|---|---|---|
| reguła `think-3000` | 0,663 / 3,198 | +1,1 [-1,6; +3,9] | 0,19x |
| `form-3000` | 0,657 / 1,261 | +1,7 [-0,7; +4,3] | 0,48x |
| `qboth-3000` | 0,644 / 1,174 | +3,1 [+0,5; +5,8] | 0,52x |
| `flat-1600` | 0,635 / 0,637 | +3,9 [+1,7; +6,3] | 0,96x |
| `fcard-1600` | 0,677 / 0,751 | -0,3 [-2,4; +1,7] | 0,81x |
| bez kwitu (`fcards`) | 0,677 / 0,931 | -0,2 [-1,9; +1,4] | 0,65x |
| losowy stop (odtworzenie) | - | +1,1 [-0,1; +2,3] | tyle samo |
| bez kwitu i doczytania (`fcard-900`, poza planem) | 0,668 / 0,534 | +0,7 [-0,9; +2,3] | 1,14x |
| bez podpytań (`rqcards`) | 0,657 / 0,496 | +1,7 [-0,2; +3,7] | 1,23x |
| bez powiązań (`rflats`) | 0,650 / 0,613 | +2,5 [+0,6; +4,3] | 0,99x |
| bez pełnego widoku (kwit na `fsel`, odtworzenie) | 0,608 | +6,6 [+3,9; +9,3] | podobny |

Kryteria 1-4 przeszły, 5 nie: POTWIERDZENIA NIE MA. Runda 141 zamknięta jako `failed` (`control`), przepis cofnięty do konfiguracji.
Mocniejszy zarzut niż kryterium 5: między dwoma ramionami z jednym czytaniem (`fcard-900` i `fcard-1600`, same znane części) przy równym czasie przepis dodaje tylko +0,4 [-1,2; +1,9]. W planie kryterium 3 porównywało z `flat-1600`; gdyby linia miała od początku `fcard-900`, to kryterium też by nie przeszło.
Trop: dłuższe początki dla artykułów powiązanych z pytaniem, `sealed` +2,5 [+0,6; +4,3], `b` +1,1 [-1,1; +3,3], razem +1,9 [+0,4; +3,3] (łączenie po fakcie). Działa, gdy decyduje pierwsze czytanie; same powiązania są opublikowane (DetouR).
Wersja w Go na żywym serwerze: 60 pytań LongBench, 0 błędów, stop na 47 z 60, F1 0,75 / 0,58 / 0,68 (próba działania, nie pomiar).
Uwaga do czasu: ramiona na `sealed` biegły w dwóch częściach (300 i 450 pytań); czas to suma obu.

# Status po 140 zamkniętych rundach (2026-12-29 21:10 UTC, KOŃCOWY)

Zamknięte w całej sesji (od 130): 12 rund: 10 odpadło, 2 dały nowe stałe ramiona, 0 w przepisie. Od statusu z 20:15 nowych rund nie było; zmienił się wynik rundy 141 (z przyjętej na odpadłą w potwierdzeniu). Nie biegły: 136 i 140.
Zajęte łącznie 75, odpadłe łącznie 63. Literatura od 130: 1 TAKEN, 4 NARROW, 0 FREE.
Lejek soczewek od 130 (zamknięte / przyjęte / stałe ramię; minuty GPU): wild 5/0/1 (90), signal 3/0/0 (219), stack 2/0/0 (100), inversion 1/0/0 (20), result 1/0/1 (11).
Przepis: brak metody. Najlepsza konfiguracja, same znane części, bez osadzeń i bez myślenia: podpytania + początek każdego artykułu, dłuższy dla powiązanych + krótkie kroki, jedno czytanie: 900 tokenów 0,668 przy 0,534 s, 1600 tokenów 0,677 przy 0,751 s, wobec 0,663 przy 3,198 s dla reguły (+0,4 [-2,6; +3,4] przy 0,17x i +1,4 [-1,4; +4,3] przy 0,23x).
Zmierzone prace: tylko pytania wieloetapowe z Wikipedii; innych nie zmierzono. Obserwacje: 6 nowych, 3 użyte. Dochodzeń: 0. Kontynuacji: 1 (runda 133, stałe ramię).
Przegląd procesu: `ideas/review-143.md`. Część A nie wprowadzona (na prośbę drugiej sesji właściciela), część B czeka na właściciela.

Cztery sygnały:
1. Przyjęte do przepisu: 0 (jedna przyjęta na odbiorze, cofnięta po potwierdzeniu).
2. Testy wyraźnie nad zerem w tym, co obiecują: czas, 5,3x krócej od reguły na zegarze przy F1 w granicach 3 pkt (750 pytań), ale robią to znane części; interakcja kwitu z pełnym widokiem +4,4 [+2,1; +6,8] (zjawisko, nie zysk przepisu).
3. Elementy własne: 1 NARROW (kwit jest bezpieczny tylko na widoku, który nie pomija artykułu), wart ok. 1 pkt; metody nie niesie.
4. Najlepszy trop: długość tekstu według powiązań z pytaniem, +1,9 [+0,4; +3,3] na 1330 pytaniach, do sprawdzenia na nowych.

Rekomendacja: na tych pytaniach odpowiedź stoi na początku artykułu, więc zwykły początek remisuje z wyborem 3000 tokenów i nie zostaje miejsca na metodę. Zacząć od innych dokumentów (umowy, rozmowy, odpowiedź w głębi tekstu) i najpierw sprawdzić, czy wybór według pytania bije tam początki i losowe fragmenty. Do artykułu już teraz: benchmark, sweet spot i konfiguracja 4-6x szybsza od reguły.
Kontenery zostają włączone: `llm` = `stock-b13793` (`head0`), `embed` = `latest`. Tmux `runner` ma pustą kolejkę.

## Przekazanie następnej sesji

**(a) Zestawy pytań** (`datasets/sweetspot/`, budowa: `cmd/tools/buildsets`)

| plik | pytania | stan |
|---|---|---|
| `sealed` | 750 (3 x 250) | ZUŻYTY: potwierdzenie 18:48-21:03 UTC, wyniki widziane; odtąd dane strojeniowe |
| `a1` | 300 (3 x 100) | strojeniowe (dobór przepisu, rundy 130-134) |
| `a2` | 262 (100 / 100 / 62) | strojeniowe (rundy 135-139) |
| `b/a1`, `b/a2` | 300 + 280 (MuSiQue 100 + 80) | zużyte na odbiór rund 138-143, odtąd strojeniowe |
| `a3`-`a7` | 812 (HotpotQA 328, 2Wiki 484) | nieużyte, żadne ramię nie biegło; bez MuSiQue |
| `b/a3`-`b/a5` | 400 (HotpotQA 166, 2Wiki 234) | nieużyte; bez MuSiQue |
| `long30/a1` | 300 (3 x 100, ok. 26 tys. słów) | tylko liczenie offline, czy odpowiedź stoi w tekście (150 pytań); żaden model na nich nie biegł |
| `long30/a2`, `long30/a3` | 272 (MuSiQue 72) + 140 (bez MuSiQue) | nieużyte |
| `lbe` (LongBench-E bez LongBench) | 584 (290 / 294) | nieużyte |
| `grid`, `fresh` (LongBench) | 300 + 300 | strojeniowe |

Zapas źródeł przy obecnym buildsets (szacunek z odsetka przyjętych): HotpotQA dev ok. 3 tys. pytań, 2Wiki dev ok. 7 tys., MuSiQue dev już tylko ok. 50 (brane z `-skip 2100`). Nowy zapieczętowany zbiór z MuSiQue wymaga jej części train (nie ma jej na dysku) albo innego źródła. QuALITY: 75 dokumentów dev i 110 train nieużyte. LoCoMo, CUAD, NarrativeQA, QMSum: w tej sesji nieruszone.

**(b) Ramiona `scratch/ss/live.py <zestaw> <silnik> ramię...`** (N, M w tokenach; `s130.py` obcina zestaw do 300 pytań, tylko `sealed` do 750)

Jedno zapytanie:
* `think-N`, `terse-N`, `direct-N`: N tokenów z bge-m3 (`full`, `half` = cały albo pół dokumentu), z myśleniem / krótkie kroki / sama odpowiedź
* `qboth-N`, `qbotht-N`: pytanie przed i po fragmentach, krótkie kroki / myślenie; `qfirst-N`: pytanie przed, myślenie (nie biegło)
* `bm-N`: fragmenty z tytułami według BM25
* `lead-N`, `leadt-N`: równe początki wszystkich artykułów, pytanie pominięte; `skim-N`: pół początków, pół BM25
* `flat-N`, `card-N`: początki równe / 3x dłuższe dla artykułów powiązanych z pytaniem
* `flatq-N-M`, `cardq-N-M`: początki + M tokenów według pytania
* `fade-N`, `tele-N`: fragmenty przerzedzane według rangi / bez słów funkcyjnych

Z linią podpytań: `form-N` (bge-m3, podpytania przed i po), `fend`, `ffront`, `sub`, `fin`, `formt` (warianty miejsca i myślenia), `fflat-N`, `fcard-N` (na początkach)

Dwie porcje:
* `hops-N-M`, `hop-N-M`: N z bge-m3, kroki, M dalszych zdań / fragmentów według kroków; `hopsq`, `hopq`: według pytania; `hopb`: całe fragmenty według BM25 na krokach
* `bms-N-M`: pierwsza porcja z BM25; `pick-N-M`: model wskazuje artykuły; `flats`, `cards`, `detour`, `rank-N-M`: pierwsza porcja to początki
* `fsel-N-M`, `rsel-N-M`: podpytania + N z bge-m3 + kroki + M według BM25, bez kwitu / z kwitem. To najbliższe ramię dla przepisu z wyborem według pytania
* `fcards`, `fflats`, `fdetour`, `frank-N-M`: to samo na początkach; `qcards`: bez podpytań; `rcards`, `rflats`, `rqcards`, `rndcards`: z kwitem / losowym stopem

Inne: `veri`, `verlen`, `verrnd`, `amn-700`, `capt-700` (rundy 130, 131); `plant-N` (runda 136, nie biegło).
Ramienia z LOSOWYMI fragmentami w `live.py` NIE MA; losowanie jest w `rnd()` w `scratch/ss/hand.py`.
Analiza: `conf.py` (tabela i różnice), `final.py` (kryteria), `pairs.py`, `r141.py`, `inter.py`, `pool.py`.

**(c) `map2` (LoCoMo, CUAD, `long30/a1`, NarrativeQA, QMSum): NIE BIEGŁO NIC.** Dwa razy przesunięte na koniec kolejki. Gotowe linie: `logs/queue-before137.txt` (LoCoMo 96, CUAD 60, long30 48 pytań; `terse-3000`, `think-3000`, `think-full`). Skrypt nie był uruchomiony, więc zacząć od kilku pytań. Biegła tylko `map1` na STARYM silniku b12444 (96 pytań LongBench, z głowicą): myślenie na 3000 / całości / 2000 / 1000: 0,665 / 0,680 / 0,599 / 0,528 przy 3,1 / 13,1 / 2,9 / 2,3 s. Reguła wobec całego dokumentu na b13793 nie jest więc zmierzona. Nie biegły też: NVFP4 na `a1`, rundy 136 i 140, `think-2000`, `leadt-2000`.

**(d) Reguła (bge-m3) wobec początków i losowych fragmentów**

F1, krótkie kroki bez myślenia, b13793 z głowicą, pytanie tylko po tekście:

| tokeny | bge-m3 minus `lead`, `a1` (300) | `a2` (262) | razem (562) |
|---|---|---|---|
| 3000 | -1,7 [-5,5; +2,4] | -3,6 [-7,9; +0,7] | -2,6 [-5,5; +0,3] |
| 2000 | +0,6 [-3,7; +5,0] | -5,0 [-9,7; -0,5] | -2,0 [-5,1; +1,3] |

Czyli na tych pytaniach wybór według pytania NIE bije początków artykułów. Z myśleniem tej pary nie zmierzono.
Losowe fragmenty: na zestawach `sweetspot` żaden model na nich nie biegł. Jest tylko stary pomiar (b12444, 150 pytań LongBench, sama odpowiedź bez kroków, `output/promptcompress`): bge-m3 minus losowe +15,6 [+7,9; +23,3] przy ćwiartce dokumentu (0,464 / 0,308) i +18,6 [+10,9; +26,4] przy jednej dziesiątej.

Napis odpowiedzi w tekście (offline, 1826 pytań z `a1`, `a2`, `b/a1`, `b/a2`, `sealed`):

| tokeny | bge-m3 minus `lead` | bge-m3 minus losowe | na `sealed`: bge-m3 / `lead` / losowe |
|---|---|---|---|
| 3000 | +0,7 [-1,0; +2,4] | +25,8 [+23,5; +28,2] | 0,895 / 0,902 / 0,653 |
| 2000 | -1,3 [-3,2; +0,7] | +33,0 [+30,4; +35,6] | 0,845 / 0,873 / 0,537 |

Przestroga: remis z początkami to cecha pytań pisanych z pierwszych zdań Wikipedii (mediana miejsca odpowiedzi: ok. 110. znak artykułu). Żeby wybór miał co wygrać, potrzebne są dokumenty z odpowiedzią w głębi tekstu.

## Zmiana strategii (2026-12-29 21:20 UTC, wpis sesji właściciela; sesja agenta zamknięta na polecenie właściciela)
Właściciel odrzucił przepis z rund 130-143 jako metodę: pokazuje początek każdego artykułu z pominięciem pytania, więc omija sweet spot zamiast na nim stać, a działa dzięki temu, że w pytaniach z Wikipedii odpowiedź stoi na początku artykułu.
Zmienione pliki: `CLAUDE.md`, `goal.md`, `.claude/agents/ideator.md`, `miner.md`, `prior-art.md`, `retro.md`, `README.md`, `ideas/sweetspot.md` (nowa sekcja 0 z mapą prac). Część A przeglądu `ideas/review-143.md` jest wpisana do ideatora, część B do `CLAUDE.md`.
Co obowiązuje od rundy 144:
* Metoda to lepszy WYBÓR według pytania tego, co model czyta z długiego dokumentu. Trzy warunki (`CLAUDE.md`, „Built on the sweet spot"): wybór według pytania jest trzonem; każdy test ma dwa ślepe ramiona (`lead` i `random`: ten sam potok, wybór zastąpiony widokiem bez pytania) i kandydat musi pobić oba; wynik liczy się tylko na pracach, gdzie zwykła reguła bije ślepe ramiona o ok. 5 pkt, i na dwóch rodzajach dokumentów.
* Najpierw MAPA: co najmniej cztery prace poza pytaniami wieloetapowymi (NarrativeQA, QMSum, LoCoMo, CUAD, Loghub, `long30`), dla każdej cały dokument, reguła na 3000 / 2000 / 1000 tokenów, BM25, `lead` i `random`, oraz klasa A / B / C. Przed mapą nie rusza żaden ideator i żadna runda.
* Przepis wraca do zwykłej reguły (bge-m3, 3000 tokenów) w najlepszym znanym trybie odpowiedzi. Przepis z rundy 141 jest stałym ramieniem linii wieloetapowej.
* Wszystkie zestawy wieloetapowe są danymi strojeniowymi i klasą C; nie rozstrzygają odbioru ani potwierdzenia.
Stan maszyny: nic nie biegnie (tmux `runner` z pustą kolejką), kontenery `llm` = `stock-b13793`, `embed` = `latest`. Przekazanie poprzedniej sesji (zestawy pytań, ramiona `scratch/ss/live.py`, co nie biegło) jest tuż powyżej. Ramienia `random` w `live.py` nie ma: trzeba je dopisać przed mapą.

# Sesja selekcji (od 2026-12-29 21:15 UTC, limit 2026-12-30 07:15 UTC)

## Pomiar: mapa prac, pierwszy przebieg
Zestawy: `scratch/sel/build.py` -> `datasets/sel/<praca>/{tune,acc1..,sealed}.jsonl`. Dokumenty 9000-37500 tokenów (liczone tokenizerem modelu), żaden dokument nie jest w dwóch zestawach, na `sealed` nie biegło nic.
* `narr`: pełne NarrativeQA (opowiadania i scenariusze, 523 dokumenty, mediana 31 tys. tokenów), do 12 pytań z dokumentu; sealed 660.
* `loogle`: LooGLE shortdep (długie artykuły, dowód podany w zbiorze, 97 dokumentów, 18 tys.); sealed 603.
* `locomo`: rozmowy z wielu sesji (10 rozmów, 22 tys.); sealed 615 z 4 rozmów.
* `cuad`: umowy (154, 15 tys.), odpowiedź = przepisana klauzula; sealed 651.
* `covid`: prace naukowe z COVID-QA (30, 11,5 tys.), bez sealed (452 pytania).
* `longmem`: LongMemEval, stóg skrócony do ok. 20 tys. tokenów z sesjami dowodowymi; 440 pytań, bez sealed.
* `qmsum` (145 pytań, odpowiedź to streszczenie), `long30` (112): na koniec.
Fragmenty ok. 100 słów, linia ponad 130 słów dzielona na zdania; budżet w prawdziwych tokenach (znaki na token zmierzone dla każdej pracy). `lead`: początki artykułów / sesji, w tekstach bez części 10 równych odcinków. Tryb: krótkie kroki, pytanie przed i po.
Skrót offline (300 pytań strojeniowych, udział złotego dowodu w widoku; 3000 tokenów: bge-m3 / BM25 / lead / losowe / sam początek): loogle 0,887 / 0,881 / 0,133 / 0,137 / 0,148; covid 0,957 / 0,950 / 0,337 / 0,347 / 0,670; locomo 0,906 / 0,804 / 0,245 / 0,123 / 0,181; cuad 0,833 / 0,770 / 0,248 / 0,260 / 0,285; longmem 0,627 / 0,620 / 0,407 / 0,380 / 0,213 (w całym 0,667); long30 0,787 / 0,722 / 0,730 / 0,311 / 0,309; narr 0,255 / 0,232 / 0,195 / 0,192 / 0,183 (w całym 0,305, odpowiedzi nie są cytatami). Uwaga: w covid dwie trzecie dowodów leży w pierwszych 3000 tokenach.
**Czego się spodziewam** (z tych udziałów i ze starych wyników): reguła minus lepsze ślepe ramię co najmniej +20 pkt w loogle, locomo, cuad, covid; ok. +5 w narr; reguła wobec całego dokumentu: -3 w narr (stary pomiar 3,1), 0 w loogle i covid, -5 w cuad i locomo (brakuje 17% i 9% dowodu).
Biegnie: tmux `map1b`, `logs/map1b.sh`, log `logs/map1b.log` (kolejność zmieniona o 21:40: cztery prace od razu z całym dokumentem), wiersze `output/explore/sel/map.jsonl` (etykieta praca:tryb:ramię:silnik), silnik `stock-b13793` z głowicą i `--cache-ram 0`. Najpierw tanie ramiona, potem cały dokument z pamięci podręcznej (pytanie tylko po tekście, `tersec`), potem 1000 tokenów ślepych.

Wynik mapy, cztery prace (22:27 UTC, po 150 pytań; F1): cały dokument / reguła 3000 / `lead` / losowe: loogle 0,569 / 0,542 / 0,257 / 0,247; locomo 0,448 / 0,422 / 0,210 / 0,151; cuad 0,651 / 0,641 / 0,345 / 0,361; covid (cały biegnie) / 0,398 / 0,203 / 0,242. Reguła minus lepsze ślepe ramię: +28,5 [+22,2; +34,8], +21,2 [+15,4; +27,0], +28,0 [+22,6; +33,4], +15,6 [+10,8; +20,7]. Wszystkie klasy A: zgodnie z przewidywaniem co do ślepych ramion, w cuad i locomo strata wobec całości mniejsza niż przewidywałem (1,0 i 2,6 zamiast 5). Sweet spot nie był więc tylko cechą Wikipedii.
Offline: publikowany reranker (bge-reranker-v2-m3, kontener `ss-rerank`, port 8104) trzyma na 500 tokenach tyle dowodu, ile bge-m3 na 1000-2000 (loogle 0,89, locomo 0,86, covid 0,87, cuad 0,60). Tokeny potrzebne do pełnego dowodu w jego kolejności: mediana 128-155 (cuad 592), 90. percentyl 595-8558. Reranker z małym stałym budżetem jest więc rywalem, którego trzeba pobić.
Biegnie: tmux `map2` (`logs/map2.sh`, log `logs/map2.log`): `ce-250/500/1000/3000`, `rule-500/1000`, `bm-3000` na czterech pracach, potem `narr` i `longmem`. Ideatorzy `break`, `inversion`, `signal` i górnik (miner) pracują w tle.

## Runda 144: pytanie minus średnie pytanie ruchu (kontrast)
Soczewki `break` i `inversion` niezależnie (ten sam pomysł). Mechanizm: od wektora pytania odejmuje się średni wektor innych pytań tego ruchu (5-30, bez odpowiedzi); fragment dostaje reranker + 40 x podobieństwo do różnicy; składnik jest wyłączony, gdy średni wektor jest krótszy niż 0,7 (pytania nie mają wspólnego szablonu). Fakt: w cuad dowód w 500 / 1000 / 2000 tokenów 0,689 / 0,781 / 0,883 wobec 0,597 / 0,709 / 0,808 dla rerankera (+9,2 [+4,6; +14,3]); w pozostałych trzech pracach zero. Rywal: reranker i bge-m3 na pytaniu z ręcznie obciętym szablonem (`scratch/sel/r144off.py`, biegnie). **Kryterium (z góry):** koniec, gdy obcięty szablon daje przy 500 tokenach co najmniej 0,67 dowodu albo jest w granicach 3 pkt od kontrastu. Osobne sprawdzenie: odejmowanie średniej DOKUMENTU zamiast pytań szkodzi (-10 / -1 / -14 / -6 pkt przy 500), `scratch/sel/cent.py`.

## Runda 145: linia, na którą fragment wskazuje (kotwice)
Soczewki `inversion` i `break` niezależnie. Mechanizm: wybór rerankerem do 500 tokenów; gdy wybrany fragment ma słowo względne w czasie („yesterday", „last Friday"), a linia z datą jego sesji nie weszła, brama dokłada nad nim tę linię (`an`); wariant `rs` dodatkowo rozwiązuje słowo kalendarzem w miejscu („yesterday [= 15 June 2023]"). Fakt: w locomo pytania o czas mają dowód w tekście w 92%, a F1 ok. 0,35-0,40 (cały dokument 0,22); 86% fragmentów nie ma linii sesji. Oś: trafność przy 500 tokenach. Przewidywanie: +3,5 pkt nad `ce-500` (0,448) i nad całym dokumentem (0,448). Rywal: linia sesji nad KAŻDYM fragmentem (`hd`, znane nagłówki fragmentów). Ślepe ramiona: losowe fragmenty z tym samym rozwiązaniem ok. 0,15; `lead` 0,21. Praca: locomo (luka do ślepych +21), druga: longmem.
**Kryteria (z góry):** `rs` albo `an` nad `ce-500` co najmniej +3 z dolnym końcem nad zerem ORAZ nad `hd` z dolnym końcem nad zerem; najpierw 391 pytań strojeniowych (150 widzianych), potem `acc1` (320) raz. Koniec, gdy remis z `hd`.

Wynik rundy 144 (22:55 UTC, offline, 0 min GPU generacji): **odpadła (kontrola).** Dowód w cuad przy 500 / 1000 / 2000 tokenach: kontrast 0,689 / 0,781 / 0,883; pełne pytanie w rerankerze + bge-m3 na samej nazwie klauzuli (ręcznie wycięty szablon) 0,676 / 0,796 / 0,872; różnica +1,4 [-3,4; +6,2], -1,6 [-5,6; +2,4], +1,1 [-2,2; +4,7]. Kontrast to automatyczne czyszczenie pytania z szablonu.

Mapa, reszta liczb (F1): `ce-500` / `ce-1000` / `rule-500` / `rule-1000` / `rule-3000`: loogle 0,563 / 0,566 / 0,536 / 0,547 / 0,542; locomo 0,448 / 0,447 / 0,374 / 0,434 / 0,422; covid 0,438 / 0,414 / 0,420 / 0,432 / 0,398; cuad 0,560 / 0,597 / 0,500 / 0,571 / 0,641. **Dla pytań o pojedynczy fakt 3000 tokenów to za dużo: 500 z rerankera daje co najmniej tyle samo**; w cuad 500 traci 8 pkt [3,9; 12,2].
Nowe prace (dowód zaznaczony w zbiorze jako ciąg wypowiedzi albo sekcja): `meet` (pełny QMSum, pytania szczegółowe, 142 spotkania, 14 tys. tokenów; tune 151, acc1 170, acc2 124, sealed 564) i `gov` (GovReport-QS, raporty GAO/CRS, 971 raportów, 13 tys.; tune 303, acc1-11 po 300, sealed 655).
Miara: odpowiedzi są tam zdaniami i F1 nie odróżnia dobrej od złej (meet: reguła 0,243, losowe 0,215). Dodana ocena treści `scratch/sel/judge.py`: oczekiwana ocena 1-5 z prawdopodobieństw jednego tokenu Qwen3-8B wobec odpowiedzi wzorcowej, skala 0-1; złota wobec siebie 1,000, złota innego pytania 0,172; reguła 0,530, losowe 0,409 (+12,1 [+7,6; +16,4]). Ustalona przed obejrzeniem wyników metody.

## Runda 146: fragment liczy się sam albo ze swoim otoczeniem (skale)
Soczewka `signal` (własna obserwacja sesji głównej: górnik, „brakujący dowód stoi obok trafionych", i nowa praca z dowodem blokowym). Mechanizm: punktacja fragmentów wzdłuż dokumentu wygładzana oknami 0 / ±2 / ±4 fragmentów; każda skala standaryzowana w obrębie dokumentu; fragment dostaje największą z ocen (skale szersze minus 0,125 / 0,25); wybór jak w regule. Bez dodatkowych wywołań modelu. Wybiera: podobieństwo do pytania; nasze: to, że skale konkurują o każdy fragment, więc jeden selektor obsługuje fakt punktowy i blok rozmowy. Offline (150 pytań na pracę, dowód w tekście przy 1000 / 3000 tokenach, średnio po 6 pracach): reranker 0,665 / 0,779, sąsiedzi ±1 0,674 / 0,811, fuzja rang okien 0,634 / 0,809, segmenty (RSE, dsRAG) 0,668 / 0,788, skale 0,694 / 0,825; w meet 0,467 / 0,730 wobec 0,355 / 0,546 rerankera i 0,528 reguły; w pracach z faktem punktowym bez strat (co najwyżej -1 pkt). Dobór 0,25 i okien na tych samych pytaniach.
Oś: trafność przy tej samej liczbie tokenów na pracach z dowodem blokowym (meet, gov) bez straty na pozostałych. Rywale: `win2` (stałe okno), sąsiedzi ±1 / ±2 (small-to-big), RSE. Ślepe: `lead`, losowe. Wpada w ścianę „napis obecny to nie odpowiedź przeczytana" (runda 132): dlatego liczy się tylko wynik odpowiedzi.
**Kryteria (z góry, na ocenie sędziego):** w meet i gov skale minus reguła przy 3000 tokenach co najmniej +3 pkt z dolnym końcem nad zerem; koniec, gdy w obu pracach górny koniec różnicy jest poniżej +3 albo gdy cały dokument nie jest lepszy od reguły (brak miejsca).

## Runda 147: zalążki (stubs)
Soczewka `wild` (druga partia). Mechanizm: jednostki (wypowiedzi, zdania ok. 40 słów) ustawia reranker (pół oceny własnej, pół oceny fragmentu); model dostaje tylko PIERWSZE 15 SŁÓW każdej, ponumerowane, do 500 tokenów (ok. 26 jednostek zamiast 10); pisze numery; brama rozwija wskazane: w umowach rozwinięty tekst JEST odpowiedzią, w rozmowach całe wypowiedzi z datą sesji są doklejane i model odpowiada. Wybiera: reranker na całych jednostkach, potem 8B na zalążkach; pytanie wchodzi dwa razy. Nasze: jednostka ma dwa rozmiary: oceniana i czytana w całości, a z budżetu płaci tylko początkiem. Fakt offline przy 500 tokenach (jednostka z dowodem jest pokazana): cuad 0,784 wobec 0,597 (`ce-500`) i 0,648 (całe jednostki), locomo 0,924 wobec 0,862 i 0,865.
Ściana: obecny początek to nie przeczytana treść (r48, r132). Rywal: te same jednostki w całości, ponumerowane, z tym samym wskazywaniem (`st-500-999`, `st-1000-999`). Ślepe: zalążki losowe i z początków części (dowód 0,10 / 0,11 w cuad, 0,04 / 0,02 w locomo).
**Przewidywanie:** cuad +6 F1 nad `ce-500` (0,560) w nie dłuższym czasie, +4 nad całymi jednostkami; locomo +2,5 nad `ce-500` (0,448) przy 1,15x czasu. **Kryteria (z góry), najpierw 150 pytań strojeniowych:** koniec, gdy w cuad zalążki nie biją `st-500-999` o 3 pkt; dalej na `acc1` tylko, gdy dolny koniec nad zerem wobec `st-500-999` i `ce-500` w cuad i różnica w locomo nie jest ujemna.
Kolejka: tmux `map5` (`logs/map5.sh`, log `logs/map5.log`): `stub.py` cuad i locomo -> `output/explore/sel/stub.jsonl`; runda 145 (`r145.jsonl`, dodane ramiona z pojedynczymi wypowiedziami `ln-500`, `ln-1000`); `ce-3000` cuad; mapa longmem i narr; `ce-500/1000` meet i gov.

Uwaga do czasów (00:28 UTC): kolejka `map5` biegła w trzech kopiach naraz (sesja tmux zabita, `nohup` nie), więc `s_per_q` wszystkich wierszy z 23:26-00:28 jest nieważne; F1 bez zmian (te same zapytania). Od teraz jedna kolejka z blokadą: tmux `sq`, `logs/sq.sh`, linie w `logs/sq.txt`, log `logs/sq.log`.

Wynik rundy 147 (150 pytań): **odpadła (gorzej).** cuad: zalążki 0,459, całe jednostki 0,504 / 0,499 (500 / 1000), wobec 0,560 `ce-500` (-9,7 [-14,4; -5,2]) i -4,1 [-8,2; -0,1] wobec całych jednostek; locomo 0,414 wobec 0,448 (-3,5 [-9,1; +2,0]). Z pokazanego dowodu (0,78) model wskazuje 0,61 i podaje 5,6 jednostek zamiast 1-2.

Wynik rundy 145 (391 pytań strojeniowych locomo, 500 tokenów rerankera; F1): bez nagłówka 0,446; linia sesji nad każdym fragmentem (`hd`, znane) 0,501, **+5,5 [+3,2; +7,8]**, w pytaniach „kiedy" +16,2 [+10,2; +22,5]; kotwice tylko przy słowach względnych (`an`) 0,500, -0,1 [-1,7; +1,5] wobec `hd`; data rozwiązana w miejscu (`rs`) 0,514, +1,3 [-1,0; +3,6] wobec `hd`, w pytaniach „kiedy" (85) +9,9 [+1,7; +18,0]; pojedyncze wypowiedzi (`ln-500-rs`) 0,519, +0,5 [-2,1; +3,1] wobec `rs`; 1000 tokenów 0,495; losowe fragmenty z datami 0,085. **Odpadła (kontrola)**: kryterium żądało dolnego końca nad zerem wobec `hd` na całej pracy. Nagłówek sesji wchodzi do linii stałych ramion: rozmowy 0,50 przy 500 tokenach wobec 0,42 reguły i 0,45 całego dokumentu.

## Runda 148: kanał adresu
Soczewka `break` (druga partia). Mechanizm: jednostką jest linia; dziedziczy adres obowiązujący nad nią (mówca, nagłówek klauzuli); punktacja = reranker (pół linia, pół fragment) + 2 x udział słów adresu w pytaniu. Dowód przy 500 tokenach: cuad 0,597 (fragmenty) / 0,642 (linie) / 0,684, locomo 0,862 / 0,861 / 0,878. Rywal: adres wpisany przed linię, zanim przeczyta ją reranker (publikowane nagłówki fragmentów): cuad 0,675, locomo 0,881. Adres osobno minus rywal: cuad +0,9 [-1,8; +3,8] przy 500 i +2,1 [-0,1; +4,7] przy 1000, locomo -0,3 [-2,2; +1,2]. **Odpadła offline (kontrola).** Linie z nagłówkiem w rerankerze (`hl-500-h`) wchodzą do sprawdzenia jako stałe ramię.

## Mapa, dalszy ciąg (01:25 UTC, 2026-12-30)
| praca | cały | reguła 3000 | lead / losowe 3000 | ce-500 / ce-3000 | klasa |
|---|---|---|---|---|---|
| `meet` (sędzia) | 0,562 | 0,530 (1000: 0,495) | 0,409 / 0,409 | - | A, +12,1 [+8,1; +16,1] |
| `gov` (F1) | 0,326 | 0,314 (1000: 0,316) | 0,294 / 0,268 | - | sędzia jeszcze nie liczony |
| `longmem` (F1) | czeka | 0,546 | 0,277 / 0,208 | 0,554 / 0,558 | +26,9 [+18,7; +35,0] |
| `ldep` (nowa) | 0,393 | 0,361 | 0,284 / 0,258 | biegnie | A, +7,7 [+2,2; +13,1]; cały minus reguła +3,2 [-2,7; +9,3] |

`ldep` = LooGLE longdep_qa: pytania, których dowód to 2-7 kawałków w różnych miejscach (kolejność zdarzeń, porównania, liczby, przyczyny); 93 dokumenty, 26 tys. tokenów, 724 pytania: tune 183, acc1 193, sealed 348 (mniej niż 600, tyle jest w zbiorze). Dowód w 3000 tokenów: bge-m3 0,65, BM25 0,58, reranker 0,67, fuzja 0,70. Ocena: kolejność i wybór co do cyfry, reszta F1.

Martwe offline: liczba tokenów na pytanie z punktacji przed czytaniem (masa prawdopodobieństwa rerankera, spadek punktacji bge-m3): przy tej samej średniej liczbie tokenów gorzej od stałego budżetu w większości z 6 prac (-1 do -17 pkt dowodu), bo brakujący dowód leży głęboko w rankingu (`scratch/sel/nuc.py`). Zapytania cząstkowe napisane przez 8B z własnymi miejscami w budżecie pomagają tylko pytaniom o kolejność (0,75 -> 0,85 przy 1000 tokenów), nie wolnym (`scratch/sel/sub.py`).
Kolejny pomiar: ramię `gold-N` (fragmenty ze złotym dowodem pierwsze, reszta z rerankera) na cuad, locomo, ldep, loogle: sufit każdego selektora. Spodziewam się: cuad ok. 0,72 przy 1000, locomo ok. 0,49, loogle ok. 0,60, ldep ok. 0,50.

Sufit wyboru (`gold-500`: złote fragmenty pierwsze, reszta z rerankera; 150 pytań): cuad 0,711, **+15,1 [+11,1; +19,4] nad `ce-500`** i więcej niż cały dokument (0,651); locomo +3,1 [+1,5; +5,0]; loogle +2,5 [+0,9; +4,7]; ldep `gold-1000` 0,402 wobec `ce-1000` 0,354 i całego 0,393. Miejsce powyżej 8 pkt dla samego wyboru jest tylko w umowach.

## Runda 149: piętra (większy budżet = więcej osobnych krótkich widoków)
Soczewka `result`/własna (z obserwacji partii `break` 2: udział klauzul obecnych w tekście, które model cytuje, spada z 0,84-0,98 przy 500 tokenach do 0,33-0,60 przy całej umowie). Mechanizm: ranking (najlepszy znany dla pracy) dzieli się na piętra po 500 tokenów; każde piętro czytane jest OSOBNO, z wolno-odpowiedzieć-„none"; albo wszystkie naraz i łączenie, albo po kolei: następne piętro tylko po „none". Wybiera: ranking według pytania i odmowa czytającego na czystym widoku. Rywal: jeden widok tej samej sumy tokenów (`one-1000-1`, `one-1500-1`); doklejanie zamiast nowego widoku (r8, TASR). Ściana 3 (model nie wie, kiedy przestać) zmierzona na pytaniach wieloetapowych; tu dowód jest jednym kawałkiem albo zbiorem niezależnych.
**Kryteria (z góry):** na 150 pytaniach strojeniowych cuad: czytanie po kolei nad jednym widokiem o tym samym średnim czasie co najmniej +3 pkt z dolnym końcem nad zerem; w loogle i locomo nie gorsze niż `ce-500` o więcej niż 1 pkt punktowo. Trzy piętra są zapisane w jednym biegu, reguły odtwarzane.

## Runda 150: pytanie jest zbiorem części, fragment wart tyle co jego najlepsza część
Soczewka własna (z odczytu 30% braków w cuad: pytania są alternatywami, „... lub ... lub ...", a w ldep listą zdarzeń; całe pytanie naraz rozmywa podobieństwo). Mechanizm: pytanie dzieli się regułą, bez modelu, na zdania, punkty listy i alternatywy; każda część daje ranking (bge-m3 + BM25) standaryzowany w obrębie dokumentu; fragment dostaje NAJWIĘKSZĄ ocenę (nie średnią), plus ocenę rerankera całego pytania. Offline (dowód przy 500 / 1000 tokenach, reranker -> reranker + części): cuad 0,597 / 0,709 -> 0,673 / 0,763; ldep 0,399 / 0,485 -> 0,443 / 0,557; loogle, longmem bez zmian; locomo i covid -3 przy 500 (szkodzi sama domieszka bge-m3 + BM25, nie części). Bez rerankera: cuad 0,537 -> 0,636, ldep przy 1000 0,499 -> 0,528, reszta bez strat.
Rywale: całe pytanie w tej samej fuzji (cuad 0,618 / 0,729, ldep 0,423 / 0,529); zapytania cząstkowe pisane przez 8B (ldep 0,554 przy 1000, +0,7 s... czas wywołania); ręcznie wycięta nazwa klauzuli. Na najlepszym rankingu liniowym (0,691 / 0,757): z częściami 0,729 / 0,783, z nazwą wyciętą ręcznie 0,682 / 0,799.
**Kryteria (z góry):** F1 na pytaniach strojeniowych cuad (150) i ldep (170), 500 i 1000 tokenów: ramię z częściami minus to samo ramię z całym pytaniem w tej samej fuzji co najmniej +3 z dolnym końcem nad zerem w jednej pracy i dodatnie w drugiej; dopiero wtedy `acc1` obu. Koniec, gdy w cuad różnica jest poniżej +1.

## Pomiar: zegar selektorów (02:09 UTC, nic innego na GPU, 12 naraz, 96 pytań, dwa powtórzenia zgodne do 1%)
Sekundy serwera na pytanie, cuad / locomo: osadzenie zimnego dokumentu 0,57 / 0,78; reranker na 20 fragmentach z BM25 0,124 / 0,094, na 30 0,186 / 0,144; na liniach tych fragmentów 0,169 / 0,141 (20), 0,257 (30); na wszystkich fragmentach 0,81. Odpowiedź przy 500 tokenach 0,50 (cuad, 180 pisanych tokenów) / 0,29 (locomo). Reguła płaci 0,42-0,78 s za samo osadzenie i 1,15-1,47 s za odpowiedź.

## Runda 151: wiersz sędziego na linię (z partii `engine`)
Mechanizm: w jednym przebiegu rerankera po fragmencie dodatkowy znacznik `<s>` na linię z maską „pytanie + ta linia", więc oceny linii bez drugiego przebiegu. Granica przed łatką: drugi przebieg to 0,14-0,17 s, ale w cuad można opuścić PIERWSZY (linie prosto z BM25: dowód 0,692 wobec 0,684), a w locomo linie nie poprawiają odpowiedzi (0,496 wobec 0,501, runda 145), więc można opuścić drugi. Zysk nad najlepszym stałym ramieniem ok. 0,045 z 0,67 s (7%) w cuad i 0 w locomo. **Odpadła offline (mały zysk).**

Wyniki rund 146, 149, 150 (tuning, b13793, `head0`): 146 skale: meet 0,543 wobec 0,530 reguły (+1,3 [-1,3; +4,1], cały 0,562): **odpadła (brak miejsca)**. 149 piętra: cuad po kolei 0,607, jeden widok 1000 / 1500 tokenów 0,622 / 0,658: **odpadła (gorzej)**; „none" nigdy nie pada, gdy dowód jest, ale łapie tylko 23% pustych widoków. 150 części pytania: cuad +1,9 [-0,9; +4,7] przy 500 i +1,2 [-1,0; +3,7] przy 1000 wobec całego pytania w tej samej fuzji, ldep +1,5 [-2,0; +5,3]: **odpadła (mały zysk)**.
Myślenie w `ldep`: złote fragmenty (1000 tokenów) 0,437, reguła 3000 0,363: jedyne miejsce ok. 7 pkt poza umowami, przy 930-1100 pisanych tokenach.
Bardzo długie dokumenty (`longxl`: pełny stóg LongMemEval, 106 tys. tokenów, 947 fragmentów; tune 100, acc1-2 po 170): napis odpowiedzi w 500 / 1000 / 3000 tokenów bge-m3 0,53 / 0,73 / 0,87 (ten sam zbiór skrócony do 20 tys.: 0,67 / 0,78 / 0,91).

# Status po 151 rundach (2026-12-30 02:40 UTC)

Rundy tej sesji: 144-151 (8 zamkniętych): 0 zajętych, 8 odpadło, 0 przyjętych. Zajęte łącznie 75, odpadłe łącznie 71.
Lejek soczewek od 144 (wzięte / sprawdzone w druku / z testem odpowiedzi / przeszły; minuty GPU): break 2/0/0/0 (0), inversion 1/0/1/0 (25), signal 2/0/2/0 (55), wild 1/0/1/0 (12), engine 1/0/0/0 (0), result 1/0/1/0 (15). Przyczyny: kontrola 3, gorzej 2, mały zysk 2, brak miejsca 1. Sprawdzenia w druku nie było, bo nic nie przeszło testu.
**Mapa: osiem prac, siedem klasy A** (loogle, locomo, cuad, covid, meet, ldep, longmem wobec ślepych ramion +8 do +28 pkt), gov czeka na sędziego, narr w kolejce. Klasy B nie ma: cały dokument jest lepszy od reguły o 1-3 pkt. Sweet spot trzyma poza Wikipedią i trzyma go właśnie wybór według pytania.
**Nowe fakty o regule:** pytaniu o jeden fakt wystarcza 500 tokenów z publikowanego rerankera; sam nagłówek sesji przy fragmencie daje w rozmowach +5,5 [+3,2; +7,8]; w umowach linie z nagłówkiem klauzuli przy 1500 tokenach 0,658 = cała umowa 0,651. Sufit idealnego wyboru nad `ce-500`: cuad +15, ldep ok. +5, locomo +3, loogle +2,5.
Przepis: reguła (bez zmian). Najlepsza konfiguracja ze znanych części: BM25 -> reranker na 20-30 fragmentach -> 500 tokenów (umowy 1500) z nagłówkiem -> krótkie kroki; na danych strojeniowych nad regułą: loogle +5,5 [+0,8; +10,2], locomo ok. +8, cuad +1,7 przy ok. 0,3-0,6x czasu odpowiedzi i bez osadzania dokumentu.
Obserwacje: 5 nowych, 1 użyta wprost (145), 2 pośrednio. Dochodzeń: 0. Kontynuacji: 0.
Cztery sygnały: (1) przyjęte 0; (2) testów własnego elementu wyraźnie nad zerem 0; (3) elementów własnych 0; (4) najlepszy trop: data rozwiązana w miejscu w pytaniach „kiedy" +9,9 [+1,7; +18,0] (85 pytań), na całej pracy +1,3 [-1,0; +3,6].

## Runda 152: pewność selektora ustala, kto odpowiada
Soczewki `wild` („The sure selector answers itself") i `break` („One scale for the amount"), trzecia partia; złożenie sesji głównej. Mechanizm: BM25 (najlepsza część pytania, za darmo) -> linie ok. 40 słów z 30 fragmentów z nagłówkiem -> JEDEN przebieg rerankera. Dwie liczby z tego rankingu decydują: gdy pierwsza linia wyprzedza czwartą o więcej niż próg, brama oddaje tę linię jako odpowiedź i 8B nie jest wołany; w przeciwnym razie 8B czyta 500 tokenów, gdy najlepsza ocena jest wysoka, a 1500, gdy niska. Wybiera: reranker na parze pytanie-linia; pytanie wchodzi raz. Nasze: jedna skala pewności selektora rozdziela pracę między „nic", 500 i 1500 tokenów; na górze skali wybrany tekst jest odpowiedzią.
Fakt (150 pytań strojeniowych, zapisane odpowiedzi, droższy ranking): cuad margines > 3,5 (22%): linia 0,776, piszący 0,804; cała polityka 0,644 przy 0,77 s wobec 0,622 przy 0,87 s (1000 tokenów) i 0,658 przy 1,01 s (1500): -1,4 [-3,9; +0,8] przy 0,76x czasu. gov (ocena treści): przy 12-21% oddanych różnica +0,7 do -1,1. Uwaga: w loogle linia zamiast odpowiedzi traci (ocena 0,90 wobec 0,98), w covid remis (0,92 wobec 0,92).
Oś: czas całego serwera (selektor + odpowiedź) przy równej trafności. Ściana 3 (routery umierają na pełnej linii): tu sygnał nie mówi, że pytanie jest trudne, tylko że selekcja jest skończona. Rywale: stałe budżety 500 / 1000 / 1500 na tym samym rankingu; losowe oddawanie linii w tym samym udziale; sam próg budżetu bez oddawania linii i samo oddawanie bez progu (po jednej części mniej). Ślepe: ranking losowy i `lead` w tym samym potoku.
**Miara (ustalona teraz):** cuad F1, gov ocena sędziego (tak jak zapisano dla prac z odpowiedzią zdaniową), F1 obok. **Kryteria:** progi wspólne dla obu prac, wybrane na strojeniowych (cuad 313, gov 303); na `acc1` obu: (a) trafność w granicach 3 pkt od najlepszego stałego budżetu (cały przedział nad -3) przy co najmniej 15% krótszym czasie całkowitym na zegarze, (b) nad mieszanką stałych ramion o tym samym czasie z dolnym końcem nad zerem w cuad, (c) nad losowym oddawaniem linii w tym samym udziale z dolnym końcem nad zerem w obu, (d) nad oboma ślepymi. Koniec, gdy na strojeniowych nie ma progu, który spełnia (a) punktowo w obu.
Biegnie: `sq` -> `sure.py cuad/gov tune` (`output/explore/sel/sure.jsonl`).

Wynik rundy 152 na strojeniowych (cuad 313, gov 303; odtworzenie na zegarowanych ramionach `w-500/1000/1500`, selektor 0,26 / 0,21 s wliczony): stałe ramiona cuad 0,534 / 0,580 / 0,595 przy 0,72 / 0,90 / 1,08 s; gov (ocena) 0,657 / 0,686 / 0,697 przy 0,62 / 0,79 / 0,96 s. Polityka przy progach 5 / 0: cuad 0,588 przy 0,84 s, -0,7 [-2,2; +0,9] wobec 1500 tokenów przy 0,78x czasu i **+2,3 [+0,5; +4,1] nad najlepszą mieszanką stałych ramion o tym samym czasie**; gov -3,2 [-5,2; -1,3] i -0,4 [-1,9; +1,0]: nic. **Odpadła jako metoda na dwóch pracach (gov bez zysku)**. Przyczyna leży w dziedzinie, nie w sygnale: w raportach odpowiedź jest zdaniem ułożonym przez człowieka, a nie miejscem w dokumencie (linia 0,73, piszący 0,81 tam, gdzie margines duży). Literatura: NARROW (RePAQ 2102.07033 oddaje pierwszą odpowiedź rankingu powyżej progu i cofa się do generatora; Adaptive-k 2506.08479; wolne: jedna skala z trzema poziomami i progami wspólnymi dla rodzajów dokumentów).

## Runda 153: pewność selektora ustala, kto cytuje (po 152)
Kontynuacja (soczewka `result`). Zmiana usuwająca przyczynę: zakres zadania to CYTOWANIE miejsca, które odpowiada (umowa: klauzula; artykuł: zdania dowodu; rozmowa: wypowiedź). Dwie nowe prace z tych samych dokumentów i podziałów: `logq` (LooGLE, złoto = dowód zaznaczony w zbiorze; tune 284, acc1-3 294 / 304 / 200, sealed 580) i `locq` (LoCoMo, złoto = wypowiedzi dowodu; tune 388, acc1-2 320 / 153, sealed 612); `scratch/sel/mkq.py`. Miara: F1 słów wobec złotego cytatu, jak w cuad. Znane przed biegiem modelu: sama pierwsza linia rankingu F1 0,690 (logq) i 0,578 (locq), w 30% o największym marginesie 0,84 i 0,80.
Mechanizm jak w 152 (jeden przebieg rerankera, margines pierwszej linii nad czwartą, najlepsza ocena; linia / 500 / 1500 tokenów). Rywale: stałe 500 / 1000 / 1500, zawsze linia, ich mieszanki o równym czasie; losowe oddawanie w tym samym udziale (= mieszanka z linią); jedna połówka polityki bez drugiej; RePAQ: próg na samej najlepszej ocenie zamiast marginesu.
**Przewidywanie:** oddanych bez 8B 30-60% w logq, 20-35% w locq, 15% w cuad; czas całkowity 0,5-0,7x najlepszego stałego ramienia w logq i locq, 0,8x w cuad, przy trafności w granicach 2 pkt.
**Kryteria (z góry):** jedna para progów dla wszystkich trzech prac, wybrana na strojeniowych. Na `acc1` każdej: (a) cały przedział różnicy do najdokładniejszego stałego ramienia nad -3 przy czasie całkowitym krótszym o co najmniej 15%; (b) nad najlepszą mieszanką stałych ramion (z „zawsze linia") o tym samym czasie z dolnym końcem nad zerem; (c) nad oboma ślepymi. Przyjęcie, gdy (a)-(c) w co najmniej dwóch pracach o różnych dokumentach, w tym jednej poza umowami. Najpierw mapa nowych prac: reguła musi bić oba ślepe o 5 pkt.

Strojenie rundy 153 (03:50 UTC; cuad 313, logq 284, locq 320; F1 cytatu; sekundy z selektorem): stałe ramiona 500 / 1000 / 1500 / „zawsze linia": cuad 0,534 / 0,580 / 0,595 / 0,403 (0,72 / 0,90 / 1,08 / 0,26 s); logq 0,684 / 0,710 / 0,719 / 0,690 (0,55 / 0,70 / 0,85 / 0,21 s); locq 0,509 / 0,523 / 0,526 / 0,578 (0,63 / 0,82 / 0,98 / 0,24 s). **W rozmowach linia selektora bije 8B czytający 500-1500 tokenów o 5 pkt**, więc polityka nie ma tam czego zyskać nad „zawsze linia" (nie wchodzi do odbioru).
Nastawa zamrożona (najgorsza z dwóch prac, 288 kombinacji): sygnał g = (pierwsza - czwarta ocena) + 0,25 x pierwsza; g > 8: linia; g > 0: 1000 tokenów; inaczej 1500. Na strojeniowych: cuad 0,585 przy 0,80x czasu ramienia 1500 (-1,0 [-2,7; +0,5]), nad mieszanką +1,3 [+0,2; +2,2]; logq 0,717 przy 0,56x (-0,1 [-3,1; +3,0]), nad mieszanką +1,6 [-1,0; +4,0]. Na połówkach zysk nad mieszanką kurczy się do +0,5-1,8, więc odbiór musi być duży.
**Odbiór (kryteria (a)-(c) z wpisu rundy, zmienione tylko w górę liczby pytań, przed biegiem): `acc1` + `acc2` razem, cuad 610, logq 598.** Ślepe: te same decyzje, ale linia i widok z rankingu losowego / `lead`. Biegnie w `sq`.

Wynik odbioru rundy 153 (`acc1`+`acc2`, nastawa zamrożona, 04:35 UTC):
| | cuad (610 pytań, 52 umowy) | logq (598 pytań, 35 artykułów) |
|---|---|---|
| polityka | 0,579 przy 0,86 s (0,82x) | 0,719 przy 0,44 s (0,53x) |
| 500 / 1000 / 1500 tokenów / zawsze linia | 0,553 / 0,573 / 0,594 / 0,453 (0,71 / 0,87 / 1,05 / 0,26 s) | 0,731 / 0,732 / 0,722 / 0,703 (0,55 / 0,68 / 0,84 / 0,21 s) |
| (a) wobec najdokładniejszego stałego | -1,5 [-2,9; -0,0] tak | -1,3 [-2,8; +0,3] tak |
| (b) nad mieszanką o równym czasie | **+0,7 [+0,2; +1,4]** tak | **-0,3 [-2,1; +1,4] nie** |
| linie wybrane samą najlepszą oceną (RePAQ) | 0,580 | 0,741, polityka -2,1 [-3,6; -0,8] |

**Odpadła (kontrola).** Zysk ze strojenia (+1,6) zniknął, a znany próg na samej najlepszej ocenie jest w artykułach lepszy od naszego marginesu. Co zostaje dla artykułu: w zadaniach cytowania 500 tokenów albo sama linia wystarczają (0,70-0,73 przy 0,21-0,55 s wobec 0,711 przy 1,21 s + osadzenie dla reguły). `sealed` nietknięte.

## Runda 154: czyje słowa (półka mówiącego)
Soczewka `stack` (trzecia partia). Praca: rozmowy z asystentem (`longmem`, klasa A, luka do ślepych +27; `longxl`, ten sam rodzaj, 106 tys. tokenów). Mechanizm: pytanie mówi, czyich słów szukać: domyślnie tylko wypowiedzi użytkownika (13% znaków rozmowy), a gdy pyta o słowa asystenta („you recommended", „remind me"), zwykłe fragmenty. BM25 na tych jednostkach -> reranker na 40 -> 500 tokenów z datą sesji. Fakt offline: dowód (zaznaczone wypowiedzi) przy 500 tokenach 0,912 wobec 0,823 dla linii obu mówców i 0,724 dla fragmentów. Rywal: linie obu mówców tym samym torem (`ln`). Ślepe: losowe i pierwsze wypowiedzi użytkownika. Ściana (a): dowód to nie odpowiedź; tu w wierszach `ce-500` F1 0,73 z całym dowodem i 0,34 z częścią.
**Przewidywanie:** +3 F1 nad `ln-500`, +6 nad fragmentami. **Kryteria (z góry), 150 pytań strojeniowych:** koniec, gdy `sh-500` minus `ln-500` poniżej +2; dalej na `acc1` (290) wymaga dolnego końca nad zerem wobec `ln-500`. Ograniczenie znane z góry: jeden rodzaj dokumentów.

Wynik testu rundy 154 (150 pytań strojeniowych, F1, 500 tokenów): półka z drogowskazem 0,664; linie obu mówców 0,583 (**+8,0 [+2,1; +13,8]**), 1000 tokenów linii 0,619 (+4,5 [-1,5; +10,5]); same wypowiedzi użytkownika bez drogowskazu 0,591 (+7,3 [+3,0; +12,1]); fragmenty 0,532 (+13,2); reguła 3000 0,546 (+11,8 [+5,8; +17,7]); ślepe 0,121 i 0,224. `longxl` (106 tys. tokenów, te same pytania częściowo, 100): 0,639 wobec 0,560 (+7,9 [+1,8; +14,4]). Zysk siedzi w pytaniach o wiele sesji.
Czy przenosi się na inne rozmowy (osoba nazwana w pytaniu trzyma odpowiedź; `scratch/sel/holder.py`): spotkania (57 pytań z nazwanym mówcą, ocena) 0,547 wobec 0,536 (+1,1 [-4,7; +6,7]); rozmowy ludzi (locomo, 386) 0,451 wobec 0,454 (-0,3 [-2,7; +2,0]). **Nie przenosi się**: tam nazwisko stoi przed linią i reranker go używa. W rozmowach z asystentem pytanie mówi „ja", a długie odpowiedzi asystenta powtarzają jego słowa.
**Odbiór na `longmem` acc1 (290 pytań, żadne ramię tam nie biegło), kryteria z góry:** `sh-500` nad `ln-500` z dolnym końcem nad zerem, nad oboma ślepymi, nad regułą i nad `us-500`; wobec `ln-1000` nie gorsza (nad -3). Przejście = wejście do przepisu z ograniczeniem „rozmowy z asystentem".

Literatura do rundy 154: **TAKEN** (MemPalace `hybrid_v2/v4`: ten sam drogowskaz po słowach „you recommended / remind me" i szukanie tylko w wypowiedziach użytkownika w pozostałych; LongMemEval indeksuje tylko użytkownika, `--useronly`; też 2604.02431, 2603.16496). Runda 154 daje więc stałe ramię, nie element własny. Odbiór na `acc1` biegnie dalej, bo ramię ma wejść do linii z liczbą na nowych pytaniach.

## Runda 155: odstępy między wybranymi fragmentami
Soczewka `stack` (trzecia partia, „Gaps between the chosen") i ślad z rundy 145. Mechanizm: wybór bez zmian (półka / reranker, 500 tokenów); nad każdym wybranym fragmentem brama dopisuje policzone przez siebie relacje: ile dni przed pytaniem i ile dni po poprzednim WYBRANYM fragmencie (`gp`), słowa względne rozwiązane w miejscu (`rs`), oba (`gr`). Selektor: jak w ramieniu bazowym; relacje istnieją tylko między tym, co wybrano. Fakt: w pytaniach o odstęp czasu (31 ze 150) z całym dowodem w tekście liczba jest poprawna w 0,44-0,60; runda 145: +9,9 [+1,7; +18,0] w pytaniach „kiedy". Rywal: sama linia z datą (`pl`). Ślepe: relacje między losowymi fragmentami nic nie mówią (ok. 0,12).
**Przewidywanie:** longmem +4 na całości (temporal 0,50 -> 0,65), locomo +1,5. **Kryteria (z góry):** `gr` minus `pl` co najmniej +2 z dolnym końcem nad zerem na longmem (150 strojeniowych, potem 290) i dodatnia w locomo; koniec, gdy na 150 poniżej +1.

Odbiór rundy 154 (`longmem` acc1, 290 nowych pytań, F1): półka 0,617; linie obu mówców 500 / 1000 tokenów 0,591 / 0,574 (**+2,7 [-1,1; +6,5]**, +4,3 [+0,6; +8,0]); bez drogowskazu 0,562 (+5,6 [+2,6; +8,7]); fragmenty 0,555 (+6,2 [+2,5; +10,0]); losowe 0,149 (134 pytania w chwili odczytu, +47,5). Dolny koniec wobec `ln-500` nie jest nad zerem: **kryterium odbioru niespełnione, a technika jest publikowana (TAKEN)**. Zostaje stałym ramieniem rozmów z asystentem (najlepsze punktowo na obu zbiorach). Zysk strojeniowy +8,0 skurczył się do +2,7.

Wynik rundy 155 (longmem, 150): `pl` 0,678; odstępy 0,680 (+0,2 [-3,3; +3,5], pytania o czas -3,8); daty w miejscu 0,656 (-2,2 [-4,9; +0,4], pytania o czas **-6,6 [-13,2; -1,3]**); oba 0,669 (-0,9 [-4,6; +2,9]). **Odpadła (gorzej)**. Ślad z rundy 145 nie przenosi się na rozmowy z asystentem.

## Pomiar: konfiguracja ze znanych części wobec reguły na nowych pytaniach
Zestawy `acc1` prac loogle (301), locomo (320), cuad (304; ramiona `w-*` już są). Konfiguracja: BM25 -> jeden przebieg rerankera po liniach 30 fragmentów -> 500 tokenów (cuad 1500) z nagłówkiem -> krótkie kroki z „none". Reguła: bge-m3, 3000 tokenów, ten sam tryb. Spodziewam się (ze strojeniowych): loogle +3 do +5 przy ok. 0,35x czasu odpowiedzi, locomo +7, cuad 0; czas całkowity z osadzeniem 0,3x / 0,3x / 0,5x. To nie jest runda.

## Runda 156: ranking pisze uzasadnienie
Soczewka `inversion` (czwarta partia). Założenie reguły, które odpada: ranking służy tylko do wyboru i jest zapominany, gdy fragmenty staną w kolejności dokumentu, więc model ok. 50 tokenów szuka miejsca od nowa. Mechanizm: brama sama wypełnia linię `Reasoning:` nagłówkiem i pierwszymi słowami dwóch najlepszych linii rankingu, model pisze tylko cytat. Selektor: BM25 -> reranker na liniach (`lrk`), 500 tokenów. Prace: cuad (313) i logq (284), zadania cytowania. Rywal: brak uzasadnienia (`di`, ten sam czas). Ślepe w elemencie: dwie losowe linie widoku w uzasadnieniu (`fr`).
**Przewidywanie:** czas całkowity -8 do -11% (cuad 0,72 -> 0,65 s), F1 w granicach 2 pkt od `w-500` (0,534 / 0,684), nad `di` +2. **Kryteria (z góry):** nad `di` i nad `fr` z dolnym końcem nad zerem w co najmniej jednej pracy i dodatnio w drugiej, wobec `w-500` cały przedział nad -3; koniec, gdy `di` remisuje. Zysk czasu poniżej wskazówki (15%), więc liczy się tylko, jeśli trafność wzrośnie.

## Runda 157: znaleziony po otoczeniu, oceniony sam
Soczewka `break` (czwarta partia). Mechanizm: darmowy pierwszy etap szuka LINII po BM25 jej okna (±3 linie, ta sama sesja) plus jej własnego; 80 najlepszych linii idzie do rerankera pojedynczo, z nagłówkiem; 500 tokenów. Tekst, po którym linia jest znaleziona, różni się od tekstu, po którym jest oceniona. Rywal: linie z najlepszych fragmentów BM25 (fragment też jest oknem), ta sama liczba linii. Dowód przy 500 tokenach (150-200 pytań strojeniowych): cuad 0,672 wobec 0,644 (+2,8 [-0,1; +6,1]), loogle 0,840 wobec 0,819 (+2,1 [0,0; +4,7]), locomo 0,802 wobec 0,764.
**Kryteria (z góry):** odpowiedzi na strojeniowych locomo (391) i cuad (313), 500 tokenów: okno minus fragmenty co najmniej +1 w obu i dolny koniec nad zerem w jednej; potem `acc` nieużyte (locomo acc2 153, cuad acc3 261). Ściana (a).

Test rundy 156 (05:45 UTC, 500 tokenów, F1 cytatu, tokeny pisane):
| | cuad (313) | logq (284) |
|---|---|---|
| uzasadnienie z rankingu `fl` | 0,525 (140) | **0,742 (42)** |
| pisze model `w` | 0,534 (174), -0,9 [-2,9; +1,1] | 0,684 (81), **+5,8 [+2,6; +9,0]** |
| dwie losowe linie widoku `fr` | 0,485, +4,0 [+1,4; +6,5] | 0,626, +11,6 [+8,0; +15,2] |
| bez uzasadnienia `di` | 0,196 (64% „none"), +32,9; gdzie nikt nie pisze „none" +5,4 [+1,8; +9,0] | 0,716, +2,6 [-0,4; +5,5] |
**Kryteria testu spełnione.** W artykułach `fl-500` jest też nad `w-1500` (0,719), regułą (0,711) i samą linią (0,690). Zysk nie pochodzi z odmów (w logq 0,4%). Literatura sprawdzana.
**Odbiór (kryteria z góry):** element zostaje, gdy na nowych pytaniach `fl-500` minus `w-500` ma dolny koniec nad zerem, `fl-500` minus najlepsze stałe ramię (`w-500/1000/1500`, zawsze linia) ma dolny koniec nad zerem, i bije `fr`. Zestawy: logq acc3 (200, nietknięte); druga praca: locq (rozmowy) - najpierw strojeniowe 320 wobec „zawsze linia" 0,578, potem acc1 (320, nietknięte). `fl-500` na logq acc1+acc2 (598, zużyte przez 153) jako duże sprawdzenie, nie odbiór.
Literatura do rundy 156: **NARROW** (najbliżej LiR3AG 2512.18329, Passage Injection 2507.19333, znaczniki dowodu 2502.17839). Wolne tylko: wskazanie miejsca z samego rankingu jako początek odpowiedzi nad nienaruszonym widokiem, **jeśli bije to samo wskazanie wpisane w pytaniu**. Kontrole dodane przed biegiem (logq, 284): `hp` wskazanie w pytaniu i odpowiedź od razu, `hw` wskazanie w pytaniu i własne uzasadnienie, `tg` znaczniki `<evidence>`, `ro` linie w kolejności rankingu, `an` ogólny początek bez wskazania, `o1` jedno wskazanie. Kryterium: `fl` nad `hp` i `tg` z dolnym końcem nad zerem; remis z `hp` = znana podpowiedź, runda odpada (kontrola).

Dalsze liczby rundy 156 (strojeniowe): logq kontrole: `hp` 0,722 (+2,0 [-0,0; +4,0] dla `fl`), `hw` 0,729 (+1,3 [-1,0; +3,6], ale 86 zamiast 42 pisanych tokenów), `tg` 0,710 (+3,2 [+0,2; +6,3]), `ro` 0,692, `an` 0,703, jedno wskazanie `o1` 0,740. cuad przy 1500 tokenach: `fl` 0,548 wobec `w` 0,595 (**-4,6 [-7,1; -2,1]**); locq: 0,527 wobec 0,509 (+1,8 [-0,7; +4,4]), poniżej samej linii (0,578). Element działa więc tylko w artykułach.

## Runda 158: tyle wskazań, ile ranking popiera (po 156)
Soczewka `result`. Przyczyna porażki 156 poza artykułami leży w metodzie: zawsze dwa miejsca, także gdy najlepsza ocena jest niska (w cuad pierwsza linia trafia w 59%) albo klauzul jest więcej. Zmiana: przy najlepszej ocenie <= 0 model pisze uzasadnienie sam; powyżej 0 wskazane są wszystkie linie w granicy 1,5 od najlepszej (do 4). Progi ustalone bez oglądania odpowiedzi (0 z rundy 153, 1,5 z krzywej oddawania linii).
**Kryteria (z góry):** cuad `fg-1500` minus `w-1500` powyżej -1 punktowo przy co najmniej 10% mniej pisanych tokenów albo powyżej +1; logq nie gorzej niż `fl-500` o więcej niż 1 pkt; koniec, gdy cuad poniżej -1.

Odbiór rundy 156 (F1 cytatu, artykuły `logq`):
| zestaw | `fl-500` | `w-500` | najlepszy stały budżet | wskazanie w pytaniu `hp` | losowe wskazania `fr` | sama linia |
|---|---|---|---|---|---|---|
| acc3 (200, nietknięte) | 0,753 | 0,733, +2,1 [-1,3; +5,3] | 0,733 | 0,755, -0,2 [-3,2; +2,7] | 0,687, +6,7 [+2,7; +10,8] | 0,680 |
| acc1+acc2 (598, `w-*` zużyte przez 153, `fl` nowe) | 0,771 | 0,731, +4,0 [+2,2; +5,8] | 0,732, +3,9 [+1,8; +6,0] | 0,754, +1,8 [+0,5; +3,2] | - | 0,703 |
| razem 798 | **0,767** | 0,732, **+3,5 [+2,0; +5,1]** | 0,732, +3,5 [+1,6; +5,4] | 0,754, +1,3 [+0,0; +2,5] | | 0,697 |

Czas odpowiedzi 0,235 wobec 0,340 s, z selektorem 0,45 wobec 0,55 s (-19%). **Formalnie nieprzyjęta**: na samym acc3 dolny koniec nie jest nad zerem i remisuje z `hp`. Merytorycznie: wskazanie miejsca z rankingu daje na 798 nowych pytaniach ok. +3,5 pkt i 19% czasu, a forma podania (początek odpowiedzi czy pytanie) dodaje najwyżej 1,3 pkt. Najlepszy trop sesji.

Runda 158 (strojeniowe): `fg` cuad 1500 tokenów 0,594 wobec `w` 0,595 (-0,1 [-1,4; +1,2]; 182 wobec 208 pisanych tokenów, 0,77 wobec 0,83 s) i +4,5 [+2,1; +7,0] nad `fl-1500`; logq 0,739, +5,5 [+2,5; +8,5] nad `w-500`; locq 0,542, **+3,3 [+1,5; +5,1]** nad `w-500` (sama linia 0,578 dalej lepsza). **Kryterium testu spełnione**: jedna nastawa nie szkodzi w umowach, a pomaga w artykułach i rozmowach.
Odbiór 158 na nowych: logq acc3 (200), locq acc1 (320, nietknięte). Trzeci rodzaj: `covq` (COVID-QA, złoto = zdanie z zaznaczonym dowodem; tune 257, acc1 112). **Kryteria (z góry):** `fg-500` minus `w-500` dolny koniec nad zerem w co najmniej dwóch z trzech rodzajów na nowych pytaniach i dodatnio w trzecim; wobec linii i stałych budżetów podać osobno.

`covq` (prace naukowe, strojeniowe 257, 500 tokenów): `fl` 0,629, `fg` 0,619, `w` 0,608 (1000 tokenów 0,622), sama linia 0,596, `hp` 0,593, `fr` 0,578. `fl` minus `w` +2,1 [-0,7; +5,0], minus `hp` **+3,6 [+1,7; +5,6]**, minus `fr` +5,1 [+2,0; +8,3]. Tu początek odpowiedzi bije to samo wskazanie w pytaniu.

Odbiór rundy 158 na nowych pytaniach (06:47 UTC, F1 cytatu, 500 tokenów; `fg-500` minus ramię):
| praca (pytania) | `fg` / `w-500` | minus `w-500` | minus `w-1000` | minus `hp` | minus sama linia |
|---|---|---|---|---|---|
| artykuły logq (798) | 0,767 / 0,732 | **+3,5 [+2,0; +5,0]** | +3,5 [+1,6; +5,2] | +1,2 [-0,1; +2,5] | +7,0 [+5,1; +8,9] |
| prace naukowe covq (112) | 0,659 / 0,618 | **+4,1 [+0,4; +7,8]** | +3,8 [-1,0; +8,8] | +2,5 [-1,4; +6,2] | +3,0 [-1,8; +8,0] |
| rozmowy locq (320) | 0,552 / 0,541 | +1,0 [-0,9; +3,0] | -0,7 [-3,2; +1,7] | +4,5 [+2,0; +7,0] | **-5,2 [-8,6; -2,0]** |
| razem (1230) | | **+2,9 [+1,7; +4,1]** | +2,4 [+1,0; +3,9] | **+2,2 [+1,1; +3,4]** | +3,4 [+1,8; +4,9] |

**Kryterium odbioru spełnione** (dwa z trzech rodzajów, trzeci dodatni). Zastrzeżenia: nad PEŁNĄ linią stałych ramion z dolnym końcem nad zerem tylko w artykułach, więc element wchodzi do przepisu z ograniczeniem „cytowanie miejsca, artykuły"; w covq dolny koniec 0,4 (poniżej 1 pkt: trzeba by większego zbioru, a COVID-QA się skończyła); 598 z 798 pytań logq rozstrzygało wcześniej rundę 153 (ramiona `w-*`), choć `fg` ich nie widziało. `sealed` nietknięte: potwierdzenie na dwóch pracach nie zmieściłoby się przed 07:15.
Biegną ślepe ramiona w tym samym potoku (`br` losowy, `bl` początki) i reguła na nowych pytaniach.

Domknięcie rundy 158 (07:08 UTC): ślepy selektor w tym samym potoku: artykuły (acc3) losowy 0,110, początki 0,122 wobec 0,760; prace naukowe (acc1) 0,140 / 0,146 wobec 0,659. Reguła 3000 tokenów: artykuły (acc1+acc3, 494 pytania) 0,739 wobec 0,776, **+3,6 [+1,0; +6,2]** przy ok. 0,46 wobec ok. 1,75 s (selektor i osadzenie wliczone, osadzenie z osobnego zegara); prace naukowe 0,596 wobec 0,659. **Krótkie odpowiedzi (loogle, strojeniowe 303): 0,553 wobec 0,586, -3,4 [-7,3; +0,4]: tam szkodzi.** Runda 157 zatrzymana offline (brak czasu na odpowiedzi).

# Status po 158 rundach (2026-12-30 07:15 UTC, KOŃCOWY)

Rundy tej sesji: 144-158 (15 zamkniętych): 1 przyjęta z ograniczeniem (158), 1 stałe ramię (154, TAKEN), 13 odpadło. Z `rounds.csv` łącznie: zajęte 75, stałe ramiona 3, odpadłe 76, przyjęte 1.
Lejek soczewek od 144 (wzięte / TAKEN / NARROW / FREE / z testem odpowiedzi / przyjęte; minuty GPU): break 3/0/0/0/0/0 (5), inversion 2/0/1/0/2/0 (70), signal 2/0/0/0/2/0 (55), wild 2/0/1/0/2/0 (37), stack 2/1/0/0/2/0 (28), engine 1/0/0/0/0/0 (0), result 3/0/2/0/3/1 (125).
**Mapa:** dziewięć prac klasy A (artykuły, rozmowy, umowy, prace naukowe, spotkania, raporty, rozmowy z asystentem, pytania o dalekie zależności, cytowanie w artykułach); klasy B nie ma. Niezmierzone: `narr`, cały dokument w `covid` i `longmem`, przebieg z myśleniem (poza `ldep`), czysty zegar całego dokumentu.
**Reguła:** trzyma poza Wikipedią, bo wybiera według pytania (+8 do +45 pkt nad ślepymi, 1-3 pkt od całego dokumentu). 3000 tokenów to za dużo dla pytania o jeden fakt: 500 tokenów z publikowanego rerankera ma tę samą trafność (artykuły, 301 nowych pytań: -0,8 [-3,7; +2,1]) przy ok. 0,3x czasu całkowitego.
**Przepis:** BM25 -> jeden przebieg rerankera po liniach z nagłówkiem -> 500 tokenów (części publikowane) + element własny: ranking otwiera odpowiedź (tylko zadania cytowania). Zysk nad regułą na nowych pytaniach: artykuły +3,6 [+1,0; +6,2] przy ok. 0,26x czasu; prace naukowe +6,3 punktowo (112 pytań); umowy bez zmian trafności.
Obserwacje: 5 nowych (1 użyta wprost). Dochodzeń: 0. Kontynuacje: 2 (153 po 152 odpadła, 158 po 156 przyjęta).
Cztery sygnały:
1. Przyjęte do przepisu: 1 (runda 158, z ograniczeniem do cytowania; pełną linię stałych ramion bije z dolnym końcem nad zerem tylko w artykułach).
2. Testy wyraźnie nad zerem z oboma ślepymi pobitymi: 1 (artykuły, 798 nowych pytań, +3,5 [+1,6; +5,2] nad najlepszym stałym budżetem).
3. Elementy własne: 1 NARROW (wskazanie miejsca zbudowane z rankingu bez modelu, podane jako początek odpowiedzi; nad tym samym wskazaniem w pytaniu +2,2 [+1,1; +3,4] na 1230 pytaniach trzech rodzajów).
4. Najlepszy trop: ten sam.

Czego brakuje do METHOD CONFIRMED: potwierdzenia na zapieczętowanych pytaniach DWÓCH prac. Artykuły (`logq` sealed 580) są gotowe. Drugiej pracy, w której element bije całą linię, jeszcze nie ma: w rozmowach lepsza jest sama linia bez modelu, w umowach remis, prace naukowe mają za mało pytań (COVID-QA się skończyła).
Rekomendacja: następna sesja zaczyna od drugiego rodzaju dokumentów z zaznaczonym zdaniem dowodu i co najmniej 1000 pytań (np. inne prace naukowe, przepisy, dokumentacja techniczna), potem jedno potwierdzenie na `logq` sealed i na nim. Jeśli tam zysk zniknie, artykuł opiera się na sweet spocie w nowej postaci (mapa dziewięciu prac, 500 tokenów dla faktów, zegar selektora) i konfiguracji 3-4x szybszej od reguły.
Uwagi do wiarygodności: czasy z 23:26-00:28 nieważne (trzy kopie kolejki); zapytanie rerankera w `shelf.py` zaczyna się od resztki daty (błąd wyrażenia, wspólny dla wszystkich ramion tej rundy); `ce()` myli `longmem` z `longxl` (wspólny klucz), nie użyto go na `longxl`. Zestawy `sealed` loogle, locomo, cuad, narr, gov, meet, ldep, logq, locq nietknięte.
Stan maszyny: nic nie biegnie, `llm` = `stock-b13793`, `embed` = `latest`, kontener `ss-rerank` usunięty (uruchomienie: opis w `scratch/sel`, port 8104, model `models/bge-reranker-v2-m3-Q8_0.gguf`, `--embeddings --pooling rank --reranking`).

## Zmiana zasad (2026-12-30 09:40 UTC, wpis sesji właściciela po przeglądzie rund 144-158)
Liczby mapy i rundy 158 przeliczone niezależnie z `output/explore/sel/*.jsonl`: zgodne z zapisami sesji.
Zmienione pliki: `CLAUDE.md`, `goal.md`, `.claude/agents/ideator.md`, `miner.md`, `retro.md`, `README.md`, `ideas/sweetspot.md` (sekcja 0), `docker-compose.yaml` i `Makefile` (usługa `rerank`).
Co doszło:
* **Czwarty warunek: zadanie należy do zbioru.** Zadania zrobione u nas z tych samych dokumentów (cytowanie dowodu: `logq`, `locq`, `covq`; ocena sędziego w `meet` i `gov`) są osobnymi pracami z oznaczeniem `made here` i same nie niosą tezy. Kandydat, który wygrywa na takim zadaniu, biegnie też na własnym zadaniu zbioru, a potwierdzenie wymaga co najmniej jednej pracy z własnym zadaniem.
* **Ramię do pobicia to reguła w najmocniejszej opublikowanej postaci**: BM25 -> reranker po liniach z nagłówkiem -> 500 tokenów (umowy 1500), a nie bge-m3 na 3000.
* **Odbiór**: pytania, na których nie biegło żadne ramię; w kryterium także najbliższa opublikowana technika wskazana przez sprawdzenie literatury; pytania użyte wcześniej wolno pokazać obok, nie wolno nimi dopełniać kryterium.
* Krok 0 czyta tylko tytuły `failedcompositions.md` i `occupiedideas.md` (całość to 65 tys. tokenów), przed wyborem pomysłu `grep` po obu plikach.
* Reranker jest usługą: `make up SERVICES=rerank` (port 8104, te same flagi co `ss-rerank`). Zadania GPU idą przez jedną kolejkę z blokadą (`logs/sq.sh`).
Status rundy 158: zostaje najlepszym tropem, ale nie jest częścią przepisu. Na 200 nietkniętych pytaniach miała +2,7 [-0,2; +5,6], wobec najbliższej znanej kontroli (`hp`) +1,2 [-0,0; +2,5], a na własnym zadaniu `loogle` (krótkie odpowiedzi) traci 3,4 [-7,3; +0,4].
Od czego zacząć następną sesję (numeracja od rundy 159):
1. Rozstrzygnąć trop 158 na własnych zadaniach zbiorów: krótkie odpowiedzi w `loogle`, `covid`, `locomo`, klauzule w `cuad`; warianty, których brief nie ma za sobą (wskazanie na początku myśli zamiast odpowiedzi, bramka według oceny przy 1000-1500 tokenach). Kryteria z góry, `hp` w kryterium, pytania nietknięte. Jeśli wygra na choć jednym własnym zadaniu: potwierdzenie na `sealed` (`logq` 580 + to zadanie). Jeśli nie: stałe ramię dla zadań cytowania i koniec tropu.
2. Potem rundy tam, gdzie mapa zostawia miejsce: umowy (złote fragmenty +15 pkt nad rerankerem przy 500 tokenach), pytania o dalekie zależności (`ldep`), listy z wielu sesji rozmowy, `longxl`.
3. Braki mapy przy wolnym GPU: `narr`, cały dokument w `covid` i `longmem`, przebieg z myśleniem, czysty zegar całego dokumentu.
Stan maszyny: nic nie biegnie; `llm` = `stock-b13793`, `embed` = `latest`, `rerank` = `stock-b13793` (port 8104, uruchomiony 09:35 UTC).

# Sesja z limitem 19:18 UTC (start 2026-12-30 09:18 UTC)

## Runda 159: wskazanie, po którym model sam dopisuje fakt (po 158)
Soczewka `result`, druga i ostatnia kontynuacja 156. Przyczyna porażki 158 na krótkich odpowiedziach `loogle` (-3,4): wskazanie zamyka uzasadnienie, więc model odpowiada bez napisania faktu (19 zamiast 62 tokenów). Zmiana: `fo` wskazanie otwiera uzasadnienie i model dopisuje fakt; `fq` całe najlepsze linie rankingu SĄ uzasadnieniem, model pisze tylko odpowiedź. Jedna bramka dla wszystkich ramion (najlepsza ocena > 0, linie w granicy 1,5, do 4). Selektor ten sam: BM25 -> reranker na liniach z nagłówkiem -> 500 tokenów (umowy 1500).
Prace, wszystkie z WŁASNYM zadaniem zbioru: loogle (303), covid (300), locomo (391), cuad (313; tylko `fo`). Pytania strojeniowe.
Kontrole: `w` przepis; `hw`, `hq` to samo wskazanie / te same linie w pytaniu (publikowani sąsiedzi); `hd` linie w pytaniu i odpowiedź od razu; `di` bez uzasadnienia; potem losowe linie `xo`, `xq` i ślepy selektor `br`, `bl` (tylko gdy test przejdzie).
**Przewidywanie:** loogle +0,5, covid +1, locomo 0 dla `fo` nad `w`; `fq` równo z `w` przy ok. 45 tokenach mniej (czas odpowiedzi -20%, z selektorem -12%). Zapas jest mały (złote fragmenty: +2,5 / +3,1).
**Kryteria (z góry):** (1) trafność: `fo` albo `fq` minus `w` z dolnym końcem nad zerem w co najmniej jednej pracy, dodatnio w drugiej, i nad `hw`/`hq` punktowo w obu; albo (2) czas: `fq` traci najwyżej 3 pkt (cały przedział nad -3) w dwóch pracach i zegar z selektorem jest co najmniej 15% krótszy niż najlepsze ramię o tej samej trafności (`hd`, `di` wliczone). Inaczej koniec tropu 156-158: stałe ramię dla cytowania.
Biegnie: tmux `sq`, `logs/sq.sh` (kolejka `logs/sq.txt`), `scratch/sel/r159.py`, log `logs/sq.log`, wiersze `output/explore/sel/r159.jsonl`.

## Runda 160: wcześniejsze odpowiedzi serwera wybierają linie (historia pytania)
Soczewka `stack` (pomysł sesji głównej, z obserwacji: w umowach te same 41 pytań pada o każdy dokument). Mechanizm: serwer pamięta własne odpowiedzi modelu na to samo pytanie w INNYCH dokumentach (bez złota). Z ich słów liczy wagi (log szans słowa w odpowiedziach wobec wszystkich linii widzianych dokumentów, tłumione c/(c+5)); ocena linii = suma wag jej słów / pierwiastek długości. `hs` sam ten sygnał, bez rerankera i bez osadzeń; `hz` przepis (z) + 2x historia (z). Wagi modelu nietknięte; to statystyka słów, nie trening sieci.
Znane sąsiedztwo: QUEST (2507.06515, runda 24 ZAJĘTE): odcinki dowodu z ok. 5% dokumentów są zapytaniami (osadzenia) do reszty. Rywal i ramię kontrolne: ta sama historia jako osadzenia bge-m3 (do dopisania, gdy GPU wolne).
Offline (cuad strojeniowe, 313 pytań, 27 umów, historia bez tego samego dokumentu; dowód przy 500 / 1500 tokenach): przepis 0,646 / 0,783; `hs` **0,756** / 0,865; `hz` **0,765** / 0,860; historia innego pytania 0,092; ślepe 0,053 / 0,037. Dwie połowy umów: `hs` 0,722 i 0,798 wobec 0,607 i 0,683. Historia 1 / 2 / 4 / 8 / 16 / 27 umów: `hz` 0,632 / 0,690 / 0,721 / 0,750 / 0,761 / 0,765.
**Przewidywanie** (nachylenie 0,35-0,4 pkt odpowiedzi na punkt dowodu): `hs-500` +4 pkt nad `w-500` (0,534 -> ok. 0,575), `hz-500` tyle samo; przy 1500 +2,5; selektor `hs` kosztuje 0 s GPU zamiast 0,21-0,26 s. Ślepe: poniżej 0,2; `hx` ok. 0,2.
**Kryteria (z góry):** `hs` albo `hz` minus `w` przy tym samym budżecie z dolnym końcem nad zerem w 500 albo 1500 tokenach i dodatnio w drugim; nad `hx`, `br`, `bl` z dolnym końcem nad zerem. Przejście = literatura, potem odbiór na cuad acc3 (261, nietknięte; historia z tune+acc1+acc2) i druga praca innego rodzaju dokumentów z powtarzającymi się pytaniami (do zbudowania).
Biegnie w kolejce `sq` po rundzie 159: `scratch/sel/r160.py`, wiersze `output/explore/sel/r160.jsonl`.

## Pomiar: nowa praca `evi` (pełne prace kliniczne, Evidence Inference 2.0)
Źródło: github.com/jayded/evidence-inference (2005.04177, w ERASER 1911.03429); artykuły od 38 tys. znaków; budowa `scratch/sel/bevi.py`; tune 303 (89 prac), acc1 302, acc2 217, sealed 650 (nietknięte). Własne zadanie zbioru: etykieta (wzrost / spadek / brak różnicy) i zdanie, które to mówi; każde pytanie ma tę samą formę, zmienia się wynik, interwencja i porównanie. Jedna odpowiedź niesie obie oceny: trafność etykiety i F1 cytatu.
Skrót sprawdzony offline: zdanie dowodu stoi w `lead` 3000 w 0,27 i w losowych 3000 w 0,34 pytań, w BM25 500 / 1500 / 3000 tokenów w 0,39 / 0,73 / 0,89. Dowód zwykle w połowie tekstu (część Results), w streszczeniu w ok. 42% pytań.
**Przewidywanie:** klasa A; etykieta: cały dokument 0,80, reguła 0,78, przepis 500 / 1500 tokenów 0,65 / 0,75, ślepe 0,40-0,45.

Literatura rundy 160 (09:40 UTC): **TAKEN** (QUEST 2507.06515 + Contract Discovery 1911.03911 + wagi RSJ). Historia pytania jest znaną częścią: jeśli wygra, wchodzi do linii i do przepisu jako część publikowana. Wolne: historie INNYCH stałych pytań jako negatywy linii; wcześniejsze odpowiedzi w zapytaniu rerankera bez dostrajania (z dostrajaniem: 2210.10695). Ramiona wskazane do testu: QUEST (te same cytaty, bge-m3, k-średnich k=3, najbliższy środek), TF-IDF, historia innego pytania, `lead`, `random`, podział umów według firmy (powtarzalny szablon).

Runda 159, pierwszy wynik (loogle, WŁASNE zadanie, 303 strojeniowe, 500 tokenów; F1 / s odpowiedzi / pisane tokeny): `w` 0,586 / 0,299 / 62; **`fq` 0,634 / 0,228 / 18**; `hq` (te same linie w pytaniu + własne uzasadnienie, znane) 0,638 / 0,312 / 57; `hd` (linie w pytaniu, odpowiedź od razu) 0,579 / 0,252; `di` 0,484 / 0,237; `hw` 0,576; `fo` 0,559. `fq` minus `w` **+4,8 [+1,6; +7,8]**, minus `hd` +5,5 [+3,0; +8,3], minus `hq` -0,4 [-2,6; +1,7] przy 27% krótszej odpowiedzi. Zysk siedzi w treści (precyzja 0,619 -> 0,660, pokrycie 0,646 -> 0,683), nie w długości. `fo` (wskazanie, potem model) szkodzi: moje przewidywanie (+0,5) było złe, a `fq` lepsze niż przewidziane.
Dołożone ramiona: `xq` losowe linie jako uzasadnienie, `br`/`bl` ślepy selektor, `pi` Passage Injection (2507.19333: cały widok w uzasadnieniu), budżet 250.
Runda 159, rozmowy (locomo, własne zadanie, 391 strojeniowych): `w` 0,476 / 0,304 s; `fq` 0,477 / 0,265 s (+0,1 [-1,9; +2,1]); `hq` 0,494 / 0,325 s; `hd` 0,407; `di` ok. 0,25; `fo` 0,481; `hw` 0,469. Tu tylko 13% krótsza odpowiedź.

Runda 159, `loogle` dalej (303 strojeniowe): **`fq-250` 0,636 przy 0,160 s** wobec `w-500` 0,586 przy 0,299 s (+4,9 [+1,8; +8,1]); `hq-250` 0,627 / 0,235 s; `w-250` 0,580 / 0,222 s; `xq` (losowe linie jako uzasadnienie) 0,396; `pi` (Passage Injection) 0,531; ślepy selektor `br` 0,069, `bl` 0,062. Z selektorem (0,21 s): 0,37 wobec 0,51 s (przepis) i 0,45 s (`hq-250`).

## Obserwacja partii pomysłów (10:00 UTC)
Trzy soczewki (`break`, `signal`, `inversion`) zakończone. Trzy niezależnie doszły do historii pytania w umowach. Wzięte: słowa, których musi użyć zdanie z odpowiedzią (`break`), jako rozkład wstępny historii = runda 161; odrzucenia jako negatywy (`inversion`) = runda 162, granica offline; pula rosnąca z linii ocenionych wysoko (`signal`, longxl/locomo) = kandydat na 163. Nie wzięte: odmowa zmienia szukacza (wobec potoku przepisu ok. +2, znane jako korygujące wyszukiwanie), fragmenty wybierają pytanie, nazwy z definicji.

## Runda 161: profil pytania (zmyślone zdania, potem własne odpowiedzi)
Soczewka `break`. Mechanizm: raz na FORMĘ pytania model 8B pisze 6 zdań, jakie mogłyby być odpowiedzią w takim dokumencie (152 tokeny, ok. 1 s, raz na zawsze). Ich słowa są pseudolicznikami (waga 5 zdań) w tabeli słów; każda kolejna odpowiedź modelu w innym dokumencie dokłada swoje linie. Ocena linii: log szans słów wobec wszystkich widzianych linii. Bez rerankera, bez osadzeń.
Offline (cuad strojeniowe, 313; dowód przy 500 / 1000 / 1500): przepis 0,646 / 0,735 / 0,783; sam rozkład wstępny 0,651 / 0,750 / 0,807; sama historia 0,753 / 0,821 / 0,859; **razem 0,784 / 0,846 / 0,881** (nad samą historią +3,1 [+1,0; +5,2]). Liczba wcześniejszych umów 0 / 1 / 2 / 4 / 8 / 16: razem 0,651 / 0,692 / 0,717 / 0,720 / 0,753 / 0,783, sama historia 0,08 / 0,40 / 0,47 / 0,55 / 0,66 / 0,73. Reranker dołożony do profilu nic nie daje (0,783). Wariant z listą słów zamiast zdań słabszy (0,763-0,773).
**Przewidywanie:** `bp-500` = `w-1500` (ok. 0,59) przy ok. 0,45x czasu całkowitego (0,47 wobec 1,04 s); `bp-1500` ok. 0,63 (+3,5).
**Kryteria (z góry):** (1) `bp-500` minus `w-1500` cały przedział nad -3 przy co najmniej 30% mniejszym czasie z selektorem, albo (2) `bp-N` minus `w-N` z dolnym końcem nad zerem dla N = 500 i 1500; oraz nad `bx` (profil innego pytania) i ślepymi z dolnym końcem nad zerem. Potem literatura (złączenie rozkładu wstępnego z historią), `evi`, odbiór na cuad acc3 i evi acc1/acc2.

## Runda 162: odrzucenia jako negatywy
Soczewka `inversion`. Linie pokazane modelowi i niezacytowane (9012 na strojeniowych umowach) jako negatywy tego samego pytania w następnej umowie. Granica offline: przy tle ze wszystkich widzianych linii odrzucenia SZKODZĄ: waga 0,3 / 0,6 / 1: -1,2 [-3,1; +0,4], -2,1 [-4,4; +0,2], -4,5 [-6,9; -2,2] pkt dowodu przy 500 tokenach. Zysk +7,6 z raportu ideatora był wobec samych pozytywów BEZ tła. **Koniec w granicy offline (control).**
Tak samo historie innych pytań jako negatywy linii: najlepiej +1,8 [+0,0; +3,9] dowodu, czyli ok. 0,7 pkt odpowiedzi: nie warto testu.

Literatura rundy 161 (10:10 UTC): **NARROW** (CSQE 2402.18031 skleja zmyślone i skopiowane zdania jednorazowo; QUEST przełącza się ze zmyślonych na prawdziwe). Wolne: stała waga zdań zmyślonych, którą własne cytaty przeważają dokument po dokumencie. Offline wobec wskazanych rywali (cuad, 313, dowód przy 500 tokenach; wcześniejszych umów 0 / 1 / 2 / 4 / 8 / 16 / 26): nasze 0,651 / 0,692 / 0,717 / 0,720 / 0,753 / 0,783 / 0,784; przełącznik 0,651 / 0,629 / 0,658 / 0,659 / 0,686 / 0,737 / 0,760 (nasze +2,4 do +6,7, każdy przedział od 1 umowy nad zerem); CSQE przeniesione 0,603-0,653 (+4,8 do +14,3); Rocchio 0,617-0,640 (`scratch/sel/riv.py cuad`).

Runda 160, odpowiedzi (cuad strojeniowe, 313, 10:04 UTC): `hs-500` (sama historia, bez rerankera) **0,591** wobec `w-500` 0,534: **+5,7 [+2,4; +8,9]**; wobec `w-1500` 0,595: -0,4 [-3,1; +2,4]; `hz-500` 0,595.
Runda 160, kontrole (cuad, 313, 500 tokenów, 10:12 UTC): `hs` 0,591 minus QUEST z osadzeniami bge-m3 (`qu`, 0,509) **+8,2 [+5,0; +11,4]**; minus historia innego pytania (`hx`, 0,123) +46,7; ślepe `br` 0,089, `bl` 0,075 (ponad +50). Czas odpowiedzi 0,478 s, selektor bez GPU; przepis 0,469 + 0,21 s.
Literatura rundy 159 (`fq`): **NARROW**, element cienki (ReContext 2607.02509, opcja `after_question` w kodzie; LiR3AG 2512.18329). Kontrole `rc`, `li`, `po` w kolejce.
Runda 161 na żywo: `scratch/sel/online.py` (pamięć od zera, dokumenty po kolei, metoda karmi się WŁASNYMI odpowiedziami), wiersze `output/explore/sel/online.jsonl`.
Runda 160, 1500 tokenów: `hs-1500` 0,622 wobec `w-1500` 0,595: **+2,8 [+0,2; +5,3]**; `hz-1500` 0,620. Kryteria testu rundy 160 spełnione; po werdykcie TAKEN historia wchodzi do linii jako część publikowana (QUEST z klasyczną oceną słów).
`evi` (prace kliniczne, strojeniowe 303): `w-1500` etykieta 0,891, cytat 0,679. Offline, dowód przy 250 / 500 / 1000 / 1500: przepis 0,578 / 0,710 / 0,865 / 0,901; słowa z luk pytania (BM25 po liniach) + profil (waga 1, z-oceny) **0,680 / 0,779** / 0,865 / 0,924 (+10,2 [+4,6; +16,2] przy 250); same luki 0,393 / 0,591; CSQE 0,439 / 0,584. Jedna reguła dla obu prac: ocena = z(BM25 słów z luk pytania) + z(profilu); w umowach pytanie nie ma luk, więc zostaje sam profil.
**Przewidywanie dla `evi`:** przy 250 tokenach etykieta i cytat +4 pkt nad przepisem przy ok. 0,5x czasu całkowitego.
Runda 161, odpowiedzi (cuad strojeniowe, 313, 10:35 UTC; historia z 26 umów): **`bp-500` 0,600** wobec `w-500` 0,534 (**+6,6 [+3,6; +9,6]**), `w-1500` 0,595 (+0,5 [-2,3; +3,3]), samej historii 0,591 (+0,9 [-1,0; +2,9]); `bp-1500` 0,626 wobec `w-1500` **+3,2 [+0,5; +5,9]**. Czas odpowiedzi 0,492 s bez selektora na GPU wobec 0,828 + 0,21 s dla `w-1500`, czyli 0,47x przy tej samej trafności. Kryterium (2) spełnione; kryterium (1): dolny koniec -2,3 mieści się w -3, czas -53%: spełnione.
`evi`: `w-500` etykieta 0,835 / cytat 0,622, `w-1500` 0,891 / 0,679.

## Zmiana strategii: research-v4 (2026-12-30, branch `research-v4`)
Właściciel wycofał rundę 158 z przepisu i przeprojektował pętlę na `research-v4`.
Powód: runda 158 (prefill `Reasoning:` z rankingu) działała wyłącznie na sztucznie utworzonym podzadaniu przepisywania anotacji dowodu (`logq`), **psuła właściwe QA (`loogle`: -3,4 F1)**, przegrywała z brakiem LLM w rozmowach (`locq`) i nie zmieniała wybranych tokenów (formatowanie, nie selekcja). **NIE potwierdzać jej na `logq sealed`.** Co więcej, wszystkie 9 prac zmapowanych w trybie `terse` wpadło do klasy A (na pojedynczych faktach `ce-500 + nagłówki` jest już w granicach 2,5-3,1 pkt od wyroczni `gold-500`, a LLM pisze tylko 0,29 s, więc zniknął oryginalny podatek re-read z trybu `thinking`).

Co obowiązuje od rundy 159 (zmienione: `CLAUDE.md`, `goal.md`, `.claude/agents/{ideator,prior-art,miner,investigator,retro}.md`, `ideas/sweetspot.md`, `ideas/leads-and-facts.md`, `README.md`; historia z rund 1-158 zarchiwizowana w `ideas/archive-sweetspot-r143.md` i `ideas/archive-leads-pre-v4.md`):
* **Bramka sufitu (Gate 0) PRZED każdą ideacją:** wolno ideować TYLKO na zadaniu z oryginalnym celem, gdzie `wyrocznia (gold lub full+thinking) - active_baseline (BM25 -> cross-encoder + nagłówki) >= 8 pkt` LUB część redukowana przez metodę stanowi `>= 30%` całkowitego czasu serwera (z selektorem). Zakaz ideacji na wysyconych zbiorach jednofaktowych (`loogle`, `locomo`, `covid`, `meet`).
* **Zakaz sztucznych podzadań i hacków prefillu:** metoda musi realnie zmieniać wybierane tokeny lub komórki KV (albo usuwać zmierzoną kolizję systemową w tym potoku) na oryginalnym zadaniu zbioru.
* **Dwa docelowe reżimy v4:**
  1. **Reżim A (prawdziwa Klasa B):** zadania (z `thinking=true` i/lub 32k-128k), gdzie niezależne $s(p_i, q)$ traci >= 8 pkt przez strukturę dokumentu, odwołania, zależności kodu, nadpisania stanu lub wieloetapową syntezę.
  2. **Reżim B (`engine-kv` / `systems-stack`):** długie myślenie (>= 500 tokenów) przy 12 slotach, gdzie podatek re-read KV dominuje czas serwera (np. in-place mid-thought attention-guided KV shedding w `llama.cpp` po pierwszych $T$ tokenach myśli — w danych model namierza 94,8% dowodów do 300. tokenu!) lub usunięcie otwartych kolizji (`q8_0 KV` + DFlash2 +19-24%, `bge-m3` `-np 32` 2x wolniej).
* **Lżejszy Step 0 i głębsze rundy:** Step 0 ładuje tylko odchudzone `ideas/sweetspot.md`, `ideas/leads-and-facts.md` i końcówkę `changelog.md` (~8-10k tokenów zamiast ~60k); pełne rejestry `failedcompositions.md` i `occupiedideas.md` sprawdzane przez `grep -i`. Zamiast 9 płytkich heurystyk co godzinę: najpierw **taksonomia 30 błędów (`miner`)** lub **dochodzenie (`investigator`)**, potem 2 ukierunkowanych ideatorów (`break-deep`, `structure`, `engine-kv`, `systems-stack`) i 1-2 głębokie kandydaty.

**Plan startowy sesji v4 (kolejność działań od razu po Step 0):**
1. **GPU (Mapa Klasy B + thinking):** zmierzyć `ldep` w trybie **`thinking=true`** (`full`, `rule-3000`, `ce-1000`, `lead`, `random` + zegar przy 12 workerach), a następnie pobrać i zmapować **LongBench-v2** (32k-128k, `thinking=true`, szczególnie kod / długi dialog / ustrukturyzowane dane; jeśli Qwen3-8B okaże się za słaby na pełnym dokumencie, zrobić 50-pytaniową sondę na mocniejszym modelu mieszczącym się w 128 GB, np. Qwen3-32B Q4_K_M lub Qwen3-30B-A3B).
2. **CPU równolegle (Diagnoza):** uruchomić `miner` na 30 porażkach `cuad` (`gold-500` vs `ce-500` i `hl-1500` — bo `cuad` już ma zmierzony sufit +15,1 pkt!) ORAZ `investigator` na otwartej kolizji `q8_0 KV` + DFlash2 draft head (`ideas/leads-and-facts.md` §3).
3. **Pierwsze głębokie rundy (dopiero po pkt 1-2):** (a) prototyp `engine-kv` (mid-thought attention-guided KV block shedding w `llama.cpp`) na zmierzonym workloadzie długiego myślenia (`ldep` think / LongBench-v2 think), oraz (b) runda `structure` / `break-deep` celująca w dominującą (>= 25% luki) klasę porażek z taksonomii `cuad` i drugiego zbioru Klasy B.

## Scalenie z v4 i przegląd zasad (2026-12-30 10:50 UTC, wpis sesji właściciela)
Zasady v4 powstały ze stanu po rundzie 158 i nie znały pracy sesji 09:18-10:43 UTC (zatrzymanej przez właściciela), ani zmian z 09:40 UTC. Obowiązują zasady v4; wpis "Zmiana zasad (09:40 UTC)" i jego plan (rozstrzyganie tropu 158) są nieaktualne.
Dołożone do v4, bez zmiany strategii:
* wpisy rund 159-162 i pomiaru `evi` (wyżej), 3 linie w `occupiedideas.md`; w briefie: trop rund 160-161 i cztery obserwacje minera (sekcja 6), wiersz `evi` w mapie, zestawy `evi` (sekcja 7);
* usługa `rerank` w `docker-compose.yaml` i `Makefile` (`make up SERVICES=rerank`, port 8104); kontener już biegnie;
* w `CLAUDE.md` tylko sprawy operacyjne: nowe rundy numerowane od 163; pełne flagi serwera odniesienia razem z głowicą DFlash2 (takie, na jakich zmierzono mapę); jedna kolejka z blokadą (`logs/sq.sh`); subagent, który nie wystartował, to nie `BLOCKED`.

Otwarte rundy sprzed v4 idą pierwsze (krok 0: gotowe wyniki przed nowymi pomiarami) i są zamykane według zasad v4; wierszy w `rounds.csv` jeszcze nie mają:
* **159** (`fq`, linie rankingu jako uzasadnienie): w v4 to formatowanie odpowiedzi, nie selekcja; na `loogle` remis z opublikowanym sąsiadem `hq` (-0,4 [-2,6; +1,7]). Do zamknięcia jako stałe ramię (control), bez sealed.
* **160** (historia pytania): literatura TAKEN, czyli część publikowana; wchodzi do linii stałych ramion tam, gdzie to samo pytanie pada o wiele dokumentów.
* **161** (profil pytania): test na pytaniach strojeniowych `cuad` przeszedł (+6,6 [+3,6; +9,6] nad `w-500`; `bp-500` równo z `w-1500` przy 0,47x czasu), literatura NARROW. `cuad` przechodzi bramkę 0 (+15,1 nad `ce-500`). Zostało: przebieg na żywo od pustej pamięci (`online.py`, w kolejce), kryteria przed liczbami, odbiór na `cuad` acc3 (261 nietkniętych) i druga praca `evi` (najpierw jej wiersz mapy: cały dokument, ślepe ramiona). Zysk ze strojeniowych przewidywać w połowie (ok. +3 pkt). Nad samą historią (runda 160, publikowana) profil ma tylko +0,9 [-1,0; +2,9]: to jest porównanie, które decyduje, czy jest tu element nasz.
* **162**: zamknięta w granicy offline (control).

Co biegnie (10:48 UTC): tmux `sq` = `logs/sq.sh`, kolejka `logs/sq.txt`, log `logs/sq.log`. Teraz `online.py cuad tune 0 1 bl-500 sw-500 cs-500 bl-1000` (runda 161 na żywo, wiersze `output/explore/sel/online.jsonl`). Czekają: `wreal.py`, `r161.py evi ...`, `sure.py evi tune 303 w-1000 rule-3000 lead-3000 rand-3000 full` (wiersz mapy `evi`), `online.py evi ...`, trzy linie `r159.py` (kontrole rundy 159: można je wyciąć z `logs/sq.txt`, jeśli runda 159 zamyka się bez nich). Zatrzymana sesja zdążyła dopisać do `scratch/sel/online.py` tłumienie (n+2)/(n+5); biegnący proces ma wersję sprzed tej zmiany. Waitera nie ma: nowa sesja stawia własny.
Stan maszyny: `llm` = `stock-b13793` (flagi odniesienia z głowicą DFlash2), `embed` = `latest`, `rerank` = `stock-b13793` (port 8104). Stan zatrzymanej sesji jest też w lokalnym commicie `a68c26f` na gałęzi `research-v3`.

Uwagi z przeglądu v4 (opinia, nie zasady; do uwzględnienia przy wyborze kandydatów):
1. `engine-kv`: wyrzucanie komórek KV według uwagi modelu w trakcie generowania ma gęste sąsiedztwo w literaturze. Z pamięci, do sprawdzenia przez `prior-art`: H2O, Scissorhands, TOVA, SnapKV (bez treningu, pojedyncze żądanie). W `occupiedideas.md` stoi już LookAway: odjęcie całego dokumentu po K tokenach myśli traci 3-5 pkt. Łatka silnika to godziny pracy, więc dla tej soczewki literaturę sprawdzić PRZED łatką, a nie po teście.
2. Rachunek czasu `engine-kv`: metoda najpierw płaci za przeczytanie całego dokumentu (ok. 1500 tokenów/s na 12 slotach, czyli ok. 13 s na dokument 20 tys. tokenów), a reguła 3000 tokenów z myśleniem kosztuje razem ok. 3,2 s. Wygrać może tylko tam, gdzie cały dokument z myśleniem jest wyraźnie trafniejszy niż selekcja. W kryterium czasu zawsze stoi też `rule-3000` i aktywna baza z myśleniem, nie sam pełny dokument.
3. LongBench-v2 ma 503 pytania łącznie: za mało na tune + acc + sealed (600). Może być drugą pracą opisową, nie pracą potwierdzenia.
4. Mocniejszy model (32B / 30B-A3B) to sonda mapy; liczby benchmarku i teza zostają na Qwen3-8B, dopóki właściciel nie zdecyduje inaczej.

# Sesja v4 z limitem 20:48 UTC (start 2026-12-30 10:48 UTC)

**Zamknięte sprzed v4:** 159 = stałe ramię (control: `fq` = `hq` -0,4 [-2,6; +1,7], formatowanie, nie selekcja; kontrole `rc`/`li`/`po` wycięte z kolejki); 160 = stałe ramię (TAKEN, historia pytania to część publikowana); 162 = odpadła offline (control).

Runda 161 na żywo od pustej pamięci (cuad strojeniowe, 313, kolejność losowa seed 1, metoda karmi się własnymi odpowiedziami; 10:36-10:48 UTC): **`bl-500` 0,584** wobec `w-500` +5,0 [+2,0; +8,0], `w-1500` -1,1 [-3,8; +1,7], QUEST na słowach (`sw`) **+3,3 [+0,8; +5,8]**, CSQE (`cs`) **+4,0 [+1,6; +6,5]**; `bl-1000` 0,621 wobec `w-1500` +2,6 [+0,1; +5,4]. Czas z selektorem: 0,533 / 0,750 s wobec `w-1500` 0,828 + 0,21 s.
Dodatki offline (`pos161.py`: pozycja w dokumencie, wygładzanie po sąsiadach, sprzężenie zwrotne w dokumencie): cuad -0,8 do +0,8, evi -6,6 do +2,3 pkt dowodu, żaden przedział nad zerem. Profil zostaje bez zmian.

**Runda 161, kryteria odbioru (z góry, przed pytaniami acc):** strumień od pustej pamięci, dokumenty po kolei, `cuad` acc3 (261) i `evi` acc1 (302). Na każdej z dwóch prac:
(a) czas: `bl` przy mniejszym budżecie wobec aktywnej bazy `w-1500` (albo lepszego stałego budżetu z mapy): cały przedział nad -3 pkt i co najmniej 15% mniej czasu z selektorem; LUB trafność: ten sam budżet, dolny koniec nad zerem;
(b) nad samą historią na żywo (`hi`, przepis do pierwszego cytatu), QUEST (`sw`) i CSQE (`cs`): dolny koniec nad zerem w puli obu prac i dodatnio w każdej;
(c) nad `lead` i `random` tego samego budżetu z dolnym końcem nad zerem.
Przewidywanie: połowa zysku ze strojeniowych (ok. +2,5 nad `w-500`, +1,5 nad `sw`), czyli (b) na 560 pytaniach jest niepewne.

## Pomiar: `ldep` z myśleniem (kolejka `sq`)
Ramiona: `ce-1000`, `cp-1000` (BM25 -> reranker), `ce-3000`, `lead-3000`, `rand-3000` przy 12 workerach; `full` z dokumentem w pamięci prefiksu przy 8 (150+ pytań, 170). Oczekiwanie: `full` ok. 0,33, `ce-1000` 0,28, reguła 0,263 (jest), złote 0,328 (jest); luka 4-6 pkt, czyli poniżej bramki 0 dla trafności.

W tle (subagenci): `miner` (30 porażek cuad, także to, co zostaje po profilu 161), `investigator` (`q8_0 KV` + DFlash2).

## Dochodzenie: `q8_0 KV` + głowica DFlash2 (raport 1, 10:55 UTC)
Potwierdzone z wierszy: +16-24% ściany (Q8_0 +20,6, NVFP4 +23,8, Q4_K_M +16,1); +42-48 ms na cykl weryfikacji niezależnie od wag; tokeny na cykl i akceptacja bez zmian. `engine/src` stoi na b12444, źródło b13793 jest w `scratch/port/src`.
H1 (faworyt): przy więcej niż 1 kolumnie na slot (`ggml_cuda_get_best_fattn_kernel`) uwaga idzie do jądra MMA, a `launch_fattn` najpierw przepisuje CAŁE żywe K/V z q8_0 do bufora f16, w każdej warstwie i przebiegu (przewiduje +39-46 ms). H2: zapis q8_0 (`SET_ROWS`). H3: szum.
Pomiar rozstrzygający (ok. 20 min GPU, bez `--kv-unified`, CTX=96000, `scratch/stack121.py <etykieta> 12 24`, kolejność f16/q8/q8/f16): A `n-max 1`, B `n-max 2`. H1: A -8..+15, B +38..+48 ms; H2: +12 / +18; H3: 0±8.
Upstream: znane, nienaprawione: PR #31802 (otwarty szkic, konwersja wewnątrz MMA), #29846 zamknięty. Naprawa nie byłaby więc naszym elementem; wartość: stałe ramię.

## Pomiar: LongBench-v2, sonda (137 pytań z dokumentem 24-150 tys. znaków, `blb2.py`, opcje 1-4)
Ramiona z myśleniem: `cp-3000`, `cp-1000`, `lead-3000`, `rand-3000`, `full` (6 workerów). Zbiór za mały na sealed: tylko wiersz mapy. Oczekiwanie: full 0,45, cp-3000 0,42, ślepe 0,38.

## Taksonomia `cuad` (miner, 30 porażek przeczytanych, 10:58 UTC)
Na 150 pytaniach: złote 500 (0,711) minus `w-500` +12,9 [8,1; 18,3], `bp-500` +8,0 [3,7; 12,1], `bp-1500` **+6,0 [2,1; 9,5]** (liczone samym pokryciem +3,0 [-0,9; 6,6]), cały dokument minus `bp-1500` +0,1. Przy 1500 tokenach zostaje: brak klauzuli 29%, urwana klauzula 21%, przepisane za dużo 27%, niezacytowane 12%, zapis zbioru 7%. Brakujące linie sąsiadują z wybranymi (55-57% wobec 10%), warte ok. 2 pkt.
Mocniejsza baza stała: `one-1500` (reranker po WSZYSTKICH fragmentach, 0,81 s) 0,658; `bp-1500` -0,7 [-4,2; +2,9], `bp-500` -2,7 [-6,3; +0,8].
**Wniosek:** po profilu `cuad` jest pod bramką 0 dla trafności; nowej ideacji trafności tam nie ma. Runda 161 jest tezą czasową (selektor bez sieci neuronowej), a w odbiorze stoi także `one-1500`.
Offline, strumień na `evi`: zdania zmyślone nic nie dają nad samą historią (+0,2 [-0,8; +1,3] pkt dowodu przy 500), bo jest tam jedna forma pytania i historia rośnie od razu; tam pracuje rozdział pytania na formę i luki. Na `cuad` odwrotnie (+3,6 [+1,5; +5,8] nad historią). Kryterium (b) rundy 161 najpewniej nie przejdzie na `evi`.

## Pomiar: nowa praca `dfq` (DocFinQA, całe raporty roczne, pytania liczbowe FinQA)
Źródło: kensho/DocFinQA (2401.06915, MIT) + FinQA (złote wiersze `gold_inds`, liczba `exe_ans`); budowa `scratch/sel/bdfq.py`; dokument 120-700 tys. znaków (mediana ok. 100 tys. tokenów, 741 fragmentów), więc cały dokument NIE mieści się w Qwen3-8B (40k): sufitem jest `gold`. Podział według spółek: tune 309 (80 raportów), sealed 572 (nietknięte); acc z `train.json` (pobiera się, spółki spoza tune i sealed). Ocena `nsc` w `w.py`: liczba w granicy 1%, ułamek albo procent, znak pomijany.
Odrzucone przy budowie: 416 pytań bez odnalezionego wiersza, 386 dokumentów spoza zakresu długości, 16 bez strony.
Skrót sprawdzony offline (dowód przy 500 / 1000 / 1500 / 3000 tokenach, 309 pytań): `lead` 0,010 / 0,010 / 0,013 / 0,039; losowe 0,012 / 0,025 / 0,032 / 0,051; BM25 0,588 / 0,691 / 0,730 / 0,786; BM25 -> reranker 0,649 / 0,723 / 0,768 / 0,807.
**Oczekiwanie:** zwięźle złote 1000 ok. 0,60, `cp-1000` 0,45, `cp-3000` 0,48; myślenie +8 pkt. Klasa B.
Uwaga: czasy `evi` `lead`/`rand` z 11:07-11:13 nieważne (reranker liczył obok); trafność bez zmian.

`dfq`, pierwsze liczby (309 strojeniowych, zwięźle, ocena `nsc` poprawiona po przeczytaniu 14 błędów: przyjmuje też drukowaną odpowiedź DocFinQA; 12:13 UTC): złote 1000 **0,654**, `cp-1000` 0,595, `cp-3000` 0,570, `cp-500` ok. 0,51-0,55; złote minus `cp-1000` +5,8 [+2,3; +9,4], minus `cp-3000` +8,4 [+3,9; +13,3]. Większy widok szkodzi (3000 gorsze niż 1000). Dowód przy 1000: 72%, ale 36 z 102 pytań bez zaznaczonego wiersza i tak dobrze (liczba stoi w raporcie także gdzie indziej).
Jednostki (offline, dowód przy 500 / 1000 / 1500 / 3000; BM25 30 -> reranker): 100 słów 0,649 / 0,723 / 0,768 / 0,807; 200 słów 0,595 / 0,762 / 0,811 / 0,848; tabela trzymana razem z nagłówkiem kolumn (`tab12,0`) **0,720 / 0,761 / 0,803 / 0,850**; z akapitem przed tabelą bez zysku. 64% zgubionych złotych wierszy leży do 3 fragmentów od wybranego (tabela odcięta od zapowiadającego ją akapitu). BM25 na tych jednostkach bez rerankera: 0,650 / 0,751 / - / 0,832.
Odpadło offline (bez rundy): tabela tłumaczeń słów pytanie -> dowód (model IBM 1) z 4722 ZŁOTYCH par FinQA jako górna granica historii serwera: +1,9 [+0,3; +3,9] pkt dowodu przy 1000.
`evi` komplet mapy (303): cały dokument 0,909, `w-1500` 0,916, `w-1000` 0,908, reguła 0,906, `w-500` 0,852, `bq-500` 0,885, ślepe 3000: 0,809 / 0,825, ślepe 250: 0,413 / 0,434 (etykieta, F1 pomocnicze). Klasa A: sufit trafności zerowy; zostaje czas.

`dfq` z myśleniem (12:31 UTC): złote 1000 **0,654**, tyle samo co zwięźle (+0,0 [-4,5; +4,5]), 1780 tokenów myśli, 33 z 309 urwane na 4096. Pozostałe ramiona z myśleniem przerwane (zabity `map.py dfq think`): luka do najlepszej stałej bazy (`cp-1000` zwięźle) to 5,8 pkt, poniżej bramki 0. **`dfq` nie przechodzi**: czytelnik 8B myli się w 1/3 pytań także na złotym widoku (rachunki, zapis zbioru).

## Runda 161, wersja końcowa przed odbiorem (12:35 UTC)
Dołożona premia za sąsiednią linię (0,15 x lepsza z dwóch sąsiednich, `smw.py`, offline strojeniowe, dowód przy 500 / 1000 / 1500): cuad -0,6 [-2,3; +1,1] / +1,0 [-0,3; +2,3] / **+1,2 [+0,4; +2,1]**, evi +0,7 [-0,7; +2,3] / **+3,3 [+1,0; +5,9]** / **+3,3 [+1,7; +5,6]**; ten sam dodatek w przepisie z rerankerem: -0,7 do +2,3, bo tam oceniane jest tylko 30 fragmentów.
Skrypt testu: `scratch/sel/live161.py` (wszystkie ramiona, z selektorem na żywo w zegarze, 12 workerów, strumień od pustej pamięci; zdania zmyślone też w zegarze). Metoda `bs`; bez jednej części: `xn` (sąsiedzi), `xp` (historia), `xh` (zdania zmyślone), `xs` (luki); znane: `sw` QUEST, `cs` CSQE, `hi` sama historia; stałe: `w`, `one`, `rule`, `full`, `lb` BM25; ślepe `rd`, `ld`.

Runda 161 na żywo (`online.py`, strojeniowe, bez premii sąsiada): cuad `bl-500` 0,584 wobec samej historii `hi-500` 0,555 **+2,9 [+0,3; +5,4]** i samych zdań zmyślonych `pr-500` 0,548 +3,5 [+1,5; +5,7]; `bl-1000` 0,621 wobec `hi-1000` 0,592 **+2,9 [+0,4; +5,3]** i `w-1000` 0,580 +4,0 [+1,5; +6,7]. evi `bl-1000` (etykieta / cytat 0,884 / 0,664): wobec `w-1000` -0,3 [-3,0; +2,3] / -0,1; `w-1500` -0,7 [-3,6; +2,3]; QUEST bez luk (`qs`) +4,6 [+0,7; +8,6] / +9,3 [+5,3; +13,2]; CSQE +3,3 [-0,3; +6,9]; same luki BM25 +2,6 [-0,3; +5,6]; sama historia +0,3 [-2,0; +2,6].

## Pomiar: nowa praca `kle` (Kleister Charity, 2105.05796: raporty roczne brytyjskich organizacji dobroczynnych)
Własne zadanie zbioru: wartość pola. Budowa `scratch/sel/bkle.py`, warstwa tekstu tesseract (trzyma wiersz tabeli w jednej linii; pozostałe rozbijają tabele na komórki), dokumenty 30-150 tys. znaków (mediana 16 tys. tokenów), podział według organizacji: tune 300, acc1 303, sealed 782 (nietknięte). Ocena: kwota w granicy 0,1%.
Skrót sprawdzony offline (wartość w pierwszych 1500 tokenach / lead 1500 / losowe 1500): nazwa 0,63 / 0,60 / 0,56, numer 0,90 / 0,79 / 0,26, miejscowość 0,87 / 0,60 / 0,59, ulica 0,65 / 0,19 / 0,15, kod 0,58 / 0,15 / 0,11, **dochód 0,03 / 0,17 / 0,21, wydatki 0,03 / 0,19 / 0,24**. Do pracy wchodzą tylko dochód i wydatki (dwa stałe pytania); pozostałe pola mają skrót na pierwszej stronie. Pytania z wartością nieobecną w tekście odrzucone (235).
**Przewidywanie (przed liczbami):** `w-500` 0,55, `w-1500` 0,68, reguła 0,62, cały dokument 0,70, `bs-500` 0,68 (raport pisze "total resources expended", pytanie "total spending"), sama historia -2, ślepe poniżej 0,25.

Zegar na żywo z selektorem (`live161.py`, cuad strojeniowe 313, 13:07-13:29 UTC; F1 / s na pytanie): **`bs-1000` 0,612 / 0,715** (w tym zdania zmyślone, 6014 tokenów na strumień), `w-1000` 0,580 / 0,902, `w-1500` 0,595 / 1,088, `one-1500` 0,584 / 2,159. `bs-1000` minus `w-1000` +3,2 [+0,4; +6,0] przy -21% czasu, minus `w-1500` +1,7 [-1,2; +4,5] przy -34%, minus `one-1500` +2,8 [+0,1; +5,5] przy -67%.
`kle`, pierwszy przebieg (300 strojeniowych): `bs-500` 0,417 / 0,334 s, `w-500` 0,333 / 1,161 s: **+8,3 [+3,7; +13,0]**, dowód 0,750 wobec 0,513. 105 z 225 pytań z dowodem w widoku źle: czytelnik bierze kolumnę poprzedniego roku albo jednego funduszu. Polecenie (wspólne dla wszystkich ramion) dopowiada teraz, że chodzi o sumę wszystkich funduszy za rok raportu; nowy przebieg pod seed 3, dołożone `cp` (reranker na całych fragmentach, bo linie OCR są krótkie i liczne: 0,8 s samego rerankera).

Literatura rundy 161, wersja końcowa (13:50 UTC): **NARROW**, cienkie jako jedyny rdzeń. Najbliżsi: Task Cascades (2601.05536: klasyfikator fragmentów uczony na własnych dowodach LLM), QUEST, Umbrela-HyDE (2603.11008: Rocchio z sumą zdań zmyślonych i prawdziwych), AutoTAR (1504.06868: regresja na TF-IDF z syntetycznym ziarnem), ClauseCite (log szans na CUAD, etykiety złote). Zostaje: tabela słów na CPU, bez etykiet, aktualizowana na bieżąco, z zegarem wobec rerankera. Obowiązkowe kontrole: `tc` (bge-m3 + regresja), `at` (TF-IDF + regresja, zdania zmyślone jako stałe pozytywy), `ro` (Rocchio), QUEST z osadzeniami.
**Dopisane do kryterium (b) przed liczbami tych ramion:** `bs` ma być punktowo nad `tc`, `at` i `ro` w obu pracach odbioru i z dolnym końcem nad zerem w puli.

**Runda 161: ZAMKNIĘTA jako stałe ramię (control), bez zużycia pytań odbioru (14:20 UTC).** Kontrole wskazane przez literaturę, karmione tak samo (offline, 3 kolejności strumienia, dowód przy 500 / 1000; `simctl.py`): cuad: nasze 0,770 / 0,843; AutoTAR z TF-IDF (`at`) 0,753 / 0,843 (+1,8 [+0,1; +3,5] / +0,0 [-1,3; +1,4]); Task Cascades z bge-m3 (`tc`) 0,738 / 0,847 (+3,2 [+0,0; +6,5] / -0,4 [-3,0; +2,3]); Rocchio 0,641 / 0,724 (+12,9 / +11,9). evi: nasze 0,782 / 0,892; `at` 0,783 / 0,889 (-0,1 / +0,3); `tc` 0,752 / 0,862 (+3,0 [-1,7; +7,5] / +3,0 [-0,1; +6,2]). Kryterium (b) wymagało wygranej nad `at` i `tc` w obu pracach: przy remisie dowodu nie ma na to szans.
**Wniosek:** o wyniku decyduje historia pytania (własne cytaty z innych dokumentów), nie wzór oceny; każdy rozsądny klasyfikator słów robi to samo. Historia jest opublikowana.
**Co zostaje:** ramię `bs` (CPU, 3 ms na dokument) jest nową aktywną bazą dla stałych pytań. Zegar na żywo z selektorem, strojeniowe: cuad `bs-1000` 0,612 / 0,715 s wobec `w-1500` 0,595 / 1,088 s; kle `bs-500` **0,437 / 0,338 s** wobec `cp-500` 0,317 / 0,511 (+12,0 [+6,7; +17,3]), `w-500` 0,350 / 1,166 (+8,7 [+4,3; +13,0]), `cp-1500` 0,423 / 0,944 (+1,3 [-3,3; +6,3]), `cp-3000` 0,430 / 1,567.
Próby na `kle`: nagłówek kolumn dołączony do wiersza (`colhdr.py`) +1,0 [-3,0; +5,0]; polecenie z krokiem "Columns:" bez zmian (0,443 wobec 0,447), wycofane; linie powiązane tą samą rzadką kwotą (offline) dowód +3,7 [+0,3; +7,0] przy 500, na `dfq` nic; budżet na formę pytania uczony z historii (offline) cuad +2 do +3 pkt dowodu przy tych samych średnich tokenach, evi 0.

`kle`, sufit (14:21 UTC): złoty wiersz w widoku 500 tokenów (`gd-500`) 0,443, z nagłówkiem kolumn (`gdh`) 0,463, profil `bs-500` 0,437: **+0,7 [-2,7; +4,0]** / +2,7 [-1,3; +7,0]. Selekcja na `kle` jest nasycona; granicą jest czytelnik 8B (kwota z kolumny poprzedniego roku). Klasa A wobec nowej bazy; wobec `cp-500` luka 12,6 pkt, którą zamyka znana historia pytania.

## Sonda mocniejszego modelu: Qwen3-30B-A3B Q4_K_M (MoE)
Powód: na `dfq`, `kle`, `ldep` i `cuad` 8B nie wykorzystuje nawet złotego widoku (0,65 / 0,44 / 0,33 / 0,71), więc lepsza selekcja nie ma na czym zarobić. Drugi powód: w MoE wagi czytane na token to ok. 2 GB zamiast 8,7 GB, a KV ok. 98 KB na token (8B: 147), więc udział podatku KV w kroku powinien być dużo większy niż w 8B.
**Przewidywanie:** krok przy 12 slotach i 3k: stała ok. 12 ms, KV ok. 15 ms (KV > 50% już przy 3k); `dfq` złote 0,78, `cp-1000` 0,68 (luka 10); `kle` złote 0,75, `bs-500` 0,60; myślenie lepsze od zwięzłej odpowiedzi o ok. 5 pkt.

Sonda 30B-A3B, wyniki 1 (14:31-14:43 UTC): **prawo kroku** (`law13793.jsonl`, `moe30-q4-kvu`, f16 KV, `--kv-unified`): `krok = 10,9 + 1,90k + 0,339kC` ms (błąd średni 7,7%, maks. 19,6%); 12 slotów x 0,3k / 3,5k / 7k / 14k: 37,3 / 42,1 / 62,0 / 91,9 ms. Przy 14k ok. 60% kroku to KV (8B: 146,6 ms, 75% z 36 stałymi).
Trafność: `kle` złote 500 0,420 (8B 0,443), `bs-500` 0,403, `cp-500` 0,307; `dfq` złote 1000 0,675 wobec 0,662 (8B, 240 par, +1,2 [-4,2; +7,1]). **Przewidywanie 0,75-0,78 było błędne:** mocniejszy model nie czyta tych tabel lepiej; oba biorą ostatnią kolumnę. Rozkład błędów `kle` przy złotym wierszu (8B): dobrze 44%, zła kwota mimo wiersza 32%, zaokrąglona z tekstu 9%, brak wiersza 12%.
`kle` linie powiązane kwotą, odpowiedzi: +0,3 [-4,3; +5,0]: odpadło.

LongBench-v2 z myśleniem na MoE przerwane po 10 pytaniach (ok. 30 s na pytanie); kolejka odłożona w `logs/sq.moe`, kolejka 8B w `logs/sq.8b`. Serwer wrócił na 8B z głowicą (15:04 UTC).

## Runda 163: zeszłoroczna odpowiedź jest kluczem do tegorocznego raportu (serie dokumentów)
Soczewka `structure` (pomysł sesji głównej, z obserwacji na `kle`: czytelnik myli kolumnę tego roku z zeszłoroczną, także gdy ma złoty wiersz). Mechanizm, bez treningu i bez dodatkowego wywołania: raporty jednego podmiotu przychodzą rok po roku, a każda tabela powtarza kwotę z poprzedniego roku. Serwer trzyma WŁASNĄ odpowiedź na to samo pytanie z raportu za rok t-1. W raporcie za rok t: (1) linia, która ją zawiera, jest linią pytanej wielkości (premia +3 z w rankingu), (2) komórka, która ją zawiera, to kolumna, o którą NIE pytamy: zostaje usunięta z widoku. Samoweryfikacja: zła odpowiedź z zeszłego roku zwykle w nowym raporcie nie występuje, więc kotwicy nie ma i zostaje profil.
Gdzie wchodzi pytanie: to samo pytanie o inny dokument serii. Bramka 0: wobec znanych baz (`cp-500`) luka do wyroczni 12,6 pkt; wobec profilu wyrocznia wiersza daje tylko +0,7, bo 32% pytań psuje wybór kolumny: tę część atakuje usunięcie komórki.
Zasięg offline (wszystkie raporty zbioru): 1493 pary rok do roku; zeszłoroczna ZŁOTA kwota stoi w nowym raporcie w 68% par (długie raporty 78%), w tej samej linii co szukana w 40% (49%).
Praca `kls` (`bkls.py`): Kleister Charity w kolejności dat, dokumenty 12-150 tys. znaków, organizacje w tych samych częściach co w `kle`: tune 652, acc1 650, acc2 500, sealed 958 (nietknięte); zeszłoroczny raport jest w strumieniu dla 26-37% pytań.
**Przewidywanie:** `bs-500` 0,50; `an-500` +4 pkt na wszystkich (ok. +15 na parach z kotwicą); złota odpowiedź z zeszłego roku (`ag`) +8; samo usunięcie ostatniej kwoty w każdym wierszu (`dl`, reguła bez pamięci) +2; powiedzenie kwoty w pytaniu (`ap`) +2; cudza odpowiedź (`ax`) 0.
**Kryteria testu wstępnego (z góry):** `an` minus `bs` z dolnym końcem nad zerem na 652 pytaniach; `an` punktowo nad `dl`, `ap` i `ax`, nad `ax` z dolnym końcem nad zerem. Przejście = literatura i druga praca (seria innych dokumentów). Upadek, gdy `dl` albo `ap` daje tyle samo.

**Runda 163: ODPADŁA w teście wstępnym (15:20 UTC).** 652 pytania strojeniowe `kls`, 500 tokenów: `bs` 0,434 / 0,313 s; `an` 0,445: **+1,1 [-1,4; +3,5]**, na 201 parach rok do roku -0,5 [-5,5; +4,5]; ze ZŁOTĄ odpowiedzią z zeszłego roku (`ag`) +2,6 [+0,2; +5,1] na całości, +8,0 [+3,0; +12,9] na parach; wyrocznia wiersza i komórki (`go`) +5,7 [+3,2; +8,3]. Przyczyna: własna odpowiedź z zeszłego roku jest dobra tylko w 41% par, a 36% ZŁYCH odpowiedzi też znajduje kotwicę (inna wielkość także się powtarza), więc samoweryfikacja jest za słaba; przewidywanie (+4, na parach +15) było za wysokie. Odpowiedź bez czytelnika (liczba przed kotwicą w najlepszym wierszu, offline): ze złotą kwotą 0,61, z własną 0,43 wobec 0,56 czytelnika. Błąd w kodzie znaleziony po teście: komórka zostawała, gdy wiersz tabeli był wzięty za nagłówek; dotyczy 3 z 22 przeczytanych błędów, nie zmienia wyniku. Na `dfq` zeszłoroczna kwota jest wspólna tylko dla 2-9% pytań (pytania się nie powtarzają), więc drugiej pracy nie ma. Kontynuacji nie otwieram.
Kontrole rundy 163 (15:23 UTC): `dl` (bez pamięci: usuń ostatnią kwotę z każdego wiersza z co najmniej dwiema) **+3,4 [+0,3; +6,6]** nad `bs`; `ap` (zeszłoroczna kwota powiedziana w pytaniu) +1,1 [-1,2; +3,5]. Mechanizm przegrywa więc też z regułą bez pamięci. `dl` zostaje tanim stałym ramieniem dla tabel z kolumną zeszłego roku.

Zegar na żywo `evi` (strojeniowe 303, etykieta / cytat / s): `bs-1000` 0,875 / 0,671 / **0,545**, `w-1000` 0,888 / 0,658 / 0,820, `w-1500` 0,891 / 0,676 / 0,979, `lb-1000` (sam BM25) 0,855 / 0,636 / 0,441. `bs` minus `w-1000`: -1,3 [-4,3; +1,7] / +1,2 [-2,4; +4,8] przy -34% czasu. Baza bez rerankera trzyma więc na trzech pracach (cuad -21%, evi -34%, kle -34% wobec `cp-500` przy +12 pkt).

## Pomiar: selekcja kolumn na `dfq` (`dfqcol.py`)
Obserwacja z `kle` (`dl` +3,4: mniej komórek = lepsza odpowiedź niż złoty wiersz): sprawdzam, czy sufit `dfq` rośnie, gdy z tabel znikają kolumny lat, których pytanie nie wymienia (działa na 401 z 543 złotych fragmentów tabel). Ramiona: tabele z rerankerem `t`, z filtrem kolumn `tc`, złote `g` / `gc`, sam BM25 `bc`. Znane sąsiedztwo: próbkowanie kolumn w pytaniach o tabele (TAP4LLM, TableRAG), więc to ramię stałe, nie kandydat. **Oczekiwanie:** `tc-500` +2 nad `t-500`; `gc-500` 0,69 (złote 1000: 0,654). Jeśli `gc` minus najlepsze stałe >= 8 pkt, `dfq` przechodzi bramkę 0.

# Status po 163 rundach (2026-12-30 16:12 UTC)

Zamknięte w tej sesji: 159 (stałe ramię), 160 (TAKEN, stałe ramię), 161 (NARROW, stałe ramię: remis z kontrolami), 162 (odpadła offline), 163 (odpadła w teście wstępnym). Lejek soczewek (wzięte / przyjęte): break-deep 1/0, structure 1/0, stack 1/0, inversion 1/0, result 1/0.
**Mapa:** trzy nowe prace z własnym zadaniem zbioru: `evi` (klasa A, sufit 0), `kle` (granicą jest czytelnik; reguła bge-m3 0,523 bije wszystkie tanie ramiona), `dfq` (całe raporty 10-K; złote minus najlepsza stała +5,8 [+2,3; +9,4], poniżej bramki). Żadna nie przechodzi bramki 0 dla trafności. Sonda 30B-A3B: ta sama trafność co 8B, za to ok. 60% kroku to KV przy 12 x 14k.
**Taksonomia:** `cuad` po profilu +6,0 [2,1; 9,5] do złotego widoku, samym pokryciem +3,0: zamknięte. **Dochodzenia:** `q8_0` + DFlash2: przyczyna wskazana w kodzie (kopia KV do f16), pomiar rozstrzygający niewykonany, znane upstream.
Cztery sygnały: (1) przyjęte zmiany: 0; (2) testy wyraźnie nad zerem nad aktywną bazą i ślepymi na własnym zadaniu, tylko strojeniowe: profil `bs-1000` na cuad +3,2 [+0,4; +6,0] nad `w-1000` przy -21% czasu; (3) elementy własne: 0 (remis z AutoTAR i Task Cascades); (4) najlepszy trop: selektor bez rerankera dla stałych pytań, -21 do -34% czasu serwera przy tej samej trafności na umowach i pracach klinicznych, z części publikowanych.
Biegnie: tmux `sq` (`logs/sq.sh`, log `logs/sq.log`): `live161.py kle ... full`, potem `dfqcol.py`, `live161.py kle rule-1000 ...`; tmux `tomoe` (`logs/toMoe.sh`) po opróżnieniu kolejki stawia 30B-A3B i ładuje `logs/sq.moe` (LongBench-v2 i `ldep` z myśleniem: czy jest Reżim B na MoE).

Wyniki 16:20-16:28 UTC. `kle`: cały dokument **0,560** (4 s z okładem na pytanie, 31 min na 300), reguła bge-m3 3000 0,523 (1,985 s), profil `bs-500` 0,437, `cp-3000` 0,430. Cały minus reguła +3,7 [-1,0; +8,7], minus profil +12,3 [+6,7; +18,0]. Złoty wiersz (0,443) nie jest tu sufitem: czytelnik potrzebuje kontekstu tabeli. Wobec najlepszej stałej bazy `kle` nie przechodzi bramki 0.
`dfq`, selekcja kolumn (309, zwięźle): tabele z nagłówkiem `t-500` **0,605** (0,338 s), z filtrem lat `tc-500` 0,563 (**-4,2 [-6,8; -1,6]**), złote `g-500` 0,660, złote z filtrem `gc-500` 0,625 (-3,6 [-6,5; -0,6]). Oczekiwanie było odwrotne (+2): usuwanie kolumn szkodzi. Najlepsza stała baza na `dfq` to teraz `t-500`; luka do złotych 5,5 pkt. `dfq` zamknięte dla ideacji trafności.

Sonda MoE, wyniki 2 (16:28-17:30 UTC). `ldep` (własne zadanie, 170 strojeniowych, ocena `sc`): cały dokument z myśleniem **0,453** (9,707 s na pytanie przy 8 workerach, 870 tokenów, dokument w pamięci prefiksu), 8B: `ce-1000` zwięźle 0,354 (+9,9 [+4,2; +15,8]), złote 1000 z myśleniem 0,437, reguła z myśleniem 0,363 (+9,0 [+3,8; +14,7]). `cp-3000` z myśleniem na MoE: w toku, po 84 pytaniach luka +5,9 [-0,8; +13,3]. `kle` z myśleniem (120 pytań, `bs-1000`): 0,517 wobec 0,475 (+4,2 [-4,2; +12,5]) przy 7,06 s i 1396 tokenach: myślenie się nie opłaca.
Udział KV na `ldep` z całym dokumentem: krok przy 12 x 26k ok. 139 ms, z tego KV ok. 106 ms (76%); prefiks wspólny dla ok. 9 pytań na dokument. **Bramka 0 (czas) spełniona dla tej pracy na MoE**, o ile cały dokument jest wyraźnie trafniejszy niż selekcja.

## Runda 164: myśl nad całym dokumentem, potem tylko bloki, o których myśli (`engine-kv`)
Mechanizm: dokument leży raz w KV (slot-opiekun, komórki wspólne). Każde pytanie czyta CAŁY dokument przez pierwsze T = 300 tokenów myśli; potem BM25 -> reranker pytany treścią tej myśli (i pytaniem) wybiera 3000 tokenów dokumentu, a sekwencja tego żądania puszcza pozostałe komórki dokumentu (`seq_rm`, bez przesuwania pozycji, inne sloty zachowują swoje). Reszta myśli czyta ok. 4k zamiast 26k komórek. Łatka `engine/shed.patch` (tylko serwer), pisze subagent.
Literatura przed łatką: **NARROW** (LookAway 2611.24259 chowa komórki w trakcie odpowiedzi, z wariantem wycofania po K tokenach; wolny zostaje wybór bloków przez wyszukiwarkę pytaną myślą, z zegarem przy 12 slotach). Oznaczone jako cienkie.
Ramiona (`ldep` strojeniowe, MoE, 12 slotów + opiekun): `full`; `ts` nasze (T=300, 3000 tokenów); `wd` wycofanie całego dokumentu po T (najmocniejszy znany rywal), T=300 i 512; `rn` losowe bloki tego samego rozmiaru po T; `q0` bloki wybrane pytaniem od początku; `cp-3000` te same fragmenty jako świeży tekst.
**Przewidywanie:** krok po odjęciu ok. 50 ms zamiast 139; czas całkowity `ts` ok. 0,6x `full`; trafność `ts` -1 pkt od `full`, `wd-300` -5, `rn` -4, `q0` -4.
**Kryteria testu wstępnego (z góry):** (1) zegar: `ts` co najmniej 20% krótszy niż `full` z wliczonym selektorem; (2) `ts` punktowo nie gorszy niż `full` o więcej niż 3 pkt; (3) `ts` nad `wd-300` i nad `rn` punktowo o co najmniej 3 pkt. Upadek na (3) = selekcja nic nie dodaje do wycofania dokumentu.

Runda 164, silnik (17:45 UTC): `engine/shed.patch` (+138 linii, tylko serwer: pola `kv_drop`, `kv_drop_after`, kopia prefiksu także z bezczynnego slotu), obraz `shed-b13793`, zbudowany i sprawdzony. Testy CPU: bez `kv_drop` wyjście jak w stock 10/10; po odjęciu zakresu z faktem model go nie cytuje, sąsiedni slot nadal tak; 5,5k odjętych komórek: 94-99 -> 26-40 ms na token. Ograniczenie z kodu: gdy w porcji jest też czytanie promptu, kroki liczą wszystkie sloty razem i oszczędność maleje.
`ldep` think, MoE, stock, komplet: `cp-3000` 0,419 / **6,846 s** (1016 tokenów, 12 workerów); cały dokument minus `cp-3000` tylko **+3,4 [-1,0; +7,9]**. Poprzeczka dla `ts`: szybciej niż 6,85 s i trafniej niż 0,419.
Biegnie: kolejka `sq`, `shed164.py ldep tune 170 ts-300-3000 wd-300 full rn-300-3000 q0-3000` (NP=14, 12 roboczych + 2 opiekunów), wiersze `output/explore/sel/shed164.jsonl`, ok. 2 h; rozstrzyga kryteria rundy 164.

**Runda 164: ODPADŁA w teście wstępnym (18:29 UTC).** `ldep` strojeniowe 170, 30B-A3B, silnik `shed`, 12 roboczych slotów + 2 opiekunów, zegar z selektorem i czytaniem dokumentów:
| ramię | F1 | s na pytanie | tokeny | odjęte komórki |
|---|---|---|---|---|
| cały dokument (stock, 8 workerów) | 0,453 | 9,71 | 870 | 0 |
| `ts-300-3000` nasze | 0,420 | 8,76 | 922 | 18,5k |
| `wd-300` cały dokument znika po 300 tokenach | 0,423 | 7,03 | 875 | 21,4k |
| `cp-3000` te same 3000 tokenów jako tekst (stock) | 0,419 | 6,85 | 1016 | - |
`ts` minus `wd-300` -0,2 [-3,8; +3,4]; minus cały dokument -3,3 [-7,3; +0,3]; minus `cp-3000` +0,1 [-4,5; +4,7]. Kryterium 3 (co najmniej +3 nad wycofaniem) i 2 (najwyżej -3 od całego) niespełnione. **Wybrane bloki nie dają nic ponad wycofanie dokumentu**, tak jak ostrzegały dane LookAway. Przewidywania: czas `ts` 0,6x `full` (wyszło ok. 0,9x, przy innej liczbie workerów), trafność -1 (wyszło -3,3), `wd-300` -5 (wyszło -3,0).
Przyczyna czasu: 300 z ok. 900 tokenów i tak czyta cały dokument, a reranker pytany myślą czekał 5 s w tłoku. Dowód w 3000 tokenach: pytaniem 0,545 (reranker) / 0,521 (BM25), myślą 0,565 (reranker, 146 pytań) / 0,608 (BM25). Nawet darmowy selektor nie zejdzie poniżej `cp-3000`, bo luka całego dokumentu nad `cp-3000` to tylko +3,4. Kontynuacji nie otwieram (remis z kontrolą).
Biegnie: `shed164.py ldep tune 170 q0-3000 full` (widok KV wybrany pytaniem od początku i czysty zegar całego dokumentu przy 12 slotach; pomiar do faktów, nie zmienia werdyktu).

**Korekta rundy 164 i mapy `ldep` (19:17 UTC).** Cały dokument powtórzony na silniku `shed` przy 12 slotach: **0,424 / 9,641 s** (862 tokeny), wcześniejszy przebieg 0,453 (-2,9 [-6,9; +0,8], to samo pytanie i model, próbkowanie 0,6): różnica przebiegów jest tak duża jak "luka", którą mierzyłem. `q0-3000` (widok KV wybrany pytaniem od początku, bez ponownego czytania) 0,426 / 6,987 s. Wszystkie pięć ramion leży w 0,419-0,426: cały dokument minus `cp-3000` +0,5 [-4,5; +5,7], minus `wd-300` +0,1 [-4,1; +4,3].
Wobec całego dokumentu z tego samego silnika: `ts` -0,4 pkt [-3,8; +3,1] (kryterium 2 punktowo spełnione), czas -9% zamiast -20% (kryterium 1 niespełnione), nad `wd-300` -0,2 (kryterium 3 niespełnione). Werdykt bez zmian: odpadła.
**Wniosek:** na `ldep` z myśleniem na 30B-A3B cały dokument nie daje nic nad 3000 wybranych tokenów, więc Reżimu B tam nie ma. Trzymanie komórek z oryginalnymi pozycjami nie szkodzi (`q0` minus ten sam widok jako tekst +0,7 [-3,1; +4,6]), inaczej niż w "Warm budget" (-4,1, z przesuwaniem pozycji i na innej pracy).
Nauka: przy próbkowaniu w trybie myślenia sufit trzeba mierzyć dwoma przebiegami, zanim otworzy rundę.

Biegnie: tmux `q8ab` (`logs/q8ab.sh`, log `logs/q8ab.log`, wiersze `output/explore/loop3/stack121.jsonl`, etykiety `ab-n1-*`, `ab-n2-*`): pomiar rozstrzygający dochodzenia `q8_0 KV` + DFlash2.

Przegląd rund 159-164 zapisany w `ideas/review-164.md`; część A wpisana do `.claude/agents/ideator.md`; część B (5 zmian w `CLAUDE.md`) czeka na właściciela.
Poprawki po przeglądzie:
* **LongBench-v2 nadal niezmierzony.** O 16:28 UTC `full` zwrócił 131 błędów w 5 s (kolejka ruszyła, zanim serwer z nowym modelem wstał), a `cp-3000`/`rand-3000` padły na rerankerze (za długie zapytanie z opcjami); wiersze błędów usunięte, zapytanie skrócone w `w.py`, powtórki nie było. Brak Reżimu B opiera się więc na jednej pracy i jednym modelu.
* Zdanie "ta sama trafność" o `bs` w bloku statusu z 16:12 było za mocne: na `evi` etykieta -1,3 [-4,3; +1,7] nie mieści się w -3; na `kle` `bs-500` przegrywa z regułą o 8,7 [3,7; 13,7].
* `kle`, cały dokument: 6,2 s na pytanie, nie 4 s.
* Rundy 163 i 164 otworzyłem z sufitem mierzonym wobec za słabej bazy: to błąd bramki 0, nie tylko pomysłów. W 164 łatka ruszyła, zanim był pełny wynik `cp-3000`.

## Sprawdzenie stałego ramienia na nietkniętych pytaniach (20 min GPU, po `q8ab`)
`cuad` acc3 (261) i `evi` acc1 (302), `live161.py`, strumień od pustej pamięci, selektor w zegarze: `bs-1000`, `w-1000`, `lb-1000`. To NIE jest odbiór metody (161 jest zamknięta), tylko przedział dla ramienia, które artykuł mógłby cytować. **Przewidywanie:** cuad `bs` minus `w` +1,5 przy -20% czasu; evi etykieta -1, czas -33%, `lb` -2. **Zdanie "taniej przy tej samej trafności" zostaje tylko tam, gdzie cały przedział leży nad -3.**

## Dochodzenie `q8_0 KV` + DFlash2: ZAMKNIĘTE, `explained: yes` (19:36 UTC)
Pomiar (`logs/q8ab.sh`, stock b13793, bez `--kv-unified`, 12 workerów, 24 pytania, f16/q8/q8/f16), ms na cykl weryfikacji: `n-max 1` (2 kolumny, jądro VEC czyta q8_0 w miejscu) f16 211,4, q8 208,4: **-2,5 [-6,7; +1,6]**; `n-max 2` (3 kolumny, jądro MMA) f16 233,9, q8 288,4: **+55,1 [+51,6; +58,8]**; tokeny na cykl bez zmian. Kara pojawia się dokładnie na przejściu VEC -> MMA: przed MMA `launch_fattn` przepisuje całe żywe KV do f16. Hipotezy zapisu (+12 / +18) i szumu (0±8) odpadły. Wielkość wyszła ponad przewidywanie (+38-48): ok. 36 ms tłumaczą bajty, reszta (ok. 19 ms) prawdopodobnie wolniejszy konwerter dla nieciągłego układu, niezmierzone.
Koszt: 13,9-19,2% ściany (Q4_K_M 13,9, Q8_0 16,5, NVFP4 19,2) i tylko z `q8_0 KV`; przy f16 KV zero. Naprawa znana (szkic PR #31802, `master` nadal bez niej), a wobec f16 dałaby najwyżej ok. 1,6-4,7% przy 3,3k tokenów. **Rundy `cause` nie otwieram** (publikowane i za małe). Zalecenie: z głowicą szkicową zostać przy f16 KV.

**Wynik sprawdzenia ramienia na nietkniętych pytaniach (19:32-19:51 UTC, selektor w zegarze):**
| praca | `bs-1000` (CPU) | `w-1000` (BM25 -> reranker) | `lb-1000` (BM25) | `bs` minus `w` | czas |
|---|---|---|---|---|---|
| cuad acc3 (261) | 0,597 / 0,753 s | 0,559 / 0,919 s | 0,485 / 0,608 s | **+3,9 [+0,5; +7,2]** | -18% |
| evi acc1 (302), etykieta | 0,828 / 0,537 s | 0,815 / 0,809 s | 0,818 / 0,462 s | +1,3 [-2,0; +4,6] | -34% |
| evi acc1, cytat | 0,728 | 0,686 | 0,703 | **+4,2 [+1,4; +7,1]** | |
Oba przedziały leżą nad -3, więc zdanie "taniej przy co najmniej tej samej trafności niż BM25 + reranker" jest teraz poparte na dwóch rodzajach dokumentów i nieużywanych pytaniach; zysk nie zmalał wobec strojeniowych (przewidywałem +1,5 i -1). Na `evi` sam BM25 jest jeszcze tańszy, a `bs` przewyższa go niepewnie (+1,0 [-2,3; +4,3] / +2,5 [-0,8; +5,8]); na cuad wyraźnie (+11,2 [+7,1; +15,2]).
To NADAL nie jest metoda nasza: części są publikowane, a regresja TF-IDF na tych samych cytatach daje ten sam dowód (offline). Kryterium (b) rundy 161 nie było sprawdzane na odpowiedziach i rundy nie otwieram ponownie. `cuad` acc3 i `evi` acc1 są od teraz strojeniowe. Zapieczętowane zestawy nietknięte.
Biegnie do końca limitu: LongBench-v2 na 8B z myśleniem (`cp-3000`, potem `full` przy 8 workerach).

LongBench-v2, 8B z myśleniem (19:51-20:48 UTC, przerwane limitem): `cp-3000` 0,365 (137 pytań, 6,86 s, 1835 tokenów, 19 urwanych, 20 bez odpowiedzi 1-4), cały dokument 0,333 na 69 pytaniach; w parach -7,2 [-18,8; +5,8]. Traf to 0,25. Oczekiwanie (0,45 / 0,42) było za wysokie. Wiersz mapy niepełny (brak ślepych ramion), nic nie wskazuje na klasę B dla 8B.

# Status po 164 rundach (2026-12-30 20:48 UTC, KOŃCOWY)

Zamknięte w sesji: 159-164 (6). Stałe ramiona 3 (159 control, 160 TAKEN, 161 control), odpadłe 3 (162 offline, 163 small, 164 control). **Przyjętych 0.** Lejek soczewek (wzięte / TAKEN / NARROW / z testem odpowiedzi / przyjęte): break-deep 1/0/1/1/0, structure 1/0/0/1/0, engine-kv 1/0/1/1/0, stack 1/1/0/1/0, inversion 1/0/0/0/0, result 1/0/1/1/0.
**Mapa i sufity** (najlepsze stałe ramię wobec sufitu): `evi` 0, `kle` +3,7 [-1,0; +8,7], `dfq` +5,5, `ldep` z myśleniem na 30B-A3B +0,5 [-4,5; +5,7], `cuad` po profilu +6,0 [+2,1; +9,5], LongBench-v2 niepełny (-7,2 [-18,8; +5,8]). **Żadna praca nie przechodzi bramki 0 wobec najmocniejszego stałego ramienia.**
**Przepis:** aktywna baza, bez elementu własnego. **Taksonomie:** `cuad` (30 błędów). **Dochodzenia:** `q8_0 KV` + DFlash2 zamknięte, przyczyna udowodniona (kopia KV do f16 przed jądrem MMA).
Cztery sygnały:
1. Przyjęte zmiany: 0.
2. Testy wyraźnie nad zerem nad BM25 + reranker na nietkniętych pytaniach własnego zadania: ramię `bs-1000` na cuad acc3 +3,9 [+0,5; +7,2] przy -18% czasu; evi acc1 cytat +4,2 [+1,4; +7,1], etykieta +1,3 [-2,0; +4,6] przy -34%. Ślepe ramiona pobite tylko na strojeniowych i przy mniejszym budżecie.
3. Elementy własne: 0 (`bs` składa się z części publikowanych i remisuje offline z regresją TF-IDF i Task Cascades).
4. Najlepszy trop: ten sam selektor na CPU zamiast sieci neuronowej dla stałych pytań, jako wynik systemowy.

**Co dowodzą dane:** na zmapowanych pracach z modelem 8B (i w sondach 30B-A3B) jakieś opublikowane stałe ramię dochodzi do sufitu na mniej niż 8 pkt, a najlepsze ramię zależy od rodzaju dokumentu (historia pytania w umowach, bge-m3 w raportach organizacji, tabele z nagłówkiem w 10-K, reranker gdzie indziej). To materiał na artykuł empiryczno-systemowy (mapa, prawa kroku, zegary selektorów), a nie na metodę. Nie dowodzą, że metoda nie istnieje: kod, dokumenty z nadpisywanym stanem i ślady agentów są niezmierzone.
**Rekomendacja dla właściciela:** (a) zdecydować, czy artykuł idzie w stronę empiryczno-systemową; (b) część B przeglądu (`ideas/review-164.md`), najpierw: sufit liczony wobec najlepszego stałego ramienia i dwa przebiegi przy próbkowaniu; (c) jeśli szukać dalej: jedna praca z kodem i jedna z nadpisywanym stanem.
Zapieczętowane zestawy (cuad, evi, kle, kls, dfq, ldep, loogle, locomo, narr, meet, gov) nietknięte.
Stan maszyny: nic nie biegnie; `llm` = `stock-b13793` z Qwen3-8B i głowicą DFlash2 (flagi odniesienia), `embed` = `latest`, `rerank` = `stock-b13793`. Kolejka `sq` zamknięta (start: `tmux new-session -d -s sq "nohup ./logs/sq.sh > logs/sq.log 2>&1"`). Nowe: `models/Qwen3-30B-A3B-Q4_K_M.gguf` (18,6 GB), obraz `shed-b13793`, `engine/shed.patch`.

## Zasady po przeglądzie 164 i start kolejnej sesji (2026-12-30 20:58 UTC, wpis sesji właściciela)
Właściciel przyjął część B przeglądu (`ideas/review-164.md`); 5 zmian jest w `CLAUDE.md`:
1. bramka 0 (trafność) liczona wobec NAJLEPSZEGO stałego ramienia (co najmniej `rule-3000`, BM25 -> reranker i każde przyjęte ramię dla tego rodzaju dokumentu), a ramiona z próbkowanym myśleniem biegną dwa razy;
2. bramka 0 (czas): udział mierzony na najszybszym stałym ramieniu o tej samej trafności, nigdy na samym całym dokumencie; bez wyraźnej przewagi całego dokumentu nie ma łatki odejmującej KV;
3. łatka silnika: literatura i wersja tekstowa tego samego widoku PRZED łatką;
4. stałe ramię, które artykuł ma cytować, idzie na nietknięte pytania dwóch prac z najprostszymi kontrolami i nie liczy się do `METHOD CONFIRMED`;
5. zadanie z błędem albo ponad 5% wierszy błędów jest zapisane w tej samej turze, a praca zostaje "niezmierzona".

Poprawione też trzy nieaktualne zdania o faktach w `CLAUDE.md` (numeracja rund; `q8_0 KV` + DFlash2 zamknięte; zapas `cuad` i `ldep` według stanu z 20:48 UTC).
Decyzji o kierunku artykułu (rekomendacja (a) statusu końcowego) właściciel jeszcze nie podjął. Kierunek na tę sesję wynika z bramki 0 i z przeglądu: żadna praca nie przechodzi bramki, więc najpierw mapa, bez ideacji: dokończyć LongBench-v2 (ślepe ramiona, cały dokument, dwa przebiegi przy myśleniu), jedna praca z kodem i jedna z nadpisywanym stanem, każda wobec najlepszego stałego ramienia. Jeśli żadna nie przejdzie bramki, napisać to wprost w statusie końcowym zamiast otwierać rundy.
Stan przy starcie: nic nie biegnie, `llm` na flagach odniesienia (`stock-b13793`, 8B + głowica), poprzednia sesja wypchnięta (`67512e8`).

## Start sesji (2026-12-30 21:05 UTC, limit 2026-12-31 06:57 UTC)
Najpierw mapa, bez ideacji. Kolejka `sq` (tmux `sq`, `logs/sq.sh`, log `logs/sq.log`): `map.py lbv think 137 12 head0 rand-3000 lead-3000`, potem dokończenie `full` przy 8 workerach (wiersze `output/explore/sel/map.jsonl`). Rozstrzyga: czy LongBench-v2 na 8B ma w ogóle efekt wyboru (oczekiwanie: ślepe 0,32-0,35, czyli brak; cały dokument 0,35).
Równolegle, na CPU: przygotowanie nowych prac: PersonaMem (rozmowy z nadpisywanymi preferencjami, wybór z 4), kod (RepoBench / LongCodeQA), śledzenie stanu (BABILong / MemoryAgentBench).

## Pomiar: trzy nowe prace (przygotowanie 2026-12-30 20:58-21:09 UTC, `scratch/sel/bnew.py`)
* `rb` / `rj`: RepoBench-P v1.1 (Python / Java, repozytoria z X-XII 2023), zadanie własne: następna linia pliku; dokument = kody zaimportowanych modułów, 30-120 tys. znaków, co najmniej 4 fragmenty; pytania, których linia stoi dosłownie w dokumencie, wyrzucone; do 6 pytań z repozytorium, repozytoria nie przechodzą między zbiorami. rb: tune 300, acc1 303, acc2 78, sealed 703; rj: tune 301, acc1 303, sealed 682. Złoto: numer fragmentu ze zbioru, w nim definicje nazw z następnej linii. Miara: trafienie co do znaku (bez odstępów), obok podobieństwo edycyjne.
* `pm`: PersonaMem-v1 32k (rozmowy, preferencje zmieniają się w czasie, wybór z 4), 589 pytań, 20 osób: tune 291, acc1 298 (za mało na sealed, 128k do dobrania). Bez oznaczonego złota.
* `bl`: BABILong qa1-qa5, 16k i 32k: tune 250, acc1 200, sealed 550. Złoto: zdania bAbI o przedmiocie i o każdym, kto go trzymał (`scratch/sel/facts.py`).
Offline (`offnew.py`, tune): `rb` BM25 trzyma 0,198 / 0,302 definicji przy 500 / 1000 tokenów (los 0,017); `bl` BM25 trzyma całe złoto w qa2 u 3% / 6% pytań (1000 / 3000 tokenów), w qa3 u 0%, w qa1, qa4, qa5 prawie zawsze przy 3000. Złoto mieści się w 440 tokenach (mediana).
Oczekiwanie przed biegiem (tryb krótki, 150 pytań): `bl` gold 0,75, `cp-3000` 0,50, cały 0,50; `rb` bez dokumentu 0,15, `cp-1000` 0,22, gold 0,30, cały 0,25; `pm` cały 0,45, `cp-3000` 0,50, los 0,40.
Offline na kodzie: szkielet (same linie `class`/`def`/stałe wszystkich modułów, ślepy na pytanie, publikowany: Hierarchical Context Pruning, mapa repozytorium) ma 0,957 linii definicji potrzebnych nazw w ok. 1400 tokenach (mediana); BM25 0,300 / 0,642 przy 1000 / 3000; reranker 0,151 przy 1000 (gorszy od BM25). Najlepszym stałym ramieniem na kodzie będzie więc pewnie szkielet, nie reranker.

## Restart sesji przez właściciela (2026-12-30 21:11 UTC, wpis sesji właściciela)
Sesja z 20:57 UTC zatrzymana po 13 minutach tylko po to, by przesunąć limit: **nowy limit 2026-12-31 09:00 UTC** (10:00 czasu polskiego). Wpisy powyżej ("Start sesji", "Pomiar: trzy nowe prace") są jej i pozostają ważne; skrypty w `scratch/sel/` (`bnew.py`, `offnew.py`, `facts.py`). Kolejka `sq` NIE została zatrzymana: biegnie `map.py lbv think 137 12 head0 rand-3000 lead-3000`, a lista `logs/sq.txt` czeka w stanie, w jakim ją zostawiono (ostatnia zmiana listy mogła zostać przerwana w połowie: sprawdzić przed analizą). Kierunek bez zmian: najpierw mapa, bez ideacji.

## Start sesji po restarcie (2026-12-30 21:15 UTC, limit 2026-12-31 09:00 UTC)
Bieg `lbv think rand-3000` przerwany na 72/137 (wiersze zapisane, dobieg na końcu kolejki): nowe prace idą pierwsze. Stan LongBench-v2 na 8B: `cp-3000` 0,365 (137), cały 0,333 (69), los 0,306 (72): wybór prawie nic nie daje.
Kolejka `sq` (lista `logs/sq.txt`, log `logs/sq.log`, wiersze `output/explore/sel/map.jsonl`): bl, rb, pm w trybie krótkim (150 pytań), potem reszta lbv. Rozstrzyga: która nowa praca przechodzi bramkę 0. Obraz `stock-b13793`.

## Pomiar: pięć nowych prac (2026-12-30 21:12-21:58 UTC, `map.py`, `stock-b13793`, 150 pytań strojeniowych, tryb krótki)
* `rb` (RepoBench-P, następna linia): trafienie co do znaku bez dokumentu 0,147, szkielet 0,133, BM25-1000 0,147, złote definicje 0,154 (136/150); podobieństwo edycyjne złoto minus nic -1,7 [-6,9; +3,5]. Model 8B nie korzysta z dokumentu. **Odpada** (`rj` tak samo, nie mierzone), reszta ramion zdjęta.
* `bl` (BABILong qa1-5): złoto-3000 0,673, `cp-3000` 0,600, `rule-3000` 0,577, `cp-1000` 0,560, los 0,227, początek 0,180. Na qa2 / qa3: złoto 0,39 / 0,58, `cp-3000` 0,15 / 0,37. Zapas siedzi w pytaniach o stan po kilku krokach; złoto bez wypełniacza i z myśleniem w kolejce (oczekiwanie 0,85 wobec 0,55 dla `cp-3000`).
* Nowe `mhr` (MultiHop-RAG: wiadomości, 2-4 artykuły z dowodem, dokument = złote artykuły + najbliższe z korpusu, 100 tys. znaków; tune 300, acc1-3 po 301, sealed 904; artykuły mogą się powtarzać między zbiorami, zestaw złotych artykułów nie) i `nhq` (NovelHopQA: ciągłe okno powieści 100 tys. znaków ze wszystkimi złotymi akapitami, pytania o szerszym rozrzucie wyrzucone; książki nie przechodzą między zbiorami; tune 318, acc1 333, acc2 188, sealed 731). Skrypt `scratch/sel/bnew2.py`.
  Offline: komplet dowodów przy 1000 / 3000 tokenów z BM25: `mhr` 0,293 / 0,460, `nhq` 0,580 / 0,740; los 0,02-0,12 zdań dowodowych.
  Oczekiwanie: `mhr` złoto 0,80, `cp-1500` 0,68, cały 0,65, ślepe 0,45; `nhq` złoto 0,45, `cp-1000` 0,36, cały 0,33, ślepe 0,12.
* **Wyniki 22:35 UTC, tryb krótki, 150 pytań:** `mhr`: `cp-1000` 0,873, `cp-1500` **0,913**, `cp-3000` 0,887 (bieg zatrzymany przed złotem i ślepymi: sufit nad 0,913 nie da pewnych 8 pkt), klasa A. `nhq`: `cp-1000` **0,414**, złoto-1000 0,411 (-0,3 [-4,0; +3,0]), `cp-3000` 0,394: klasa A, miarę F1 ograniczają długie wzorce. `bl` cały dokument 0,606 (94 pytania; -38 pkt dla losu), `cp-3000` wobec całego +2,1 [-8,5; +12,8].
* Poprawka harnessu: przy mniej niż 12 workerach każdy worker trzyma swój slot, a sloty są czyszczone na początku (`lib.run`); inaczej stare prompty z 12 slotów zapychają 288 tys. komórek i odczyt trwa minuty. Dotyczy wszystkich czasów `full` przy 8 workerach sprzed 21:58 UTC (nie do cytowania).

## Pomiar: OAKS-Novel `oan` (przygotowanie 2026-12-30 22:55 UTC, `scratch/sel/boan.py`)
OAKS (ACL 2026, github.com/adobe-research/OAKS): 435 pytań wyboru do 19 powieści, odpowiedź zmienia się średnio 4,7 raza; zadanie własne: stan na końcu tekstu podanego do chwili t. Jedno pytanie na każdy stan (losowe t wewnątrz odcinka, w którym stan trwa, t >= 4), bez stanów "nie wiadomo". Książki nie przechodzą między zbiorami: tune 314 (3 książki), acc1 310 (4), sealed 671 (8), acc2 399 (4). Dokument: mediana ok. 70 tys. tokenów. Dowody oznaczone przez autorów.
Offline (100 pytań), udział pytań, w których widok trzyma dowód OBECNEGO stanu, przy 1000 / 3000 tokenów: BM25 0,10 / 0,24; BM25+reranker samym pytaniem 0,19 / 0,26; pytaniem z odpowiedziami do wyboru 0,40 / 0,67; osobne zapytanie na każdą odpowiedź (`po`) 0,59 / 0,70; ostatnie tokeny tekstu (`tail`, ślepe) 0,23 / 0,39; los 0,02 / 0,08.
Oczekiwanie (tryb krótki, 150 pytań): złoto-1000 0,75; `po-3000` 0,50; `cpo-3000` 0,48; `cp-1000` 0,35; `tail-3000` 0,40; los 0,25.
Złoto na `bl` z myśleniem przy 500 tokenach: qa2 0,39, qa3 0,26, bo widok "wszystko o przedmiocie" gubi poprzednie zdanie o tej samej osobie ("wzięła TAM mleko"); minimalny widok wymaga wiązania wstecz.
* **Wyniki `oan`, tryb krótki, 150 pytań (23:11 UTC):** złoto-1000 **0,667**; `cpo-3000` **0,560** (najlepsze stałe); `po-1000` 0,540, `po-3000` 0,540; `cpo-1000` 0,460; `tail-3000` 0,380; `cp-1000` 0,327; los-1000 0,127. Złoto minus `cpo-3000` +10,7 [+2,7; +18,7]: punktowo ponad 8 pkt, dolny koniec niżej.
* **Taksonomia `oan` (miner, 30 wygranych złota i 50 błędów złota czytane ręcznie):** brak dowodu obecnego stanu 58% luki (46 z 62 poza pierwszą dziesiątką BM25, powtórzone na 163 innych pytaniach: 30,7% [23,3; 38,0]); nowszy dowód w widoku, a model bierze starszy stan 32% (`po` minus złoto, oba dowody w widoku: +14,5 [1,8; 25,5] przy 1000, +15,5 [7,0; 25,4] przy 3000). Od 1000 do 3000 tokenów dowodów przybywa (88 -> 104), a trafność stoi. 18 z 50 błędów złota to etykiety nie do rozstrzygnięcia (sufit bez nich ok. 0,76).
  Zastrzeżenia: złoto ukrywa konkurencyjne stany (22/150 widoków ma dowód innego stanu, `cpo-3000` 103/150); `po-1000` ma 0,435 bez dowodu w widoku, więc model może pamiętać powieści. W kolejce ramiona `none-0` (bez dokumentu) i `ga-1000` (złoto wszystkich stanów); jeśli `ga` spadnie do ok. 0,56, zapas z wyrzucania starych stanów siedzi tylko w ukrywaniu.
* **`bl` z myśleniem:** złoto-500 0,727, `cp-3000` 0,693 (137/150); qa2 / qa3: 0,39 / 0,26 wobec 0,19 / 0,33.
* **Kontrole i ramiona `oan` (23:20-23:42 UTC, 150 pytań):** bez dokumentu 0,160 (pamięć powieści nie niesie wyniku); `ga-1000` (dowody WSZYSTKICH stanów) 0,640 = +8,0 [0,0; +16,0] nad `cpo-3000`; `gx` (same złote fragmenty obecnego stanu, 500 tokenów z pytaniem) 0,780; `rule-3000` 0,447; `lead-3000` 0,187; `tail-1000` 0,280. Dopełnienie złota 800 tokenami innych fragmentów kosztuje 11 pkt (0,780 -> 0,667).
  Świeżość: `lam-500/1000` (najlepsza ocena po odpowiedziach + 2 log świeżości) 0,527 / 0,547, front Pareto `sky-500` 0,507, sama pierwsza warstwa 0,507, bez świeżości `mxo-500` 0,527. Offline świeżość podnosi obecność dowodu (0,503 -> 0,596 przy 500), odpowiedzi NIE rosną. Nie otwieram z tego rundy.
  Offline (314 pytań) najsilniejsze stałe ramię: hybryda BM25 + bge-m3 (20 na odpowiedź) -> reranker, najlepsza ocena: dowód 0,471 / 0,583 / 0,764 przy 500 / 1000 / 3000, z 2 log świeżości 0,586 / 0,697 / 0,806. Koszt: osadzenie całej powieści.
* **`fc` (FactConsolidation, MemoryAgentBench, 32 tys. tokenów, 200 pytań strojeniowych: 100 jednoskokowych sh, 100 wieloskokowych mh; jednostka = jeden fakt; `scratch/sel/bfc.py`; acc1 = 64k 200, acc2 = 262k 200, brak sealed: źródło ma 800 pytań):** `cp-250` 0,490 (sh 0,93, mh 0,05), `cp-1000` 0,410 (sh 0,80, mh 0,02), los 0,040. Więcej tekstu szkodzi (-8,0 [-13,0; -3,5]). Cały zapas w mh.

## Runda 165: Domknięcie z granicą kolejności (order-bounded closure), soczewka break-deep (2026-12-30 23:45 UTC)
**Mechanizm** (`scratch/sel/clo.py`, sam CPU, bez modelu w selektorze): jednostka = linia albo zdanie. (1) ziarna: jednostki pasujące do słów pytania; (2) zastąpienie: linia o tym samym początku (co najmniej 60% słów, w tym rzadkie) i innym końcu wypiera wcześniejszą; (3) każda zatrzymana jednostka dociąga dla każdej swojej nazwy (nazwa = słowo pisane w dokumencie prawie zawsze wielką literą, oraz fraza zamykająca) jednostki ważne w TYM miejscu tekstu: najbliższe wcześniejsze i najnowsze o tej nazwie, do 4 kroków, do 400 tokenów. Pytanie wchodzi przez ziarna. Zero list relacji i słowników pod zbiory.
**Bramka 0:** `bl` złoto-3000 minus `cp-3000` +7,3 [-0,7; +15,3], na qa2/qa3 0,39/0,58 wobec 0,15/0,37 (złoto z wypełniaczem zaniża sufit); `fc` mh 0,05 przy najlepszym stałym, offline odpowiedź w domknięciu 0,81.
**Offline (strojeniowe, odpowiedź w widoku):** `fc` mh 0,81 przy medianie 128 tokenów (linie BM25-400: 0,22; ta sama procedura z losowych ziaren 0,12), `bl` qa2 0,96, qa3 0,94 przy 90 tokenach (BM25-400 linii 0,00 / 0,00; losowe ziarna 0,09 / 0,06). Bez kolejności (`unc`): mh 0,76, qa2 0,89, qa3 0,69 przy 400 tokenach.
**Kryteria sukcesu (przed biegiem), tryb krótki, `fc` tune 200 + `bl` tune 150:** `obc-400` nad najlepszym stałym ramieniem (`cp-250`/`cp-1000`/`cp-3000`, `lb`, `lc`) na OBU pracach z dolnym końcem CI > 0 i punktowo >= 3; nad oboma ślepymi (`obr`, `obl`) CI > 0; czas serwera nie większy.
**Zabicie:** `fc` mh < 0,30; albo `bl` qa2 < 0,45; albo `unc` w 3 pkt na obu; albo Self-Ask (`iter-250`, do 4 wyszukiwań, "nowszy wygrywa") w 3 pkt przy nie większym czasie na obu.
Przewidywanie: `fc` 0,70, `bl` 0,72, `iter` na `fc` 0,65.
Bieg: kolejka `sq`, `r165.py`, wiersze `output/explore/sel/r165.jsonl`.

## Runda 166: Filtr stanów z ocen pojedynczych fragmentów (offline + sonda; 2026-12-30 23:50 UTC) - ODPADŁA
Każdy fragment puli (36 na pytanie, BM25 po odpowiedziach) dostaje jedno krótkie wywołanie: którą odpowiedź pokazuje (rozkład na literach), potem filtr po kolejności tekstu (stan trwa, małe prawdopodobieństwo zmiany). `oan`, 150 pytań: filtr 0,27-0,31 przy 15 ustawieniach, ostatnie twierdzenie 0,19-0,28, głosowanie 0,25, wobec `cpo-3000` 0,560. Przyczyna: 8B wskazuje odpowiedź także we fragmencie bez dowodu, więc fałszywe twierdzenia przykrywają prawdziwe (zgodnie z symulacją ideatora: 10% fałszywych = 0,48). Próba nie wymagała progu z góry: różnica 25 pkt.
**Wyniki 165, strojeniowe (00:03 UTC):**
* `fc` 200 pytań: `obc-400` **0,800** (mh 0,66, sh 0,94; prompt 329 tokenów; 0,561 s) wobec `cp-250` 0,490 = **+31,0 [+24,0; +38,0]**, `lc-250` 0,450, `lb-400` 0,430, `cp-1000` 0,410. Bez kolejności (`unc`) 0,430 = +37,0 [+29,5; +44,5]: cały zysk daje element czasowy. Ślepe 0,010 / 0,005.
* Rywale wielokrokowi: mój pierwszy Self-Ask (`iter`) był upośledzony (bez zasady "tylko z faktów"), 0,330; poprawione (`r165b.py`): `irc-250` (IRCoT, do 5 odczytów, zasada "nowszy wygrywa") **0,580** = +22,0 [+15,0; +29,0] przy 0,705 s; `dec-250` (podpytanie -> czytelnik jednoskokowy) 0,440; ITER-RETGEN 0,460.
* `bl` 150 pytań: `obc-400` **0,773** (0,145 s, prompt 263) wobec `cp-3000` 0,600 = **+17,3 [+9,3; +26,0]**, `rule-3000` 0,573, cały dokument +18,1 [+6,4; +29,8] (94 pytania). qa2 0,76 wobec 0,15; qa3 0,42 wobec 0,37. Reszta ramion biegnie.
Czasy nie są jeszcze czyste (część starych ramion biegła przy obciążonej karcie): osobny zegar przed odbiorem.
* **Zbiory `fc` poprawione (00:20 UTC):** acc1 = 64k (196 pytań: sh 99, mh 97), **sealed = 262k (196 pytań, nietknięte; 18332 fakty)**, bez pytań powtórzonych między zbiorami. Uwaga: listy są zagnieżdżone (2308 z 2310 faktów 32k stoi w 262k), więc dokumenty się pokrywają, pytania nie; źródło ma 800 pytań, więc sealed < 600.
* Wariant ziaren po nazwach z pytania (`clo2.py`): offline to samo (mh 0,81, qa2 0,96); ziarna 3/6/10 i kroki 4/5 bez różnicy. **Zamrażam `clo.py` (400 tokenów, 4 kroki, 6 ziaren, 2+2 linie).**
* Offline na powieściach `oan` domknięcie NIE działa (dowód 0,23 wobec 0,34 dla zdań z BM25): mechanizm wymaga nazw powtarzanych dosłownie. To granica metody.

**Odbiór rundy 165 (kryteria PRZED biegiem, 00:20 UTC):** pytania nietknięte `fc` acc1 (196, lista 64k) i `bl` acc1 (200). Ramiona: `obc-400`; stałe `lb-400`, `lc-250`, `cp-250` (tylko fc), `cp-1000`, `cp-3000`, `rule-3000`; `unc-400` (bez elementu czasowego); rywal `irc-250` i rywal wskazany przez prior-art; ślepe `obr-400`, `obl-400`; cały dokument tylko na `bl` (lista 66 tys. tokenów nie mieści się w 40 tys. modelu).
Przyjęta, gdy na OBU pracach: (a) `obc-400` minus NAJLEPSZE stałe ramię: dolny koniec 95% CI >= +1,0; (b) minus `unc-400`: CI > 0; (c) minus oba ślepe: CI > 0; (d) minus najmocniejszy rywal wielokrokowy: CI > 0, albo cały CI nad -3 przy co najmniej 15% mniejszym czasie; (e) czas serwera z selektorem nie większy niż najlepszego stałego ramienia (osobny zegar solo).
Przewidywanie: `fc` 0,75 wobec 0,48; `bl` 0,75 wobec 0,58; `unc` niżej o 30 i 6 pkt.
* **Prior art rundy 165 (00:20 UTC): NARROW, granicznie do obrony.** Contract Memory Compiler (2609.32658: najnowsza wartość na klucz + 5 skoków od nazw pytania, linie źródłowe, jedno wywołanie; FC mh 78,25), total-agent-memory 14.4.0 (reguła "te same słowa na początku, inny koniec = starszy odpada", bez LLM), ASCENT (2611.10175: BABILong, ręczne wzorce bAbI), E2RAG, S2LMR (trenowany). Zostaje: jedna reguła bez schematu i bez LLM dla obu rodzajów dokumentów, ze skokiem ograniczonym pozycją linii, która go otworzyła.
  Błąd znaleziony przez agenta: `clo.py` wyrzuca linie zastąpione KIEDYKOLWIEK później, więc "ważne w tamtym miejscu" nie było wdrożone; `unc` wyłącza trzy rzeczy naraz, więc +37 nie wolno przypisać granicy pozycji.
  Odbiór WSTRZYMANY (lista w `logs/sq.acc165`), nietknięte pytania nieużyte. Najpierw: poprawne "ważne w tamtym miejscu", rozdzielone ablacje, rywale TAM + CMC na `fc` i ASCENT na `bl`.
**Runda 165 ZAMKNIĘTA: ODPADŁA (kontrola), 2026-12-31 00:30 UTC, tylko pytania strojeniowe, nietknięte zbiory nieużyte.** Rywale napisani od zera według opisów (`rivals.py`; automatyczna kontrola uprawnień zablokowała wersję, która importowała pobrane repozytorium ASCENT i robiła `exec` fragmentów pliku, więc kod ASCENT NIE był uruchomiony):
* `fc` 200 pytań: TAM + CMC (`tamcmc`: reguła zastępowania + 5 skoków, publikowane) **0,855** (mh 0,75), nasze domknięcie 0,810 (`thr=.75`), tylko zastępowanie bez granicy pozycji 0,820, prawdziwe "ważne w tamtym miejscu" 0,780, bez zastępowania 0,415. Granica pozycji nic tu nie wnosi; cały zysk to część publikowana. Nad `cp-250` (0,490) `tamcmc` ma ok. +36: **nowe stałe ramię dla list faktów**; sufit nad nim: odpowiedź w widoku 0,87 mh / 0,98 sh, czyli ok. +7 pkt, poniżej bramki 0.
* `bl` 150 pytań: nasze **0,793** (0,151 s; rozbiór zdań poprawiony, `clo3.py`), `tamcmc` 0,513 (**+28,0 [+20,7; +36,0]**), ręczny schemat bAbI ~~0,693~~ (BŁĄD POMIARU: wspólna pamięć podręczna rerankera dwóch wersji programu; poprawnie **0,913**, patrz wpis 07:30 UTC), ITER-RETGEN 0,707 (0,317 s), IRCoT 0,55, bez kolejności 0,713 (+8,0 [+2,7; +14,0]), `cp-3000` 0,600.
* **Ablacja granicy pozycji na `bl`:** z granicą 0,793, tylko najnowsze linie (`me=0`) 0,773 = +2,0 [-2,0, +6,7]; prawdziwe "ważne w tamtym miejscu" 0,767; bez zastępowania 0,787. Wniosek (poprawka mojego wcześniejszego odczytu): granica pozycji NIE ma osobnego działania na żadnej pracy; przewagę nad `tamcmc` na `bl` daje łączenie po nazwach w dowolnym miejscu zdania. Własny element rundy nie istnieje. Reguły zakazują rundy-następcy po remisie z kontrolą. Domknięcie bez schematu (`clo3.py`, `v,thr=.75`) zostaje jako tanie stałe ramię dla tekstów ze zdarzeniami (0,15 s).

## Runda 167: Drugie szukanie tylko po miejscu dowodu pierwszej odpowiedzi (structure, 2026-12-31 00:30 UTC) - ODPADŁA
Kryteria ideatora sprzed biegu (raport, 23:45 UTC; niewpisane tu przed biegiem, moje uchybienie): zabić, gdy ponad 16% dobrych odpowiedzi się odwróci, wynik < 0,59 albo mniej niż 2 pkt nad ostatnią piątą tekstu. `oan`, 150 pytań strojeniowych, pierwszy odczyt `mxo-500` 0,527: `fwd` 0,473 (odwrócone 35% dobrych), ostatnia piąta 0,493, bez ograniczenia 0,387, `fwdold` (stary dowód zostaje w widoku) **0,567** = +4,0 [-4,0; +11,3] nad pierwszym odczytem, remis z `cpo-3000` 0,560. Dowód obecnego stanu w drugim widoku tylko u 18% pytań. Ukrywanie starego dowodu szkodzi (0,473 wobec 0,567): model potrzebuje go, by zauważyć, że nic go nie zastąpiło.

* **`oan`, silniejsze stałe ramiona (00:37 UTC):** `hyl` = pula BM25 + bge-m3 po 20 na odpowiedź -> reranker, najlepsza ocena minus 2 log odległości od końca: `hyl-3000` **0,600**, `hyl-1000` 0,567, bez świeżości `hy-1000` 0,520, `cpo-3000` 0,560. Złoto-1000 nad `hyl-3000` +6,7, dowody wszystkich stanów +4,0: w trybie krótkim `oan` spada PONIŻEJ bramki 0. Rozstrzygnie tryb z myśleniem (w kolejce: `hyl-3000`, `gold-1000`, `cpo-3000`, `hyl-1000`).

## Dochodzenie: partia w koderach (bge-m3, reranker) zwalnia zamiast przyspieszać (start 2026-12-31 00:40 UTC)
Fakt: 96 zimnych dokumentów po 81 fragmentów, b13793: `-np 4` 0,42 s na dokument, `-np 32 -ub 2048` 0,51 s, `-np 32 -ub 8192` 0,83 s. Oczekiwane 0,15-0,25 s.
Moja hipoteza przed raportem agenta (H1): maska uwagi kodera obejmuje całą mikropartię (n_tokens x n_tokens), a nie osobno każdy fragment, więc koszt uwagi rośnie z kwadratem mikropartii; przewiduje czas = a * tokeny + b * tokeny * ub i najszybszy bieg przy małym `-ub`.

## Pomiar: LongMemEval-V2 (ślady agentów WWW, 2026-12-31 00:40-01:05 UTC)
Stos 100 przebiegów na dziedzinę (`blm.py`, `lm.py`; 294 pytania bez obrazów z regułową oceną, 98 strojeniowych; po usunięciu powtórek 1,5 i 2,2 mln tokenów). Odpowiedź w widoku (wszystkie frazy): fragmenty stron `S_ce` 0,370 / 0,397 (1000 / 3000), jednostka "przejście" (akcja z podpisem elementu + nowe linie po niej) `T_ce` 0,425 / 0,507, razem `ST_ce` 0,438, los 0,164. Odpowiedzi 8B, tryb krótki, F1: bez pamięci 0,073, `S_ce-3000` 0,222, `T_ce-3000` 0,222. Lepszy dowód nie daje odpowiedzi (ściana 2), a 294 pytania to za mało. Pierwszy bieg przerwany przez zbyt długie fragmenty dla rerankera (400), poprawione, wiersze błędów 0. Praca zamknięta dla 8B.
* **`oan` z myśleniem (02:01 UTC, jeden przebieg):** `gold-1000` 0,720, `hyl-3000` poniżej o ok. 3-6 pkt (liczba niżej w mapie). Poniżej bramki 0. `oan` zamknięte dla trafności: najlepsze stałe ramię `hyl` (hybryda po odpowiedziach -> reranker, minus 2 log odległości od końca).

## Pomiar: MAUD `maud` (umowy fuzji, 2026-12-31 01:03-02:05 UTC)
Merger Agreement Understanding Dataset (152 umowy, etykiety prawników, zaznaczony tekst dowodowy; tekst 100 umów dostępny). Zadanie własne: pytanie wyboru z badania deal points, na CAŁEJ umowie (mediana 325 tys. znaków, ok. 70 tys. tokenów). 20 typów pytań stałych, w których najczęstsza odpowiedź ma najwyżej 65% (`bmaud.py`); umowy nie przechodzą między zbiorami: tune 413 (22 umowy), acc1 401 (21), **sealed 819 (43)**, acc2 258 (14). Najczęstsza odpowiedź 0,50-0,56.
Tryb krótki, 150 pytań strojeniowych: zaznaczony tekst `gt` **0,673**, złote fragmenty 1000 0,620; `toc-3000` (8B wybiera jednostki ze spisu nazw) **0,522-0,527**, `hh-3000` (wyobrażone klauzule na każdą odpowiedź, BM25 + bge-m3) 0,507, `cp-3000` 0,487, `hh-1000` 0,480, `lead-3000` 0,467, `bm-3000` 0,460, `cp-1000` 0,453, bez dokumentu 0,440, los-3000 0,393. **Pierwsza praca, która przechodzi bramkę 0 także wobec wzmocnionych stałych ramion** (do złota ok. +15).
Trafność widoku (udział zaznaczonego tekstu, 1000 / 3000): `cp` 0,28 / 0,36, `toc` 0,26 / 0,41, `hh` 0,32 / 0,50, złoto 0,90.
Obserwacja: umowy powtarzają szablon. Fragment najbliższy zaznaczonemu tekstowi z JEDNEJ innej umowy daje 0,67 / 0,87. Zgodność w zbiorze bez etykiet (fragment zyskuje, gdy jego odpowiedniki stoją wysoko w innych umowach) podnosi `hh` 0,324 -> 0,407 i 0,499 -> 0,589, prawie niezależnie od ustawień.

## Runda 168: Zbiór czytany raz (read the collection once), soczewka structure (2026-12-31 02:12 UTC)
**Mechanizm** (`mcons_lib.py`, `mproto.py`): te same pytania zadaje się wielu dokumentom z jednego szablonu. (1) wstępna ocena fragmentów każdego dokumentu (`hh`: wyobrażone klauzule, BM25 + bge-m3); (2) zgodność: ocena fragmentu = średnia po INNYCH dokumentach z podobieństwa do ich najlepszych fragmentów (bez etykiet, bez modelu); (3) najlepsze fragmenty całego zbioru łączą się w grupy odpowiedników (szablony), a 8B z myśleniem RAZ na typ pytania czyta po jednym wzorcu z ok. 24 grup i wskazuje te, z których da się odczytać odpowiedź; (4) każdy dokument zwraca własne odpowiedniki wskazanych szablonów. Pytanie wchodzi przez (1) i (3). Koszt (3) rozkłada się na wszystkie dokumenty.
**Bramka 0:** `maud` zaznaczony tekst 0,673 wobec 0,522 (`toc-3000`), ok. +15 pkt. Atakowana klasa: brak zaznaczonego tekstu w widoku (trafność 0,41-0,50 wobec 0,90).
**Offline (150 pytań, trafność 500 / 1000 / 3000):** `hh` 0,233 / 0,324 / 0,499; zgodność 0,302 / 0,407 / 0,589; wskazane szablony 0,387 / 0,491 / 0,650; granica (szablony wskazane zaznaczonym tekstem) 0,435 / 0,535 / 0,680.
**Kryteria (przed biegiem odpowiedzi), wszystkie 413 pytań strojeniowych, tryb krótki:** sukces: `pr-3000` albo `pr-1000` nad NAJLEPSZYM stałym ramieniem (`toc-3000`, `hh-3000`, `cp-3000`) co najmniej +3 pkt z dolnym końcem CI > 0; nad samą zgodnością (`co`) punktowo > 0; nad ślepymi (`lead`, `rand`) CI > 0. Zabicie: `pr-3000` nad najlepszym stałym < +2 pkt.
Przewidywanie: `pr-3000` 0,58, `co-3000` 0,55, `hh-3000` 0,51, `toc-3000` 0,52, los 0,40.
Zagrożenia: QUEST i Contract Discovery (historia dowodów) są publikowane; po teście odpowiedzi od razu prior-art. Drugi rodzaj dokumentu ze stałymi pytaniami i zapasem >= 8 pkt jest nieznany.

## Pomiar: RoBBR `rob` (prace kliniczne, przygotowanie 2026-12-31 02:15 UTC, `brob.py`)
Risk-of-Bias Benchmark (oceny z przeglądów systematycznych, Cochrane i inne): zadanie własne "main task": 6 stałych pytań o ryzyko błędu, etykieta niskie / niejasne / wysokie, dokument = cały artykuł (mediana 8 tys. tokenów). Równa liczba etykiet w każdym zbiorze (zgadywanie 0,33), artykuły nie przechodzą między zbiorami: tune 390 (131 artykułów, 103 pytania z zaznaczonymi zdaniami), acc1 300 (134), sealed 600 (229), acc2 444 (156). Drugi rodzaj dokumentu ze stałymi pytaniami (kandydat dla rundy 168).
Oczekiwanie, tryb krótki: złote zdania 0,55 (na 103), cały 0,48, `cp-1000` 0,45, los 0,38.
* **Wyniki `rob` (02:35 UTC), tryb krótki:** złote zdania 0,476 (103 pytania), `cp-1000` 0,433 (390), los-1000 0,422 (166), bez dokumentu 0,333. Złoto minus `cp-1000` na tych samych 103: +4,9 [-4,9; +14,6]; reranker minus los +3,6 [-3,6; +10,8]. Model prawie nigdy nie mówi "wysokie ryzyko" (0,07-0,12). **Klasa C dla 8B, praca zamknięta**, bieg zatrzymany po trzech ramionach i części czwartego.
* **Wyniki 168 na `maud`, strojeniowe, 413 pytań (02:50 UTC):** `pr-1000` **0,603**, `pr-500` 0,579, `pr-3000` 0,567; najlepsze zmierzone na 413 stałe ramię `hb-3000` (BM25 na wyobrażonych klauzulach) 0,538: `pr-1000` minus `hb-3000` **+6,5 [+1,9; +11,4]** przy trzy razy krótszym widoku. Kryterium zapisane przed biegiem mówiło o `toc-3000`, `hh-3000`, `cp-3000`; `hb-3000` dodałem później jako mocniejsze. Na 413 brakuje jeszcze `toc-3000`, `hh-1000`, `hb-1000`, `co-1000`, `cp-3000`, ślepych (biegną).
* **`kle` (raporty organizacji): sufit był źle policzony.** Złoty wiersz RAZEM z otaczającymi fragmentami (`gw`, najbliżsi sąsiedzi do budżetu): `gw-1000` **0,627**, `gw-500` 0,613 (300 pytań strojeniowych) wobec `rule-3000` 0,523 i całego dokumentu 0,560 z 2026-12-30. Ok. +10 nad najlepszym stałym ramieniem: **`kle` przechodzi bramkę 0** (do potwierdzenia parą na tych samych pytaniach). Druga praca rundy 168, inny rodzaj dokumentu.
* **`kle` w rundzie 168 (03:45 UTC, 300 pytań strojeniowych): metoda NIE działa.** Trafność widoku (złoty wiersz) `hh` 0,713 -> zgodność 0,767 -> `pr-1000` 0,810 -> `pr-3000` 0,973, a odpowiedzi 0,433 -> 0,393 -> 0,377 (`pr-1000`); sufit `gw-1000` 0,627, sam złoty wiersz z dopełnieniem `gold-500` 0,550. Czytane błędy (10): model ma właściwy wiersz i bierze OSTATNIĄ kolumnę (rok poprzedni) albo podobną tabelę z noty. Okna ciągłe offline: jedno okno `pr` 0,58-0,62, za mało. To błąd czytania, nie wyboru.
* Nowa praca `nda` (ContractNLI, `bnda.py`): umowy o poufności od 8 tys. znaków, 17 stałych hipotez, 3 etykiety po równo, dowody zaznaczone; tune 393 (73 umowy), acc1 390 (63), sealed 603 (108), acc2 813 (138). Dokument tylko 2,7 tys. tokenów. Trafność widoku: `cp-250/500/1000` 0,577 / 0,759 / 0,881, los-500 0,183. Uwaga: to też umowy, więc "inny rodzaj dokumentu" jest sporny.
* **`nda` (04:05 UTC, 393 pytania strojeniowe): klasa A, odpada.** `gold-500` 0,692, `cp-500` 0,669 (złoto minus reranker +2,3 [-0,5; +5,1]), los-500 0,42 (230). Bieg zatrzymany.
* **168 na `maud`, jeden program (`coll.py`), 413 pytań (04:05 UTC):** bez kroku zgodności `np-1000` **0,617**, z krokiem zgodności `pr-1000` 0,584 (ten sam wariant w pierwszym programie 0,603: inne brzmienie wezwania, więc rozrzut wyboru ok. 2 pkt), `hb-3000` 0,538, `toc-3000` 0,496, **QUEST** (`qu-1000`, 2 umowy czytane w całości w oknach 24 tys. tokenów, 120 wywołań, 369 tys. świeżych tokenów, 1798 s przy dzielonej karcie) 0,494: `pr-1000` minus QUEST +9,0 [+3,9; +14,3]. **Krok 2 (zgodność ocen) nic nie wnosi: wypada z metody.** Przedziały losowane po umowach są podobne; po umowach i typach pytań naraz (20 typów) obejmują zero (np. +9,0 [-2,3; +21,9]).

## Pomiar i drugi test rundy 168: konstytucje `con` (przygotowanie 2026-12-31 04:30 UTC, `ccp1.py`, `bcon.py`)
Comparative Constitutions Project v5 (kodowanie prawników: 301 zmiennych) + pełne teksty z constituteproject.org, w których ustępy mają eksperckie etykiety tematu o tej samej nazwie co zmienna (= zaznaczony dowód). Zadanie własne projektu: odpowiedzieć na stałe pytanie kodowe z całej konstytucji. Zostawione pytania z zaznaczonym dowodem, odpowiedzią z listy i najczęstszą odpowiedzią <= 70%: 14 typów, 1198 pytań; kraje nie przechodzą między zbiorami: tune 403 (51 tekstów), acc1 334 (45), **sealed 461 (60, nietknięte; źródło nie ma więcej)**. Dokument: mediana 21 tys. tokenów. Kodowanie odległe o ponad 8 lat od wersji tekstu odrzucone; etykiety mogą mieć szum wersji.
Trafność widoku (200 pytań): `cp-1000` 0,485, `cp-3000` 0,543, `bm-1000` 0,326, los-1000 0,108, złoto-500 0,870.
**Kryteria (przed biegiem), 403 pytania strojeniowe, tryb krótki:** praca przechodzi, gdy zaznaczony tekst (`gt` albo złoto-500) - najlepsze stałe ramię >= 8 pkt, a najlepszy wybór - ślepe >= 5 pkt (CI > 0). Metoda (`np-1000`, bez kroku zgodności, ustawienia z `maud` bez zmian: 8 fragmentów na dokument, próg 0,8, 24 szablony) przechodzi, gdy bije najlepsze stałe ramię (`cp-1000/3000`, `hb-1000`, `rule-3000`) o >= 3 pkt z dolnym końcem CI > 0, QUEST z CI > 0 i losowe szablony z CI > 0.
Przewidywanie: gt 0,80; `cp-1000` 0,66; `np-1000` 0,73; QUEST 0,66; los 0,50; bez dokumentu 0,50.
* **Wyniki 168, strojeniowe (05:05 UTC):**
  * `maud` 413: `np-1000` **0,617**; `hb-1000` i `hh-1000` 0,550 (+6,8 [+2,4; +11,4] i +6,8 [+1,9; +11,6]); `hb-3000` 0,538 (+8,0 [+3,4; +12,8]); wybór fragmentów przez 8B osobno dla każdej umowy `pd-1000` 0,538 (+8,0 [+3,4; +12,6]); zgodność `co` 0,518; `toc-3000` 0,496; QUEST 0,494 (+12,3 [+6,8; +17,9]); losowe szablony `rt` 0,479 (+13,8 [+8,5; +19,1]); `cp-1000` 0,470 (+14,8); początek 0,387; los 0,380 (+23,7 [+17,4; +30,0]).
  * `con` 403: `gt` 0,643; `np-1000` **0,608** (trafność 0,702 wobec 0,491); `cp-1000` 0,561 (+4,7 [-0,5; +9,7]); `hb-1000` 0,538 (+6,9 [+2,2; +11,7]); `cp-3000` 0,542 na 203. Kryterium strojeniowe `con` (dolny koniec > 0) NIE jest spełnione o 0,5 pkt; zapas `gt` - `cp-1000` +8,2 [+3,2; +13,2] punktowo przechodzi bramkę. Ślepych i QUEST na `con` strojeniowym nie zmierzono (brak czasu).
  * Głosowanie trzech wyborów (`nv`): trafność 0,698 wobec 0,702, nie wchodzi.
**Odbiór rundy 168 (kryteria PRZED biegiem, 05:07 UTC).** Metoda zamrożona: `np-1000` w `coll.py` (kopia `coll_frozen168.py`): pierwsze oceny `hh`, 8 fragmentów na dokument, grupy cos 0,8, 24 szablony, jeden wybór 8B z myśleniem na typ pytania. Kolekcja = dokumenty danego zbioru odbiorczego. Pytania nietknięte: `maud` acc1 (401, 21 umów), `con` acc1 (334, 45 konstytucji). Ramiona: `cp-1000`, `hb-1000`, `hh-1000`, `qu-1000` (QUEST), `rt-1000`, `rand-1000`, `lead-1000`, potem `cp-3000`, `hb-3000`, `rule-3000`.
Przyjęta, gdy na OBU pracach: (a) minus NAJLEPSZE stałe ramię (`cp`, `hb`, `hh`, `rule`) dolny koniec 95% CI (po pytaniach) > 0, a gdy < +1,0, najpierw powiększenie; (b) minus QUEST CI > 0; (c) minus `rt`, `rand`, `lead` CI > 0. Podaję też przedziały po dokumentach oraz po dokumentach i typach pytań.
Przewidywanie: `maud` 0,60 wobec 0,55; `con` 0,60 wobec 0,56.
**Odbiór rundy 168 (05:36 UTC): NIE PRZYJĘTA.**
* `maud` acc1, 401 nietkniętych pytań: `np-1000` 0,546; `hh-1000` 0,516 (**+3,0 [-1,5; +7,5]**), `hb-1000` 0,511 (+3,5 [-1,0; +8,2]), `cp-1000` 0,446 (+10,0 [+4,5; +15,5]). Kryterium (a) niespełnione (zero w przedziale); zysk strojeniowy +6,8 skurczył się do +3,0 (ściana 9).
* `con` acc1, 334: `np-1000` 0,563; `cp-1000` **0,578** (**-1,5 [-6,9; +3,9]**). Kryterium (a) niespełnione, mimo że trafność widoku rośnie z 0,480 do 0,665.
* Przyczyna (`why168.py`): przy pełnym dowodzie w widoku 8B ma 0,51-0,74, bez dowodu 0,37-0,52; +18 pkt dowodu daje więc 2-4 pkt odpowiedzi, a różnice między pytaniami to zjadają.
* Pozostałe ramiona odbioru (QUEST, losowe szablony, ślepe, zaznaczony tekst) dobiegają tylko na `maud`, jako liczby do artykułu. Zapieczętowane zbiory nietknięte.
**Sonda (kryterium przed biegiem, 05:41 UTC):** ten sam wybór, czytelnik Qwen3-30B-A3B Q4_K_M, tryb krótki, pytania strojeniowe obu prac, ramiona `gt`, `np-1000`, `cp-1000`, `hb-1000`. Otwieram nowy odbiór na niewykorzystanych pytaniach (`maud2` acc2, `con3` acc1) tylko gdy na OBU pracach `np-1000` minus najlepsze stałe >= +5 pkt z dolnym końcem CI > 0. W przeciwnym razie runda zamknięta bez dalszych prób.
**Sonda 30B-A3B (05:57 UTC) i zamknięcie rundy 168: ODPADŁA (mały zysk).** `con` strojeniowe 403, czytelnik 30B-A3B: `gt` 0,643 (tyle samo co 8B: sufit etykiet), `np-1000` 0,576, `cp-1000` 0,526 (+5,0 [-0,2; +9,9]). Warunek z 05:41 (dolny koniec > 0 na OBU pracach) niespełniony, więc `maud` z 30B nie dokończono i rundy nie ponawiam. Odbiór `maud` uzupełniony: losowe szablony 0,456 (`np` +9,0 [+3,7; +14,5]); QUEST na acc1 nie zmierzony (przerwany, czas).
**Co zostaje:** `np-1000` jest najlepszym zmierzonym ramieniem na `maud` (0,617 / 0,546), bije QUEST (+12,3 strojeniowe), wybór per dokument i losowe szablony, ale nad najprostszym HyDE (`hh-1000`) na nietkniętych pytaniach ma tylko +3,0 [-1,5; +7,5], a na `con` nie bije rerankera.

**Dochodzenie o koderach: przyczyna UDOWODNIONA (06:04 UTC).** Osobny serwer `bge-m3` na b13793, karta wolna, 8 powtórzeń x 2 starty (`scratch/enc/enc_probe.sh`, log `logs/enc_probe.log`): 765 -> 770 tokenów +3,8 / +3,8 ms (H1 przewidywała +4-5, H2 i H3 poniżej 0,2), 1530 -> 1540 +4,1 / +3,6 ms; partie 2028 / 4056 / 8112 tokenów 77 / 215 / 688 ms (przewidziane 84 / 231 / 734; liniowo byłoby ok. 175 ms); 52 fragmenty po 156 i 8 po 1014 tokenów kosztują tyle samo (689 / 694 ms). Jądro uwagi na karcie liczy całą mikropartię, zamiast każdego fragmentu osobno. Prawdziwe dokumenty (96 po 81 fragmentów): `-np 4` 0,467 s, `-np 32 -ub 1536` **0,429 s**, `-np 32 -ub 4096` 0,660 s. Dawny wiersz `-np 4` 0,42 s był z obrazu b12444.
Granica zysku z naprawy: 0,22-0,30 s na dokument 15 tys. tokenów przy osadzaniu, 0,32-0,44 s przy rerankerze na wszystkich fragmentach, 0,05-0,07 s przy top-20. Wobec najszybszych ramion o równej trafności to 11-16% czasu serwera, poniżej bramki 30% udziału: rundy `cause` nie otwieram. Upstream do b13844 bez zmiany (otwarte PR #35270 maska na CPU, #15636 strumienie na sekwencję).

**Sprawdzenie ramion do cytowania (kryterium przed biegiem, 06:08 UTC):** domknięcie bez schematu (`v,thr=.75`, CPU, `clo3.py`) i TAM + CMC (`tamcmc`) na nietkniętych pytaniach `fc` acc1 (196, lista 64k) i `bl` acc1 (200). Cytuję przewagę nad `BM25 -> reranker`, gdy dolny koniec CI > 0 na obu pracach. Nie liczy się do METHOD CONFIRMED (na `fc` wygrywa część publikowana). Kontrole: `lc-250`, `cp`, ślepe `obr-400`, IRCoT / ITER-RETGEN, ręczny schemat na `bl`.

## Pomiar: PersonaMem `pm` i StateMemBench `smb` (2026-12-31 06:07 UTC)
Po rundzie 168 żadna praca nie ma już zapasu >= 8 pkt nad najlepszym stałym ramieniem na dwóch rodzajach dokumentów (`maud` +5,6 nad `np-1000`, `con` +3,5, `oan` +6, `fc` ok. +7, `kle` błąd czytania; `bl` ma zapas na qa3, ale jest jeden rodzaj). Uzupełniam mapę rozmowami: `pm` (150 pytań: `cp-3000`, los, `rule-3000`, cały dokument przy 8 workerach) i `smb` (322 pytania: 190 krótkich scenariuszy po 3 tys. tokenów, 132 długie po ok. 11 tys.; reguły i wartości zmieniane w kolejnych rozmowach, odpowiedzi do wyboru).
Oczekiwanie: `pm` cały 0,68 wobec `cp` 0,68; `smb` cały 0,60, `cp-1000` 0,50, los 0,45.

## Sprawdzenie ramion do cytowania i mapa rozmów (07:30 UTC)
**Błąd pomiaru i poprawka:** `clo.py` i `clo3.py` inaczej tną zdania, a dzieliły pamięć podręczną rerankera (klucz `lc`), więc `lc-250` i odpowiedzi zastępcze ręcznego schematu brały złe zdania. Klucze rozdzielone (`lcA`, `lcB`), dotknięte ramiona policzone od nowa. Skutek: **ręczny schemat bAbI ma na `bl` 0,913 strojeniowo i 0,895 na nowych pytaniach i BIJE domknięcie o 12,0 [6,0; 18,7] i 16,5 [10,5; 22,5]** (wcześniej zapisałem odwrotnie). `lc-250` na `bl` strojeniowym liczył program, który pamięć utworzył, więc jest poprawny.
**Nietknięte pytania (acc1), tryb krótki, domknięcie bez schematu `v,thr=.75`:**
* `fc` (196, lista 64k): **0,867**; TAM + CMC 0,852 (+1,5 [-2,0; +5,1], remis); IRCoT 0,597; ITER-RETGEN 0,495; `cp-250` 0,485 (**+38,3 [+31,6; +44,9]**); `lc-250` 0,480; `cp-1000` 0,459; ślepe 0,015.
* `bl` (200): **0,730**; ITER-RETGEN 0,665 (+6,5 [+0,5; +12,5], 0,328 s); IRCoT 0,535; `cp-3000` 0,525 (**+20,5 [+13,0; +28,0]**, 1,108 s); `lc-250` 0,490; `cp-1000` 0,460; TAM + CMC 0,455 (+27,5 [+21,0; +34,0]); ślepe 0,015; ręczny schemat 0,895.
Kryterium cytowania (nad `BM25 -> reranker`, dolny koniec > 0 na obu) SPEŁNIONE: tanie stałe ramię (CPU, bez modelu w selektorze) dla tekstów z dosłownie powtarzanymi nazwami. NIE jest to METHOD CONFIRMED: na `fc` remisuje z częściami publikowanymi, na `bl` przegrywa ze schematem pisanym pod zbiór, a jego własny element (granica pozycji) nie działa. Zapieczętowanych zbiorów nie ruszam.
**Mapa rozmów:** `smb` (StateMemBench, 322): cały dokument 0,245, `cp-1000` 0,211, `cp-500` 0,211, los 0,252, początek 0,224, koniec 0,292, bez dokumentu 0,283, **złote rozmowy (`ev`) 0,311**. Wszystko w okolicy zgadywania albo niżej: pytania podsuwają starą wartość, a 8B ją potwierdza (91 z 100 błędów przy pierwszych 127 pytaniach to stara wartość). **Klasa C dla 8B.** `pm` (PersonaMem): `cp-1000` 0,667, `rule-3000` 0,620, `cp-3000` 0,607, los-3000 0,487, cały dokument 0,590 (39 pytań, bieg zatrzymany): klasa A. `lbv`: bieg `rand`/`lead` niedokończony (los 0,306 na 72).

## Uzupełnienie mapy (07:58 UTC): `con` nie przechodziła bramki 0
Na `con` strojeniowym (403) zwykła reguła `rule-3000` (bge-m3, 3000 tokenów) ma **0,623** i trafność 0,849: najwięcej ze wszystkich ramion. Zaznaczony tekst 0,643 jest tylko +2,0 [-2,0; +6,0] wyżej; `rule-3000` minus `np-1000` +1,5 [-2,5; +5,5], minus `cp-1000` **+6,2 [+1,0; +11,2]**. Reguły nie zmierzyłem przed odbiorem (była na końcu kolejki, wpis z 05:05 mówi tylko o ślepych i QUEST), więc bramkę 0 policzyłem wobec słabszego ramienia: **mój błąd, ten sam co w rundach 163 i 166-167**. Ślepe na `con`: los 0,342, początek 0,397, losowe szablony 0,422, bez dokumentu 0,310. Na acc1 (334) `gt` 0,602: zapas nad `cp-1000` tylko +2,4.
`maud` acc1 (401): `gt` **0,683**, `np-1000` 0,546, `hh-1000` 0,516, los 0,369: zapas nad najlepszym stałym ramieniem +16,7 na nietkniętych pytaniach. **`maud` jest jedyną zmapowaną naturalną pracą z prawdziwym zapasem.** (`rule-3000` na `maud` strojeniowym: 0,420 na 150.)
Wniosek o selektorach: bge-m3 wygrywa na konstytucjach i raportach organizacji, wyobrażone klauzule na umowach fuzji, reranker na artykułach i rozmowach: nie ma jednego najlepszego stałego ramienia.
Przegląd `ideas/review-168.md` zapisany; część A wprowadzona do `.claude/agents/ideator.md`, część B czeka na właściciela.

## Zegar cytowanych ramion z selektorem w środku (08:42 UTC, `liveclk.py`, karta wolna, 12 workerów, dwa powtórzenia, zgodność do 2-3%)
`bl` 150 / `fc` 200 pytań strojeniowych, s na pytanie: domknięcie bez schematu **0,151** / **0,28**; TAM + CMC 0,168 / 0,29; ITER-RETGEN 0,31 / 0,77; `cp-1000` 0,55 / 0,63; `cp-3000` 1,11-1,14 / -; `cp-250` - / 0,39; `rule-3000` z zimnym bge-m3 2,05 / -. Trafność powtórzeń: domknięcie 0,793 / 0,793 i 0,805 / 0,820. Uwaga: `cp-3000` na `bl` i `cp-1000` na `fc` korzystały z ocen rerankera poprzedniego ramienia (brakuje ok. 0,05 s). Czasy `np-1000` NIE są zmierzone z selektorem.

# Status po 168 rundach (2026-12-31 08:45 UTC, KOŃCOWY)

Zamknięte w sesji: 165-168 (4), wszystkie odpadły: 165 kontrola, 166 gorsza, 167 gorsza, 168 mały zysk na nietkniętych pytaniach. **Przyjętych 0.** Lejek soczewek (wzięte / TAKEN / NARROW / z testem odpowiedzi / po teście wstępnym / przyjęte): break-deep 2/0/1/2/1/0, structure 2/0/1/2/1/0.
**Mapa:** 13 nowych prac (rb, bl, mhr, nhq, oan, fc, pm, lme2, maud, rob, nda, con, smb; `rj` przygotowane, niemierzone; lbv nadal niepełny). Sufit nad najlepszym stałym ramieniem: **`maud` +16,7 (nietknięte pytania, 0,683 wobec 0,516)**, `oan` ok. +6, `fc` ok. +7, `con` +2, `nda` +2, `nhq` 0, `mhr` poniżej 8,7. `kle`: sufit poprawiony na 0,627 (+10), ale błędy są w czytaniu kolumn. Bez użytku dla 8B: rb, smb, rob, lme2. **Bramkę 0 na naturalnym zadaniu przechodzi jedna praca; do metody potrzeba dwóch.**
**Przepis:** aktywna baza bez elementu własnego. Nowe stałe ramiona: domknięcie bez schematu (zdarzenia i fakty z powtarzanymi nazwami), TAM + CMC (listy faktów), `hh-1000` (umowy fuzji), `rule-3000` (konstytucje), `hyl-3000` (powieści ze zmiennym stanem).
**Taksonomie:** `oan` (30 + 50 przeczytanych). **Dochodzenia:** partie w koderach, przyczyna udowodniona (uwaga liczona na całej mikropartii).
Cztery sygnały:
1. Przyjęte zmiany: 0.
2. Testy wyraźnie nad zerem nad aktywną bazą i ślepymi na nietkniętych pytaniach własnych zadań: domknięcie bez schematu, `fc` +38,3 [+31,6; +44,9] nad `cp-250`, `bl` +20,5 [+13,0; +28,0] nad `cp-3000` (na `bl` siedem razy szybciej: 0,151 s wobec 1,11 s). Złożone z części publikowanych: remis z TAM + CMC na `fc`, przegrana z ręcznym schematem na `bl` (-16,5).
3. Elementy własne: 0. Granica pozycji (165) i zgodność ocen (168) nie działają osobno; "zbiór czytany raz" nie przeszedł odbioru.
4. Najlepszy trop: wybór szablonów raz na stałe pytanie (`np-1000`) na `maud`: +3,0 [-1,5; +7,5] nad `hh-1000`, bije wybór per umowa (+8,0) i QUEST (+12,3) na strojeniowych.
**Moje błędy w sesji:** odbiór 168 otwarty mimo niespełnionego kryterium strojeniowego na `con` i bez zmierzonej `rule-3000`, która okazała się najlepsza; wspólna pamięć podręczna odwróciła na 7 godzin wniosek o ręcznym schemacie; kryteria rundy 167 nie były wpisane przed biegiem; wiele czasów z nakładających się biegów (nie do cytowania, poza zegarem z 08:42 i wcześniejszymi solo).
**Co dowodzą dane:** bez uczenia i z modelem 8B jakieś opublikowane stałe ramię dochodzi do sufitu na mniej niż 8 pkt prawie wszędzie, a które, zależy od rodzaju dokumentu. Jeden punkt dowodu więcej w widoku daje ok. 0,25 pkt odpowiedzi, a 500-800 tokenów wypełniacza kosztuje 5-11 pkt. To materiał na artykuł empiryczno-systemowy. Nie dowodzą, że metoda nie istnieje: kod w pytaniach i LongBench-v2 są niezmierzone do końca, a `maud` ma prawdziwy zapas.
**Decyzje dla właściciela:** (a) artykuł empiryczno-systemowy czy dalsze szukanie; (b) jeśli metoda, to `maud` z lekkim uczonym selektorem (wymaga zniesienia zakazu uczenia) i drugi zbiór stałych pytań; (c) część B `ideas/review-168.md` (test wstępny 60 pytań ze złotem i ślepymi, liczba pytań liczona z góry, odbiór tylko po wszystkich kryteriach).
**Zapieczętowane zbiory nietknięte:** cuad, evi, kle, kls, dfq, ldep, loogle, locomo, narr, meet, gov oraz nowe maud / maud2, con / con3, oan, fc, bl, mhr, nhq, nda, rob, rb, rj.
Automatyczna kontrola uprawnień zablokowała raz skrypt importujący pobrane repozytorium ASCENT; rywali napisałem od zera, kod ASCENT nie był uruchomiony.
Stan maszyny: nic nie biegnie; `llm` = `stock-b13793`, Qwen3-8B + głowica DFlash2 (flagi odniesienia), `rerank` = `stock-b13793`, `embed` = `latest`. Kolejka `sq` zamknięta (start: `tmux new-session -d -s sq "nohup ./logs/sq.sh > logs/sq.log 2>&1"`); czekają `pm full`, `lbv rand/lead` (`logs/sq.pm`).

## Pomiar: bramka dla dużych promptów, sygnały bez etykiet z telemetrii serwera (offline, 2026-12-31 09:10-09:55 UTC, na prośbę właściciela)
Pytanie właściciela: czy z danych tego projektu i z `../compressbench` (`summary.txt`) da się złożyć bramkę dla dużych promptów z małym własnym elementem, która wygra ponad szum. Zero GPU, tylko zapisane wiersze `output/explore/sel/*.jsonl` (strojeniowe; pola `draft`, `acc`, `gen`, `f1`). Skrypty: `scratch/gate/{agree,acc,acc2,pick,duel,all,pick2,pick3,pick3b,need}.py`. To NIE jest runda (brak bramki 0 w sensie v4), tylko trop.
**Przewidywanie przed liczeniem:** wybór ramienia per praca po zgodności odpowiedzi między ramionami da +3 pkt nad `rule-3000`; sygnały per pytanie nic (ściana 5).
1. **Zgodność odpowiedzi między ramionami jako wybór ramienia per praca: nie działa.** 13 prac z `map.jsonl`: wybrane 0,442, `rule-3000` 0,436, najlepsze z etykietami 0,475. Oddziela ślepe ramiona, ale wśród prawdziwych wybiera "środek puli" (`maud` rho -0,04, `smb` -0,88).
2. **Nowa obserwacja: odsetek przyjętych tokenów głowicy DFlash2 (przyjęte / zaproponowane, suma po ramieniu) rośnie z dowodem w widoku.** Ten sam budżet: `cuad` złoty 0,630 / reranker 0,593 / bge-m3 0,573 (500 tokenów), `rule-3000` 0,582 wobec losowego 0,492; `loogle` 0,485 wobec 0,398-0,410; `locomo` 0,384 wobec 0,329-0,342; `bl` złoty 0,374 / `cp` 0,364 / reguła 0,344 / ślepe 0,302. Pary ramion o tym samym budżecie w `map.jsonl` (174): przy luce wyniku >= 5 pkt znak zgodny w 90% (>= 10 pkt: 97%), bez ślepych ramion 85% / 92%, zero par wyraźnie odwrotnych poza `smb` i `maud` `lead`. Wszystkie pliki (726 par): 80% przy luce >= 5; per praca zgodne / pary / wyraźnie odwrotne: `cuad` 26/26/0, `con` 15/16/0, `oan` 51/56/0, `maud` 54/59/1, `loogle` 40/46/2, `locomo` 16/17/0, `fc` 32/37/3, `ldep` 6/6/0, **`kle` 73/127/31**. Dowód w widoku przyspiesza też głowicę: tokeny na krok `cuad` 5,30 (`rule-3000`) wobec 4,54 (losowe 3000), `bl` 3,79 złoty / 3,53 `cp` / 2,90-2,97 ślepe, `loogle` 3,87 wobec 3,51 (8-30% mniej kroków).
3. **Wybór selektora przy stałym budżecie po tym sygnale (bez etykiet, bez dodatkowych wywołań):** 44 grupy (plik / praca / podział / budżet, >= 3 ramiona, >= 100 wspólnych pytań): wybrane ramię jest najlepsze w 59%, w pierwszej dwójce w 77%, strata do najlepszego 1,4 pkt, zysk nad średnim ramieniem +8,0 (połowa pytań wybiera, druga ocenia: +7,1). Tylko prawdziwe selektory (bez ślepych i złotych, bez `kle` i podzadań syntetycznych; 24 grupy, 9 prac): nad średnim ramieniem +7,5 [+2,6; +14,0], **nad domyślnym rerankerem (`ce`/`cp`/`w`, 12 grup) +6,1 [+2,1; +10,5] z +6,8 możliwych**, strata do najlepszego 0,9 [0,3; 1,6]. Kontrole bez etykiet: zgodność odpowiedzi -7,9 [-17,8; -0,8] od naszego, najkrótsza odpowiedź -12,3, **najdłuższa odpowiedź tylko -2,1 [-4,3; -0,4]** (prosta kontrola jest mocna: odmowy "none" skracają odpowiedzi ramion bez dowodu). Potrzeba ok. 100 żądań na ramię (strata 5,0 / 4,1 / 2,9 / 1,6 pkt przy 10 / 25 / 50 / 100; każde ramię widzi własne żądania, więc bez dodatkowych wywołań).
4. **Per pytanie nie działa** (ściana 5 potwierdzona): AUC odsetka przyjęć dla trafnej odpowiedzi 0,48-0,72; "dwa widoki tego samego budżetu, podaj odpowiedź z wyższym odsetkiem" -1,4 pkt średnio na 15 parach (żadna nad zerem).
5. **Granice:** (a) między budżetami sygnał jest obciążony ku krótszym widokom (`cuad` wybiera `ce-1000` 0,597 zamiast `rule-3000` 0,641; z myśleniem cały dokument 0,281 wobec 0,417 dla 3000); (b) tabele liczbowe `kle` odwracają go (widok z tabelą ma niższy odsetek: `rule-3000` minus `cp-3000` +17,4 pkt wyniku, -0,101 odsetka); (c) zmiana formatu odpowiedzi przesuwa odsetek bardziej niż dowód (`r159`, `r161` `bq.q`, ramiona dwuwywołaniowe `ss/s130`); (d) na wieloetapowych z Wikipedii (klasa C) ramiona się nie różnią ani wynikiem, ani odsetkiem; (e) wszystko na pytaniach strojeniowych, wybór i ocena na tych samych pytaniach poza testem połówek; grupy nie są niezależne (9 prac).
6. **Bliźniak z myśleniem (`compressbench`, check 2-3, vLLM, Qwen3-8B-FP8):** długość myśli rośnie przy utracie informacji, nie przy skróceniu (lossfill 2,38x, lossless 0,69x), i porządkuje kompresory jak F1 (r=0,2: lossless 317 tok. / 81,5; reranker 401 / 78,3; LLMLingua 1105 / 40,0). U nas (`ss/map1-b12444`, 96 pytań): 802 / 745 / 615 / 571 tokenów myśli przy F1 0,528 / 0,599 / 0,665 / 0,680 dla 1000 / 2000 / 3000 / całego dokumentu.
**Wniosek:** utrata dowodu jest widoczna w telemetrii, którą serwer i tak liczy (odsetek przyjęć szkicu w trybie krótkim, długość myśli w trybie myślenia), ale tylko na poziomie ramienia. To rozwiązuje bez etykiet nasz główny wynik empiryczny ("które stałe ramię jest najlepsze, zależy od rodzaju dokumentu"). Propozycja dla właściciela ("bramka telemetryczna": bandyta po selektorach jednego budżetu per rodzaj dokumentu, nagroda = telemetria) i test wstępny poniżej; literatura: `prior-art` w tle, wynik dopiszę.
**Proponowany test wstępny (kryteria z góry, nic nie biegnie, czeka na decyzję właściciela):** LongBench z `pkg/dataset` (10 podzbiorów różnych rodzajów: `narrativeqa`, `qasper`, `multifieldqa_en`, `hotpotqa`, `musique`, `gov_report`, `qmsum`, `lcc`, `repobench-p`, `trec`; po 150 pytań), tryb krótki, `stock-b13793` + DFlash2, budżet 3000 tokenów, ramiona z `pkg/promptcompress` (`bm25`, `embedding`, `first`) plus `tail`, `random`, BM25 -> reranker, z `n_probs` dla kontroli. Bramka: pierwsze 100 żądań na ramię wybiera, reszta jest oceniana. Kryteria: (1) bramka minus najlepsze JEDNO stałe ramię, średnia po podzbiorach, >= +2 pkt z przedziałem nad zerem; (2) strata do najlepszego ramienia z etykietami <= 2 pkt; (3) bramka nad wyborem po długości odpowiedzi z przedziałem nad zerem i nie gorzej niż 0,5 pkt od wyboru po średnim logarytmie prawdopodobieństwa tokenów (inaczej element jest opublikowaną niepewnością); (4) nigdy nie wybiera `random` tam, gdzie selekcja bije `random` o >= 5 pkt. Upadek: remis z "zawsze `embedding`" albo z długością odpowiedzi. Szacunek: ok. 3 h GPU. Potem to samo na nietkniętych pytaniach `maud` acc2, `con3` acc1, `oan` acc1, `cuad` (dwa rodzaje dokumentu).
**Dopisek 10:05 UTC.** (a) Sygnał to nie licznik odmów: w parach `map.jsonl` z luką >= 5 pkt znak zgodny w 90% także po usunięciu pytań, gdzie któreś ramię odmawia (zostaje 95% pytań); sam odsetek odmów wskazuje lepsze ramię tylko w 32% par (`scratch/gate/norefuse.py`). (b) **Literatura, krótki przegląd `prior-art`: NARROW, cienkie.** Obserwacja "odsetek przyjęć = niepewność" jest zajęta (2612.35041, na Qwen3-8B, per odpowiedź przegrywa z wiarygodnością odpowiedzi: AUROC 0,69 wobec 0,85); wybór dokumentów po entropii odpowiedzi bez etykiet: GroGU 2601.23129; bandyta po konfiguracji RAG z nagrodą z etykiet: AutoRAG-HP 2406.19251. Wolne: ranking selektorów jednego budżetu per rodzaj dokumentu po sumarycznym odsetku przyjęć albo długości myśli jako nagroda bandyty. Ostrzeżenie: Reasoning Shift (2604.01161), nieistotny kontekst SKRACA myślenie, więc zły selektor może wyglądać dobrze. Wpis w `occupiedideas.md`. **Obowiązkowa pierwsza kontrola (najtańszy test zabójczy, ok. 20 min GPU):** te same grupy ramion z `n_probs`, nagroda = średni logarytm prawdopodobieństwa / entropia odpowiedzi; jeśli porządkuje ramiona tak samo, element własny znika i zostaje opublikowana niepewność. Dalej: najlepszy jeden stały selektor, mała próbka z etykietami (20-50 pytań), udział tokenów skopiowanych z widoku.

## Tor bramki: zlecenie (2026-12-31 10:03 UTC, decyzja właściciela)
Właściciel zlecił sprawdzenie bramki telemetrycznej osobnemu agentowi. Instrukcja: `ideas/telemetry-gate.md` (5 etapów, kryteria z góry, zbiory zapieczętowane nietykalne), warunek końca: `goal-gate.md` (`GATE ACCEPTED` / `GATE REJECTED: stage N, criterion X` / `STOP: time limit` / `BLOCKED`). Sesja tmux `gate` (Remote Control o nazwie `gate`, model Fable, tryb auto), limit czasu `logs/gate-until.txt` = 2026-12-31 22:03 UTC. Stara sesja `agent` stoi bezczynnie po swoim limicie i nie jest ruszana. Wiersze `output/explore/gate/`, skrypty `scratch/gate/`, logi `logs/gate-*`.

## Tor bramki: etap 1 (test zabójczy wobec log-prawdopodobieństwa odpowiedzi), wpis PRZED biegiem (2026-12-31 10:11 UTC)
Sesja `gate`, limit 22:03 UTC. Stan maszyny na starcie: `llm` = `stock-b13793` z flagami odniesienia (głowica DFlash2, `--cache-ram 0`), `rerank` = `stock-b13793`, `embed` = `latest`; nic nie biegło; stara kolejka `sq` (pid 3072901, sierota po sesji `agent`) stoi pusta i używa `python3` bez `numpy`, więc biegi bramki idą własnym skryptem z blokadą `/tmp/gate.lock` w sesji tmux `gq` (jeden bieg naraz).
**Kontrola na 20 żądaniach (10:08-10:10, solo, 12 wątków, kolejność zwykłe / z log-prawd. / z log-prawd. / zwykłe; `scratch/gate/lpcheck.py`):** `loogle` `cp-500`: te same odpowiedzi 18/20 (dwa zwykłe biegi między sobą: 17/20), liczniki szkicu 1890/849 i 1897/837 (zwykłe) wobec 1862/853 i 1890/846 (z log-prawd.), **czas generacji +14,2%, ściana +7,7%**; `cuad` `cp-1000`: odpowiedzi 16/20 (zwykłe między sobą 16/20), liczniki 4067/2434 i 4081/2436 wobec 4039/2436 i 4158/2525, **czas generacji +15,3%, ściana +12,0%**. Tekst i liczniki nie zmieniają się ponad szum powtórki, czas zmienia się o ponad 5%. **Zgodnie z instrukcją każde ramię etapu 1 biegnie dwa razy: zwykłe (A, N, czas) i z log-prawdopodobieństwami (L, E).**
**Grupy (pytania strojeniowe, `pick150`, po 150; ramiona grupy różnią się tylko selektorem, ten sam budżet i prompt, tryb krótki):** `maud` 1000: `cp`, `rule`, `bm`, `hh`, `np` + `lead`, `rand`; `con` 1000: to samo; `oan` 1000: `cpo`, `rule`, `bm`, `hyl` + `lead`, `rand`; `cuad` 500: `ce`, `cp`, `rule`, `bm` + `lead`, `rand`; `loogle` 500: to samo; `locomo` 500: `cph`, `ce`, `rule`, `bm` + `lead`, `rand`; `fc` 250: `cp`, `bm`, domknięcie `v,thr=.75`, `tamcmc` + `lead`, `rand`. Razem 7 grup z 7 prac, 44 ramiona x 2 przebiegi x 150 pytań. `kle` poza testem (znana porażka, osobno na zapisanych wierszach). Skrypt `scratch/gate/grun.py`, wiersze `output/explore/gate/s1.jsonl` (etykieta `praca:tune:ramię`, zwykłe z dopiskiem `:nolp`), analiza `scratch/gate/replay.py`.
**Ustalone teraz (doprecyzowania definicji z `ideas/telemetry-gate.md`, zawsze na korzyść rywala):**
* A = przyjęte / zaproponowane tokeny, suma po żądaniach ramienia, z przebiegu zwykłego. N = średnia liczba wygenerowanych tokenów, z przebiegu zwykłego, wybór po NAJDŁUŻSZEJ (kierunek z pomiaru offline). L i E z przebiegu z log-prawdopodobieństwami, suma po tokenach wszystkich żądań ramienia; każde w dwóch wariantach: cała odpowiedź modelu (te same tokeny, po których liczone jest A) i sama ostatnia linia po `Answer:`. E = entropia 20 najlepszych tokenów po normalizacji, wybór po najniższej. **"Lepsze z L i E" w kryterium 1b = ten z czterech wariantów, którego bramka ma najwyższy średni wynik (wybór po fakcie na korzyść rywala).**
* Bramka (powtórka): 1000 losowań; każde ramię losuje własne 100 ze 150 pytań bez zwracania, bramka bierze ramię o najlepszej nagrodzie na swoim losowaniu i jest oceniana na 50 pytaniach, których wybrane ramię nie wylosowało. Bramka wybiera spośród WSZYSTKICH ramion grupy (prawdziwe + `lead` + `rand`). Wynik = miara zadania z `w.sc` (dla `evi` etykieta).
* Przedziały: 1000 losowań pytań ze zwracaniem wewnątrz każdej grupy (wagi krotności, te same dla wszystkich ramion i wybieraczy; podział 100 / 50 po pierwotnych pytaniach, więc powtórzone pytanie nie trafia na obie strony), grupy z równą wagą, percentyle 2,5 i 97,5. "Średnie prawdziwe ramię" = średni wynik ramion bez `lead` i `rand` na wszystkich pytaniach.
* Dodatkowo raportowane, bez kryterium: R (odsetek odmów), C (udział 4-gramów odpowiedzi obecnych w widoku), G (zgodność z odpowiedziami innych ramion), wybieracz z 30 etykietami, bramka z losową nagrodą, tokeny na krok per ramię, A z przebiegu z log-prawd. wobec A zwykłego.
**Kryteria (przepisane z instrukcji, nie do zmiany):**
* **1a (sygnał jest prawdziwy na świeżym biegu):** bramka z A minus średnie prawdziwe ramię >= +3 pkt, przedział nad zerem.
* **1b (element jest nasz):** bramka z A minus bramka z lepszym z L i E: cały przedział powyżej -1,0 pkt; ORAZ bramka z A minus bramka z N: przedział nad zerem.
* Wyniki: 1a pada -> `GATE REJECTED`. 1a i 1b przechodzą -> nagrodą toru jest A ("sygnał własny"). 1a przechodzi, 1b pada -> tor idzie dalej z najlepszym z L / E / N jako nagrodą ("sygnał opublikowany") i każdy raport mówi to w pierwszej linii.
**Reguła na dalsze etapy, ustalona teraz:** jeśli w etapie 1 A z przebiegu z log-prawdopodobieństwami da tę samą bramkę co A zwykłe (różnica średniego wyniku bramki w granicach +-0,5 pkt, a różnica odsetka per ramię średnio <= 0,01), etapy 2 i 4 biegną JEDNYM przebiegiem z log-prawdopodobieństwami (czas nie jest tam kryterium, a nagroda i kontrole pochodzą z tych samych żądań); inaczej dwoma.
**Przewidywanie przed biegiem:** 1a przejdzie: bramka z A ok. +4 do +6 pkt nad średnim prawdziwym ramieniem (offline +7,5 przy słabszych ramionach w puli), `lead` / `rand` wybierane w < 2% losowań. 1b: spodziewam się, że L (cała odpowiedź) uporządkuje ramiona prawie tak samo jak A: różnica A minus L w granicach +-1,5 pkt z przedziałem sięgającym poniżej -1,0, czyli **1b raczej padnie (ok. 60%)** i tor pójdzie dalej jako "sygnał opublikowany"; A nad N o ok. +2 z dolnym końcem blisko zera. Zegar: 44 ramiona x (ok. 60-105 s zwykłe + ok. 10% więcej z log-prawd.) = ok. 2,1 h.
Start biegu: 10:12 UTC, tmux `gq`, skrypt `logs/gate-s1.sh`, log `logs/gate-s1.log`, wiersze `output/explore/gate/s1.jsonl`, czekanie w tle z limitem 4,5 h (koniec = `S1DONE` w logu). Rozstrzyga kryteria 1a i 1b.

## Tor bramki: etap 1, WYNIK (2026-12-31 11:47 UTC): 1a przechodzi, 1b pada -> "sygnał opublikowany"
Bieg 10:12-11:47 UTC, solo, 88 przebiegów x 150 pytań (13 200 żądań), 0 błędów, 15 odpowiedzi uciętych limitem (prawie wszystkie `fc`), obraz `stock-b13793` w każdym wierszu. Wiersze `output/explore/gate/s1.jsonl`, tabela `output/explore/gate/s1.replay.txt` (`scratch/gate/replay.py`, 1000 losowań bramki, 1000 losowań pytań).
Wynik bramki per grupa (średnie prawdziwe ramię / najlepsze z etykietami / bramka z A / z L całej odpowiedzi / z E całej odpowiedzi / z N / 30 etykiet): `con` 56,3 / 62,7 / 58,1 / 59,6 / 60,0 / 59,1 / 58,7; `cuad` 52,2 / 55,7 / 55,1 / 55,2 / 55,2 / 55,5 / 53,7; `fc` 64,5 / 85,0 / 84,1 / 84,7 / 84,7 / 45,3 / 82,6; `locomo` 40,9 / 46,5 / 44,5 / 39,9 / 41,6 / 8,6 / 43,8; `loogle` 55,2 / 57,1 / 55,5 / 55,3 / 55,4 / 13,9 / 54,2; `maud` 49,3 / 60,3 / 57,4 / 58,2 / 59,1 / 47,1 / 55,5; `oan` 41,4 / 56,7 / 56,5 / 56,7 / 56,7 / 28,4 / 53,9.
Średnio po 7 grupach: bramka z A 58,8; z L (cała odpowiedź) 58,5; z E (cała odpowiedź) 58,9; L / E samej linii `Answer:` 50,1 / 51,9; z N (najdłuższa) 36,8, najkrótsza 34,9; odmowy R 52,8; 4-gramy z widoku C 56,9; zgodność G 50,7; 30 etykiet 57,5; losowa nagroda 41,1; średnie prawdziwe ramię 51,4; najlepsze z etykietami 60,6.
* **1a: bramka z A minus średnie prawdziwe ramię +7,4 [+3,0; +7,8] -> PRZECHODZI** (>= +3, przedział nad zerem). Strata do najlepszego ramienia 1,8 [1,6; 6,0]. `lead` / `rand` wybrane w 0 z 7000 losowań.
* **1b: bramka z A minus bramka z lepszym z L i E (E całej odpowiedzi): -0,2 [-3,2; +0,8] -> PADA** (dolny koniec poniżej -1,0); wobec L całej odpowiedzi +0,2 [-3,0; +1,2]. Druga część przechodzi: A minus N +21,9 [+15,0; +23,0]. Kryterium 1b pada jako zestaw.
* **Wniosek zgodny z regułą: element własny (odsetek przyjęć szkicu) nie daje więcej niż opublikowana pewność odpowiedzi. Tor idzie dalej z nagrodą E = średnia entropia 20 najlepszych tokenów po całej odpowiedzi (najlepsza z L / E / N: 58,9 wobec 58,5 i 36,8), niżej = lepiej. BRAMKA JEST ODTĄD ZŁOŻENIEM CZĘŚCI OPUBLIKOWANYCH ("sygnał opublikowany") i każdy dalszy raport mówi to w pierwszej linii.**
* Przewidywanie: 1a trafione co do znaku (przewidziane +4 do +6, wyszło +7,4), 1b trafione (L i E porządkują ramiona jak A), N nietrafione: przewidziałem +2, wyszło +21,9. Długość odpowiedzi wybiera ślepe ramiona (`loogle`: `rand` ma najdłuższe odpowiedzi; `locomo`: `lead`), więc kontrola offline "najdłuższa odpowiedź tylko -2,1" była przypadkiem tamtej puli ramion.
* A z przebiegu z log-prawdopodobieństwami daje tę samą bramkę: A minus A(lp) +0,2 [-1,2; +1,8], średnia różnica odsetka per ramię 0,0036 (<= 0,01). **Reguła spełniona: etapy 2 i 4 biegną jednym przebiegiem z log-prawdopodobieństwami.**
* Produkty uboczne: (a) tokeny na krok per ramię rosną z dowodem: `cuad` 5,16-5,19 (reranker) / 4,95-4,97 (BM25, bge-m3) / 3,58-3,93 (ślepe); `fc` 3,93 / 3,77 / 3,34; `loogle` 4,10 / 3,96 / 3,42; `locomo` 3,47 / 3,37 / 2,90; `oan` 3,06 / 2,91 / 2,84; `maud` 3,25 / 3,12 / 2,84. (b) Gdzie A się odwraca wśród prawdziwych ramion: `con` (`hh` 0,396 nad `np` 0,393, a wynik 0,567 wobec 0,627), `maud` (`rule` 0,334 nad `hh` 0,331, wynik 0,430 wobec 0,503): pary o podobnym dowodzie, różnica odsetka 0,003 = szum 100 żądań. (c) L i E liczone po samej linii `Answer:` są dużo gorsze (50,1 / 51,9): na pytaniach wyboru odpowiedź to jedna cyfra i model jest jej "pewny" także bez dowodu; sygnał siedzi w linii `Reasoning:`. (d) `kle` nie było w biegu; na zapisanych wierszach A odwraca się tam w 31 ze 127 par (wpis offline wyżej).
* Uwaga o przedziałach (ustalonych przed biegiem, nie zmieniam): losowanie pytań ze zwracaniem dokłada szumu do nagrody każdego wybieracza, więc rozkład z losowań leży niżej niż wynik punktowy (stąd +7,4 przy górnym końcu +7,8). Przedziały są przez to ostrożne (trudniej przejść kryterium "nad zerem").
* Dopisek 12:03 UTC (analiza, bez zmiany metody): mediany z losowań: A minus średnie prawdziwe ramię +5,8; strata 3,4; A minus E -0,8; A minus L -0,5; A minus N +19,5; A minus 30 etykiet +1,2. Wynik punktowy powtórki jest optymistyczny (ramię losuje 100 ze 150 pytań bez zwracania, więc szum nagrody to ok. jedna trzecia szumu 100 niezależnych żądań), a losowania z wagami mają szum ok. 1,3 raza większy niż prawdziwa bramka; prawda leży między nimi, bliżej mediany losowań. Werdykt 1b nie zależy od tego wyboru (oba końce: -0,2 i -0,8).

## Tor bramki: etap 2 (test wstępny na podzbiorach LongBench z `pkg/dataset`), wpis PRZED biegiem (2026-12-31 11:50 UTC)
**Sygnał opublikowany: nagrodą bramki jest entropia tokenów odpowiedzi (E), nie odsetek przyjęć szkicu; bramka jest złożeniem części opublikowanych.** A, L, N i reszta liczone obok jako kontrole z tych samych żądań (jeden przebieg z log-prawdopodobieństwami, reguła z etapu 1).
**Dane:** `scratch/gate/lbdump` (Go) ładuje podzbiór przez `dataset.Load("longbench-<podzbiór>")` (dokumenty ponad 100 tys. znaków odpadają), bierze `dataset.Sample(..., 150, seed 1)` (ziarno `pkg/bench`), tnie na kawałki `promptcompress.Chunks(…, 100)` i liczy `ScoreBM25` oraz `ScoreEmbedding` (bge-m3, port 8103); widok = `Kept` w budżecie znaków (4,4 znaku na token), kawałki w kolejności dokumentu. Zrzut `output/explore/gate/lb/`, bieg `scratch/gate/lb.py`, zadanie `logs/gate-s2.sh`, wiersze `output/explore/gate/s2.jsonl` (etykieta `lb-<podzbiór>:b<budżet>:<ramię>`), pełny dokument osobno `s2full.jsonl` (pierwsze 50 pytań podzbioru, tylko odniesienie).
**Pytania i budżety (mediana dokumentu w tokenach -> budżet; 3000 przy medianie >= 9000, inaczej jedna trzecia mediany):** `narrativeqa` 85 pytań (tyle przechodzi ładowarkę) 11 721 -> 3000; `qasper` 150, 4842 -> 1610; `multifieldqa_en` 150, 7130 -> 2380; `hotpotqa` 150, 14 181 -> 3000; `musique` 150, 16 331 -> 3000; `qmsum` 150, 11 786 -> 3000; `gov_report` 150, 9645 -> 3000; `lcc` 150, 2308 -> 770; `repobench-p` 150, 6390 -> 2130; `trec` 150, 7122 -> 2370.
**Ramiona (6 na podzbiór, ten sam budżet i prompt):** `bm25`, `embedding`, `first` jak w `pkg/promptcompress`, plus `tail` (ostatnie kawałki), `random`, `rerank` (BM25 -> bge-reranker-v2-m3 na 30 najlepszych kawałkach); pełny dokument tylko dla odniesienia.
**Odstępstwa i doprecyzowania, ustalone teraz:**
* Linie dłuższe niż 130 słów są przed cięciem dzielone na grupy zdań po ok. 100 słów (reguła `split` z `scratch/sel/w.py`): bez tego `gov_report` (dokument bez znaków nowej linii) jest JEDNYM kawałkiem `Chunks` i `Keep` zwraca pusty tekst dla każdego selektora.
* Zapytanie selektorów: pytanie z promptu tak jak wycina je `cmd/bench/promptcompress`; gdy dłuższe niż 2000 znaków (kod `repobench-p`), jego ostatnie 2000 znaków; gdy zadanie nie ma pytania: `lcc` ostatnie 2000 znaków dokumentu (miejsce uzupełnienia), `gov_report` zdanie polecenia.
* Prompty (tryb krótki, bez myślenia): pięć zbiorów QA: widok + `TERSE` projektu (linia `Reasoning:` i linia `Answer:`), 400 tokenów; `qmsum`: prompt spotkań projektu (`Reasoning:` + `Answer:` w 2-4 zdaniach), 400; `gov_report`: prompt ładowarki ("Write a one-page summary of the documents above."), 512; `lcc`, `repobench-p`, `trec`: prompty LongBench, 64.
* Miary: QA F1 (`pkg/metrics`), `qmsum` i `gov_report` ROUGE-L (`pkg/metrics`, zadanie streszczenia), `lcc` i `repobench-p` podobieństwo edycyjne LongBench (pierwsza linia bez komentarza, 2 LCS / suma długości), `trec` trafność klasy LongBench.
* Bramka: jak w etapie 1 (1000 losowań, 100 ze 150; `narrativeqa` 51 z 85), wybiera spośród wszystkich 6 ramion; przedziały jak w etapie 1. "Najlepsze jedno stałe ramię" = nazwa ramienia o najwyższym średnim wyniku po podzbiorach, wybrana z etykietami. "Wybieracz po długości odpowiedzi" = lepszy z kierunków (najdłuższa / najkrótsza), "wybieracz po log-prawdopodobieństwie" = lepszy z L całej odpowiedzi i L linii `Answer:` (oba wybory po fakcie, na korzyść rywala). "Nigdy nie wybiera `random`" = 0 z 1000 losowań na pierwotnej próbie, na każdym podzbiorze, gdzie najlepsze nielosowe ramię bije `random` o >= 5 pkt.
**Kryteria (z `ideas/telemetry-gate.md`, nie do zmiany):**
1. bramka minus najlepsze jedno stałe ramię, średnio po podzbiorach: >= +2 pkt, przedział nad zerem;
2. strata do najlepszego ramienia z etykietami każdego podzbioru: <= 2 pkt średnio;
3. bramka nad wybieraczem po długości odpowiedzi z przedziałem nad zerem i nie więcej niż 0,5 pkt poniżej wybieracza po log-prawdopodobieństwie;
4. bramka nigdy nie wybiera `random` na podzbiorze, gdzie selekcja bije `random` o >= 5 pkt.
Reguła zakresu: jeśli zestaw pada na dziesięciu podzbiorach, ale kryteria 2-4 przechodzą na sześciu podzbiorach tekstowego QA (`narrativeqa`, `qasper`, `multifieldqa_en`, `hotpotqa`, `musique`, `qmsum`), tor idzie dalej z zakresem "tekstowe QA", mówi to w każdym raporcie, a wygrana na `pkg/dataset` NIE jest zgłaszana. Każda inna porażka -> `GATE REJECTED`.
**Przewidywanie:** najlepsze jedno stałe ramię to `rerank` albo `embedding`; bramka zyska głównie tam, gdzie pytanie nie pomaga (`lcc`: `tail`; `gov_report`, `trec`), razem ok. +1,5 pkt średnio z przedziałem sięgającym zera, czyli **kryterium 1 raczej padnie (55%)**; kryterium 2 na styk (strata 1,5-2,5); 3 przejdzie; 4 może paść na `trec` albo `gov_report`, gdzie ramiona są blisko siebie, a `random` niewiele gorsze. Na sześciu zbiorach tekstowego QA kryteria 2-4 przejdą (65%). Zegar: 60 ramion, ok. 3,2 h, potem pełny dokument ok. 30 min.
**Dopisek przed biegiem (12:01 UTC), po próbie skryptu na 8 pytaniach (`s2dry.jsonl`, ramiona `tail`, `rerank`, `embedding`; kryteria bez zmian):** (a) z gołym promptem LongBench model 8B w trybie rozmowy objaśnia kod i pytanie zamiast odpowiadać (`lcc` 0,07, `trec` 0,00 na każdym ramieniu), więc `lcc` i `repobench-p` dostają jedną linię "Write only the next line of this code, exactly one line, without explanations and without a code block.", a `trec` linię "Answer with the type only, written exactly as in the examples, and nothing else." (po poprawce `lcc` 0,37-0,43, `repobench-p` 0,42-0,46, `trec` 0,50-0,63 na 8 pytaniach); (b) reranker odrzucał zapytanie z 2000 znaków kodu (HTTP 400), więc w ramieniu `rerank` zapytanie to ostatnie 700 znaków, a kawałek jest cięty do 2400 znaków (dla pytań tekstowych bez zmiany). Te 8 pytań na podzbiór zostaje w biegu (są częścią ustalonej próby 150).
Start biegu: 12:01 UTC, tmux `gq`, skrypt `logs/gate-s2.sh` (`LP=1`), log `logs/gate-s2.log`, wiersze `output/explore/gate/s2.jsonl`, znak końca ramion `S2ARMS`, końca całości `S2DONE`; czekanie w tle z limitem 7 h. Rozstrzyga kryteria 1-4 etapu 2.
Dopisek 12:11 UTC: w czasie biegu etapu 2 liczę w tle pamięć podręczną selektorów planowanych ramion etapu 4 (wektory bge-m3 i oceny rerankera na nieużytych pytaniach odbiorczych; `scratch/gate/pre4.py`, log `logs/gate-pre4.log`). Żadnych odpowiedzi modelu, żadnych wyników; czasy etapu 2 z tego okna nie są do cytowania jako zegar.
Dopisek 12:26 UTC (usterka biegu etapu 2, bez wyników): ramię `lcc` `rerank` przerwał błąd HTTP 400 rerankera (para zapytanie + kawałek gęstego kodu ponad 1024 tokeny gniazda; próba na 8 pytaniach tego nie złapała), reszta kolejki poszła dalej. Poprawka w `scratch/gate/lb.py`: po odmowie krótsze cięcia (700 / 1400, 500 / 900, 300 / 600 znaków); ramię dobiegnięte osobno o 12:26 (150 wierszy, 0 błędów) równolegle z `narrativeqa`. Prekomputacja pod etap 4 spowalniała bieg ok. dwukrotnie (`lcc` 0,26 -> 0,53 s na pytanie) i została zatrzymana o 12:22; dokończę ją po etapie 2.

## Tor bramki: etap 2, WYNIK (2026-12-31 14:53 UTC): kryteria 1, 2 i 4 padają, reguła zakresu też -> GATE REJECTED
**Sygnał opublikowany (nagroda = entropia tokenów odpowiedzi).** Bieg 12:00-14:53 UTC, 60 ramion, 8610 żądań, 0 błędów (jedno ramię, `lcc` `rerank`, dobiegnięte po usterce HTTP 400, patrz dopisek 12:26), 226 odpowiedzi uciętych limitem (kod i streszczenia), obraz `stock-b13793` w każdym wierszu. Wiersze `output/explore/gate/s2.jsonl`, tabele `s2.replay.txt` i `s2.replay-textqa.txt`, podsumowania `stage1.summary.json`, `stage2.summary.json`.
Wynik ramion (miara zadania x 100; `bm25` / `embedding` / `first` / `tail` / `random` / `rerank`) i bramka z E: `narrativeqa` 17,2 / **24,3** / 13,9 / 21,2 / 13,8 / 22,5, bramka 19,0; `qasper` 41,8 / **46,5** / 31,2 / 29,8 / 29,7 / 46,5, bramka 43,5; `multifieldqa_en` 54,3 / **55,0** / 50,4 / 34,3 / 41,2 / 53,3, bramka 52,7; `hotpotqa` **65,8** / 65,2 / 40,8 / 40,9 / 47,8 / 64,0, bramka 64,5; `musique` 38,9 / **50,9** / 18,7 / 16,4 / 25,6 / 42,6, bramka 49,6; `qmsum` 15,8 / **16,5** / 15,1 / 13,4 / 14,7 / 15,9, bramka 15,7; `gov_report` 18,1 / **18,5** / 18,3 / 17,0 / 18,1 / 18,2, bramka 18,3; `lcc` 44,7 / 44,0 / 30,8 / **45,4** / 35,7 / 43,2, bramka 43,4; `repobench-p` 50,0 / 52,2 / **52,4** / 52,1 / 49,4 / 47,9, bramka 50,3; `trec` 75,3 / **76,0** / 63,3 / 67,3 / 72,0 / 74,0, bramka 73,4.
Średnio po 10 podzbiorach: stałe ramiona `embedding` **44,9**, `rerank` 42,8, `bm25` 42,2, `random` 34,8, `tail` 33,8, `first` 33,5; najlepsze ramię z etykietami per podzbiór 45,1; bramka z E 43,0; z A 43,1; z L 42,8; z długości odpowiedzi 35,9 (najdłuższa) / 40,3 (najkrótsza); z 30 etykiet na ramię 42,9; losowa nagroda 38,6.
1. **Bramka minus najlepsze jedno stałe ramię (`embedding`): -1,9 [-3,7; -1,6] -> PADA** (wymagane >= +2, przedział nad zerem). Sufit tej różnicy, czyli wybór z etykietami per podzbiór minus `embedding`, to tylko +0,2: `embedding` jest najlepsze albo o włos od najlepszego na każdym z 10 podzbiorów, więc żaden wybieracz nie miał tu czego wygrać.
2. **Strata do najlepszego ramienia z etykietami: 2,1 [1,8; 3,9] -> PADA** (wymagane <= 2,0).
3. Bramka minus wybieracz po długości odpowiedzi (lepszy kierunek, najkrótsza): +2,7 [+0,8; +3,8], przedział nad zerem; bramka minus wybieracz po log-prawdopodobieństwie (lepszy wariant, cała odpowiedź): +0,2 (nie niżej niż -0,5) -> przechodzi.
4. **`random` wybrane tam, gdzie selekcja bije je o >= 5 pkt: `lcc` 29 z 1000 losowań (+9,7 pkt), `qasper` 14 z 1000 (+16,8 pkt) -> PADA**; na `hotpotqa`, `musique`, `multifieldqa_en`, `narrativeqa` 0 z 1000.
**Reguła zakresu (sześć podzbiorów tekstowego QA, kryteria 2-4):** strata 2,4 [1,9; 4,7] -> pada; kryterium 3 przechodzi (+2,6 [+1,0; +4,4] nad najkrótszą odpowiedzią, +0,2 wobec L); kryterium 4 pada (`qasper`: `random` w 12 z 1000). Bramka minus `embedding` na tych sześciu: -2,3 [-4,6; -1,8]. **Reguła zakresu nie ratuje: `GATE REJECTED: stage 2, criterion 1` (oraz 2 i 4).** Etapy 3 (pełny `prior-art`), 4 i 5 nie są uruchamiane; żaden zbiór odbiorczy ani zapieczętowany nie został dotknięty (dla etapu 4 policzono tylko część wektorów i ocen rerankera `loogle` acc2, bez odpowiedzi modelu).
**Przewidywanie wobec wyniku:** "kryterium 1 raczej padnie (55%)" trafione, ale z innego powodu niż myślałem: przewidziałem +1,5 z przedziałem przez zero, wyszło -1,9, bo nie ma podzbiorów, gdzie pytanie nie pomaga (`embedding` wygrywa nawet na `trec` i `gov_report`, a na `lcc` przegrywa z `tail` o 1,4 pkt). Kryterium 4 przewidziałem jako zagrożone na `trec` / `gov_report`; padło na `lcc` i `qasper`.
**Co pokazują dane:** (a) bramka robi to, co ma robić wybieracz bez etykiet: +3,6 [+1,8; +3,9] nad średnim ramieniem, nigdy nie bierze wyraźnie złych ramion na QA, remisuje z 30 etykietami na ramię (+0,2 [-0,7; +1,2]); (b) ale na LongBench "który selektor jest najlepszy" NIE zależy od rodzaju dokumentu: jedno ramię wygrywa wszędzie, więc wybór per rodzaj nie ma wartości, a szum wyboru kosztuje 2 pkt; (c) A, L i E są nie do odróżnienia także tutaj (43,1 / 42,8 / 43,0; E minus A -0,1 [-1,1; +0,8]); (d) odwrócenia sygnału: `narrativeqa` (`bm25` ma najniższą entropię 0,182 i wynik 17,2, `embedding` 0,202 i 24,3: bramka bierze `bm25` w 52% losowań), `lcc` (`rerank` 0,090 / 43,2 wobec `tail` 0,093 / 45,4), `repobench-p` (ramiona w granicach 4,5 pkt, entropie 0,085-0,097 bez związku z wynikiem). Na kodzie i przy 3-tokenowych odpowiedziach `trec` nagroda jest za słaba. (e) Tokeny na krok per ramię: `hotpotqa` 3,88-3,98 (`bm25` / `embedding` / `rerank`) wobec 3,48-3,56 (ślepe); `musique` 3,51-3,60 wobec 3,36-3,46; `multifieldqa_en` 3,87-3,90 wobec 3,51-3,61; `qasper` 3,66-3,73 wobec 3,50-3,59; `gov_report` 3,15 (`first`) wobec 2,98-3,06.
Dopisek 15:35 UTC, pełny dokument dla odniesienia (pierwsze 50 pytań podzbioru, `s2full.jsonl`, 0 błędów, bieg 14:53-15:34): średnio po 10 podzbiorach pełny dokument 46,3 wobec `embedding` 44,7, `bm25` 42,9, `rerank` 42,4 na tych samych pytaniach (losowe 34,0). Per podzbiór pełny / `embedding`: `narrativeqa` 25,9 / 23,7; `qasper` 49,3 / 47,2; `multifieldqa_en` 52,5 / 52,2; `hotpotqa` 61,0 / 59,6; `musique` 53,9 / 55,5; `qmsum` 15,3 / 15,8; `gov_report` 19,5 / 18,1; `lcc` 50,3 / 46,3; `repobench-p` 63,2 / 55,1; `trec` 72,0 / 74,0. Pełny dokument kosztuje 1,1-8,6 s na pytanie przy 12 wątkach (ramiona budżetowe 0,3-2,9 s). Tylko 50 pytań, bez przedziałów: liczby orientacyjne.

# Status toru bramki telemetrycznej, wiersz 169 (2026-12-31 15:40 UTC, KOŃCOWY)

**Wynik: `GATE REJECTED: stage 2, criterion 1`.** Tor zlecony przez właściciela (`ideas/telemetry-gate.md`), sesja `gate`, 10:03-15:40 UTC (limit 22:03). Jeden wiersz w `rounds.csv`: 169, `systems-stack`, `telemetry gate`, NARROW (krótki przegląd z rana), etap `smoke`, `failed`, powód `control`, ok. 310 min GPU, -1,9 [-3,7; -1,6]. Lejek soczewki w tej sesji (wzięte / TAKEN / NARROW / z testem odpowiedzi / po teście wstępnym / przyjęte): systems-stack 1/0/1/1/0/0.
**Etapy:** 1 (test zabójczy, 7 grup, 13 200 żądań): 1a przeszło (+7,4 [+3,0; +7,8] nad średnim prawdziwym ramieniem), 1b padło (odsetek przyjęć minus entropia odpowiedzi -0,2 [-3,2; +0,8]) -> od tej chwili "sygnał opublikowany". 2 (10 podzbiorów LongBench z `pkg/dataset`, 8610 żądań): bramka 43,0 wobec 44,9 dla jednego stałego ramienia `embedding` = **-1,9 [-3,7; -1,6]** (kryterium 1: wymagane >= +2), strata 2,1 (kryterium 2: <= 2,0), `random` wybrane w 29 / 14 z 1000 losowań na `lcc` / `qasper` (kryterium 4); kryterium 3 przeszło. Zakres "tekstowe QA" też pada (strata 2,4; `random` na `qasper`). Etapy 3, 4, 5 i bliźniak z myśleniem nie były uruchamiane.
**Mapa (nowe):** 10 podzbiorów LongBench w trybie krótkim przy jednym budżecie (770-3000 tokenów): `embedding` 44,9 / `rerank` 42,8 / `bm25` 42,2 / ślepe 33,5-34,8, pełny dokument 46,3 na 50 pytaniach; najlepsze ramię per podzbiór tylko +0,2 nad `embedding`. Sufity prac z `datasets/sel` bez zmian (bramkę 0 przechodzi tylko `maud`).
**Przepis:** bez zmian, aktywna baza bez elementu własnego. **Taksonomie / dochodzenia:** brak w tej sesji.
Cztery sygnały:
1. Przyjęte zmiany: 0.
2. Testy wyraźnie nad zerem nad aktywną bazą i ślepymi na nietkniętych pytaniach własnych zadań: bez zmian (domknięcie bez schematu z rundy 165, złożone z części publikowanych); ten tor nie doszedł do pytań odbiorczych.
3. Elementy własne: 0. Odsetek przyjęć szkicu niesie tę samą informację co entropia / log-prawdopodobieństwo odpowiedzi (58,8 / 58,9 / 58,5 w etapie 1; 43,1 / 43,0 / 42,8 w etapie 2).
4. Najlepszy trop: bez zmian (`np-1000` na `maud`: +3,0 [-1,5; +7,5]). Obserwacja z tego toru warta zdania w artykule: wybór selektora bez etykiet po pewności odpowiedzi z ok. 100 żądań na ramię remisuje z 30 etykietami na ramię (etap 1: +1,3 [-1,4; +2,8]; etap 2: +0,2 [-0,7; +1,2]) i bije średnie ramię o +3,6 do +7,4, ale to znana pewność odpowiedzi, nie nasz element, i nie bije najlepszego stałego ramienia tam, gdzie jedno ramię wygrywa wszędzie.
**Moje błędy w sesji:** (a) prekomputacja pod etap 4 puszczona obok biegu etapu 2 spowolniła go dwukrotnie przez 11 minut (zatrzymana; czasy tego okna nie są zegarem); (b) próba skryptu na 8 pytaniach nie złapała odmowy rerankera na gęstym kodzie, ramię `lcc` `rerank` trzeba było dobiec; (c) pierwsze godziny we wpisach podałem z pamięci i musiałem poprawić według `date -u`; (d) prompty kodu i klasyfikacji poprawiłem po próbie na 8 pytaniach z próby testowej (zapisane przed biegiem, kryteria bez zmian).
**Co dowodzą dane:** bramka per rodzaj dokumentu potrzebuje dwóch rzeczy naraz: mieszanki rodzajów, w której najlepszy stały selektor się zmienia, i nagrody lepszej niż opublikowana pewność odpowiedzi. LongBench nie daje pierwszego (jedno ramię wygrywa wszędzie), telemetria głowicy nie daje drugiego.
**Decyzje dla właściciela:** (a) czy zamknąć temat bramki, czy sprawdzić ją jeszcze na pracach z `datasets/sel` (tam offline wybór per praca był wart +6,1 nad domyślnym rerankerem), wiedząc, że byłoby to złożenie części opublikowanych; nieużyte zbiory odbiorcze czekają, skrypt `logs/gate-s4.sh` jest gotowy i nieuruchomiony; (b) nadal otwarte z poprzedniego statusu: artykuł empiryczno-systemowy czy dalsze szukanie.
**Zbiory:** żaden odbiorczy ani zapieczętowany nie został dotknięty; próby LongBench z etapu 2 są odtąd strojeniowe (`ideas/sweetspot.md` sekcja 7).
Stan maszyny: nic naszego nie biegnie (tmux `gq` zakończony); `llm` = `stock-b13793`, Qwen3-8B + głowica DFlash2 z flagami odniesienia (nie był ruszany w tej sesji), `rerank` = `stock-b13793`, `embed` = `latest`. Stara kolejka `sq` (pid 3072901, po sesji `agent`) nadal stoi pusta; nie moja, nie ruszałem.
