# data/ – dainų katalogas

Vienas darbas: laikyti `catalog.json`, iš kurio programa ima visas dainas. Dainos ir jų skaičiai sugalvoti, ne išmatuoti iš garso.

## Kas kataloge

| Kieno dainos | Kiek | Id | Kam jos |
|---|---|---|---|
| `bendras` | 607 | `t-0000`–`t-0606` | tik iš čia ateina atsakymai, todėl jis didžiausias |
| `t-77` | 52 | `t-2000`–`t-2051` | kliento įkeltos dainos: pagal jas ieškoma, bet atsakyme jų nebūna |
| `t-88` | 20 | `t-3000`–`t-3019` | kito kliento dainos, atskyrimui parodyti |

- `t-0000` yra užklausa iš I etapo dokumento, `t-0001`–`t-0006` – šeši jo kandidatai su tiksliais dokumento skaičiais. Tarp jų
  „Nightfield (Remix)“, vienintelis tyčia sukurtas dublikatas.
- Kiekvienas sugalvotas atlikėjas turi vieną instrumentinę 118–130 BPM dainą. Todėl pagrindinė demonstracija randa dešimt skirtingų
  atlikėjų.

## Forma

```json
{
 "feature_set": "synthetic-v1",
 "generated_with_seed": 20261113,
 "tracks": [
  {
   "song_id": "t-0001",
   "tenant_id": "bendras",
   "title": "Nightfield",
   "artist": "Kepler Grove",
   "features": {
    "vector": [0.91, 0.414608, 0.0, "… iš viso 256 skaičiai"],
    "bpm": 126.0,
    "key": "8A",
    "key_confidence": 0.88,
    "loudness_lufs": -7.5,
    "moods": {"instrumental": 0.88, "dark": 0.69}
   }
  }
 ]
}
```

`feature_set` pasako, koks modelis sukūrė vektorius. Jei vienos dainos modelis kitas, tas pats laukas rašomas tarp jos `features`.
`key_confidence` – kiek tikra dėl tonacijos, nuo 0 iki 1.

Prie `features` galima pridėti `extra` – papildomus skaičius naujiems kriterijams, pvz. `"extra": {"rhythm": 0.8}`. Vardai bet kokie.

Dainai privalomi visi pavyzdžio laukai, išskyrus `key`, `key_confidence` ir `moods`: jų gali nežinoti. Nežinomas atlikėjas rašomas
tuščiu tekstu: `"artist": ""`. Be privalomo lauko arba su
[netinkamu skaičiumi](../docs/kaip-veikia.md#bloga-daina-praleidžiama-o-ne-sustabdo-programą) daina praleidžiama, ir programa parašo
kodėl. Vieno savininko `song_id` negali kartotis: antroji tokia daina praleidžiama. Kitų laukų programa nepaiso, bet ir neištrina.

## Inputs

- Working (this run): `../scripts/seed_catalog.py` – čia keičiamos dainos
- Reference (every run): `../src/timbre/adapters/json_catalog.py` – taip failas skaitomas ir įrašomas

Do NOT load: `catalog.json`. Jame 186 tūkst. eilučių, o formą rodo pavyzdys aukščiau.

## Process

1. Keisk `scripts/seed_catalog.py`, ne patį katalogą: kitas generatoriaus paleidimas rankinį pakeitimą ištrintų.
2. Sąrašo `DOCUMENT_TRACKS` neliesk: jo skaičiai iš patvirtinto dokumento.
3. Jei keiti lauko vardą, pakeisk jį ir `src/timbre/adapters/json_catalog.py`.
4. Paleisk `python scripts/seed_catalog.py`. Tas pats skriptas visada sukuria tą patį failą.

Failą keičia ir pati programa: `--remove` išima vieną kliento dainą, kitų eilučių neliečia. Grąžinti ją gali 4 žingsniu arba
`git checkout data/catalog.json`.

## Outputs

- `catalog.json` → šis aplankas

## Check

Paleisk `python -m timbre --song-id t-0000 --tenant bendras`. Pirmos trys dainos ir jų balai turi sutapti su pavyzdžiu
[README](../README.md) pradžioje.
