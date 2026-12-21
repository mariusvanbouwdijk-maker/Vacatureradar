"""Tijdelijk: probeert mogelijke nieuwe bronnen."""
import re, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from radar.web import Web
w = Web()
P = {
 "gh": "quantumsystems quantum-systems tekever saronic isaraerospace isar janes recordedfuture dataminr eclecticiq eyesecurity skdse alpineeagle controlrisks blackbird logically primer rebellion-defense epirus tytan arondite hadean comandai cambridgeaerospace",
 "ashby": "quantum-systems quantum-systems-gmbh tytan tytan-technologies cambridge-aerospace arondite hadean harmattan-ai comand-ai eye-security eyesecurity janes swarmer tekever alpine-eagle alpineeagle arx-robotics arxrobotics nordic-air-defence origin-robotics delian marduk",
 "recruitee": "eyesecurity eyesecurity1 avy airhub nedinsco lobster eclecticiq hunthackett northwave hcss clingendael fiducial heighttechnologies acecore dronequality emergent hensoldt fokkerservices vrr gomspace innovationquarter orangeqs quix photonfirst satsearch skytree airborne airbornecomposites deltaquad schiphol havenbedrijfrotterdam gasunie tennet stedin firefly",
 "workable": "eye-security quantum-systems tekever eclecticiq fiducial-1 airhub dronamics intelic hunt-hackett arx-robotics hcss alpine-eagle tytan origin-robotics delian robotican airrobotics",
 "lever": "tekever quantum-systems shieldai saronic eyesecurity recordedfuture janes",
 "personio": "quantum-systems tytan tytan-technologies arx-robotics arxrobotics alpine-eagle stark orcrist hensoldt rheinmetall-nederland",
}
U = {"gh": "https://boards-api.greenhouse.io/v1/boards/{}/jobs", "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}", "recruitee": "https://{}.recruitee.com/api/offers/",
     "workable": "https://apply.workable.com/api/v1/widget/accounts/{}?details=false", "lever": "https://api.lever.co/v0/postings/{}?mode=json", "personio": "https://{}.jobs.personio.com/xml?language=en"}
def probeer(x):
    k, c = x
    try:
        a = w.haal(U[k].format(c))
        if k == "personio":
            t = re.findall(r"<office>([^<]*)", a.text); ti = re.findall(r"<name>([^<]*)", a.text)
        elif k == "lever":
            j = a.json(); t = [(y.get("categories") or {}).get("location", "") for y in j]; ti = [y["text"] for y in j]
        else:
            d = a.json(); j = d.get("jobs") or d.get("offers") or []
            t = [str((y.get("location") or {}).get("name") if isinstance(y.get("location"), dict) else y.get("location") or y.get("city")) for y in j]; ti = [y.get("title") for y in j]
        n = sum(bool(re.search(r"netherl|amsterdam|hague|haag|delft|rotterdam|utrecht|leiden|schiphol|eindhoven|hoofddorp", q or "", re.I)) for q in t)
        return f"{k:9} {c:24} {len(t):4} vacatures, {n} in NL | {'; '.join(map(str, ti[:6]))[:220]}"
    except Exception as e:
        return f"{k:9} {c:24} - {str(e)[:60]}"
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(probeer, [(k, c) for k, v in P.items() for c in v.split()]):
        if " - " not in r[30:38]: print(r)
print("\n== workday, rustig")
for h, c, s, z in (("damen.wd3.myworkdayjobs.com", "damen", "Damen_Careers", "naval"), ("thales.wd3.myworkdayjobs.com", "thales", "Careers", "Netherlands")):
    time.sleep(8)
    a = w.s.post(f"https://{h}/wday/cxs/{c}/{s}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": z}, timeout=30)
    print(h, a.status_code, dict(a.headers).get("Retry-After"), dict(a.headers).get("Server"), a.text[:200])
    r = w.s.get(f"https://{h}/robots.txt", timeout=30); print("robots", r.status_code, r.text[:400])
def links(u, pat):
    print("\n==", u)
    try:
        a = w.haal(u); s = BeautifulSoup(a.text, "lxml"); print(a.status_code, a.url, len(a.text)); z = {}
        for l in s.find_all("a", href=True): z.setdefault(urljoin(a.url, l["href"]), re.sub(r"\s+", " ", l.get_text(" ")).strip()[:120])
        for x, t in list(z.items()):
            if re.search(pat, x, re.I): print(x, "|", t)
    except Exception as e: print("FOUT", str(e)[:150])
links("https://werkenbijdefensie.nl/ontmoet-defensie/evenementen", "evenement")
links("https://werkenbijdefensie.nl/evenementen", "evenement")
for u, p in (("https://careers.thalesgroup.com/global/en/netherlands", "job|netherl"), ("https://careers.damen.com/", "vacanc|job"), ("https://www.damen.com/careers", "vacanc|job"), ("https://careers.damennaval.com/", "vacanc|job"),
             ("https://www.werkenbijdamen.nl/vacatures", "vacature"), ("https://careers.airbus.com", "job|netherl"), ("https://www.airbusdefenceandspacenetherlands.nl/careers/", "vacan|job|career"), ("https://www.fokkerservices.com/careers", "vacan|job"),
             ("https://www.hensoldt.nl/", "vacan|job|career|werken"), ("https://hcss.nl/vacancies/", "vacanc"), ("https://www.clingendael.org/vacancies", "vacanc|job"), ("https://www.europol.europa.eu/careers-procurement/open-vacancies", "vacan"),
             ("https://www.ncia.nato.int/opportunities", "job|vacan|career"), ("https://nato.taleo.net/careersection/2/jobsearch.ftl?lang=en", "job"), ("https://www.hunthackett.com/careers", "vacan|job|career"), ("https://www.schiphol.nl/nl/werken-op-schiphol/vacatures/", "vacature"),
             ("https://www.werkenbijtennet.nl/vacatures", "vacature"), ("https://nedinsco.com/vacatures/", "vacature"), ("https://www.nedap.com/careers", "job|vacan"), ("https://werkenbij.portofrotterdam.com/vacatures", "vacature"), ("https://www.werkenbijkpn.nl/vacatures", "vacature"),
             ("https://www.kmwe.com/careers", "vacan"), ("https://www.gomspace.com/careers", "vacan|job"), ("https://www.politie.nl/werkenbij/vacatures", "vacature"), ("https://www.nlr.org/careers/vacancies/", "vacan")):
    links(u, p)
