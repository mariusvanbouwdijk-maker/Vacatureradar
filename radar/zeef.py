"""Bepaalt per vacature of hij meedoet, welk onderwerp erbij hoort en waar hij zit."""
import re

NL = "netherlands|nederland|holland|amsterdam|den haag|the hague|'s-gravenhage|rijswijk|delft|rotterdam|schiedam|zoetermeer|leiden|katwijk|noordwijk|utrecht|amersfoort|soesterberg|hengelo|enschede|eindhoven|veldhoven|huizen|hilversum|hoofddorp|schiphol|haarlem|diemen|duivendrecht|gorinchem|vlissingen|den helder|tiel|breda|tilburg|arnhem|nijmegen|apeldoorn|groningen|marknesse|petten|alkmaar|almere|zwolle|deventer|maastricht|'s-hertogenbosch|den bosch|dordrecht|woerden|ede\\b|huis ter heide|bunnik|nieuw-vennep|maasland|voorburg|gouda|leeuwarden|soest\\b|oirschot|volkel|gilze|steenwijk|harderwijk|ypenburg"
EU = "belgi|brussel|bruxelles|antwerp|ghent|leuven|germany|deutschland|duitsland|berlin|berlijn|munich|münchen|hamburg|bonn|cologne|köln|frankfurt|stuttgart|ulm|bremen|france|paris|toulouse|united kingdom|\\buk\\b|england|london|bristol|farnborough|oxford|cambridge, uk|scotland|edinburgh|ireland|dublin|denmark|copenhagen|aarhus|sweden|stockholm|gothenburg|norway|oslo|kongsberg|finland|helsinki|estonia|tallinn|latvia|riga|lithuania|vilnius|poland|warsaw|warszawa|kraków|krakow|czech|prague|slovak|austria|vienna|wien|switzerland|zurich|zürich|bern\\b|geneva|spain|madrid|barcelona|portugal|lisbon|italy|rome|milan|greece|athens|romania|bucharest|bulgaria|hungary|budapest|luxembourg|ukraine|kyiv|\\beurope\\b|\\beu\\b"
NL, EU = re.compile(NL, re.I), re.compile(EU, re.I)
_nl2 = re.compile(r"(?:^|[,;(]\s*)(?:NL|NLD)\b")


def past(woord, tekst):
    """Korte woorden moeten aan het begin van een woord staan, lange mogen overal in een samenstelling zitten."""
    if len(woord.strip()) >= 6:
        return woord in tekst
    return re.search(r"(?<!\w)" + re.escape(woord), tekst) is not None


def regio(p, voorkeur):
    l = p.lower()
    if any(x in l for x in voorkeur):
        return "pref"
    if NL.search(p) or _nl2.search(p):
        return "ver"
    return "eu" if EU.search(p) else ""


def plaats_kort(p):
    d = [x.strip(" ,") for x in re.split(r"\s*;\s*", p) if x.strip(" ,")]
    nl = [x for x in d if NL.search(x) or _nl2.search(x)]
    d = list(dict.fromkeys(nl or [x for x in d if EU.search(x)] or d))
    d = [re.sub(r",?\s*(the )?(netherlands|nederland|NLD|NL)$", "", x, flags=re.I).strip(" ,-") or "Nederland" for x in d]
    return " of ".join(d[:2]) + (" e.a." if len(d) > 2 else "")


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


def baan(titel, th):
    if th == "intel":
        return "mens" if re.search(r"project|programma|programme|account|manager|liaison|bureauhoofd|adviseur", titel, re.I) else "analyse"
    return "analyse" if re.search(r"analist|analyst|analyse|onderzoeker|researcher", titel, re.I) else "mens"
