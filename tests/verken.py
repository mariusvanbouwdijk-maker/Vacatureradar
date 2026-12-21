"""Tijdelijk: bekijkt de sitemaps van Defensie en de verzamelsite."""
import re
from bs4 import BeautifulSoup
from radar.web import Web
from radar.bronnen import _ld
from radar.tekst import regels
w = Web()
def poging(f):
    try: f()
    except Exception as e: print("FOUT", str(e)[:200])
def ev():
    t = w.haal("https://werkenbijdefensie.nl/sitemap-events.xml").text; l = re.findall(r"<loc>([^<]+)", t); print("events", len(l)); print("\n".join(l[:90]))
    k = [x for x in l if re.search("luchtmacht|marine|kma|inlicht", x)][:2]
    for u in k: d = w.haal(u).text; print("\n--", u, str(_ld(BeautifulSoup(d, "lxml")))[:600]); print("\n".join(regels(d))[:1500])
def va():
    t = w.haal("https://werkenbijdefensie.nl/sitemap-vacancies.xml").text; l = re.findall(r"<loc>([^<]+)", t); print("\nvacatures", len(l)); print("\n".join(x for x in l if re.search("inlicht|cyber|specialist|reserv|veiligheid|officier", x))[:7000])
def ds():
    a = w.haal("https://www.defencejobs.org/jobs/search?country=netherlands&page=1"); print(a.status_code, a.url, len(a.text))
    s = BeautifulSoup(a.text, "lxml"); l = [x for x in s.find_all("a", href=True) if re.search(r"/jobs/netherlands/[^/]+/[^/]+$", x["href"])]
    print(len(l)); k = l[0]
    for _ in range(3): k = k.parent
    print(re.sub(r"\s+", " ", k.get_text(" | "))[:500])
    u = "https://www.defencejobs.org" + l[0]["href"]; d = w.haal(u).text; print(u, str(_ld(BeautifulSoup(d, "lxml")))[:700]); print("\n".join(regels(d))[:1500])
for f in (ev, va, ds): poging(f)
