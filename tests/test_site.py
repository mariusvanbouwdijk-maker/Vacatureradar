"""Test de website op telefoon en laptop met een nagemaakte GitHub. Gebruik: python tests/test_site.py pad/naar/staat.json [map voor schermafdrukken]"""
import base64, functools, http.server, json, os, shutil, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
from radar import mail, slot
WW, foto = "test wachtwoord vier woorden", Path(sys.argv[2]) if len(sys.argv) > 2 else None
staat = json.loads(Path(sys.argv[1]).read_text())
C = json.loads((W / "instellingen.json").read_text())
B = json.loads((W / "bronnen.json").read_text())["bronnen"]
staat.pop("alle_weg", None)
staat.update(std={k: C[k] for k in ("gewichten", "schalen", "buitenland_vanaf", "aftrek_techniek", "bonus_traineeship", "start", "buitenland_aftrek", "buitenland_max", "aftrek_vk", "zware_functies", "bonus_afdeling", "werkgever_waarde", "ervaring_waarde")}, repo="test/radar", token="nep", zelf=[[b["naam"], b["zelf"]] for b in B if b.get("zelf")])
staat["bijna"] = [x if len(x) > 3 else [*x, "https://example.org"] for x in staat["bijna"]]
staat["bronnen"][0].update(ok=False, melding="test: <b>niet</b> bereikbaar")
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(W / "site", www); (www / "data").mkdir()
zout = b"0123456789abcdef"; key = slot.sleutel(WW, zout)
(www / "data/state.enc").write_text(json.dumps(slot.dicht(staat, key, zout)))
(www / "data/status.json").write_text(json.dumps({"tijd": staat["tijd"], "klaar": True, "aantal": len(staat["vac"])}))
class S(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(S, directory=str(www)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/"
GH = {"sha": None, "body": None, "put": 0, "conflict": 0}
def github(r):
    q = r.request
    if q.method == "OPTIONS": return r.fulfill(status=204, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"})
    h = {"access-control-allow-origin": "*", "content-type": "application/json"}
    if "dispatches" in q.url: return r.fulfill(status=204, headers=h)
    if q.method == "PUT":
        d = q.post_data_json
        if GH["conflict"]: GH["conflict"] = 0; return r.fulfill(status=409, headers=h, body="{}")
        if GH["sha"] != d.get("sha"): return r.fulfill(status=409, headers=h, body="{}")
        GH.update(sha=str(int(GH["sha"] or 0) + 1), body=d["content"], put=GH["put"] + 1)
        return r.fulfill(status=200, headers=h, body=json.dumps({"content": {"sha": GH["sha"]}}))
    if GH["sha"] is None: return r.fulfill(status=404, headers=h, body="{}")
    r.fulfill(status=200, headers=h, body=json.dumps({"sha": GH["sha"], "content": GH["body"]}))
def ontsleutel(): return slot.open_(json.loads(base64.b64decode(GH["body"])), key)
fouten, goed = [], 0
def ok(naam, w):
    global goed
    if w: goed += 1
    else: fouten.append(naam); print("MIS:", naam)
def breedte(p, naam):
    b = p.evaluate("[document.documentElement.scrollWidth, innerWidth]"); ok(f"{naam}: niet breder dan het scherm {b}", b[0] <= b[1])
def schiet(p, naam, **k):
    if foto: foto.mkdir(exist_ok=True); p.screenshot(path=str(foto / f"{naam}.png"), **k)
man = json.loads((W / "site/manifest.webmanifest").read_text()); ok("app op het beginscherm klopt", man["name"] == "Commandocentrum" and all((W / "site" / i["src"]).exists() for i in man["icons"]))
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"])
    def nieuw(naam, w, h, kleur="light", tel=False):
        c = br.new_context(viewport={"width": w, "height": h}, color_scheme=kleur, has_touch=tel, is_mobile=tel, device_scale_factor=2 if tel else 1, reduced_motion="reduce", service_workers="block")
        c.route("https://api.github.com/**", github); p = c.new_page(); kleur == "dark" and p.add_init_script("localStorage.setItem('kleur', 'dark')")
        p.on("pageerror", lambda e: ok(f"{naam}: fout {e}", False)); p.on("console", lambda m: m.type == "error" and "409" not in m.text and "404" not in m.text and ok(f"{naam}: console {m.text}", False))
        return c, p
    def binnen(p):
        p.goto(URL); p.fill("#ww", WW); p.click("#in button"); p.wait_for_selector("#app:not([hidden]) .card", timeout=15000)
    tc, t = nieuw("telefoon", 375, 780, tel=True)
    t.goto(URL); t.wait_for_selector("#ww"); schiet(t, "tel-inlog"); t.fill("#ww", "fout wachtwoord"); t.click("#in button"); t.wait_for_selector("#fout:not([hidden])"); ok("verkeerd wachtwoord geweigerd", t.locator("#app").is_hidden())
    binnen(t); n0 = t.locator(".card").count(); ok(f"kaarten zichtbaar ({n0})", n0 > 15); zicht = t.locator(".card:visible").count(); ok(f"alleen de beste staan open ({zicht})", 0 < zicht < n0 and t.locator(".rest summary").inner_text().startswith(f"Nog {n0 - zicht} ")); breedte(t, "tel lijst"); schiet(t, "tel-start"); t.screenshot(path="/tmp/x.png") if False else None
    ok("html uit bronnen wordt niet uitgevoerd", t.locator("#src b").count() == 0)
    ok("geen bewaarknop bij MIVD of AIVD", t.evaluate("[...document.querySelectorAll('.card')].filter(c=>/^(MIVD|AIVD)$/.test(c.querySelector('small').textContent)).every(c=>!c.querySelector('[data-a=save],[data-a=gone]'))"))
    gewoon = t.locator(".card:has([data-a=save])"); id1 = gewoon.nth(0).get_attribute("data-id"); gewoon.nth(0).locator("[data-a=save]").click()
    id2 = gewoon.nth(1).get_attribute("data-id"); gewoon.nth(1).locator(".open").click(); t.click("#dlg [data-a=gone]"); t.wait_for_selector("#toast:not([hidden])"); breedte(t, "tel melding"); schiet(t, "tel-weg"); ok("weggeklikt", t.locator(".card").count() == n0 - 1)
    t.click("#toast [data-w3=onderwerp]"); t.wait_for_timeout(3600); ok("naar GitHub gestuurd", GH["put"] >= 1); d = ontsleutel(); ok("versleuteld en compleet", d["m"][id1]["s"] == 1 and d["m"][id2]["g"] == 1 and d["m"][id2]["w"] == ["onderwerp"])
    ok("niets leesbaar opgeslagen", b"onderwerp" not in base64.b64decode(GH["body"]))
    t.locator(f".card[data-id='{id1}'] .open").click(); t.wait_for_selector("#dlg[open]"); t.fill("#note", "Bellen met Jan"); t.locator("#note").blur(); breedte(t, "tel detail"); schiet(t, "tel-detail"); t.click("#dlg [data-close]")
    for h in ("bewaard", "week", "vooruitblik", "events", "open", "meer"):
        t.goto(URL + "#" + h); t.wait_for_timeout(250); breedte(t, "tel " + h); schiet(t, "tel-" + h, full_page=True)
    t.wait_for_timeout(3000)  # de telefoon stuurt wijzigingen na 2,5 seconde door
    ok("ingelogd gebleven", t.locator("#app").is_visible())
    ok("nergens meer een radar", t.evaluate("!/radar/i.test(document.body.innerText.replace(/robin radar/ig,''))") and t.locator("#radar,.sweep,.logo").count() == 0)
    lc, l = nieuw("laptop", 1280, 820); binnen(l); w = mail.Weging(C, {}); op_site = dict(l.evaluate("[...document.querySelectorAll('.card')].map(c=>[c.dataset.id,+c.querySelector('.ring').textContent])")); hier = {v["id"]: w.score(v) for v in staat["vac"] if v["id"] in op_site}
    ok(f"mail en site geven dezelfde scores {[(k, op_site[k], hier[k]) for k in hier if op_site[k] != hier[k]][:5]}", hier == op_site); schiet(l, "lap-start"); breedte(l, "lap lijst")
    ok("laptop kent keuze van telefoon", l.locator(f".card[data-id='{id1}'] [data-a=save]").get_attribute("aria-pressed") == "true" and l.locator(f".card[data-id='{id2}']").count() == 0)
    l.locator(f".card[data-id='{id1}'] .open").click(); ok("notitie is mee", l.input_value("#note") == "Bellen met Jan"); schiet(l, "lap-detail"); l.click("#dlg [data-close]")
    l.goto(URL + "#week"); l.wait_for_timeout(300); breedte(l, "lap week"); schiet(l, "lap-week", full_page=True)
    knop = l.locator(".oord [data-r='-1']"); k = knop.count(); ok(f"weekcheck toont oordelen ({k})", k >= 3)
    for i in range(3):
        l.locator(".oord").nth(i).locator("[data-r='-1']").click(); l.locator(".oord").nth(i).locator("[data-w2=zwaar]").click()
    ok("voorstel na drie keer te zwaar", l.locator("text=Laat haalbare ervaring zwaarder wegen").count() == 1); schiet(l, "lap-voorstel", full_page=True)
    l.locator("[data-ja]").first.click(); l.wait_for_timeout(200); ok("wijziging in logboek", l.locator(".log [data-terug]").count() == 1)
    l.click("[data-k=log] > summary"); l.locator("[data-terug]").first.click(); l.wait_for_timeout(150); ok("teruggedraaid", l.locator(".log .terug").count() == 1)
    GH["conflict"] = 1; l.click("#rond"); l.wait_for_timeout(4200); ok("conflict opgelost", l.locator("#b-sync.mis").count() == 0 and len(ontsleutel()["wk"]) == 1); ok("stip weg na afronden", l.locator("#nav em").count() == 0)
    l.goto(URL); l.wait_for_timeout(200); l.click("#b-f"); l.wait_for_timeout(400); schiet(l, "lap-filter"); aantal = l.evaluate("[...document.querySelectorAll('#filters .ck span')].map(x=>+x.textContent)"); tot = l.locator(".card").count(); ok("geen filter dat voor alles geldt", aantal and all(0 < x < tot for x in aantal))
    l.locator("[data-f=ty]").first.click(); l.click("#klaar"); ok("filter werkt en is te zien", l.locator(".card").count() == aantal[0] and l.locator("#actief .pill").count() == 1 and l.locator("#filters").is_hidden()); l.click("#actief .pill"); ok("filter weg met één klik", l.locator(".card").count() == tot)
    l.click("#b-f"); l.keyboard.press("Escape"); ok("filter dicht met Escape", l.locator("#filters").is_hidden())
    l.click("#b-menu"); l.click("#b-cfg"); l.wait_for_selector("#cfg[open]"); ok("instellingen beginnen dicht", l.locator("#cfg input:visible").count() == 0); schiet(l, "lap-aanpassen"); volg = "[...document.querySelectorAll('.card')].map(b=>b.dataset.id+b.querySelector('.ring').textContent).join()"; v0 = l.evaluate(volg)
    l.evaluate("(()=>{const s=document.querySelector('[data-s=\"th.programma\"]');s.value=0;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}))})()"); ok("schuif verandert de scores", v0 != l.evaluate(volg))
    l.click("#cfg [data-close]"); l.goto(URL + "#meer"); l.wait_for_timeout(200); schiet(l, "lap-meer", full_page=True); l.click("[data-k=out] > summary"); l.locator("[data-erbij]").first.click(); l.click("#zoeknu"); l.wait_for_timeout(300); ok("zoek nu start", "wordt gezocht" in l.inner_text("#toast"))
    l.goto(URL + "#vooruitblik"); l.wait_for_timeout(200); schiet(l, "lap-vooruitblik", full_page=True)
    sc, s = nieuw("menu", 1280, 820); binnen(s); ok("menu begint dicht", s.locator("#nav a").first.is_hidden() and s.evaluate("document.getElementById('menu').inert")); s.click("#b-menu"); ok("menu gaat open", s.locator("#nav a").first.is_visible() and s.locator("#b-menu").inner_text().strip() == "Sluiten"); schiet(s, "lap-menu"); s.keyboard.press("Escape"); ok("menu dicht met Escape", s.locator("#nav a").first.is_hidden())
    s.click("#b-menu"); s.click("#nav a[href='#events']"); s.wait_for_timeout(150); ok("menu brengt je naar een pagina", s.evaluate("location.hash") == "#events" and s.locator("#p-events").is_visible() and s.locator("#nav a").first.is_hidden())
    s.locator("[data-th]").first.click(); s.wait_for_timeout(300); ok("onderwerp in de voettekst filtert de lijst", s.evaluate("location.hash") == "#vacatures" and s.inner_text("#cnt") == "Gevonden" and s.locator("#actief .pill").count() == 1)
    s.mouse.wheel(0, 1500); s.wait_for_timeout(300); ok("bovenbalk verschijnt bij scrollen", s.evaluate("document.documentElement.className").split() == ["klein", "balk"]); schiet(s, "lap-balk"); s.click("#b-f2"); ok("filter ook vanuit de bovenbalk", s.locator("#filters").is_visible()); s.keyboard.press("Escape")
    s.keyboard.press("Control+k"); s.fill("#cq", "weekch"); s.keyboard.press("Enter"); s.wait_for_timeout(200); ok("snel zoeken springt naar een pagina", s.evaluate("location.hash") == "#week" and s.locator("#cmd").is_hidden())
    s.click("#b-menu"); s.click("#b-cfg"); s.click("#cfg [data-k=kleur] > summary"); s.locator("#cfg [name=kleur][value=dark]").click(); s.reload(); s.wait_for_selector(".oord"); ok("donker blijft staan", s.evaluate("document.documentElement.dataset.theme") == "dark")
    dc, dd = nieuw("donker", 1280, 820, "dark"); binnen(dd); schiet(dd, "lap-donker"); tc2, t2 = nieuw("tel donker", 375, 780, "dark", True); binnen(t2); schiet(t2, "tel-donker"); t2.click("#b-f"); t2.wait_for_timeout(300); schiet(t2, "tel-filter"); breedte(t2, "tel filter")
    tb, tt = nieuw("tablet", 820, 1100, tel=True); binnen(tt); breedte(tt, "tablet"); schiet(tt, "tablet")
    t.goto(URL + "#meer"); t.click("#uitlog"); t.wait_for_selector("#ww"); ok("uitloggen werkt", True)
    (www / "data/state.enc").unlink(); (www / "data/status.json").write_text('{"klaar":false,"aantal":55}'); sc, s = nieuw("instellen", 375, 780, tel=True); s.goto(URL); s.wait_for_selector("ol"); breedte(s, "instellen"); schiet(s, "tel-instellen", full_page=True)
    br.close()
print(goed, "goed,", len(fouten), "mis"); sys.exit(bool(fouten))
