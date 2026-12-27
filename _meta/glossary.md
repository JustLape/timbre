# Žodynėlis: žodis, ką jis reiškia ir koks jo vardas kode

| Žodis | Ką reiškia | Vardas kode |
|---|---|---|
| užklausa | daina, pagal kurią ieškoma | `query` |
| kandidatas | viena iš 200 panašiausių dainų, dar galinti patekti į atsakymą | `candidate`, `CandidatePool` |
| dainos skaičiai (požymiai) | skambėjimas skaičiais: vektorius, tempas, tonacija, garsumas, nuotaika | `Features` |
| vektorius | 256 skaičiai, aprašantys skambesį | `Features.vector` |
| modelis | kas iš garso padaro vektorių. Dabar vektoriai sugalvoti, jų modelis – `synthetic-v1` | `feature_set`, `VECTOR_LENGTHS` |
| kosinusas | kiek du vektoriai panašūs: 1 – ta pati kryptis, 0 – visai kita | `cosine` |
| kriterijus | vienas būdas palyginti dvi dainas | `CriterionStrategy` |
| svoris | kiek kriterijus svarbus, nuo 0 iki 1 | `weights`, `DEFAULT_WEIGHTS` |
| balas | dviejų dainų panašumas, nuo 0 iki 1 | `total_score`, atsakyme `final_score` |
| tempas | greitis, dūžiai per minutę | `bpm` |
| tonacija | garsų šeima, iš kurios sudaryta daina. Rašoma DJ būdu (Camelot), pvz. 8A | `key` |
| garsumas | matuojamas vienetais LUFS | `loudness_lufs` |
| nuotaika | skaičiai nuo 0 iki 1, pvz. kiek daina instrumentinė ar tamsi | `moods` |
| dublikatas | ta pati daina kitu vardu arba kita jos versija | `remove_duplicates` |
| atlikėjo limitas | kiek vieno atlikėjo dainų gali likti | `apply_artist_limit`, `artist_limit` |
| įvairovė | taisyklė, kad dainos nebūtų panašios viena į kitą. Kitur vadinama MMR | `select_diverse` |
| dalinis rezultatas | dainų rasta mažiau, negu prašyta | `is_partial` |
| klientas | kas įkelia savo dainas ir ieško, pvz. `t-77`. `docs/2` jį vadina paskyra, o III etape tai bus organizacija, kurioje dirba keli žmonės | `tenant_id` |
| bendras katalogas | dainos, kurias mato visi, `bendras` | `SHARED_CATALOG` |
| dainos tapatybė | kieno daina ir koks jos id. Vien id nepakanka: du savininkai gali turėti tokį patį | `Track.identity` |
| katalogas | visos dainos ir jų skaičiai | `data/catalog.json` |
| saugykla | kodas, iš kurio paieška gauna katalogo dainas: iš atminties, iš failo, III etape – iš duomenų bazės | `CatalogRepository` |
| I, II, III etapas | tas pats, ką dėstytojas vadina I, II, III užduotimi | git žymos `etapas-2` (pateikta versija) ir `pries-3-etapa` (kodas prieš III etapą), testų žyma `stage2` |

## Seni vardai

Pateiktuose dokumentuose ir ankstesniuose commit'uose liko vardai, kurių kode nebėra.

| Senas vardas | Dabartinis vardas |
|---|---|
| testas `test_dokumento_pavyzdys_atkuria_visus_sesis_balus` (jį mini `docs/2`, 7 skyrius) | `test_document_example_gives_all_six_scores` |
| `ErrorCode.DAINA_NERASTA` | `ErrorCode.TRACK_NOT_FOUND` |
| `ErrorCode.NULINIAI_SVORIAI` | `ErrorCode.ZERO_WEIGHTS` |
| `ErrorCode.NETINKAMAS_SVORIS` | `ErrorCode.INVALID_WEIGHT` |
| `ErrorCode.NETINKAMAS_FILTRAS` | `ErrorCode.INVALID_FILTER` |
| `SearchResult.dalinis_rezultatas` | `SearchResult.is_partial` |
| `SearchResult.labiausiai_ribojes_filtras` | `SearchResult.most_restricting_filter` |
| nuotaikų raktai `instrumentinė`, `tamsi` | `instrumental`, `dark` |

Ekrane ir `--json` išvestyje niekas nepasikeitė: naudotojas tebemato `DAINA_NERASTA` ir `dalinis_rezultatas`.
