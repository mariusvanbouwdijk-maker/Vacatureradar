"""Tijdelijk: probeert mogelijke nieuwe bronnen."""
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from radar.web import Web
w = Web()
def links(u, pat, n=25):
    print("\n==", u)
    try:
        a = w.haal(u); s = BeautifulSoup(a.text, "lxml"); print(a.status_code, a.url, len(a.text)); z = {}
        for l in s.find_all("a", href=True): z.setdefault(urljoin(a.url, l["href"]), re.sub(r"\s+", " ", l.get_text(" ")).strip()[:120])
        k = [(x, t) for x, t in z.items() if re.search(pat, x, re.I)]; print(len(k), "van", len(z))
        for x, t in k[:n]: print(x, "|", t)
        return a.text
    except Exception as e: print("FOUT", str(e)[:150]); return ""
for u, p in (("https://www.europol.europa.eu/work-with-us/careers/open-vacancies", "vacan|recruit"), ("https://jobs.kpn.com/vacatures", "vacature"), ("https://werkenbij.portofrotterdam.com/go/Alle-vacatures/9799057/", "job/"), ("https://www.hensoldt.nl/", "."),
             ("https://defencejobs.org/", "job|company|netherl"), ("https://defencejobs.org/jobs", "job"), ("https://dronexl.co/jobs/", "job"), ("https://quantum-systems.com/careers/", "job|career"), ("https://www.tekever.com/careers/", "job|career"),
             ("https://www.arx-robotics.com/careers", "job|career"), ("https://tytan-technologies.com/careers", "job|career"), ("https://www.rheinmetall.com/en/career/vacancies", "job|vacan"), ("https://www.asml.com/en/careers/find-your-job", "find-your-job/", ), ("https://www.shell.com/careers.html", "career"), ("https://www.careers.philips.com/", "job"),
             ("https://www.werkenbijtennet.nl/en/vacancies", "vacanc|/job"), ("https://www.fokkerservicesgroup.com/careers", "vacan|job|career"), ("https://www.gkn.com/en/careers", "job"), ("https://www.thalesgroup.com/nl/countries/europe/netherlands", "career|job|vacat"), ("https://www.havenbedrijfrotterdam.nl", "werken")):
    links(u, p)
t = links("https://werkenbijdefensie.nl/ontmoet-defensie", "evenement")
s = BeautifulSoup(t, "lxml")
print([x.get("src") for x in s.find_all("script")][:20])
for x in s.find_all("script"):
    if x.string and re.search("event|evenement", x.string, re.I): print("SCRIPT", len(x.string), re.sub(r"\s+", " ", x.string)[:1500])
print(re.sub(r"\s+", " ", str(s.find("main")))[:5000])
