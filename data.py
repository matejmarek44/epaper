"""Stahování dat. Když zdroj vypadne, použije se poslední uložená verze z cache/."""
import datetime as dt, html, json, math, os, re, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlencode

import requests

TZ = ZoneInfo("Europe/Prague")
CACHE = Path(__file__).parent / "cache"
UA = {"User-Agent": "epaper-obrazovka/1.0 (osobni e-paper displej; github.com)"}
LAT, LON = 49.04, 16.59                       # Hrušovany u Brna
KOMETA = "KOM"


def get(url, **kw):
    for i in range(3):                       # krátký výpadek zdroje nevadí, zkusí se to znovu
        try:
            r = requests.get(url, timeout=30, **{"headers": UA, **kw})
            if r.status_code < 500 or i == 2:
                r.raise_for_status()
                return r
        except (requests.ConnectionError, requests.Timeout):
            if i == 2:
                raise
        time.sleep(3 * (i + 1))


def cached(name, fn, max_age_min=0):
    """Vrátí (data, stáří v minutách). Data (None, None), když nic není."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{name}.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    now = dt.datetime.now(TZ).timestamp()
    age = (now - old["t"]) / 60 if old else None
    if old and age < max_age_min:
        return old["d"], age
    try:
        d = fn()
        f.write_text(json.dumps({"t": now, "d": d}, ensure_ascii=False), encoding="utf-8")
        return d, 0
    except Exception as e:
        print(f"[{name}] zdroj selhal: {type(e).__name__}", file=sys.stderr)
        return (old["d"], age) if old else (None, None)


# ---------- počasí (MET Norway) ----------
def weather():
    # podmínky MET Norway: ptát se "změnilo se něco od minule?", když ne, zůstává uložená předpověď
    mark, old = CACHE / "pocasi_zmeneno.txt", CACHE / "pocasi.json"
    head = dict(UA, **{"If-Modified-Since": mark.read_text()}) if mark.exists() and old.exists() else UA
    r = get(f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={LAT}&lon={LON}", headers=head)
    if r.status_code == 304:
        return json.loads(old.read_text(encoding="utf-8"))["d"]
    j = r.json()
    out = []
    for p in j["properties"]["timeseries"]:
        h = p["data"].get("next_1_hours")
        if not h:
            continue
        out.append({"t": p["time"], "temp": p["data"]["instant"]["details"]["air_temperature"],
                    "wind": p["data"]["instant"]["details"].get("wind_speed", 0),
                    "icon": h["summary"]["symbol_code"],
                    "rain": h["details"].get("precipitation_amount", 0)})
    if not out:
        raise ValueError("prázdná předpověď")
    if "Last-Modified" in r.headers:
        mark.write_text(r.headers["Last-Modified"])
    return out


def forecast_days():
    """Příští dny: nejvyšší a nejnižší teplota, srážky a ikona poledne."""
    rows = get(f"https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={LAT}&lon={LON}").json()["properties"]["timeseries"]
    days, end = {}, None
    for r in rows:
        t, p = dt.datetime.fromisoformat(r["time"]).astimezone(TZ), r["data"]
        x = days.setdefault(f"{t:%Y-%m-%d}", {"temps": [], "rain": 0, "snow": 0, "icon": None, "n": 0})
        x["temps"].append(p["instant"]["details"]["air_temperature"])
        x["n"] += 1
        h6 = p.get("next_6_hours")
        if h6 and 11 <= t.hour <= 13 and not x["icon"]:
            x["icon"] = h6["summary"]["symbol_code"]
        if h6 and 6 <= t.hour <= 14:                 # maximum mezi řídkými body na vzdálenější dny
            x["temps"] += [h6["details"][k] for k in ("air_temperature_max", "air_temperature_min") if k in h6["details"]]
        if end and t < end:
            continue
        n = 1 if "next_1_hours" in p else 6
        h = p.get(f"next_{n}_hours")
        if h:                                        # srážky se počítají ke dni, do kterého padne půlka úseku
            y = days.setdefault(f"{t + dt.timedelta(hours=n / 2):%Y-%m-%d}", {"temps": [], "rain": 0, "snow": 0, "icon": None, "n": 0})
            mm = h["details"].get("precipitation_amount", 0)
            y["rain"] += mm
            y["snow"] += mm if "snow" in h["summary"]["symbol_code"] else 0
            end = t + dt.timedelta(hours=n)
    out = [{"day": k, "max": max(v["temps"]), "min": min(v["temps"]), "rain": v["rain"], "snow": v["snow"], "icon": v["icon"]}
           for k, v in sorted(days.items()) if v["icon"] and v["n"] >= 4]
    if len(out) < 3:
        raise ValueError("předpověď na další dny chybí")
    return out


# ---------- F1 ----------
def f1_calendar():
    y = dt.datetime.now(TZ).year
    out = []
    for yy in (y, y + 1):
        try:
            j = get(f"https://raw.githubusercontent.com/sportstimes/f1/main/_db/f1/{yy}.json").json()
        except requests.HTTPError:
            continue
        out += [{"name": r["name"], "gp": r["sessions"].get("gp") or r["sessions"].get("race"),
                 "round": r["round"], "year": yy, "sessions": r["sessions"], "pos": [r.get("latitude"), r.get("longitude")]}
                for r in j["races"] if not r.get("canceled")]
    out = [r for r in out if r["gp"]]
    if not out:
        raise ValueError("prázdný kalendář F1")
    return sorted(out, key=lambda r: r["gp"])


def f1_standings():
    y = dt.datetime.now(TZ).year
    for yy in (y, y - 1):          # po Novém roce nová sezona ještě nemá body
        base = f"https://api.jolpi.ca/ergast/f1/{yy}"
        c = get(f"{base}/constructorStandings.json").json()["MRData"]["StandingsTable"]["StandingsLists"]
        d = get(f"{base}/driverStandings.json").json()["MRData"]["StandingsTable"]["StandingsLists"]
        if c and d:
            return {"year": yy, "round": int(c[0]["round"]),
                    "drivers": [{"name": x["Driver"]["familyName"], "pos": x.get("position", "–"), "pts": x["points"],
                                 "team": x["Constructors"][-1]["constructorId"]} for x in d[0]["DriverStandings"][:5]],
                    "teams": [{"name": x["Constructor"]["name"], "pos": x.get("position", "–"), "pts": x["points"],
                               "team": x["Constructor"]["constructorId"]} for x in c[0]["ConstructorStandings"][:5]]}
    raise ValueError("žádné pořadí")


# Jak najít závod v oficiálním názvu, který nemusí být anglicky (GRANDE PRÉMIO DE PORTUGAL).
F1_NAZEV = {"Canadian": "CANADA", "Monaco": "DE MONACO", "Portuguese": "PORTUGAL", "Spanish": "ESPAÑA", "Italian": "ITALIA",
            "Mexican": "MÉXICO", "Brazilian": "PAULO", "Barcelona-Catalunya": "CATALUNYA"}


def pretty(name):
    """FORMULA 1 GULF AIR BAHRAIN GRAND PRIX 2027 -> Formula 1 Gulf Air Bahrain Grand Prix 2027"""
    keep, small = {"STC", "MSC", "AWS", "BWT", "TIM", "UK", "USA", "BK8", "DHL", "PT"}, {"DE", "DU", "LA", "OF", "THE", "AND", "DO", "DI", "DEL"}
    out = []
    for i, w in enumerate(name.replace("’", "'").split()):
        out.append(w if w in keep else w.lower() if w in small and i else "d'" + w[2:].capitalize() if w.startswith("D'") else
                   "-".join(p.capitalize() for p in w.split("-")))
    return " ".join(out)


def f1_names():
    """Oficiální názvy víkendů z formula1.com: {"2027 Bahrain": "Formula 1 Gulf Air Bahrain Grand Prix 2027"}"""
    y, out = dt.datetime.now(TZ).year, {}
    for yy in (y, y + 1):
        try:
            page = html.unescape(get(f"https://www.formula1.com/en/racing/{yy}").content.decode("utf-8", "replace"))
        except requests.HTTPError:
            continue
        names = {" ".join(n.split()) for n in re.findall(rf"FORMULA 1 [^\"<\\]{{5,80}}?{yy}", page)}
        for r in get(f"https://raw.githubusercontent.com/sportstimes/f1/main/_db/f1/{yy}.json").json()["races"]:
            key = F1_NAZEV.get(r["name"], r["name"].upper() + " GRAND PRIX")
            hit = sorted(n for n in names if re.search(rf"{re.escape(key)}( {yy})?$|{re.escape(key)} ", n))
            if hit:
                out[f"{yy} {r['name']}"] = pretty(hit[0])
    if not out:
        raise ValueError("žádné názvy")
    return out


# ---------- MotoGP (oficiální rozhraní motogp.com) ----------
MOTOGP = "https://api.motogp.pulselive.com/motogp"


MISTO = {"France": [47.951, .208], "Indonesia": [-8.896, 116.306]}   # MotoGP u nich uvádí špatnou polohu


def motogp_calendar():
    y, out = dt.datetime.now(TZ).year, []
    for yy in (y, y + 1):
        for e in get(f"{MOTOGP}/v1/events?seasonYear={yy}").json():
            if e["kind"] != "GP" or e.get("status") in ("CANCELLED", "CANCELED"):
                continue
            ses = {}
            for b in e.get("broadcasts") or []:
                if (b.get("category") or {}).get("acronym") == "MGP" and b.get("type") == "SESSION":
                    ses.setdefault(b["shortname"], dt.datetime.strptime(b["date_start"], "%Y-%m-%dT%H:%M:%S%z").isoformat())
            out.append({"name": pretty(e["name"]), "round": e["sequence"], "year": yy, "sessions": ses,
                        "pos": MISTO.get(e["circuit"]["country"], [float(e["circuit"].get(k) or 0) for k in ("lat", "lng")]),
                        "from": e["date_start"][:10], "to": e["date_end"][:10]})
    if not out:
        raise ValueError("prázdný kalendář MotoGP")
    return sorted(out, key=lambda e: e["from"])


def motogp_standings():
    y = dt.datetime.now(TZ).year
    seasons = {s["year"]: s["id"] for s in get(f"{MOTOGP}/v1/results/seasons").json()}
    for yy in (y + 1, y, y - 1):              # nová sezona ještě nemusí mít body
        if yy not in seasons:
            continue
        cat = next(c["id"] for c in get(f"{MOTOGP}/v1/results/categories?seasonUuid={seasons[yy]}").json() if c["name"].startswith("MotoGP"))
        try:
            rows = get(f"{MOTOGP}/v2/results/world-standings?season={seasons[yy]}&category={cat}&type=rider").json()["classification"]["rider"]
        except requests.HTTPError:
            continue
        if rows:
            teams = get(f"{MOTOGP}/v2/results/world-standings?season={seasons[yy]}&category={cat}&type=team").json()["classification"]["team"] or []
            return {"year": yy, "teams": [{"name": t["team"], "pos": t["position"], "pts": t["points"], "team": "-"} for t in teams[:5]], "riders": [{"name": r["rider"]["full_name"].split(" ", 1)[-1], "pos": r["position"],
                                            "pts": r["points"], "team": "-"} for r in rows[:5]]}
    raise ValueError("žádné pořadí")


# ---------- výsledky posledního závodu ----------
def f1_result():
    """Stupně vítězů a kolik míst v šampionátu kdo po závodě získal nebo ztratil."""
    y = dt.datetime.now(TZ).year
    for yy in (y, y - 1):
        base = f"https://api.jolpi.ca/ergast/f1/{yy}"
        races = get(f"{base}/last/results.json?limit=3").json()["MRData"]["RaceTable"]["Races"]
        if not races:
            continue
        r = races[0]
        n = int(r["round"])

        def table(k):
            ls = get(f"{base}/{k}/driverStandings.json").json()["MRData"]["StandingsTable"]["StandingsLists"]
            return {x["Driver"]["driverId"]: int(x["position"]) for x in ls[0]["DriverStandings"] if x.get("position")} if ls else {}
        new, old = table(n), table(n - 1) if n > 1 else {}
        return {"year": yy, "round": n, "name": r["raceName"].replace(" Grand Prix", ""), "end": f"{r['date']}T{r.get('time', '14:00:00Z')}".replace("Z", "+00:00"),
                "top": [{"name": x["Driver"]["familyName"], "gap": (x.get("Time") or {}).get("time") or x["status"]} for x in r["Results"][:3]],
                "move": {str(v): old[k] - v for k, v in new.items() if k in old}}
    raise ValueError("žádný výsledek")


def motogp_result():
    y = dt.datetime.now(TZ).year
    seasons = {s["year"]: s["id"] for s in get(f"{MOTOGP}/v1/results/seasons").json()}
    for yy in (y, y - 1):
        ev = [e for e in get(f"{MOTOGP}/v1/results/events?seasonUuid={seasons[yy]}&isFinished=true").json() if not e.get("test")] if yy in seasons else []
        if not ev:
            continue
        e = max(ev, key=lambda z: z["date_end"])
        cat = next(c["id"] for c in get(f"{MOTOGP}/v1/results/categories?eventUuid={e['id']}").json() if c["name"].startswith("MotoGP"))
        ses = {s["type"]: s for s in get(f"{MOTOGP}/v1/results/sessions?eventUuid={e['id']}&categoryUuid={cat}").json()}
        res = {k: get(f"{MOTOGP}/v1/results/session/{ses[k]['id']}/classification").json()["classification"] for k in ("RAC", "SPR") if k in ses}
        rows = get(f"{MOTOGP}/v2/results/world-standings?season={seasons[yy]}&category={cat}&type=rider").json()["classification"]["rider"]
        short = lambda n: n.split(" ", 1)[-1]
        got = {}
        for part in res.values():
            for x in part:
                got[x["rider"]["full_name"]] = got.get(x["rider"]["full_name"], 0) + (x.get("points") or 0)
        before = sorted(rows, key=lambda x: (-(x["points"] - got.get(x["rider"]["full_name"], 0)), x["position"]))
        old = {x["rider"]["full_name"]: i + 1 for i, x in enumerate(before)}
        return {"year": yy, "name": pretty(e["name"]), "end": ses["RAC"]["date"],
                "top": [{"name": short(x["rider"]["full_name"]), "gap": x["time"] if x["position"] == 1 else "+" + x["gap"]["first"]}
                        for x in res["RAC"] if x.get("position") in (1, 2, 3)],
                "move": {str(x["position"]): old[x["rider"]["full_name"]] - x["position"] for x in rows}}
    raise ValueError("žádný výsledek")


# ---------- startovní rošt a počasí na trati ----------
def f1_grid(year, rnd):
    r = get(f"https://api.jolpi.ca/ergast/f1/{year}/{rnd}/qualifying.json?limit=5").json()["MRData"]["RaceTable"]["Races"]
    if not r:
        raise ValueError("kvalifikace ještě není")
    return [{"name": q["Driver"]["familyName"], "time": q.get("Q3") or q.get("Q2") or q.get("Q1") or ""} for q in r[0]["QualifyingResults"][:5]]


def surnames(full):
    """Příjmení, u stejných (Marc a Alex Marquez) i s iniciálou."""
    last = [n.split(" ", 1)[-1] for n in full]
    return [f"{n[0]}. {s}" if last.count(s) > 1 else s for n, s in zip(full, last)]


def motogp_grid(day):
    """První řady po kvalifikaci víkendu, který končí dnem day."""
    year = int(day[:4])
    season = next(s["id"] for s in get(f"{MOTOGP}/v1/results/seasons").json() if s["year"] == year)
    ev = next(e for e in get(f"{MOTOGP}/v1/results/events?seasonUuid={season}").json() if not e.get("test") and e["date_end"][:10] == day)
    cat = next(c["id"] for c in get(f"{MOTOGP}/v1/results/categories?eventUuid={ev['id']}").json() if c["name"].startswith("MotoGP"))
    q2 = next(s for s in get(f"{MOTOGP}/v1/results/sessions?eventUuid={ev['id']}&categoryUuid={cat}").json()
              if s["type"] == "Q" and s["number"] == 2 and s["status"] == "FINISHED")
    rows = get(f"{MOTOGP}/v1/results/session/{q2['id']}/classification").json()["classification"]
    names = surnames([r["rider"]["full_name"] for r in rows[:5]])
    return [{"name": n, "time": (r.get("best_lap") or {}).get("time", "").lstrip("0")} for n, r in zip(names, rows)]


def track_weather(lat, lon, when):
    """Teplota a déšť v místě a čase závodu. Dál než asi 9 dní předpověď není."""
    t0 = dt.datetime.fromisoformat(when)
    rows = get(f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat:.3f}&lon={lon:.3f}").json()["properties"]["timeseries"]
    p = min(rows, key=lambda r: abs((dt.datetime.fromisoformat(r["time"]) - t0).total_seconds()))
    h = p["data"].get("next_1_hours") or p["data"].get("next_6_hours")
    if not h or abs((dt.datetime.fromisoformat(p["time"]) - t0).total_seconds()) > 4 * 3600:
        raise ValueError("předpověď ještě není")
    return {"temp": p["data"]["instant"]["details"]["air_temperature"], "rain": h["details"].get("precipitation_amount", 0)}


# ---------- výstrahy ČHMÚ ----------
ORP = "6221"                                    # Židlochovice, pod ně patří Hrušovany u Brna
BEZ_VYSTRAHY = re.compile(r"^Žádn|[Vv]ýhled|ozón|prach|oxid|požár|smog", re.I)


def alerts():
    import xml.etree.ElementTree as ET
    n = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}
    out = []
    for i in ET.fromstring(get("https://vystrahy-cr.chmi.cz/data/XOCZ50_OKPR.xml").content).findall("c:info", n):
        event = i.findtext("c:event", "", n)
        if i.findtext("c:language", "", n) != "cs" or BEZ_VYSTRAHY.search(event) or not any(v.text == ORP for v in i.iterfind(".//c:geocode/c:value", n)):
            continue
        out.append({"event": event, "level": {"Moderate": 1, "Severe": 2, "Extreme": 3}.get(i.findtext("c:severity", "", n), 0),
                    "from": i.findtext("c:onset", None, n), "to": i.findtext("c:expires", None, n)})
    return out


# ---------- Slunce (výpočet, nic se nestahuje) ----------
def sun(day):
    """Východ a západ slunce v Hrušovanech, přesnost zhruba na minutu."""
    n = day.toordinal() - dt.date(2000, 1, 1).toordinal() - LON / 360
    M = math.radians((357.5291 + .98560028 * n) % 360)
    C = 1.9148 * math.sin(M) + .02 * math.sin(2 * M) + .0003 * math.sin(3 * M)
    L = math.radians((math.degrees(M) + C + 282.9372) % 360)
    noon = 2451545.0 + n + .0053 * math.sin(M) - .0069 * math.sin(2 * L)
    dec = math.asin(math.sin(L) * math.sin(math.radians(23.44)))
    la = math.radians(LAT)
    w = math.degrees(math.acos((math.sin(math.radians(-.833)) - math.sin(la) * math.sin(dec)) / (math.cos(la) * math.cos(dec))))

    def local(jd):
        return dt.datetime.fromtimestamp((jd - 2440587.5) * 86400 + 30, TZ)
    return local(noon - w / 360), local(noon + w / 360)


# ---------- Kometa ----------
def parse_kometa(page):
    out = []
    for b in page.split('<div class="schedule__item">')[1:]:
        m = re.search(r'schedule__date">\s*(?:([^<]*?),)?\s*\S+\s+(\d+)\.(\d+)\.(\d{4})', b)
        long = [html.unescape(x).strip() for x in re.findall(r'team--long">([^<]*)<', b)]
        short = [x.strip() for x in re.findall(r'team--short">([^<]*)<', b)]
        sc = re.search(r'schedule__score">(.*?)</div>', b, re.S)
        if not (m and len(short) >= 2 and sc) or KOMETA not in short[:2]:
            continue
        txt = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", sc[1])).split())
        home = short[0] == KOMETA
        g = {"date": f"{m[4]}-{int(m[3]):02}-{int(m[2]):02}", "home": home,
             "opp": long[1 if home else 0], "opp_short": short[1 if home else 0], "time": None, "score": None}
        # "17:00" je čas, "2:4" / "2:3 sn" je výsledek (minuty mají vždy dvě číslice)
        t = re.match(r"(\d{1,2}):(\d{2})(?!\d)", txt)
        s = re.match(r"(\d{1,2}):(\d{1,2})\s*(pp|sn)?", txt)
        played = "zapas.asp" in sc[1]
        if s and (played or not t):
            g["score"] = [int(s[1]), int(s[2])]
            g["extra"] = s[3]
        elif t:
            g["time"] = f"{int(t[1])}:{t[2]}"
        if not any((o["date"], o["opp_short"]) == (g["date"], g["opp_short"]) for o in out):
            out.append(g)
    if not out:
        raise ValueError("nepodařilo se přečíst zápasy")
    return sorted(out, key=lambda g: g["date"])


def kometa():
    n = dt.datetime.now(TZ)
    season = n.year + (n.month >= 8)
    for s in (season, season - 1):
        try:
            return parse_kometa(get(f"https://hc-kometa.cz/zapasy.asp?sezona={s}").content.decode("cp1250", "replace"))
        except ValueError:
            continue
    raise ValueError("žádné zápasy")


def kometa_table():
    """Celkové pořadí extraligy z webu klubu."""
    n = dt.datetime.now(TZ)
    page = get(f"https://hc-kometa.cz/tabulka.asp?sezona={n.year + (n.month >= 8)}").content.decode("cp1250", "replace")
    out = []
    for r in re.findall(r"<tr.*?</tr>", re.search(r"<table.*?</table>", page, re.S)[0], re.S)[1:]:
        c = [" ".join(html.unescape(re.sub("<[^>]+>", " ", x)).split()) for x in re.findall(r"<t[hd].*?</t[hd]>", r, re.S)]
        if len(c) >= 12 and c[0].rstrip(".").isdigit():
            out.append({"pos": int(c[0].rstrip(".")), "name": c[1], "gp": int(c[2]), "pts": int(c[11])})
    if not any(t["name"] == "Kometa" for t in out):
        raise ValueError("tabulka se nepřečetla")
    return out


# ---------- MS v šipkách (PDC) ----------
def parse_darts(page):
    j = json.loads(re.search(r'id="live-config">(.*?)</script>', page, re.S)[1])
    tz = ZoneInfo(j.get("tz", "Europe/London"))

    def name(p):
        return j["players"][p][0] if p in j["players"] else None      # soupeř z pavouka ještě není známý

    def country(p):
        return (j["players"].get(p) or [None, ""])[1]

    def rank(p):                                 # pořadí ve světovém žebříčku PDC, nižší hráči ho nemají
        v = j["players"].get(p) or []
        return v[2] if len(v) > 2 else None

    out = []
    for mid, m in sorted(j["matches"].items(), key=lambda kv: kv[1]["o"]):
        g = {"id": mid, "t": dt.datetime.fromisoformat(m["s"]).replace(tzinfo=tz).isoformat(), "round": m["r"],
             "p1": name(m["p1"]), "p2": name(m["p2"]), "score": None,
             "c1": country(m["p1"]), "c2": country(m["p2"]), "sets": m.get("w"), "avg": None,
             "r1": rank(m["p1"]), "r2": rank(m["p2"])}
        if m["st"] == "completed":
            a = page.find(f'data-live-match="{mid}"')
            block = page[a:page.find("</article>", a)] if a >= 0 else ""
            sc = [re.search(rf'data-live-score="{k}"[^>]*>\s*(\d+)\s*<', block) for k in (1, 2)]
            if all(sc):
                g["score"] = [int(x[1]) for x in sc]
            av = [re.search(rf'data-live-avg="{k}"[^>]*>[^<\d]*([\d.]+)', block) for k in (1, 2)]
            if all(av):
                g["avg"] = [float(x[1]) for x in av]
        out.append(g)
    if not out:
        raise ValueError("žádné zápasy")
    return out


def darts():
    """Ptá se často jen tehdy, když se čeká na výsledek, jinak jednou za 6 hodin."""
    now, wait = dt.datetime.now(TZ), 6 * 60
    try:
        old = json.loads((CACHE / "sipky4.json").read_text(encoding="utf-8"))["d"]
        if any(not g["score"] and dt.timedelta(0) < now - dt.datetime.fromisoformat(g["t"]) < dt.timedelta(days=2) for g in old):
            wait = 4
    except (OSError, ValueError, KeyError):
        pass
    return cached("sipky4", lambda: parse_darts(get("https://darts-championship.com/").content.decode("utf-8", "replace")), wait)


# ---------- MS v hokeji ----------
MS_HOKEJ = {                                   # na další ročník přepsat tenhle blok (body = žebříček IIHF)
    "url": "https://www.hokej.cz/reprezentace/zapasy/mistrovstvi-sveta-v-hokeji/15",
    "misto": "skupina B, Düsseldorf", "konec": "2027-05-30", "konec_skupiny": "2027-05-25",
    "body": {"SUI": 5335, "CAN": 5305, "USA": 5305, "FIN": 5240, "SWE": 5100, "CZE": 5090, "GER": 4910, "SVK": 4900, "LAT": 4845,
             "DEN": 4760, "NOR": 4755, "AUT": 4555, "SLO": 4375, "KAZ": 4370, "HUN": 4275, "UKR": 3995}}


def parse_ms_hokej(page):
    out = []
    for b in page.split('class="body-match"')[1:]:
        names = [html.unescape(x).strip() for x in re.findall(r'class="shortName">([^<]*)<', b)]
        codes = [x.strip() for x in re.findall(r"<h3>([^<]*)</h3>", b)]
        t = re.search(r"(\d+)\. (\d+)\. (\d{4})(?:\D{1,12}?(\d{1,2}):(\d{2}))?", b)
        sc = re.findall(r'class="match-score([^"]*)">\s*(\d+)\s*<', b)
        if len(names) < 2 or len(codes) < 2 or not t:
            continue
        when = dt.datetime(int(t[3]), int(t[2]), int(t[1]), int(t[4] or 0), int(t[5] or 0), tzinfo=TZ)
        # teprve se slovem Konec / Po prodloužení / Po nájezdech je skóre konečné
        end = re.search(r"Konec|Po prodloužení|Po nájezdech", b)
        out.append({"t": when.isoformat(), "names": names[:2], "codes": codes[:2], "extra": bool(end) and end[0] != "Konec",
                    "score": [int(s[1]) for s in sc[:2]] if end and len(sc) >= 2 and "future" not in sc[0][0] else None})
    if not out:
        raise ValueError("zápasy MS se nepřečetly")
    return sorted(out, key=lambda g: g["t"])


def ms_hokej():
    return parse_ms_hokej(get(MS_HOKEJ["url"]).content.decode("utf-8", "replace"))


# ---------- odhad šance na výhru v % ----------
def chance_darts(r1, r2):
    """Podle žebříčku PDC. Síla 0,55 je vyladěná na 96 zápasech prvních dvou kol MS 2027."""
    a, b = (r or 150 for r in (r1, r2))
    return round(100 / (1 + (a / b) ** .55))


def chance_kometa(tab, name, home):
    """Podle bodů v tabulce extraligy a výhody domácího ledu."""
    s = {t["name"]: (t["pts"] + 15) / (3 * t["gp"] + 30) for t in tab or []}
    if name not in s or "Kometa" not in s:
        return None
    x = sum(k * math.log(s[n] / (1 - s[n])) for k, n in ((1, "Kometa"), (-1, name))) + (.2 if home else -.2)
    return round(100 / (1 + math.exp(-x)))


def chance_ms(a, b):
    """Podle bodů žebříčku IIHF, rozdíl 550 bodů = asi 85 %."""
    p = MS_HOKEJ["body"]
    return round(100 / (1 + math.exp(-.0031 * (p[a] - p[b])))) if a in p and b in p else None


# ---------- živý přepočet šancí ----------
ELH = {                                        # na další sezonu přepsat rok, číslo soutěže a výchozí sílu týmů
    "sezona": 2026, "url": "https://www.hokej.cz/tipsport-extraliga/zapasy?matchList-filter-season=2026&matchList-filter-competition=7562&matchList-filter-round=0",
    "start": {"PCE": 78, "SPA": 56, "LIB": 39, "PLZ": 32, "TRI": 26, "MHK": 20, "KVA": 17, "KOM": -2, "KLA": -14, "CEB": -26,
              "VIT": -42, "MBL": -44, "OLO": -53, "LIT": -86}}
KOD = {"HRK": "MHK"}                            # web Komety a hokej.cz mají pro Hradec jinou zkratku
CHYBI = .12                                    # o kolik (v logitech) sníží šanci každý chybějící stálý hráč


def sig(x):
    return 1 / (1 + math.exp(-x))


def logit(p):
    p = min(.99, max(.01, p))
    return math.log(p / (1 - p))


def percent(p):
    return min(99, max(1, round(100 * p)))


def elo(games, start):
    """Síla týmů po každém zápase, větší výhra váží víc. Konstanty jsou vyladěné na sezonách 2024/25 až 2026/27."""
    e = dict(start)
    for g in games:
        if g["score"]:
            (a, b), (x, y) = g["codes"], g["score"]
            q = 1 / (1 + 10 ** (-(e.get(a, 0) - e.get(b, 0) + 60) / 400))
            r = (.6 if g["extra"] else 1) if x > y else (.4 if g["extra"] else 0)
            z = 12 * math.log(abs(x - y) + 1) / math.log(3) * (r - q)
            e[a], e[b] = e.get(a, 0) + z, e.get(b, 0) - z
    return e


def extraliga():
    gs = parse_ms_hokej(get(ELH["url"]).content.decode("utf-8", "replace"))
    return {"elo": elo(gs, ELH["start"]), "days": {c: [g["t"][:10] for g in gs if c in g["codes"] and g["score"]][-10:] for c in ELH["start"]}}


def scoreboard(day, root=""):
    out = []
    for lg in get(f"https://json.esports.cz/hokejcz/scoreboard/{root}{day}.json").json().values():
        for m in lg["matches"]:
            out.append({"id": m["onlajny_id"], "codes": [m["home"]["shortcut"], m["visitor"]["shortcut"]], "league": lg["league_name"],
                        "score": [int(m["score_home"] or 0), int(m["score_visitor"] or 0)], "alias": str(m["match_actual_time_alias"]),
                        "phase": m["match_actual_time_name"], "status": m["match_status"]})
    return out


def boards(day):
    """Dnešní zápasy z obou přehledů hokej.cz (domácí a zahraniční)."""
    out = []
    for root in ("", "onlajny/"):
        try:
            out += scoreboard(day, root)
        except (requests.RequestException, ValueError, AttributeError):
            pass
    if not out:
        raise ValueError("přehled zápasů je prázdný")
    return out


def roster(mid):
    j = get(f"https://s3-eu-west-1.amazonaws.com/data.onlajny.com/hockey/roster/{ELH['sezona']}/{mid}.json").json()
    if not j.get("hasRoster"):
        raise ValueError("sestava ještě není")
    return {s: [p["id"] for k, p in j["rosters"][s].items() if k not in ("101", "102")] for s in ("home", "guest")}   # bez brankářů


def regulars(codes, days):
    """Stálí hráči: kdo nastoupil aspoň v 70 % posledních zápasů svého týmu."""
    out = {}
    for c in codes:
        seen = []
        for day in days.get(c, []):
            try:
                m = next(m for m in scoreboard(day) if c in m["codes"] and "extraliga" in m["league"].lower())
                seen.append(roster(m["id"])["home" if m["codes"][0] == c else "guest"])
            except (requests.RequestException, StopIteration, ValueError, KeyError, AttributeError):
                continue
        every = [p for s in seen for p in s]
        out[c] = [p for p in set(every) if every.count(p) >= .7 * len(seen)] if len(seen) >= 5 else None
    return out


def hockey_live(p, lead, left):
    """Šance na výhru za stavu lead, když zbývá část left zápasu. Góly padají náhodně, v průměru 5,3 na zápas."""
    def win(share, lead, left):
        a, b = 5.3 * share * left, 5.3 * (1 - share) * left
        pa, pb = ([math.exp(-m) * m ** k / math.factorial(k) for k in range(25)] for m in (a, b))
        s = [(i - j + lead, x * y) for i, x in enumerate(pa) for j, y in enumerate(pb)]
        return sum(x for dd, x in s if dd > 0) + (.5 + (share - .5) / 2) * sum(x for dd, x in s if dd == 0)
    lo, hi = .1, .9
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if win(mid, 0, 1) < p else (lo, mid)
    return win(lo, lead, left)


def hockey_left(m, start, now):
    """Jaká část zápasu zbývá: podle třetiny a času od začátku (třetina trvá asi 38 minut, přestávka 17)."""
    real = max(0, (now - start).total_seconds() / 60)
    n = re.search(r"[123]", m["alias"]) or re.search(r"[123]", m["phase"])
    k = int(n[0]) if n else min(3, int(real // 55) + 1)
    if "prodl" in m["phase"] or "náj" in m["phase"]:
        return 0
    if "přest" in m["phase"]:
        return 1 - k / 3
    return 1 - (k - 1 + min(.97, max(0, real - (k - 1) * 55) / 38)) / 3


def apply_board(g, us, m, base, start, now):
    """Doplní k zápasu živý stav, nebo konečný výsledek dřív, než ho má web klubu. base = šance před zápasem."""
    g["ch"] = percent(base)
    if m and m["status"] == "live":
        g["live"], g["phase"] = m["score"], m["phase"]
        lead = m["score"][us] - m["score"][1 - us]
        g["ch"] = percent(hockey_live(base, lead, hockey_left(m, start, now)))
    elif m and m["status"] == "po zápase" and not g["score"]:
        g["score"] = m["score"]


def live_kometa(gs, tab, now):
    ex, _ = cached("extraliga", extraliga, 60)
    today = f"{now:%Y-%m-%d}"
    for g in gs or []:
        if g["score"] or g["date"] < today:
            continue
        opp = KOD.get(g["opp_short"], g["opp_short"])
        if not ex or opp not in ex["elo"]:
            continue                                # zůstane záložní odhad podle tabulky
        x = (ex["elo"]["KOM"] - ex["elo"][opp] + (60 if g["home"] else -60)) * math.log(10) / 400
        if g["date"] != today or not g["time"]:
            g["ch"] = percent(sig(x))
            continue
        start = dt.datetime.fromisoformat(f"{today}T{g['time']:0>5}").replace(tzinfo=TZ)
        if now < start - dt.timedelta(hours=3):
            g["ch"] = percent(sig(x))
            continue
        board, _ = cached("hokej_" + today, lambda: boards(today), 1)
        m = next((m for m in board or [] if set(m["codes"]) == {"KOM", opp}), None)
        if m:
            reg, _ = cached("stali_" + today, lambda: regulars(["KOM", opp], ex["days"]), 24 * 60)
            line, _ = cached("sestava_" + str(m["id"]), lambda: roster(m["id"]), 10)
            if line and reg and reg.get("KOM") and reg.get(opp):
                sides = dict(zip(m["codes"], (line["home"], line["guest"])))
                miss = {c: len(set(reg[c]) - set(sides[c])) for c in sides}
                print(f"[sestava] chybí stálých hráčů: {miss}")
                x += CHYBI * max(-5, min(5, miss[opp] - miss["KOM"]))
        apply_board(g, 0 if g["home"] else 1, m, sig(x), start, now)
        if g["score"] and not m["codes"][0] == ("KOM" if g["home"] else opp):
            g["score"].reverse()
        if g["score"] and m["alias"] in ("KP", "KN", "KS"):
            g["extra"] = "pp" if m["alias"] == "KP" else "sn"


def live_ms(gs, now):
    """Reprezentace: žebříček IIHF, forma na tomhle turnaji a živý stav."""
    p = dict(MS_HOKEJ["body"])
    today = f"{now:%Y-%m-%d}"
    for g in gs or []:
        a, b = g["codes"]
        if not (a in p and b in p):
            continue
        start = dt.datetime.fromisoformat(g["t"])
        if "CZE" in (a, b) and not g["score"]:
            us = g["codes"].index("CZE")
            base, m = sig(.0031 * (p["CZE"] - p[g["codes"][1 - us]])), None
            if g["t"][:10] == today and now >= start:
                board, _ = cached("hokej_" + today, lambda: boards(today), 1)
                m = next((m for m in board or [] if m["codes"] == [a, b]), None)
            apply_board(g, us, m, base, start, now)
            if g["score"] and m["alias"] != "K":
                g["extra"] = True
        if g["score"]:
            x, y = g["score"]
            z = 45 * math.log(abs(x - y) + 1) / math.log(3) * ((x > y) - sig(.0031 * (p[a] - p[b])))
            p[a], p[b] = p[a] + z, p[b] - z


def race(p, need_a, need_b):
    """Šance vyhrát need_a dílů dřív než soupeř need_b, když jeden díl vyjde s šancí p."""
    return sum(math.comb(need_a + k - 1, k) * p ** need_a * (1 - p) ** k for k in range(need_b)) if need_a > 0 else 1


def unrace(target, n):
    lo, hi = .01, .99
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if race(mid, n, n) < target else (lo, mid)
    return lo


def darts_live(p, w, sets, legs):
    s = unrace(p, w)
    leg = unrace(s, 3)
    now_set = race(leg, max(0, 3 - legs[0]), max(0, 3 - legs[1])) if legs[1] < 3 else 0
    a, b = w - sets[0], w - sets[1]
    return now_set * race(s, a - 1, b) + (1 - now_set) * (race(s, a, b - 1) if b > 1 else 0)


def live_darts(ms, now):
    todo = [g for g in ms or [] if not g["score"] and g["p1"] and g["p2"]]
    for g in todo:
        g["ch"] = chance_darts(g.get("r1"), g.get("r2"))
    if not any(-15 < (now - dt.datetime.fromisoformat(g["t"])).total_seconds() / 60 < 8 * 60 for g in todo):
        return
    j, _ = cached("sipky_zive", lambda: get("https://live.darts-championship.com/live.json").json(), 1)
    for g in todo:
        m = ((j or {}).get("matches") or {}).get(g.get("id"))
        if not m or m.get("status") not in ("live", "completed"):
            continue
        done = [(z["player1WonLegs"], z["player2WonLegs"]) for z in m.get("sets") or []]
        sets = [sum(a >= 3 and a > b for a, b in done), sum(b >= 3 and b > a for a, b in done)]
        if m["status"] == "completed":
            if max(sets) == g["sets"]:
                g["score"] = sets
                st = m.get("stats") or {}
                av = [(st.get(k) or {}).get("threeDartAverage") for k in ("player1", "player2")]
                g["avg"] = av if all(av) else None
        elif max(sets) < g["sets"]:
            leg = m.get("liveLeg") or {}
            g["live"] = sets
            g["ch"] = percent(darts_live(g["ch"] / 100, g["sets"], sets, [min(2, leg.get(k) or 0) for k in ("player1Legs", "player2Legs")]))


# ---------- zprávy F1 (RSS webu F1sport.cz) ----------
TRH = re.compile(r"smlouv|kontrakt|podeps|podpis|podepíš|prodlouž|přestup|angaž|konč[íi](?!cí)|konec |odchá|odejde|odchod|opust|opouš|nahrad|nástup"
                 r"|vyhod|vyhaz|propust|jedná|nabíd|šéf|setrv|zůst|posil|míří|zamíř|přich[áa]z|potvrdil|oficiáln|sestav", re.I)
BALAST = re.compile(r"kvíz|statisti|galeri|zpátky v čase|v histori|hlášk|tabulk|pondělník|redaktorů|čtenářů|anket|rekord"
                    r"|podcast|soutěž|největších|rozlosov|demoliční|kurzy|hodnocení|pořadí monopostů|proč mají|program a výsledky|výsledky závodního|česká stopa|přehled", re.I)


# (název, adresa, True = celý web je o F1; jinak se berou jen titulky, které F1 jasně zmiňují)
ZDROJE = [("F1sport", "https://f1sport.auto.cz/rss", True), ("iDNES", "https://servis.idnes.cz/rss.aspx?c=formule", True), ("GPF1", "https://gpf1.cz/feed", True),
          ("Sport.cz", "https://www.sport.cz/rss", False), ("ČT sport", "https://sport.ceskatelevize.cz/rss", False),
          ("iDNES", "https://servis.idnes.cz/rss.aspx?c=motorsport", False)]
GOOGLE = ['MotoGP when:10d', 'Salač Moto2 when:30d', 'Moto2 when:21d', '"Formule 2" when:30d']      # český přehled Zpráv Google
WEBY = {"MotoGPsport.cz", "iDNES.cz", "ČT sport", "Sport.cz", "Motorkáři.cz", "TN.cz", "Aktuálně.cz", "Deník.cz", "České noviny", "Centrum.cz", "iSport.cz",
        "iROZHLAS", "Motohouse", "F1sport.cz", "Formule.cz", "GPF1.cz", "https://svetformule.cz/", "Vše o SPORTU", "Livesport"}
JE_F1 = re.compile(r"\bF1\b|formul[ei] 1|Verstappen|Hamilton|Leclerc|Antonelli|Piastri|Norris|Red Bull Racing|McLaren", re.I)
# velká novinka: hotová věc (podpis, odchod, nový šéf, trest...), ne názor nebo spekulace
VELKA = re.compile(r"podeps|podepís|prodlouž|přestup(uje|il)|bude (od příštího roku )?(jezdit|závodit)|míří .*do královské|oficiáln|potvrdil|potvrzen|přichází o|končí|skončil|odchází|odešel|opouští|opustil|vyhodil|propustil"
                   r"|nahradí|novým šéfem|nový šéf|nový pilot|novým pilotem|posil|diskvalif|zrušen|zemřel|vážn[áě] nehod|vstoupí do F1|mistrem světa", re.I)
NAZOR = re.compile(r"\?|\bby(ch)?\b|podle |naznač|spekul|údajně|možn|prý|říká|tvrdí|vzpomín|hodnotí|myslí|věří|chce|mohl|kdyby|přestáv", re.I)


def topic(t):
    """f2 = F2, Moto2 a všechno o Salačovi, motogp = MotoGP, jinak F1. Přestup z Moto2 do MotoGP patří k MotoGP."""
    if re.search(r"do královské|v královské", t):
        return "motogp"
    if re.search(r"Salač|\bČech\b.*MotoGP", t):
        return "f2"
    if re.search(r"MotoGP|Moto GP|M[aá]rquez|Bagnai|Quartarar|Bezzecchi|Ducati|Aprili|Trackhouse", t) and not re.search(r"Ferrari|\bF1\b", t):
        return "motogp"
    if re.search(r"Moto ?2|\bF2\b|[Ff]ormul\w+ 2\b", t) and not re.search(r"12\. tým", t):
        return "f2"
    return "f1"


def google_news():
    """Titulky o MotoGP, Moto2 a F2 jen z vybraných českých webů."""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    out = {}
    for q in GOOGLE:
        page = get("https://news.google.com/rss/search?" + urlencode({"q": q, "hl": "cs", "gl": "CZ", "ceid": "CZ:cs"}))
        for it in ET.fromstring(page.content).iter("item"):
            src, title = it.findtext("source") or "", " ".join(html.unescape(it.findtext("title") or "").replace("™", "").split())
            title = title.removesuffix(f" - {src}").strip()
            if src in WEBY and topic(title) != "f1" and not BALAST.search(title) and not MOTO_BALAST.search(title):
                out[title] = {"t": parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ).isoformat(), "title": title, "src": [src]}
    return list(out.values())


MOTO_BALAST = re.compile(r"Abraham|\bTV\b|sledovat|stream|galerie|epizod|shrnutí|vstupen|superbik|program |brad pitt|kurz", re.I)


def stems(t):
    return {w[:5].lower() for w in re.findall(r"\w{4,}", t) if w.lower() not in ("formule", "formuli", "sezony", "sezóny", "sezona")}


def news():
    """Titulky ze všech zdrojů. Stejná zpráva z více webů se spojí do jedné; víc webů = větší novinka."""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    raw = []
    for src, url, only in ZDROJE:
        try:
            for it in ET.fromstring(get(url).content).iter("item"):
                title = " ".join(html.unescape(it.findtext("title") or "").split())
                if not title or BALAST.search(title) or not only and not JE_F1.search(title) and topic(title) == "f1" or not it.findtext("pubDate"):
                    continue
                t = parsedate_to_datetime(it.findtext("pubDate"))
                t = t if t.tzinfo else t.replace(tzinfo=TZ)
                raw.append({"t": t.astimezone(TZ).isoformat(), "title": title, "src": [src]})
        except (requests.RequestException, ET.ParseError, ValueError, TypeError) as e:
            print(f"[zpravy {src}] {type(e).__name__}", file=sys.stderr)      # jeden mrtvý zdroj nevadí
    raw = [n for n in raw if topic(n["title"]) == "f1" or not MOTO_BALAST.search(n["title"])]
    raw += cached("zpravy_google", google_news, 30)[0] or []      # když Google vypadne, platí poslední stažené
    out = []
    for n in sorted(raw, key=lambda n: dt.datetime.fromisoformat(n["t"])):
        a, t = stems(n["title"]), dt.datetime.fromisoformat(n["t"])
        same = next((o for o in out if n["src"][0] not in o["src"] and abs((t - dt.datetime.fromisoformat(o["t"])).total_seconds()) < 36 * 3600
                     and len(a & stems(o["title"])) >= max(2, (.4 if topic(n["title"]) == "f1" else .3) * min(len(a), len(stems(o["title"]))))), None)
        if same:
            same["src"].append(n["src"][0])
        else:
            out.append(n)
    if not out:
        raise ValueError("žádné zprávy")
    for n in out:
        n["trh"] = bool(TRH.search(n["title"]))
        n["cat"] = topic(n["title"])
        n["big"] = bool(VELKA.search(n["title"])) and not NAZOR.search(n["title"])
    return sorted(out, key=lambda n: dt.datetime.fromisoformat(n["t"]), reverse=True)


# ---------- teplota doma (čidlo v displeji, přes export Živého obrazu) ----------
def epaper():
    """Údaje o displeji ze Živého obrazu. Klíč je jen v GitHub Secrets jako EXPORT_KEY, bez něj vrátí None."""
    key = os.environ.get("EXPORT_KEY", "").strip()
    if not key:
        return None
    try:
        j = get(f"https://out.zivyobraz.eu/?export_key={key}&epapers=json").json()
        rows = j.get("epapers", j) if isinstance(j, dict) else j
        for r in rows.values() if isinstance(rows, dict) else rows:
            if isinstance(r, dict) and r.get("temperature") not in (None, ""):
                return r
        print("[doma] export neobsahuje teplotu", file=sys.stderr)
    except Exception as e:                     # text chyby by obsahoval klíč, proto jen její druh
        print(f"[doma] {type(e).__name__}", file=sys.stderr)
    return None


def indoor():
    r = epaper()
    try:
        return float(str(r["temperature"]).replace(",", ".")) if r else None
    except ValueError:
        return None


# ---------- Rolex 24 At Daytona ----------
ET = ZoneInfo("America/New_York")
DAYTONA = {                                    # na další ročník stačí přepsat tenhle blok
    "rocnik": 65, "start": "2027-01-30T13:40", "konec": "2027-01-31T13:40", "testy": ("2027-01-23", "2027-01-24"),
    "program": [("2027-01-28T09:55", "Trénink 1"), ("2027-01-28T14:10", "Kvalifikace"), ("2027-01-28T18:15", "Trénink 2"),
                ("2027-01-29T11:05", "Trénink 3"), ("2027-01-30T13:40", "Start závodu"), ("2027-01-31T13:40", "Cíl")],
    "tridy": [("GTP", 9, "Porsche Penske"), ("LMP2", 14, "CrowdStrike"), ("GTD Pro", 15, "P. Miller BMW"), ("GTD", 23, "Winward Merc.")],
    "info": ["61 aut, okruh 5,73 km", "Verstappen: GTD Pro, č. 03", "zdarma na YouTube IMSA"]}


def et(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=ET).astimezone(TZ)


class AlKamel:
    """Malý klient veřejné živé časomíry livetiming.alkamelsystems.com (Meteor/DDP přes websocket)."""
    def __init__(self):
        import random, string, websocket
        from urllib.parse import urlparse
        proxy = urlparse(os.environ.get("HTTPS_PROXY", ""))
        opt = dict(http_proxy_host=proxy.hostname, http_proxy_port=proxy.port, proxy_type="http") if proxy.hostname else {}
        ca = os.environ.get("SSL_CERT_FILE")
        rid = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        self.ws = websocket.create_connection(f"wss://livetiming.alkamelsystems.com/sockjs/{random.randint(100, 999)}/{rid}/websocket",
                                              timeout=10, sslopt={"ca_certs": ca} if ca else {}, **opt)
        self.d, self.done, self.n = {}, set(), 0
        self.wait({"connected"})

    def send(self, m):
        self.ws.send(json.dumps([json.dumps(m)]))

    def wait(self, ids, limit=15):
        end = time.time() + limit
        while not ids <= self.done and time.time() < end:
            f = self.ws.recv()
            if f == "o":
                self.send({"msg": "connect", "version": "1", "support": ["1", "pre2", "pre1"]})
            for raw in json.loads(f[1:]) if f[:1] == "a" else []:
                m = json.loads(raw)
                kind = m.get("msg")
                if kind == "ping":
                    self.send({"msg": "pong", "id": m.get("id")})
                elif kind == "connected":
                    self.done.add("connected")
                elif kind == "ready":
                    self.done |= set(m["subs"])
                elif kind == "nosub":
                    self.done.add(m["id"])
                elif kind == "added":
                    self.d.setdefault(m["collection"], {})[m["id"]] = m.get("fields", {})
                elif kind == "changed":
                    doc = self.d.setdefault(m["collection"], {}).setdefault(m["id"], {})
                    for path, v in (m.get("fields") or {}).items():
                        *up, last = path.split(".")
                        o = doc
                        for k in up:
                            o = o.setdefault(k, {})
                        o[last] = v

    def sub(self, *what):
        ids = set()
        for name, params in what:
            self.n += 1
            ids.add(str(self.n))
            self.send({"msg": "sub", "id": str(self.n), "name": name, "params": params})
        self.wait(ids)

    def one(self, name):
        return next(iter(self.d.get(name, {}).values()), {})


def parse_race(entry, table, status, weather):
    """Tři nejlepší z každé třídy: kola, zastávky a kdo právě řídí."""
    classes = {}
    for r in table.values():
        if not isinstance(r, dict):
            continue
        c = (r.get("data") or "").split(";")
        if len(c) < 9 or not c[1].strip():
            continue
        e = entry.get(c[1].strip(), {})
        name = f"{(e.get('firstname') or ' ')[0]}. {e.get('lastname') or ''}".strip(". ") or "?"
        classes.setdefault(r.get("class") or e.get("class") or "?", []).append(
            {"num": c[1].strip(), "pos": int(c[3] or 999), "laps": int(c[4] or 0), "pits": int(c[5] or 0), "t": int(c[7] or 0),
             "box": c[8] == "BOX", "out": c[2] != "CLASSIFIED", "car": e.get("vehicle") or "", "driver": name, "total": r.get("elapsedTime") or 0})
    if not classes:
        raise ValueError("časomíra je prázdná")
    if not status.get("startTime"):
        raise ValueError("závod ještě neodstartoval")
    return {"classes": {k: sorted(v, key=lambda x: x["pos"])[:3] for k, v in classes.items()}, "flag": status.get("currentFlag"),
            "finished": bool(status.get("isFinished")), "start": status.get("startTime") or 0, "length": status.get("finalTime") or 86400,
            "stopped": status.get("stoppedSeconds") or 0, "air": weather.get("ambientTemperature")}


def daytona_race():
    a = AlKamel()
    try:
        a.sub(("livetimingFeed", ["imsa"]))
        a.sub(("sessionInfo", [a.one("feeds").get("sessions", [])]))
        s = next((x for x in a.d.get("session_info", {}).values() if x["info"].get("type") == "RACE"
                  and "WEATHERTECH" in (x["info"].get("champName") or "").upper()), None)
        if not s:
            raise ValueError("závod teď v časomíře není")
        a.sub(*((n, [s["session"]]) for n in ("entry", "sessionStatus", "standings", "weather")))
        return parse_race(a.one("session_entry").get("entry", {}), a.one("standings").get("standings", {}).get("standings", {}),
                          a.one("session_status").get("status", {}), a.one("weather").get("weather", {}))
    finally:
        a.ws.close()
