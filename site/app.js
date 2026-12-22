/* Commandocentrum. Alles draait in de browser: gegevens komen versleuteld binnen en gaan hier open met je wachtwoord. */
const $ = i => document.getElementById(i), esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const link = u => /^https:\/\//.test(u || '') ? esc(u) : '#';
const MND = 'jan feb mrt apr mei jun jul aug sep okt nov dec'.split(' '), MNL = 'januari februari maart april mei juni juli augustus september oktober november december'.split(' ');
const D = s => { const [y, m, d] = s.slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d) }, nl = s => { const d = D(s); return d.getDate() + ' ' + MND[d.getMonth()] };
const vandaag = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d }, dagen = s => Math.round((D(s) - vandaag()) / 864e5);
const kl = s => s.charAt(0).toLowerCase() + s.slice(1), mv = (n, a, b) => n + ' ' + (n === 1 ? a : b);

/* ---------- weergave, alleen op dit apparaat ---------- */
const kleur = () => { try { return localStorage.getItem('kleur') || 'auto' } catch { return 'auto' } };
const kleurAan = () => { const k = kleur(), h = document.documentElement; k === 'auto' ? h.removeAttribute('data-theme') : h.dataset.theme = k }; kleurAan();

/* ---------- slot: zelfde methode als radar/slot.py ---------- */
const b64 = b => { let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s) };
const un64 = s => Uint8Array.from(atob(s.replace(/\s/g, '')), c => c.charCodeAt(0));
const pomp = async (b, S) => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(S)).arrayBuffer());
async function maakSleutel(ww, zout, rondes) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(ww.trim()), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt: un64(zout), iterations: rondes }, k, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}
const maakOpen = async (p, k) => JSON.parse(new TextDecoder().decode(await pomp(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: un64(p.iv) }, k, un64(p.data)), new DecompressionStream('gzip'))));
async function maakDicht(o, k, zout, rondes) {
  const iv = crypto.getRandomValues(new Uint8Array(12)), r = await pomp(new TextEncoder().encode(JSON.stringify(o)), new CompressionStream('gzip'));
  return { v: 1, rondes, zout, iv: b64(iv), data: b64(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k, r)) };
}
/* ---------- opslag op dit apparaat (sleutel is niet uit te lezen, gegevens blijven versleuteld) ---------- */
const db = new Promise((ok, mis) => { const r = indexedDB.open('vacatureradar', 1); r.onupgradeneeded = () => r.result.createObjectStore('k'); r.onsuccess = () => ok(r.result); r.onerror = () => mis(r.error) }).catch(() => null);
const bak = (m, f) => db.then(d => d && new Promise(ok => { const r = f(d.transaction('k', m).objectStore('k')); r.onsuccess = () => ok(r.result); r.onerror = () => ok() }));
const lees = k => bak('readonly', s => s.get(k)), schrijf = (k, v) => bak('readwrite', s => s.put(v, k)), wis = k => bak('readwrite', s => s.delete(k));

/* ---------- toestand ---------- */
let X = null, key = null, zout = '', rondes = 6e5, V = [], sinds = 0;
let mijn = { v: 1, m: {}, set: {}, log: [], wk: {} };
let tab = 'vacatures', q = '', nu = null, laatste = null, F = {}, sort = 'n', oudPak = null, keuze = null, OV = null, klaarVoor = null;
const SU = 'Start-up of scale-up', GR = 'Groot defensiebedrijf', KI = 'Kennisinstituut', VI = 'Bedrijf buiten defensie', OVH = 'Overheid', ID = 'Inlichtingendienst', LO = 'Regionale overheid', DF = 'Ministerie van Defensie', CY = 'Cyberbedrijf';
const SOORT = { [SU]: 0, [GR]: 1, [KI]: 1, [VI]: 1, [CY]: 1, [DF]: 2, [OVH]: 2, [LO]: 2, [ID]: 3 };
let TYW = { [SU]: 1, [GR]: .95, [KI]: .75, [VI]: .5, [CY]: .5, [DF]: .75, [ID]: .75 }; /* instellingen.json gaat voor */
const EX = { laag: [1, 'Gevraagde ervaring is haalbaar', 1], onbekend: [.6, '', 1], mits: [.5, 'Vraagt 3 jaar, minder is bespreekbaar', 1], drie: [.45, 'Vraagt 3 jaar, net haalbaar', 1], boven: [.2, 'Vraagt meer ervaring dan je hebt', 0], ruim: [0, 'Vraagt veel ervaring', 0] };
const WL = { th: 'Onderwerp', e: 'Private defensie boven overheid', x: 'Haalbare ervaring', r: 'Regio', p: 'Met mensen werken', c: 'Uitzicht op vast' };
const RED = { onderwerp: 'Onderwerp', werkgever: 'Werkgever', zwaar: 'Te zwaar', tech: 'Te technisch', plaats: 'Plaats', verkoop: 'Verkoop', anders: 'Anders' };
const stil = v => v.ty === ID;
let STD = {};
const G = k => OV && k in OV ? OV[k] : mijn.set[k]?.v ?? STD[k];
const TN = k => X.onderwerpen[k]?.[0] || k, M = id => mijn.m[id] || {};

function standaard() {
  TYW = X.std.werkgever_waarde || TYW; for (const [k, n] of Object.entries(X.std.ervaring_waarde || {})) if (EX[k]) EX[k][0] = n;
  const s = X.std; STD = { eu: s.buitenland_vanaf, tech: s.aftrek_techniek, trainee: s.bonus_traineeship, euaf: s.buitenland_aftrek ?? 0, vk: s.aftrek_vk ?? 0, eumax: s.buitenland_max ?? 50, zwaar: s.zware_functies ?? 'alles', afd: s.bonus_afdeling ?? 0, woord: '', plus: '', zoek: '', erbij: '' };
  for (const [k, n] of Object.entries(s.gewichten)) STD['w.' + k] = n;
  for (const [k, o] of Object.entries(X.onderwerpen)) STD['th.' + k] = o[1];
  for (const [k, n] of Object.entries(TYW)) STD['ty.' + k] = n;
  for (const n of [9, 10, 11, 12]) STD['sch.' + n] = s.schalen.includes(n);
}
/* ---------- bewaren en gelijk houden ---------- */
let sha = null, klok = 0, bezig = null, vuil = false, sync = 'uit';
const nieuwer = (a = {}, b = {}) => { const u = { ...a }; for (const k in b) if (!u[k] || (b[k].t ?? b[k]) > (u[k].t ?? u[k])) u[k] = b[k]; return u };
function voegSamen(a, b) {
  const l = {}; for (const x of [...(a.log || []), ...(b.log || [])]) l[x.t] = { ...l[x.t], ...x, terug: (l[x.t]?.terug || x.terug) ? 1 : 0 };
  return { v: 1, m: nieuwer(a.m, b.m), set: nieuwer(a.set, b.set), wk: nieuwer(a.wk, b.wk), log: Object.values(l).sort((x, y) => x.t - y.t).slice(-150) };
}
const lokaal = async () => { if (key) await schrijf('mijn', await maakDicht(mijn, key, zout, rondes)) };
function bewaar() { vuil = true; lokaal(); clearTimeout(klok); klok = setTimeout(stuur, 2500) }
const zet = (k, v) => { mijn.set[k] = { v, t: Date.now() }; bewaar() };
function stel(k, v, tekst) { const van = G(k); if (van === v) return; let t = Date.now(); while (mijn.log.some(l => l.t === t)) t++; mijn.log.push({ t, tekst, k, van, naar: v, terug: 0 }); zet(k, v) }
function merk(v, o) {
  if (stil(v)) return;
  EU = null; mijn.m[v.id] = { ...M(v.id), ...o, t: Date.now(), i: { m: v.m, t: v.t, o: v.o, u: v.u, ty: v.ty, th: v.th, r: v.r, p: v.p, n: v.n, lane: v.lane, exp: v.exp } }; bewaar();
}
async function gh(pad, o = {}) {
  const r = await fetch('https://api.github.com/repos/' + X.repo + pad, { cache: 'no-store', ...o, headers: { Accept: 'application/vnd.github+json', Authorization: 'Bearer ' + X.token, 'X-GitHub-Api-Version': '2022-11-28' } });
  if (!r.ok && r.status !== 404) { const e = new Error('GitHub ' + r.status); e.status = r.status; throw e }
  return r;
}
async function haal() {
  const r = await gh('/contents/mijn.enc?ref=mijn&_=' + Date.now()); if (r.status === 404) { sha = null; return }
  const j = await r.json(); sha = j.sha; const p = JSON.parse(new TextDecoder().decode(un64(j.content)));
  try { mijn = voegSamen(mijn, await maakOpen(p, key)); oudPak = null } catch { if (p.zout !== zout) oudPak = p; else throw new Error('onleesbaar') }
}
function syncStand(s, t) { sync = s; const b = $('b-sync'); b.classList.toggle('bezig', s === 'bezig'); b.classList.toggle('mis', s === 'mis'); b.title = t || ''; b.setAttribute('aria-label', 'Bijwerken' + (t ? '. ' + t : '')) }
function stuur() {
  clearTimeout(klok); if (!X?.token || !key || !vuil) return Promise.resolve(); if (bezig) return bezig.then(stuur);
  return bezig = (async () => {
    syncStand('bezig');
    for (let n = 0; n < 4; n++) {
      vuil = false; const p = await maakDicht(mijn, key, zout, rondes);
      try {
        const r = await gh('/contents/mijn.enc', { method: 'PUT', body: JSON.stringify({ message: 'Bijgewerkt', branch: 'mijn', content: b64(new TextEncoder().encode(JSON.stringify(p))), ...(sha ? { sha } : {}) }) });
        if (r.status === 404) { const e = new Error('tak ontbreekt'); e.status = 404; throw e }
        sha = (await r.json()).content.sha; return syncStand('ok', 'Alles staat gelijk op je apparaten');
      } catch (e) {
        vuil = true; if (e.status === 409 || e.status === 422) { await haal().catch(() => { }); continue }
        return syncStand('mis', reden(e));
      }
    }
  })().finally(() => { bezig = null });
}
const reden = e => e.status === 401 || e.status === 403 || e.status === 404 ? 'Gelijk houden lukt niet: de sleutel RADAR_TOKEN is verlopen of heeft te weinig rechten' : 'Geen verbinding, je wijzigingen staan nog alleen op dit apparaat';
async function gelijk() {
  if (!X.token) return syncStand('uit', 'Bewaard op dit apparaat');
  syncStand('bezig'); try { const voor = JSON.stringify(mijn); await haal(); await lokaal(); if (JSON.stringify(mijn) !== voor) teken(); syncStand('ok', 'Alles staat gelijk op je apparaten'); if (vuil) stuur() } catch (e) { syncStand('mis', reden(e)) }
}

/* ---------- inloggen ---------- */
const json = async u => { const r = await fetch(u + '?_=' + Math.floor(Date.now() / 6e4), { cache: 'no-store' }); if (r.status === 404) return null; if (!r.ok) throw new Error(r.status); return r.json() };
async function begin() {
  let pak, st; try { [st, pak] = await Promise.all([json('data/status.json'), json('data/state.enc')]) } catch { return poort('<h1>Geen verbinding</h1><p>De gegevens zijn niet op te halen. Probeer het zo nog eens.</p><button class="pill p" id="weer">Probeer opnieuw</button>') }
  if (!pak) return instellen(st);
  zout = pak.zout; rondes = pak.rondes; const k = await lees('sleutel');
  if (k?.zout === zout) try { X = await maakOpen(pak, k.key); key = k.key; return start() } catch { }
  inloggen(pak);
}
function poort(h, breed) { $('app').hidden = true; $('poort').hidden = false; $('poort').innerHTML = `<div class="kaart${breed ? ' breed' : ''}">${h}</div>`; $('weer')?.addEventListener('click', () => location.reload()) }
function inloggen(pak) {
  poort('<h1>Commandocentrum</h1><form id="in" class="wk"><label>Wachtwoord<input type="password" id="ww" autocomplete="current-password" required></label><label class="ck"><input type="checkbox" id="ont" checked>Onthoud op dit apparaat</label><p class="fout" id="fout" role="alert" hidden></p><button class="pill p">Log in</button></form>');
  $('in').addEventListener('submit', async e => {
    e.preventDefault(); const b = e.submitter || $('in').querySelector('button'), ww = $('ww').value; b.disabled = true; b.textContent = 'Even openen'; $('fout').hidden = true;
    try {
      const k = await maakSleutel(ww, zout, rondes); X = await maakOpen(pak, k); key = k;
      if ($('ont').checked) await schrijf('sleutel', { key: k, zout }); else await wis('sleutel');
      start();
    } catch { b.disabled = false; b.textContent = 'Log in'; $('fout').textContent = 'Dit wachtwoord klopt niet.'; $('fout').hidden = false; $('ww').select(); const k = document.querySelector('.kaart'); k.classList.remove('schud'); void k.offsetWidth; k.classList.add('schud') }
  });
  $('ww').focus();
}
function instellen(st) {
  const [, g, r] = location.hostname.match(/^(.+)\.github\.io$/) ? [0, location.hostname.split('.')[0], location.pathname.split('/')[1]] : [0, '', ''], b = g ? `https://github.com/${g}/${r}` : '#';
  poort(`<h1>Nog één stap</h1><p>Het zoeken werkt en leverde bij de laatste ronde ${mv(st?.aantal || 0, 'vacature', 'vacatures')} op. Ze worden pas getoond als er een wachtwoord is ingesteld, zodat alleen jij ze kunt lezen.</p><ol><li>Open <a href="${b}/settings/secrets/actions/new" target="_blank" rel="noopener">de geheime instellingen van je project</a>.</li><li>Vul bij Name in: <b>RADAR_WACHTWOORD</b></li><li>Kies bij Secret een wachtwoord van minstens 12 tekens, bijvoorbeeld vier losse woorden. Klik op Add secret.</li><li>Open <a href="${b}/actions/workflows/radar.yml" target="_blank" rel="noopener">de zoekronde</a> en klik op Run workflow. Na een paar minuten kun je hier inloggen.</li></ol><button class="pill p" id="weer">Kijk opnieuw</button>`, 1);
}
async function start() {
  standaard(); const l = await lees('mijn');
  if (l) try { mijn = voegSamen(mijn, await maakOpen(l, key)) } catch { if (l.zout !== zout) oudPak = l }
  if (X.token) await Promise.race([haal().then(lokaal).catch(() => { }), new Promise(r => setTimeout(r, 2500))]);
  const nuu = Date.now(), b = mijn.set.bezoek?.v; if (!b || nuu - b > 144e5) { if (b) zet('bezoekv', b); zet('bezoek', nuu) } sinds = mijn.set.bezoekv?.v || 0;
  const slot = document.querySelector('.kaart'); if (slot && !rust.matches) await slot.animate({ transform: 'translateY(-34px) scale(.93)', opacity: 0 }, { duration: 240, easing: 'ease-in' }).finished;
  $('poort').hidden = true; $('poort').innerHTML = ''; $('app').hidden = false; document.body.classList.add('intro'); setTimeout(() => document.body.classList.remove('intro'), 1600);
  $('b-cmd').textContent = /Mac|iP/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'; gegevens(); teken(); ga(); gelijk(); document.fonts.ready.then(duim); veegtip();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => { });
}
/* ---------- gegevens ---------- */
const isNieuw = v => sinds ? Date.parse(v.eerst) > sinds : !!v.post && dagen(v.post) >= -7;
function startVan(v) {
  if (!v.start) return ['Niet genoemd', 0]; const m = v.start.match(/([a-z]+) (20\d\d)$/), i = MNL.concat('january february march april may june july august september october november december'.split(' ')).indexOf(m?.[1]) % 12;
  if (!m || i < 0) return ['Niet genoemd', 0]; const s = m[2] + '-' + String(i + 1).padStart(2, '0'), [a, b] = X.std.start; return s < a ? ['Begint te vroeg', -1] : s > b ? ['Begint later', 0] : ['Past in je periode', 1];
}
function gegevens() {
  V = X.vac.map(v => ({ ...v, werk: v.lane === 'mens' ? 'Met mensen' : 'Analyse', kans: EX[v.exp][2] ? 'Haalbaar' : 'Net boven mijn niveau', land: v.r === 'eu' ? 'Rest van Europa' : 'Nederland', thn: TN(v.th), st: startVan(v), begin: startVan(v)[0], soort: v.tr ? 'Traineeship' : v.ty === OVH || v.ty === LO || v.ty === ID ? 'Baan bij de overheid' : 'Baan bij een bedrijf' }));
}
/* ---------- score ---------- */
const woorden = k => String(G(k) || '').toLowerCase().split(',').map(x => x.trim()).filter(x => x.length > 1);
const brits = v => /^Londen$|Verenigd Koninkrijk$/i.test(v.p);
function score(v, uitleg) {
  const w = k => +G('w.' + k), sum = ['th', 'e', 'x', 'r', 'p', 'c'].reduce((a, k) => a + w(k), 0) || 1, t = +G('th.' + v.th) || 0, ty = +(G('ty.' + v.ty) ?? .5), e = EX[v.exp], naam = (v.t + ' ' + v.o).toLowerCase();
  const pts = w('th') * t + w('e') * ty + w('x') * e[0] + w('r') * ({ ams: 1, pref: .75, ver: .5 }[v.r] ?? .2) + w('p') * (v.lane === 'mens' ? 1 : .4) + w('c') * (v.c === 1 ? 1 : v.c === 0 ? 0 : .5);
  const pl = woorden('plus').filter(x => naam.includes(x)), n = Math.max(0, Math.min(100, Math.round(pts / sum * 100 - (v.tech ? +G('tech') : 0) + (v.tr ? +G('trainee') : 0) + (v.afd ? +G('afd') : 0) + (v.st[1] === 1 ? 5 : 0) + (pl.length ? 8 : 0) - (v.r === 'eu' ? +G('euaf') : 0) - (brits(v) ? +G('vk') : 0))));
  if (!uitleg) return n; const a = [], b = [];
  (t >= .7 ? a : b).push(t >= .7 ? 'Onderwerp dat hoog op je lijst staat' : 'Onderwerp dat lager op je lijst staat');
  if (v.tr) a.push('Traineeship'); if (ty >= 1) a.push('Privaat defensiebedrijf'); if (pl.length) a.push('Bevat jouw woord: ' + pl.join(', '));
  if (v.afd) a.push('Afdeling die je zoekt: ' + v.afd); if (v.kam) b.push('Politiek werk hoort erbij, zoals Kamerbrieven en debatten');
  if (v.r === 'ams') a.push('In of bij Amsterdam'); else if (v.r === 'pref') a.push('In de Randstad'); else b.push(brits(v) ? 'Verhuizen naar het Verenigd Koninkrijk, met werkvisum' : v.r === 'eu' ? 'Buiten Nederland, dus verhuizen' : 'Buiten de Randstad');
  if (e[1]) (v.exp === 'laag' ? a : b).push(e[1]); if (v.lane === 'mens') a.push('Veel contact en projecten');
  if (v.c === 1) a.push(/uitzicht/i.test(v.ct) ? 'Uitzicht op vast' : 'Direct vast'); if (v.c === 0) b.push('Tijdelijk, zonder uitzicht op vast');
  if (v.tech) b.push('Vraagt een technisch diploma');
  if (v.st[1] === 1) a.push('Startdatum past'); if (v.st[1] === -1) b.push('Begint te vroeg voor jou');
  return [a, b];
}
const zwaarOk = v => !['boven', 'ruim'].includes(v.exp) || G('zwaar') === 'alles' || (G('zwaar') === 'privaat' && [SU, GR].includes(v.ty));
const gewoon = v => (!v.sch || G('sch.' + v.sch)) && !G('uit.' + v.o) && zwaarOk(v) && !woorden('woord').some(x => (v.t + ' ' + v.o).toLowerCase().includes(x));
/* Buiten Nederland komen alleen de beste paar door: boven de grens, en nooit meer dan het maximum. */
let EU = null;
const besteEu = () => EU || (EU = new Set(V.filter(v => v.r === 'eu' && gewoon(v) && !M(v.id).g && !(v.dl && dagen(v.dl) < 0)).map(v => [score(v), v.id]).filter(x => x[0] >= G('eu')).sort((x, y) => y[0] - x[0]).slice(0, +G('eumax')).map(x => x[1])));
const mee = v => gewoon(v) && (v.r !== 'eu' || besteEu().has(v.id));
const levend = v => mee(v) && !M(v.id).g && !(v.dl && dagen(v.dl) < 0), basis = () => V.filter(levend);
const FG = [['ty', 'Werkgever', [SU, GR, KI, DF, ID, VI, CY]], ['thn', 'Onderwerp', null], ['begin', 'Start', ['Past in je periode', 'Begint te vroeg', 'Begint later', 'Niet genoemd']], ['soort', 'Soort', ['Traineeship']]];
const GOED = 70; /* vanaf deze score staat een vacature bovenaan */
/* zet nieuwe inhoud neer en houdt open wat open stond */
function vouw(el, html) { const o = new Set([...el.querySelectorAll('details[open]')].map(d => d.dataset.k)); el.innerHTML = html; for (const d of el.querySelectorAll('details')) if (o.has(d.dataset.k)) d.open = true }
const bewaarde = () => Object.entries(mijn.m).filter(([, x]) => x.s && !x.g).map(([id, x]) => V.find(v => v.id === id) || { id, ...x.i, s: 'Deze vacature staat niet meer online. Je notities blijven hier staan.', weg: 1, q: [], thn: TN(x.i.th), st: ['', 0], begin: '', c: null, ct: '', sal: '', h: '', dl: '', post: '', eerst: '' });
function lijstNu() {
  const a = tab === 'bewaard' ? bewaarde() : basis().filter(v => (!F.nieuw || isNieuw(v)) && FG.every(([k]) => !(F[k] || []).length || F[k].includes(v[k])) && (!q || (v.t + ' ' + v.o + ' ' + v.p + ' ' + v.thn).toLowerCase().includes(q)));
  const c = { n: (x, y) => y.n - x.n, post: (x, y) => (y.post || '0').localeCompare(x.post || '0'), dl: (x, y) => (x.dl || '9').localeCompare(y.dl || '9'), nw: (x, y) => isNieuw(y) - isNieuw(x) || y.n - x.n }[sort]; return a.sort(c);
}
/* ---------- tekenen ---------- */
const IC = { save: '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg>', x: '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19"/></svg>', om: '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.6-5.9M20 3v5h-5"/></svg>', filter: '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M7 12h10M10 17h4"/></svg>' };
const sluit = v => { const d = dagen(v.dl); return `<span class="${d <= 7 ? 'soon' : ''}">Sluit ${d < 0 ? 'niet meer' : d === 0 ? 'vandaag' : d === 1 ? 'morgen' : nl(v.dl)}</span>` };
const ring = n => `<span class="ring" style="--n:${n}" title="Score">${n}</span>`;
const waar = v => v.p && v.p !== 'Niet genoemd' && v.p !== v.o ? ', ' + esc(v.p) : '';
const kaart = v => `<article class="card" data-id="${v.id}" data-veeg="${M(v.id).s ? 'Niet meer bewaren' : 'Bewaar'}" style="view-transition-name:c-${v.id}"><span class="lg" aria-hidden="true">${esc(v.m)}</span>
<div class="wat"><button type="button" class="open">${esc(v.t)}</button><small>${esc(v.o)}${waar(v)}</small>
<p>${[v.weg && '<span class="soon">Gesloten</span>', !v.weg && isNieuw(v) && '<span class="tag new">Nieuw</span>', v.tr && '<b>Traineeship</b>', v.afd && `<b>${esc(v.afd)}</b>`, `<span>${esc(v.thn)}</span>`, v.sal && `<span>${esc(v.sal)}</span>`, v.dl && !v.weg && sluit(v), v.start && `<span class="start${v.st[1] === 1 ? ' goed' : ''}">Start ${esc(v.start)}</span>`, v.kam && '<span class="let">Kamerbrieven</span>'].filter(Boolean).join('')}</p></div>
${ring(v.n)}<div class="act">${stil(v) ? '' : `<button type="button" data-a="save" aria-pressed="${!!M(v.id).s}" aria-label="Bewaar ${esc(v.t)}" title="Bewaar">${IC.save}</button><button type="button" class="x" data-a="gone" aria-label="${esc(v.t)} past niet" title="Past niet">${IC.x}</button>`}</div></article>`;
function kop() {
  const a = basis();
  const n = a.filter(isNieuw).length, t = new Date(X.tijd), d = Math.round((vandaag() - new Date(t).setHours(0, 0, 0, 0)) / 864e5), w = d <= 0 ? 'vandaag' : d === 1 ? 'gisteren' : 'op ' + nl(X.tijd);
  const top = a.filter(v => v.n >= GOED).length; $('h1').textContent = top ? mv(top, 'vacature past', 'vacatures passen') + ' goed bij je' : mv(a.length, 'vacature', 'vacatures') + ' op je lijst';
  $('stand').textContent = `${top ? a.length + ' op je lijst, ' : ''}${n ? n + ' nieuw ' + (sinds ? 'sinds je vorige bezoek' : 'deze week') : 'niets nieuws sinds je vorige bezoek'}. Bijgewerkt ${w} om ${t.toLocaleTimeString('nl-NL', { hour: '2-digit', minute: '2-digit' })}.`; dek();
}
/* ---------- stapel: de nieuwe vacatures een voor een beoordelen ---------- */
let dekOrde = [], dekBezig = false;
function dek() {
  const p = basis().filter(v => !stil(v) && !M(v.id).s && !M(v.id).r), nw = p.filter(isNieuw), a = (nw.length ? nw : p.filter(v => v.n >= GOED)).sort((x, y) => y.n - x.n).slice(0, 12), ids = a.map(v => v.id), had = document.activeElement?.dataset?.dek;
  dekOrde = [...dekOrde.filter(x => ids.includes(x)), ...ids.filter(x => !dekOrde.includes(x))];
  $('dek').innerHTML = a.length ? `<p class="dk-t">${nw.length ? 'Nieuw, nog ' + a.length + ' te bekijken' : 'Past goed, nog ' + a.length + ' te beoordelen'}</p><div class="stapel">${dekOrde.slice(0, 3).map((id, i) => { const v = a.find(x => x.id === id); return `<article class="dk" data-id="${id}" style="--i:${i}"${i ? ' aria-hidden="true" inert' : ''}><div class="dk-in"><small><span class="lg" aria-hidden="true">${esc(v.m)}</span>${esc(v.o)}</small><button type="button" class="open">${esc(v.t)}</button>${ring(v.n)}<p>${[v.p && v.p !== 'Niet genoemd' && v.p !== v.o && v.p, v.thn, v.dl && 'sluit ' + nl(v.dl)].filter(Boolean).map(esc).join(', ')}</p></div><span class="stem ja" aria-hidden="true">Bewaar</span><span class="stem nee" aria-hidden="true">Past niet</span></article>` }).join('')}</div>
<div class="dk-k"><button type="button" class="rk" data-dek="gone" aria-label="Past niet" title="Past niet">${IC.x}</button><button type="button" class="rk" data-dek="next" aria-label="Later, toon de volgende" title="Later"${a.length > 1 ? '' : ' hidden'}>${IC.om}</button><button type="button" class="rk" data-dek="save" aria-label="Bewaar" title="Bewaar">${IC.save}</button></div>`
    : '<div class="bij"><b>Alles bekeken</b><p>Morgenochtend wordt er weer gezocht.</p></div>';
  if (had) document.querySelector(`[data-dek=${had}]`)?.focus();
}
async function dekWeg(a) {
  const el = document.querySelector('.stapel .dk'); if (!el || dekBezig) return; dekBezig = true; const id = el.dataset.id, r = a === 'save' ? 1 : a === 'gone' ? -1 : 0;
  [...el.parentElement.children].slice(1).forEach((k, i) => { k.style.setProperty('--i', i); k.classList.toggle('voor', !i) });
  if (!rust.matches) await el.animate({ transform: r ? `translate3d(${r * 125}%,-8%,60px) rotateZ(${r * 15}deg)` : 'translate3d(0,-64%,40px) rotateX(26deg)', opacity: 0 }, { duration: 330, easing: 'cubic-bezier(.45,0,.75,.5)', fill: 'forwards' }).finished;
  dekBezig = false; if (!r) { dekOrde.push(dekOrde.shift()); return dek() } doe(a, id); if (r > 0) toast('Bewaard');
}
function filters() {
  const a = basis(), c = (k, x) => a.filter(v => v[k] === x).length, aan = FG.flatMap(([k]) => (F[k] || []).map(x => [k, x])), nw = a.filter(isNieuw).length;
  /* een keuze die voor alles of voor niets geldt, helpt niet en blijft dus weg */
  const groep = ([k, t, o]) => { const r = (o || Object.values(X.onderwerpen).map(x => x[0])).map(x => { const m = c(k, x), on = (F[k] || []).includes(x); return on || (m && m < a.length) ? `<label class="ck"><input type="checkbox" data-f="${k}" value="${esc(x)}"${on ? ' checked' : ''}>${esc(x)}<span>${m}</span></label>` : '' }).join(''); return r ? `<fieldset><legend>${t}</legend><div class="fs">${r}</div></fieldset>` : '' };
  $('filters').innerHTML = `<div class="keus" role="radiogroup" aria-label="Sorteer">${[['n', 'Beste match'], ['post', 'Nieuwste'], ['dl', 'Sluit eerst']].map(([v, t]) => `<label><input type="radio" name="sort" value="${v}"${sort === v ? ' checked' : ''}>${t}</label>`).join('')}</div><div class="fg">${FG.map(groep).join('')}</div><div class="fv">${aan.length ? '<button type="button" class="pill" id="wis">Wis filters</button>' : ''}<button type="button" class="pill p" id="klaar">Toon ${mv(lijstNu().length, 'vacature', 'vacatures')}</button></div>`;
  $('b-f').innerHTML = IC.filter + 'Filter' + (aan.length ? ` <small>${aan.length}</small>` : ''); $('b-nieuw').hidden = !nw && !F.nieuw; $('b-nieuw').innerHTML = `Nieuw <small>${nw}</small>`; $('b-nieuw').setAttribute('aria-pressed', !!F.nieuw);
  $('actief').innerHTML = tab === 'vacatures' ? aan.map(([k, x]) => `<button type="button" class="pill" data-weg="${esc(JSON.stringify([k, x]))}" aria-label="Haal filter ${esc(x)} weg">${esc(x)}${IC.x}</button>`).join('') : '';
}
function filterOpen(o) { document.body.classList.toggle('f', o); $('b-f').setAttribute('aria-expanded', o); if (!o) return; $('toast').hidden = true; const y = $('b-f').getBoundingClientRect().top; if (!smal2.matches && y > 90) scrollBy({ top: y - 84, behavior: rust.matches ? 'auto' : 'smooth' }); $('filters').focus({ preventScroll: true }) }
function lijst() {
  const a = lijstNu(), sv = tab === 'bewaard', top = a.filter(v => v.n >= GOED), rest = a.filter(v => v.n < GOED), deel = !sv && !q && sort === 'n' && top.length > 2 && rest.length > 0; document.querySelector('.bar').hidden = sv; if (sv) $('actief').innerHTML = '';
  $('cnt').textContent = sv ? (a.length ? a.length + ' bewaard' : 'Bewaard') : deel ? 'Past het best' : mv(a.length, 'vacature', 'vacatures');
  const past = V.some(v => v.st[1] === 1), j = X.std.start[0].split('-');
  $('tip').hidden = sv || past; $('tip').innerHTML = `Nog niets met een start vanaf ${MNL[j[1] - 1]} ${j[0]}. Zie <a href="#vooruitblik">Vooruitblik</a>.`;
  vouw($('list'), deel ? `<div class="lijst">${top.map(kaart).join('')}</div><details class="rest" data-k="rest"><summary class="pill">Nog ${rest.length} die minder goed ${rest.length === 1 ? 'past' : 'passen'}<i></i></summary><div class="lijst">${rest.map(kaart).join('')}</div></details>`
    : a.length ? `<div class="lijst">${a.map(kaart).join('')}</div>` : `<p class="leeg">${sv ? '<b>Nog niets bewaard.</b> Tik bij een vacature op het lintje, dan staat hij hier.' : '<b>Niets gevonden.</b> Haal een filter weg of zoek op een ander woord.'}</p>`);
}
const NAV = [['vacatures', 'Vacatures', '<path d="M4 8h16v11H4zM9 8V5h6v3M4 13h16"/>'], ['bewaard', 'Bewaard', '<path d="M6 3h12v18l-6-5-6 5z"/>'], ['week', 'Weekcheck', '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>'], ['vooruitblik', 'Vooruitblik', '<path d="M4 6h16v14H4zM4 10.5h16M8 3v4M16 3v4"/>']], VB = ['vooruitblik', 'events', 'open'], PAG = [...NAV.map(x => x[0]), 'events', 'open', 'meer'];
const smal = matchMedia('(max-width:899px)'), smal2 = matchMedia('(max-width:699px)');
function nav() {
  const n = $('nav'); if (!n.firstChild) n.innerHTML = '<span id="duim"></span>' + NAV.map(([h, t, i]) => `<a href="#${h}"><svg class="i" viewBox="0 0 24 24" aria-hidden="true">${i}</svg><span>${t}</span></a>`).join('');
  for (const a of n.querySelectorAll('a')) { const h = a.hash.slice(1), e = a.querySelector('em'), stip = h === 'week' && !mijn.wk[week()]; h === tab || (h === 'vooruitblik' && VB.includes(tab)) ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); if (stip && !e) a.insertAdjacentHTML('beforeend', '<em>nieuw</em>'); if (!stip) e?.remove() }
  duim();
}
/* het lichte vlak achter de gekozen pagina schuift mee */
function duim() { const d = $('duim'), a = $('nav').querySelector('[aria-current]'); if (!d) return; d.style.opacity = a ? 1 : 0; if (a) Object.assign(d.style, { width: a.offsetWidth + 'px', height: a.offsetHeight + 'px', translate: `${a.offsetLeft}px ${a.offsetTop}px` }) }
function meldingen() {
  const k = X.bronnen.filter(b => !b.ok && !(Date.now() - Date.parse(b.goed_op) < 80 * 36e5)), u = (Date.now() - Date.parse(X.tijd)) / 36e5, r = [];
  if (u > 40) r.push(['', `Er is sinds ${nl(X.tijd)} niet gezocht. Start zelf een nieuwe ronde.`, '#meer', 'Ga ernaartoe']);
  if (k.length) r.push(['', `${mv(k.length, 'bron werkt', 'bronnen werken')} niet, dus je mist daar mogelijk vacatures.`, '#meer', 'Bekijk welke']);
  for (const x of X.vooruit.straks) if (x.gewijzigd && dagen(x.gewijzigd) >= -14) r.push(['warn2', `Pagina aangepast op ${nl(x.gewijzigd)}: ${x.titel}.`, x.url, 'Bekijk']);
  for (const x of X.vooruit.straks) if (isOpen(x)) r.push(['warn2', `Nu open: ${x.titel}${x.tot ? ', tot ' + nl(x.tot) : ''}.`, '#vooruitblik', 'Bekijk']);
  if (oudPak) r.push(['warn2', 'Je bewaarde vacatures horen nog bij je vorige wachtwoord.', '#oud', 'Haal ze over']);
  if (sync === 'mis') r.push(['warn2', $('b-sync').title + '.', '#meer', 'Bekijk']);
  $('warns').innerHTML = r.map(([c, t, h, l]) => `<p id="warn" class="${c}">${esc(t)} <a href="${h}">${l}</a></p>`).join('');
}
const isOpen = x => x.open || !!(x.vanaf && x.tot && dagen(x.vanaf) <= 0 && dagen(x.tot) >= 0);
const li = (a, b, c = '') => `<li><span style="color:var(--ink)">${esc(a)}</span><span class="${c}">${esc(b)}</span></li>`;
const kaartEv = (d, y, t, p, k, u, x = '') => `<li><p class="d">${esc(d)}<small>${esc(y)}</small></p><h3>${esc(t)}</h3>${x}<p>${esc(p)}</p><p class="k">${esc(k)}</p><a class="pill" href="${link(u)}" target="_blank" rel="noopener">Open pagina</a></li>`;
function straks() {
  $('opn').innerHTML = X.vooruit.open_sollicitatie.map(x => `<li><a href="${link(x.url)}" target="_blank" rel="noopener">${esc(x.titel)}</a><span>${esc(x.tekst)}</span></li>`).join('');
  $('soon').innerHTML = X.vooruit.straks.map(x => { const d = x.vanaf ? dagen(x.vanaf) : 999; return kaartEv(x.wanneer, x.jaar, x.titel, x.tekst, x.let_op + (x.regel ? ` Op de pagina staat nu: ${x.regel}` : ''), x.url, isOpen(x) ? '<p><span class="tag new">Nu open</span></p>' : d > 0 && d <= 21 ? `<p><span class="tag new">Nog ${mv(d, 'dag', 'dagen')}</span></p>` : '') }).join('');
  const rij = l => (l || []).map(x => `<li><a href="${link(x.u)}" target="_blank" rel="noopener">${esc(x.t)}</a>${x.eerst && dagen(x.eerst) >= -14 ? '<span class="tag new" style="color:var(--on)">Nieuw</span>' : ''}</li>`).join('') || '<li>Nu niets op de lijst.</li>';
  $('functies').innerHTML = rij(X.vooruit.functies); $('events2').innerHTML = rij(X.vooruit.meer_events);
  $('later').innerHTML = X.vooruit.later.map(x => kaartEv(x.wanneer, x.jaar, x.titel, x.tekst, x.let_op, x.url)).join('');
  $('events').innerHTML = X.vooruit.events.filter(x => dagen(x.datum) >= 0).map(x => { const d = D(x.datum); return kaartEv(d.getDate() + ' ' + MNL[d.getMonth()], d.getFullYear(), x.titel, x.tekst, x.let_op, x.url) }).join('') || '<li>Er staan nu geen events op de lijst.</li>';
}
const staven = (el, o) => { const m = Math.max(1, ...o.map(x => x[1])); $(el).innerHTML = o.map(([k, n]) => `<div title="${esc(k)}: ${n}"><span>${esc(k)}</span><i style="--w:${n / m * 100}%">${n}</i></div>`).join('') };
function meer() {
  const a = basis(); staven('b-org', Object.keys(SOORT).map(k => [k, a.filter(v => v.ty === k).length]).filter(x => x[1]));
  const m = vandaag(); m.setDate(m.getDate() - (m.getDay() + 6) % 7); staven('b-week', [0, 1, 2, 3, 4, 5].map(i => { const b = new Date(m); b.setDate(m.getDate() + i * 7); const e = new Date(b); e.setDate(b.getDate() + 6); return [`${b.getDate()} ${MND[b.getMonth()]} tot ${e.getDate()} ${MND[e.getMonth()]}`, a.filter(v => v.dl && D(v.dl) >= b && D(v.dl) <= e).length] }));
  const g = Object.entries(mijn.m).filter(([, x]) => x.g).sort((x, y) => y[1].t - x[1].t); $('arch').innerHTML = g.map(([id, x]) => `<li>${esc(x.i.t)}, ${esc(x.i.o)}<button type="button" class="pill" data-back="${id}">Zet terug</button></li>`).join('') + X.arch.filter(v => !M(v.id).g).slice(-40).reverse().map(v => li(v.t + ', ' + v.o, 'Gesloten ' + nl(v.dicht))).join('') || li('Nog leeg', '');
  $('src-n').textContent = X.bronnen.length; $('src-t').textContent = 'Laatste ronde: ' + new Date(X.tijd).toLocaleString('nl-NL', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) + '.';
  $('src').innerHTML = [...X.bronnen].sort((x, y) => x.ok - y.ok).map(b => b.ok ? li(b.naam, b.volgt ? `${b.volgt} bedrijven gevolgd, ${mv(b.gelezen, 'vacature', 'vacatures')} in Nederland` : b.gelezen + ' gelezen, ' + b.past + ' op je lijst') : li(b.naam, b.melding, 'bad')).join('') + X.zelf.map(([n, u]) => `<li><a href="${link(u)}" target="_blank" rel="noopener">${esc(n)}</a><span>Kijk zelf, de site laat automatisch zoeken niet toe</span></li>`).join('');
  $('out').innerHTML = X.bijna.slice(0, 40).map(([t, o, r, u]) => `<li><a href="${link(u)}" target="_blank" rel="noopener">${esc(t)}</a><span>${esc(o)}. ${esc(r)}</span><button type="button" class="pill" data-erbij="${esc(t)}">Erbij</button></li>`).join('') || li('Nog leeg', '');
  $('zoeknu').hidden = !X.token;
}
function detail(id) {
  const v = V.find(x => x.id === id) || bewaarde().find(x => x.id === id); if (!v) return; nu = id; const [a, b] = v.weg ? [[], []] : score(v, 1), m = M(id);
  const er = x => x && x !== 'Niet genoemd' ? x : '', feit = [['Plaats', er(v.p)], ['Sluit', v.dl && nl(v.dl) + ' (' + mv(dagen(v.dl), 'dag', 'dagen') + ')'], ['Salaris', v.sal && v.sal + (v.sch ? ', schaal ' + v.sch : '')], ['Uren', er(v.h)], ['Contract', er(v.ct)], ['Start', er(v.start)], ['Geplaatst', v.post && nl(v.post)]], mist = feit.filter(x => !x[1] && x[0] !== 'Geplaatst').map(x => ({ Sluit: 'sluitdatum', Start: 'startdatum' })[x[0]] || kl(x[0]));
  $('dlg').innerHTML = `<div class="dt"><header class="dt-kop"><button type="button" class="pill x" data-close>Sluit${IC.x}</button><div class="br"><div><small><span class="lg" aria-hidden="true">${esc(v.m)}</span>${esc(v.o)}</small><h2>${esc(v.t)}</h2></div>${ring(v.n)}</div></header>
 <div class="dt-in">${v.s ? `<p>${esc(v.s)}</p>` : ''}
 ${v.weg ? '' : `<div><dl class="facts">${feit.filter(x => x[1]).map(([x, y]) => `<div><dt>${x}</dt><dd>${esc(y)}</dd></div>`).join('')}</dl>${mist.length ? `<p class="hint" style="margin-top:8px">Niet genoemd: ${mist.join(', ')}.</p>` : ''}</div>
 <div><h3>Waarom ${v.n} punten</h3><ul class="pm">${a.map(x => `<li>${esc(x)}</li>`).join('')}${b.map(x => `<li class="m">${esc(x)}</li>`).join('')}</ul></div>
 <div><h3>Wat ze vragen</h3><p style="margin-top:6px"><b>${esc(v.ex)}.</b></p>${v.q.length ? `<ul class="eis">${v.q.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p>De eisen staan alleen op de pagina zelf.</p>'}</div>`}
 ${stil(v) ? '<div><h3>Hier wordt niets onthouden</h3><p>Bij de MIVD en AIVD wordt geen klik, status of notitie opgeslagen. Zo staat nergens dat je interesse hebt.</p></div>' : `<div><h3><label for="note">Notities</label></h3><textarea id="note" placeholder="Bijvoorbeeld wie je kunt bellen">${esc(m.n)}</textarea></div>`}</div>
 <footer class="dt-voet btns"><a class="pill p" href="${link(v.u)}" target="_blank" rel="noopener">Open vacature</a>${stil(v) ? '' : `<button type="button" class="pill" data-a="save" aria-pressed="${!!m.s}">${IC.save}${m.s ? 'Bewaard' : 'Bewaar'}</button><button type="button" class="pill" data-a="gone" aria-label="Past niet" title="Past niet">${IC.x}</button>`}</footer></div>`;
  if (!$('dlg').open) { $('dlg').showModal(); $('dlg').scrollTop = 0 }
}
const oordeel = id => [[1, 'Past bij me'], [-1, 'Past niet']].map(([r, t]) => `<button type="button" class="pill" data-r="${r}" data-id="${id}" aria-pressed="${M(id).r === r}">${t}</button>`).join('');
const redenen = id => M(id).r === -1 ? `<p style="margin:12px 0 8px">Waarom niet?</p><div class="red">${Object.entries(RED).map(([k, t]) => `<button type="button" class="pill" data-w2="${k}" data-id="${id}" aria-pressed="${(M(id).w || []).includes(k)}">${t}</button>`).join('')}</div>` : '';

/* ---------- weekcheck ---------- */
function week(d = new Date()) { const x = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); x.setUTCDate(x.getUTCDate() + 4 - (x.getUTCDay() || 7)); return x.getUTCFullYear() + '-W' + String(Math.ceil(((x - Date.UTC(x.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7)).padStart(2, '0') }
const maandag = () => { const m = vandaag(); m.setDate(m.getDate() - (m.getDay() + 6) % 7); return +m };
function kies() {
  if (keuze) return keuze; const al = V.filter(v => M(v.id).r && !M(v.id).g && M(v.id).t > maandag() && !stil(v)), vrij = basis().filter(v => !stil(v) && !M(v.id).r && !M(v.id).s).sort((x, y) => y.n - x.n);
  const top = vrij.slice(0, 3), rest = vrij.slice(3), mid = rest.length ? [rest[Math.floor(rest.length / 3)], rest[Math.floor(rest.length * .7)]] : []; return keuze = [...new Set([...al, ...top, ...mid])].slice(0, Math.max(5, al.length)).map(v => v.id);
}
/* Vaste regels, geen AI: telt je oordelen sinds de laatste wijziging en stelt pas iets voor bij genoeg bewijs. */
function voorstellen() {
  const t0 = Date.now() - 90 * 864e5, a = Object.values(mijn.m).filter(x => x.t > t0 && x.i && (x.r || x.s || x.g)), uit = [];
  const na = k => mijn.set[k]?.t || 0, goed = x => x.r === 1 || (x.s && x.r !== -1), slecht = x => x.r === -1 || (x.g && x.r !== 1), wg = (x, w) => slecht(x) && (x.w || []).includes(w);
  const zeg = (k, naar, titel, uitleg, ev) => { const v = G(k); if (naar === v || ev < 2) return; const n = mijn.set['nee.' + k]?.v; if (n != null && ev < n + 2) return; uit.push({ k, naar, titel, uitleg, ev }) }, r1 = n => Math.round(n * 100) / 100;
  for (const k of Object.keys(X.onderwerpen)) {
    const s = 'th.' + k, b = a.filter(x => x.i.th === k && x.t > na(s)), p = b.filter(goed).length, n = b.filter(x => wg(x, 'onderwerp') || (wg(x, 'verkoop') && ['sales', 'opstap'].includes(k))).length + b.filter(x => slecht(x) && !(x.w || []).length).length * .5, v = +G(s);
    if (n >= 2 && n > p) zeg(s, r1(Math.max(.1, v - .2)), `Laat ${TN(k)} lager scoren`, `Je wees dit onderwerp ${mv(b.filter(slecht).length, 'keer', 'keer')} af${p ? ' en koos het ' + p + ' keer' : ''}.`, n);
    else if (p >= 2 && p >= 2 * n && v < 1) zeg(s, r1(Math.min(1, v + .15)), `Laat ${TN(k)} hoger scoren`, `Je koos dit onderwerp ${p} keer.`, p);
  }
  for (const o of new Set(a.map(x => x.i.o))) { const s = 'uit.' + o, b = a.filter(x => x.i.o === o && x.t > na(s)), n = b.filter(x => wg(x, 'werkgever')).length; if (n >= 2 && !b.some(goed)) zeg(s, true, `Verberg ${o}`, `Je klikte deze werkgever ${n} keer weg vanwege de werkgever zelf.`, n) }
  const tel = (w, k, f = () => 1) => a.filter(x => wg(x, w) && x.t > na(k) && f(x)).length;
  let n = tel('zwaar', 'w.x'); if (n >= 3) zeg('w.x', Math.min(50, +G('w.x') + 10), 'Laat haalbare ervaring zwaarder wegen', `Je vond ${n} vacatures te zwaar.`, n);
  n = tel('tech', 'tech'); if (n >= 2) zeg('tech', Math.min(30, +G('tech') + 8), 'Trek meer punten af bij een technische achtergrond', `Je vond ${n} vacatures te technisch.`, n);
  n = tel('plaats', 'eu', x => x.i.r === 'eu'); if (n >= 2) zeg('eu', Math.min(90, +G('eu') + 10), 'Leg de lat voor banen buiten Nederland hoger', `Je wees ${n} vacatures buiten Nederland af om de plaats.`, n);
  n = tel('plaats', 'w.r', x => x.i.r !== 'eu'); if (n >= 2) zeg('w.r', Math.min(50, +G('w.r') + 5), 'Laat je voorkeursregio zwaarder wegen', `Je wees ${n} vacatures in Nederland af om de plaats.`, n);
  return uit.sort((x, y) => y.ev - x.ev).slice(0, 6);
}
function effect(v) { EU = null; const voor = V.filter(x => !M(x.id).g).map(x => [score(x), mee(x)]); OV = { [v.k]: v.naar }; EU = null; const na = V.filter(x => !M(x.id).g).map(x => [score(x), mee(x)]); OV = null; EU = null; let op = 0, af = 0, weg = 0; voor.forEach((x, i) => { if (x[1] && !na[i][1]) weg++; else if (na[i][0] > x[0]) op++; else if (na[i][0] < x[0]) af++ }); return [op && mv(op, 'vacature stijgt', 'vacatures stijgen'), af && mv(af, 'vacature zakt', 'vacatures zakken'), weg && mv(weg, 'vacature verdwijnt', 'vacatures verdwijnen')].filter(Boolean).join(', ') || 'nu nog geen verschil, wel bij nieuwe vacatures' }
function weekpagina() {
  const w = week(), af = mijn.wk[w], mm = maandag(), a = basis(), ids = kies(), vs = voorstellen(), lg = [...mijn.log].reverse().slice(0, 12), nr = +w.slice(6), klaar = ids.filter(id => M(id).r).length;
  const nw = a.filter(v => (v.post ? +D(v.post) : Date.parse(v.eerst)) >= mm).length, dl = a.filter(v => v.dl && dagen(v.dl) <= 7).length;
  vouw($('p-week'), `<div><h2>Weekcheck, week ${nr}</h2><p>${af ? 'Deze week is afgerond. Maandag staat er een nieuwe klaar.' : 'Vijf oordelen, dan ben je klaar. Er verandert niets zonder jouw akkoord.'} Deze week ${nw === 1 ? 'kwam er 1 vacature' : 'kwamen er ' + nw + ' vacatures'} bij en ${dl === 1 ? 'sluit er 1' : 'sluiten er ' + dl}.</p>${ids.length ? `<div class="voort" role="progressbar" aria-label="Beoordeeld" aria-valuemin="0" aria-valuemax="${ids.length}" aria-valuenow="${klaar}" style="--w:${klaar / ids.length * 100}%"><i></i></div>` : ''}</div>
 <section><h3>Klopt dit?</h3>${ids.map(id => V.find(v => v.id === id)).filter(Boolean).map(v => `<div class="oord"><span class="lg" aria-hidden="true">${esc(v.m)}</span><div class="wat"><button type="button" class="open" data-open="${v.id}">${esc(v.t)}</button><small>${esc(v.o)}${waar(v)}</small></div>${ring(v.n)}<div class="btns">${oordeel(v.id)}</div>${redenen(v.id)}</div>`).join('') || '<p class="hint">Er zijn nu geen vacatures om te beoordelen.</p>'}</section>
 <section><h3>Voorstellen</h3>${vs.length ? vs.map((v, i) => `<div class="voor"><b>${esc(v.titel)}</b><p>${esc(v.uitleg)} Effect: ${effect(v)}.</p><div class="btns"><button type="button" class="pill p" data-ja="${i}">Voer door</button><button type="button" class="pill" data-nee="${i}">Niet doen</button></div></div>`).join('') : '<p class="hint">Nog geen voorstellen. Vanaf twee oordelen in dezelfde richting komt hier een voorstel te staan.</p>'}</section>
 <div class="btns"><button type="button" class="pill p" id="rond">${af ? 'Week is afgerond' : 'Rond deze week af'}</button></div>
 <div>${X.zelf.length ? `<details class="vouw" data-k="zelf"><summary>Sites die je zelf moet bekijken <small>${X.zelf.length}</small></summary><p class="hint">Deze sites laten automatisch zoeken niet toe. Eén keer per week langslopen is genoeg.</p><div class="red">${X.zelf.map(([n, u]) => `<a class="pill" href="${link(u)}" target="_blank" rel="noopener">${esc(n)}</a>`).join('')}</div></details>` : ''}
 <details class="vouw" data-k="woord"><summary>Extra zoekwoorden</summary><label class="sl">Zoek ook op deze woorden bij Defensie<input class="txt" data-t="zoek" value="${esc(G('zoek'))}" placeholder="Bijvoorbeeld: militaire strategie"></label><label class="sl">Laat deze titels altijd door<input class="txt" data-t="erbij" value="${esc(G('erbij'))}" placeholder="Bijvoorbeeld: mission operations"></label><p class="hint">Met komma's ertussen. ${X.token ? 'Dit werkt vanaf de volgende zoekronde.' : 'Dit werkt pas als de sleutel voor gelijk houden is ingesteld.'}</p></details>
 <details class="vouw" data-k="log"><summary>Wat er veranderd is <small>${lg.length || ''}</small></summary><ul class="log">${lg.map(l => `<li class="${l.terug ? 'terug' : ''}">${esc(l.tekst)}<small>${new Date(l.t).toLocaleDateString('nl-NL', { day: 'numeric', month: 'long' })}</small>${l.terug ? '' : `<button type="button" class="pill" data-terug="${l.t}">Draai terug</button>`}</li>`).join('') || '<li>Nog niets aangepast.</li>'}</ul></details>
 <details class="vouw" data-k="claude"><summary>Verslag voor Claude</summary><p class="hint">Wil je iets wat hier niet kan, plak dan het verslag in Claude en zeg wat er anders moet. Vacatures van de MIVD en AIVD staan er nooit in.</p><button type="button" class="pill" id="verslag">Kopieer verslag</button></details></div>`);
  const vt = klaar / (ids.length || 1) * 100, bk = document.querySelector('.voort i'); if (bk && !rust.matches && vt !== weekpagina.vorig) bk.animate({ width: [(weekpagina.vorig || 0) + '%', vt + '%'] }, { duration: 600, easing: 'cubic-bezier(.2,.8,.2,1)' }); weekpagina.vorig = vt;
}
function verslag() {
  const a = Object.values(mijn.m).filter(x => x.i && x.i.ty !== ID && x.t > Date.now() - 35 * 864e5), r = x => `- ${x.i.t}, ${x.i.o} (score ${x.i.n})${(x.w || []).length ? ': ' + x.w.map(w => kl(RED[w])).join(', ') : ''}`, z = Object.entries(mijn.set).filter(([k, x]) => x.v != null && x.v !== STD[k] && !/^(bezoek|nee|kleur|view)/.test(k));
  return [`Commandocentrum, weekverslag ${week()}`, `Repo: ${X.repo}`, '', 'Past bij me:', ...a.filter(x => x.r === 1 || (x.s && x.r !== -1)).map(r), '', 'Past niet:', ...a.filter(x => x.r === -1 || (x.g && x.r !== 1)).map(r), '', 'Mijn instellingen die afwijken van de standaard:', ...z.map(([k, x]) => `- ${k}: ${x.v}`), '', 'Bronnen die niet werken:', ...X.bronnen.filter(b => !b.ok).map(b => `- ${b.naam}: ${b.melding}`), '', 'Wat ik anders wil:', ''].join('\n');
}
/* ---------- aanpassen ---------- */
const schuif = (k, t, n, max, stap, f = x => x) => `<label class="sl">${esc(t)}<b data-o="${esc(k)}">${f(n)}</b><input type="range" data-s="${esc(k)}" min="0" max="${max}" step="${stap}" value="${n}" style="--v:${n / max * 100}%"></label>`;
function cfg() {
  const em = [...new Set([...V.filter(v => !stil(v)).map(v => v.o), ...X.bronnen.filter(b => !['rijk', 'lokaal'].includes(b.type)).map(b => b.naam), ...Object.keys(mijn.set).filter(k => k.startsWith('uit.')).map(k => k.slice(4))])].sort((a, b) => a.localeCompare(b, 'nl')), eu = V.filter(v => v.r === 'eu' && gewoon(v) && !besteEu().has(v.id)).length, k = (o, a) => `<button type="button" class="pill" data-z="${esc(JSON.stringify(o))}" aria-pressed="${a}">`;
  const deel = (k, t, u, h) => `<details class="vouw" data-k="${k}"><summary>${t}<span>${u}</span></summary>${h}</details>`, uit = em.filter(o => G('uit.' + o)).length;
  vouw($('cfg'), `<div class="dt"><header class="dt-kop"><button type="button" class="pill x" data-close>Klaar</button><div><h2>Instellingen</h2><p>Alles werkt direct. In de Weekcheck draai je een wijziging terug.</p></div></header><div class="dt-in">
 <div>${deel('th', 'Onderwerpen', 'Wat voor werk hoog scoort', Object.keys(X.onderwerpen).map(w => schuif('th.' + w, TN(w), Math.round(G('th.' + w) * 100), 100, 5)).join(''))}
 ${deel('ty', 'Soort werkgever', 'Start-ups, Defensie en andere', Object.keys(TYW).map(w => schuif('ty.' + w, w, Math.round(G('ty.' + w) * 100), 100, 5)).join(''))}
 ${deel('niv', 'Niveau en salaris', 'Ervaring, schaal en diploma', `<h4>Functies die meer dan 3 jaar ervaring vragen</h4><div class="kl">${[['privaat', 'Alleen private defensie'], ['alles', 'Overal tonen'], ['nergens', 'Verbergen']].map(([n, t]) => k(['zwaar', n, 'Zware functies: ' + t.toLowerCase()], G('zwaar') === n) + t + '</button>').join('')}</div><h4>Salarisschalen bij de overheid</h4><div class="kl">${[9, 10, 11, 12].map(n => k(['sch.' + n, !G('sch.' + n), `Schaal ${n} ${G('sch.' + n) ? 'uit' : 'aan'}`], G('sch.' + n)) + `Schaal ${n}</button>`).join('')}</div>${schuif('tech', 'Aftrek bij verplicht technisch diploma', G('tech'), 40, 2)}`)}
 ${deel('land', 'Buiten Nederland', G('eumax') > 0 ? 'Hoogstens ' + G('eumax') + ' vacatures' : 'Staat uit', `<p class="hint">${mv(eu, 'vacature', 'vacatures')} buiten Nederland blijft nu verborgen.</p>${schuif('eumax', 'Hoogstens zoveel vacatures tonen', G('eumax'), 30, 1)}${schuif('eu', 'Alleen vanaf deze score', G('eu'), 95, 5)}${schuif('euaf', 'Aftrek buiten Nederland', G('euaf'), 30, 5)}${schuif('vk', 'Extra aftrek Verenigd Koninkrijk', G('vk'), 30, 5)}`)}
 ${deel('w', 'Hoe de score werkt', 'Wat het zwaarst telt', Object.entries(WL).map(([w, t]) => schuif('w.' + w, t, G('w.' + w), 50, 5)).join('') + schuif('trainee', 'Extra punten voor een traineeship', G('trainee'), 30, 5) + schuif('afd', 'Extra punten voor een afdeling die je zoekt', G('afd'), 30, 5))}
 ${deel('woord', 'Woorden', 'Extra punten of juist verbergen', `<label class="sl" for="t-plus">Extra punten voor deze woorden</label><input class="txt" id="t-plus" data-t="plus" value="${esc(G('plus'))}" placeholder="Bijvoorbeeld: drones, NAVO"><label class="sl" for="t-woord">Verberg vacatures met deze woorden</label><input class="txt" id="t-woord" data-t="woord" value="${esc(G('woord'))}" placeholder="Bijvoorbeeld: vastgoed">`)}
 ${deel('uit', 'Werkgevers aan of uit', uit ? uit + ' uitgezet' : 'Alles staat aan', em.map(o => `<label class="ck"><input type="checkbox" role="switch" data-u="${esc(o)}"${G('uit.' + o) ? '' : ' checked'}>${esc(o)}</label>`).join(''))}
 ${deel('kleur', 'Weergave', { light: 'Licht', dark: 'Donker', auto: 'Volgt je apparaat' }[kleur()], `<div class="keus" role="radiogroup" aria-label="Weergave">${[['light', 'Licht'], ['dark', 'Donker'], ['auto', 'Automatisch']].map(([v, t]) => `<label><input type="radio" name="kleur" value="${v}"${kleur() === v ? ' checked' : ''}>${t}</label>`).join('')}</div>`)}</div>
 <div class="btns"><a class="pill" href="#meer">Cijfers en bronnen</a><button type="button" class="pill" id="reset">Zet alles terug</button></div></div></div>`);
}
function teken() {
  EU = null; for (const v of V) v.n = score(v);
  kop(); filters(); if (tab === 'vacatures' || tab === 'bewaard') lijst(); if (tab === 'week') weekpagina(); if (tab === 'meer') meer(); straks(); nav(); meldingen();
}
const rust = matchMedia('(prefers-reduced-motion:reduce)');
const glij = f => { const h = document.documentElement; if (!document.startViewTransition || rust.matches || document.querySelector('dialog[open]')) return f(); h.classList.add('vt'); const v = document.startViewTransition(f); v.finished.finally(() => h.classList.remove('vt')); return v };
/* licht en donker lopen als een kring over het scherm */
function wisselKleur(k, van) {
  const f = () => { try { localStorage.setItem('kleur', k) } catch { } kleurAan() }, h = document.documentElement, r = van?.closest('label')?.getBoundingClientRect(); if (!document.startViewTransition || rust.matches) return f();
  h.style.setProperty('--tx', (r ? r.left + r.width / 2 : innerWidth / 2) + 'px'); h.style.setProperty('--ty', (r ? r.top + r.height / 2 : innerHeight / 2) + 'px'); h.classList.add('thema'); document.startViewTransition(f).finished.finally(() => h.classList.remove('thema'));
}
function toast(t, undo, extra = '', ms = 6000) { $('toast').innerHTML = `<span>${esc(t)}</span>${undo ? '<button type="button" id="undo">Ongedaan maken</button>' : ''}${extra}`; $('toast').hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => { $('toast').hidden = true }, ms) }
function ga(wissel) {
  const h = location.hash.slice(1), oud = PAG.indexOf(tab); if (h === 'oud') { history.replaceState(0, '', '#' + tab); return oudWachtwoord() }
  tab = PAG.includes(h) ? h : 'vacatures'; if ($('cfg').open) $('cfg').close(); filterOpen(false); const l = tab === 'vacatures' || tab === 'bewaard';
  $('p-list').hidden = !l; $('hero').hidden = tab !== 'vacatures'; for (const x of ['week', 'vooruitblik', 'events', 'open', 'meer']) $('p-' + x).hidden = tab !== x;
  if (l) { filters(); lijst() } if (tab === 'week') { keuze = null; weekpagina() } if (tab === 'meer') meer(); nav(); scrollTo(0, 0);
  const r = Math.sign(PAG.indexOf(tab) - oud); if (wissel && r && !rust.matches) { document.querySelector('main>.wrap:not([hidden])').animate([{ opacity: 0, transform: `translateX(${r * 36}px)` }, {}], { duration: 340, easing: 'cubic-bezier(.2,.8,.2,1)' }); if (!$('hero').hidden) $('hero').animate({ opacity: [.3, 1] }, 340) }
}
function oudWachtwoord() {
  $('cfg').innerHTML = '<div class="dt"><header class="dt-kop"><button type="button" class="pill x" data-close>Sluit</button><h2>Vorige wachtwoord</h2></header><div class="dt-in"><p>Vul het wachtwoord in dat je hiervoor gebruikte. Dan komen je bewaarde vacatures en instellingen mee.</p><form id="oudf" class="wk"><input class="txt" type="password" id="oudw" autocomplete="off" aria-label="Vorige wachtwoord" required><button class="pill p">Haal over</button></form></div></div>'; $('cfg').showModal();
  $('oudf').addEventListener('submit', async e => { e.preventDefault(); try { mijn = voegSamen(mijn, await maakOpen(oudPak, await maakSleutel($('oudw').value, oudPak.zout, oudPak.rondes))); oudPak = null; $('cfg').close(); bewaar(); teken(); toast('Alles is meegekomen') } catch { toast('Dat wachtwoord past er niet op') } });
}
/* ---------- nieuwe gegevens ophalen ---------- */
async function ververs() { try { const s = await json('data/status.json'); if (!s || s.tijd === X.tijd) return false; const p = await json('data/state.enc'); X = await maakOpen(p, key); standaard(); gegevens(); teken(); return true } catch { return false } }
async function zoekNu() {
  try { const r = await gh('/actions/workflows/radar.yml/dispatches', { method: 'POST', body: '{"ref":"main"}' }); if (r.status === 404) throw 0; toast('Er wordt gezocht. Over ongeveer vijf minuten staat het resultaat hier.', 0, '', 9000); clearInterval(klaarVoor); let n = 0; klaarVoor = setInterval(async () => { if (++n > 20) return clearInterval(klaarVoor); if (await ververs()) { clearInterval(klaarVoor); toast('Nieuwe ronde binnen') } }, 45e3) } catch { toast('Zoeken starten lukt niet. De sleutel mist het recht Actions.') }
}
/* ---------- klikken ---------- */
const wissel = (a = [], x) => a.includes(x) ? a.filter(y => y !== x) : [...a, x], vind = id => V.find(v => v.id === id) || bewaarde().find(v => v.id === id);
function doe(a, id) {
  const v = vind(id); if (!v) return; if (a === 'open') return detail(id);
  if (a === 'save') {
    merk(v, { s: M(id).s ? 0 : 1 }); lijst(); dek(); if ($('dlg').open) detail(id);
    if (M(id).s) for (const k of [...document.querySelectorAll('.card [data-a=save]')].filter(k => k.closest('.card').dataset.id === id).concat($('nav').querySelector('[href="#bewaard"]'))) { k.classList.remove('pop'); void k.offsetWidth; k.classList.add('pop') } return;
  }
  merk(v, { g: 1 }); laatste = id; $('dlg').close(); glij(teken);
  toast('Weggehaald. Waarom past het niet?', 1, `<span class="red">${Object.entries(RED).slice(0, 6).map(([k, t]) => `<button type="button" data-w3="${k}" data-id="${id}">${t}</button>`).join('')}</span>`, 11000);
}
document.addEventListener('click', e => {
  const t = e.target, c = s => t.closest(s), id = c('[data-id]')?.dataset.id || nu; let b; if (!X) return;
  if (b = c('[data-dek]')) return void dekWeg(b.dataset.dek); if (b = c('#cl li')) return kiesCmd(+b.dataset.i); if (c('#b-cmd')) return openCmd();
  if (b = c('[data-a]')) return doe(b.dataset.a, c('.card')?.dataset.id || nu); if (b = c('[data-open]')) return detail(b.dataset.open);
  if (b = c('[data-r]')) { const v = vind(b.dataset.id), r = +b.dataset.r; merk(v, { r: M(v.id).r === r ? 0 : r, w: r === 1 ? [] : M(v.id).w || [] }); if (tab === 'week') weekpagina(); if ($('dlg').open) detail(v.id); return }
  if (b = c('[data-w2]')) { const v = vind(b.dataset.id); merk(v, { w: wissel(M(v.id).w, b.dataset.w2) }); if (tab === 'week') weekpagina(); if ($('dlg').open) detail(v.id); return }
  if (b = c('[data-w3]')) { const m = mijn.m[b.dataset.id]; if (m) { m.w = [b.dataset.w3]; m.r = -1; m.t = Date.now(); bewaar(); toast('Onthouden. Je ziet het terug in de Weekcheck.') } return }
  if (c('.open') || c('.dk')) return detail(c('.card')?.dataset.id || id);
  if (c('[data-close]')) return c('dialog').close(); if (t.tagName === 'DIALOG') return t.close();
  if (c('#b-cfg')) { cfg(); $('cfg').showModal(); $('cfg').scrollTop = 0; return }
  if (c('#b-sync') || c('#b-ververs')) { b = $('b-sync'); b.classList.add('bezig'); Promise.all([gelijk(), ververs()]).then(([, n]) => { b.classList.toggle('bezig', sync === 'bezig'); toast(sync === 'mis' ? $('b-sync').title : n ? 'Nieuwe gegevens binnen' : X.token ? 'Je bent bij, op al je apparaten' : 'Je bent bij. Bewaarde vacatures staan alleen op dit apparaat.') }); return }
  if (c('#b-nieuw')) { F.nieuw = !F.nieuw; return void glij(() => { filters(); lijst() }) }
  if (b = c('[data-weg]')) { const [k, x] = JSON.parse(b.dataset.weg); F[k] = wissel(F[k], x); return void glij(() => { filters(); lijst() }) }
  if (c('#wis')) { F = { nieuw: F.nieuw }; return void glij(() => { filters(); lijst() }) } if (c('#b-f')) return filterOpen(!document.body.classList.contains('f')); if (c('#shade') || c('#klaar')) return filterOpen(false);
  if (c('#undo')) { dekOrde.unshift(laatste); mijn.m[laatste] = { ...M(laatste), g: 0, r: 0, w: [], t: Date.now() }; bewaar(); $('toast').hidden = true; return void glij(teken) }
  if (b = c('[data-back]')) { const k = b.dataset.back; mijn.m[k] = { ...M(k), g: 0, r: 0, w: [], t: Date.now() }; bewaar(); return teken() }
  if (b = c('[data-erbij]')) { const w = b.dataset.erbij.toLowerCase().replace(/,/g, ' ').replace(/\s*\(.*?\)\s*/g, ' ').trim(); stel('erbij', [...new Set([...woorden('erbij'), w])].join(', '), 'Voortaan doorlaten: ' + b.dataset.erbij); b.textContent = 'Komt erbij'; b.disabled = true; return toast(X.token ? 'Vanaf de volgende zoekronde komt deze titel erdoor' : 'Genoteerd. Werkt pas als gelijk houden is ingesteld.') }
  if (c('#zoeknu')) return void zoekNu(); if (c('#uitlog')) { stuur().finally(() => wis('sleutel').then(() => location.reload())); return }
  if (b = c('[data-ja]')) { const v = voorstellen()[b.dataset.ja]; stel(v.k, v.naar, v.titel); teken(); return toast('Doorgevoerd') }
  if (b = c('[data-nee]')) { const v = voorstellen()[b.dataset.nee]; zet('nee.' + v.k, v.ev); return weekpagina() }
  if (b = c('[data-terug]')) { const l = mijn.log.find(x => x.t === +b.dataset.terug); l.terug = 1; zet(l.k, l.van ?? null); teken(); return toast('Teruggedraaid') }
  if (c('#rond')) { if (!mijn.wk[week()]) { mijn.wk[week()] = Date.now(); bewaar(); teken(); scrollTo({ top: 0, behavior: 'smooth' }); toast('Klaar voor deze week') } return }
  if (c('#verslag')) { navigator.clipboard.writeText(verslag()).then(() => toast('Gekopieerd. Plak het in Claude.'), () => toast('Kopiëren mag niet van je browser')); return }
  if (b = c('[data-z]')) { const [k, v, l] = JSON.parse(b.dataset.z); l ? stel(k, v, l) : zet(k, v); const y = $('cfg').scrollTop; teken(); cfg(); $('cfg').scrollTop = y; return }
  if (c('#reset')) { for (const k in mijn.set) if (!/^bezoek/.test(k)) mijn.set[k] = { v: null, t: Date.now() }; bewaar(); teken(); cfg(); toast('Alles staat weer op de beginstand') }
});
const waarde = i => /^(th|ty)\./.test(i.dataset.s) ? i.value / 100 : +i.value;
document.addEventListener('input', e => { const t = e.target; if (!X) return; if (t.id === 'q') { q = t.value.trim().toLowerCase(); lijst() } if (t.dataset.s) { t.style.setProperty('--v', t.value / t.max * 100 + '%'); [...$('cfg').querySelectorAll('[data-o]')].find(x => x.dataset.o === t.dataset.s).textContent = t.value; OV = { [t.dataset.s]: waarde(t) }; for (const v of V) v.n = score(v); OV = null } });
document.addEventListener('change', e => {
  const t = e.target; if (!X) return;
  if (t.dataset.f) { F[t.dataset.f] = wissel(F[t.dataset.f], t.value); const f = t.dataset.f, v = t.value; filters(); lijst();[...document.querySelectorAll('[data-f]')].find(x => x.dataset.f === f && x.value === v)?.focus({ preventScroll: true }) }
  if (t.dataset.s) { const k = t.dataset.s, n = /^w\./.test(k) ? 'Gewicht ' + WL[k.slice(2)] : /^th\./.test(k) ? 'Onderwerp ' + TN(k.slice(3)) : /^ty\./.test(k) ? 'Soort ' + k.slice(3) : { eu: 'Grens buiten Nederland', tech: 'Aftrek techniek', trainee: 'Extra voor traineeship', eumax: 'Maximum buiten Nederland', euaf: 'Aftrek buiten Nederland', vk: 'Extra aftrek Verenigd Koninkrijk', afd: 'Extra voor gezochte afdeling' }[k], f = x => /^t[hy]\./.test(k) ? Math.round(x * 100) : x; stel(k, waarde(t), `${n} van ${f(G(k))} naar ${t.value}`); teken() }
  if (t.dataset.u) { const k = 'uit.' + t.dataset.u; stel(k, !t.checked, `${t.dataset.u} ${t.checked ? 'aan' : 'uit'}gezet`); teken() }
  if (t.dataset.t) { const k = t.dataset.t; stel(k, t.value.trim(), { zoek: 'Zoekwoorden Rijk', erbij: 'Titels die altijd mogen', plus: 'Woorden met extra punten', woord: 'Verborgen woorden' }[k] + ': ' + (t.value.trim() || 'leeg')); teken() }
  if (t.id === 'note') { const v = vind(nu); if (v) merk(v, { n: t.value }) }
  if (t.name === 'sort') { sort = t.value; glij(lijst) } if (t.name === 'kleur') { wisselKleur(t.value, t); t.closest('details').querySelector('summary span').textContent = t.value === 'auto' ? 'Volgt je apparaat' : t.closest('label').textContent }
});
addEventListener('keydown', e => { if (X && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); return openCmd() } if (e.key === 'Escape' && document.body.classList.contains('f')) { filterOpen(false); $('b-f').focus() } });
addEventListener('hashchange', () => { if (X) ga(1) }); addEventListener('resize', () => { if (X) duim() });
document.addEventListener('visibilitychange', () => { if (!X || !key) return; if (document.hidden) { const n = $('note'); if (n && $('dlg').open && n.value !== (M(nu).n || '')) { const v = vind(nu); if (v) merk(v, { n: n.value }) } stuur() } else { gelijk(); ververs() } });

/* ---------- licht en diepte volgen de muis ---------- */
const LICHT = '.pill,.rk,.hero,.dk,.card,.ev li,.kaart,#poort'; let lichtE = null;
function licht() {
  const e = lichtE; lichtE = null; if (!e?.target.closest) return;
  for (let el = e.target.closest(LICHT); el; el = el.parentElement?.closest(LICHT)) {
    const r = el.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; el.style.setProperty('--x', x + 'px'); el.style.setProperty('--y', y + 'px');
    if (rust.matches || e.pointerType !== 'mouse') continue; const k = el.id === 'hero' ? el.querySelector('.stapel') : el.matches('.ev li,.kaart') ? el : null; if (!k) continue;
    const s = k.getBoundingClientRect(), m = k === el ? 7 : 13, kl = n => Math.max(-1, Math.min(1, n)); k.style.setProperty('--ry', kl((e.clientX - s.left - s.width / 2) / (s.width / 2 + 60)) * m + 'deg'); k.style.setProperty('--rx', -kl((e.clientY - s.top - s.height / 2) / (s.height / 2 + 60)) * m + 'deg');
  }
}
addEventListener('pointermove', e => { if (vg?.aan) return; if (!lichtE) requestAnimationFrame(licht); lichtE = e }, { passive: true });
addEventListener('pointerout', e => { const k = e.target.closest?.('.ev li,.kaart,.hero'); if (!k || k.contains(e.relatedTarget)) return; const s = k.id === 'hero' ? k.querySelector('.stapel') : k; s?.style.removeProperty('--rx'); s?.style.removeProperty('--ry') });

/* ---------- vegen: stapel, rijen op de telefoon en panelen naar beneden ---------- */
let vg = null, vgKlaar = -1e4;
addEventListener('pointerdown', e => {
  lichtE = e; licht(); if (e.button || !X || dekBezig || e.target.closest?.('[data-a],[data-dek],[data-close],a')) return; const t = e.target;
  const k = t.closest('.stapel .dk:first-child'), r = !k && e.pointerType !== 'mouse' && tab === 'vacatures' && smal2.matches && t.closest('#list .card:has([data-a=gone])'), d = !k && !r && smal.matches && t.closest('.dt-kop')?.closest('dialog');
  if (k || r || d) vg = { el: k || r || d, s: k ? 'dk' : r ? 'rij' : 'blad', x: e.clientX, y: e.clientY, id: e.pointerId, t: e.timeStamp, aan: false, d: 0 };
});
addEventListener('pointermove', e => {
  if (!vg || e.pointerId !== vg.id) return; const dx = e.clientX - vg.x, dy = e.clientY - vg.y, el = vg.el, blad = vg.s === 'blad';
  if (!vg.aan) { if (Math.hypot(dx, dy) < 9) return; if (blad ? dy < Math.abs(dx) : Math.abs(dy) > Math.abs(dx)) return void (vg = null); vg.aan = true; try { el.setPointerCapture(vg.id) } catch { } if (!blad) el.classList.add(vg.s === 'dk' ? 'sleep' : 'veeg') }
  vg.d = blad ? Math.max(0, dy) : dx; const raak = Math.abs(vg.d) > (blad ? 130 : 92); if (raak && !vg.raak) navigator.vibrate?.(12); vg.raak = raak;
  if (blad) { el.style.transition = 'none'; el.style.transform = `translateY(${vg.d}px)` }
  if (vg.s === 'rij') { el.style.translate = dx + 'px'; el.classList.toggle('raak', raak) }
  if (vg.s === 'dk') { el.style.transform = `translate3d(${dx}px,${dy * .3}px,30px) rotateZ(${dx / 20}deg)`; el.style.setProperty('--ja', Math.max(0, Math.min(1, dx / 92))); el.style.setProperty('--nee', Math.max(0, Math.min(1, -dx / 92))) }
});
async function los(e) {
  if (!vg || e.pointerId !== vg.id) return; const g = vg, el = g.el, id = el.dataset.id; vg = null; if (!g.aan) return; vgKlaar = performance.now();
  const door = e.type === 'pointerup' && (g.raak || (Math.abs(g.d) > 36 && Math.abs(g.d) / (e.timeStamp - g.t) > .55)), a = g.d > 0 ? 'save' : 'gone';
  if (g.s === 'blad') { el.style.transition = el.style.transform = ''; if (door) el.close(); return }
  if (g.s === 'dk') { if (door) return dekWeg(a); el.classList.remove('sleep'); el.style.transform = ''; el.style.setProperty('--ja', 0); el.style.setProperty('--nee', 0); return }
  if (door && !rust.matches) await el.animate({ translate: (g.d > 0 ? 104 : -104) + '%' }, { duration: 190, easing: 'ease-out', fill: a === 'gone' ? 'forwards' : 'none' }).finished;
  el.classList.remove('raak'); if (door) { if (a === 'save') { el.style.translate = ''; el.classList.remove('veeg') } return doe(a, id) } el.style.translate = '0px'; el.classList.remove('veeg'); 
}
addEventListener('pointerup', los); addEventListener('pointercancel', los);
document.addEventListener('click', e => { if (performance.now() - vgKlaar < 300) { e.stopPropagation(); e.preventDefault() } }, true);
/* laat op de telefoon een keer zien dat je een rij kunt vegen */
async function veegtip() {
  if (!smal2.matches || rust.matches || await lees('veegtip')) return; const k = document.querySelector('#list .card:has([data-a=gone])'); if (!k) return;
  const o = new IntersectionObserver(([x]) => { if (!x.isIntersecting) return; o.disconnect(); schrijf('veegtip', 1); setTimeout(async () => { if (!k.isConnected || vg) return; k.classList.add('veeg'); await k.animate({ translate: ['0px', '-104px', '-104px', '0px'] }, { duration: 1500, easing: 'ease-in-out' }).finished; k.classList.remove('veeg') }, 500) }, { threshold: 1, rootMargin: '0px 0px -100px' }); o.observe(k);
}

/* ---------- snel zoeken: met Ctrl K of cmd K overal naartoe ---------- */
let cmdL = [], cmdI = 0;
function openCmd() { if (document.querySelector('dialog[open]')) return; filterOpen(false); $('cq').value = ''; cmdI = 0; cmdTeken(); $('cmd').showModal(); $('cq').focus() }
function cmdTeken() {
  const w = $('cq').value.toLowerCase().split(/\s+/).filter(Boolean), naar = h => () => { location.hash = h };
  const p = [['Vacatures', 'Pagina', naar('vacatures')], ['Bewaard', 'Pagina', naar('bewaard')], ['Weekcheck', 'Pagina', naar('week')], ["Programma's", 'Pagina', naar('vooruitblik')], ['Events', 'Pagina', naar('events')], ['Bedrijven voor een open sollicitatie', 'Pagina', naar('open')], ['Cijfers en bronnen', 'Pagina', naar('meer')], ['Instellingen', 'Openen', () => $('b-cfg').click()], ['Weergave licht', 'Actie', () => wisselKleur('light')], ['Weergave donker', 'Actie', () => wisselKleur('dark')], ['Weergave automatisch', 'Actie', () => wisselKleur('auto')], ...(X.token ? [['Zoek nu opnieuw', 'Actie', zoekNu]] : [])];
  const v = [...new Map([...basis(), ...bewaarde()].map(v => [v.id, v])).values()].sort((a, b) => b.n - a.n).map(v => [v.t, v.o, () => detail(v.id)]), past = x => w.every(k => (x[0] + ' ' + x[1]).toLowerCase().includes(k));
  cmdL = w.length ? [...p.filter(past), ...v.filter(past)].slice(0, 30) : [...p.slice(0, 5), ...v.slice(0, 5)]; cmdI = Math.max(0, Math.min(cmdI, cmdL.length - 1));
  $('cl').innerHTML = cmdL.map(([t, s], i) => `<li role="option" id="c${i}" data-i="${i}" aria-selected="${i === cmdI}"><b>${esc(t)}</b><span>${esc(s)}</span></li>`).join('') || '<li>Niets gevonden</li>'; cmdL.length ? $('cq').setAttribute('aria-activedescendant', 'c' + cmdI) : $('cq').removeAttribute('aria-activedescendant'); $('c' + cmdI)?.scrollIntoView({ block: 'nearest' });
}
function kiesCmd(i) { const k = cmdL[i]; if (!k) return; $('cmd').close(); k[2]() }
$('cq').addEventListener('input', () => { cmdI = 0; cmdTeken() });
$('cq').addEventListener('keydown', e => { const d = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (d) { e.preventDefault(); cmdI = (cmdI + d + cmdL.length) % (cmdL.length || 1); cmdTeken() } if (e.key === 'Enter') { e.preventDefault(); kiesCmd(cmdI) } });
$('cl').addEventListener('pointermove', e => { const i = +e.target.closest('li')?.dataset.i; if (i >= 0 && i !== cmdI) { cmdI = i; for (const l of $('cl').children) l.setAttribute('aria-selected', +l.dataset.i === i); $('cq').setAttribute('aria-activedescendant', 'c' + i) } });
begin();
