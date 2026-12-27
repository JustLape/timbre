# Kaip veikia Timbre ir kodėl būtent taip

Kas ir kokia eile vyksta, rodo [CONTEXT.md](../CONTEXT.md). Čia atsakoma į klausimą „kodėl?“.

Kiekviena tema eina ta pačia eile: kas daroma, kodėl, pavyzdys su tikrais skaičiais, kodėl ne kitaip, kur kode. Dalis, kurios nereikia,
praleista. Kelias `domain/scoring.py` reiškia `src/timbre/domain/scoring.py`.

Du žodžiai kartosis visur. **Užklausa** yra daina, pagal kurią ieškoma. **Kandidatas** yra daina, kuri dar gali patekti į atsakymą.

| Skyrius | Į ką atsako |
|---|---|
| [1. Kodėl aplankai tokie](#1-kodėl-aplankai-tokie) | kodėl skaičiavimas neatidaro failų |
| [2. Balas](#2-balas) | kaip iš penkių palyginimų gaunamas vienas skaičius |
| [3. Atranka](#3-atranka) | kodėl nepakanka paimti dešimt geriausių |
| [4. Filtrai ir dalinis rezultatas](#4-filtrai-ir-dalinis-rezultatas) | kaip sužinoma, kuris filtras kaltas |
| [5. Kas ką mato](#5-kas-ką-mato) | kodėl svetima daina nenuteka |
| [6. Klaidos ir dviprasmybės](#6-klaidos-ir-dviprasmybės) | ką programa sako, kai negali atsakyti |
| [7. Paaiškinimai](#7-paaiškinimai) | iš kur atsiranda stulpelis „Kodėl“ |
| [8. Katalogas](#8-katalogas) | iš kur dainos ir jų skaičiai |
| [9. Nukrypimai po II etapo](#9-nukrypimai-po-ii-etapo) | kas pasikeitė nuo pateiktų dokumentų |
| [10. Pateiktų dokumentų patikslinimai](#10-pateiktų-dokumentų-patikslinimai) | ką jie sako netiksliai |

## 1. Kodėl aplankai tokie

### Skaičiavimas atskirtas nuo failų

**Kas daroma.** Aplankas `domain/` tik skaičiuoja. Jis neatidaro failų, neina į internetą, nespausdina, nežiūri į laikrodį ir
nenaudoja atsitiktinių skaičių. Dainas gauna per argumentus, o atsakymą grąžina.

**Kodėl.** Testui užtenka sugalvoti kelis skaičius ranka. Nereikia nei garso failų, nei duomenų bazės, nei interneto, todėl testai
trumpi ir nelūžta dėl to, kas vyksta ne pačioje programoje.

**Pavyzdys.** Tempo formulei patikrinti užtenka dviejų dainų, kurių tempas 124 ir 62. Balas turi būti 1,0.

**Kaip įsitikinti.** Šis testas perskaito kodą ir krenta, jei `domain/` naudoja ką nors, kas pasiekia failus, tinklą, laikrodį ar
atsitiktinius skaičius, arba jei kuris nors aplankas naudoja tai, ko žinoti neturi:

```bash
python -m pytest tests/test_architecture.py
```

### Paieška nežino, iš kur dainos

**Kas daroma.** `app/search_service.py` niekada nemini nei failo, nei duomenų bazės. Jam paduodama saugykla, kuri moka keturis
dalykus: rasti dainą pagal id, rasti pagal pavadinimą, duoti kandidatus ir pašalinti dainą. Tas sąrašas surašytas
`ports/repository.py`. Programuotojai tokį padavimą iš išorės vadina priklausomybių injekcija.

**Kodėl.** Testuose paduodama atminties saugykla, paleidus programą – JSON failas, o paieškos kodas tas pats.

**Pavyzdys.** Testuose rašoma `SearchService(InMemoryCatalog(tracks))`, o `cli.py` – `SearchService(JsonCatalogRepository())`.

**Kodėl ne kitaip.** Jei paieška failą atidarytų pati, kiekvienam testui reikėtų failo. Pereinant prie duomenų bazės reikėtų keisti
paiešką. Dabar pakaks naujo failo aplanke `adapters/` ir pakeisti, kurią saugyklą sukuria `cli.py:main`.

**Smulkmena.** Sąsaja aprašyta kaip `typing.Protocol`. Tai reiškia, kad saugyklai nereikia nieko paveldėti: pakanka turėti tuos
pačius metodus.

### Dvi saugyklos, bet viena logika

**Kas daroma.** `adapters/json_catalog.py` moka tik perskaityti ir įrašyti failą. Visas užklausas jis perduoda
`adapters/in_memory.py`.

**Kodėl.** Matomumo taisyklės, filtrai ir rikiavimas parašyti vieną kartą. Jei būtų parašyti du kartus, anksčiau ar vėliau jie
nesutaptų, ir testai tikrintų ne tą kodą, kuris veikia iš tikrųjų.

### Duomenys nekeičiami vietoje

**Kas daroma.** Sukurta daina, filtrai ar rezultatas (`domain/models.py`) nebekeičiami. Kiekvienas žingsnis grąžina naują reikšmę.

**Kodėl.** Vienas žingsnis negali tyliai sugadinti to, ką naudoja kitas.

### Patikros eina pirmos

Paieška pirmiausia patikrina svorius ir filtrus, tik tada ieško dainos. Jei užklausa bloga, nėra prasmės skaityti katalogo.

## 2. Balas

### Iš penkių palyginimų – vienas skaičius

**Kas daroma.** Dvi dainos palyginamos penkiais būdais. Kiekvienas būdas, **kriterijus**, duoda balą nuo 0 iki 1. Balai padauginami
iš **svorių** (kiek kuris kriterijus svarbus), sudedami ir padalijami iš svorių sumos.

| Kriterijus | Ką lygina | Svoris |
|---|---|---|
| vektorius | ar panašiai skamba | 0,70 |
| tempas | ar panašus greitis | 0,10 |
| nuotaika | ar panašus charakteris | 0,10 |
| tonacija | ar dera harmoningai | 0,05 |
| garsumas | ar panašiai garsu | 0,05 |

**Pavyzdys.** „Nightfield“, kai užklausa yra `t-0000`:

```
(0,70 × 0,91 + 0,10 × 0,895 + 0,05 × 0,81 + 0,05 × 0,890 + 0,10 × 0,965) / 1,00 = 0,908
```

**Kodėl dalijama iš svorių sumos.** Kad ir kokius svorius nurodytum, balas lieka tarp 0 ir 1.

**Iš kur svoriai.** Iš I etapo dokumento. Jie parinkti ranka, o ne išmatuoti. Tai III etapo darbas.

**Kur kode.** `domain/scoring.py:score_track`. Šešis dokumento balus tikrina `tests/test_scoring.py`.

### Vektorius

**Kas daroma.** **Vektorius** yra 256 skaičiai, aprašantys dainos skambesį. **Kosinusas** parodo, ar du vektoriai rodo ta pačia
kryptimi: 1 – ta pati kryptis, 0 – visai kita.

**Ribiniai atvejai.**

- Kosinusas gali būti ir neigiamas, o dėl apvalinimo – 1,0000000000000002. Balas tada yra 0 arba 1, nes visi balai turi likti tarp 0
  ir 1.
- Vektorius iš vienų nulių krypties neturi, todėl jo kosinusas yra 0. Tai sąžiningiau negu klaida dėl dalybos iš nulio.
- Dublikatams ir įvairovei imamas tas pats kosinusas, bet neapribotas: ten jis nėra balas.

**Kur kode.** `domain/scoring.py:cosine` ir `VectorCriterion`.

### Tempas

**Kas daroma.** Tempo skirtumas skaičiuojamas trimis būdais ir imamas mažiausias: `|a − b|`, `|2a − b|`, `|a − 2b|`. Balas yra
`exp(−(skirtumas / 6)²)`.

**Kodėl.** Tempą nustatančios programos dažnai suklysta lygiai du kartus, nes muzikoje abu skaičiavimo būdai teisingi.

**Pavyzdys.** 124 ir 62 BPM duoda 1,0. 124 ir 126 – 0,895. 124 ir 138 – 0,004.

### Tonacija

**Kas daroma.** Naudojamas **Camelot ratas**: DJ schema, kurioje greta stovinčios tonacijos kartu dera. Suskaičiuojama, kiek žingsnių
rate skiria dvi tonacijas, ir balas yra `max(0, 1 − žingsniai / 4)`. Jis dar padauginamas iš mažesnio pasitikėjimo, t. y. iš to, kiek
analizės programa tikra dėl nustatytos tonacijos.

**Pavyzdys.** 8A ir 9A skiria 1 žingsnis. 8A ir 8B – irgi 1, nes skiriasi tik raidė. 1A ir 12A – vėl 1, nes ratas apsisuka.
8A ir 3B – 6 žingsniai, balas 0.

**Ribinis atvejis.** Nežinoma tonacija duoda 0: iš to, ko nežinome, panašumo neteigiame.

### Garsumas

**Kas daroma.** Balas yra `exp(−skirtumas / 6)`, o skirtumas matuojamas garsumo vienetais LUFS.

**Lengva supainioti su tempu.** Tempo formulėje skirtumas keliamas kvadratu, garsumo – ne. Kai skirtumas 6, abi duoda 0,368. Kai
skirtumas 2, tempas duoda 0,895, o garsumas 0,717. Tempo formulė mažą skirtumą atleidžia lengviau.

### Nuotaika

**Kas daroma.** Kiekviena nuotaika yra skaičius nuo 0 iki 1, pavyzdžiui, `instrumental: 0.93`. Balas yra 1 minus vidutinis skirtumas.

**Pavyzdys.** Užklausos nuotaikos 0,93 ir 0,71, kandidato 0,88 ir 0,69. Skirtumai 0,05 ir 0,02, vidurkis 0,035, balas 0,965.

**Ribinis atvejis.** Lyginamos tik tos nuotaikos, kurias turi abi dainos. Jei bendrų nėra, balas 0: nėra kuo pamatuoti.

### Svorių taisyklės

- **Svoris yra nuo 0 iki 1.** Kitoks duoda klaidą `NETINKAMAS_SVORIS`.
- **Bent vienas svoris turi būti didesnis už 0.** Kitaip nebūtų pagal ką rikiuoti, o balą tektų dalyti iš nulio. Programa parašo klaidą
  `NULINIAI_SVORIAI`.
- **Svoriai keičia balą, bet ne kandidatus.** 200 kandidatų visada atrenkama tik pagal skambesį. Todėl net su `--weights tempo=1` tokio
  paties tempo daina į sąrašą nepateks, jei ji skamba visai kitaip ir tarp tų 200 jos nėra.
- **Svoriai rašomi vardais:** `--weights vector=0.7,tempo=0.1`. Penki skaičiai iš eilės įkaltų, kad kriterijų visada bus lygiai penki.
- **Nenurodytas kriterijus į balą neįeina**, bet jo balas vis tiek suskaičiuojamas, nes jo gali reikėti paaiškinimui.
- **Svoriai tikrinami du kartus:** paieškos pradžioje, kad be reikalo nebūtų ieškoma, ir prieš pat dalybą, kad niekas negalėtų padalyti
  iš nulio.

**Kur kode.** `domain/scoring.py:validate_weights`, vardus perskaito `cli.py:parse_weights`.

### Kodėl kiekvienas kriterijus yra atskira klasė

**Kas daroma.** Kiekvienas kriterijus turi vardą ir vieną metodą `score`. Bendras balas tik eina per kriterijų sąrašą ir nežino, kiek jų
yra ir ką jie skaičiuoja. Toks sprendimas vadinamas Strategy šablonu.

**Kodėl.** Kriterijų dar teks pridėti, išmesti ir keisti. Pakeitus vieną, kitų liesti nereikia.

**Ko reikia šeštam kriterijui.** Jo klasės ir vienos eilutės lentelėje `DEFAULT_CRITERIA`. Toje pačioje eilutėje įrašomas ir svoris, tad jo
pamiršti neįmanoma:

```python
((TempoCriterion(), 0.10),)
```

Jei kriterijui reikia skaičiaus, kurio daina iki šiol neturėjo (pvz., kiek tolygus būgnų pulsas), jis kataloge rašomas į dainos `extra`:
`"extra": {"rhythm": 0.8}`. Programa jį perskaito nežinodama, ką jis reiškia, o kriterijus pasiima pagal vardą. Ką daryti, kai dainoje
tokio skaičiaus nėra, sprendžia pats kriterijus.

Savo priežasties stulpelyje „Kodėl“ naujas kriterijus neturi. Jis ten pasirodo tik tada, kai kitų priežasčių trūksta: „rhythm 0,93“. Jei
nori tikros priežasties, pvz. „panašus ritmas“, pridėk ją `domain/explain.py` ir `domain/messages.py`.

**Kur kode.** `domain/scoring.py`, lentelė `DEFAULT_CRITERIA`. Iš jos gaunami `DEFAULT_STRATEGIES` ir `DEFAULT_WEIGHTS`.

## 3. Atranka

Balai jau suskaičiuoti ir dainos surikiuotos nuo geriausios. Paimti pirmų dešimties negalima, nes dalis jų kartotųsi. Todėl visada
šia eile taikomos trys taisyklės: **dublikatai, atlikėjo limitas, įvairovė**.

**Kodėl eilė svarbi.** Jei įvairovę rinktum pirma, ji rinktųsi dainas, kurias limitas vis tiek išmestų. Dublikatai prieš limitą eina
todėl, kad taip patvirtinta I etapo dokumente. Retkarčiais dėl to prarandama daina. Tarkim, „Mara Vale“ daina yra antros „Kepler
Grove“ dainos kopija. Pirma iškrinta „Mara Vale“ daina, nes ji kopija, o paskui ir ta „Kepler Grove“ daina, nes iš kiekvieno
atlikėjo lieka tik viena.

### Dublikatai

**Kas daroma.** Iš dviejų vienodų dainų lieka ta, kurios balas didesnis. Dublikatu laikoma daina, jei tinka bent vienas požymis:

- sutampa ir **sutvarkytas pavadinimas**, ir atlikėjas;
- dainų vektorių kosinusas didesnis už 0,98, t. y. tai tas pats įrašas kitu vardu. Taip kandidatai lyginami ir su pačia užklausa, kad ji
  negrįžtų kaip atsakymas.

**Kodėl.** Ta pati daina kataloge gali būti keliais variantais: „Nightfield“, „Nightfield (Remix)“, „Nightfield - Radio Edit“. Visi
skamba panašiai, tad visi patektų į dešimtuką.

**Kodėl vien pavadinimo nepakanka.** Dainą „Home“ turi ir Michael Bublé, ir Edward Sharpe. Tai du skirtingi kūriniai, ir abu gali būti
atsakyme.

**Kaip tvarkomas pavadinimas.** Žingsniai eina būtent šia eile:

| Žingsnis | Pavyzdys |
|---|---|
| 1. Didžiosios raidės virsta mažosiomis | „Nightfield“ → „nightfield“ |
| 2. Išmetami skliaustai su viskuo, kas juose | „nightfield (remix)“ → „nightfield“ |
| 3. Nukerpamas svečias: nuo „feat“, „ft“ ar „featuring“ iki galo | „nightfield feat. mara vale“ → „nightfield“ |
| 4. Išmetami versijų žodžiai: radio edit, remastered, remaster, remix, live | „nightfield - radio edit“ → „nightfield -“ |
| 5. Išmetami ženklai, kurie nėra raidės, skaičiai ar tarpai | „nightfield -“ → „nightfield“ |
| 6. Keli tarpai virsta vienu | |

**Ribiniai atvejai.**

- Svečias nukerpamas visas, ne tik žodis „feat“. Kitaip liktų „nightfield mara vale“, ir dublikatas būtų nepastebėtas.
- „ft“ ne visada reiškia svečią. Po skaičiaus tai pėdos („6 ft Under“), o pradžioje – vardo dalis („Ft. Worth Blues“), todėl ten
  nekerpama. Dėl to lieka nenukirptas ir „Summer 91 ft. Noizu“.
- Skliaustai išmetami visi, tad „Suite (Part 1)“ ir „Suite (Part 2)“ laikomi ta pačia daina. Taip reikalauja I etapo taisyklė.
- „Night Field“ ir „Nightfield“ yra skirtingi pavadinimai: tarpas svarbus.
- „Live“, „Remix“ ir „!!!“ po tvarkymo lieka tušti. Tuščias pavadinimas arba nežinomas atlikėjas nelaikomas sutapimu, nes apie tokias
  dainas nieko nežinome.
- „Ž“ kompiuteryje gali būti vienas ženklas arba „Z“ ir atskiras paukščiukas. Prieš lyginant abu variantai suvienodinami.
- Riba griežta: lygiai 0,98 dar nėra dublikatas. Dokumento pavyzdyje dviejų dainų kosinusas yra 0,95, ir abi turi likti.
- Versijų žodžių sąrašas toks, koks patvirtintame dokumente. Jei į jį įrašytum vien „edit“, sugadintum tikrus pavadinimus, pvz.
  „The Edit“.

**Kur kode.** `domain/selection.py:normalize_title` ir `remove_duplicates`, testai `tests/test_selection.py`.

### Atlikėjo limitas

**Kas daroma.** Iš kiekvieno atlikėjo lieka viena daina, o užklausos atlikėjo – nė vienos. Kiek dainų palikti, keičia
`--artist-limit`.

**Kodėl.** To paties atlikėjo dainos skamba panašiai, tad be ribos visą dešimtuką užimtų vienas albumas. Užklausos atlikėjas
išmetamas visada, nes ieškai ne jo paties. Tai padaroma dar renkant kandidatus: kitaip jo dainos užimtų dalį iš 200 vietų, o jei jų būtų
labai daug, atsakymas liktų tuščias.

**Pavyzdys.** `python -m timbre --song-id t-0000 --tenant bendras`, šešios aukščiausią balą turinčios dainos:

| Balas | Daina | Atlikėjas | Kas jai nutinka |
|---|---|---|---|
| 0,945 | Inner Field | A-1021 | nepatenka: tai užklausos atlikėjas |
| 0,908 | Nightfield | Kepler Grove | **lieka** |
| 0,900 | Nightfield (Remix) | Kepler Grove | nepatenka: „Nightfield“ dublikatas |
| 0,883 | Drift Layer | Kepler Grove | nepatenka: šis atlikėjas jau yra |
| 0,877 | Slow Tide | Mara Vale | **lieka** |
| 0,720 | Copper Dust | Juno Reef | nepatenka: per daug panaši į „Nightfield“, ją aplenkia įvairesnės |

**Ribiniai atvejai.**

- Tas pats atlikėjas yra ir „Kepler Grove“, ir „kepler grove“, ir „Kepler Grove feat. Mara Vale“. Dublikatai lyginami pagal tą pačią
  taisyklę.
- „feat“ vardo gale nėra svečias: „Little Feat“ lieka „Little Feat“.
- Po skaičiaus „ft“ ir čia laikoma pėdomis, todėl „Maroon 5 ft. Mara“ nesutampa su „Maroon 5“. „Maroon 5 feat. Mara“ sutampa.
- Jei atlikėjas nežinomas, limitas netaikomas: dvi tokios dainos gali būti skirtingų žmonių.

**Kur kode.** `domain/selection.py:apply_artist_limit` ir `main_artist`, testai `tests/test_selection.py`.

### Įvairovė

**Kas daroma.** Dainos renkamos po vieną. Pirma imama didžiausio balo daina. Toliau kiekvienai likusiai skaičiuojama pataisyta vertė, ir
imama ta, kurios vertė didžiausia:

```
pataisyta vertė = 0,7 × balas − 0,3 × didžiausias panašumas į jau atrinktas
```

**Kodėl.** Dainos, panašios į užklausą, dažniausiai panašios ir viena į kitą. Be šios taisyklės gautum dešimt beveik vienodų.

**Pavyzdys.** Ta pati paieška, trečia vieta. „Nightfield“ ir „Slow Tide“ jau atrinktos.

| Kandidatas | Balas | Panašumas į atrinktas | Pataisyta vertė |
|---|---|---|---|
| Copper Dust | 0,720 | 0,801 | 0,7 × 0,720 − 0,3 × 0,801 = 0,264 |
| Dusty Ember | 0,593 | 0,452 | 0,7 × 0,593 − 0,3 × 0,452 = **0,280** |

Todėl trečia yra „Dusty Ember“, nors jos balas mažesnis. Taip matyti, kad įvairovė iš tikrųjų veikia.

**Ribiniai atvejai.**

- Pirmai dainai atskiros taisyklės nereikia: kol nieko neatrinkta, atimti nėra ko.
- Jei apie dviejų dainų panašumą nieko nežinoma, už jį nebaudžiama.
- Panašumas gali būti ir neigiamas, kai dainos skamba priešingai. Tada bauda virsta mažu priedu: −0,28 prideda 0,084. Taip išeina iš
  I etapo formulės, todėl ji palikta.
- Jei dvi vertės lygios, pirma eina ta, kurios id mažesnis. Todėl ta pati paieška visada duoda tą patį sąrašą.

**Kur kode.** `domain/selection.py:select_diverse`.

### Kodėl balai sąraše nebūtinai mažėja

Įvairovė gali perkelti mažesnio balo dainą aukščiau. Todėl testai tikrina tik tai, kas tikrai visada galioja: **pirma daina turi
didžiausią balą**, nes ją renkant dar nėra už ką bausti.

### Kodėl dainų tarpusavio panašumai ateina iš išorės

**Kas daroma.** Dublikatams ir įvairovei reikia žinoti, kiek kandidatai panašūs vienas į kitą. Šiuos skaičius suskaičiuoja
`app/search_service.py` ir paduoda `domain/selection.py` kaip argumentą `pairwise`.

**Kodėl.** Yra dvi priežastys.

1. Dokumento pavyzdyje dviejų dainų panašumas yra 0,55, o iš tikrų vektorių toks skaičius neišeina
   ([10 skyrius](#10-pateiktų-dokumentų-patikslinimai)). Kai skaičiai paduodami, pavyzdį galima atkurti tiksliai.
2. Tikroje sistemoje tuos panašumus dažnai jau turi paieškos indeksas. Skaičiuoti jų antrą kartą nereikėtų.

### Ką reiškia eilutė „Pašalinta“

„Pašalinta: dublikatų 1, pagal atlikėjo limitą 83; neįtilpo į prašytą kiekį 107“. Į antrą skaičių įeina ir užklausos atlikėjo dainos.
Trečias – dainos, kurioms prašytame sąraše neužteko vietos. Jokia taisyklė jų neatmetė: įvairovė tik nustatė, kurios eis pirmos.

## 4. Filtrai ir dalinis rezultatas

### Filtrai taikomi ieškant, ne po paieškos

**Kas daroma.** Pirma atmetamos netinkančios dainos, tada iš likusių paimama 200 panašiausių. Tik jos tampa kandidatais.

**Kodėl ne kitaip.** Jei pirma paimtum 200 panašiausių ir tik tada filtruotum, siauras filtras paliktų vos kelias, nors kataloge
tinkančių yra daugiau.

**Kur kode.** `adapters/in_memory.py:fetch_candidates`.

### Kokie filtrai yra

| Filtras | Argumentai | Praeina |
|---|---|---|
| tempas | `--bpm-min`, `--bpm-max` | dainos tarp ribų, ribos įskaitomos |
| instrumentinės | `--instrumental-only` | tik instrumentinės dainos |
| tonacija | `--key 8A` | tik lygiai tokios tonacijos dainos |

**Filtras sako, ko nori, o balas – kas panašu.** Todėl filtrai griežti, ir daina, kurią balas laiko panašia, gali jų nepraeiti:

- „Slow Tide“ tempas 62 BPM. Kai užklausos tempas 124, jos tempo balas yra 1,0, nes greitis skiriasi lygiai du kartus. Bet filtras
  118–130 ją atmeta: I etapo scenarijus žada, kad tada visų rastų dainų tempas bus 118–130.
- 9A ir 8B su 8A dera, bet `--key 8A` jų nepraleidžia. Derančias dainas aukščiau iškelia tonacijos balas, tam filtro nereikia.

Neatpažinta tonacija, pvz. `--key H`, yra klaida.

**Kur kode.** `adapters/in_memory.py`, sąrašas `FILTERS`. Naujas filtras yra viena funkcija ir vienas įrašas jame, dar laukas `FilterSpec`
ir argumentas `cli.py`.

### Iš kur žinoma, kad daina instrumentinė

Atskiro lauko nėra. Daina laikoma instrumentine, kai jos nuotaika `instrumental` yra 0,5 arba daugiau. Taip faktas saugomas vienoje
vietoje, ir du laukai negali prieštarauti vienas kitam.

### Dalinis rezultatas

**Kas daroma.** Jei dainų rasta mažiau, negu prašyta, programa grąžina tiek, kiek turi, ir pasako, kuris filtras apribojo labiausiai.

**Pavyzdys.** `--bpm-min 121 --bpm-max 121.5 --instrumental-only` randa 4 dainas iš 10 ir parašo „labiausiai apribojo filtras: tempas“.

**Kaip randamas kaltas filtras.**

1. Jei užpildytos visos 200 kandidatų vietų, dainų užteko, ir filtras nekaltas: sąrašą sutrumpino dublikatai, atlikėjo limitas arba pati
   200 riba.
2. Kitaip kiekvienam filtrui atskirai suskaičiuojama, kiek dainų jį praeitų, jei kitų filtrų nebūtų. Skaičiuojant pakopomis kaltas
   visada atrodytų paskutinis.
3. Šis skaičius lyginamas su tuo, kiek dainų buvo prieš visus filtrus. Filtras, kuris nieko neatmetė, nekaltinamas.
4. Iš likusių įvardijamas tas filtras, kurį praeina mažiausiai dainų. Jį ir verta atlaisvinti.

JSON išvestyje tą patį pasako raktas `labiausiai_ribojes_filtras`. Jis atsiranda tik tada, kai rezultatas dalinis; jei filtras nekaltas,
reikšmė yra `null`.

**Kodėl skaičius prieš filtrus privalomas.** Ankstesnis variantas jį spėjo iš didžiausio filtrų skaičiaus. Kai abu filtrai atmesdavo tas
pačias dainas, skaičiai sutapdavo, ir programa rašydavo „filtrai nieko neatmetė“, nors buvo atmetę.

**Kur kode.** `app/search_service.py:_most_restricting_filter`, laukas `CandidatePool.visible_count`.

## 5. Kas ką mato

### Trys klausimai, trys atsakymai

**Klientas** yra tas, kas įkelia savo dainas ir ieško, pavyzdžiui, `t-77`. **Bendras katalogas** (`bendras`) priklauso visiems. Matomumas
yra ne vienas klausimas, o trys:

| Klausimas | Atsakymas | Kode |
|---|---|---|
| Pagal kurią dainą galiu ieškoti? | pagal bendro katalogo ir pagal savo įkeltą | `_readable` |
| Kurią dainą galiu gauti atsakyme? | tik bendro katalogo | `_searchable` |
| Kurią dainą galiu pašalinti? | tik savo įkeltą | `_owned` |

**Kodėl.** Įkelta daina gali būti klausimas, bet niekada ne atsakymas. Todėl ji nenuteka kitam klientui net netiesiogiai, per panašių
dainų sąrašą. Atsakyme jos nemato net savininkas.

**Kodėl trys atskiros funkcijos.** Visi kiti metodai kviečia jas, tad nebelieka vietos, kurioje sąlygą būtų galima pamiršti.

**Kur kode.** `adapters/in_memory.py`, testai `tests/test_tenant_isolation.py`.

### Dainą nusako ne vien id

**Kas daroma.** Daina atpažįstama iš poros: kieno ji ir koks jos id. Jei įkėlei dainą su tokiu pačiu id, kokį turi bendro katalogo daina,
ir `--song-id`, ir `--title` ras tik tavąją, o bendroji galės būti atsakyme.

**Kodėl.** Klientas nežino, kokie id kitur jau užimti. Lyginant vien id, būdavo imama ta daina, kuri faile įrašyta pirma, o kita dingdavo
ir iš atsakymo. O jei `--title` rastų paslėptą bendrą dainą, jos id nuvestų į tavąją, ir `--remove` ištrintų ne tą.

**Ribinis atvejis.** Jei tas pats savininkas turi dvi dainas vienodu id, antroji praleidžiama ir parašoma kodėl.

**Kur kode.** `domain/models.py:Track`, savybė `identity`.

### Kliento pamiršti negalima

**Kas daroma.** `tenant_id` yra privalomas kiekviename metode ir neturi numatytosios reikšmės.

**Kodėl.** Jei jį pamirštum, kodas iškart nesuveiktų. Su numatytąja reikšme jis veiktų, tik rodytų ne tas dainas.

**Neprisijungęs žmogus** paduoda patį `bendras`. Savų dainų jis neturi, tad atskiro atvejo kode nereikia. Trinti bendro katalogo dainų
tai jam neleidžia: bendras katalogas tik skaitomas.

### Svetima daina atsako kaip nesanti

**Kas daroma.** Jei `t-77` klausia `t-88` dainos, gauna tą pačią klaidą `DAINA_NERASTA`, kaip ir klausdamas visai nesančios.

**Kodėl.** Kitoks atsakymas išduotų, kad toks id kažkur yra. Dėl tos pačios priežasties programa nerodo svetimų dainų ir pranešime apie
[praleistas dainas](#bloga-daina-praleidžiama-o-ne-sustabdo-programą).

### Kam apskritai reikia šalinimo

`--remove` parodo, kad svetimos dainos negalima ne tik perskaityti, bet ir pakeisti. Matyti ir keisti yra du skirtingi dalykai: bendro
katalogo dainą mato visi, o pašalinti jos negali niekas.

### Ko ši apsauga nedaro

Dainas atskiria programos kodas, ne duomenų bazė. Tai silpnesnė apsauga: jei kas nors aplenktų `adapters/in_memory.py`, duomenų bazė jo
nesustabdytų, nes jos nėra. Duomenų bazės lygio taisyklės numatytos III etapui.

## 6. Klaidos ir dviprasmybės

### Ką grąžina programa

Išėjimo kodas 0 reiškia, kad pavyko, 1 – kad užklausos įvykdyti nepavyko, 2 – kad neteisingi argumentai.

| Kodas ekrane | Kada |
|---|---|
| `DAINA_NERASTA` | tokios dainos nėra arba ji ne tavo; bandai šalinti bendro katalogo dainą |
| `KELIOS_DAINOS` | pavadinimas tinka kelioms dainoms, ir reikia pasirinkti vieną |
| `NETINKAMAS_SVORIS` | svoris už ribų, ne skaičius arba nežinomas kriterijus |
| `NULINIAI_SVORIAI` | visi svoriai lygūs nuliui |
| `NETINKAMAS_FILTRAS` | prašoma nulio dainų, tempo „nuo“ didesnis už „iki“, tempo riba – ne skaičius (`nan`) |
| `KATALOGO_KLAIDA` | nėra katalogo failo arba jis sugadintas |

Taisyklė viena: ko programa negali įvykdyti, to nenutyli.

- `--artist-limit 0` yra klaida. Anksčiau ji tyliai grąžindavo tuščią sąrašą, ir naudotojas nesuprasdavo kodėl.
- `--weights ""` yra klaida, o ne numatytieji svoriai. Du kartus nurodytas svoris – taip pat: nežinia, kurio norėta.
- `--artist` be `--title` ir `--json` su `--remove` nieko nedarytų, todėl atmetami.
- Argumentą reikia parašyti visą. Anksčiau `--r` būdavo suprantamas kaip `--remove`, ir viena raidė galėjo ištrinti dainą.

**Kur kode.** `domain/errors.py`, tekstai `domain/messages.py`.

### Dvi dainos tuo pačiu pavadinimu

**Kas daroma.** Dainą galima nurodyti dviem būdais. Žinantis jos id rašo `--song-id`, žinantis tik pavadinimą – `--title`, o patikslina
su `--artist`. Jei pavadinimas tinka kelioms dainoms, programa jas išvardija ir paprašo pasirinkti.

**Kodėl nepaimama pirma.** Tikruose kataloguose tas pats pavadinimas kartojasi dažnai. Pavyzdžiui, „Billie Jean“ su Michael Jackson
MusicBrainz duomenų bazėje atitinka 152 įrašus, ir tikrasis yra tik penktas. Paėmus pirmą būtų ieškoma panašių į kitą kūrinį, o
naudotojas to nesužinotų.

**Kur kode.** `app/search_service.py:find_songs`, pasirinkimą rodo `cli.py`.

### Lietuviškos raidės Windows konsolėje

Windows konsolė dažnai naudoja seną raidžių rinkinį, kuriame nėra „ė“. Be papildomo žingsnio programa nulūžtų būtent rodydama
lietuvišką tekstą. Todėl `cli.py` prieš viską įjungia UTF-8.

## 7. Paaiškinimai

**Kas daroma.** Kiekviena rasta daina turi bent du paaiškinimus. Pirma pasakoma tai, kas labiausiai sutampa. Svoriai čia nesvarbūs:
paaiškinimas sako, kuo dainos panašios, o ne kas lėmė vietą sąraše.

| Paaiškinimas | Kada rašomas |
|---|---|
| „124 ir 126 BPM“ | tempo balas bent 0,8 |
| „124 ir 62 BPM - tas pats tempas dvigubai“ | tas pats, kai sutapo dvigubas tempas |
| „abi instrumentinės“ | abiejų dainų nuotaika `instrumental` bent 0,5 |
| „panaši nuotaika“ | nuotaikos balas bent 0,9, bet dainos nėra abi instrumentinės |
| „tonacijos dera“ | tonacijos balas bent 0,6 |
| „panašus garsumas“ | garsumo balas bent 0,85 |
| „labai panašus skambėjimas“ | vektoriaus balas bent 0,85 |
| „bendras balas 0,54“, „garsumo artumas 0,78“ | kai kitų paaiškinimų nesusirenka du |

**Iš kur ribos.** Jos parinktos ranka, kaip ir svoriai: nuo tokio balo panašumą jau verta paminėti.

**Kodėl bent du.** Tai pažadėta I etapo dokumente. Pažadas galioja net tada, kai dainos beveik nepanašios: tada pridedamos bendros
frazės su balais.

**Kur kode.** `domain/explain.py`, tekstai `domain/messages.py`.

## 8. Katalogas

### Kodėl JSON failas, o ne duomenų bazė

**Kas daroma.** Visos dainos guli viename tekstiniame faile `data/catalog.json`. Programa jį perskaito vieną kartą ir toliau dirba su
atmintimi.

**Kodėl.** Failą gali atsidaryti ir pamatyti savo akimis. Duomenų bazė numatyta III etapui ir atsiras kaip dar viena saugykla.

**Kaip šalinama daina.** Failas perskaitomas iš naujo, nes jį galėjo pakeisti kita programa. Iš jo išimama tik ta daina. Visa kita
lieka kaip buvę: ir laukai, kurių programa nepažįsta, ir kitų klientų dainos, kurių ji nesugebėjo perskaityti.

**Kaip rašoma.** Pirma parašomas laikinas failas, tada jis vienu veiksmu pakeičia seną. Jei programa nutrūktų rašydama, senas failas
liktų sveikas.

**Kur kode.** `adapters/json_catalog.py:remove_track`, testai `tests/test_json_catalog.py`.

### Bloga daina praleidžiama, o ne sustabdo programą

**Kas daroma.** Skaitant dainą tikrinama, ar yra visi privalomi laukai ir ar tinka jos skaičiai. Netinkama daina į paiešką nepatenka, o
programa parašo jos id ir priežastį. Jei tokių daugiau nei dešimt, parodo pirmas dešimt ir kiek dar liko.

| Skaičius | Kada tinka |
|---|---|
| vektorius | jame tiek tikrų skaičių, kiek priklauso jo modeliui (dabar 256), o jų kvadratų suma lygi 1 (toks vektorius vadinamas normalizuotu) |
| tempas | daugiau už 0 ir ne daugiau kaip 1000 |
| nuotaikos ir pasitikėjimas tonacija | nuo 0 iki 1 |
| garsumas ir papildomi skaičiai `extra` | bet koks tikras skaičius |

**Kodėl.** Vienas blogas skaičius sugadina visą sąrašą: daina, kurios tempas „ne skaičius“ (`NaN`), atsidurdavo pirma, nes jos balo su
kitais palyginti neįmanoma. O dėl vienos blogos dainos neturi dingti visos kitos.

**Kas apie ją sužino.** Tik tas, kas ją matytų, jei ji būtų sveika: apie bendro katalogo dainą – visi, apie įkeltą – tik jos savininkas.
Jei faile neparašyta, kieno daina, rodomas tik tokių dainų kiekis. Jų id galėtų išduoti svetimą dainą.

**Kai netinka visas failas** (tai ne JSON, ne UTF-8 arba nėra dainų sąrašo `tracks`), praleisti nėra ko. Programa sustoja ir parašo
`KATALOGO_KLAIDA`.

**Kur kode.** `domain/models.py:Features`, `adapters/json_catalog.py:skipped_for`.

### Skirtingų modelių vektoriai nelyginami

**Kas daroma.** Vektorių iš garso padaro **modelis**. Kuris, parašyta lauke `feature_set`: viso katalogo arba, jei modeliai skiriasi,
atskiros dainos. Ieškoma tik tarp to paties modelio dainų.

**Kodėl.** Kito modelio skaičiai reiškia ką kita, tad jų kosinusas nieko nesakytų. Ir jų kiekis kitoks: vieno modelio vektoriuje gali
būti 512 skaičių, kito – 1280.

**Dabar** modelis vienas, `synthetic-v1`: jo vektoriai sugalvoti. Naujam modeliui reikia vienos eilutės lentelėje `VECTOR_SIZES`.
Nežinomo modelio daina praleidžiama ir parašoma kodėl.

**Kur kode.** `domain/constants.py`, lentelė `VECTOR_SIZES`; ieškant dainas atskiria `adapters/in_memory.py:fetch_candidates`.

### Kaip sugalvoti vektoriai

**Kas daroma.** Dainos ir jų skaičiai (tempas, tonacija, vektorius) sugalvoti, ne išmatuoti iš garso. Juos kuria
`scripts/seed_catalog.py`. Atsitiktiniai skaičiai visada prasideda nuo tos pačios pradžios (`SEED`), todėl kiekvienas paleidimas sukuria
tą patį failą.

**Kaip gaunamas norimas panašumas.** Užklausa `t-0000` rodo tiksliai pirmos ašies kryptimi. Kitos dainos vektorius sudedamas iš dviejų
dalių: tiek, kiek reikia panašumui, ta pačia kryptimi, o likusi dalis – statmena kryptimi.

**Kodėl kiekvienai dainai sava statmena kryptis.** Pirmas variantas visoms davė tą pačią. Tada dainos tapo beveik vienodos (kosinusas
apie 0,99), dublikatų taisyklė išmetė visas, ir paieška grąžino tuščią sąrašą.

**Kodėl dvi vektorių funkcijos.** Šešioms dokumento dainoms duodama po atskirą ašį, kad jų skaičiai būtų tikslūs. Kitoms ašių neužtektų:
jų yra tik 255, o dainų šimtai. Joms parenkama atsitiktinė kryptis. Dvi tokios kryptys beveik visada statmenos, tad dublikatų iš jų
neatsiranda.

### Kodėl „Copper Dust“ nepatenka į dešimtuką

**Kas daroma.** Sugalvotų dainų panašumas į užklausą neviršija 0,55. Todėl šešių dokumento dainų balai kataloge lieka didžiausi.

**Ko tai negarantuoja.** Dokumento eilė „Nightfield“, „Copper Dust“, „Slow Tide“ dideliame kataloge nepasikartoja. „Copper Dust“ balas
0,720, bet ji 0,801 panaši į „Nightfield“, tad už tai baudžiama. Kitos dainos turi mažesnį balą ir dar mažesnę baudą, todėl ją
aplenkia ([pavyzdys aukščiau](#įvairovė)). Mažame kataloge tokių dainų nebuvo.

### Kodėl pavadinimai nesikartoja

Generatorius sudeda pavadinimą iš dviejų žodžių ir tikrina, ar tokio dar nebuvo. Kitaip dalis dainų atsitiktinai sutaptų, o dublikatų
taisyklė jas išmestų. Vienintelis tyčia sukurtas dublikatas yra „Nightfield (Remix)“.

## 9. Nukrypimai po II etapo

Dokumentai [docs/1](1-etapas-projektavimo-dokumentas.md) ir [docs/2](2-uzduotis-prototipas.md) yra pateikti ir nebekeičiami. Kas po jų
pasikeitė kode, rašoma tik čia.

### Ką randa paieška

| Kas pasikeitė | Kodėl | Kaip įsitikinti |
|---|---|---|
| Dublikatas – tai tas pats pavadinimas **ir** atlikėjas. I etapo 5 taisyklė mini tik pavadinimą | „Home“ ištrindavo kito atlikėjo „Home“, o „Live Forever“ – „Forever“ | `test_same_title_by_another_artist_is_not_a_duplicate` faile `tests/test_selection.py` |
| Atlikėjas su svečiu yra tas pats atlikėjas, o „6 ft Under“ nebenukerpama | limitas praleisdavo „Adele“ ir „Adele feat. Mara“ kaip du atlikėjus | `tests/test_selection.py` |
| Pati užklausa kitu vardu nebegrįžta | kandidatai buvo lyginami tik tarpusavyje | `test_copy_of_the_query_under_another_name_is_a_duplicate` faile `tests/test_search_service.py` |
| Užklausos atlikėjo dainos nebeužima kandidatų vietų | jos vis tiek išmetamos vėliau, o kitų atlikėjų dainoms vietos neužtekdavo | „pagal atlikėjo limitą 83“ vietoj 82; `test_songs_by_the_query_artist_do_not_take_the_places_of_others` faile `tests/test_search_service.py` |
| Yra tonacijos filtras `--key` | I etapas jį žadėjo funkcijų lentelėje ir antrame scenarijuje, bet jo nebuvo | `python -m timbre --song-id t-0000 --tenant bendras --key 8A` |
| Ieškoti galima ir pagal dainą, kurios kataloge dar nėra: `search_similar` | `search` priima tik id, o ką tik įkelta daina jo neturi. To reikės III etapo svetainei | `test_query_does_not_have_to_be_in_the_catalog` faile `tests/test_search_service.py` |
| Filtras kaltinamas tik tada, kai jį atlaisvinus dainų būtų daugiau. Tą patį pasako ir `--json` | `--limit 150 --bpm-min 60.5` kaltino tempą, nors be jo rezultatas toks pat; JSON apie filtrą tylėjo | `--limit 150 --bpm-min 60.5` rašo „ne dėl filtrų“; `--bpm-min 900 --json` turi raktą `labiausiai_ribojes_filtras` |
| Tempas pirma apvalinamas, tik tada rašomas: 123,96 yra „124“ | būdavo „124,0“, nors kitur rašoma „124“ | `test_tempo_has_at_most_one_decimal_and_no_useless_zero` faile `tests/test_explain.py` |

### Kaip programa kalba su naudotoju

| Kas pasikeitė | Kodėl | Kaip įsitikinti |
|---|---|---|
| Kai pavadinimas tinka kelioms dainoms, žinutė prasideda kodu `KELIOS_DAINOS` | tai buvo vienintelė klaida be kodo | `test_songs_with_the_same_title_are_listed_to_choose_from` faile `tests/test_cli.py` |
| Šalinant bendrą dainą pasakoma, kad bendras katalogas tik skaitomas | programa sakydavo, kad tokios dainos nėra, nors ką tik ją rodė | `--song-id t-0000 --tenant bendras --remove` |
| Argumentas, kuris nieko nedarytų, atmetamas: `--bpm-min nan`, `--weights ""`, tas pats svoris du kartus, `--artist` be `--title`, `--json` su `--remove`, sutrumpintas `--r` | programa juos tyliai priimdavo ir darydavo ne tai, ko prašyta | paleisk `python -m timbre --song-id t-0000 --tenant bendras --bpm-min nan` |
| Apie praleistą dainą pranešama su priežastimi ir tik tam, kas ją matytų | `t-77` matydavo ir `t-88` dainų id, o priežasties nematė niekas | `test_skipped_songs_are_listed_with_reasons` faile `tests/test_cli.py` |

### Dainų katalogas

| Kas pasikeitė | Kodėl | Kaip įsitikinti |
|---|---|---|
| `--remove` iš failo išima tik nurodytą dainą | visas failas buvo rašomas iš atminties, todėl dingdavo viskas, ko programa neperskaitė: kito kliento sugadinta daina, nepažįstami laukai | pašalinus dainą `git diff --stat data/catalog.json` rodo tik jos eilutes; `tests/test_json_catalog.py` |
| Sugadintas katalogas duoda aiškią klaidą, o sugadinta daina praleidžiama | naudotojas matydavo ilgą Python klaidą, o tuščias pavadinimas tapdavo daina „None“ | `tests/test_json_catalog.py` |
| Daina su neįmanomu skaičiumi praleidžiama: tempas 0, nuotaika 7, nenormalizuotas vektorius | tokia daina gadindavo eilę, o tempas `NaN` ją iškeldavo į pirmą vietą | `tests/test_models.py` |
| Dainą nusako pora: savininkas ir id | kai kliento ir bendros dainos id sutapdavo, viena iš jų dingdavo | `test_own_song_hides_a_shared_one_with_the_same_id` faile `tests/test_repository_contract.py` |
| Kiek skaičių turi vektorius, priklauso nuo modelio, o modelį gali nurodyti kiekviena daina | visiems buvo privalomi 256 skaičiai, tad tikro modelio vektoriai nebūtų įsikėlę | `test_vector_size_depends_on_the_model` faile `tests/test_models.py` |
| Daina gali turėti papildomų skaičių `extra`, jų vardų programa netikrina | naujam kriterijui reikėjo keisti septynis failus, nors žadėta viena klasė ir vienas įrašas | `test_new_criterion_needs_no_change_to_the_rest_of_the_program` faile `tests/test_scoring.py` |
| Nuotaikų raktai kataloge angliški: `instrumental`, `dark` | tai vardai, ne tekstas naudotojui | balai nepasikeitė, šešis dokumento balus tikrina tas pats testas |

### Kodas ir testai

| Kas pasikeitė | Kodėl | Kaip įsitikinti |
|---|---|---|
| Vardai kode angliški: `ErrorCode.TRACK_NOT_FOUND`, `SearchResult.is_partial` | kodą turi suprasti ir nemokantis lietuviškai | ekrane ir JSON matomos reikšmės tos pačios: `DAINA_NERASTA`, `dalinis_rezultatas` |
| Naudotojo tekstai perkelti į `domain/messages.py` | anksčiau buvo išmėtyti po penkis failus | tekstai liko tie patys |
| Kriterijai ir jų numatytieji svoriai yra vienoje lentelėje, reikšmės tos pačios | svoris gulėjo kitame faile; jį pamiršus naujas kriterijus būdavo suskaičiuojamas, bet nieko nekeisdavo | `domain/scoring.py`, lentelė `DEFAULT_CRITERIA` |
| Taisyklės tikrinamos ir su dainomis, kurias sugalvoja biblioteka Hypothesis | I etapas tai žadėjo. Ranka parašytas pavyzdys patikrina tik tai, apie ką autorius pagalvojo | `tests/test_properties.py` |
| Abi saugyklos turi praeiti tuos pačius testus | kai atsiras duomenų bazė, tie patys testai parodys, ar ji elgiasi taip pat | `tests/test_repository_contract.py` |

## 10. Pateiktų dokumentų patikslinimai

Šių vietų pateiktuose dokumentuose taisyti nebegalima, todėl tikslus variantas surašytas čia.

**Nukrypimų nuo I etapo yra daugiau nei penki** (docs/2, 8 skyrius). Jame nepaminėta, kad:

- nėra tonacijos filtro (vėliau pataisyta);
- JSON išvestyje neparašyta, kuris filtras apribojo rezultatą (vėliau pataisyta);
- paaiškinimų būna iki penkių, o I etapas žada 2–4;
- netikrinama, ar vektorius normalizuotas ir ar nuotaikos yra tarp 0 ir 1 (vėliau pataisyta);
- praleistos dainos priežastis įsimenama, bet nerodoma (vėliau pataisyta);
- nėra automatinių taisyklių testų su Hypothesis (vėliau pataisyta).

**Klaidų kodų yra šeši, ne keturi** (docs/2, 1 skyrius). `KATALOGO_KLAIDA` programa rodė jau tada, `KELIOS_DAINOS` atsirado vėliau.

**Naujam kriterijui neužteko klasės ir vieno įrašo** (docs/2, 5 skyrius): dar reikėjo svorio kitame faile, o naujam dainos skaičiui –
vietos (vėliau pataisyta). Ko reikia dabar, parašyta [2 skyriuje](#kodėl-kiekvienas-kriterijus-yra-atskira-klasė).

**Savą ašį turi tik šešios dokumento dainos** (docs/2, 9 skyriaus 3 punktas). Kitoms vektoriaus kryptis parenkama atsitiktinai
([8 skyrius](#kaip-sugalvoti-vektoriai)).

**Dviejų dainų panašumas 0,55 neįmanomas** (docs/1, balų skaičiavimo pavyzdys). „Nightfield“ į užklausą panaši 0,91, „Copper Dust“ –
0,88. Jei abi taip arti užklausos, jos negali būti toli viena nuo kitos: galimas tik panašumas nuo 0,6039 iki 0,9977. Pavyzdys vis tiek
atkuriamas tiksliai, nes panašumai paduodami kaip duomenys.

**„Balai mažėja“ ne visada tiesa** (docs/1, pirmas scenarijus). Tame pačiame dokumente eilė yra 0,908, 0,720, 0,877. Įgyvendinta
įvairovės taisyklė, nes ji turi formulę ir suskaičiuotą pavyzdį. Visada galioja tik tai, kad pirma daina turi didžiausią balą.

**Neaiški tonacija balą mažina, o ne „beveik neturi įtakos“** (docs/1, 2 taisyklė). Kai pasitikėjimas artėja prie nulio, tonacijos balas
irgi artėja prie nulio. Tai atima iki 0,05 bendro balo, o „Nightfield“ ir „Slow Tide“ skiria tik 0,031. Formulė palikta tokia, kokia
patvirtinta.

**Klientų dainų id nesutampa** (docs/2, 6 skyrius sako, kad paskyros turi tuos pačius `song_id`). Taip yra tik testų duomenyse, ir ten to
reikia, kad testas ką nors įrodytų. Kataloge `t-77` dainos prasideda nuo `t-2000`, `t-88` – nuo `t-3000`.

**Tikros dainos nebus imamos iš AcousticBrainz** (docs/2, 11 skyrius). Kūrėjai projektą
[uždarė dėl prastos duomenų kokybės](https://blog.metabrainz.org/2022/02/16/acousticbrainz-making-a-hard-decision-to-end-the-project/),
naujausi duomenys yra 2022 m., o neuroninio tinklo vektorių juose nėra.
