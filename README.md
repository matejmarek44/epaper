# Moje e-paper obrazovka

GitHub každých 5 minut stáhne data, nakreslí obrázek 800 × 480 a uloží ho do větve `obraz`. Živý obraz si ho odtud bere. Nepotřebuješ žádný token ani heslo.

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
- Premier League v šipkách se ukáže jen v hrací den. Termíny 2027 jsou v `data.py` v seznamu `PREMIER_LEAGUE`, na další rok je přepiš.
- Východ a západ slunce se počítá pro Hrušovany u Brna.
- Když má v příštích 8 hodinách pršet nebo sněžit, ukáže se graf srážek v mm. Jinak je tam hláška podle předpovědi. Hlášky jsou v `obrazovka.py` v `OBLOHA`. Centimetry sněhu jsou jen odhad (1 mm vody = asi 1 cm).
- Zprávy jsou titulky z webu F1sport.cz. Čerstvé přestupy, smlouvy a změny v týmech mají přednost a jsou tučně. Štítek NOVÉ znamená méně než 4 hodiny.
- Plán je každých 5 minut, GitHub ale běhy občas zpozdí nebo vynechá. Čas posledního překreslení je vlevo nahoře („stav“).
- Když některý zdroj vypadne, zůstanou poslední známá data.
- Zápasy Komety se čtou z webu klubu. Kdyby web změnil vzhled, bude potřeba upravit `parse_kometa` v `data.py`.
- Když krok „Uložit obrázek“ skončí chybou 403, zapni v Settings → Actions → General → Workflow permissions volbu **Read and write permissions**.

## Spuštění na počítači

    pip install -r requirements.txt
    python obrazovka.py

Na Windows přidej `pip install tzdata`. Obrázek bude v `out/obrazovka.png`.

Zdroje: MET Norway (počasí, CC BY 4.0), Jolpica F1, sportstimes/f1, formula1.com, motogp.com, hc-kometa.cz, darts-championship.com, F1sport.cz, Wikipedie (CC BY-SA 4.0). Písmo Barlow (OFL).
