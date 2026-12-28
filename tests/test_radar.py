"""Test het script zonder internet: versleutelen, archiveren, kapotte bronnen, eigen keuzes. Gebruik: python tests/test_radar.py"""
import json, os, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import radar.__main__ as m
from radar import mail, slot, tekst, zeef
T = Path(tempfile.mkdtemp()); m.UIT, m.VORIG = T / "uit", T / "vorig"; m.VORIG.mkdir()
m.B = {"bronnen": [{"naam": n, "type": t, "kort": n[0], "via": "nep"} for n, t in (("Alfa", "schaal"), ("Beta", "groot"), ("Gamma", "rijk"))]}
HTML = "<h2>The role</h2><p>As our Project Manager you will coordinate defence projects with customers and partners across Europe every day.</p><h2>Requirements</h2><ul><li>2-4 years of experience in projects</li><li>Bachelor degree in business or political science</li></ul>"
PAG = {"Alfa": [{"t": "Project Manager (m/f/d)", "p": "Delft, Netherlands", "u": "https://a/1", "html": HTML, "post": m.VANDAAG}, {"t": "Senior Engineer", "p": "Delft", "u": "https://a/2", "html": ""}, {"t": "Mission Lead Operations", "p": "Utrecht", "u": "https://a/3", "html": HTML}],
       "Beta": [{"t": "Public Affairs Officer", "p": "Den Haag", "u": "https://b/1", "html": HTML}, {"t": "Project Manager", "p": "Austin, Texas", "u": "https://b/2", "html": HTML}, {"t": "Programme Manager", "p": "Berlin", "u": "https://b/3", "html": HTML.replace("2-4", "10+")}],
       "Gamma": [{"t": "Medewerker wegingsnotities", "p": "Frederikkazerne", "u": "https://g/x-MIVD-2026-1", "org": "Ministerie van Defensie, MIVD", "sch": 10, "html": HTML}, {"t": "Beleidsadviseur", "p": "Den Haag", "u": "https://g/y", "org": "Ministerie van Defensie", "sch": 13, "html": HTML}]}
m.WIJZE["nep"] = lambda w, b, c: [dict(x) for x in PAG[b["naam"]]] if PAG[b["naam"]] is not None else 1 / 0
m.vooruit = lambda w, oud: ({"naam": "Vooruitblik en events", "ok": True, "gelezen": 1, "past": 0, "melding": "", "type": "rijk"}, {"straks": [], "later": [], "events": [], "open_sollicitatie": []})
def ronde(ww="een lang wachtwoord hier"):
    os.environ["RADAR_WACHTWOORD"], os.environ["RADAR_TOKEN"] = ww, "geheimtoken"
    m.main(); r = (m.UIT / "state.enc").read_text(); p = json.loads(r)
    for f in m.UIT.iterdir(): assert "geheimtoken" not in f.read_text() and "wegingsnotities" not in f.read_text().lower(), f"leesbaar in {f.name}"
    for f in m.UIT.iterdir(): shutil.copy(f, m.VORIG / f.name)
    return slot.open_(p, slot.sleutel(ww, slot.un(p["zout"]))), p
s, p1 = ronde(); t = {v["t"]: v for v in s["vac"]}
assert set(t) == {"Project Manager", "Public Affairs Officer", "Medewerker wegingsnotities"}, set(t)
assert t["Project Manager"]["exp"] == "laag" and t["Project Manager"]["ex"] == "Vraagt 2 tot 4 jaar" and t["Project Manager"]["r"] == "pref" and s["token"] == "geheimtoken"
assert t["Medewerker wegingsnotities"]["ty"] == "Inlichtingendienst" and t["Medewerker wegingsnotities"]["th"] == "intel"
k = slot.sleutel("een lang wachtwoord hier", slot.un(p1["zout"]))
(m.VORIG / "mijn.enc").write_text(json.dumps(slot.dicht({"set": {"erbij": {"v": "mission lead operations", "t": 1}, "zoek": {"v": "ondermijning", "t": 1}}}, k, slot.un(p1["zout"]))))
PAG["Alfa"] = PAG["Alfa"][1:]; PAG["Gamma"] = PAG["Gamma"][1:]; PAG["Beta"].append({"t": "Crisis Manager", "p": "Rotterdam", "u": "https://b/9", "html": HTML})
s, p2 = ronde(); t = {v["t"]: v for v in s["vac"]}
assert p1["zout"] == p2["zout"], "zout moet gelijk blijven, anders klopt de onthouden sleutel niet"
assert "Mission Lead Operations" in t and "Crisis Manager" in t and "T" in t["Crisis Manager"]["eerst"], t.keys()
assert [v["t"] for v in s["arch"]] == ["Project Manager"], "dienst hoort niet in het archief"
TR, m.C = m.C, {**m.C, "titel_weg": {**m.C["titel_weg"], "Test": ["public affairs"]}}
s, _ = ronde(); assert "Public Affairs Officer" not in {v["t"] for v in s["vac"]} and [v["t"] for v in s["arch"]] == ["Project Manager"], "strengere zeef is niet hetzelfde als gesloten"
m.C = TR; ronde()
PAG["Beta"] = None; s, _ = ronde(); t = {v["t"] for v in s["vac"]}
assert {"Public Affairs Officer", "Crisis Manager"} <= t and [b["naam"] for b in s["bronnen"] if not b["ok"]] == ["Beta"], "kapotte bron moet zijn vacatures houden"
PAG["Beta"] = []; s, _ = ronde(); assert not next(b for b in s["bronnen"] if b["naam"] == "Beta")["ok"], "ineens leeg telt als kapot"
s, p3 = ronde("een heel ander wachtwoord"); assert p3["zout"] != p1["zout"]
os.environ["RADAR_WACHTWOORD"] = "kort"
try: m.main(); raise AssertionError("te kort wachtwoord geaccepteerd")
except SystemExit: pass
for x, y in (("5+ years in radar", 5), ("minimaal twee jaar werkervaring", 2), ("de afgelopen 8 jaar in Nederland gewoond", None)): assert (tekst.jaren(x, True) or [None])[0] == y, x
assert tekst.taal_te_ver([], "Fluent English and German") and not tekst.taal_te_ver([], "Fluent English, German is a plus")
for x, y in (("The Netherlands", "Nederland"), ("Amsterdam Netherlands", "Amsterdam"), ("The Hague, Netherlands", "Den Haag"), ("Berlin; Munich", "Berlijn of München")): assert zeef.plaats_kort(x) == y, (x, zeef.plaats_kort(x))
assert zeef.regio("Berlin, Germany", ["delft"]) == "eu" and zeef.regio("Austin, TX", ["delft"]) == ""
from radar import bronnen
C = json.loads((m.W / "instellingen.json").read_text("utf-8"))
class Nep:
    P = {"https://k/s.xml": "<sitemapindex><loc>https://k/a.xml</loc></sitemapindex>", "https://k/a.xml": "<loc>https://k/job/Rotterdam-Crisis-Manager-ZH-3072-AP/136/</loc><loc>https://k/over-ons</loc><loc>https://k/job/adviseur-crisisbeheersing-DEF-2026-12</loc>"}
    def haal(self, u, **k): return type("A", (), {"text": self.P[u]})()
r = bronnen.kaart(Nep(), {"url": "https://k/s.xml", "link": "/job/", "verzamel": True}, C)
assert [x["t"] for x in r] == ["Rotterdam Crisis Manager", "adviseur crisisbeheersing"] and r[1]["streng"] is False, r
for t, ja in (("Adviseur crisisbeheersing", 1), ("Beleidsadviseur parkeren", 0), ("Marketing Intelligence Analyst", 0), ("Geopolitical Risk Analyst", 1), ("Partnerships Manager", 0), ("Adviseur openbare orde en veiligheid", 1), ("Information Security Officer", 1), ("Projectleider riolering", 0)):
    assert zeef.raak_buiten(t, zeef.thema(t, "", False, C)) == bool(ja), t
def past(titel, soort, u, org="", html=HTML):
    return m.maak({"naam": "Proef", "type": soort, "kort": "P", "via": "nep"}, {"t": titel, "p": "Den Haag", "u": u, "org": org, "html": html}, C, soort == "rijk", False, "x")
def tekst_(rol): return HTML.replace("As our Project Manager you will coordinate defence projects with customers and partners across Europe every day.", rol)
DIA = tekst_("Je gaat aan de slag bij de Directie Internationale Aangelegenheden en werkt aan de samenwerking met bondgenoten. Je schrijft Kamerbrieven en bereidt debatten voor.")
OEF = tekst_("Je leidt een project voor de gereedstelling van eenheden en organiseert oefeningen in Nederland en daarbuiten.")
VAN = tekst_("Je werkt aan gebouwen. Je stemt af met onder andere de Directie Militaire Strategie en de Directie Internationale Aangelegenheden.")
D, J = "Ministerie van Defensie", "Ministerie van Justitie en Veiligheid"
for titel, org, html, th, afd in (("Beleidsmedewerker NAVO", D, HTML, "beleid", ""), ("Beleidsmedewerker Afrika", D, DIA, "beleid", "Internationale Aangelegenheden"), ("Medewerker plannen", D, DIA, "strategie", "Internationale Aangelegenheden"),
                                  ("Strategisch adviseur vastgoed", D, HTML, None, ""), ("Inlichtingenanalist", D, HTML, "intel", ""), ("Analist data en cyber", D, HTML, None, ""), ("Innovatiemanager", D, HTML, "programma", ""),
                                  ("Projectleider oefeningen", D, OEF, "programma", ""), ("Projectleider huisvesting", D, VAN, None, ""), ("Security Adviseur", D, HTML, None, "")):
    n, reden = past(titel, "rijk", "https://x/" + titel.replace(" ", "-"), org, html)
    assert (n and n["th"]) == th and (not n or n["afd"] == afd), (titel, reden, n and (n["th"], n["afd"]))
assert past("Beleidsmedewerker Afrika", "rijk", "https://x/k", D, DIA)[0]["kam"] == 1
n = {"naam": "P", "type": "rijk", "kort": "P", "via": "nep"}
for sch, ja in ((11, 1), (12, 0)): assert bool(m.maak(n, {"t": "Sr. Adviseur Militaire Strategie", "p": "Den Haag", "u": "https://x/s", "org": D, "sch": sch, "html": HTML}, C, True, False, "x")[0]) == bool(ja), sch
for titel, soort, ja in (("Business Developer", "schaal", 1), ("Account Manager Defence", "schaal", 1), ("Commercial Manager", "groot", 1), ("Sales Director", "schaal", 0), ("Sales Engineer", "schaal", 0), ("Founder's Associate", "schaal", 1),
                         ("Business Developer", "cyber", 1), ("Account Manager", "cyber", 0), ("Information Security Officer", "cyber", 0), ("Threat Intelligence Analyst", "cyber", 0), ("Product Manager", "cyber", 1)):
    assert bool(past(titel, soort, "https://x/" + titel)[0]) == bool(ja), (titel, soort, past(titel, soort, "https://x/q")[1])
b = {"naam": "Proef", "type": "schaal", "kort": "P", "via": "nep"}
assert [(m.maak(b, {"t": "Business Developer", "p": p, "u": "https://x/" + p, "html": HTML}, C, False, False, "x")[0] or {}).get("r") for p in ("Amsterdam", "Delft", "Eindhoven, Netherlands", "Groningen, Netherlands", "Maastricht, Netherlands", "Groningen or Amsterdam")] == ["ams", "pref", "ver", None, None, "ams"]
assert tekst.ervaring("Manager", "Minimaal 3 jaar werkervaring", "")[0] == "drie" and tekst.ervaring("Manager", "Minimaal 4 jaar werkervaring", "")[0] == "boven"
bronnen.WIJZE["nep2"] = lambda w, b, c: [{"t": "Business Developer", "p": p, "u": f"https://{b['code']}/{i}", "html": HTML} for i, p in enumerate(("Austin, TX", "The Hague, Netherlands", "Berlin"))] if b["code"] != "stuk" else 1 / 0
VL = {"naam": "Lijst", "type": "schaal", "kort": "L", "via": "volglijst", "lijst": {"nep2": {"Bedrijf Een": "een", "Bedrijf Twee": "twee", "Bedrijf Drie": "stuk"}}}
r = bronnen.volglijst(None, VL, C)
assert [(x["org"], x["p"]) for x in r] == [("Bedrijf Een", "The Hague, Netherlands"), ("Bedrijf Twee", "The Hague, Netherlands")] and VL["_volgt"] == 2 and VL["_mis"] == ["Bedrijf Drie"], r
n = m.maak(VL, r[0], C, False, False, "x")[0]; assert n["o"] == "Bedrijf Een" and n["p"] == "Den Haag" and n["m"] == "BE", n
assert m.paginatekst('<script>{"menu":{"description":"kort"},"description":"\\u003Cp\\u003ESolliciteren is \\u0022nu\\u0022 mogelijk\\u003C\\/p\\u003E"}</script>') == ['Solliciteren is "nu" mogelijk']
LOS = """<html><body><h2>Careers</h2><h3>Join the team!</h3><div class="laag"><span>Business Developer (Full-Time)</span></div><p>Delft</p><ul><li>Experience as project manager</li></ul>
<div><a href="#">Senior Web Developer / Front-End Engineer</a></div><p>The project manager reports to the board.</p><div>Open Application Manager</div><footer><p>Office Manager</p></footer></body></html>"""
class Los:
    def haal(self, u, **k): return type("A", (), {"text": LOS})()
b_ = {"url": "https://l/careers/", "plaats": "Delft"}
assert bronnen.koppen(Los(), b_, C) == [], "zonder 'los' tellen alleen kopjes"
r = bronnen.koppen(Los(), {**b_, "los": True}, C); assert [x["t"] for x in r] == ["Business Developer (Full-Time)", "Senior Web Developer / Front-End Engineer"], r
namen = [b["naam"] for b in json.loads((m.W / "bronnen.json").read_text("utf-8"))["bronnen"]]; assert len(namen) == len(set(namen)), "elke werkgever staat er één keer in"
import re
wbo = next(b for b in json.loads((m.W / "bronnen.json").read_text("utf-8"))["bronnen"] if b["naam"] == "Werken bij de overheid")
assert not re.search(wbo["link"], "https://x/vacatures/adviseur-veiligheid-GM0363-2026-12") and re.search(wbo["link"], "https://x/vacatures/projectleider-KLU-2026-3579"), "alleen Defensie en de diensten"
import datetime as dt
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
k = X25519PrivateKey.generate(); geheim, publiek = mail.b64(k.private_bytes_raw()), mail.b64(k.public_key().public_bytes_raw())
nu = dt.datetime(2027, 1, 4, 5, tzinfo=dt.timezone.utc)
maak_ = lambda t: m.maak({"naam": "Alfa", "type": "schaal", "kort": "P", "via": "nep"}, {"t": t, "p": "Amsterdam", "u": "https://x/1?a=1&b=2", "html": HTML}, C, False, False, "x")[0]
def va(i, t, eerst, **x): return {**maak_("Business Developer"), "id": i, "t": t, "eerst": eerst, "dl": "", "sch": 0, **x}
lijst_ = [va("a", "Nieuw <b>een</b>", "2027-01-02"), va("b", "Oud maar goed", "2026-12-01", dl="2027-01-06"), va("c", "Weggeklikt", "2027-01-02"), va("d", "Bij de dienst", "2027-01-02", ty="Inlichtingendienst"), va("e", "Gesloten", "2027-01-02", dl="2027-01-01"), va("f", "In Berlijn", "2027-01-02", r="eu")]
w = mail.maak(lijst_, {"straks": [{"titel": "Programma X", "url": "https://p/x", "open": True}]}, C, {"m": {"c": {"g": 1}}}, nu, "https://s/")
assert w["onderwerp"] == "Commandocentrum: 1 nieuwe vacature van de afgelopen week", w["onderwerp"]
assert w["html"].index("Nieuw &lt;b&gt;een") < w["html"].index("Oud maar goed") and "Programma X staat nu open" in w["tekst"]
assert not any(x in w["html"] for x in ("Weggeklikt", "Bij de dienst", "Gesloten", "In Berlijn")) and 'color:#a3271b">Sluit 6 januari' in w["html"] and 'href="https://x/1?a=1&amp;b=2"' in w["html"], w["html"]
assert mail.maak([], {}, C, {}, nu, "https://s/")["onderwerp"] == "Commandocentrum: geen nieuwe vacatures de afgelopen week"
pak = mail.verzegel(w, publiek); assert mail.openen(pak, geheim) == w and "Oud maar goed" not in json.dumps(pak)
fout = False
try: mail.openen(pak, mail.b64(X25519PrivateKey.generate().private_bytes_raw()))
except Exception: fout = True
assert fout, "een verkeerde sleutel mag de mail niet openen"
print("alles goed")
