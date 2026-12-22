"""Maakt de weekmail: de tien beste vacatures, nieuwe eerst. De mail gaat versleuteld mee, alleen de geheime sleutel opent hem.

Openen:  MAIL_SLEUTEL=... python -m radar.mail weekmail.enc
"""
import base64, datetime as dt, html, json, os, sys
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MND = "januari februari maart april mei juni juli augustus september oktober november december".split()
AANTAL, GOED, MIN = 10, 70, 50
b64, un = lambda b: base64.b64encode(b).decode(), base64.b64decode
datum = lambda s: f"{int(s[8:10])} {MND[int(s[5:7]) - 1]}"
mv = lambda n, een, meer: f"{n} {een if n == 1 else meer}"


def _sleutel(gedeeld):
    return HKDF(hashes.SHA256(), 32, None, b"weekmail").derive(gedeeld)


def verzegel(obj, publiek):
    """Iedereen kan met de publieke sleutel iets dichtdoen, openen kan alleen met de geheime."""
    e, iv = X25519PrivateKey.generate(), os.urandom(12)
    k = _sleutel(e.exchange(X25519PublicKey.from_public_bytes(un(publiek))))
    return {"v": 1, "van": b64(e.public_key().public_bytes_raw()), "iv": b64(iv), "data": b64(AESGCM(k).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), None))}


def openen(pak, geheim):
    k = _sleutel(X25519PrivateKey.from_private_bytes(un(geheim)).exchange(X25519PublicKey.from_public_bytes(un(pak["van"]))))
    return json.loads(AESGCM(k).decrypt(un(pak["iv"]), un(pak["data"]), None))


class Weging:
    """Dezelfde puntentelling als op de site (functie score in app.js). tests/test_site.py controleert dat ze gelijk blijven."""
    def __init__(self, c, mijn=None):
        self.c, self.eigen = c, {k: x.get("v") for k, x in ((mijn or {}).get("set") or {}).items() if isinstance(x, dict)}

    def g(self, k, standaard):
        return standaard if self.eigen.get(k) is None else self.eigen[k]

    def woorden(self, k):
        return [x.strip().lower() for x in str(self.g(k, "")).split(",") if len(x.strip()) > 1]

    def start_past(self, v):
        d = (v.get("start") or "").split()
        maanden = MND + "january february march april may june july august september october november december".split()
        if len(d) < 2 or d[-2] not in maanden or not d[-1].isdigit():
            return False
        s = f"{d[-1]}-{maanden.index(d[-2]) % 12 + 1:02d}"
        return self.c["start"][0] <= s <= self.c["start"][1]

    def score(self, v):
        c, g = self.c, self.g
        w = {k: float(g("w." + k, n)) for k, n in c["gewichten"].items()}
        naam = (v["t"] + " " + v["o"]).lower()
        p = w["th"] * float(g("th." + v["th"], c["onderwerpen"].get(v["th"], {}).get("waarde", 0))) + w["e"] * float(g("ty." + v["ty"], c["werkgever_waarde"].get(v["ty"], .5))) + w["x"] * c["ervaring_waarde"][v["exp"]]
        p += w["r"] * {"ams": 1, "pref": .75, "ver": .5}.get(v["r"], .2) + w["p"] * (1 if v["lane"] == "mens" else .4) + w["c"] * {1: 1, 0: 0}.get(v["c"], .5)
        n = p / (sum(w.values()) or 1) * 100
        n -= float(g("tech", c["aftrek_techniek"])) if v.get("tech") else 0
        n += float(g("trainee", c["bonus_traineeship"])) if v.get("tr") else 0
        n += float(g("afd", c["bonus_afdeling"])) if v.get("afd") else 0
        n += 5 if self.start_past(v) else 0
        n += 8 if any(x in naam for x in self.woorden("plus")) else 0
        n -= float(g("euaf", c["buitenland_aftrek"])) if v["r"] == "eu" else 0
        n -= float(g("vk", c["aftrek_vk"])) if v["p"].lower() == "londen" or v["p"].lower().endswith("verenigd koninkrijk") else 0
        return max(0, min(100, int(n + .5) if n > 0 else 0))

    def toon(self, v):
        """Alleen Nederland: op reis wil je geen ruis. Wat op de site verborgen is, staat ook niet in de mail."""
        naam, zwaar = (v["t"] + " " + v["o"]).lower(), self.g("zwaar", self.c["zware_functies"])
        if v["r"] == "eu" or v["ty"] == "Inlichtingendienst" or self.g("uit." + v["o"], False) or any(x in naam for x in self.woorden("woord")):
            return False
        if v["sch"] and not self.g(f"sch.{v['sch']}", v["sch"] in self.c["schalen"]):
            return False
        return v["exp"] not in ("boven", "ruim") or zwaar == "alles" or zwaar == "privaat" and v["ty"] in ("Start-up of scale-up", "Groot defensiebedrijf")


def maak(vac, vooruit, c, mijn, nu, site):
    w, m = Weging(c, mijn), (mijn or {}).get("m") or {}
    vandaag, grens = nu.date().isoformat(), (nu - dt.timedelta(days=7)).date().isoformat()
    ok = sorted(((w.score(v), v) for v in vac if w.toon(v) and not (m.get(v["id"]) or {}).get("g") and not (v["dl"] and v["dl"] < vandaag)), key=lambda x: (-x[0], x[1]["t"]))
    nieuw = [x for x in ok if x[1]["eerst"][:10] >= grens]
    top = [x for x in nieuw if x[0] >= MIN][:AANTAL]
    rest = [x for x in ok if x not in nieuw and x[0] >= GOED][:AANTAL - len(top)]
    kop = f"{mv(len(nieuw), 'nieuwe vacature', 'nieuwe vacatures')} van de afgelopen week" if nieuw else "Geen nieuwe vacatures de afgelopen week"
    e, tekst = html.escape, [kop, ""]

    def regel(n, v):
        kort = v["s"] if len(v["s"]) < 140 else v["s"][:139].rsplit(" ", 1)[0].rstrip(" ,.;:") + "..."
        dl = f"Sluit {datum(v['dl'])}" if v["dl"] else ""
        haast = dl and (dt.date.fromisoformat(v["dl"]) - nu.date()).days <= 7
        feit = [f"Score {n}", v["sal"], dl]
        plek = v["o"] + (f", {v['p']}" if v["p"] not in ("", "Niet genoemd", v["o"]) else "")
        tekst.extend([f"{v['t']}, {plek}", ". ".join(x for x in feit if x) + ".", *([kort] if kort else []), v["u"], ""])
        feit = ". ".join(f'<b style="color:#a3271b">{e(x)}</b>' if x == dl and haast else e(x) for x in feit if x)
        return f'<p style="margin:0 0 18px"><a href="{e(v["u"])}" style="color:#004225;font-size:16px"><b>{e(v["t"])}</b></a><br>{e(plek)}<br>{feit}.{f'<br><span style="color:#466053">{e(kort)}</span>' if kort else ""}</p>'

    h = [f'<div style="font-family:Arial,sans-serif;font-size:14px;line-height:1.5;color:#082115;max-width:600px"><h1 style="font-size:22px;color:#004ba8">{kop}</h1>']
    h += [regel(n, v) for n, v in top]
    if len(nieuw) > len(top):
        meer = f"{'Nog ' if top else ''}{len(nieuw) - len(top)} nieuwe {'past' if len(nieuw) - len(top) == 1 else 'passen'} minder goed, die {'staat' if len(nieuw) - len(top) == 1 else 'staan'} op de site."
        h.append(f"<p>{meer}</p>")
        tekst += [meer, ""]
    if rest:
        h.append('<h2 style="font-size:18px;color:#004ba8">Nog open en past goed</h2>')
        tekst += ["Nog open en past goed", ""]
        h += [regel(n, v) for n, v in rest]
    let_op = []
    for x in vooruit.get("straks", []):
        if x.get("open"):
            let_op.append((f"{x['titel']} staat nu open", x["url"]))
        elif x.get("gewijzigd", "") >= grens:
            let_op.append((f"De pagina van {x['titel']} is aangepast", x["url"]))
        elif x.get("vanaf") and 0 <= (dt.date.fromisoformat(x["vanaf"]) - nu.date()).days <= 14:
            let_op.append((f"{x['titel']} opent rond {datum(x['vanaf'])}", x["url"]))
    if let_op:
        h.append('<h2 style="font-size:18px;color:#004ba8">Programma\'s</h2>' + "".join(f'<p style="margin:0 0 10px"><a href="{e(u)}" style="color:#004225">{e(t)}</a></p>' for t, u in let_op))
        tekst += ["Programma's", ""] + [f"{t}: {u}" for t, u in let_op] + [""]
    voet = f"Bijgewerkt op {datum(vandaag)}. De hele lijst staat op de site."
    h.append(f'<p style="color:#466053;border-top:1px solid #d3e2d9;padding-top:12px">{voet} <a href="{e(site)}" style="color:#004225">Open Commandocentrum</a></p></div>')
    tekst += [voet, site]
    return {"onderwerp": f"Commandocentrum: {kop[0].lower() + kop[1:]}", "html": "\n".join(h), "tekst": "\n".join(tekst), "tijd": nu.isoformat(timespec="minutes"), "nieuw": len(nieuw), "getoond": len(top) + len(rest)}


if __name__ == "__main__":
    pak = json.loads(open(sys.argv[1], encoding="utf-8").read())
    m = openen(pak, os.environ["MAIL_SLEUTEL"])
    for k in ("tijd", "onderwerp", "html", "tekst"):
        print(f"===== {k}\n{m[k]}")
