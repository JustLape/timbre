# Taisyklės: kaip čia dirbama ir kas nejudinama

Kiekviena taisyklė turi priežastį ir būdą pasitikrinti. Visas patikras iš karto paleidžia `python _tools/check.py`.

## Nejudinama be autoriaus sutikimo

| Kas | Kodėl | Kaip pasitikrinti |
|---|---|---|
| `docs/1-etapas-projektavimo-dokumentas.md` ir `docs/2-uzduotis-prototipas.md`: nei turinys, nei vieta | pateikti dėstytojui. Kas pasikeitė vėliau, rašoma [čia](../docs/kaip-veikia.md#9-nukrypimai-po-ii-etapo) | `git diff etapas-2 -- docs/1-etapas-projektavimo-dokumentas.md docs/2-uzduotis-prototipas.md` nieko nerodo |
| formulės, numatytieji svoriai, konstantos, atrankos eilė | jie iš patvirtinto I etapo dokumento | `tests/test_approved_values.py` ir `tests/test_scoring.py` |
| tai, ką mato naudotojas: klaidų kodai (`DAINA_NERASTA`), `--json` raktai, argumentai, `bendras` | pateikti dokumentai juos mini | `tests/test_approved_values.py` |
| II etapo testų laukiamos reikšmės | jie rodo, kad pateikta versija tebeveikia | `python -m pytest -m stage2` |

## Kodas

- **`domain/` tik skaičiuoja.** Nei failų, nei tinklo, nei spausdinimo, nei laikrodžio, nei atsitiktinių skaičių. Tada jį galima
  patikrinti keliais ranka parašytais skaičiais. Žodžių `sqlite3`, `argparse`, `json` ir `open` ten nerašyk nei varduose, nei
  paaiškinimuose.
- **Priklausomybės rodo į vidų:** `cli` → `app` → `domain`, o `adapters` įgyvendina tai, ko prašo `ports`. Konkrečią saugyklą
  pasirenka tik `cli.py`. Šią ir ankstesnę taisyklę tikrina `python -m pytest tests/test_architecture.py`.
- **`tenant_id` privalomas visur** ir neturi numatytosios reikšmės. Pamiršus jį programa sustoja, o ne parodo svetimas dainas.
- **Kas ką mato, sprendžia trys funkcijos** `_readable`, `_searchable` ir `_owned` faile `src/timbre/adapters/in_memory.py`. Kiti
  metodai pradeda nuo jų.
- **Paleidimui papildomų bibliotekų nėra.** Kūrimo įrankiai surašyti `pyproject.toml`, grupėje `dev`.

## Kalba

- Vardai, paaiškinimai kode ir testai angliški: juos turi suprasti ir nemokantis lietuviškai.
- `.md` failai ir naudotojo tekstai lietuviški. Naudotojo tekstai guli tik `src/timbre/domain/messages.py` ir `src/timbre/cli.py`.
- Paaiškinimas kode trumpas: ką daro, kodėl, koks ribinis atvejis. Ilgesnis „kodėl“ keliauja į `docs/kaip-veikia.md`.
- Su autoriumi kalbama lietuviškai ir paprastais žodžiais. Jei gražu kertasi su paprasta, laimi paprasta.

## Testai

- Kiekvienas testas turi tris dalis: `# Arrange`, `# Act`, `# Assert`. Vardas sako, kas turi būti tiesa.
- `test_scoring.py` tikrina `scoring.py` ir taip toliau. Kiti failai tikrina ne vieną modulį, o vieną pažadą:
  `test_approved_values.py` – patvirtintos reikšmės nepasikeitė, `test_properties.py` – taisyklės galioja bet kokioms dainoms,
  `test_repository_contract.py` – visos saugyklos elgiasi vienodai, `test_tenant_isolation.py` – svetimų dainų niekas nemato,
  `test_lookup.py` – dainą galima rasti pagal pavadinimą, `test_architecture.py` – aplankai žino tik tai, ką turi žinoti.
- Klaidai pirma rašomas testas, kuris krenta, tik tada pataisymas.
- Laukiamos reikšmės imamos iš dokumento arba suskaičiuojamos ranka, ne nukopijuojamos iš programos išvesties.

## Commit'ai

- Lietuviškai be lietuviškų raidžių, su angliška rūšimi priekyje: `fix: sugadintas katalogas duoda aiskia klaida`. Rūšys: `feat`,
  `fix`, `refactor`, `test`, `docs`, `style`, `data`, `chore`.
- Vienas commit'as – vienas dalykas. Pervadinimai, formatavimas ir klaidos taisymas niekada nebūna kartu.
- Dirbama tiesiai `main` šakoje. Siunčiama tik tada, kai testai žali. `--force` nenaudojama.

## Kur kas rašoma

Vienas faktas turi vienus namus, kitur dedama nuoroda.

| Kas | Namai |
|---|---|
| kur kas guli | [AGENTS.md](../AGENTS.md) |
| kas vyksta ir kas ką pajudina | [CONTEXT.md](../CONTEXT.md) |
| kodėl taip padaryta, kas pasikeitė po II etapo | [docs/kaip-veikia.md](../docs/kaip-veikia.md) |
| ką reiškia žodis ir koks jo vardas kode | [glossary.md](glossary.md) |
| kaip paleisti ir ką parodyti | [README.md](../README.md) |
| kas yra kataloge ir kaip jį keisti | [data/CONTEXT.md](../data/CONTEXT.md) |
| kas daroma III etape ir kiek jau padaryta | [docs/3-etapo-planas.md](../docs/3-etapo-planas.md) |

Failų `.env`, `CLAUDE.local.md` ir aplankų `reports/`, `research_notes/` git nemato: ten raktai ir autoriaus užrašai. Jų turinio į
viešus failus nekelk.
