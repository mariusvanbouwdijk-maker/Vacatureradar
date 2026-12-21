"""Tijdelijk: kijkt hoe de pagina's zijn opgebouwd."""
import re, html as H
from urllib.parse import quote, urljoin
from bs4 import BeautifulSoup
from radar.web import Web
from radar.tekst import regels
w = Web()
def kop(t): print("\n=====", t)
def poging(naam, f):
    kop(naam)
    try: f()
    except Exception as e: print("FOUT", type(e).__name__, str(e)[:200])
def rijk():
    u = "https://www.werkenvoornederland.nl/vacatures?term=inlichtingen&type=vacature"
    a = w.haal(u); print(a.status_code, len(a.text), re.findall(r"_hn:[^\"'<> ]{0,160}", H.unescape(a.text))[:6])
    s = BeautifulSoup(a.text, "lxml"); print("sections", len(s.select("section.vacancy")))
    ref = re.search(r"_hn:ref=([\w.:-]+)", H.unescape(a.text))
    if ref:
        b = w.haal(f"https://www.werkenvoornederland.nl/vacatures?_hn:type=component-rendering&_hn:ref={ref.group(1)}&term=inlichtingen&type=vacature&pagina=1", headers={"X-Requested-With": "XMLHttpRequest"})
        s = BeautifulSoup(b.text, "lxml"); print(b.status_code, len(b.text), len(s.select("section.vacancy")))
    k = s.select_one("section.vacancy")
    print(str(k)[:3500] if k else s.get_text(" ")[:800])
    if k and k.find("a"):
        d = w.haal(urljoin(u, k.find("a")["href"])); print("\n".join(regels(d.text))[:5000])
def links(u, pat=""):
    def f():
        a = w.haal(u); s = BeautifulSoup(a.text, "lxml"); print(a.status_code, a.url, len(a.text))
        z = {}
        for l in s.find_all("a", href=True): z.setdefault(urljoin(a.url, l["href"]), re.sub(r"\s+", " ", l.get_text(" ")).strip()[:70])
        for x, t in z.items():
            if re.search(pat, x): print(x, "|", t)
    return f
poging("rijk", rijk)
def ev():
    a = w.haal("https://werkenbijdefensie.nl/ontmoet-defensie"); s = BeautifulSoup(a.text, "lxml"); print(a.status_code, len(a.text))
    for l in s.select("a[href*='/evenementen/']")[:6]: print(str(l.find_parent(["li","article"]) or l)[:900], "\n--")
poging("events", ev)
for u in ("https://www.nlr.org/careers/", "https://ai-armaments.com/vacancies/", "https://www.higheye.com/careers/", "https://sentyron.com/careers/", "https://adse.eu/vacancies/", "https://careers.rhmarine.com/en/vacancies", "https://werkenbijdefenture.nl/vacatures", "https://jobs.systematic.com/search/?q=&locationsearch=NL", "https://www.tno.nl/en/careers/vacancies/"):
    poging(u, links(u, r"(?i)vacan|vacat|job|career"))
for u in ("https://www.werkenvoornederland.nl/starters/traineeships", "https://www.thalestraineeship.nl/", "https://www.tno.nl/nl/werken-bij-tno/starters/traineeship/", "https://werkenbijdefensie.nl/vacatures/militaire-vacatures/officier-inlichtingen-veiligheid-hbowo-e29644"):
    poging(u, lambda u=u: print("\n".join(regels(w.haal(u).text))[:2500]))
