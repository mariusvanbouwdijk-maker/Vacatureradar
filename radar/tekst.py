"""Haalt samenvatting, eisen, ervaring en andere kenmerken uit een vacaturetekst. Vaste regels, geen AI."""
import re
from bs4 import BeautifulSoup

ROL = re.compile(r"^(dit ga je doen|wat ga (je|jij) doen|functieomschrijving|wat is het doel|the role|about (the|this) role|your role|the opportunity|"
                 r"de functie|jouw (rol|functie)|what you.?ll do|what you will do|responsibilities|your next mission|job description|"
                 r"key accountabilities|wat houdt|over de functie|description|omschrijving|your mission|the position)\b", re.I)
EIS = re.compile(r"^(dit vragen wij|wat vragen|requirements?|what you.?ll need|what (you|we).{0,12}(bring|need|look)|who you are|"
                 r"wat (neem|breng) (je|jij)|jouw profiel|wie (ben|zoeken)|functie-?eisen|(your |key )?qualifications?|you should apply if|"
                 r"skills|your profile|profile|about you|you have|je hebt|wat wij van|wat verwachten|minimum|basic qual|preferred skills|"
                 r"opleiding|ervaringseisen|kennis|what makes you|what we (?:require|value))", re.I)
EIND = re.compile(r"^(hier kom je|dit bieden|dit krijg je|what we offer|wat bieden|wij bieden|benefits|our offer|nice to have|preferred|about us|over ons|"
                  r"meer over|solliciteren|apply|how to apply|join |we offer|what.?s in it|bijzonderheden|relevante vacatures|arbeidsvoorwaarden|"
                  r"interesse|contact|equal|why join|wat krijg)", re.I)
GETAL = {"een": 1, "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5, "zes": 6, "zeven": 7, "acht": 8, "negen": 9, "tien": 10,
         "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}
G = r"(\d{1,2}|" + "|".join(GETAL) + r")"
JAAR = re.compile(r"(?<![\w€.,])" + G + r"\s*(?:\+|plus)?\s*(?:(?:-|–|—|to|tot|à|of|t/m|or)\s*" + G + r"\s*)?\+?\s*(?:or more |of meer )?(?:jaar|jaren|years?|yrs)", re.I)
RUIS = re.compile(r"afgelopen|laatste|last \d|past \d|gewoond|resided|nationaliteit|aanstelling|contract|duurt|traineeship|over de|opgericht|founded|history|bestaan|"
                  r"leeftijd|years old|jaar oud|since|maanden|2029", re.I)


def regels(html):
    s = BeautifulSoup(html or "", "lxml")
    for x in s(["script", "style", "nav", "header", "footer", "form", "svg", "noscript"]):
        x.decompose()
    for x in s.find_all("li"):
        x.insert(0, "\n• ")
    for x in s.find_all(["p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section", "tr", "ul"]):
        x.insert_before("\n")
        x.insert_after("\n")
    uit = []
    for r in s.get_text(" ").replace("\xa0", " ").split("\n"):
        r = re.sub(r"\s+", " ", r).strip()
        if len(r) > 1 and (not uit or uit[-1] != r):
            uit.append(r)
    return uit


def _kort(t, n):
    t = re.sub(r"\s+", " ", t).strip(" •-–·*")
    if len(t) <= n:
        return t
    k = max(t.rfind(". ", 0, n), t.rfind("! ", 0, n), t.rfind("? ", 0, n))
    return t[:k + 1] if k > n * .45 else t[:t.rfind(" ", 0, n)].rstrip(",;:") + "…"


def _blok(rs, kop):
    """Regels onder de eerste kop die past, tot aan een volgende kop van een andere soort."""
    for i, r in enumerate(rs):
        if len(r) < 90 and kop.match(r.strip("•*#: ")):
            uit = []
            for x in rs[i + 1:]:
                y = x.strip("•*#: ")
                if len(y) < 70 and (EIND.match(y) or (kop is ROL and EIS.match(y) and not x.startswith("•"))):
                    if uit:
                        break
                    continue
                uit.append(x)
            if sum(map(len, uit)) > 60:
                return uit
    return []


JIJ = re.compile(r"\b(you will|you.ll|as (a|an|our|the) |your |je (gaat|bent|helpt|werkt|leidt|adviseert|zorgt)|jij|ga je|ben je|als [a-z]+ )", re.I)


def samenvatting(rs):
    b = _blok(rs, ROL) or [r for r in rs if len(r) > 90]
    z = [r.strip("• ") for r in b if len(r) > 55 and not re.search(r"cookie|javascript|about us|who we are|we are an equal|recruitment agenc", r, re.I)]
    i = next((n for n, r in enumerate(z[:8]) if JIJ.search(r)), 0)
    zin = [x for x in re.split(r"(?<=[.!?])\s+(?=[A-ZÉ‘'\"(])", " ".join(z[i:i + 3])) if not x.endswith("?") and not re.match(r"(imagine|solliciteer dan|stel je voor|dan (is|zijn|zoek|ben)|naast (de ruim|\d)|if you believe|wil jij|ben jij)", x, re.I)]
    return _kort(" ".join(zin) or " ".join(z[:2]), 260)


def eisen(rs):
    b = _blok(rs, EIS)
    st = []
    for r in b[:40]:
        for d in re.split(r"\s*[•·]\s*|;\s+|(?<=\w)\s-\s(?=[A-Z])|(?<=[a-z).])\s*-(?=[A-Z][a-z])", r):
            d = d.strip(" -–•*;,")
            if 18 < len(d) < 400 and not d.endswith((":", "?")) and not (EIS.match(d) and len(d) < 40):
                st.append(_kort(d, 170))
    return st[:5], " ".join(b)[:5000]


def _g(x):
    return int(x) if x.isdigit() else GETAL.get(x.lower(), 0)


def jaren(t, ruim=False):
    """ruim=True binnen het eisenblok: daar telt '5+ years in radar' ook zonder het woord ervaring."""
    uit = []
    for m in JAAR.finditer(t):
        om = t[max(0, m.start() - 75):m.end() + 75]
        raak = re.search(r"ervaring|experience|erfahrung|track record", om, re.I)
        if ruim and not raak:
            raak = "+" in m.group(0) or re.match(r"\s*(in|of|as|running|leading|hands-on|relevant|working|binnen|als)\b", t[m.end():], re.I) or re.search(r"(minimum|minimaal|at least|ten minste)\s*$", t[max(0, m.start() - 14):m.start()], re.I)
        if raak and not RUIS.search(t[max(0, m.start() - 35):m.end() + 28]):
            n = _g(m.group(1))
            if 0 < n <= 25:
                uit.append((n, f"{n} tot {_g(m.group(2))} jaar" if m.group(2) else f"{n} jaar" + (" of meer" if re.search(r"\+|or more|of meer|plus", m.group(0)) else "")))
    return max(uit) if uit else None


def ervaring(titel, eis, alles, sch=0, maxj=4):
    j = jaren(eis, True) or jaren(alles[:9000])
    if j:
        n, zin = j
        if n <= 2:
            return "laag", n, "Vraagt " + zin
        if n == 3 and re.search(r"sterke motivatie|heb je minder|encourage you to apply|even if you", eis + alles[:6000], re.I):
            return "mits", n, "Vraagt " + zin + ", minder is bespreekbaar"
        if n == 3:
            return "drie", n, "Vraagt " + zin
        return ("boven" if n <= maxj else "teveel"), n, "Vraagt " + zin
    if re.search(r"\b(junior|graduate|starter|trainee|associate|young professional)", titel, re.I):
        return "laag", None, "Instapniveau volgens de titel"
    if re.search(r"enige (werk)?ervaring|eerste (relevante )?werkervaring|recent(ly)? graduat|pas afgestudeerd|entry.level|some experience|geen ervaring", eis or alles, re.I):
        return "laag", None, "Weinig ervaring gevraagd"
    if re.search(r"ruime (werk|praktijk)?-?\s?ervaring|extensive experience|substantial experience|experienced (?:project|programme|program|product|security)|aantoonbare praktijkervaring|significant experience|je bent ervaren|ervaren (?:professional|adviseur|analist)", eis or alles, re.I):
        return "ruim", None, "Vraagt ruime ervaring"
    if sch >= 12:
        return "boven", None, "Schaal " + str(sch) + " wijst op een zwaardere functie"
    return "onbekend", None, "Geen aantal jaren genoemd"


TECH = re.compile(r"(degree|diploma|opleiding|background|achtergrond|studie|master|bachelor|bsc|msc)[^.;•]{0,80}(engineering|technical|technische|computer science|informatica|physics|natuurkunde|"
                  r"electrical|mechanical|aerospace|elektrotechniek|werktuigbouw|ict)|technisch(e)? (opleiding|achtergrond|studie|bagage|expert)|gedegen technische", re.I)
BREED = re.compile(r"business|bedrijfskund|bestuurskund|political|politic|social|international relations|internationale betrekkingen|veiligheidskunde|communication|"
                   r"any (field|discipline)|willekeurige|management studies|rechten|law", re.I)


def technisch(eis):
    m = TECH.search(eis or "")
    if not m:
        return 0
    return 0 if BREED.search(eis[max(0, m.start() - 60):m.end() + 160]) else 1


def taal_te_ver(rs, eis):
    """Vloeiend Duits of een andere taal verplicht, of een vacature die zelf in die taal is."""
    for naam, w in (("Duits", r"german|deutsch"), ("Frans", r"french|français"), ("Zweeds", r"swedish"), ("Spaans", r"spanish"), ("Oekraïens", r"ukrainian"), ("Pools", r"polish")):
        for m in re.finditer(r"(fluent|fluency|native|business.fluent|proficien\w+|excellent|c1|c2|very good|strong|verhandlungssicher\w*|fließend\w*)[^.;•]{0,45}\b(" + w + r")\b", eis, re.I):
            om = eis[max(0, m.start() - 60):m.end() + 70]
            if not re.search(r"\bplus\b|advantage|nice|preferred|desirable|working knowledge|or (dutch|english)|\bpre\b|bonus", om, re.I):
                return "Vloeiend " + naam + " gevraagd"
    t = " " + " ".join(rs)[:5000].lower() + " "
    if sum(t.count(w) for w in (" und ", " der ", " die ", " für ", " mit ", " wir ")) > 28 and t.count(" the ") < 10 and t.count(" het ") < 6:
        return "Vacature in het Duits"
    if sum(t.count(w) for w in (" les ", " des ", " et ", " pour ", " une ", " vous ")) > 28 and t.count(" the ") < 10:
        return "Vacature in het Frans"
    return ""


def contract(t):
    if re.search(r"uitzicht op (een )?(vast|onbepaalde)|vaste aanstelling|vast contract|voor onbepaalde tijd|permanent (contract|employ|position)|vaste medewerker", t, re.I):
        return 1, "Uitzicht op vast" if re.search(r"uitzicht op", t, re.I) else "Vast"
    m = re.search(r"tijdelijke aanstelling|fixed.term|bepaalde tijd|temporary (contract|position)", t, re.I)
    return (0, "Tijdelijk") if m else (None, "Niet genoemd")


MND = "januari februari maart april mei juni juli augustus september oktober november december".split()
MEN = "january february march april may june july august september october november december".split()


def datum(t):
    """'4 januari 2027' of '2026-12-16T..' naar ISO."""
    if not t:
        return ""
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", str(t))
    if m:
        return m.group(0)
    m = re.search(r"(\d{1,2})\s+([a-zé]+)\.?\s+(20\d\d)", str(t), re.I)
    if m:
        w = m.group(2).lower()
        for l in (MND, MEN):
            for i, x in enumerate(l):
                if x == w or (len(w) >= 3 and x.startswith(w[:3])):
                    return f"{m.group(3)}-{i + 1:02d}-{int(m.group(1)):02d}"
    return ""


def start(t):
    """Alleen als er echt een startdatum van de baan staat, niet een sluitdatum."""
    m = re.search(r"\b(?:startdatum|start date|ingangsdatum|in dienst (?:per|vanaf)|(?:je |we )?start(?:en|t)? (?:je )?(?:per|op|in|vanaf|on)|starting (?:in|on|from))[^.\n]{0,18}?((?:\d{1,2}\s+)?(?:" + "|".join(MND + MEN) + r")\s+20\d\d)", t, re.I)
    return m.group(1).lower() if m else ""


def salaris(t):
    m = re.search(r"€\s?(\d{1,3}[.,]\d{3}|\d{4,6})(?:[.,]\d{2}|,-)?\s*(?:-|–|tot|to|en|and)\s*€?\s?(\d{1,3}[.,]\d{3}|\d{4,6})", t)
    if not m:
        return ""
    a, b = (int(re.sub(r"\D", "", x)) for x in m.groups())
    if a < 1500 or b < a or b > 250000:
        return ""
    f = lambda n: "€" + f"{n:,}".replace(",", ".")
    return f(a) + " tot " + f(b) + (" per jaar" if a > 15000 else "")
