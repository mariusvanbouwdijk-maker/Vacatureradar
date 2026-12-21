"""Tijdelijk: zoekt waar Defensie de datums en de status van een functie in de pagina zet."""
import re, html as H
from radar.web import Web
w = Web()
def om(t, pat, n=12, a=160, b=260):
    for m in list(re.finditer(pat, t))[:n]: print("  ..", re.sub(r"\s+", " ", t[max(0, m.start()-a):m.end()+b]))
for u in ("https://werkenbijdefensie.nl/ontmoet-defensie/evenementen/vip-dag-luchtmacht-inlichtingen-en-veiligheid-550", "https://werkenbijdefensie.nl/ontmoet-defensie/evenementen/online-voorlichting-luchtmacht-318"):
    t = H.unescape(w.haal(u).text); print("\n==", u, len(t)); om(t, r"202[67]-\d\d-\d\d|(januari|februari|maart) 202", 8); print(sorted(set(re.findall(r"(?:https?:)?//[\w.-]+/(?:api|graphql)[^\"' <]*|\"/(?:api|ajax)[^\"]*", t)))[:20])
u = "https://werkenbijdefensie.nl/vacatures/militaire-vacatures/officier-inlichtingen-veiligheid-hbowo-e29644"
t = H.unescape(w.haal(u).text); print("\n==", u, len(t)); om(t, r"(?i)niet mogelijk|solliciteerbaar|is_?open|can_?apply|closed|applicable|status", 14)
l = re.findall(r"<loc>([^<]+)", w.haal("https://werkenbijdefensie.nl/sitemap-vacancies.xml").text)
print("\n".join(x for x in l if re.search(r"inlicht|cyber|reservist|geopolit|analist|specialistisch", x)))
