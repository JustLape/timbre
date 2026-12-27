# III etapo planas: svetainė kelioms organizacijoms

Dabar Timbre yra komandinės eilutės programa. Po III etapo ta pati paieška veiks svetainėje: žmogus prisijungia, ieško ir mato tik savo
organizacijos ir bendras dainas. **Organizacija** – tai dabartinis klientas (`tenant_id`), tik prie jos jungiasi keli žmonės. Paieškos
taisyklės lieka tos pačios: keičiasi tai, iš kur ateina dainos ir kur rodomas atsakymas.

**Kaip naudotis.** Daryk pirmą žingsnį, kurio būsena nėra „baigta“. Vienas žingsnis – viena sesija. Skaityk šią dalį,
[„Galioja visiems žingsniams“](#galioja-visiems-žingsniams) ir savo žingsnį. Kitų žingsnių skaityti nereikia.

| Nr. | Žingsnis | Kas atsiranda | Būsena |
|---|---|---|---|
| 1 | [Karkasas konteineriuose](#1-žingsnis-karkasas-konteineriuose) | svetainė, kurią paleidžia viena komanda; ieško tarp tų pačių 679 dainų | nepradėta |
| 2 | [Spartos žvalgyba](#2-žingsnis-spartos-žvalgyba) | 100 000 dainų ir pirmas išmatuotas atsakymo laikas | nepradėta |
| 3 | [Prisijungimas, atskyrimas, rolės](#3-žingsnis-prisijungimas-atskyrimas-rolės) | kiekvienas mato tik savo organizacijos dainas, net jei kode yra klaida | nepradėta |
| 4 | [Organizacijos nustatymai](#4-žingsnis-organizacijos-nustatymai) | kiekviena organizacija ieško pagal savo taisykles | nepradėta |
| 5 | [Spartos įrodymas](#5-žingsnis-spartos-įrodymas) | lentelė „prieš ir po“ | nepradėta |
| 6 | [Architektūros dokumentas](#6-žingsnis-architektūros-dokumentas) | galutinė schema su nuorodomis į kodą | nepradėta |
| 7 | [Tikros dainos](#7-žingsnis-tikros-dainos) | apie 1 000 tikrų dainų ir savo failo įkėlimas | nepradėta |
| 8 | [Kokybės įrodymas](#8-žingsnis-kokybės-įrodymas) | kuris garso modelis geriausias ir kada juo negalima tikėti | nepradėta |
| 9 | [Naujas kriterijus](#9-žingsnis-naujas-kriterijus) | ritmo palyginimas: viena klasė ir viena eilutė | nepradėta |
| 10 | [Švarus paleidimas](#10-žingsnis-švarus-paleidimas) | visas kelias nuo tuščio aplanko iki rezultato | nepradėta |

**Kai žingsnis baigtas:**

1. praeina jo `Check` ir `python _tools/check.py`;
2. jei atsirado nauja komanda ar aplankas, jie įrašyti į `README.md` ir `AGENTS.md`, o nauja sistemos dalis – į `docs/3-architektura.md`;
3. lentelėje vietoj „nepradėta“ parašyta „baigta“ ir commit'o numeris;
4. jei kitas žingsnis čia aprašytas viena pastraipa, jis išplėstas tokia pat forma kaip pirmi trys. Tada jau žinai daugiau negu dabar.

## Galioja visiems žingsniams

| Sprendimas | Kodėl |
|---|---|
| `domain/` nekeičiamas, nebent pridedama taisyklė ar kriterijus. Duomenų bazė yra trečia saugykla šalia atminties ir failo | paieška [nežino, iš kur dainos](kaip-veikia.md#paieška-nežino-iš-kur-dainos), tad keisti nėra ko. Pasitikrinti: `git diff pries-3-etapa -- src/timbre/domain` (žyma – kodas prieš III etapą) |
| Serveris tarp užklausų nieko neatsimena. Kas prisijungęs, kaskart pažiūri duomenų bazėje | užklausą gali aptarnauti bet kuri serverio kopija, o jį perkrovus nereikia jungtis iš naujo |
| Organizacija nustatoma iš prisijungimo, niekada iš to, ką atsiuntė naršyklė | kitaip svetimas dainas pamatytum pakeitęs vieną žodį adrese |
| Naujos bibliotekos – atskirose `pyproject.toml` grupėse: `api` ir `audio`. Komandinė eilutė ir paprastas `python -m pytest` veikia be jų ir be duomenų bazės | II etapo programa turi pasileisti taip pat paprastai kaip dabar |
| Versijos renkamos pradedant žingsnį, iš oficialių puslapių | per kelis mėnesius jos pasikeičia |
| Slaptažodžiai ir raktai būna tik `.env` faile, kurio git nemato. `.env.example` turi išgalvotas reikšmes | kas kartą pateko į git, lieka istorijoje |

**Kas jau paruošta kode:**

- testai, kuriuos turi praeiti kiekviena dainų saugykla: `tests/test_repository_contract.py`;
- paieška pagal dainą, kurios kataloge nėra: `app/search_service.py:search_similar`;
- garso modelių lentelė: `domain/constants.py:VECTOR_LENGTHS`;
- vieta naujiems dainos skaičiams: laukas `extra`, `domain/models.py:Features`.

**Ko nekuriame:** mokėjimų, registracijos, kvotų, API raktų, debesies, atskiros eilės tarnybos (užteks lentelės duomenų bazėje), naktinio
naujų dainų rinkimo. Užduočiai to nereikia, o kiekvieną dalį tektų paaiškinti ir prižiūrėti.

---

## 1 žingsnis. Karkasas konteineriuose

Viena komanda paleidžia duomenų bazę ir svetainę. Joje galima pasirinkti dainą, nustatyti filtrus ir pamatyti tą patį sąrašą, kurį dabar
duoda komandinė eilutė. Prisijungimo dar nėra: visi ieško kaip lankytojai (`bendras`). **Konteineris** – tai programa kartu su viskuo, ko
jai reikia, todėl kiekviename kompiuteryje ji pasileidžia vienodai.

- **Už:** visa sistema veikia nuo pat pradžių, o kiti žingsniai prie jos tik prideda.
- **Prieš:** iš karto keli nauji įrankiai, o paieška nuo to nepagerėja.

### Inputs

- Working (this run): `src/timbre/ports/repository.py` – ką turi mokėti kiekviena saugykla
- Working (this run): `src/timbre/adapters/in_memory.py` – tos pačios taisyklės, kurias dabar vykdys SQL
- Working (this run): `tests/test_repository_contract.py` – testai, kuriuos nauja saugykla turi praeiti
- Reference (every run): `_meta/conventions.md`

Do NOT load: `data/catalog.json` (186 tūkst. eilučių, formą rodo [data/CONTEXT.md](../data/CONTEXT.md)) ir abiejų pateiktų dokumentų.

### Process

1. Paleisk `docker info`. Jei neatsako, paprašyk autoriaus įjungti Docker Desktop.
2. Parašyk `compose.yaml` su trimis konteineriais: `db` (PostgreSQL su plėtiniu `pgvector`, kuris moka lyginti vektorius), `setup` (sukuria
   lenteles, sukelia dainas ir išsijungia; paleistas antrą kartą nieko nesugadina) ir `web` (serveris). Prievadas, slaptažodis ir modelio
   vardas ateina iš aplinkos kintamųjų. Faile `.dockerignore` surašyk, kas į konteinerį nepatenka: `.env`, `.venv/`, `reports/`,
   `research_notes/`.
3. Dainos ir vektoriai – atskirose lentelėse. Dainos raktas yra (`tenant_id`, `song_id`), vektoriaus – dar ir `feature_set`, nes viena daina
   galės turėti kelių modelių vektorius. `moods` ir `extra` laikyk `jsonb` stulpeliuose.
4. Dainas skaityk su `JsonCatalogRepository`: ji atmeta sugadintas. Jai trūksta tik metodo, kuris grąžintų visas. Įrašymą į bazę laikyk
   vienoje funkcijoje, nes 7 žingsnyje ja bus įkeliamos ir naudotojų dainos.
5. Kartu su daina įrašyk tris paruoštus stulpelius: `fold(title)`, `fold(artist)` ir `main_artist(artist)`. Tai funkcijos iš
   `domain/selection.py`. SQL jų nepakartos, o kitaip suprastas atlikėjas duotų kitą sąrašą.
6. Parašyk saugyklą PostgreSQL bazei. Trys matomumo sritys (`_readable`, `_searchable`, `_owned`) ir čia turi vieną vietą. Ieškok per visas
   dainas, be indekso: ar jo reikia, parodys 2 žingsnis.
7. Įrašyk naują saugyklą į `CATALOGS` faile `tests/test_repository_contract.py`, su žyma `postgres`. Dvi vietos, kur bazė elgiasi kitaip:
   - `pgvector` skaičius suapvalina, todėl vektorius lygink apytiksliai, o vienodai panašias dainas rikiuok pagal suapvalintą panašumą.
     Naudok tipą `vector`: bandyme jis nepakeitė nė vieno iš 680 sąrašų, o taupesnis `halfvec` pakeitė 11;
   - tekstą bazė rikiuoja pagal kalbos taisykles, o Python – pagal raidžių kodus. Kad eilė sutaptų, id rikiuok su `COLLATE "C"`.
8. Serveris (FastAPI) kiekvienai užklausai sukuria `SearchService` su šia saugykla ir grąžina tą patį JSON kaip `--json`. Tam iš
   `cli.py:format_json` iškelk žodyno sudarymą į atskirą funkciją.
9. Svetainė – vienas HTML puslapis su JavaScript, be karkasų. Daina pasirenkama pagal pavadinimą, o jei tinka kelios – iš sąrašo, kaip
   komandinėje eilutėje su `--title`. Puslapio tekstai lietuviški ir guli jame pačiame: papildyk tuo `_meta/conventions.md` skyrių „Kalba“.
10. Žymą `postgres` įrašyk į `pyproject.toml`. Paprastas `python -m pytest` tokių testų neleidžia, nes jiems reikia duomenų bazės. O
    `python _tools/check.py` leidžia visus, todėl nuo šio žingsnio jam reikia veikiančių konteinerių ir grupės `api`. Kitaip naujas kodas
    liktų nepatikrintas, ir testų aprėptis nukristų žemiau 95 %.
11. Pradėk `docs/3-architektura.md`: schema ir kur kode yra kiekvienas jos langelis.

### Outputs

- `compose.yaml`, `Dockerfile`, `.dockerignore`, `.env.example` → šakninis aplankas
- `001_songs.sql` → `migrations/`
- `postgres_catalog.py` → `src/timbre/adapters/`
- serveris → `src/timbre/api/`, puslapis → `src/timbre/web/`
- `test_same_answers.py` → `tests/`, su žyma `postgres`
- `3-architektura.md` → `docs/`
- papildyti: `src/timbre/cli.py`, `src/timbre/adapters/json_catalog.py`, `tests/test_repository_contract.py`, `pyproject.toml`,
  `_tools/check.py`, `_meta/conventions.md`, `README.md`, `AGENTS.md`

### Check

Paleisk `docker compose up --build -d`, tada `python -m pytest -m postgres`. Praeina tie patys saugyklos testai ir dar vienas: 30 bendro
katalogo dainų (kas dvidešimtai) svetainė duoda tą patį sąrašą kaip komandinė eilutė, su filtrais ir be jų.

---

## 2 žingsnis. Spartos žvalgyba

I etape pažadėta: 100 000 dainų, 20 žmonių ieško vienu metu, 95 iš 100 atsakymų ateina greičiau nei per 200 ms. Laikas, per kurį telpa 95
atsakymai iš 100, vadinamas **p(95)**. Šis žingsnis parodo, ar tai įmanoma, kol dar lengva ką nors pakeisti.

- **Už:** tai didžiausia rizika. Paskutinę savaitę ją taisyti būtų per vėlu.
- **Prieš:** dainos sugalvotos. Tikri vektoriai gali elgtis kitaip, todėl po 7 žingsnio dalį matavimų reikės pakartoti.

### Inputs

- Working (this run): `compose.yaml` ir `src/timbre/adapters/postgres_catalog.py` – iš 1 žingsnio
- Working (this run): `src/timbre/app/search_service.py` – lėčiausia vieta yra `_compute_pairwise`
- Reference (every run): `_meta/conventions.md`

Do NOT load: `src/timbre/domain/`, išskyrus `constants.py`. Formulės šiame žingsnyje nekeičiamos.

### Process

1. Parašyk skriptą, kuris įrašo 100 000 sugalvotų dainų tiesiai į duomenų bazę. Vektoriuose turi būti 512 skaičių, ne 256: tiek duoda abu
   CLAP variantai, iš kurių rinksimės 8 žingsnyje. Modeliui `synthetic-512` užtenka vienos eilutės lentelėje `VECTOR_LENGTHS`.
2. Parašyk apkrovos bandymą įrankiui `k6` ir įdėk jį į `compose.yaml`: 20 žmonių, 30 % užklausų su siauru filtru, kurį atitinka 1–5 % dainų.
   Du variantai: be pauzių (toks pažadėtas) ir su 1 s pauze (toks panašesnis į žmogų).
3. Atskirai išmatuok tris dalis: paiešką bazėje (pažadėta iki 50 ms), kandidatų porų palyginimą ir visa kita.
4. Palygink du paieškos būdus:
   - **per visas dainas** – paprasta ir randa viską, bet darbo tiek, kiek dainų. Pradėk nuo šito būdo: ankstesniuose bandymuose su 100 000
     dainų jis užtruko 27–60 ms;
   - **su indeksu** (HNSW), iš anksto sudarytu artimų dainų tinklu – greičiau, bet dalies dainų nepastebi. Su siauru filtru rado tik
     52–76 %. Jį dėk tik tada, jei pirmo būdo neužtenka, ir tik paieškai be filtro.
5. Jei prireikė indekso, užrašyk, kiek procentų tikrųjų kaimynų jis randa be filtro ir su filtru, kurį atitinka 1 %, 5 % ir 20 % dainų.
   Pažadėta bent 95 %. Nuo `pgvector` 1.0 indeksas su filtru elgiasi [kitaip](https://github.com/pgvector/pgvector#upgrade-notes), tad
   senuosius skaičius išmatuok iš naujo.
6. Jei 200 ms nepasiekta, užrašyk, kur dingsta laikas, ir nuspręsk, ką keisti. Trys žinomos vietos:
   - `_compute_pairwise` palygina 19 900 porų po vieną, tai apie 94 % vienos paieškos laiko. Viena matricų sandauga su `numpy` būtų dešimtis
     kartų greitesnė. Kol kas tik išmatuok: senas būdas reikalingas 5 žingsnio lentelei „prieš ir po“;
   - `visible_count` ir `survivors_per_filter` verčia peržiūrėti visas dainas, nors jų prireikia tik tada, kai sąrašas nepilnas;
   - `domain/models.py:Features` iš naujo patikrina visų 200 kandidatų skaičius, nors jie patikrinti dar prieš įrašant. Kai vektoriuje 512
     skaičių, tai apie 20 ms.

### Outputs

- `seed_many.py` → `scripts/`
- apkrovos bandymas `search.js` → `tests/load/`
- `zvalgyba.md` → `docs/3-bandymai/`: sąlygos (kompiuteris, maitinimas iš tinklo, branduoliai, atmintis, kiek serverio procesų), skaičiai ir
  sprendimas

### Check

Paleisk `docker compose run --rm k6`. Paskutinėse eilutėse yra `p(95)`, o `docs/3-bandymai/zvalgyba.md` – tas pats skaičius ir atsakymas:
200 ms pasiekiama arba ne, ir kodėl. Nepasiektas tikslas irgi yra atsakymas, jo negražink.

---

## 3 žingsnis. Prisijungimas, atskyrimas, rolės

Žmogus prisijungia vardu ir slaptažodžiu. Serveris žino jo organizaciją ir rolę ir pagal tai leidžia arba atsako „ne“.

- **Už:** be šito tai ne sistema kelioms organizacijoms. Be to, atskyrimą saugos du sluoksniai: kodas ir duomenų bazė.
- **Prieš:** saugos klaidos nematomos. Todėl kiekvienam draudimui reikia testo, kuris bando jį apeiti.

### Inputs

- Working (this run): `src/timbre/api/` ir `src/timbre/adapters/postgres_catalog.py` – iš 1 žingsnio
- Working (this run): `tests/test_tenant_isolation.py` – kas jau dabar žadama
- Reference (every run): `_meta/conventions.md`

Do NOT load: `src/timbre/domain/`. Prisijungimas paieškos neliečia.

### Process

1. Lentelės: `users` (organizacija, rolė, slaptažodžio maiša) ir `sessions` (rakto maiša, naudotojas, kada baigiasi). **Maiša** – tai
   skaičius, iš kurio slaptažodžio atgal negausi. Slaptažodžiams tinka
   [Argon2id](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
2. Prisijungus naršyklė slapuke gauna ilgą atsitiktinį raktą (`HttpOnly`, `SameSite=Lax`). Duomenų bazėje lieka tik jo maiša, todėl net
   nutekėjusi bazė neleistų prisijungti.
3. Kiekvienos užklausos pradžioje serveris pagal slapuką randa naudotoją, organizaciją ir rolę. Savo atmintyje nieko nelaiko.
4. Dainų lentelėms įjunk PostgreSQL **eilučių apsaugą** (RLS). Bazė pati prie kiekvienos užklausos prideda sąlygą: skaityti galima savas ir
   bendras dainas, keisti – tik savas. Lentelėms `users` ir `sessions` jos nedėk: organizacija tik iš jų ir sužinoma.
5. Organizaciją bazei pasakyk kiekvienos transakcijos pradžioje: `set_config('app.tenant', …, true)`. Paskutinis `true` reiškia „tik šiai
   transakcijai“. Be jo kita užklausa per tą patį ryšį paveldėtų svetimą organizaciją.
6. Sukurk du bazės vartotojus. Vienas kuria lenteles, kitu jungiasi programa. Antrasis neturi būti nei lentelių savininkas, nei `SUPERUSER`,
   nei `BYPASSRLS`: jiems apsauga [tyliai negalioja](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
7. Rolės. Tikrina serveris; paslėptas mygtukas nėra apsauga.

   | Veiksmas | Narys | Administratorius |
   |---|---|---|
   | ieškoti | taip | taip |
   | keisti organizacijos nustatymus (4 žingsnis) | 403 | taip |
   | įkelti ir šalinti organizacijos dainas | 403 | taip |

8. Svetimos dainos id atsako 404, taip pat kaip neegzistuojantis. 403 išduotų, kad tokia daina yra.
9. Sukurk keturias pavyzdines paskyras: organizacijose `t-77` ir `t-88` po administratorių ir narį. Slaptažodžiai – iš `.env`.

### Outputs

- `002_accounts.sql` → `migrations/`
- prisijungimas ir rolių patikra → `src/timbre/api/`
- `test_access.py` → `tests/`, su žymomis `access` ir `postgres`

### Check

Paleisk `python -m pytest -m access`. Testai turi parodyti:

- SQL užklausa **be** organizacijos sąlygos, paleista programos vartotoju, grąžina tik savas ir bendras dainas;
- narys, bandantis pašalinti dainą, gauna 403, o svetimos dainos id – 404;
- antra serverio kopija atpažįsta slapuką, kurį išdavė pirmoji.

---

## Kiti žingsniai

Kol kas trumpai: ką tiksliai daryti, paaiškės iš pirmų trijų.

### 4 žingsnis. Organizacijos nustatymai

**Inputs:** 3 žingsnio paskyros ir autoriaus atsakymas į [klausimą pabaigoje](#ką-turi-nuspręsti-autorius). **Process:** administratorius
nustato, kiek dainų gali būti iš vieno atlikėjo ir kokie numatytieji svoriai, o serveris juos paduoda `SearchService`. **Outputs:**
nustatymų lentelė ir puslapis. **Check:** testas – pakeitus A nustatymą, A sąrašas kitoks, B toks pat. **Už:** `SearchService` šiuos
skaičius jau priima. **Prieš:** blogi svoriai duos blogą sąrašą, todėl reikia mygtuko „grąžinti numatytuosius“.

### 5 žingsnis. Spartos įrodymas

**Inputs:** 2 žingsnio bandymas ir jo išvados. **Process:** pakeisti lėčiausias vietas, pirmiausia porų palyginimą: `SearchService` jį
gauna kaip parametrą, serveris paduoda greitą su `numpy`, o komandinė eilutė lieka su dabartiniu. Tada paleisti 5 minučių bandymą pagal I
etapo sąlygas. **Outputs:** `docs/3-bandymai/sparta.md` su lentele „prieš ir po“. **Check:** `k6` rodo `p(95)` mažiau nei 200 ms, o jei ne
– dokumente parašyta, kiek trūksta ir kodėl. **Už:** tai pagrindinis pažadėtas atributas. **Prieš:** `numpy` tampa būtina serveriui (bet
ne komandinei eilutei).

### 6 žingsnis. Architektūros dokumentas

**Inputs:** veikianti sistema ir po truputį pildytas dokumentas. **Process:** užbaigti schemą, aprašyti vienos užklausos kelią, kas
pasikeitė nuo I etapo ir kodėl. **Outputs:** `docs/3-architektura.md`. **Check:** `python _tools/check_docs.py` patvirtina, kad kiekvienas
schemos langelis rodo į esamą failą. **Už:** aprašoma tai, kas veikia, o ne tai, kas planuota. **Prieš:** jei po kiekvieno žingsnio nebuvo
pildoma, daug ką teks prisiminti.

### 7 žingsnis. Tikros dainos

**Inputs:** 1–3 žingsniai. **Process:** parsiųsti apie 1 000 laisvos licencijos dainų, su CLAP suskaičiuoti vektorių iš **visos** dainos,
garsą ištrinti. Administratorius gali įkelti ir savo failą, tam prireiks `add_track`. Dainos lyginamos tik su to paties modelio dainomis;
jei tokių nėra, sąrašas tuščias, o dabartinis pranešimas to nepaaiškina, todėl jį papildyti. **Outputs:** tikras katalogas; prie dainos –
licencija, autorius, nuoroda ir data. **Check:** kiekvieną rastą dainą galima paklausyti per jos nuorodą. **Už:** iki tol visi skaičiai
sugalvoti. **Prieš:** kelios valandos skaičiavimo ir didelės bibliotekos. ND licencija draudžia platinti perdirbinius, todėl tokių dainų
vektorių saugiau viešai nedėti.

### 8 žingsnis. Kokybės įrodymas

**Inputs:** tikras katalogas. **Process:** suskaičiuoti, kiek iš dešimties rastų dainų turi tą pačią žanro ar nuotaikos žymą, ir palyginti
su trimis paprastesniais būdais: atsitiktiniu sąrašu, vien tempu ir tonacija, paprastomis garso savybėmis. Tas pats testas išrenka modelį
(`larger_clap_music`, `music_audioset_epoch_15_esc_90.14` ar `discogs-effnet`) ir patikrina svorius. Tylą, triukšmą ir trumpą ištrauką
atmesti; jei nieko panašaus nėra, taip ir pasakyti. **Outputs:** `docs/3-bandymai/kokybe.md`; modelis nurodomas viena reikšme. **Check:**
viena komanda pakartoja visas lenteles. **Už:** parodo, kada atsakymu galima tikėti. **Prieš:** gali tekti keisti patvirtintus skaičius.
Pirmame bandyme su tikru garsu vien skambesio vektorius rado 59 % tinkamų dainų, o su dabartiniais svoriais – 54 %. Ribos 0,98
(dublikatas) ir 0,85 („labai panašus skambėjimas“) priklauso nuo modelio.

### 9 žingsnis. Naujas kriterijus

**Inputs:** `src/timbre/domain/scoring.py` ir laukas `extra`. **Process:** pridėti ritmo kriterijų atskirame commit'e. **Outputs:** viena
klasė ir viena eilutė lentelėje `DEFAULT_CRITERIA`; kitame commit'e – iš naujo suskaičiuoti dokumentų pavyzdžiai (kur jie, rašo
[CONTEXT.md](../CONTEXT.md), 3 lentelė, eilutė „svorius“). **Check:** kode `git diff` rodo tik pridėtas eilutes, seni testai praeina
nepaliesti. **Už:** įrodo antrą pažadėtą atributą. **Prieš:** ritmą reikia išmatuoti iš garso, todėl tik po 7 žingsnio.

### 10 žingsnis. Švarus paleidimas

**Inputs:** README. **Process:** naujas klonas tuščiame aplanke, viskas daroma pagal README. **Outputs:** pataisytas README. **Check:**
viskas veikia neatidarius nė vieno kito failo. **Už:** randa, kas veikia tik autoriaus kompiuteryje. **Prieš:** nieko naujo nesukuria.

## Kodėl tokia eilė

- **Sparta (2) prieš prisijungimą (3).** Jei 200 ms nepasiekiama, keisis lentelės ir užklausos. Geriau, kol ant jų dar nieko nepastatyta.
- **Tikros dainos (7) tik tada, kai veikia visa kita.** Jos didina vertę, bet sistema užduotį atitinka ir be jų. Be prisijungimo ir
  konteinerių – ne.
- **Rizika, kurią ši eilė palieka:** sparta įrodoma su sugalvotais vektoriais. Jei prireiks indekso, po 7 žingsnio reikės dar kartą
  išmatuoti, kiek dainų jis praleidžia. Kai lyginamos visos dainos, laikas priklauso tik nuo jų skaičiaus ir vektoriaus ilgio, tad tie
  matavimai lieka galioti.

## Ką turi nuspręsti autorius

**Iki 4 žingsnio: ar organizacijos įkeltos dainos gali būti jos pačios atsakymuose?** Dabar
[ne](kaip-veikia.md#trys-klausimai-trys-atsakymai), ten tik bendros. Siūloma „taip“, bet matyti jas turi tik ta organizacija: I etape žadėta
ieškoti ir savo kataloge. Tada nustatymuose atsiras dar vienas pasirinkimas – kur ieškoti.

Jei „taip“, pirma pakeisk `domain/selection.py:pairwise_key`: jis dainų poras atpažįsta vien pagal id. Dabar visi kandidatai yra iš bendro
katalogo ir jų id skirtingi, o tada organizacijos daina galėtų turėti tokį pat id kaip bendra.
