"""Vykreslí černobílou obrazovku 800 x 480 pro e-paper do out/obrazovka.png."""
import datetime as dt, json, math, os, random, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import data
from data import TZ

W, H = 800, 480
HERE = Path(__file__).parent
DNY = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]
DN = ["po", "út", "st", "čt", "pá", "so", "ne"]
MES = ["ledna", "února", "března", "dubna", "května", "června", "července", "srpna", "září", "října", "listopadu", "prosince"]
GP = {"Australian": "Austrálie", "Chinese": "Čína", "Japanese": "Japonsko", "Bahrain": "Bahrajn",
      "Saudi Arabian": "Saúdská Arábie", "Miami": "Miami", "Canadian": "Kanada", "Monaco": "Monako",
      "Portuguese": "Portugalsko", "British": "Británie", "Austrian": "Rakousko", "Belgian": "Belgie",
      "Hungarian": "Maďarsko", "Dutch": "Nizozemsko", "Italian": "Itálie", "Spanish": "Španělsko",
      "Barcelona-Catalunya": "Barcelona", "Azerbaijan": "Ázerbájdžán", "Turkish": "Turecko",
      "Singapore": "Singapur", "United States": "USA", "Mexican": "Mexiko", "Brazilian": "Brazílie",
      "Las Vegas": "Las Vegas", "Qatar": "Katar", "Abu Dhabi": "Abú Dhabí"}

img = Image.new("1", (W, H), 1)
d = ImageDraw.Draw(img)
d.fontmode = "1"                 # ostré hrany bez šedé
_f = {}


def F(size, w="SemiBold"):
    return _f.setdefault((size, w), ImageFont.truetype(str(HERE / f"fonts/BarlowSemiCondensed-{w}.ttf"), size))


def T(x, y, s, f, fill=0, a="ls"):
    """Text na účaří y. Vrací šířku."""
    d.text((x, y), s, font=f, fill=fill, anchor=a)
    return d.textlength(s, font=f)


def fit(s, f, w):
    if d.textlength(s, font=f) <= w:
        return s
    while s and d.textlength(s + "…", font=f) > w:
        s = s[:-1]
    return s.rstrip(" ,.-") + "…"


# ---------- ikony počasí ----------
def icon(cx, cy, size, code, fg=0):
    S = 8
    n = size * S
    m = Image.new("L", (n, n), 0)
    q = ImageDraw.Draw(m)
    u = n / 32
    lw = max(1.9 * u, 2 * S)
    night, base = code.endswith("_night"), code.split("_")[0]

    def sun(x, y, r, rays=True):
        q.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], outline=255, width=int(lw))
        if rays:
            for k in range(8):
                a = k * math.pi / 4
                q.line([(x + math.cos(a) * (r + 2.6)) * u, (y + math.sin(a) * (r + 2.6)) * u,
                        (x + math.cos(a) * (r + 5.6)) * u, (y + math.sin(a) * (r + 5.6)) * u], fill=255, width=int(lw))

    def moon(x, y, r):
        q.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], fill=255)
        q.ellipse([(x - r * .35) * u, (y - r * 1.25) * u, (x + r * 1.55) * u, (y + r * .65) * u], fill=0)

    def cloud(x, y, k=1.0, solid=False):
        def shape(o, c):
            for bx, by, r in ((-6, 1, 5), (0, -3, 7), (7, 1, 5)):
                rr = r * k - o
                q.ellipse([(x + bx * k - rr) * u, (y + by * k - rr) * u, (x + bx * k + rr) * u, (y + by * k + rr) * u], fill=c)
            q.rectangle([(x - 6 * k) * u, (y - 1 * k) * u, (x + 7 * k) * u, (y + 6 * k - o) * u], fill=c)
        shape(-1.6, 0)
        shape(0, 255)
        if not solid:
            shape(lw / u, 0)

    if base in ("clearsky",):
        moon(16, 16, 11) if night else sun(16, 16, 6.5)
    elif base == "fair":                     # skoro jasno: velké slunce/měsíc a malý mráček
        moon(13, 13, 11) if night else sun(14, 14, 6)
        cloud(22, 24, .62)
    elif base == "partlycloudy":
        moon(11, 11, 9) if night else sun(20, 12, 5)
        cloud(18 if night else 13, 22, .95)
    elif base == "fog":
        for i, (a, b) in enumerate(((6, 26), (3, 23), (8, 29), (5, 24))):
            q.line([a * u, (7 + 6 * i) * u, b * u, (7 + 6 * i) * u], fill=255, width=int(lw * 1.2))
    elif base == "cloudy":
        cloud(16, 17, 1.15)
    else:
        if "showers" in base and not night:
            sun(22, 9, 4)
        cloud(16, 13, 1.0, solid=True)
        for i, x in enumerate((9, 16, 23)):
            y = 24 + (i % 2) * 2
            if "snow" in base or ("sleet" in base and i % 2):
                r = 2.3
                q.ellipse([(x - r) * u, (y + 1 - r) * u, (x + r) * u, (y + 1 + r) * u], fill=255)
            else:
                q.line([(x + 1) * u, (y - 2) * u, (x - 1.5) * u, (y + 4.5) * u], fill=255, width=int(lw * 1.1))
        if "thunder" in base:
            q.polygon([(c[0] * u, c[1] * u) for c in ((17, 13), (11, 23), (15.5, 23), (13, 31), (21, 20), (16.5, 20), (20, 13))], fill=255)
    m = m.resize((size, size), Image.BOX).point(lambda v: 255 if v > 120 else 0).convert("1")
    d.bitmap((int(cx - size / 2), int(cy - size / 2)), m, fill=fg)


def logo(name, x, y, w, h, a="mm"):
    """Vloží loga/<name>.png do rámečku w x h (kotva l/m/r). Vrací False, když soubor chybí."""
    f = next((p for e in ("png", "webp", "jpg", "jpeg") for p in [HERE / "loga" / f"{name}.{e}"] if p.exists()), None)
    if not f:
        return False
    try:
        im = Image.open(f).convert("RGBA")
        alpha = im.getchannel("A")
        if alpha.getextrema()[0] < 128:              # průhledné pozadí
            im, alpha = (z.crop(alpha.getbbox()) for z in (im, alpha))
            grey = im.convert("L")
            ink = ImageOps.invert(grey)
            px = ink.histogram(alpha.point(lambda v: 255 if v > 128 else 0))
            if sum(px[128:]) < .12 * sum(px):        # celé světlé logo: tiskne se jeho tvar
                ink = alpha
            else:
                ink = Image.composite(ink, Image.new("L", im.size, 0), alpha)
        else:
            ink = ImageOps.invert(im.convert("L"))
            ink = ink.crop(ink.point(lambda v: 255 if v > 40 else 0).getbbox())
        k = min(w / ink.width, h / ink.height)
        size = max(1, round(ink.width * k)), max(1, round(ink.height * k))
        ink = ImageOps.autocontrast(ink.resize(size, Image.LANCZOS)).point(lambda v: 255 if v > 118 else 0).convert("1")
        x -= {"l": 0, "m": size[0] // 2, "r": size[0]}[a[0]]
        d.bitmap((round(x), round(y - size[1] / 2)), ink, fill=0)
        return True
    except Exception as e:
        print(f"[logo {name}] {type(e).__name__}", file=sys.stderr)
        return False


def shrink(s, size, w, room):
    while size > 14 and d.textlength(s, font=F(size, w)) > room:
        size -= 1
    return fit(s, F(size, w), room), F(size, w)


def empty(x, y, *lines):
    for i, s in enumerate(lines):
        T(x, y + i * 21, s, F(17, "Medium"))


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def rel(day, today):
    n = (day - today).days
    return "dnes" if n == 0 else "zítra" if n == 1 else f"{DN[day.weekday()]} {day.day}. {day.month}."


def za(day, clock, now):
    """Odpočet: do 24 hodin v hodinách (poslední hodinu v minutách), jinak ve dnech."""
    n = (day - now.date()).days
    if clock:
        h, m = map(int, clock.split(":"))
        left = (dt.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ) - now).total_seconds() / 60
        if left <= 0:
            return "začíná"
        if left < 59.5:
            return f"za {max(1, round(left))} min"
        if left < 24 * 60:
            return f"za {round(left / 60)} h"
    return "dnes" if n <= 0 else "za 1 den" if n == 1 else dny(n)


def hm(t):
    return f"{t.hour}:{t:%M}"


def dny(n):
    return "dnes" if n == 0 else "zítra" if n == 1 else f"za {n} dny" if n < 5 else f"za {n} dní"


# ---------- panely ----------
def p_date(now, home=None):
    d.rectangle([0, 0, 219, 131], fill=0)
    big = F(104, "Bold")
    w = T(14, 88, str(now.day), big, 1)
    x = 14 + w + 12
    T(x, 40, MES[now.month - 1], F(23, "SemiBold"), 1)
    T(x, 66, str(now.year), F(23, "Medium"), 1)
    T(x, 88, f"{now.isocalendar()[1]}. týden", F(17, "Medium"), 1)
    T(14, 120, DNY[now.weekday()], F(28, "Bold"), 1)
    if home is not None:
        T(208, 105, f"doma {home:.1f}°".replace(".", ","), F(19, "Bold"), 1, "rs")
    T(208, 120, f"stav {hm(now)}", F(17, "Medium"), 1, "rs")


def p_weather(w, now, days=None):
    if not w:
        return empty(240, 60, "Počasí teď není k dispozici.")
    hour = now.replace(minute=0, second=0, microsecond=0)
    w = [h for h in w if ts(h["t"]) >= hour]
    if not w:
        return empty(240, 60, "Předpověď je zastaralá.")
    c = w[0]
    icon(268, 44, 64, c["icon"])
    temp = c["temp"]
    if len(w) > 1:                           # mezi celými hodinami se teplota dopočítá
        temp += (w[1]["temp"] - temp) * min(1, max(0, (now - ts(c["t"])).total_seconds() / 3600))
    s = f"{round(temp)}°".replace("-", "−")
    T(308, 64, s, F(62 if d.textlength(s, font=F(62, "Bold")) < 92 else 48, "Bold"))
    day = [h["temp"] for h in w[:24]]
    span = f"24 h: {round(min(day))}° až {round(max(day))}°".replace("-", "−")
    wind = f"vítr {round(c['wind'] * 3.6)} km/h"
    up, down = data.sun(now.date())
    sun = f"východ {hm(up)}, západ {hm(down)}"
    ahead = [x for x in days or [] if x["day"] > f"{now:%Y-%m-%d}"][:3]
    nxt = w[1:6 if ahead else 9]              # 5 hodin a vedle 3 dny, bez denní předpovědi 8 hodin
    wet = any(h["rain"] >= .1 for h in nxt)
    if wet:                                   # nahoře se místo stáhne, dole vznikne graf srážek
        snow = sum(h["rain"] for h in nxt if "snow" in h["icon"])
        rain = sum(h["rain"] for h in nxt) - snow
        total = f"déšť {mm(rain)} mm, sníh {mm(snow)} cm" if min(rain, snow) >= .1 else "".join(([f"naprší {mm(rain)} mm"] if rain >= .1 else []) +
                           ([f"sníh asi {mm(snow)} cm"] if snow >= .1 else []))   # 1 mm vody = zhruba 1 cm sněhu
        T(236, 90, *shrink(f"{span}, {wind}", 16, "Medium", 172))
        T(236, 107, sun, F(16, "Medium"))
        T(236, 125, *shrink(total, 17, "Bold", 172))
    else:
        T(236, 91, span, F(17))
        T(236, 108, wind, F(17, "Medium"))
        T(236, 125, sun, F(16, "Medium"))
    x0, step = 414, 42 if ahead else 48
    for i, x in enumerate(ahead):
        cx, t = 653 + i * 57, dt.date.fromisoformat(x["day"])
        T(cx, 17, f"{DN[t.weekday()]} {t.day}.", F(16, "Bold"), a="ms")
        icon(cx, 37, 32, x["icon"])
        T(cx + 1, 71, *shrink(f"{round(x['max'])}°/{round(x['min'])}°".replace("-", "−"), 18, "Bold", 50), a="ms")
        v = x["rain"]
        T(cx, 88, "sucho" if v < .2 else f"sníh {mm(v)}" if x["snow"] > v / 2 else f"{mm(v)} mm", F(14, "Medium"), a="ms")
    if ahead:
        d.line([622, 8, 622, 90 if not wet else 126], fill=0)
    for i, h in enumerate(nxt):
        x = x0 + i * step + step // 2 - 8
        T(x, 17 if wet else 22, f"{ts(h['t']).hour}:00", F(16, "Medium"), a="ms")
        icon(x, 37 if wet else 44, 32, h["icon"])
        T(x + 2, 76 if wet else 85, f"{round(h['temp'])}°".replace("-", "−"), F(22 if wet else 24, "Bold"), a="ms")
    if wet:
        rain_graph(nxt, x0 - 8, step)
    else:
        for i, line in enumerate(wrap(forecast_talk(w, now), F(16, "Medium"), 376)[:2]):
            T(x0 + 2, 106 + i * 18, line, F(16, "Medium"))


def mm(v):
    return f"{v:.0f}" if v >= 9.95 else f"{v:.1f}".replace(".", ",")


def rain_graph(hs, x0, step):
    """Schodový graf srážek po hodinách: déšť plný, sníh tečkovaný."""
    base, top = 127, 23
    full = max(2, max(h["rain"] for h in hs))
    prev = 0
    for i, h in enumerate(hs):
        x, r = x0 + i * step, h["rain"]
        n = max(2, round(top * r / full)) if r >= .1 else 0
        if n:
            if "snow" in h["icon"]:
                for yy in range(base - n, base):
                    for xx in range(x, x + step):
                        if (xx + yy) % 3 == 0:
                            d.point((xx, yy), fill=0)
                d.line([x, base - n, x + step - 1, base - n], fill=0)
            else:
                d.rectangle([x, base - n, x + step - 1, base], fill=0)
            T(x + step // 2, base - n - 3, mm(r), F(14, "Bold"), a="ms")
        if n != prev:
            d.line([x, base - n, x, base - prev], fill=0)
        prev = n
    d.line([x0 + len(hs) * step, base - prev, x0 + len(hs) * step, base], fill=0)
    d.line([x0, base, x0 + len(hs) * step, base], fill=0)


def wrap(s, f, w):
    out = [""]
    for word in s.replace(" °C", "\u00a0°C").split(" "):   # číslo a °C zůstanou spolu
        if d.textlength((out[-1] + " " + word).strip(), font=f) <= w:
            out[-1] = (out[-1] + " " + word).strip()
        else:
            out.append(word)
    return out


# Hlášky jako z televizní předpovědi. Vybírají se podle skutečných dat, klidně je přepiš.
OBLOHA = {
    ("jasno", True): ["Čeká nás klidná noc s převážně jasnou oblohou.", "Kdo má dalekohled, ať ho vytáhne, noc bude většinou jasná.",
                      "Mraků bude v noci pomálu, hvězdy budou vidět krásně."],
    ("jasno", False): ["Sluníčko se dnes šetřit nebude.", "Přichystejte si sluneční brýle, mraků bude pomálu.",
                       "Obloha se ukáže v tom nejlepším světle."],
    ("polojasno", True): ["Nocí budou putovat mraky, srážky ale nečekáme.", "Měsíc si bude hrát s mraky na schovávanou."],
    ("polojasno", False): ["Slunce si bude s mraky hrát na schovávanou.", "Slunce se bude střídat s mraky, deštník ale nechte doma."],
    ("zataženo", True): ["Noc zůstane pod mrakem, srážky ale nečekáme.", "Hvězdy dnes neuvidíme, obloha zůstane zatažená."],
    ("zataženo", False): ["Slunce si dnes bere volno, zůstane schované za mraky.", "Bude zataženo, pršet by ale nemělo."],
    ("mlha", True): ["Pozor na mlhy, za volantem raději uberte plyn."],
    ("mlha", False): ["Pozor na mlhy, za volantem raději uberte plyn."]}


def forecast_talk(w, now):
    nxt = w[1:6]

    def sky(c):
        b = c.split("_")[0]
        return "jasno" if b in ("clearsky", "fair") else "polojasno" if b == "partlycloudy" else "mlha" if b == "fog" else "zataženo"

    kinds = [sky(h["icon"]) for h in nxt]
    kind = "mlha" if kinds.count("mlha") >= 2 else max(("jasno", "polojasno", "zataženo", "mlha"), key=kinds.count)
    night = sum(not 6 <= ts(h["t"]).hour < 18 for h in nxt[:4]) >= 3
    pool = OBLOHA[kind, night]
    first = pool[(now.toordinal() * 4 + now.hour // 6) % len(pool)]        # mění se po 6 hodinách
    lo, hi = min(h["temp"] for h in nxt), max(h["temp"] for h in nxt)
    gust = round(max(h["wind"] for h in nxt) * 3.6)
    later = next((h for h in w[6:24] if h["rain"] >= .1), None)
    deg = lambda v: f"{round(v)} °C".replace("-", "−")
    if later:
        t = ts(later["t"])
        day = "V noci" if t.hour < 5 else "Zítra" if t.date() > now.date() else "Dnes"
        if any(k in first for k in ("srážky", "pršet", "deštník")):      # ať si věty neodporují
            first = first.split(",")[0] + "."
        second = f"{day} kolem {t.hour}. hodiny může začít {'sněžit' if 'snow' in later['icon'] else 'pršet'}."
    elif gust >= 32:
        second = f"Pořádně ale zafouká, až {gust} km/h."
    elif round(lo) < 0:
        second = f"Teplota klesne až na {deg(lo)}, pozor na námrazu."
    elif hi >= 30:
        second = f"Rtuť vyšplhá až na {deg(hi)}, nezapomeňte pít."
    elif hi - w[0]["temp"] >= 2:
        second = f"Teplota vystoupá na {deg(hi)}."
    elif w[0]["temp"] - lo >= 2:
        second = f"Ochladí se na {deg(lo)}."
    else:
        second = f"Teploty se budou držet kolem {deg((lo + hi) / 2)}."
    return f"{first} {second}"


RELACE = {"fp1": "Trénink 1", "fp2": "Trénink 2", "fp3": "Trénink 3", "qualifying": "Kvalifikace",
          "sprintQualifying": "Kvalif. na sprint", "sprint": "Sprint", "gp": "Závod", "race": "Závod"}


MOTO = {"FP1": "Trénink 1", "FP2": "Trénink 2", "FP3": "Trénink 3", "PR": "Trénink", "SPQ": "Kvalif. na sprint",
        "Q1": "Kvalifikace", "SPR": "Sprint", "RAC": "Závod"}


def weekend(x, w, mark, name, r, names, now, a, b):
    """Víkend F1 nebo MotoGP: oficiální název, termín a časy všech jízd."""
    ses = sorted((ts(t), names[k]) for k, t in r["sessions"].items() if k in names)
    n = (a - now.date()).days
    span = f"{a.day}.–{b.day}. {b.month}." if a.month == b.month else f"{a.day}. {a.month}.–{b.day}. {b.month}."
    top = 150
    if logo(mark, x, 145, 120, 17, "lm"):     # logo a vpravo odpočet, název až pod nimi
        T(x + w, 151, dny(n) if n > 0 else "tento víkend", F(17, "Bold"), a="rs")
        top, n = 171, 0
    for size in range(24 if top == 150 else 18, 13, -1):     # jeden řádek velkým písmem, jinak dva menším
        lines = wrap(name, F(size, "Bold"), w)
        if len(lines) == 1 or len(lines) == 2 and size <= (18 if top == 150 else 16):
            break
    lines, lead = lines[:2], 18 if top == 150 else 16
    for i, line in enumerate(lines):
        T(x, top + (8 if len(lines) == 1 and top == 150 else 0) + i * lead, line, F(size, "Bold"))
    y0 = (180 if len(lines) == 1 else 186) if top == 150 else 187 + lead * (len(lines) - 1)
    T(x, y0, f"{r['round']}. závod, {span}" + (f", {dny(n)}" if n > 0 else ""), F(16 if top == 150 else 15, "Medium"))
    if r.get("air"):                         # počasí na trati v čase závodu
        a = f"{round(r['air']['temp'])}°, {'déšť' if r['air']['rain'] >= .3 else 'sucho'}".replace("-", "−")
        used = d.textlength(f"{r['round']}. závod, {span}", font=F(15, "Medium"))
        if used + 10 + d.textlength(a, font=F(15, "Bold")) <= w:
            T(x + w, y0, a, F(15, "Bold"), a="rs")
    d.line([x, y0 + 6, x + w, y0 + 6], fill=0)
    if r.get("grid"):                        # po kvalifikaci: čas závodu a startovní rošt
        t = next(t for t, k in ses if k == "Závod")
        d.rectangle([x, y0 + 9, x + w, y0 + 28], fill=0)
        T(x + 5, y0 + 25, f"{DN[t.weekday()]} {hm(t)}  Závod", F(17, "Bold"), 1)
        T(x + w - 5, y0 + 25, "rošt", F(15, "Medium"), 1, "rs")
        n = 4 if y0 < 195 else 3
        step = (292 - y0 - 30) / n
        for i, g in enumerate(r["grid"][:n]):
            y, q = round(y0 + 28 + step * (i + 1) - (step - 14) / 2 + 1), g["time"].replace(".", ",")
            T(x + 18, y, f"{i + 1}.", F(17, "Bold"), a="rs")
            T(x + w - 5, y, q, F(15, "Medium"), a="rs")
            T(x + 25, y, *shrink(g["name"], 18, "Bold" if i == 0 else "SemiBold", w - 36 - d.textlength(q, font=F(15, "Medium"))))
        return
    if not ses:
        return empty(x, y0 + 28, "Časy zatím nejsou vypsané.")
    while (292 - y0 - 8) / len(ses) < 13 and any(k.startswith("Trénink") for _, k in ses):
        ses.remove(next(s for s in ses if s[1].startswith("Trénink")))      # málo místa: vynechá se první trénink
    step = min(21, (292 - y0 - 8) / len(ses))
    size = 18 if step >= 18 else 16 if step >= 16 else 14
    nxt = next((i for i, (t, _) in enumerate(ses) if t > now), None)
    for i, (t, k) in enumerate(ses):
        y = round(y0 + 6 + step * (i + 1) - (step - size) / 2 - 1)
        if i == nxt:                          # nejbližší jízda je zvýrazněná
            d.rectangle([x, y - size + (3 if size > 14 else 2), x + w, y + (3 if size > 14 else 2)], fill=0)
        c = 1 if i == nxt else 0
        T(x + 5, y, DN[t.weekday()], F(size, "Medium"), c)
        T(x + 76, y, hm(t), F(size + (1 if size == 18 else 0), "Bold"), c, "rs")
        T(x + 86, y, k, F(size, "Bold" if k == "Závod" or i == nxt else "Medium"), c)


def fresh(res, now):
    """Výsledek závodu se ukazuje od konce závodu do úterní půlnoci."""
    return bool(res) and dt.timedelta(0) < now - ts(res["end"]) and now.date() <= ts(res["end"]).date() + dt.timedelta(days=2)


def podium(x, w, mark, name, res, now):
    """Místo programu první tři ze závodu."""
    t = ts(res["end"])
    if logo(mark, x, 145, 120, 17, "lm"):
        T(x + w, 151, "výsledek", F(17, "Bold"), a="rs")
    else:
        T(x, 154, "Výsledek závodu", F(20, "Bold"))
    for size in range(18, 13, -1):
        lines = wrap(name, F(size, "Bold"), w)
        if len(lines) == 1 or len(lines) == 2 and size <= 16:
            break
    for i, line in enumerate(lines[:2]):
        T(x, 171 + i * 16, line, F(size, "Bold"))
    y0 = 187 if len(lines) == 1 else 203
    T(x, y0, f"{'dnes' if t.date() == now.date() else 'včera' if (now.date() - t.date()).days == 1 else DN[t.weekday()]}, {t.day}. {t.month}.", F(15, "Medium"))
    d.line([x, y0 + 6, x + w, y0 + 6], fill=0)
    step = (292 - y0 - 6) / 3
    for i, r in enumerate(res["top"][:3]):
        y = round(y0 + 6 + step * (i + 1) - (step - 19) / 2)
        if i == 0:
            d.rectangle([x, round(y0 + 7 + step * i) + 2, x + w, round(y0 + 6 + step * (i + 1)) - 1], fill=0)
        c = 1 if i == 0 else 0
        gap = r["gap"].replace(".", ",") if i else ""
        T(x + 22, y, f"{i + 1}.", F(20, "Bold"), c, "rs")
        T(x + w - 5, y, gap, F(16, "Medium"), c, "rs")
        T(x + 30, y, *shrink(r["name"], 21, "Bold", w - 42 - d.textlength(gap, font=F(16, "Medium"))), c)


def arrow(x, y, n):
    """Trojúhelník nahoru nebo dolů a počet míst, x je pravý okraj."""
    s = str(abs(n))
    T(x, y, s, F(17, "Bold"), a="rs")
    r = x - d.textlength(s, font=F(17, "Bold")) - 3
    d.polygon([(r - 10, y), (r, y), (r - 5, y - 10)] if n > 0 else [(r - 10, y - 10), (r, y - 10), (r - 5, y)], fill=0)
    return x - r + 14


def table(x, w, head, note, rows, move=None):
    T(x, 317, head, F(20, "Bold"))
    T(x + w, 317, note, F(15, "Medium"), a="rs")
    d.line([x, 323, x + w, 323], fill=0)
    has = [logo(r["team"], x + 45, 339 + i * 27, 32, 23) for i, r in enumerate(rows)]
    nx = 67 if any(has) else 31
    for i, r in enumerate(rows):
        y = 347 + i * 27
        T(x + 22, y, f"{r['pos']}.", F(22, "Bold"), a="rs")
        p = f"{float(r['pts']):g}".replace(".", ",") + ("" if any(has) else " b.")
        pw = d.textlength(p, font=F(22, "Bold"))
        n = (move or {}).get(str(r["pos"]), 0)
        if n:
            pw += 7 + arrow(x + w - pw - 11, y - 1, n) + 4
        T(x + nx, y, *shrink(r["name"], 22, "SemiBold", w - nx - 8 - pw))
        T(x + w, y, p, F(22, "Bold"), a="rs")


KOLA = {"Round 1": "1. kolo", "Round 2": "2. kolo", "Round 3": "3. kolo", "Last 16": "osmifinále",
        "Quarter-Finals": "čtvrtfinále", "Semi-Finals": "semifinále", "Final": "finále"}


def darts_day(ms, now):
    """Zápasy dne, který se má ukázat: do 9 h včerejší výsledky, pak dnešek, jinak nejbližší hrací den."""
    days = {}
    for m in ms or []:
        days.setdefault(ts(m["t"]).date(), []).append(m)
    today = now.date()
    y = today - dt.timedelta(1)
    if now.hour < 9 and y in days:
        return y, days[y]
    nxt = min((x for x in days if x >= today), default=None)
    return (nxt, days[nxt]) if nxt and (nxt - today).days <= 21 else (None, [])


def surname(n):
    p = n.split()
    i = next((k for k, w in enumerate(p) if k and w.lower() in ("van", "de", "der", "den", "von", "o'")), len(p) - 1)
    return " ".join(p[i:])


def p_darts(all_ms, day, ms, now):
    """Levá půlka během MS: program dne s celými jmény, pod ním další program nebo poslední výsledky."""
    x, w = 14, 372
    T(x, 162, "MS v šipkách", F(30, "Bold"))
    left = [m for m in ms if not m["score"] and ts(m["t"]) > now]
    when = "včera" if day < now.date() else "dnes" if any(m["score"] or m.get("live") for m in ms) or not left else za(day, hm(ts(left[0]["t"])), now)
    rounds = " a ".join(dict.fromkeys(KOLA.get(m["round"], m["round"]) for m in ms))
    T(x + w, 152, f"{when}, {rounds}", F(18, "Bold"), a="rs")
    done = any(m["score"] for m in ms)
    sets = {m.get("sets") for m in ms} - {None}
    T(x + w, 170, ("průměr na 3 šipky" + ("" if all(m["score"] for m in ms) else ", % = šance na výhru")) if any(m.get("avg") for m in ms) else
      (f"na {sets.pop()} vítězné sety, " if len(sets) == 1 and max(sets) < 5 else "") + "% = šance na výhru", F(14, "Medium"), a="rs")
    d.line([x, 176, x + w, 176], fill=0)
    step = min(24, 146 / max(1, len(ms)))
    size = 18 if step >= 20 else 16
    cx, last = x + 48 + (w - 48) // 2, None
    for i, m in enumerate(ms):
        y, t = round(195 + i * step), ts(m["t"])
        if t != last:
            T(x + 42, y, hm(t), F(size, "Bold"), a="rs")
            block = [n for n in ms if ts(n["t"]) == t]
            if t > now and len(block) > 1:       # pod časem odpočet do začátku bloku
                T(x + 42, y + step, *shrink(za(t.date(), hm(t), now).replace("za ", "" if t - now < dt.timedelta(hours=1) else "za "), 15, "Medium", 44), a="rs")
        last = t
        if not m["p1"] and not m["p2"]:
            T(cx, y, "soupeři zatím neznámí", F(size, "Medium"), a="ms")
            continue
        sc, av = m["score"], m.get("avg")
        ch, live = m.get("ch") if not sc else None, m.get("live") if not sc else None
        if live:                                 # právě se hraje: stav na sety v černém rámečku
            d.rectangle([cx - 16, y - 16, cx + 15, y + 4], fill=0)
        T(cx, y, f"{sc[0]}:{sc[1]}" if sc else f"{live[0]}:{live[1]}" if live else "–", F(size + 1, "Bold"), 1 if live else 0, a="ms")
        for k, name, c, sgn in ((0, m["p1"], m.get("c1"), -1), (1, m["p2"], m.get("c2"), 1)):
            side = f"{av[k]:.1f}".replace(".", ",") if av else " ".join(z for z in (c, f"{ch if k == 0 else 100 - ch} %" if ch is not None else "") if z)
            edge = x + 52 if sgn < 0 else x + w
            T(edge, y, side, F(13, "Medium"), a="ls" if sgn < 0 else "rs")
            room = (w - 52) // 2 - 20 - (d.textlength(side, font=F(13, "Medium")) + 5 if side else 0)
            win = bool(sc) and sc[k] > sc[1 - k]
            full, f = name or "?", F(size, "Bold" if win else "SemiBold")
            if d.textlength(full, font=f) > room and name:
                full = f"{name[0]}. {surname(name)}"
            t2, f = shrink(full, size, "Bold" if win else "SemiBold", room)
            T(cx + sgn * 18, y, t2, f, a="rs" if sgn < 0 else "ls")
    # spodní část: když už se dnes hraje, další program, jinak poslední výsledky
    days = {}
    for m in all_ms:
        days.setdefault(ts(m["t"]).date(), []).append(m)
    other = min((k for k in days if k > day), default=None) if done else max((k for k in days if k < day and any(m["score"] for m in days[k])), default=None)
    if not other:
        return
    y = 339
    d.line([x, y - 5, x + w, y - 5], fill=0)
    T(x, y + 12, ("Další program: " if done else "Poslední výsledky: ") + f"{za(other, hm(ts(days[other][0]['t'])), now) if done else rel(other, now.date())}, {KOLA.get(days[other][0]['round'], '')}", F(16, "Bold"))
    known = [m for m in days[other] if m["p1"] or m["p2"]][:8]
    if not known:
        return T(x, y + 32, f"od {hm(ts(days[other][0]['t']))}, soupeři zatím neznámí", F(16, "Medium"))
    half = (len(known) + 1) // 2
    names = [surname(p) for p in {p for m in known for p in (m["p1"], m["p2"]) if p}]
    for i, m in enumerate(known):
        xx, yy = x + (i // half) * 190, y + 27 + (i % half) * 15
        p, q = ((n[0] + ". " if names.count(surname(n)) > 1 else "") + surname(n) if n else "?" for n in (m["p1"], m["p2"]))
        sc = m["score"]
        T(xx, yy, *shrink(f"{p} {sc[0]}:{sc[1]} {q}" if sc else f"{p} – {q}", 15, "Medium", 180))


def p_f1(cal, off, st, now, res=None):
    new = fresh(res, now)
    nxt = [r for r in cal or [] if ts(r["gp"]) + dt.timedelta(hours=2) > now]
    if new:
        podium(14, 200, "f1", (off or {}).get(f"{res['year']} {res['name']}") or f"F1 {GP.get(res['name'], res['name'])}", res, now)
    elif nxt:
        r = nxt[0]
        t = sorted(ts(v).date() for k, v in r["sessions"].items() if k in RELACE)
        name = (off or {}).get(f"{r['year']} {r['name']}") or f"F1 {GP.get(r['name'], r['name'])}"
        r = extras("f1", dict(r), r["gp"], r["sessions"].get("qualifying"), lambda: data.f1_grid(r["year"], r["round"]), now)
        weekend(14, 200, "f1", name, r, RELACE, now, t[0], t[-1])
    else:
        T(14, 160, "Formule 1", F(28, "Bold"))
        empty(14, 208, "Program teď není", "k dispozici.")
    if not st:
        return empty(14, 320, "Pořadí F1 není k dispozici.")
    done = cal and not [r for r in cal if r["year"] == st["year"] and ts(r["gp"]) > now]
    table(14, 200, "Jezdci F1", f"konec {st['year']}" if done else f"po {st['round']}. závodě", st["drivers"][:3], res["move"] if new else None)


def p_moto(cal, st, now, res=None):
    """Vpravo od F1: víkend MotoGP. Pod tím první tři jezdci MotoGP."""
    day = dt.date.fromisoformat
    nxt = [r for r in cal or [] if (ts(r["sessions"]["RAC"]) + dt.timedelta(hours=1) > now if "RAC" in r["sessions"]
                                    else day(r["to"]) >= now.date())]
    new = fresh(res, now)
    if new:
        podium(236, 220, "motogp", res["name"], res, now)
    elif nxt:
        r = nxt[0]
        r = extras("motogp", dict(r), r["sessions"].get("RAC"), r["sessions"].get("Q1"), lambda: data.motogp_grid(r["to"]), now)
        weekend(236, 220, "motogp", r["name"], r, MOTO, now, day(nxt[0]["from"]), day(nxt[0]["to"]))
    else:
        T(236, 160, "MotoGP", F(28, "Bold"))
        empty(236, 208, "Program teď není k dispozici.")
    if not st:
        return empty(236, 320, "Pořadí MotoGP není k dispozici.")
    past = [r for r in cal or [] if r["year"] == st["year"] and day(r["to"]) < now.date()]
    left = [r for r in cal or [] if r["year"] == st["year"] and day(r["to"]) >= now.date()]
    table(236, 220, "Jezdci MotoGP", f"po {len(past)}. závodě" if left else f"konec {st['year']}", st["riders"][:3], res["move"] if new else None)


def span(a, b):
    return f"{a.day}.–{b.day}. {b.month}." if a.month == b.month else f"{a.day}. {a.month}.–{b.day}. {b.month}."


OKRUHY = json.loads((HERE / "okruhy.json").read_text(encoding="utf-8"))


def circuit(kind, key, x, y, w, h):
    """Náčrtek okruhu do rámečku, zarovnaný doprava. Neznámý okruh se vynechá."""
    p = OKRUHY[kind].get(key)
    if not p:
        return False
    k = min((w - 4) / max(a for a, _ in p), (h - 4) / max(b for _, b in p))
    ox, oy = x + w - 2 - k * max(a for a, _ in p), y + (h - k * max(b for _, b in p)) / 2
    q = [(ox + a * k, oy + b * k) for a, b in p]
    d.line(q + [q[0]], fill=0, width=3, joint="curve")
    return True


def extras(kind, wk, race, quali, grid, now):
    """Rošt po kvalifikaci, počasí na trati (do 8 dnů)."""
    if not wk or not race:
        return wk
    key = f"{wk['year']}_{wk['round']}"
    if quali and ts(quali) + dt.timedelta(hours=1) < now < ts(race):
        wk["grid"] = data.cached(f"rost_{kind}_{key}", grid, 15)[0]
    if now < ts(race) < now + dt.timedelta(days=8) and all(wk.get("pos") or [None]):
        wk["air"] = data.cached(f"trat_{kind}_{key}", lambda: data.track_weather(*wk["pos"], race), 60)[0]
    return wk


def motor_half(x, mark, title, wk, names, after, res, res_name, tabs, note, now):
    """Půlka displeje pro F1 nebo MotoGP: víkend, minulý závod, příští závod a dvě pořadí."""
    w, x2, xr, top = 372, x + 198, x + 372, 199
    if not logo(mark, x, 146, 120, 19, "lm"):
        T(x, 154, title, F(24, "Bold"))
    if wk:
        n = (wk["a"] - now.date()).days
        full = xr - 116 if circuit(mark, wk["key"], xr - 106, 136, 106, 68 if mark == "f1" else 60) else xr
        T(full, 153, dny(n) if n > 0 else "tento víkend", F(19, "Bold"), a="rs")
        for size in range(20, 13, -1):
            lines = wrap(wk["name"], F(size, "Bold"), full - x)
            if len(lines) == 1 or len(lines) == 2 and size <= 17:
                break
        top = 199 if len(lines) == 1 else 208
        for i, line in enumerate(lines[:2]):
            T(x, (175 if len(lines) == 1 else 171) + i * 16, line, F(size, "Bold"))
        T(x, top - 6, f"{wk['round']}. závod, {span(wk['a'], wk['b'])}", F(16, "Medium"))
        if wk.get("air"):
            wet = wk["air"]["rain"]
            T(full, top - 6, f"závod {round(wk['air']['temp'])}°, {'déšť' if wet >= .3 else 'sucho'}".replace("-", "−"), F(16, "Bold"), a="rs")
        ses = sorted((ts(t), names[k]) for k, t in wk["sessions"].items() if k in names)
        if not ses:
            empty(x, top + 25, "Časy zatím", "nejsou vypsané.")
        step = min(20, (297 - top) / max(1, len(ses)))
        size = 17 if step >= 17 else 15 if step >= 15 else 14 if step >= 13.5 else 13
        nxt = next((i for i, (t, _) in enumerate(ses) if t > now), None)
        for i, (t, k) in enumerate(ses):
            y, c = round(top + 3 + step * (i + 1) - (step - size) / 2 - 2), int(i == nxt)
            if c:
                d.rectangle([x, y - size + 2, x + 180, y + (3 if size > 14 else 1)], fill=0)
            T(x + 5, y, DN[t.weekday()], F(size, "Medium"), c)
            T(x + 70, y, hm(t), F(size, "Bold"), c, "rs")
            T(x + 79, y, *shrink(k, size, "Bold" if c or k == "Závod" else "Medium", 98), c)
    else:
        T(x, 224, "Program teď není k dispozici.", F(17, "Medium"))
    d.line([x, top, xr, top], fill=0)
    d.line([x + 189, top + 5, x + 189, 411], fill=0)
    if wk and wk.get("grid"):                    # po kvalifikaci startovní rošt místo minulého závodu
        T(x2, top + 18, "Startovní rošt", F(17, "Bold"))
        for i, r in enumerate(wk["grid"][:4]):
            y = top + 37 + i * (18 if top < 205 else 17)
            T(x2 + 16, y, f"{i + 1}.", F(17, "Bold"), a="rs")
            T(xr, y, r["time"].replace(".", ","), F(15, "Medium"), a="rs")
            T(x2 + 22, y, *shrink(r["name"], 18, "Bold" if i == 0 else "SemiBold", 146 - d.textlength(r["time"], font=F(15, "Medium"))))
        res, after = None, ""
    if res:
        T(x2, top + 18, *shrink("Minule: " + res_name, 17, "Bold", 174))
        for i, r in enumerate(res["top"][:3]):
            y, gap = top + 38 + i * (19 if top < 205 else 17), r["gap"].replace(".", ",") if i else "vítěz"
            T(x2 + 16, y, f"{i + 1}.", F(17, "Bold"), a="rs")
            T(xr, y, gap, F(15, "Medium"), a="rs")
            T(x2 + 22, y, *shrink(r["name"], 18, "Bold" if i == 0 else "SemiBold", 146 - d.textlength(gap, font=F(15, "Medium"))))
    if after:
        T(x2, 297, *shrink("Potom: " + after, 16, "Medium", 174))
    d.line([x, 303, xr, 303], fill=0)
    move = res["move"] if fresh(res, now) else {}
    for xx, right, (head, rows) in ((x, x + 180, tabs[0]), (x2, xr, tabs[1])):
        T(xx, 320, head, F(18, "Bold"))
        if xx == x:
            T(right, 320, note, F(14, "Medium"), a="rs")
        for i, r in enumerate(rows or []):
            y, p = 340 + i * 18, f"{float(r['pts']):g}".replace(".", ",")
            T(xx + 17, y, f"{r['pos']}.", F(17, "Bold"), a="rs")
            T(right, y, p, F(17, "Bold"), a="rs")
            room = right - xx - 32 - d.textlength(p, font=F(17, "Bold"))
            if xx == x and move.get(str(r["pos"])):
                room -= arrow(right - d.textlength(p, font=F(17, "Bold")) - 8, y - 1, move[str(r["pos"])]) + 8
            T(xx + 24, y, *shrink(TYMY.get(r["name"], next((v for k, v in TYMY.items() if k in r["name"]), r["name"])), 18, "SemiBold", room))


TYMY = {"RB F1 Team": "Racing Bulls", "Aston Martin": "Aston Martin", "Lenovo": "Ducati Lenovo", "Trackhouse": "Trackhouse", "VR46": "Ducati VR46",
        "Gresini": "Gresini", "Red Bull KTM": "Red Bull KTM", "Tech3": "KTM Tech3", "LCR": "Honda LCR", "Pramac": "Yamaha Pramac",
        "Monster Energy": "Yamaha", "HRC": "Honda HRC"}


def p_f1_half(cal, off, st, now, res):
    def name(r):
        return (off or {}).get(f"{r['year']} {r['name']}") or f"F1 {GP.get(r['name'], r['name'])}"

    def days(r):
        t = sorted(ts(v).date() for k, v in r["sessions"].items() if k in RELACE)
        return t[0], t[-1]
    nxt = [r for r in cal or [] if ts(r["gp"]) + dt.timedelta(hours=2) > now]
    wk = dict(nxt[0], key=nxt[0]["name"], name=name(nxt[0]), a=days(nxt[0])[0], b=days(nxt[0])[1]) if nxt else None
    wk = extras("f1", wk, wk and wk["gp"], wk and wk["sessions"].get("qualifying"), lambda: data.f1_grid(wk["year"], wk["round"]), now)
    after = f"{GP.get(nxt[1]['name'], nxt[1]['name'])}, {span(*days(nxt[1]))}" if len(nxt) > 1 else ""
    done = st and cal and not [r for r in cal if r["year"] == st["year"] and ts(r["gp"]) > now]
    motor_half(14, "f1", "Formule 1", wk, RELACE, after, res, GP.get(res["name"], res["name"]) if res else "",
               (("Jezdci", st and st["drivers"]), ("Týmy", st and st["teams"])), "" if not st else f"konec {st['year']}" if done else f"po {st['round']}. závodě", now)


def p_moto_half(cal, st, now, res):
    day = dt.date.fromisoformat

    def place(n):
        n = re.sub(r"^Grand Prix (of |de |d')?(the )?", "", n, flags=re.I).strip()
        return "San Marino" if n.startswith("San Marino") else n

    def short(n):
        return MGP.get(place(n), place(n))
    nxt = [r for r in cal or [] if (ts(r["sessions"]["RAC"]) + dt.timedelta(hours=1) > now if "RAC" in r["sessions"] else day(r["to"]) >= now.date())]
    wk = dict(nxt[0], key=place(nxt[0]["name"]), a=day(nxt[0]["from"]), b=day(nxt[0]["to"])) if nxt else None
    wk = extras("motogp", wk, wk and wk["sessions"].get("RAC"), wk and wk["sessions"].get("Q1"), lambda: data.motogp_grid(wk["to"]), now)
    after = f"{short(nxt[1]['name'])}, {span(day(nxt[1]['from']), day(nxt[1]['to']))}" if len(nxt) > 1 else ""
    past = [r for r in cal or [] if st and r["year"] == st["year"] and day(r["to"]) < now.date()]
    left = [r for r in cal or [] if st and r["year"] == st["year"] and day(r["to"]) >= now.date()]
    motor_half(414, "motogp", "MotoGP", wk, MOTO, after, res, short(res["name"]) if res else "",
               (("Jezdci", st and st["riders"]), ("Týmy", st and st["teams"])), "" if not st else f"po {len(past)}. závodě" if left else f"konec {st['year']}", now)


MGP = {"Thailand": "Thajsko", "Qatar": "Katar", "Brazil": "Brazílie", "Argentina": "Argentina", "United States": "USA", "Spain": "Španělsko",
       "France": "Francie", "Italy": "Itálie", "Catalonia": "Katalánsko", "Netherlands": "Nizozemsko", "Germany": "Německo", "Czechia": "Česko",
       "Great Britain": "Británie", "Aragon": "Aragonie", "San Marino": "San Marino", "Austria": "Rakousko", "Hungary": "Maďarsko", "Japan": "Japonsko",
       "Indonesia": "Indonésie", "Australia": "Austrálie", "Malaysia": "Malajsie", "Portugal": "Portugalsko", "Valencia": "Valencie", "Finland": "Finsko"}


def halves(now):
    """Po MS v hokeji 2027 hokej z displeje zmizí a F1 s MotoGP dostanou každá půlku."""
    return now >= dt.datetime.fromisoformat("2027-05-31T09:00").replace(tzinfo=TZ)


TRIDY = {"GTDPRO": "GTD Pro", "GTD PRO": "GTD Pro"}
VLAJKY = {"GF": "zelená", "YF": "žlutá", "FCY": "žlutá na celé trati", "SC": "safety car", "RF": "červená vlajka", "CH": "cíl"}


def daytona_when(now):
    """None mimo dobu Daytony, jinak "pred" nebo "zavod" (konečné výsledky zůstanou do 9 h ráno)."""
    a, b = data.et(data.DAYTONA["start"]), data.et(data.DAYTONA["konec"])
    if now >= (b + dt.timedelta(days=1)).replace(hour=9, minute=0) or now < a - dt.timedelta(days=30):
        return None
    return "zavod" if now >= a else "pred"


def p_daytona_info(now, live_missing=False):
    D = data.DAYTONA
    a, b = data.et(D["start"]), data.et(D["konec"])
    x = 14
    if logo("daytona", 14, 194, 87, 109, "lm"):
        x = 118
    T(x, 162, "Rolex 24 At Daytona", F(30, "Bold"))
    T(x, 184, f"{D['rocnik']}. ročník, 24 hodin v Daytoně", F(18, "SemiBold"))
    T(x, 206, f"{DN[a.weekday()]} {a.day}. {a.month}. {hm(a)} až {DN[b.weekday()]} {b.day}. {b.month}. {hm(b)}", F(18, "Medium"))
    left = a - now
    s = ("závod běží, pořadí zatím není k dispozici" if live_missing else
         f"start {dny((a.date() - now.date()).days)}" if left > dt.timedelta(hours=30) else
         f"start za {int(left.total_seconds() // 3600)} h {int(left.total_seconds() % 3600 // 60)} min")
    f = F(20, "Bold")
    d.rectangle([x, 218, x + d.textlength(s, font=f) + 16, 243], fill=0)
    T(x + 8, 238, s, f, 1)
    d.line([14, 256, 456, 256], fill=0)
    T(14, 276, "Program, náš čas", F(18, "Bold"))
    nxt = next((t for t, _ in D["program"] if data.et(t) > now), None)
    for i, (t, name) in enumerate(D["program"]):
        y, z = 299 + i * 21, data.et(t)
        if t == nxt:
            d.rectangle([14, y - 16, 226, y + 4], fill=0)
        c = 1 if t == nxt else 0
        T(18, y, f"{DN[z.weekday()]} {z.day}. {z.month}.", F(17, "Medium"), c)
        T(118, y, hm(z), F(18, "Bold"), c, "rs")
        T(126, y, name, F(17, "Bold" if t == nxt or "závod" in name else "SemiBold"), c)
    d.line([234, 262, 234, 412], fill=0)
    x = 244
    T(x, 276, "Třída", F(16, "Bold"))
    T(x + 86, 276, "aut", F(16, "Bold"), a="rs")
    T(x + 96, 276, "vítěz 2026", F(16, "Bold"))
    for i, (k, n, w) in enumerate(D["tridy"]):
        y = 297 + i * 19
        T(x, y, k, F(17, "SemiBold"))
        T(x + 86, y, str(n), F(17, "Bold"), a="rs")
        T(x + 96, y, *shrink(w, 17, "Medium", 116))
    d.line([x, 360, 456, 360], fill=0)
    r1, r2 = (dt.date.fromisoformat(t) for t in D["testy"])
    info = ([f"testy na trati {r1.day}. a {r2.day}. {r2.month}."] if now.date() <= r2 else D["info"][:1]) + D["info"][1:]
    for i, t in enumerate(info):
        T(x, 377 + i * 17, *shrink(t, 16, "Medium", 212))


def p_daytona_race(r, now, age=0):
    """Průběžné pořadí: tři nejlepší z každé třídy, kdo jede, kola a zastávky."""
    T(14, 158, "Rolex 24 At Daytona", F(26, "Bold"))
    el = now.timestamp() - r["start"]
    left = max(0, r["length"] - el)
    if r["finished"]:
        s = "konečné výsledky"
    else:
        s = f"zbývá {int(left // 3600)} h {int(left % 3600 // 60):02} min"
        if r["flag"] in VLAJKY and r["flag"] != "GF":
            s = f"{VLAJKY[r['flag']]}, {s}"
        if age > 20:                            # časomíra neodpovídá: přiznat, z kdy pořadí je
            s = "stav v " + hm(now - dt.timedelta(minutes=age))
    T(456, 157, *shrink(s, 19, "Bold", 215), a="rs")
    y = 176
    for xx, t, a in ((70, "č.", "ls"), (104, "auto", "ls"), (228, "naposledy jel" if r["finished"] else "právě řídí", "ls"), (376, "kol", "rs"), (412, "boxy", "rs"), (456, "ztráta", "rs")):
        T(xx, y, t, F(14, "Medium"), a=a)
    order = ["GTP", "LMP2", "GTDPRO", "GTD PRO", "GTD"]
    cls = sorted(r["classes"].items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 9)[:4]
    for i, (k, cars) in enumerate(cls):
        top = 181 + i * 59
        d.rectangle([14, top, 62, top + 55], fill=0)
        words = TRIDY.get(k, k).split(" ")
        for j, w in enumerate(words):
            T(38, top + (33 if len(words) == 1 else 25 + j * 18), *shrink(w, 18, "Bold", 44), 1, "ms")
        lead = cars[0]
        for j, c in enumerate(cars):
            y = top + 15 + j * 19
            w = "Bold" if j == 0 else "SemiBold"
            T(70, y, c["num"], F(17, "Bold"))
            T(104, y, *shrink(auto(c["car"]), 17, w, 118))
            T(228, y, *shrink(c["driver"], 17, w, 112))
            T(376, y, str(c["laps"]), F(17, "Bold"), a="rs")
            T(412, y, str(c["pits"]), F(17, "SemiBold"), a="rs")
            n = lead["laps"] - c["laps"]
            sec = (c["total"] - lead["total"] if r["finished"] else c["t"] - lead["t"]) / 1000
            gap = "stojí" if c["out"] else "v boxu" if c["box"] and not r["finished"] else "" if j == 0 else \
                f"+{n} {'kolo' if n == 1 else 'kola' if n < 5 else 'kol'}" if n > 0 else f"+{sec:.0f} s" if 0 < sec < 600 else ""
            T(456, y, gap, F(15, "Medium"), a="rs")
        if i:
            d.line([66, top - 3, 456, top - 3], fill=0)


def auto(v):
    """Porsche 911 GT3 R (992) -> Porsche 911"""
    v = " ".join(v.replace("(", " (").split())
    for k, z in (("ORECA", "Oreca 07"), ("CORVETTE", "Corvette"), ("MUSTANG", "Ford Mustang"), ("MERCEDES", "Mercedes-AMG"), ("911", "Porsche 911"),
                 ("963", "Porsche 963"), ("M4", "BMW M4"), ("M HYBRID", "BMW M Hybrid"), ("VALKYRIE", "Aston Valkyrie"), ("VANTAGE", "Aston Vantage"),
                 ("CADILLAC", "Cadillac"), ("296", "Ferrari 296"), ("LAMBORGHINI", "Lamborghini"), ("MCLAREN", "McLaren"), ("LEXUS", "Lexus"),
                 ("GR GT", "Toyota GR GT"), ("ACURA", "Acura")):
        if k in v.upper():
            return z
    return v


def live_game(gs):
    return next((g for g in gs or [] if g.get("live")), None)


def phase(g):
    return (g.get("phase") or "").replace("prodloužení", "prodl.") or "živě"


def p_kometa_wide(gs, tab, now):
    """Pravá půlka během MS v šipkách: výsledek, forma, tabulka a program."""
    x, xr = 414, 786
    big = logo("kometa", x, 188, 150, 92, "lm")
    if not big:
        T(x, 165, "Kometa Brno", F(30, "Bold"))
    if gs is None:
        return empty(x, 262, "Zápasy nejsou k dispozici.")
    past = [g for g in gs if g["score"]]

    def won(g):
        return (g["score"][0] > g["score"][1]) == g["home"]
    lv = live_game(gs)
    if past:
        g = past[-1]
        gd = dt.date.fromisoformat(g["date"])
        d.rectangle([576, 142, xr, 206], fill=0)
    if lv:                                       # právě se hraje: velké živé skóre místo minulého zápasu
        d.rectangle([576, 142, xr, 206], fill=0)
        T(632, 191, "{}:{}".format(*lv["live"]), F(52, "Bold"), 1, "ms")
        T(686, 161, *shrink(phase(lv), 18, "Bold", 94), 1)
        T(686, 180, *shrink(("doma, " if lv["home"] else "venku, ") + KRATCE.get(lv["opp_short"], lv["opp"]), 17, "SemiBold", 94), 1)
        T(686, 198, f"šance {lv['ch']} %", F(16, "Bold"), 1)
    elif past:
        T(632, 191, f"{g['score'][0]}:{g['score'][1]}", F(52, "Bold"), 1, "ms")
        ex = {"pp": " v prodl.", "sn": ", nájezdy"}.get(g.get("extra"), "")
        T(686, 161, *shrink(("výhra" if won(g) else "prohra") + ex, 18, "Bold", 94), 1)
        T(686, 180, *shrink(("doma, " if g["home"] else "venku, ") + KRATCE.get(g["opp_short"], g["opp"]), 17, "SemiBold", 94), 1)
        T(686, 198, f"{DN[gd.weekday()]} {gd.day}. {gd.month}.", F(16, "Medium"), 1)
    if past:
        T(576, 229, "forma", F(16, "Medium"))
        for i, g in enumerate(past[-6:]):     # nejnovější vpravo, výhra plná, prohra prázdná
            xx, ok = 622 + i * 28, won(g)
            d.rectangle([xx, 214, xx + 23, 233], fill=0 if ok else 1, outline=0)
            T(xx + 12, 230, "V" if ok else "P", F(17, "Bold"), 1 if ok else 0, "ms")
    d.line([x, 243, xr, 243], fill=0)
    nxt = [g for g in gs if not g["score"] and g is not lv and g["date"] >= f"{now:%Y-%m-%d}"]
    T(x, 262, "Další zápasy", F(18, "Bold"))
    if nxt and tab:
        T(637, 262, "šance", F(14, "Medium"), a="rs")
    if not nxt:
        empty(x, 286, "zatím nejsou vypsané")
    for i, g in enumerate(nxt[:6]):
        y, gd, w = 285 + i * 25, dt.date.fromisoformat(g["date"]), "Bold" if i == 0 else "SemiBold"
        T(x, y, "hraje se" if g.get("live") else za(gd, g["time"], now), F(17, "Bold" if i == 0 else "Medium"))
        T(x + 107, y, "{}:{}".format(*g["live"]) if g.get("live") else g["time"] or "?", F(17, "Bold" if i == 0 else "Medium"), a="rs")
        T(x + 115, y, *shrink(KRATCE.get(g["opp_short"], g["opp"]) + ("" if g["home"] else " (v)"), 18, w, 74 if tab else 106))
        ch = g.get("ch") or data.chance_kometa(tab, V_TABULCE.get(g["opp_short"]), g["home"])
        if ch is not None:
            T(637, y, f"{ch} %", F(16, "Medium"), a="rs")
    xt = 652
    d.line([xt - 10, 250, xt - 10, 412], fill=0)
    T(xt, 262, "Tabulka", F(18, "Bold"))
    if not tab:
        return empty(xt, 286, "není k dispozici")
    k = next(i for i, t in enumerate(tab) if t["name"] == "Kometa")
    lo = max(0, min(k - 3, len(tab) - 6))
    for i, t in enumerate(tab[lo:lo + 6]):
        y, me = 285 + i * 25, t["name"] == "Kometa"
        if me:
            d.rectangle([xt - 4, y - 17, xr, y + 6], fill=0)
        T(xt + 20, y, f"{t['pos']}.", F(17, "Bold"), int(me), "rs")
        T(xt + 25, y, *shrink(TABULKA.get(t["name"], t["name"]), 17, "Bold" if me else "SemiBold", 82), int(me))
        T(xr - 3, y, str(t["pts"]), F(17, "Bold"), int(me), "rs")


V_TABULCE = {"LIT": "Litvínov", "TRI": "Třinec", "HRK": "Hradec Králové", "OLO": "Olomouc", "PCE": "Pardubice", "MBL": "Mladá Boleslav",
             "CEB": "Č.Budějovice", "SPA": "Sparta", "PLZ": "Plzeň", "KLA": "Kladno", "LIB": "Liberec", "KVA": "Karlovy Vary", "VIT": "Vítkovice"}
TABULKA = {"Č.Budějovice": "Budějovice", "Hradec Králové": "Hradec", "Karlovy Vary": "K. Vary", "Mladá Boleslav": "Boleslav"}


def ms_hokej_now(ko, now):
    """MS v hokeji nastoupí, když Kometa dohrála sezonu, a zmizí ráno po finále."""
    end = dt.date.fromisoformat(data.MS_HOKEJ["konec"])
    if not dt.date(end.year, 3, 1) <= now.date() <= end + dt.timedelta(days=1) or now.date() > end and now.hour >= 9:
        return False
    if now.date() >= dt.date(end.year, 5, 5):        # extraliga v tu dobu už vždycky končí
        return True
    if not ko:
        return False
    today = f"{now:%Y-%m-%d}"
    past = [g["date"] for g in ko if g["date"] < today]
    return not any(not g["score"] and g["date"] >= today for g in ko) and bool(past) and (now.date() - dt.date.fromisoformat(past[-1])).days >= 10


def p_ms_hokej(gs, now):
    x, xr = 488, 786
    T(x, 163, "MS v hokeji", F(30, "Bold"))
    if not gs:
        return empty(x, 200, "Zápasy nejsou k dispozici.")
    cz = [g for g in gs if "CZE" in g["codes"]]
    group = [g for g in gs if g["t"][:10] <= data.MS_HOKEJ["konec_skupiny"]]
    tab = {}
    for g in group:
        for k in (0, 1):
            r = tab.setdefault(g["codes"][k], [0, 0, 0])
            if g["score"]:
                a, b = g["score"][k], g["score"][1 - k]
                r[0] += (2 if g["extra"] else 3) if a > b else int(g["extra"])
                r[1] += a - b
                r[2] += a
    sub = "Česko, " + data.MS_HOKEJ["misto"]
    if any(g["score"] for g in cz) and "CZE" in tab:
        order = sorted(tab, key=lambda c: tab[c], reverse=True)
        sub = f"Česko je {order.index('CZE') + 1}. ve skupině, {tab['CZE'][0]} b."
    T(x, 184, *shrink(sub, 18, "SemiBold", 298))

    def side(g):
        k = g["codes"].index("CZE")
        return k, g["names"][1 - k], g["codes"][1 - k]
    past, nxt = [g for g in cz if g["score"]], [g for g in cz if not g["score"] and ts(g["t"]) > now - dt.timedelta(hours=4)]
    if nxt and ts(nxt[0]["t"]) <= now:
        k, n, _ = side(nxt[0])
        lv = nxt[0].get("live")
        s = f"právě se hraje: {n}" if not lv else f"hraje se: Česko {lv[k]}:{lv[1 - k]} {n}"
    elif nxt and (not past or ts(nxt[0]["t"]).date() == now.date()):
        s = f"{'další' if past else 'první'} zápas {rel(ts(nxt[0]['t']).date(), now.date())}" if ts(nxt[0]["t"]).date() == now.date() else \
            f"první zápas {dny((ts(nxt[0]['t']).date() - now.date()).days)}"
    elif past:
        g = past[-1]
        k, n, _ = side(g)
        s = f"{'výhra' if g['score'][k] > g['score'][1 - k] else 'prohra'} {g['score'][k]}:{g['score'][1 - k]}, {n}"
    else:
        s = "výsledky zatím nejsou"
    d.rectangle([x, 194, xr, 223], fill=0)
    T((x + xr) // 2, 216, *shrink(s, 21, "Bold", 284), 1, "ms")
    if nxt:
        T(xr, 239, "šance na výhru", F(14, "Medium"), a="rs")
    for i, g in enumerate(cz[-7:]):
        y, t, (k, n, code) = 262 + i * 24, ts(g["t"]), side(g)
        first = bool(nxt) and g is nxt[0]
        T(x, y, f"{DN[t.weekday()]} {t.day}. {t.month}.", F(18, "Bold" if first else "Medium"))
        T(x + 118, y, f"{g['score'][k]}:{g['score'][1 - k]}" if g["score"] else hm(t), F(19, "Bold"), a="rs")
        T(x + 130, y, *shrink(n, 20, "Bold" if first else "SemiBold", 108))
        ch = g.get("ch")
        end = "" if g["score"] is None else ("výhra" if g["score"][k] > g["score"][1 - k] else "prohra")
        T(xr, y, end or (f"{ch} %" if ch is not None and g in nxt else ""), F(17, "Medium"), a="rs")


def p_kometa(gs, now, tab=None):
    x, xr = 488, 786
    big = logo("kometa", x, 188, 150, 92, "lm")      # znak s nápisem nahrazuje nadpis
    if not big:
        T(x, 165, "Kometa Brno", F(30, "Bold"))
    if gs is None:
        return empty(x, 262 if big else 200, "Zápasy nejsou k dispozici.")
    past = [g for g in gs if g["score"]]
    if past:
        g = past[-1]
        a, b = g["score"]
        us, them = (a, b) if g["home"] else (b, a)
        gd = dt.date.fromisoformat(g["date"])
        res = "výhra" if us > them else "prohra"
        ex = {"pp": " v prodl.", "sn": " na nájezdy"}.get(g.get("extra"), "")
        where = ("doma, " if g["home"] else "venku, ") + KRATCE.get(g["opp_short"], g["opp"])
        when = f"{DN[gd.weekday()]} {gd.day}. {gd.month}."
    lv = live_game(gs)
    if lv and big:                               # právě se hraje: velké živé skóre místo minulého zápasu
        d.rectangle([648, 142, xr, 236], fill=0)
        T(717, 183, "{}:{}".format(*lv["live"]), F(50, "Bold"), 1, "ms")
        T(717, 200, *shrink(phase(lv), 17, "Bold", 130), 1, "ms")
        T(717, 216, *shrink(("doma, " if lv["home"] else "venku, ") + KRATCE.get(lv["opp_short"], lv["opp"]), 16, "SemiBold", 130), 1, "ms")
        T(717, 232, f"šance na výhru {lv['ch']} %", F(16, "Bold"), 1, "ms")
    elif past and big:
        cx = 717
        d.rectangle([648, 142, xr, 236], fill=0)
        T(cx, 189, f"{a}:{b}", F(56, "Bold"), 1, "ms")
        s, f = shrink(res + ex if ex else f"{res} {when}", 19, "Bold", 130)
        T(cx, 209, s, f, 1, "ms")
        s, f = shrink(where, 18, "SemiBold", 130)
        T(cx, 229, s, f, 1, "ms")
    elif past:
        d.rectangle([x, 178, xr, 268], fill=0)
        T(x + 66, 249, f"{a}:{b}", F(74 if a < 10 and b < 10 else 52, "Bold"), 1, "ms")
        tx = x + 140
        T(tx, 206, res + ex, F(23, "Bold"), 1)
        T(tx, 231, fit(where, F(20), 152), F(20), 1)
        T(tx, 255, when, F(20, "Medium"), 1)
    nxt = [g for g in gs if not g["score"] and g is not lv and g["date"] >= f"{now:%Y-%m-%d}"]
    if not nxt:
        return empty(x, 270 if big else 300, "Další zápasy zatím nejsou vypsané.")
    if tab:
        T(xr, 250, "šance na výhru", F(14, "Medium"), a="rs")
    for i, g in enumerate(nxt[:6 if big else 5]):
        y, gd, w = (270 + i * 28 if big else 294 + i * 28), dt.date.fromisoformat(g["date"]), "Bold" if i == 0 else "SemiBold"
        T(x, y, "hraje se" if g.get("live") else za(gd, g["time"], now), F(20, "Bold" if i == 0 else "Medium"))
        T(x + 131, y, "{}:{}".format(*g["live"]) if g.get("live") else g["time"] or "?", F(20, "Bold" if i == 0 else "Medium"), a="rs")
        T(x + 142, y, *shrink(KRATCE.get(g["opp_short"], g["opp"]), 22, w, 76 if tab else 114))
        ch = g.get("ch") or data.chance_kometa(tab, V_TABULCE.get(g["opp_short"]), g["home"])
        T(xr, y, ("doma" if g["home"] else "venku") + (f" {ch} %" if ch is not None else ""), F(16, "Medium"), a="rs")


def alert_now(al, now):
    """Nejvážnější výstraha, která platí nebo začne do 24 hodin, a kolik je jich celkem."""
    ok = [a for a in al or [] if (not a["to"] or ts(a["to"]) > now) and (not a["from"] or ts(a["from"]) < now + dt.timedelta(hours=24))]
    return (max(ok, key=lambda a: a["level"]), len({a["event"] for a in ok})) if ok else (None, 0)


def alert_text(a, n, now):
    def when(t):
        day = "" if t.date() == now.date() else "zítra " if (t.date() - now.date()).days == 1 else f"{DN[t.weekday()]} {t.day}. {t.month}. "
        return "do půlnoci" if t.hour == 23 and t.minute == 59 and not day else day + hm(t)
    s = a["event"]
    if a["from"] and ts(a["from"]) > now:
        s += f", od {when(ts(a['from']))}" + (f" do {when(ts(a['to']))}".replace("do do", "do") if a["to"] else "")
    elif a["to"]:
        s += f", do {when(ts(a['to']))}".replace("do do", "do")
    return s + (f" (a další {n - 1})" if n > 1 else "")


FAKTY = json.loads((HERE / "fakty.json").read_text(encoding="utf-8"))


def fact(now, room=None):
    """Každých 5 minut jiný fakt. Pořadí je zamíchané a nic se neopakuje, dokud se nevystřídají všechny.
    Do jednoho řádku se vybírají jen fakty, které se tam celé vejdou."""
    fit_ = [f for f in FAKTY if not room or d.textlength(f, font=F(15, "Medium")) <= room]
    k = int(now.timestamp() // 300)
    order = list(range(len(fit_)))
    random.Random(k // len(fit_)).shuffle(order)
    return fit_[order[k % len(fit_)]]


# staré příběhy a okrajové věci nejsou důvod schovat velký fakt
NUDA = re.compile(r"Schumacher|Senn[ay]|Laud[ay]|Irvine|Academy|legend|vzpomín|kdysi|tehdy", re.I)


def pick_news(ns, now, k):
    """Zajímavé zprávy: přestupy, smlouvy a změny v týmech do 2 dnů, ostatní do 12 hodin. Velká novinka drží nahoře, zbytek se střídá po půl hodině."""
    old = lambda n: now - ts(n["t"])
    ns = [n for n in ns or [] if dt.timedelta(0) <= old(n) < dt.timedelta(days=2) and (n["big"] or n["trh"] or len(n["src"]) > 1 or old(n) < dt.timedelta(hours=12) and not NUDA.search(n["title"]))]
    keep = [n for n in ns if n["big"]][:1]
    if len(keep) < k:
        keep += [n for n in ns if n not in keep and old(n) < dt.timedelta(hours=3)][:1]
    pool, free = [n for n in ns if n not in keep], k - len(keep)
    start = int(now.timestamp() // 1800) * free
    more = [pool[(start + i) % len(pool)] for i in range(min(free, len(pool)))]
    return sorted(keep + more, key=lambda n: (not n["big"], -ts(n["t"]).timestamp()))


def p_bottom(ns, now, al=None):
    """Dole: když jsou zajímavé zprávy, dvě zprávy a pod nimi řádek s faktem, jinak jen velký fakt."""
    a, count = alert_now(al, now)
    pick = pick_news(ns, now, 1 if a else 2)
    if not pick:
        return p_fact(now, al)
    d.rectangle([0, 419, 105, H], fill=0)
    T(14, 446, "Zprávy", F(24, "Bold"), 1)
    T(14, 469, "ze světa F1", F(17, "Medium"), 1)
    y = 436
    if a:
        alert_strip(a, count, now)
        y = 455
    for i, n in enumerate(pick):
        t = ts(n["t"])
        yy, age = y + i * 19, (now.date() - t.date()).days
        if now - t < dt.timedelta(hours=4):
            d.rectangle([118, yy - 14, 160, yy + 3], fill=0)
            T(139, yy, "NOVÉ", F(15, "Bold"), 1, "ms")
        else:
            T(118, yy, "dnes" if age <= 0 else "včera" if age == 1 else f"{t.day}. {t.month}.", F(16, "Medium"))
        s, f = shrink(n["title"], 18, "Bold" if n["trh"] or n["big"] else "Medium", 620)
        T(168, yy, s, f)
        if n["big"]:                             # velká novinka je podtržená
            d.line([168, yy + 3, 168 + d.textlength(s, font=f), yy + 3], fill=0)
    d.line([118, 460, W - 12, 460], fill=0)
    T(118, 475, "fakt", F(16, "Bold"))
    T(168, 475, *shrink(fact(now, 620), 17, "Medium", 620))


def alert_strip(a, count, now):
    d.rectangle([110, 421, W - 5, 440], fill=0)
    d.polygon([(118, 438), (138, 438), (128, 422)], fill=1)
    T(128, 437, "!", F(14, "Bold"), 0, "ms")
    T(146, 437, *shrink("Výstraha: " + alert_text(a, count, now), 18, "Bold", 640), 1)


def p_fact(now, al=None):
    d.rectangle([0, 419, 105, H], fill=0)
    T(52, 446, "F1 fakt", F(24, "Bold"), 1, "ms")
    T(52, 468, "do konce 2026", F(14, "Medium"), 1, "ms")
    a, count = alert_now(al, now)
    if a:                                        # výstraha ČHMÚ zabere horní řádek, fakt je pod ní menší
        alert_strip(a, count, now)
    s, room = fact(now), W - 12 - 120
    for size in range(18 if a else 25, 14, -1):
        lines = wrap(s, F(size, "SemiBold"), room)
        if len(lines) <= 2:
            break
    top, h = (442, 36) if a else (420, 60)
    step = size + (1 if a else 4)
    y0 = top + (h - step * len(lines)) / 2 + size * .84
    for i, line in enumerate(lines[:2]):
        T(120, round(y0 + i * step), line, F(size, "SemiBold"))


KRATCE = {"PCE": "Pardubice", "MBL": "Ml. Boleslav", "SPA": "Sparta", "CEB": "Budějovice", "PLZ": "Plzeň",
          "KVA": "K. Vary", "LIT": "Litvínov", "OLO": "Olomouc", "TRI": "Třinec", "KLA": "Kladno",
          "LIB": "Liberec", "VIT": "Vítkovice", "HRK": "Hradec"}


def main():
    now = dt.datetime.now(TZ)
    if os.environ.get("TEST_NOW"):
        now = dt.datetime.fromisoformat(os.environ["TEST_NOW"]).replace(tzinfo=TZ)
    wx, wa = data.cached("pocasi", data.weather, 4)
    cal, _ = data.cached("f1_vikendy", data.f1_calendar, 4)
    off, _ = data.cached("f1_nazvy", data.f1_names, 24 * 60)
    st, _ = data.cached("f1_top5", data.f1_standings, 4)
    mcal, _ = data.cached("motogp_vikendy", data.motogp_calendar, 6 * 60)
    mst, _ = data.cached("motogp_top5", data.motogp_standings, 15)
    ko, _ = data.cached("kometa", data.kometa, 4)
    f1r, _ = data.cached("f1_vysledek", data.f1_result, 10)
    mgr, _ = data.cached("motogp_vysledek", data.motogp_result, 10)
    al, al_age = data.cached("vystrahy", data.alerts, 10)
    if al_age and al_age > 180:                  # stará výstraha by mohla mást
        al = []
    ms, _ = data.darts()
    dday, dms = darts_day(ms, now)
    tab, _ = data.cached("tabulka", data.kometa_table, 4)
    for fn, a in ((data.live_darts, (ms if dms else None, now)), (data.live_kometa, (ko, tab, now))):
        try:                                     # když živý přepočet selže, zůstane obyčejný program
            fn(*a)
        except Exception as e:
            print(f"[{fn.__name__}] {type(e).__name__}", file=sys.stderr)
            if os.environ.get("DEBUG"):
                raise
    hockey = (p_kometa, (ko, now, tab))
    if not dms and ms_hokej_now(ko, now):
        cz = data.cached("ms_hokej", data.ms_hokej, 4)[0]
        try:
            data.live_ms(cz, now)
        except Exception as e:
            print(f"[live_ms] {type(e).__name__}", file=sys.stderr)
        hockey = (p_ms_hokej, (cz, now))
    day24 = None if dms else daytona_when(now)
    race, race_age = data.cached("daytona", data.daytona_race, 1) if day24 == "zavod" else (None, 0)
    for fn, a in ((p_date, (now, data.indoor())), (p_weather, (wx, now, data.cached("pocasi_dny", data.forecast_days, 30)[0])), (p_bottom, (data.cached("zpravy2", data.news, 4)[0], now, al)),
                  *(((p_darts, (ms, dday, dms, now)), (p_kometa_wide, (ko, tab, now))) if dms else      # MS v šipkách: půl na půl
                    ((p_daytona_race, (race, now, race_age)) if race else (p_daytona_info, (now, day24 == "zavod")), hockey) if day24 else
                    ((p_f1_half, (cal, off, st, now, f1r)), (p_moto_half, (mcal, mst, now, mgr))) if halves(now) and not day24 else
                    ((p_f1, (cal, off, st, now, f1r)), (p_moto, (mcal, mst, now, mgr)), hockey))):
        try:
            fn(*a)
        except Exception as e:       # jeden rozbitý panel nesmí shodit celý displej
            print(f"[{fn.__name__}] {type(e).__name__}", file=sys.stderr)
            if os.environ.get("DEBUG"):
                raise
    d.rectangle([220, 130, W, 131], fill=0)
    if dms or halves(now) and not day24:
        d.rectangle([399, 132, 400, 417], fill=0)
    else:
        if not day24:
            d.rectangle([0, 297, 470, 298], fill=0)
        d.rectangle([470, 132, 471, 417], fill=0)
    d.rectangle([0, 417, W, 418], fill=0)
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    img.convert("RGB").save(out / "obrazovka.png")
    print("hotovo", img.size)


if __name__ == "__main__":
    main()
