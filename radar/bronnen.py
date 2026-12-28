"""Eén functie per vacaturesysteem. Elke functie geeft een lijst met ruwe vacatures terug.
Velden: t (titel), p (plaats), u (link), en waar beschikbaar html, post, dl, org, sch, sal, h, ct, opl.
Ontbreekt html, dan haalt 'detail' de tekst later op, en alleen voor titels die door de eerste zeef komen."""
import html as H, json, re, time
from urllib.parse import quote, unquote, urljoin, urlsplit
from bs4 import BeautifulSoup
from lxml import etree
from .tekst import datum
from .web import Web
from .zeef import regio


def greenhouse(w, b, c):
    basis = f"https://boards-api.greenhouse.io/v1/boards/{b['code']}/jobs"
    uit = []
    for j in w.haal(basis).json()["jobs"]:
        uit.append({"t": j["title"], "p": (j.get("location") or {}).get("name", ""), "u": j["absolute_url"], "post": datum(j.get("first_published") or j.get("updated_at")), "_api": f"{basis}/{j['id']}"})
    return uit


def greenhouse_detail(w, b, v):
    return {"html": H.unescape(w.haal(v["_api"]).json().get("content", ""))}


def lever(w, b, c):
    uit = []
    for j in w.haal(f"https://api.lever.co/v0/postings/{b['code']}?mode=json").json():
        k = j.get("categories") or {}
        tekst = (j.get("description") or "") + "".join(f"<h3>{l['text']}</h3><ul>{l['content']}</ul>" for l in j.get("lists", [])) + (j.get("additional") or "")
        uit.append({"t": j["text"], "p": "; ".join(k.get("allLocations") or [k.get("location", "")]), "u": j["hostedUrl"], "html": tekst,
                    "post": time.strftime("%Y-%m-%d", time.gmtime(j.get("createdAt", 0) / 1000)) if j.get("createdAt") else "", "h": k.get("commitment", "")})
    return uit


def workable(w, b, c):
    d = w.haal(f"https://apply.workable.com/api/v1/widget/accounts/{b['code']}?details=true").json()
    return [{"t": j["title"], "p": ", ".join(x for x in (j.get("city"), j.get("country")) if x) + (" (op afstand)" if j.get("telecommuting") else ""),
             "u": j.get("url") or j.get("shortlink"), "html": j.get("description", ""), "post": datum(j.get("published_on") or j.get("created_at")), "h": j.get("employment_type", "")} for j in d["jobs"]]


def recruitee(w, b, c):
    basis = b.get("url") or f"https://{b['code']}.recruitee.com"
    uit = []
    for j in w.haal(basis + "/api/offers/").json()["offers"]:
        uren = " tot ".join(dict.fromkeys(str(j[k]) for k in ("min_hours", "max_hours") if j.get(k)))
        uit.append({"t": j["title"], "p": ", ".join(x for x in (j.get("city"), j.get("country")) if x) or j.get("location", ""), "u": j.get("careers_url"),
                    "html": (j.get("description") or "") + "<h3>Requirements</h3>" + (j.get("requirements") or ""), "post": datum(j.get("published_at") or j.get("created_at")), "h": uren + " uur" if uren else ""})
    return uit


def ashby(w, b, c):
    uit = []
    for j in w.haal(f"https://api.ashbyhq.com/posting-api/job-board/{b['code']}?includeCompensation=true").json()["jobs"]:
        if j.get("isListed", True):
            pl = [j.get("location", "")] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
            land = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
            uit.append({"t": j["title"], "p": "; ".join(x for x in pl if x) + (", " + land if land and land not in pl[0] else ""), "u": j["jobUrl"], "html": j.get("descriptionHtml", ""), "post": datum(j.get("publishedAt"))})
    return uit


def workday(w, b, c):
    basis, uit = f"https://{b['host']}/wday/cxs/{b['code']}/{b['site']}", {}
    for zoek in b.get("zoek", [""]):
        off, totaal = 0, 1
        while off < min(totaal, 400):
            d = w.haal(basis + "/jobs", post={"appliedFacets": {}, "limit": 20, "offset": off, "searchText": zoek}).json()
            totaal = d.get("total") or totaal
            for j in d.get("jobPostings", []):
                if j.get("externalPath"):
                    uit[j["externalPath"]] = {"t": j["title"], "p": j.get("locationsText", ""), "u": f"https://{b['host']}/{b['site']}{j['externalPath']}", "_api": basis + j["externalPath"]}
            if not d.get("jobPostings"):
                break
            off += 20
    return list(uit.values())


def workday_detail(w, b, v):
    i = w.haal(v["_api"]).json()["jobPostingInfo"]
    pl = [i.get("location", "")] + (i.get("additionalLocations") or [])
    land = (i.get("country") or {}).get("descriptor", "")
    return {"html": i.get("jobDescription", ""), "p": "; ".join(x for x in pl if x) + (", " + land if land else ""), "post": datum(i.get("startDate")), "dl": datum(i.get("endDate")), "h": i.get("timeType", "")}


def teamtailor(w, b, c):
    x = etree.fromstring(w.haal(b["url"] + "/jobs.rss").content)
    uit = []
    for i in x.iter("item"):
        k = {etree.QName(e).localname: (e.text or "") for e in i.iter() if isinstance(e.tag, str)}
        pl = [" ".join(filter(None, [(l.findtext("{*}city") or ""), (l.findtext("{*}country") or "")])) for l in i.iter("{*}location")]
        uit.append({"t": k.get("title", ""), "p": "; ".join(x for x in pl if x.strip()), "u": k.get("link", ""), "html": k.get("description", ""), "post": _rfc(k.get("pubDate"))})
    return uit


def _rfc(t):
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(t).strftime("%Y-%m-%d")
    except Exception:
        return ""


def personio(w, b, c):
    x = etree.fromstring(w.haal(b["url"] + "/xml?language=en").content)
    uit = []
    for p in x.iter("position"):
        tekst = "".join(f"<h3>{H.escape(d.findtext('name') or '')}</h3>{d.findtext('value') or ''}" for d in p.iter("jobDescription"))
        uit.append({"t": p.findtext("name") or "", "p": "; ".join([p.findtext("office") or ""] + [o.text or "" for o in p.findall("additionalOffices/office")]), "u": f"{b['url']}/job/{p.findtext('id')}", "html": tekst, "post": datum(p.findtext("createdAt"))})
    return uit


def _ld(s):
    """JobPosting-gegevens die sites voor zoekmachines in de pagina zetten."""
    for x in s.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(x.string or "")
        except Exception:
            continue
        for y in (d if isinstance(d, list) else d.get("@graph", [d])):
            if isinstance(y, dict) and y.get("@type") == "JobPosting":
                return y
    return {}


def pagina(w, b, c):
    uit, url, patroon = {}, b["url"], re.compile(b["link"])
    eigen = url.split("?")[0].rstrip("/")
    for n in range(1, b.get("paginas", 1) + 1):
        a = w.haal(url if n == 1 else url + ("&" if "?" in url else "?") + f"{b.get('bladeren', 'page')}={n - 1 if b.get('vanaf_nul') else n}")
        s, nieuw = BeautifulSoup(a.text, "lxml"), 0
        for l in s.find_all("a", href=True):
            u = urljoin(a.url, l["href"]).split("#")[0]
            if patroon.search(urlsplit(u)._replace(query="").geturl()) and u.rstrip("/") != eigen:
                t = re.sub(r"\s+", " ", (l.find(["h2", "h3", "h4"]) or l).get_text(" ")).strip()
                if u not in uit:
                    uit[u], nieuw = {"t": "", "p": b.get("plaats", ""), "u": u}, nieuw + 1
                t = re.sub(r"^[^A-Za-z0-9(]+", "", t)
                if re.search(r"[A-Za-z]{4}", t) and len(t) > len(uit[u]["t"]) and not re.match(r"(lees|bekijk|read|view|apply|more|meer|solliciteer)", t, re.I):
                    m = re.search(r"\s*werklocatie:\s*([A-Z][\w' ]+?)\s+werk", t)
                    if m:
                        uit[u]["p"] = m.group(1)
                        t = t[:m.start()]
                    uit[u]["t"] = t[:140]
        if not nieuw:
            break
    for v in uit.values():
        if len(v["t"]) < 5 or len(v["t"]) > 80:  # geen titel of een hele tekst in de link: neem het webadres
            v["t"] = _slug(v["u"]).capitalize()
    return list(uit.values())


def pagina_detail(w, b, v):
    s = BeautifulSoup(w.haal(v["u"]).text, "lxml")
    d, h1 = _ld(s), s.find("h1")
    uit = {"html": d.get("description") if len(d.get("description") or "") > 400 else str(s.find("main") or s.find("article") or s.body or "")}
    t = d.get("title") or (h1.get_text(" ", strip=True) if h1 else "")
    if 5 < len(t) < 140 and t.lower() != b["naam"].lower():
        uit["t"] = t
    l = d.get("jobLocation")
    l = l[0] if isinstance(l, list) and l else l
    adr = (l or {}).get("address") if isinstance(l, dict) else None
    if isinstance(adr, dict) and adr.get("addressLocality"):
        uit["p"] = ", ".join(str(x) for x in (adr.get("addressLocality"), adr.get("addressCountry") if isinstance(adr.get("addressCountry"), str) else "") if x)
    if not d:  # sommige sites zetten dezelfde gegevens los in de pagina
        x = lambda n: next((re.sub(r"\s+", " ", (e.get("content") or e.get_text(" "))).strip() for e in s.select(f"[itemprop={n}]") if (e.get("content") or e.get_text(strip=True))), "")
        if len(x("description")) > 300:
            uit["html"] = str(s.select_one("[itemprop=description]"))
        if 5 < len(x("title")) < 140:
            uit["t"] = x("title")
        pl = ", ".join(y for y in (x("addressLocality"), x("addressCountry")) if y) or x("jobLocation") or next((e.get_text(" ", strip=True) for e in s.select(".jobGeoLocation, .job-location")), "")
        if pl:
            uit["p"] = re.sub(r"\s+", " ", pl)[:90]
        d = {"datePosted": x("datePosted"), "validThrough": x("validThrough")}
    g = d.get("hiringOrganization")
    if b.get("verzamel"):
        n = (g.get("name") if isinstance(g, dict) else g) or ""
        m = re.search(b["werkgever"], v["u"]) if b.get("werkgever") else None
        uit["org"] = str(n).strip()[:60] or (m.group(1).replace("-", " ").capitalize() if m else "")
    if d.get("datePosted"):
        uit["post"] = datum(d["datePosted"])
    if d.get("validThrough"):
        uit["dl"] = datum(d["validThrough"])
    return uit


def bamboohr(w, b, c):
    uit = []
    for j in w.haal(f"https://{b['code']}.bamboohr.com/careers/list").json().get("result", []):
        l, a = j.get("location") or {}, j.get("atsLocation") or {}
        uit.append({"t": j["jobOpeningName"], "p": ", ".join(dict.fromkeys(x for x in (l.get("city") or a.get("city"), a.get("country")) if x)) or b.get("plaats", ""), "u": f"https://{b['code']}.bamboohr.com/careers/{j['id']}", "h": j.get("employmentStatusLabel") or ""})
    return uit


def bamboohr_detail(w, b, v):
    j = (w.haal(v["u"] + "/detail").json().get("result") or {}).get("jobOpening") or {}
    return {"html": j.get("description", ""), "post": datum(j.get("datePosted"))}


def breezy(w, b, c):
    return [{"t": j["name"], "p": (j.get("location") or {}).get("name", "") + ", " + (((j.get("location") or {}).get("country") or {}).get("name") or ""), "u": j["url"], "post": datum(j.get("published_date"))} for j in w.haal(f"https://{b['code']}.breezy.hr/json").json()]


def pinpoint(w, b, c):
    uit = []
    for j in w.haal(f"https://{b['code']}.pinpointhq.com/postings.json").json().get("data", []):
        l = j.get("location") or {}
        tekst = "".join(f"<h3>{H.escape(j.get(k + '_header') or '')}</h3>{j.get(k) or ''}" for k in ("description", "key_responsibilities", "skills_knowledge_expertise", "benefits"))
        uit.append({"t": j["title"], "p": ", ".join(dict.fromkeys(x for x in (l.get("city"), l.get("name")) if x)), "u": j["url"], "html": tekst, "h": j.get("employment_type_text") or "", "dl": datum(j.get("deadline_at"))})
    return uit


ROLWOORD = re.compile(r"\b(\w*medewerker|manager|officer|analist|analyst|specialist|coordinator|coördinator|adviseur|advisor|consultant|associate|medewerker|projectleider|engineer|developer|technician|technicus|monteur|lead|pilot|intern|internship|stage|traineeship|trainee|sales|operator|assistant|director)\b", re.I)


def koppen(w, b, c):
    """Kleine bedrijven zonder vacaturesysteem: de functies staan als kopjes op één pagina."""
    s, uit = BeautifulSoup(w.haal(b["url"]).text, "lxml"), {}
    for x in s(["script", "style", "nav", "header", "footer", "form"]):
        x.decompose()
    kop = ["h2", "h3", "h4", "h5", "summary", "button", "strong"]
    for e in s.find_all(True if b.get("los") else kop):
        t = re.sub(r"\s+", " ", e.get_text(" ")).strip()
        if e.name not in kop and (e.name in ("li", "title", "option", "label") or t.endswith(".") or not t[:1].isupper() or any(x.get_text(strip=True) for x in e.find_all(True))):
            continue  # losse tekst telt alleen als het hele blokje een functienaam kan zijn
        t = t.strip(" .:-–")
        if not 7 < len(t) < 75 or not ROLWOORD.search(t) or re.search(r"[?!]|\b(we|our|ons|onze|you|je|jouw|wij|open|apply|email|contact)\b", t, re.I):
            continue
        tekst, n = [], e
        while (n := n.find_next(["p", "li", "h2", "h3", "h4", "h5", "summary"])) and len(tekst) < 40:
            if n.name in ("h2", "h3", "summary") and ROLWOORD.search(n.get_text(" ")):
                break
            tekst.append(str(n))
        uit.setdefault(t.lower(), {"t": t, "p": b["plaats"], "u": b["url"] + "#" + re.sub(r"\W+", "-", t.lower()).strip("-"), "html": "".join(tekst)})
    return list(uit.values())


def lijst(w, b, c):
    """Site die zijn vacatures als los gegevensbestand aanbiedt."""
    return [{"t": j["title"], "p": j.get("location") if isinstance(j.get("location"), str) else b.get("plaats", ""), "u": urljoin(b["url"], j["url"])} for j in w.haal(b["url"]).json() if j.get("title") and j.get("url")]


def _slug(u):
    """Titel uit het webadres. De echte titel komt later van de pagina zelf."""
    d = [x for x in unquote(urlsplit(H.unescape(u)).path).split("/") if x]
    d = [x for x in d if re.search(r"[A-Za-z]{4}", x) and not re.fullmatch(r"[0-9a-f-]{30,}", x)]
    if d:
        d[-1] = re.sub(r"-[A-Z]{2,6}(-20\d\d|\d{4})-\d+$", "", d[-1])
    t = re.sub(r"[-_][0-9a-f]{8}-[0-9a-f-]{20,}$|-[A-Z]{2}-\d{4}-[A-Z]{2}$|-\d{3,}(en|nl)?$", "", d[-1]) if d else ""
    return re.sub(r"\s+", " ", re.sub(r"[-_+]+", " ", t)).strip()


def kaart(w, b, c):
    """Leest de sitemap: de lijst met adressen die een site zelf voor zoekmachines publiceert."""
    todo, zien, uit, patroon = [b["url"]], set(), {}, re.compile(b["link"])
    while todo and len(zien) < 14:
        u = todo.pop(0)
        if u in zien:
            continue
        zien.add(u)
        t = w.haal(u, robots=not u.endswith("robots.txt")).text
        if u.endswith("robots.txt"):
            todo += re.findall(r"(?im)^sitemap:\s*(\S+)", t)
            continue
        l = [H.unescape(x.strip()) for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)", t)]
        if "<sitemapindex" in t[:3000]:
            todo += [x for x in l if re.search(b.get("deel", "."), x)]
            continue
        for x in l:
            if patroon.search(x):
                uit.setdefault(x, {"t": _slug(x), "p": b.get("plaats", ""), "u": x})
                if b.get("verzamel") and re.search(r"-(DEF|KLU|KL|KM|KMAR|MIVD|AIVD|DOSCO|COMMIT)(-20\d\d|\d{4})-\d+$", x):
                    uit[x]["streng"] = False  # Defensie hoort bij de kern, dus daar geldt de gewone zeef
    return [v for v in uit.values() if v["t"]]


# ---- Rijksoverheid -------------------------------------------------------------------------------------------------
def _kaart(k, basis):
    a = k.select_one("h2 a, h3 a, a[href*='/vacatures/']")
    if not a:
        return None
    tekst = re.sub(r"\s+", " ", k.get_text(" "))
    info = [re.sub(r"\s+", " ", x.get_text(" ")).strip() for x in k.select(".job-short-info__value")]
    v = {"t": re.sub(r"\s+", " ", a.get_text(" ")).strip(), "u": urljoin(basis, a["href"]).split("?")[0]}
    o = k.select_one(".vacancy__employer")
    v["org"] = re.sub(r"\s+", " ", o.get_text(" ")).strip() if o else ""
    m = re.search(r"Schaal\s*(\d{1,2})", tekst)
    v["sch"] = int(m.group(1)) if m else 0
    m = re.search(r"€\s?([\d.]+)(?:,\d\d)?\s*(?:-|–|t/m|tot)\s*€?\s?([\d.]+)", tekst)
    v["sal"] = f"€{m.group(1)} tot €{m.group(2)}" if m else ""
    v["p"] = info[0] if info else ""
    v["h"] = next((x for x in info if re.search(r"\buur\b|uren", x)), "")
    v["ct"] = next((x for x in info if re.search(r"aanstelling|contract|tijdelijk|vast|detachering|stage", x, re.I)), "")
    v["opl"] = next((x for x in info if re.search(r"hbo|wo\b|mbo|master|bachelor|universit|academisch", x, re.I)), "")
    m = re.search(r"Solliciteer (?:voor|tot(?: en met)?|uiterlijk)\s+(\d{1,2} [a-z]+ 20\d\d)", tekst, re.I)
    v["dl"] = datum(m.group(1)) if m else ""
    m = re.search(r"Plaatsingsdatum:?\s*(\d{1,2} [a-z]+ 20\d\d)", tekst, re.I)
    v["post"] = datum(m.group(1)) if m else ""
    return v


def rijk(w, b, c):
    basis, uit, gelukt = b["url"], {}, 0
    for term in c["zoektermen_rijk"]:
        start = f"{basis}/vacatures?term={quote(term)}&type=vacature"
        a = w.haal(start)
        ref = re.search(r"_hn:ref=([\w.:-]+)", H.unescape(a.text).replace("%3A", ":"))
        for n in range(1, 6):
            if ref:
                a2 = w.haal(f"{basis}/vacatures?_hn:type=component-rendering&_hn:ref={ref.group(1)}&term={quote(term)}&type=vacature&pagina={n}", headers={"X-Requested-With": "XMLHttpRequest", "Referer": start})
            else:
                a2 = a if n == 1 else w.haal(start + f"&pagina={n}")
            k = [x for x in (_kaart(e, basis) for e in BeautifulSoup(a2.text, "lxml").select("section.vacancy, article.vacancy, .vacancy")) if x]
            nieuw = [x for x in k if x["u"] not in uit]
            gelukt += len(k)
            for x in k:
                uit.setdefault(x["u"], x)
            if len(k) < 10 or not nieuw:
                break
    if not gelukt:
        raise RuntimeError("de lijst met vacatures is leeg, de site is waarschijnlijk veranderd")
    wg = [x.lower() for x in c["rijk_werkgevers"]]  # bij andere rijkswerkgevers telt alleen een titel die echt over crisis of veiligheid gaat
    code = re.compile(r"-(DEF|MIVD|AIVD|KLU|KL|KM|KMAR|JFC)-20\d\d", re.I)
    if c.get("rijk_alleen"):
        return [v for v in uit.values() if any(x in v["org"].lower() for x in wg) or code.search(v["u"])]
    for v in uit.values():
        v["streng"] = not (any(x in v["org"].lower() for x in wg) or code.search(v["u"]))
    return list(uit.values())


def rijk_detail(w, b, v):
    s = BeautifulSoup(w.haal(v["u"]).text, "lxml")
    uit = {"html": str(s.find("main") or s.body)}
    k = _kaart(s.find("main") or s, b["url"]) or {}
    t = re.sub(r"\s+", " ", (s.find("main") or s).get_text(" "))
    for x in ("sch", "sal", "dl", "post"):
        if not v.get(x) and k.get(x):
            uit[x] = k[x]
    d = _ld(s)
    if d.get("validThrough") and not v.get("dl"):
        uit["dl"] = datum(d["validThrough"])
    m = re.search(r"(Vaste aanstelling|Tijdelijke aanstelling[^.€]{0,60}|Vast contract|[Tt]ijdelijk[^.€]{0,30}uitzicht op (?:een )?vast[^.€ ]*)", t)
    if m and not v.get("ct"):
        uit["ct"] = m.group(1).strip()
    return uit


def volglijst(w, b, c):
    """Buitenlandse bedrijven die nu geen vestiging in Nederland hebben. Alleen hun vacatures in Nederland komen door."""
    uit, mis, n = [], [], 0
    for via, wie in b["lijst"].items():
        for naam, code in wie.items():
            n += 1
            try:
                for v in WIJZE[via](w, {"naam": naam, "code": code, "url": code if "//" in code else f"https://{code}.jobs.personio.de" if via == "personio" else "", "plaats": ""}, c):
                    if v.get("p") and regio(v["p"], c["plaatsen_voorkeur"], c["plaatsen_dichtbij"]) in ("ams", "pref", "ver"):
                        uit.append({**v, "org": naam, "kort": re.sub(r"[^A-Z0-9]", "", naam)[:3] or naam[:2].upper(), "_via": via})
            except Exception:
                mis.append(naam)
    b["_volgt"], b["_mis"] = n - len(mis), mis
    if len(mis) > n / 2:
        raise RuntimeError("meer dan de helft van de vacaturesites reageert niet")
    return uit


def volglijst_detail(w, b, v):
    return DETAIL[v["_via"]](w, b, v) if v.get("_via") in DETAIL else {}


WIJZE = dict(volglijst=volglijst, greenhouse=greenhouse, lever=lever, workable=workable, recruitee=recruitee, ashby=ashby, workday=workday, teamtailor=teamtailor, personio=personio, pagina=pagina, kaart=kaart, lijst=lijst, bamboohr=bamboohr, breezy=breezy, pinpoint=pinpoint, koppen=koppen, rijk=rijk)
DETAIL = dict(volglijst=volglijst_detail, greenhouse=greenhouse_detail, workday=workday_detail, pagina=pagina_detail, kaart=pagina_detail, lijst=pagina_detail, breezy=pagina_detail, bamboohr=bamboohr_detail, rijk=rijk_detail)
