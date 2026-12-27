# Visa sistema viename ekrane

Paduodi vieną dainą, gauni panašiai skambančių sąrašą su paaiškinimais:

```
tavo daina → 200 panašiausių → balas kiekvienai → be kartojimų → 10 kuo įvairesnių → lentelė su „kodėl“
```

Toliau trys lentelės: kuo eina daina, kur guli duomenys ir kas pajuda, kai ką nors keiti. Kodo keliai rašomi nuo `src/timbre/`, kiti
(`data/`, `scripts/`, `tests/`) – nuo šakninio aplanko. Į „kodėl taip?“ atsako [docs/kaip-veikia.md](docs/kaip-veikia.md).

## 1. Dainos kelias

Programa prasideda `cli.py:main`. Ji perskaito argumentus ir atidaro **katalogą**, t. y. failą su visomis dainomis
(`adapters/json_catalog.py`). Jei nurodei ne id, o pavadinimą, suranda dainos id. Toliau `app/search_service.py` iš eilės kviečia
devynis žingsnius: pirmus tris – `search`, likusius – `search_similar`. Antrą funkciją galima kviesti ir tiesiai, turint pačią dainą.

| Nr. | Kas vyksta | Kur |
|---|---|---|
| 1 | Patikrina **svorius**: kiek ieškant svarbus skambesys, tempas, nuotaika, tonacija ir garsumas | `domain/scoring.py:validate_weights` |
| 2 | Patikrina filtrus ir prašomą kiekį | `app/search_service.py:_validate_filters` |
| 3 | Randa tavo dainą bendrame kataloge arba tarp tavo įkeltų | `adapters/in_memory.py:get_track` |
| 4 | Atmeta filtrams netinkančias ir tavo dainos atlikėjo dainas. Iš likusių paima 200, kurių skambesys panašiausias. Tai **kandidatai** | `adapters/in_memory.py:fetch_candidates` |
| 5 | Palygina kandidatus tarpusavyje. To reikės 7 žingsniui | `app/search_service.py:_compute_pairwise` |
| 6 | Kiekvienam kandidatui suskaičiuoja **balą**, t. y. kiek jis panašus į tavo dainą, ir surikiuoja nuo geriausio | `domain/scoring.py:score_all` |
| 7 | Atrenka: išmeta **dublikatus** (tą pačią dainą kitu vardu), palieka po vieną atlikėjo dainą, renka kuo įvairesnes | `domain/selection.py` |
| 8 | Parašo, kodėl daina pateko į sąrašą | `domain/explain.py:explain` |
| 9 | Sudeda atsakymą. Jį lentele arba JSON atspausdina `cli.py` | `domain/models.py:SearchResult` |

Balas yra skaičius nuo 0 iki 1. Jį sudaro penki palyginimai, **kriterijai**, ir kiekvienas turi savo svorį: skambesys 0,70, tempas
0,10, nuotaika 0,10, tonacija 0,05, garsumas 0,05. Skambesį aprašo **vektorius** – 256 skaičiai.

## 2. Duomenys

| Kas | Kur gimsta | Kur guli | Kas skaito | Kas keičia |
|---|---|---|---|---|
| Dainos ir jų skaičiai | `scripts/seed_catalog.py` (sugalvoti, ne iš garso) | `data/catalog.json` | `adapters/json_catalog.py` | generatorius ir `--remove` |
| Numatytieji svoriai | I etapo dokumentas | `domain/scoring.py`, lentelė `DEFAULT_CRITERIA` | 1 ir 6 žingsniai | `--weights`, tik tai paieškai |
| Kandidatų tarpusavio panašumai | 5 žingsnis | atmintyje, kol vyksta paieška | 7 žingsnis | niekas |
| Balai ir paaiškinimai | 6 ir 8 žingsniai | atsakyme | `cli.py` | niekas |

Dainos priklauso **bendram katalogui** (`bendras`) arba **klientui**, kuris jas įkėlė, pvz. `t-77`. Ieškoti gali pagal bendrą ir savo
dainą, atsakyme būna tik bendros, o pašalinti gali tik savo. Visas tris taisykles laiko `adapters/in_memory.py`.

## 3. Poveikis

| Keiti | Pajuda | Nepajuda |
|---|---|---|
| svorius | balai, kurios dainos patenka ir kokia jų eilė. Jei keiti numatytuosius, krinta `tests/test_approved_values.py` (juos keičia tik autorius) ir pasensta skaičiai šiame faile, README ir `docs/kaip-veikia.md` | kandidatai: jie renkami tik pagal skambesį. Šešių dokumento balų testas `tests/test_scoring.py`: jis turi savo svorius |
| kriterijaus formulę | balai, kurios dainos patenka ir kokia jų eilė, dalis paaiškinimų, šešių dokumento balų testas | kandidatai, katalogas |
| dublikatų ar įvairovės taisyklę, atlikėjo limitą | kurios dainos lieka ir kokia jų eilė | balai, kandidatai |
| kas laikoma tuo pačiu atlikėju (`domain/selection.py:main_artist`) | kandidatai, dublikatai, atlikėjo limitas | balai |
| kandidatų kiekį (200) | kandidatai, todėl ir sąrašas | kiekvienos dainos balas |
| pridedi kriterijų | `domain/scoring.py`: klasė ir viena eilutė lentelėje `DEFAULT_CRITERIA`; balai ir sąrašas, kaip keičiant svorius | kiti kriterijai, bendro balo formulė, atranka, `cli.py`, seni testai. Stulpelyje „Kodėl“ savo priežasties jis neturės, kol jos neįrašysi `domain/explain.py` |
| pridedi dainos skaičių, kurio reikia naujam kriterijui | katalogo laukas `extra` ir jį pildantis generatorius | visa programa: ji perduoda jį nežinodama, ką jis reiškia |
| pridedi garso modelį | `domain/constants.py`: eilutė lentelėje `VECTOR_LENGTHS`. Ribas 0,98 (dublikatas) ir 0,85 („labai panašus skambėjimas“) teks išmatuoti iš naujo | formulės, atrankos eilė, seni testai |
| pridedi filtrą | `domain/models.py:FilterSpec`, `adapters/in_memory.py`: funkcija ir įrašas `FILTERS`, `cli.py`: argumentas ir pavadinimas | balai, atranka, kalto filtro paieška |
| katalogo formą | generatorius, `adapters/json_catalog.py`, [data/CONTEXT.md](data/CONTEXT.md) | `domain/`, `app/` |
| saugyklą (JSON į duomenų bazę) | naujas failas aplanke `adapters/`, vieta, kur saugykla sukuriama (dabar `cli.py:main`), viena eilutė `tests/test_repository_contract.py` | `domain/`, `app/` |
| naudotojo tekstą | `domain/messages.py` arba `cli.py` ir jį tikrinantis testas | skaičiai |

Projektas sudėtas pagal **ICM**: agentas iš aplankų ir trumpų failų supranta, ką skaityti. Pagal šį metodą `CONTEXT.md` tik rodytų kelią, o
čia yra ir turinio. Taip padaryta tyčia: kodo failų vos keliolika, tad vieno ekrano pakanka.
