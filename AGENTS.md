# Timbre: kur kas yra

Timbre pagal vieną dainą suranda panašiai skambančias ir paaiškina, kodėl kiekviena pateko į sąrašą.
Tai kursinio darbo prototipas: komandinės eilutės programa Python kalba, be papildomų bibliotekų.

Pirmiausia perskaityk [CONTEXT.md](CONTEXT.md). Ten viename ekrane telpa visa sistema.

## Kur kas gyvena

| Vieta | Kas ten |
|---|---|
| `src/timbre/domain/` | skaičiavimas: balai, atranka, paaiškinimai. Be failų ir tinklo |
| `src/timbre/app/` | paieškos eiga: devyni žingsniai iš eilės |
| `src/timbre/ports/` | ką turi mokėti bet kuri dainų saugykla |
| `src/timbre/adapters/` | dvi tokios saugyklos: atmintyje ir JSON faile |
| `src/timbre/cli.py` | komandinė eilutė: perskaito argumentus, parodo atsakymą |
| `data/` | dainų katalogas ir [jo taisyklės](data/CONTEXT.md) |
| `scripts/` | katalogo generatorius |
| `tests/` | testai: `test_scoring.py` tikrina `scoring.py` ir taip toliau, o likę – [po vieną pažadą](_meta/conventions.md#testai) |
| `docs/` | du dėstytojui pateikti dokumentai, [atsakymai į „kodėl?“](docs/kaip-veikia.md) ir [III etapo planas](docs/3-etapo-planas.md) |
| `_meta/` | [taisyklės](_meta/conventions.md) ir [žodynėlis](_meta/glossary.md) |
| `_tools/` | patikros |

## Noriu X → eik į Y

| Noriu | Eik į |
|---|---|
| paleisti ir pamatyti rezultatą | [README.md](README.md) |
| suprasti kelią nuo užklausos iki atsakymo | [CONTEXT.md](CONTEXT.md), 1 lentelė |
| sužinoti, kas pajudės, jei ką nors pakeisiu | [CONTEXT.md](CONTEXT.md), 3 lentelė |
| atsakyti į „kodėl taip?“ | [docs/kaip-veikia.md](docs/kaip-veikia.md) |
| suprasti žodį arba rasti jo vardą kode | [_meta/glossary.md](_meta/glossary.md) |
| pakeisti balą arba pridėti kriterijų | `src/timbre/domain/scoring.py` |
| pakeisti, kas yra dublikatas, kiek dainų lieka iš vieno atlikėjo ir kiek jos skiriasi | `src/timbre/domain/selection.py` |
| pridėti arba pakeisti filtrą | `src/timbre/adapters/in_memory.py`, lentelė `FILTERS` |
| pakeisti tekstą, kurį mato naudotojas | `src/timbre/domain/messages.py`, komandų tekstai – `src/timbre/cli.py` |
| pakeisti dainas arba jų formą | [data/CONTEXT.md](data/CONTEXT.md) |
| daryti kitą III etapo žingsnį | [docs/3-etapo-planas.md](docs/3-etapo-planas.md) |

## Prieš keisdamas ir prieš commit'ą

Prieš keisdamas perskaityk [taisykles](_meta/conventions.md): jos trumpos ir pasako, kas nejudinama. Prieš commit'ą paleisk visas
patikras viena komanda:

```powershell
python _tools/check.py
```

## Ko čia nėra

- III etapo kodo. Svetainė atsiras `src/timbre/web/`, serveris – `src/timbre/api/`, garso analizė – `src/timbre/audio/`, duomenų
  bazės saugykla – `src/timbre/adapters/`.
- `CONTEXT.md` kiekviename aplanke. Be šakninio, jį turi tik `data/`, nes tik ten duomenys gaminami ir keičiami. Kodo aplankų
  paskirtis parašyta lentelėje viršuje ir jų `__init__.py` pradžioje.
- Autoriaus užrašų. `reports/` ir `research_notes/` guli tik jo kompiuteryje. Jei juos matai, darbo būsena yra
  `reports/00-busena.md`.
