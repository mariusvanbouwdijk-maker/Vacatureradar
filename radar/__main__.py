"""Startpunt: python -m radar. Haalt alle bronnen op, zeeft, versleutelt en zet het resultaat klaar voor de website."""
import datetime as dt, hashlib, html, json, os, re, sys, traceback
import requests
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import mail, slot, tekst, zeef
from .bronnen import DETAIL, WIJZE
from .web import Geblokkeerd, Web

W = Path(__file__).resolve().parent.parent
UIT, VORIG = W / "uit", W / "vorig"
C, B, F = (json.loads((W / f).read_text("utf-8")) for f in ("instellingen.json", "bronnen.json", "vooruitblik.json"))
NU = dt.datetime.now(dt.timezone.utc)
VANDAAG = NU.date().isoformat()
TYPE = {"schaal": "Start-up of scale-up", "groot": "Groot defensiebedrijf", "kennis": "Kennisinstituut", "vitaal": "Bedrijf buiten defensie", "lokaal": "Regionale overheid", "cyber": "Cyberbedrijf"}
VERSIE = hashlib.sha1(b"".join((W / "radar" / f).read_bytes() for f in ("tekst.py", "zeef.py", "__main__.py"))).hexdigest()[:8]  # andere regels: alles opnieuw bekijken
DIENST = re.compile(r"\b(MIVD|AIVD)\b|Militaire Inlichtingen|Algemene Inlichtingen", re.I)
KORT = [("MIVD", r"MIVD|Militaire Inlichtingen"), ("AIVD", r"AIVD|Algemene Inlichtingen"), ("NCTV", r"NCTV|Terrorismebestrijding"), ("NCSC", r"NCSC|Cyber Security Centrum"),
        ("DICTU", r"DICTU"), ("RDI", r"RDI\b|Digitale Infrastructuur"), ("BZ", r"Buitenlandse Zaken"), ("KMar", r"Marechaussee"), ("KW", r"Kustwacht"), ("JenV", r"Justitie en Veiligheid"),
        ("IenW", r"Infrastructuur en Waterstaat"), ("DEF", r"Defensie|DEF-")]

RIJKSCODE = re.compile(r"-(DEF|KLU|KL|KM|KMAR|CZSK|CLAS|CLSK|DOSCO|DOSC|COMMIT|MIVD|AIVD|JFC|BS)(?:-20\d\d|\d{4})-\d+$")
KAMER = re.compile(r"kamer(?:brie|vra|stuk|deba)\w*|debat(?:ten)?\b|parlementa?ir\w*", re.I)
ONDERDEEL = {"KLU": "Luchtmacht, Defensie", "KL": "Landmacht, Defensie", "CLAS": "Landmacht, Defensie", "KM": "Marine, Defensie", "CZSK": "Marine, Defensie", "KMAR": "Koninklijke Marechaussee, Defensie", "DOSCO": "Defensie", "DOSC": "Defensie", "COMMIT": "Defensie", "DMO": "Defensie", "BS": "Defensie", "DEF": "Defensie"}


def dagen(iso, n):
    return (dt.date.fromisoformat(iso) + dt.timedelta(n)).isoformat()


def nr(u):
    return "v" + hashlib.sha1(u.split("?")[0].encode()).hexdigest()[:10]


def verwerk(b, v, c, w, cache):
    """Geeft (vacature, '') of (None, reden)."""
    rijk = b["type"] == "rijk"
    if b["type"] == "lokaal" and (code := RIJKSCODE.search(v["u"])):
        rijk = v["rijk"] = True
        v["org"] = v.get("org") or ONDERDEEL.get(code[1], "")
        o = c["overheid"]  # deze site heeft honderden functies: eerst op de titel zeven, dan pas openen
        if not re.search(o["titel_ja"] + r"|innovat|proje[ck]t|program|beleid|policy|stafofficier|\bJFC\b|\bDIA\b", v["t"], re.I):
            return None, "Overheid zonder strategie, inlichtingen of innovatie"
    if rijk and re.search(c["overheid"]["titel_nee"], v["t"], re.I) and not re.search("innovat", v["t"], re.I):
        return None, "ICT, techniek of ondersteuning bij de overheid"
    if v.get("sch") and v["sch"] not in c["schalen_ophalen"]:
        return None, "Andere salarisschaal"
    if not rijk and v.get("p") and not zeef.regio(v["p"], c["plaatsen_voorkeur"], c["plaatsen_dichtbij"]) and not re.search(r"\d+ (locations|locaties)|remote", v["p"], re.I):
        return None, "Buiten Europa"
    reden = titelreden(v, c, rijk)
    if reden:
        return None, reden
    dienst = bool(DIENST.search(v.get("org", "") + " " + v["u"]))
    if not rijk:
        th = zeef.thema(v["t"], "", False, c)
        if not th and not re.search(r"trainee", v["t"], re.I):
            return None, "Ander onderwerp"
    if v.get("streng", b.get("streng")):
        if not zeef.raak_buiten(v["t"], zeef.thema(v["t"], "", dienst, c)):
            return None, "Ander onderwerp"
    i, oud = nr(v["u"]), cache.get(nr(v["u"]))
    if oud and oud.get("ver") == c["_ver"] and oud.get("op", "") > dagen(VANDAAG, -7) and oud.get("t") == v["t"]:
        if oud.get("reden"):
            return None, oud["reden"]
        n = dict(oud["v"])
        for k in ("dl", "sal"):
            if v.get(k):
                n[k] = v[k]
        return n, ""
    if "html" not in v and b["via"] in DETAIL:
        v.update({k: x for k, x in DETAIL[b["via"]](w, b, v).items() if x})
    n, reden = maak(b, v, c, rijk, dienst, i)
    cache[i] = {"ver": c["_ver"], "op": VANDAAG, "t": v["t"], "reden": reden, "v": n}
    return n, reden


def beleid_raak(patroon, titel, rs):
    """Een beleidsbaan telt als de titel het zegt, of als de taakomschrijving er minstens twee keer verschillend over gaat."""
    if re.search(patroon + "|crisis", titel, re.I):
        return True
    rol = " ".join(tekst._blok(rs, tekst.ROL) or rs[:40])[:3500]
    return len({x.lower() for x in re.findall(patroon, rol, re.I)}) >= 2


def titelreden(v, c, rijk):
    """Bij de overheid heet een functie in schaal 10 of 11 soms ook senior, dan telt de schaal."""
    t = v["t"]
    if (rijk or v.get("rijk")) and v.get("sch") in c["schalen"]:
        t = re.sub(r"\b(?:senior|sr\.?)(?!\w)", "", t, flags=re.I)
    return zeef.titel_weg(t, c)


def maak(b, v, c, rijk, dienst, i):
    reden = titelreden(v, c, rijk)
    if reden:
        return None, reden
    rs = tekst.regels(v.get("html", ""))
    alles = " ".join(rs)
    q, eis = tekst.eisen(rs)
    if re.search(r"gebouw|flexibel|thuis|hybride", v.get("p", ""), re.I):
        v["p"] = b.get("plaats") or "Nederland"
    if v.get("dl", "") > dagen(VANDAAG, 365):  # sommige sites vullen een datum ver in de toekomst in
        v["dl"] = ""
    if any(x in v.get("p", "").lower() for x in c.get("plaatsen_weg", [])) and zeef.regio(v["p"], c["plaatsen_voorkeur"]) != "pref":
        return None, "Groningen of Zuid-Limburg"
    r = zeef.regio(v.get("p", ""), c["plaatsen_voorkeur"], c["plaatsen_dichtbij"]) or ("ver" if rijk or b["type"] == "lokaal" else "")
    if not r:
        return None, "Buiten Europa"
    if b["type"] == "lokaal":
        m = re.search(r"schaal\s*(\d{1,2})\b", alles, re.I)
        v["sch"] = int(m.group(1)) if m else 0
        if v["sch"] and v["sch"] not in c["schalen_ophalen"]:
            return None, "Andere salarisschaal"
    rijk = rijk or bool(v.get("rijk"))
    if v.get("streng", b.get("streng")):
        if r == "eu":
            return None, "Buiten Nederland"
        if not zeef.raak_buiten(v["t"], zeef.thema(v["t"], "", dienst, c)):
            return None, "Ander onderwerp"
    trainee = bool(re.search(r"trainee|graduate program", v["t"], re.I))
    th = zeef.thema(v["t"], alles if rijk and not v.get("streng") else "", dienst, c) or ("pa" if dienst and re.search("accountmanager", v["t"], re.I) else "intel" if dienst else "programma" if trainee else "")
    if not th and not rijk:
        return None, "Ander onderwerp"
    for g in c.get("titel_regels", []):
        if re.search(g["titel"], v["t"], re.I):
            th = g["naar"]
    afd, kam, beleidstitel = "", 0, re.search(r"beleid|policy", v["t"], re.I)
    ok_beleid = bool(beleidstitel) and beleid_raak(c["beleid_alleen_met"], v["t"], rs)
    if rijk:
        rol = " ".join(tekst._blok(rs, tekst.ROL) or rs[:40])[:5000]
        th, afd = zeef.overheid(v["t"], rol, alles, c["overheid"], ok_beleid)
        if not th:
            return None, "Overheid zonder strategie, inlichtingen of innovatie"
        kam = int(len(KAMER.findall(alles)) >= 2)
    elif (th == "beleid" or beleidstitel) and not ok_beleid:
        return None, "Beleid zonder link met operaties, inlichtingen of geopolitiek"
    if b["type"] == "cyber" and (th not in c["cyber_alleen"] or re.search(r"\bsales|account|threat|cyber|analyst", v["t"], re.I)):
        return None, "Cyberbedrijf, geen strategie, markt of product"
    taal = tekst.taal_te_ver(rs, eis or alles[:6000])
    if taal:
        return None, taal
    if re.search(r"detachering|gedetacheerd", v.get("ct", ""), re.I):
        return None, "Detachering"
    exp, jr, ex = tekst.ervaring(v["t"], eis, alles, v.get("sch", 0), c["max_jaren"])
    if exp == "teveel":
        return None, f"Vraagt {jr} jaar ervaring of meer"
    if r == "eu" and (c["onderwerpen"][th]["waarde"] < .6 or exp == "ruim"):
        return None, "Buiten Nederland en geen sterke match"
    ct_c, ct = tekst.contract(v.get("ct") or "") if v.get("ct") else (None, "")
    if ct_c is None:
        ct_c, ct = tekst.contract(alles)
    org = v.get("org") or b["naam"]
    kort = v.get("kort") or b["kort"]
    if rijk:
        kort = next((k for k, p in KORT if re.search(p, org + " " + v["u"], re.I)), "RO")
        org = kort if kort in ("MIVD", "AIVD", "NCTV", "NCSC", "DICTU") else org
    begin = tekst.start(alles)
    if begin and tekst.datum(begin) == v.get("dl"):
        begin = ""
    return {"id": i, "m": kort, "o": org, "ty": "Inlichtingendienst" if dienst else "Ministerie van Defensie" if rijk and re.search(r"Defensie|Marechaussee|Kustwacht|MINDEF", org, re.I) else "Overheid" if rijk else TYPE[b["type"]], "t": zeef.titel_net(v["t"]), "p": zeef.plaats_kort(v.get("p", "")) or "Niet genoemd", "r": r,
            "lane": zeef.baan(v["t"], th), "th": th, "exp": exp, "jr": jr, "ex": ex, "tech": tekst.technisch(eis or alles[:7000]), "sch": v.get("sch") or 0,
            "sal": v.get("sal") or tekst.salaris(alles), "h": v.get("h", ""), "c": ct_c, "ct": (v.get("ct") if rijk else "") or ct, "post": v["post"] if v.get("post", "") > dagen(VANDAAG, -400) else "", "dl": v.get("dl", ""),
            "start": begin, "tr": int(trainee), "afd": afd, "kam": kam, "u": v["u"], "s": tekst.samenvatting(rs), "q": q}, ""


def leesbaar(e):
    """Technische netwerkfouten in gewone taal."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    if code:
        return f"de site gaf een foutmelding ({code})"
    if isinstance(e, requests.Timeout):
        return "de site reageerde te traag"
    if isinstance(e, requests.RequestException):
        return "de site was even niet bereikbaar"
    return (str(e) or type(e).__name__)[:160]


def lees(b, c, cache):
    w, st = Web(), {"naam": b["naam"], "type": b["type"], "ok": False, "gelezen": 0, "past": 0, "melding": ""}
    uit, weg = [], []
    try:
        ruw = WIJZE[b["via"]](w, b, c)
        st["gelezen"] = len(ruw)
        if "_volgt" in b:
            st["volgt"] = b["_volgt"]
        mis = 0
        for v in ruw:
            try:
                n, reden = verwerk(b, v, c, w, cache)
            except (Geblokkeerd, Exception) as e:
                mis += 1
                if mis == 1:
                    st["melding"] = f"detail: {e}"[:140]
                if mis > 8:
                    raise RuntimeError("te veel vacatures zijn niet te openen")
                continue
            if n:
                uit.append(n)
            else:
                weg.append([v["t"][:110], v.get("org") or b["naam"], reden, v["u"]])
        st.update(ok=True, past=len(uit))
        if ruw and mis and mis >= len(ruw):
            raise RuntimeError("geen enkele vacature is te openen")
        if not ruw:
            st["melding"] = "geen vacatures gevonden"
    except Exception as e:
        st.update(ok=False, melding=leesbaar(e))
        if os.environ.get("RADAR_PROEF"):
            traceback.print_exc()
    return st, uit, weg


def naam_uit(u):
    t = re.sub(r"-(e|ewvn)?\d+$", "", u.rstrip("/").split("/")[-1]).replace("-", " ")
    t = re.sub(r"\bhbowo\b", "(hbo of wo)", re.sub(r"\bwo\b", "(wo)", re.sub(r"\bvwo\b", "(vwo)", t)))
    for a, b in (("inlichtingen en veiligheid", "Inlichtingen en Veiligheid"), ("inlichtingen veiligheid", "Inlichtingen en Veiligheid"), ("luchtmacht", "Luchtmacht"), ("marine", "Marine"), ("koninklijke", "Koninklijke"), ("defensity college", "Defensity College"), ("defensie", "Defensie"), (" kma", ""), (" kim", "")):
        t = t.replace(a, b)
    return t[:1].upper() + t[1:]


def paginatekst(h):
    """werkenbijdefensie.nl bouwt de pagina in de browser op; de tekst zelf zit als gegevens in de broncode."""
    stuk = max(re.findall(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', h), key=len, default="")
    t = html.unescape(json.loads(f'"{stuk}"', strict=False))
    return tekst.regels(t)


def vooruit(w, oud):
    """Werkt de data van programma's bij en volgt nieuwe functies en events van Defensie."""
    st = {"naam": "Vooruitblik en events", "type": "rijk", "ok": True, "gelezen": 0, "past": 0, "melding": ""}
    f = json.loads(json.dumps({k: F[k] for k in ("straks", "later", "events", "open_sollicitatie")}))
    dicht, regel, fout, overzicht = re.compile(F["dicht"], re.I), re.compile(F["regel"], re.I), [], []
    try:
        overzicht = tekst.regels(w.haal(F["overzicht_rijk"]).text)
        st["gelezen"] += 1
    except Exception:
        fout.append("traineeships van het Rijk")
    for x in f["straks"]:
        kop, volg = x.pop("kop", ""), x.pop("volg", False)
        if kop and overzicht:
            i = next((n for n, r in enumerate(overzicht) if kop.lower() in r.lower() and len(r) < 90), None)
            r = next((r for r in overzicht[i + 1:i + 4] if re.search("sollicit", r, re.I)), "") if i is not None else ""
            d = [tekst.datum(y) for y in re.findall(r"\d{1,2} [a-z]+ 20\d\d", r)]
            x["regel"] = r[:180]
            if len(d) == 2 and d[1] >= VANDAAG:
                x.update(vanaf=d[0], tot=d[1], wanneer=f"{int(d[0][8:])} {tekst.MND[int(d[0][5:7]) - 1]}", jaar=d[0][:4])
        if volg == "tekst":  # deze pagina zegt nergens los of hij open is, dus meldt de radar elke wijziging in de tekst
            vorig = next((y for y in (oud.get("vooruit") or {}).get("straks", []) if y["url"] == x["url"]), {})
            x.update({k: vorig[k] for k in ("merk", "gewijzigd", "regel") if k in vorig})
            try:
                t = paginatekst(w.haal(x["url"]).text)
                if len(" ".join(t)) < 300:
                    raise RuntimeError("geen tekst gevonden")
                st["gelezen"] += 1
                merk = hashlib.sha1(" ".join(t).encode()).hexdigest()[:12]
                x["gewijzigd"] = VANDAAG if vorig.get("merk") and vorig["merk"] != merk else vorig.get("gewijzigd", "")
                x["merk"], x["regel"] = merk, next((z[:180] for z in t if re.search(r"solliciteren is|sollicit\w+ (?:kan|tot|voor|vanaf)|inschrijv|infodag|vacature is|start(?:datum)? (?:van de )?opleiding", z, re.I)), "")
            except Exception:
                fout.append(x["titel"])
        elif volg:
            try:
                t = " ".join(tekst.regels(w.haal(x["url"]).text))
                st["gelezen"] += 1
                m = regel.search(t)
                x["regel"] = re.sub(r"\s+", " ", m.group(0)).strip(" •") + "." if m else ""
                x["open"] = bool(re.search(r"solliciteer (nu|direct)|nu solliciteren|apply now|schrijf je (nu )?in", t, re.I)) and not dicht.search(t)
            except Exception:
                fout.append(x["titel"])
    q, bekend = F["defensie"], {x["u"]: x["eerst"] for k in ("functies", "meer_events") for x in (oud.get("vooruit") or {}).get(k, [])}
    al = {e["url"] for e in f["events"]}
    for doel, lijst, ws in (("functies", "functies_lijst", "functies"), ("meer_events", "events_lijst", "events")):
        f[doel] = []
        try:
            for u in dict.fromkeys(re.findall(r"<loc>\s*([^<\s]+)", w.haal(q[lijst]).text)):
                st["gelezen"] += 1
                if any(re.search(x, u) for x in q[ws]) and not any(x in u for x in q["niet"]) and u not in al:
                    f[doel].append({"t": naam_uit(u), "u": u, "eerst": bekend.get(u) or (VANDAAG if bekend else "")})
            f[doel].sort(key=lambda x: x["t"])
            st["past"] += len(f[doel])
        except Exception:
            fout.append("functies van Defensie" if doel == "functies" else "events van Defensie")
            f[doel] = (oud.get("vooruit") or {}).get(doel, [])
    f["events"] = sorted((e for e in f["events"] if e["datum"] >= VANDAAG), key=lambda e: e["datum"])
    if fout:
        st.update(ok=False, melding="niet gelezen: " + ", ".join(fout))
    return st, f


def main():
    ww = (os.environ.get("RADAR_WACHTWOORD") or "").strip()
    proef = bool(os.environ.get("RADAR_PROEF"))
    UIT.mkdir(exist_ok=True)
    if ww and len(ww) < 12:
        sys.exit("RADAR_WACHTWOORD is te kort. Neem minstens 12 tekens, bijvoorbeeld vier losse woorden.")
    key = zout = None
    oud, cache = {"vac": [], "arch": []}, {}
    vs = {}
    if (VORIG / "status.json").exists():
        vs = json.loads((VORIG / "status.json").read_text())
    if ww:
        if (VORIG / "state.enc").exists():
            pak = json.loads((VORIG / "state.enc").read_text())
            zout = slot.un(pak["zout"])
            key = slot.sleutel(ww, zout)
            try:
                oud = slot.open_(pak, key)
                cache = slot.open_(json.loads((VORIG / "cache.enc").read_text()), key)
            except Exception:
                print("Vorige gegevens horen bij een ander wachtwoord. Alles begint opnieuw.")
                key = None
        if key is None:
            zout = os.urandom(16)
            key = slot.sleutel(ww, zout)
    c, mijn = json.loads(json.dumps(C)), {}
    if key and (VORIG / "mijn.enc").exists():
        try:
            m = mijn = slot.open_(json.loads((VORIG / "mijn.enc").read_text()), key)
            lijst = lambda k: [x.strip().lower() for x in str(((m.get("set") or {}).get(k) or {}).get("v") or "").split(",") if len(x.strip()) > 2]
            c["zoektermen_rijk"] += lijst("zoek")[:15]
            c["altijd"] = lijst("erbij")[:30]
        except Exception:
            pass
    c["_ver"] = VERSIE + hashlib.sha1(json.dumps(c, sort_keys=True).encode()).hexdigest()[:8]
    bs = [b for b in B["bronnen"] if b.get("aan", True) and b["via"] in WIJZE]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda b: lees(b, c, cache), bs))
    stv, vv = vooruit(Web(), oud)

    was = {v["id"]: v for v in oud["vac"]}
    eerste = {v["id"]: v.get("eerst") or VANDAAG for v in oud["vac"] + oud["arch"]}
    vorige = {s["naam"]: s for s in vs.get("bronnen", [])}
    vac, arch, weg, bron_van = {}, {v["id"]: v for v in oud["arch"]}, [], {}
    status = []
    for b, (st, uit, w2) in zip(bs, res):
        # een bron die eerst veel had en nu ineens leeg is, telt als kapot
        vor = vorige.get(st["naam"], {})
        if st["ok"] and not st["gelezen"] and "volgt" not in st and vor.get("gelezen", 0) >= 3:
            st.update(ok=False, melding="ineens leeg, waarschijnlijk is de site veranderd")
        st["goed_op"] = NU.isoformat(timespec="minutes") if st["ok"] else vor.get("goed_op", "")
        for v in uit:
            v["bron"] = b["naam"]
            # bij de allereerste ronde is niet alles nieuw, dan telt de plaatsingsdatum
            v["eerst"] = eerste.get(v["id"]) or (NU.isoformat(timespec="minutes") if oud["vac"] else v["post"] or dagen(VANDAAG, -30))
            vac.setdefault(v["id"], v)
        if not st["ok"]:
            for v in was.values():
                if v.get("bron") == b["naam"]:
                    vac.setdefault(v["id"], v)
            st["gelezen"] = vor.get("gelezen", 0)
        weg += w2
        status.append(st)
    stv["goed_op"] = NU.isoformat(timespec="minutes") if stv["ok"] else vorige.get(stv["naam"], {}).get("goed_op", "")
    status.append(stv)
    # dubbele: zelfde titel en werkgever op meerdere plaatsen
    zien, los, codes, verzamel = {}, [], set(), {b["naam"] for b in B["bronnen"] if b.get("verzamel")}  # liever de werkgever zelf dan een verzamelsite
    for v in sorted(vac.values(), key=lambda v: (v["bron"] in verzamel, v["bron"] != "Rijksoverheid", {"ams": 0, "pref": 1, "ver": 2, "eu": 3}[v["r"]])):
        k = (v["o"].lower(), re.sub(r"\W+", "", v["t"].lower()), v["sch"]) + ((v["p"], v["dl"]) if v["sch"] else ())
        m = re.search(r"-([A-Z]{2,6}(?:-20\d\d|\d{4})-\d+)$", v["u"])  # dezelfde vacature staat op meer overheidssites
        if k in zien or m and m.group(1) in codes:
            continue
        if m:
            codes.add(m.group(1))
        zien[k] = v
        if v["dl"] and v["dl"] < VANDAAG:
            arch.setdefault(v["id"], {**v, "dicht": v["dl"]})
            continue
        arch.pop(v["id"], None)
        los.append(v)
    # alleen wat echt van de site af is telt als gesloten, niet wat door een strengere zeef afvalt
    af, actief = {nr(x[3]) for x in weg}, {b["naam"]: b for b in bs}
    for i, v in was.items():
        b = actief.get(v.get("bron"))
        if i not in vac and i not in arch and i not in af and b and not (b["via"] == "kaart" and b.get("link") and not re.search(b["link"], v["u"])):
            arch[i] = {**v, "dicht": VANDAAG}
    # van de inlichtingendiensten blijft niets in het archief staan
    grens = dagen(VANDAAG, -120)
    arch = [{k: v.get(k) for k in ("id", "t", "o", "ty", "u", "dicht", "eerst", "th", "p")} for v in arch.values() if v.get("dicht", VANDAAG) >= grens and v["ty"] != "Inlichtingendienst"]
    tel = {}
    for t, o, r, u in weg:
        tel[r] = tel.get(r, 0) + 1
    # wat net afviel, zodat je kunt zien of de zeef te streng is
    uniek = {(x[0].lower(), x[1]): x for x in weg if x[2] not in ("Techniek", "HR, finance of administratie", "Buiten Europa", "Andere salarisschaal", "Stage of bijbaan", "Te senior")}
    bijna = sorted(uniek.values(), key=lambda x: (x[2] == "Ander onderwerp", x[1]))[:120]
    staat = {"v": 1, "tijd": NU.isoformat(timespec="minutes"), "vac": los, "arch": arch, "weg": sorted(tel.items(), key=lambda x: -x[1]), "bijna": bijna,
             "bronnen": status, "vooruit": vv, "zelf": [[b["naam"], b["zelf"]] for b in B["bronnen"] if b.get("zelf")], "std": {k: C[k] for k in ("gewichten", "schalen", "buitenland_vanaf", "aftrek_techniek", "bonus_traineeship", "start", "buitenland_aftrek", "buitenland_max", "aftrek_vk", "zware_functies", "bonus_afdeling", "werkgever_waarde", "ervaring_waarde")},
             "onderwerpen": {k: [o["naam"], o["waarde"]] for k, o in C["onderwerpen"].items()}, "repo": os.environ.get("GITHUB_REPOSITORY", "")}
    tok = (os.environ.get("RADAR_TOKEN") or "").strip()
    if tok:
        staat["token"] = tok
    pub = {"tijd": staat["tijd"], "klaar": bool(key), "aantal": len(los), "bronnen": status, "synchroon": bool(tok)}
    (UIT / "status.json").write_text(json.dumps(pub, ensure_ascii=False, indent=1))
    if key:
        cache = {k: v for k, v in cache.items() if v.get("op", "") > dagen(VANDAAG, -30)}
        (UIT / "state.enc").write_text(json.dumps(slot.dicht(staat, key, zout)))
        (UIT / "cache.enc").write_text(json.dumps(slot.dicht(cache, key, zout)))
    if C.get("mail_publiek"):
        eigenaar, _, repo = staat["repo"].partition("/")
        week = mail.maak(los, vv, C, mijn, NU, f"https://{eigenaar.lower()}.github.io/{repo}/")
        (UIT / "weekmail.enc").write_text(json.dumps(mail.verzegel(week, C["mail_publiek"])))
    if proef:
        staat.pop("token", None)
        (UIT / "proef.json").write_text(json.dumps({**staat, "alle_weg": weg}, ensure_ascii=False, indent=1))
    for s in status:
        print(("goed " if s["ok"] else "FOUT ") + f"{s['naam']:24} gelezen {s['gelezen']:5}  past {s['past']:3}  {s['melding']}")
    print("Vacatures:", len(los))


if __name__ == "__main__":
    main()
