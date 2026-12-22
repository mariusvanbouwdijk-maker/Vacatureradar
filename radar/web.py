"""Rustig en netjes pagina's ophalen: eigen naam, pauzes per site, robots.txt, geen omwegen bij een blokkade."""
import threading, time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import requests

NAAM = "Commandocentrum/1.0 (persoonlijke vacaturezoeker, een keer per dag)"
OPEN_API = ("boards-api.greenhouse.io", "boards-api.eu.greenhouse.io", "api.lever.co", "api.ashbyhq.com")
PAUZE = {"www.werkenvoornederland.nl": .8, "werkenbijdefensie.nl": 1.0, "jobs.nif.fund": 1.0}
_l, _slot, _robots = threading.Lock(), {}, {}


class Geblokkeerd(Exception):
    pass


class Web:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": NAAM, "Accept-Language": "nl,en;q=0.8"})

    def _wacht(self, host):
        with _l:
            nu = time.time()
            t = max(nu, _slot.get(host, 0))
            _slot[host] = t + PAUZE.get(host, .35)
        if t > nu:
            time.sleep(t - nu)

    def mag(self, url):
        d = urlsplit(url)
        if d.netloc in OPEN_API:
            return True
        with _l:
            r = _robots.get(d.netloc)
        if r is None:
            r = RobotFileParser()
            try:
                a = self.s.get(f"{d.scheme}://{d.netloc}/robots.txt", timeout=20)
                r.parse(a.text.splitlines() if a.status_code == 200 and "<html" not in a.text[:300].lower() else [])
            except requests.RequestException:
                r.parse([])
            with _l:
                _robots[d.netloc] = r
        return r.can_fetch("Commandocentrum", url)

    def haal(self, url, post=None, robots=True, **kw):
        if robots and not self.mag(url):
            raise Geblokkeerd("robots.txt staat dit niet toe")
        host, fout = urlsplit(url).netloc, None
        for n in range(3):
            self._wacht(host)
            try:
                a = self.s.post(url, json=post, timeout=40, **kw) if post is not None else self.s.get(url, timeout=40, **kw)
                if a.status_code in (429, 500, 502, 503, 504) and n < 2:
                    time.sleep(min(30, int(a.headers.get("Retry-After", "0") or 0) if a.headers.get("Retry-After", "0").isdigit() else 0) or 4 * (n + 1))
                    continue
                if a.status_code in (401, 403, 406, 429):
                    raise Geblokkeerd(f"de site weigert automatisch zoeken ({a.status_code})")
                a.raise_for_status()
                return a
            except (requests.ConnectionError, requests.Timeout) as e:
                fout = e
                time.sleep(2 * (n + 1))
        raise fout or RuntimeError("geen antwoord")
