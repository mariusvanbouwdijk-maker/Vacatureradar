"""Tijdelijk: bekijkt de opbouw van een verzamelsite en de eventskalender."""
import re
from bs4 import BeautifulSoup
from radar.web import Web
from radar.bronnen import _ld
w = Web()
for u in ("https://www.defencejobs.org/jobs/country/netherlands", "https://www.defencejobs.org/jobs/country/netherlands/page/2", "https://www.defencejobs.org/jobs/country/netherlands?page=2"):
    try:
        a = w.haal(u); s = BeautifulSoup(a.text, "lxml"); j = [l["href"] for l in s.find_all("a", href=True) if re.search(r"/jobs/netherlands/", l["href"])]
        print("\n==", u, a.status_code, len(a.text), len(j), len(set(j))); print("\n".join(list(dict.fromkeys(j))[:60]))
        print("nav", [l["href"] for l in s.find_all("a", href=True) if "page" in l["href"]][:12])
        if u.endswith("netherlands") and j:
            l = s.find("a", href=j[0]); k = l
            for _ in range(4): k = k.parent
            print(re.sub(r"\s+", " ", str(k))[:3500])
            d = w.haal("https://www.defencejobs.org" + j[0] if j[0].startswith("/") else j[0]); z = BeautifulSoup(d.text, "lxml"); print("LD", str(_ld(z))[:1800]); print("H1", z.h1); print([l["href"] for l in z.find_all("a", href=True) if "defencejobs" not in l["href"] and l["href"].startswith("http")][:12])
    except Exception as e: print("FOUT", u, str(e)[:200])
for u in ("https://werkenbijdefensie.nl/sitemap.xml", "https://werkenbijdefensie.nl/robots.txt"):
    try:
        a = w.haal(u); print("\n==", u, len(a.text)); print(a.text[:900]); print([x for x in re.findall(r"<loc>([^<]+)", a.text) if re.search("evenement|event", x)][:60])
    except Exception as e: print("FOUT", u, str(e)[:200])
a = w.haal("https://werkenbijdefensie.nl/ontmoet-defensie"); s = BeautifulSoup(a.text, "lxml")
for x in s.find_all("script"):
    if x.string and "showAuthentication" in x.string:
        t = x.string
        for m in re.finditer(r"api|graphql|endpoint|algolia|typesense|search", t): print(re.sub(r"\s+", " ", t[max(0, m.start()-80):m.end()+140]))
print(re.sub(r"\s+", " ", s.body.get_text(" "))[:1500])
for x in s.find_all("script", src=True):
    if "globals" in x["src"] or "main" in x["src"] or "app" in x["src"].split("/")[-1]:
        t = w.haal("https://werkenbijdefensie.nl" + x["src"]).text; print("JS", x["src"], len(t), sorted(set(re.findall(r"[\"'`](/(?:api|ajax|json|events?|evenement)[^\"'`]{0,80})", t)))[:40])
