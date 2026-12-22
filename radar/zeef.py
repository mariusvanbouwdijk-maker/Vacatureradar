"""Bepaalt per vacature of hij meedoet, welk onderwerp erbij hoort en waar hij zit."""
import re

NL = "netherlands|nederland|holland|amsterdam|den haag|the hague|'s-gravenhage|rijswijk|delft|rotterdam|schiedam|zoetermeer|leiden|katwijk|noordwijk|utrecht|amersfoort|soesterberg|hengelo|enschede|eindhoven|veldhoven|huizen|hilversum|hoofddorp|schiphol|haarlem|diemen|duivendrecht|gorinchem|vlissingen|den helder|tiel|breda|tilburg|arnhem|nijmegen|apeldoorn|groningen|marknesse|petten|alkmaar|almere|zwolle|deventer|maastricht|'s-hertogenbosch|den bosch|dordrecht|woerden|ede\\b|huis ter heide|bunnik|nieuw-vennep|maasland|voorburg|gouda|leeuwarden|soest\\b|oirschot|volkel|gilze|steenwijk|harderwijk|ypenburg|eemshaven|delfzijl|assen\\b|emmen\\b|heerlen|venlo|roermond|helmond|roosendaal|bergen op zoom|middelburg|terneuzen|zaandam|zaanstad|purmerend|hoorn\\b|lelystad|veenendaal|nieuwegein|houten\\b|zeist|capelle aan|vlaardingen|barendrecht|ridderkerk|ijmuiden|velsen|beverwijk|heerenveen|drachten|maasvlakte|nieuwegein"
EU = "belgi|brussel|bruxelles|antwerp|ghent|leuven|germany|deutschland|duitsland|berlin|berlijn|munich|münchen|hamburg|bonn|cologne|köln|frankfurt|stuttgart|ulm|bremen|france|paris|toulouse|united kingdom|\\buk\\b|england|london|bristol|farnborough|oxford|cambridge, uk|scotland|edinburgh|ireland|dublin|denmark|copenhagen|aarhus|sweden|stockholm|gothenburg|norway|oslo|kongsberg|finland|helsinki|estonia|tallinn|latvia|riga|lithuania|vilnius|poland|warsaw|warszawa|kraków|krakow|czech|prague|slovak|austria|vienna|wien|switzerland|zurich|zürich|bern\\b|geneva|spain|madrid|barcelona|portugal|lisbon|italy|rome|milan|greece|athens|romania|bucharest|bulgaria|hungary|budapest|luxembourg|ukraine|kyiv|\\beurope\\b|\\beu\\b"
NL, EU = re.compile(NL, re.I), re.compile(EU, re.I)
_nl2 = re.compile(r"(?:^|[,;(]\s*)(?:NL|NLD)\b")


def past(woord, tekst):
    """Korte woorden moeten aan het begin van een woord staan, lange mogen overal in een samenstelling zitten."""
    if len(woord.strip()) >= 6:
        return woord in tekst
    return re.search(r"(?<!\w)" + re.escape(woord), tekst) is not None


def regio(p, voorkeur, dichtbij=()):
    l = p.lower()
    if any(x in l for x in dichtbij):
        return "ams"
    if any(x in l for x in voorkeur):
        return "pref"
    if NL.search(p) or _nl2.search(p):
        return "ver"
    return "eu" if EU.search(p) else ""


LANDEN = {"germany": "Duitsland", "united kingdom": "Verenigd Koninkrijk", "uk": "Verenigd Koninkrijk", "france": "Frankrijk", "belgium": "België", "denmark": "Denemarken", "sweden": "Zweden", "norway": "Noorwegen", "spain": "Spanje",
          "italy": "Italië", "poland": "Polen", "austria": "Oostenrijk", "switzerland": "Zwitserland", "estonia": "Estland", "greece": "Griekenland", "ukraine": "Oekraïne", "portugal": "Portugal", "finland": "Finland", "ireland": "Ierland", "deutschland": "Duitsland"}


STEDEN = {"london": "Londen", "munich": "München", "berlin": "Berlijn", "paris": "Parijs", "warsaw": "Warschau", "brussels": "Brussel", "copenhagen": "Kopenhagen", "the hague": "Den Haag", "'s-gravenhage": "Den Haag", "vienna": "Wenen", "rome": "Rome", "lisbon": "Lissabon"}


def plaats_kort(p):
    m = re.search(r"\d+\w* te ([A-Z][\w' ]+)", p)
    if m:
        return m.group(1).strip()
    if re.search("frederikkazerne", p, re.I):
        return "Den Haag"
    d = [x.strip(" ,") for x in re.split(r"\s*;\s*|\s+or\s+", p) if x.strip(" ,")]
    nl = [x for x in d if NL.search(x) or _nl2.search(x)]
    uit = []
    for x in nl or [x for x in d if EU.search(x)] or d:
        k = [re.sub(r"(?i)(?<!\bthe)\s+(netherlands|nederland)$", "", y.strip()) for y in x.split(",") if y.strip()]
        if nl:
            k = [STEDEN.get(y.lower(), y) for y in k if not re.fullmatch(r"(the )?(netherlands|nederland)|nld?|(noord|zuid)-holland|utrecht", y, re.I) or y == k[0] and not re.search("netherl|nederl", y, re.I)] or ["Nederland"]
            uit.append(k[0])
        else:
            land = next((LANDEN[y.lower()] for y in k if y.lower() in LANDEN), "")
            k = [STEDEN.get(y.lower(), y) for y in k]
            uit.append(k[0] if not land or k[0].lower() in LANDEN else f"{k[0]}, {land}")
    uit = list(dict.fromkeys(LANDEN.get(x.lower(), x) for x in uit))
    if len(uit) > 1:
        uit = list(dict.fromkeys(x.split(",")[0] for x in uit))
    return " of ".join(uit[:2]) + (" en meer" if len(uit) > 2 else "")


def titel_net(t):
    t = re.sub(r"\((all genders?|[mfwvdx](/[mfwvdx]){1,3}|\d{5,7}|remote|hybrid)\)|\b[mfw]/[mfw]/[dx]\b", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .,-–|")
    return t[:1].upper() + t[1:]


def titel_weg(titel, c):
    l = f" {titel.lower()} "
    if any(past(x, l) for x in c["titel_toch"] + c.get("altijd", [])):
        return ""
    for reden, ws in c["titel_weg"].items():
        for x in ws:
            if past(x, l):
                return reden
    return ""


def thema(titel, tekst, dienst, c):
    l = f" {titel.lower()} "
    for x in c.get("titel_negeren", []):
        l = l.replace(x, " ")
    raak = [k for k, o in c["onderwerpen"].items() if any(past(x, l) for x in o["woorden"])]
    if "handel" in raak:
        return "handel"
    if raak:
        k = max(raak, key=lambda k: (k != "programma", c["onderwerpen"][k]["waarde"]))
        if "crisis" in raak and k == "beleid":
            return "crisis"
        if dienst and k == "beleid" and re.search(r"analyse|weging|inlichting|osint", l):
            return "intel"
        return k
    if any(past(x, l) for x in c.get("altijd", [])):
        return "programma"
    if tekst:  # alleen bij het Rijk: titels zijn daar vaak algemeen
        t = tekst.lower()
        n = {k: sum(min(4, t.count(x)) for x in o["woorden"] if len(x) > 6) * o["waarde"] for k, o in c["onderwerpen"].items() if k in ("intel", "beleid", "crisis", "programma", "security")}
        k = max(n, key=n.get)
        if n[k] >= 3:
            return k
    return ""


def afdeling(titel, alles, o):
    """Bij welke afdeling hoort de functie echt? Vacatures noemen vaak ook andere afdelingen, die tellen niet mee."""
    for naam, x in o["afdelingen"].items():
        hier = rf"(aan de slag|werk(?:en|t|zaamheden)?\b|geplaatst|verricht|bevindt zich|terecht|deel uit|onderdeel|als [\w -]{{4,60}}?)[^.]{{0,170}}\b(?:bij|binnen|van|in)\b[^.]{{0,60}}(?:{x})"
        if re.search(x, titel) or re.search(hier, alles) or len(re.findall(x, alles)) >= 3:
            return naam
    return ""


def overheid(titel, rol, alles, o, beleid):
    """Geeft (onderwerp, afdeling) of (None, '') als de functie niet over strategie, inlichtingen, internationaal of innovatie gaat."""
    if re.search(o["titel_nee"], titel, re.I) and not re.search(r"innovat", titel, re.I):
        return None, ""
    afd = afdeling(titel, alles, o)
    ict = len(re.findall(o["ict"], rol)) >= 3
    if re.search(r"inlichting|intelligence|osint|weging|dreiging|anal[iy]st|analyse|assessment", titel, re.I):
        return ("intel" if not ict else None), afd
    if re.search(r"strateg|geopolit", titel, re.I):
        return "strategie", afd
    if re.search(o["titel_ja"], titel, re.I) or re.search(r"beleid|policy", titel, re.I) and (afd or beleid):
        return "beleid", afd
    if re.search(r"innovat", titel, re.I) and not ict:
        return "programma", afd
    if afd and not ict:
        return ("programma" if re.search(r"proje[ck]t|program", titel, re.I) else "strategie"), afd
    if re.search(r"proje[ck]t|program", titel, re.I) and not ict and len({x.lower()[:7] for x in re.findall(o["operationeel"], rol, re.I) + re.findall(o["defensiestaf"], alles)}) >= 2:
        return "programma", afd
    return None, ""


def baan(titel, th):
    if th == "intel":
        return "mens" if re.search(r"project|programma|programme|account|manager|liaison|bureauhoofd|adviseur", titel, re.I) else "analyse"
    return "analyse" if re.search(r"analist|analyst|analyse|onderzoeker|researcher", titel, re.I) else "mens"


STRENG = {"crisis": r"", "security": r"", "intel": r"threat|security|risk|geopolit|osint|inlichting|dreiging|intelligence (analyst|officer|specialist|advis)|strategisch analist",
          "pa": r"public affairs|government|overheid|geopolit|external affairs", "beleid": r"veiligheid|weerba|geopolit|crisis|openbare orde|ondermijn|dreiging|security"}


def raak_buiten(titel, th):
    """Buiten defensie telt alleen een titel die duidelijk over crisis, veiligheid of geopolitiek gaat."""
    return th in STRENG and re.search(STRENG[th], titel, re.I) is not None
