# Moje e-paper obrazovka

GitHub každých 5 minut stáhne data, nakreslí obrázek 800 × 480 a uloží ho do větve `obraz`. Živý obraz si ho odtud bere. Klíč je potřeba jen pro teplotu doma (viz níže).

## Zprovoznění

1. Na GitHubu založ nový **veřejný** repozitář, třeba `epaper`. Nahraj do něj obsah této složky **včetně skryté složky `.github`**.
2. Otevři záložku **Actions → Obrazovka → Run workflow**.
3. Po zelené fajfce je obrázek na adrese (doplň své jméno a název repozitáře):

       https://raw.githubusercontent.com/JMENO/REPOZITAR/obraz/obrazovka.png

4. Na zivyobraz.eu u svého ePaperu nastav zdroj obsahu **URL**, vlož tu adresu a interval obnovy 5 minut.

## Loga

Ulož obrázky do složky `loga` (PNG, ideálně jednobarevná černá verze s průhledným pozadím). Názvy jsou v `loga/NAZVY.txt`. Velikost a převod na černobílou řeší program. Které logo chybí, to se nevykreslí.

## Dobré vědět

- Všechny časy jsou české. F1 ukazuje nejbližší závod s oficiálním názvem a po něm se sama posune.
- Dokud se hraje MS v šipkách, je levá půlka pro šipky a pravá pro Kometu (do 9 h ráno včerejší výsledky). F1 a MotoGP se samy vrátí po jeho skončení.
- Po šipkách je vlevo Rolex 24 At Daytona s programem v českém čase. Od startu (30. 1. 2027 v 19:40) se mění na průběžné pořadí: tři nejlepší z každé třídy, kdo právě řídí, kola, zastávky a ztráta. Konečné výsledky zůstanou do pondělí 9 h, pak se vrátí F1 a MotoGP. Údaje na další ročník jsou v `data.py` v `DAYTONA`.
- Pořadí Daytony je z veřejné časomíry Al Kamel. Není to oficiálně popsané rozhraní, takže se může změnit. Když neodpovídá, zůstane poslední pořadí s časem.
- Teplota doma je z čidla displeje. Na GitHubu v Settings → Secrets and variables → Actions musí být secret `EXPORT_KEY` s exportním klíčem ze zivyobraz.eu → Hodnoty. Bez něj se teplota jen neukáže.
- MS v hokeji (jen Česko) se ukáže místo Komety, jakmile Kometa dohraje sezonu (10 dní bez dalšího vypsaného zápasu, nejpozději 5. května). Zmizí ráno po finále. Zápasy jsou z hokej.cz, nastavení je v `data.py` v `MS_HOKEJ`.
- Když Kometa hraje, je v černém rámečku živé skóre místo minulého zápasu.
- Od konce závodu F1 nebo MotoGP do úterní půlnoci je místo programu top 3 a posuny v šampionátu.
- Výstrahy ČHMÚ (jen pro ORP Židlochovice, `ORP` v `data.py`) zaberou horní řádek zpráv, když platí nebo začnou do 24 hodin.
- Od 31. 5. 2027 9:00 (po MS v hokeji) hokej zmizí a F1 s MotoGP mají každá půlku. Datum je v `obrazovka.py` ve funkci `halves`.
- Náčrtky okruhů jsou v `okruhy.json` podle názvu závodu. Okruh, který tam není (zatím Adelaide v MotoGP), se nenakreslí.
- Počasí ukazuje 5 hodin dopředu a vedle další 3 dny (nejvyšší/nejnižší teplota a srážky). Když denní předpověď chybí, je tam 8 hodin.
- Po kvalifikaci F1 nebo MotoGP se ukáže začátek roštu (pořadí z kvalifikace, bez trestů). Zhruba týden před závodem je u data i počasí na trati.
- Procenta u zápasů jsou vlastní odhad šance na výhru, ne kurzy sázkovek. Přepočítávají se při každém běhu:
  - Kometa: síla týmů po každém zápase extraligy (vyladěno na třech sezonách), domácí led, před zápasem chybějící stálí hráči ze sestavy, při zápase skóre a zbývající čas.
  - Šipky: žebříček PDC, při zápase stav na sety a legy.
  - Reprezentace: žebříček IIHF, výsledky na turnaji, při zápase skóre a zbývající čas.
  - Na novou sezonu přepiš v `data.py` blok `ELH`. Když živá data vypadnou, použije se odhad podle tabulky.
- Východ a západ slunce se počítá pro Hrušovany u Brna.
- Když má v příštích 8 hodinách pršet nebo sněžit, ukáže se graf srážek v mm. Jinak je tam hláška podle předpovědi. Hlášky jsou v `obrazovka.py` v `OBLOHA`. Centimetry sněhu jsou jen odhad (1 mm vody = asi 1 cm).
- Dole jsou tři zprávy: F1, F2 nebo Moto2 (hlavně Salač) a MotoGP. Střídají se po půl hodině. Velká novinka z F1 nebo MotoGP (podpis, přestup, odchod) je na 2 dny podtržená místo F2/Moto2.
- Zdroje zpráv: F1sport.cz, iDNES, GPF1, Sport.cz, ČT sport a český přehled Zpráv Google omezený na weby z `WEBY` v `data.py`.
- U zápasů Komety a šipek je odpočet: do 24 hodin v hodinách, jinak ve dnech.
- Plán je každých 5 minut, GitHub ale běhy občas zpozdí nebo vynechá. Čas posledního překreslení je vlevo nahoře („stav“).
- Když některý zdroj vypadne, zůstanou poslední známá data.
- Zápasy Komety se čtou z webu klubu. Kdyby web změnil vzhled, bude potřeba upravit `parse_kometa` v `data.py`.
- Když krok „Uložit obrázek“ skončí chybou 403, zapni v Settings → Actions → General → Workflow permissions volbu **Read and write permissions**.

## Spuštění na počítači

    pip install -r requirements.txt
    python obrazovka.py

Na Windows přidej `pip install tzdata`. Obrázek bude v `out/obrazovka.png`.

Zdroje: MET Norway (počasí, CC BY 4.0), Jolpica F1, sportstimes/f1, formula1.com, motogp.com, hc-kometa.cz, hokej.cz, onlajny.com, ČHMÚ (výstrahy), darts-championship.com, Al Kamel Systems (Daytona). Tvary okruhů: © přispěvatelé OpenStreetMap (ODbL) a bacinger/f1-circuits (MIT). Písmo Barlow (OFL).

## Teplota doma s grafy
- `teplota.py` zapisuje každé měření z čidla displeje do větve `teplota`. Repozitář je veřejný, proto je deník zašifrovaný heslem ze secretu `TEPLOTA_HESLO`. Bez hesla se nic nezapisuje.
- Grafy jsou v `docs/index.html` (GitHub Pages, složka `/docs`). Data se rozšifrují až v prohlížeči po zadání hesla. S `#ukazka` na konci adresy se ukážou zkušební data.
- Zapomenuté heslo nejde obnovit. Při změně hesla se starý deník nepřepíše, zápis se zastaví, dokud se větev `teplota` nesmaže.
