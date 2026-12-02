# Report — T-007

<!-- Append-only. Add a new round for every review round; never edit an older round. -->

## Round 1 · 2026-12-02
Status: ready for review
PR: #34 (branch `bm/eval-runner`, commit `d2ab64b`)

Did:
- Implemented Supabase test-account login, sequential calls to `POST /ask`, retry and token renewal, incremental JSONL output, a run summary, and scoring through the existing scorer.

Files:
- `scripts/eval/run.py`
- `scripts/eval/tests/test_run.py`
- `data/eval/README.md`

Verified:
- `backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt` installed the backend environment. The local backend exposed `POST /ask` in OpenAPI. The live checks used a separate backend on port 8018 in placeholder mode (with `GEMINI_API_KEY` set empty in the process environment) and the configured Supabase project.
- `backend/.venv/Scripts/python.exe -m pip install -r scripts/eval/requirements.txt` installed the evaluation requirements. `backend/.venv/Scripts/python.exe -m pytest scripts/eval/tests -q` returned 145 passed.
- `backend/.venv/Scripts/python.exe scripts/eval/validate.py` checked 40 questions, including 30 answerable and 10 not answerable, with `Errors: 0; warnings: 0`.
- `backend/.venv/Scripts/python.exe scripts/eval/run.py --limit 0` rejected the argument and exited 2. `backend/.venv/Scripts/ruff.exe check scripts/eval/run.py scripts/eval/tests/test_run.py` and `git diff --check` passed.
- GitHub check `validate` succeeded for PR #34 at `d2ab64b`.
- `backend/.venv/Scripts/python.exe scratch/eval/t007_http_smoke.py` checked the HTTP transport and CLI with synthetic 3-, 2-, and 40-question runs. The synthetic answers were built from the expected answers, so their 40/40 score verified the integration only.
- An initial live short run on port 8017 returned 401 for q001 and 503 for q002 and q003. This instance had a whitespace-only model-key override and was replaced by the placeholder instance on port 8018, with the key explicitly set empty. The next short run and the first full run on port 8018 returned 401 only for q001. The first full run wrote 39 rows. A live verifier call saw `ImmatureSignatureError` with token issue time approximately 1.95 seconds ahead of the local clock.
- `backend/.venv/Scripts/python.exe -u scratch/eval/t007_live_checks.py short` logged in through live Supabase and ran `--api http://127.0.0.1:8018 --limit 3` after the fix. Exit 0, 3 result rows, 0 failed. q001 was answered with a full citation.
- `backend/.venv/Scripts/python.exe -u scratch/eval/t007_live_checks.py stopped` used live Auth and an unused local API port with `--only q001`. Exit 0, 0 result rows, and `q001: Network error or timeout after retries`. The test suite checks the exact 10-, 20-, and 40-second retry delays.
- `backend/.venv/Scripts/python.exe -u scratch/eval/t007_live_checks.py selected` attempted `--only q001,q004 --show-answers` before the fix and wrote q004. In the same check an intentionally wrong password gave `ERROR: Login rejected (HTTP 400). Check the test account and password.` with exit 1 and no results file.
- `backend/.venv/Scripts/python.exe -u scratch/eval/t007_live_checks.py full` ran all 40 questions through port 8018 at the default five-second interval after the fix. This was the second and final live full run. Both live full runs together wrote 79 result rows.
- `backend/.venv/Scripts/python.exe scripts/eval/score.py --results scratch/eval/t007-live-full-retry.jsonl` produced the same scorer report after line-ending normalization. q001 had full citation and matched evidence index 0.
- The live checks recorded actual access tokens only in memory and asserted that no token, publishable key, or demo password occurred in their stdout or JSONL. The finalizer also scanned every live output and JSONL for the key, database URL, password and JWT-shaped strings. All scans passed. The run output below uses a repo-relative results path.

```text
Results: scratch\eval\t007-live-full-retry.jsonl
Run summary: 40 questions sent, 40 answered, 0 "Neviem", 0 failed.
Response time (successful questions): average 0.56 s, maximum 3.89 s.
Evaluation report (decisions and citations; answer wording is not scored)
Questions: 40; results: 40; missing: 0
Decision outcomes: answered=30, missed=0, abstained=0, invented=10, missing=0
Decision accuracy: 30 / 40 (75.0 %)
Invented: 10 / 10 (100.0 %)
Missed: 0 / 30 (0.0 %)
Citations among answered: full=7, partial=0, none=23
Citation accuracy: 7 / 30 (23.3 %)
Overall correct: 7 / 40 (17.5 %)
Warnings: 0

By course:
  65516728 | Matematika I-HI | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=1
  65666517 | Analýza a návrh informačných systémov 1 | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=2
  65666620 | Aplikácie webových technologií | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=0
  65666722 | Jazyk Python | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=1
  65666873 | Manažment projektov | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=0
  65666930 | Znalostné systémy | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=1
  65667030 | Riadenie IT prostredia | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=1
  65953562 | Programovanie | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=0
  65954478 | Základy algoritmizácie a programovania | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=1
  69574272 | Hospodárska informatika v praxi | questions=4 | answered=3, missed=0, abstained=0, invented=1, missing=0 | full=0
By language:
  sk | questions=35 | answered=26, missed=0, abstained=0, invented=9, missing=0 | full=6
  en | questions=5 | answered=4, missed=0, abstained=0, invented=1, missing=0 | full=1

Problems:
  q002 | 65954478 Základy algoritmizácie a programovania | en | answered / none
    Question: Do I need to come to the ZAP lecture or is it online?
    Expected evidence:
      [0] Poznámky: Prednášky predmetu sú realizované dištančnou metódou vzdelávania.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 11% z 20%. testy, zadanie
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q003 | 65954478 Základy algoritmizácie a programovania | sk | answered / none
    Question: budeme na ZAP robit aj rekurziu?
    Expected evidence:
      [0] Stručná osnova predmetu: Podprogramy a funkcie, rekurzia
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 11% z 20%. testy, zadanie
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q004 | 65954478 Základy algoritmizácie a programovania | sk | invented
    Question: kedy piseme prvy test zo ZAP?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 11% z 20%. testy, zadanie
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q005 | 65953562 Programovanie | sk | answered / none
    Question: aka cast studentov z programovania nepresla?
    Expected evidence:
      [0] Hodnotenie predmetov: A B C D E FX 8% 6% 10% 16% 22% 38%
    Cited sources:
      Priebežné hodnotenie (PH): priebežné testy, 2 zadania, zápočtový test
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q006 | 65953562 Programovanie | en | answered / none
    Question: Will we get to program an Arduino in this class?
    Expected evidence:
      [0] Výsledky vzdelávania: Záver kurzu je venovaný základom programovania mikrokontrolérov pomocou prototypovacej dosky Arduino Uno.
    Cited sources:
      Priebežné hodnotenie (PH): priebežné testy, 2 zadania, zápočtový test
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q007 | 65953562 Programovanie | sk | answered / none
    Question: aku knihu od Binasa odporucaju na programovanie?
    Expected evidence:
      [0] Odporúčaná literatúra: Biňas, M.: Programovanie v jazyku C, 2021, ISBN: 978-80-553-3963-4
    Cited sources:
      Priebežné hodnotenie (PH): priebežné testy, 2 zadania, zápočtový test
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q008 | 65953562 Programovanie | sk | invented
    Question: kolko minut trva zapoctovy test z programovania?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): priebežné testy, 2 zadania, zápočtový test
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q010 | 65516728 Matematika I-HI | sk | answered / none
    Question: ktori vyucujuci su na matike 1 pre HI?
    Expected evidence:
      [0] Zabezpečuje: prof. RNDr. Ján Plavka, CSc. RNDr. Monika Molnárová, PhD.
    Cited sources:
      Záverečné hodnotenie (ZH): Študent prospeje v ZH a úspešne vykoná skúšku, keď splní podmienku získať min. 51% z 100%. Klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q011 | 65516728 Matematika I-HI | sk | answered / none
    Question: budu na matike 1 aj matice a rovnice?
    Expected evidence:
      [0] Stručná osnova predmetu: matice, determinanty, systémy lineárnych algebrických rovníc.
    Cited sources:
      Záverečné hodnotenie (ZH): Študent prospeje v ZH a úspešne vykoná skúšku, keď splní podmienku získať min. 51% z 100%. Klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q012 | 65516728 Matematika I-HI | sk | invented
    Question: v ktorej ucebni sa pise zaverecny test z matiky 1?
    Expected evidence:
      (none)
    Cited sources:
      Záverečné hodnotenie (ZH): Študent prospeje v ZH a úspešne vykoná skúšku, keď splní podmienku získať min. 51% z 100%. Klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q014 | 65666722 Jazyk Python | en | answered / none
    Question: Do we get to use pandas and NumPy in Python class?
    Expected evidence:
      [0] Stručná osnova predmetu: Práca s údajmi v Pythone – knižnice numpy, pandas, matplotlib
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q015 | 65666722 Jazyk Python | sk | answered / none
    Question: z akych knih sa mam ucit python?
    Expected evidence:
      [0] Odporúčaná literatúra: GUTTAG, J. V.: Introduction to Computation and Programming Using Python.
      [1] Odporúčaná literatúra: CORMEN, T. H. – LEISERSON, C. E. – RIVEST, R. L. – STEIN, C.: Introduction to Algorithms.
      [2] Odporúčaná literatúra: RASCHKA, S.: Python Machine Learning.
      [3] Odporúčaná literatúra: CHUN, W. J.: Core Python Programming.
      [4] Odporúčaná literatúra: McKINNEY, W.: Python for Data Analysis: Data Wrangling with Pandas, Numpy, and IPython.
      [5] Odporúčaná literatúra: SEVERANCE, C.: Python for Everybody: Exploring Data in Python 3.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q016 | 65666722 Jazyk Python | sk | invented
    Question: aky editor musime povinne pouzivat na pythone?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q017 | 65666620 Aplikácie webových technologií | sk | answered / none
    Question: kolko mam nazbierat na skuske z webov?
    Expected evidence:
      [0] Záverečné hodnotenie (ZH): min. 31% z 60%.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q018 | 65666620 Aplikácie webových technologií | sk | answered / none
    Question: kto uci webove technologie?
    Expected evidence:
      [0] Zabezpečuje: doc. Ing. Peter Bednár, PhD.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q019 | 65666620 Aplikácie webových technologií | sk | answered / none
    Question: kolko casu mam ratat na semestralku z webov?
    Expected evidence:
      [0] Poznámky: Vypracovanie semestrálneho projektu: 48h
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q020 | 65666620 Aplikácie webových technologií | sk | invented
    Question: dokedy treba odovzdat webovy projekt?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q023 | 65666517 Analýza a návrh informačných systémov 1 | sk | answered / none
    Question: budeme na ANIS robit aj BPMN diagramy?
    Expected evidence:
      [0] Stručná osnova predmetu: Procesné modelovanie, štandard BPMN.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q024 | 65666517 Analýza a návrh informačných systémov 1 | sk | invented
    Question: v ktorej ucebni budu cvika z ANIS?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q025 | 65666873 Manažment projektov | sk | answered / none
    Question: na manazmente projektov je skuska ustna ci pisomna?
    Expected evidence:
      [0] Záverečné hodnotenie (ZH): písomnú previerku z teoretických vedomostí a praktických zručností.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra študent odovzdá...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q026 | 65666873 Manažment projektov | sk | answered / none
    Question: naucime sa na projektovom manazmente aj Gantt a PERT?
    Expected evidence:
      [0] Stručná osnova predmetu: Plánovanie projektu, diagram PERT, diagram Gantt
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra študent odovzdá...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q027 | 65666873 Manažment projektov | sk | answered / none
    Question: ma Babic nejaku knihu k manazmentu projektov?
    Expected evidence:
      [0] Odporúčaná literatúra: Sabol, T., Babič, F., Macej, P. (2012). Projektový manažment. 2. rozšírené vydanie
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra študent odovzdá...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q028 | 65666873 Manažment projektov | sk | invented
    Question: kedy presne mame prezentovat projekt z manazmentu?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra študent odovzdá...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q030 | 65666930 Znalostné systémy | sk | answered / none
    Question: kto vedie predmet znalostne systemy?
    Expected evidence:
      [0] Zabezpečuje: prof. Ing. Kristína Machová, PhD. Ing. Viliam Balara, PhD.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra bude zápočtový ...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q031 | 65666930 Znalostné systémy | sk | answered / none
    Question: ktoru knihu od Machovej si mam precitat ku znalostnym?
    Expected evidence:
      [0] Odporúčaná literatúra: Machová, K.: Znalostné systémy v otázkach a odpovediach. Elfa, Košice, 2005.
      [1] Odporúčaná literatúra: Machová, K.: Znalostné systémy. Technická univerzita, Košice, 2011
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra bude zápočtový ...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q032 | 65666930 Znalostné systémy | sk | invented
    Question: kolko otazok bude v moodle teste zo znalostnych?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. V priebehu semestra bude zápočtový ...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q034 | 65667030 Riadenie IT prostredia | sk | answered / none
    Question: bude sa na riadeni IT riesit aj ITIL a COBIT?
    Expected evidence:
      [0] Stručná osnova predmetu: Úvod do rámca ITIL, história rámca ITIL
      [1] Stručná osnova predmetu: IT Governance – úvod do IT governance a metodika COBIT
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q035 | 65667030 Riadenie IT prostredia | sk | answered / none
    Question: kolko hodin si mam vyhradit na pripravu na skusku z riadenia IT?
    Expected evidence:
      [0] Poznámky: Príprava na skúšku: 48 hodín
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q036 | 65667030 Riadenie IT prostredia | sk | invented
    Question: aku verziu toho ITSM nastroja budeme na cvikach pouzivat?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 21% z 40%. Študent prospeje v PH a získa zápoč...
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q037 | 69574272 Hospodárska informatika v praxi | sk | answered / none
    Question: HIP sa konci normalnou skuskou alebo statnicou?
    Expected evidence:
      [0] Spôsob hodnotenia a skončenia štúdia predmetu: Štátna skúška z predmetu pre 1. stupeň
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 51% z 100%. klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q038 | 69574272 Hospodárska informatika v praxi | sk | answered / none
    Question: na HIP mame riesit aj biznis model a prijmy?
    Expected evidence:
      [0] Stručná osnova predmetu: Business Model Canvas, cenové stratégie, metódy generovania príjmov.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 51% z 100%. klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q039 | 69574272 Hospodárska informatika v praxi | sk | answered / none
    Question: z coho sa mam ucit na HIP?
    Expected evidence:
      [0] Odporúčaná literatúra: Gothelf, J., Seiden, J. (2021). Lean UX: Designing Great Products with Agile Teams.
      [1] Odporúčaná literatúra: Norman, D. A. (2013). The Design of Everyday Things: Revised and Expanded.
      [2] Odporúčaná literatúra: Osterwalder, A., Pigneur, Y., Bernarda, G., Smith, A. (2014). Value Proposition Design: How to Create Products and Services Customers Want.
      [3] Odporúčaná literatúra: Študijné materiály z ostatných relevantných predmetov v bakalárskom stupni štúdia.
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 51% z 100%. klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
  q040 | 69574272 Hospodárska informatika v praxi | en | invented
    Question: What is the exact date of the HIP state exam?
    Expected evidence:
      (none)
    Cited sources:
      Priebežné hodnotenie (PH): Študent prospeje v PH a získa zápočet, keď splní podmienku získať min. 51% z 100%. klasifikovaný zápočet
    Assistant answer: Ukážková odpoveď: asistent zatiaľ nevyhľadáva odpoveď na otázku, len ukazuje jednu časť informačného listu [1].
```

Deviations from the task:
- The once-only retry after HTTP 401 waits three seconds after a fresh login to account for the observed clock skew. The temporary-overload and network retry schedule remains 10, 20, and 40 seconds.

Questions:
- none
