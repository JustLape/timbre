# Timbre – panašiai skambančių dainų paieška

Kursinis darbas. Programų sistemų projektavimas, Vilnius Tech, 2026 m. rudens semestras.

Timbre pagal vieną dainą suranda panašiai **skambančias**: lygina garsą aprašančius skaičius, o ne žanrą ar klausymo statistiką.
Rezultatus galima susiaurinti pagal tempą, tonaciją ir instrumentalumą, o prie kiekvienos dainos parašyta, kodėl ji pateko į sąrašą.

```
> python -m timbre --song-id t-0000 --tenant bendras
 #  Daina            Atlikėjas        Balas    BPM  Ton.  Kodėl
 1. Nightfield       Kepler Grove     0.908  126.0    8A  abi instrumentinės; labai panašus skambėjimas; 124 ir 126 BPM; …
 2. Slow Tide        Mara Vale        0.877   62.0    8A  124 ir 62 BPM - tas pats tempas dvigubai; abi instrumentinės; …
 3. Dusty Ember      Paper Project    0.593  125.5    6A  124 ir 125,5 BPM; abi instrumentinės
```

Čia eilutės sutrumpintos, programa parodo dešimt dainų.

**Būsena:** II užduotis (veikiantis prototipas) pateikta, tiksli jos versija yra žymoje `etapas-2`. Ruošiamasi III užduočiai. Dainos ir
jų skaičiai kol kas sugalvoti, ne išmatuoti iš garso; tikros yra juos lyginančios formulės.

## Reikalingi įrankiai ir versijos

| Įrankis | Versija | Kam |
|---|---|---|
| Python | 3.11 arba naujesnis | paleidimui |
| Git | bet kuri | projektui atsisiųsti |
| `pytest` ir kiti kūrimo įrankiai | surašyti `pyproject.toml`, įsidiegia patys | tik testams ir patikroms |

Paleidimui papildomų bibliotekų nereikia: `pyproject.toml` parašyta `dependencies = []`. Nereikia nei duomenų bazės, nei interneto.

## Konfigūracija

Nustatyti nieko nereikia. API raktų programa nenaudoja. Vienintelis pasirenkamas dalykas yra kitas katalogo failas: `--catalog kelias`.

## Paruošimas

```bash
git clone https://github.com/JustLape/timbre.git
cd timbre
```

Windows:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\activate
```

Linux ir macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
source .venv/bin/activate
```

- Jei PowerShell trečios komandos neleidžia, aktyvuoti nebūtina: visur vietoj `python` rašyk `.venv\Scripts\python`.
- Git Bash programoje Windows'e trečia komanda yra `source .venv/Scripts/activate`.
- Raidė `-e` būtina: be jos programa neras dainų katalogo.

## Paleidimas viena komanda

```bash
python -m timbre --song-id t-0000 --tenant bendras
```

`--song-id` yra daina, pagal kurią ieškoma, `--tenant` – kieno vardu: `t-77` ir `t-88` yra klientai, o `bendras` – lankytojas, neįkėlęs
savo dainų. Visus argumentus parodo `python -m timbre --help`.

## Testai

```bash
python -m pytest
```

Testams nereikia nei interneto, nei duomenų bazės. Jie trunka apie 10 sekundžių. Svarbiausias yra
`test_document_example_gives_all_six_scores` faile `tests/test_scoring.py`: jis tikrina šešis balus, suskaičiuotus I užduoties dokumente.

| Ko nori | Komanda |
|---|---|
| tik II užduoties testų | `python -m pytest -m stage2` |
| visų patikrų: testų, tipų, nuorodų ir kitų | `python _tools/check.py` |

## Pavyzdiniai duomenys

`data/catalog.json` jau yra repozitorijoje: 679 dainos, iš jų 607 bendros ir 72 įkeltos dviejų klientų. Kas jame yra, kokia failo forma
ir kaip jį sukurti iš naujo, parašyta [data/CONTEXT.md](data/CONTEXT.md).

## Demonstravimo žingsniai

1. **Pagrindinis scenarijus.** Dešimt dainų: visų tempas 118–130, visos instrumentinės, visų atlikėjai skirtingi, nė vienos užklausos
   atlikėjo (`A-1021`), prie kiekvienos bent du paaiškinimai.

   ```bash
   python -m timbre --song-id t-0000 --tenant bendras --bpm-min 118 --bpm-max 130 --instrumental-only
   ```

2. **Paieška pagal pavadinimą,** kai id nežinomas. Jei tokių dainų kelios, programa jas išvardija ir paprašo pasirinkti.

   ```bash
   python -m timbre --title "Pateikta daina" --artist "A-1021" --tenant bendras
   ```

3. **Kiti svoriai – kita eilė.** Čia svarbiausias tempas, todėl pirma tampa „Slow Tide“. Nepaminėtas kriterijus į balą neįeina.

   ```bash
   python -m timbre --song-id t-0000 --tenant bendras --weights vector=0.1,tempo=0.8,key=0.1
   ```

4. **Klaidos.** Nėra tokios dainos; svoris per didelis; visi svoriai nuliniai; tempas „nuo“ didesnis už „iki“. Kiekviena klaida turi
   kodą laužtiniuose skliaustuose.

   ```bash
   python -m timbre --song-id nera-tokios --tenant bendras
   python -m timbre --song-id t-0000 --tenant bendras --weights vector=1.5
   python -m timbre --song-id t-0000 --tenant bendras --weights vector=0,tempo=0,key=0,loudness=0,mood=0
   python -m timbre --song-id t-0000 --tenant bendras --bpm-min 130 --bpm-max 118
   ```

5. **Dalinis rezultatas.** Prašoma dešimties dainų, bet tokiems siauriems filtrams tinka tik keturios. Programa jas parodo ir pasako,
   kad labiausiai apribojo tempas.

   ```bash
   python -m timbre --song-id t-0000 --tenant bendras --bpm-min 121 --bpm-max 121.5 --instrumental-only
   ```

6. **Klientų atskyrimas.** Dainą `t-3000` įkėlė klientas `t-88`, todėl tik jis ir gali pagal šią dainą ieškoti. Klientui `t-77` programa
   abu kartus atsako, kad tokios dainos nėra: ir ieškant, ir bandant ją pašalinti.

   ```bash
   python -m timbre --song-id t-3000 --tenant t-88 --limit 3
   python -m timbre --song-id t-3000 --tenant t-77
   python -m timbre --song-id t-3000 --tenant t-77 --remove
   ```

7. **Bendras katalogas tik skaitomas,** o savo dainą pašalinti galima. Pirma komanda baigiasi klaida, antra pakeičia katalogą; jį
   grąžina `git checkout data/catalog.json`.

   ```bash
   python -m timbre --song-id t-0001 --tenant bendras --remove
   python -m timbre --song-id t-3001 --tenant t-88 --remove
   ```

8. **Įkelta daina niekada nebūna atsakyme,** net ją įkėlusiam klientui: visi rezultatai yra iš bendro katalogo.

   ```bash
   python -m timbre --song-id t-2000 --tenant t-77 --limit 5
   ```

Jei senoje Windows konsolėje lietuviškos raidės susijaukia, prieš tai paleisk `chcp 65001`.

## Kur skaityti toliau

| Klausimas | Failas |
|---|---|
| Kaip viskas veikia, viename ekrane | [CONTEXT.md](CONTEXT.md) |
| Kodėl padaryta būtent taip | [docs/kaip-veikia.md](docs/kaip-veikia.md) |
| Kur kas guli | [AGENTS.md](AGENTS.md) |

| Užduotis | Dokumentas | Būsena |
|---|---|---|
| I. Projektavimo dokumentas | [docs/1-etapas-projektavimo-dokumentas.md](docs/1-etapas-projektavimo-dokumentas.md) | pateikta, patvirtinta |
| II. Veikiantis prototipas | [docs/2-uzduotis-prototipas.md](docs/2-uzduotis-prototipas.md) | pateikta |
| III. Galutinis sprendimas ir architektūros dokumentas | [planas](docs/3-etapo-planas.md) | rengiama |

## AI panaudojimas

- **II užduotyje** AI padėjo rašyti testų juodraščius, argumentų skaitymą, katalogo generatorių ir dokumentaciją. Laukiamos testų
  reikšmės nėra AI išvestis: jos suskaičiuotos pagal I užduoties dokumento formules.
- **Po II užduoties** su „Claude Code“ atliktas kodo auditas ir pertvarka: vardai, tekstai, dokumentai, rastos klaidos. Planą tvirtino
  autorius. Kas pasikeitė ir kaip tai patikrinti, surašyta [docs/kaip-veikia.md](docs/kaip-veikia.md#9-nukrypimai-po-ii-etapo).
- **Pati programa** AI kol kas nenaudoja: ji gauna paruoštus skaičius ir juos lygina.
