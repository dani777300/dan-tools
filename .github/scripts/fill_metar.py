"""Aggiunge allo storico il METAR della destinazione all'ora dell'atterraggio.

Per ogni volo senza METAR, chiede ad aviationweather.gov i METAR/SPECI delle
3 ore precedenti l'atterraggio e salva l'ultimo emesso prima del contatto.
"""
import datetime
import json
import time
import urllib.parse
import urllib.request

PATH = "ofp-tracker/flights.json"
data = json.load(open(PATH, encoding="utf-8"))
now = time.time()
changed = False

for f in data:
    if f.get("metar") or f.get("metar_status") == "nd" or not f.get("land") or not f.get("dest"):
        continue
    land = f["land"] / 1000
    if now - land > 30 * 86400 or now - land < 300:
        continue  # oltre i 30 giorni di archivio, o atterrato da meno di 5 minuti
    end = datetime.datetime.fromtimestamp(land + 60, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = urllib.parse.urlencode({"ids": f["dest"], "format": "json", "hours": 3, "date": end})
    req = urllib.request.Request("https://aviationweather.gov/api/data/metar?" + q,
                                 headers={"User-Agent": "dan-tools-ofp-tracker"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            obs = json.loads(body) if r.status == 200 and body.strip() else []
    except Exception as e:  # rete o servizio giù: si riprova al prossimo giro
        print("errore", f["dest"], e)
        continue
    obs = [o for o in obs if o.get("obsTime") and o["obsTime"] <= land + 60]
    if obs:
        o = max(obs, key=lambda o: o["obsTime"])
        f["metar"] = o.get("rawOb", "")
        f["metar_time"] = int(o["obsTime"]) * 1000
        f["metar_age"] = max(0, round((land - o["obsTime"]) / 60))
        print(f["dest"], f["metar"])
    elif now - land > 3 * 3600:
        f["metar_status"] = "nd"
        print(f["dest"], "nessun METAR disponibile")
    else:
        continue
    changed = True

if changed:
    with open(PATH, "w", encoding="utf-8") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in data) + "\n]\n")
print("aggiornato" if changed else "niente da fare")
