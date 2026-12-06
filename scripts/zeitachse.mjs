#!/usr/bin/env node
// zeitachse.mjs - tastet eine HyperFrames-Komposition in Chromium ab (ohne npm).
//   node zeitachse.mjs <index.html> <aus.json> --breite 960 --hoehe 540 --skala 0.5 --dauer 31 --fps 10
// Je Abtastzeit: fuer jede Grafik (.g) die sichtbare Deckkraft, das Rechteck auf
// der Buehne und den Text; fuer die Kamera Transformationsmatrix, clip-path, Deckkraft.
// Die Zeitleiste wird mit seek(t, false) angefahren, damit Rueckrufe mitlaufen.
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, existsSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const a = process.argv.slice(2);
const opt = (n, d) => { const i = a.indexOf(n); return i >= 0 ? a[i + 1] : d; };
const datei = resolve(a[0]), aus = resolve(a[1]);
const B = +opt('--breite', 1920), H = +opt('--hoehe', 1080), SK = +opt('--skala', 1);
const DAUER = +opt('--dauer', 10), FPS = +opt('--fps', 10), CID = opt('--id', 'main');

const profil = mkdtempSync(join(tmpdir(), 'zeitachse-'));
const chrome = spawn(process.env.CHROMIUM || 'chromium', ['--headless=new', '--remote-debugging-port=0',
  `--user-data-dir=${profil}`, '--no-sandbox', '--disable-dev-shm-usage', '--hide-scrollbars', '--mute-audio',
  '--allow-file-access-from-files', '--autoplay-policy=no-user-gesture-required',
  `--window-size=${B},${H}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'], detached: true });
let stderr = ''; chrome.stderr.on('data', (d) => { stderr += d; });
const weg = () => { try { process.kill(-chrome.pid, 'SIGKILL'); } catch {}
  for (let i = 0; i < 20; i++) { try { rmSync(profil, { recursive: true, force: true }); break; } catch { execFileSync('sleep', ['0.05']); } } };
process.on('exit', weg);
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { weg(); process.exit(130); });

let port = null;
for (let i = 0; i < 200 && !port; i++) {
  const f = join(profil, 'DevToolsActivePort');
  if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim() || null;
  if (chrome.exitCode !== null) { console.error(stderr.slice(-1500)); process.exit(1); }
  await sleep(50);
}
const ziel = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
const ws = new WebSocket(ziel.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.addEventListener('open', r); ws.addEventListener('error', j); });
let id = 0; const offen = new Map(); const ereignisse = new Map();
ws.addEventListener('message', (e) => { const m = JSON.parse(e.data);
  if (m.id !== undefined) { const p = offen.get(m.id); offen.delete(m.id); m.error ? p.j(new Error(m.error.message)) : p.r(m.result); }
  else for (const h of ereignisse.get(m.method) || []) h(m.params); });
const send = (method, params = {}) => new Promise((r, j) => { const i = ++id; offen.set(i, { r, j }); ws.send(JSON.stringify({ id: i, method, params })); });
const einmal = (m) => new Promise((r) => { ereignisse.set(m, [(p) => { ereignisse.delete(m); r(p); }]); });

await send('Page.enable'); await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: B, height: H, deviceScaleFactor: 1, mobile: false });
const geladen = einmal('Page.loadEventFired');
await send('Page.navigate', { url: 'file://' + datei });
await Promise.race([geladen, sleep(20000)]);
const js = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text + ' ' + (r.exceptionDetails.exception?.description || '')); return r.result.value; };
await js('document.fonts.ready.then(()=>1)');
await sleep(300);

const ergebnis = await js(`(() => {
  const tl = (window.__timelines || {})[${JSON.stringify(CID)}];
  if (!tl) return { fehler: 'keine Zeitleiste ${CID}' };
  const SK = ${SK}, D = ${DAUER}, FPS = ${FPS};
  const gs = [...document.querySelectorAll('.g')];
  const cam = document.getElementById('cam');
  const konsole = [];
  // Blaetter: Elemente, die man sieht. Ein <svg> zaehlt ueber seine Formen, nicht als
  // ganzes Rechteck (sonst deckt ein Kreide-SVG in voller lage scheinbar jedes Gesicht);
  // Formen in defs/clipPath/mask/filter sind keine Bildteile. Flaechen mit Hintergrund zaehlen mit.
  const FORM = 'path,circle,ellipse,line,polyline,polygon,rect,text,image,use';
  const UNSICHTBAR = 'defs,clipPath,mask,filter,pattern,symbol,linearGradient,radialGradient,marker';
  const blaetter = gs.map(g => [...g.querySelectorAll('*')].filter(x => {
      const tag = x.tagName.toLowerCase();
      if (x instanceof SVGElement) {
        if (x.closest(UNSICHTBAR)) return false;
        if (tag === 'svg') return !x.querySelector(FORM);
        return FORM.split(',').includes(tag);
      }
      if (['img', 'canvas', 'video'].includes(tag)) return true;
      if ([...x.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return true;
      const cs = getComputedStyle(x);
      const bg = cs.backgroundColor.match(/[\\d.]+/g);
      return cs.backgroundImage !== 'none' || (bg && (bg.length < 4 ? true : +bg[3] > 0.1) && cs.backgroundColor !== 'rgba(0, 0, 0, 0)');
  }));
  // sichtbares Rechteck eines Blatts: durch clip-path inset und overflow der Vorfahren
  // beschnitten, ungezeichnete Striche (dashoffset >= Strichlaenge) und visibility:hidden = leer
  function sichtbar(el, g) {
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return null;
    if (el instanceof SVGElement && cs.strokeDasharray && cs.strokeDasharray !== 'none') {
      const da = parseFloat(cs.strokeDasharray), off = Math.abs(parseFloat(cs.strokeDashoffset) || 0);
      const ohneFuellung = cs.fill === 'none' || +cs.fillOpacity === 0;
      if (da > 0 && off >= da * 0.98 && ohneFuellung) return null;
    }
    const r0 = el.getBoundingClientRect();
    let [x0, y0, x1, y1] = [r0.left, r0.top, r0.right, r0.bottom];
    for (let e = el; e && e !== g.parentElement; e = e.parentElement) {
      const es = getComputedStyle(e);
      const er = e.getBoundingClientRect();
      const m = es.clipPath && es.clipPath.match(/^inset\\(([^)]*)\\)/);
      if (m) {
        const w = m[1].split(/\\s+round\\s+/)[0].trim().split(/\\s+/);
        const v = [w[0], w[1] ?? w[0], w[2] ?? w[0], w[3] ?? w[1] ?? w[0]];
        const px = (t, ref) => t.endsWith('%') ? parseFloat(t) / 100 * ref : parseFloat(t) || 0;
        x0 = Math.max(x0, er.left + px(v[3], er.width)); x1 = Math.min(x1, er.right - px(v[1], er.width));
        y0 = Math.max(y0, er.top + px(v[0], er.height)); y1 = Math.min(y1, er.bottom - px(v[2], er.height));
      }
      if (e !== el && es.overflow !== 'visible' && !(e instanceof SVGElement)) {
        x0 = Math.max(x0, er.left); x1 = Math.min(x1, er.right);
        y0 = Math.max(y0, er.top); y1 = Math.min(y1, er.bottom);
      }
      if (x1 - x0 < 1 || y1 - y0 < 1) return null;
    }
    return [x0, y0, x1, y1];
  }
  const proben = [];
  for (let k = 0; k <= Math.round(D * FPS); k++) {
    const t = Math.min(k / FPS, D - 0.001);
    tl.seek(t, false);
    const eintrag = { t: +t.toFixed(3), g: [] };
    gs.forEach((g, i) => {
      const s = +g.dataset.start, d = +g.dataset.duration;
      if (!(t >= s && t < s + d)) return;
      let maxOp = 0, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      const ops = [], rs = [];
      for (const el of blaetter[i]) {
        let op = 1, e = el;
        while (e && e !== g.parentElement) { op *= +getComputedStyle(e).opacity; e = e.parentElement; }
        const r = op > 0.05 ? sichtbar(el, g) : null;
        if (!r) op = 0;      // beschnitten oder ungezeichnet = nicht zu sehen
        ops.push(Math.round(op * 100) / 100);
        if (op > maxOp) maxOp = op;
        if (r) {
          x0 = Math.min(x0, r[0]); y0 = Math.min(y0, r[1]); x1 = Math.max(x1, r[2]); y1 = Math.max(y1, r[3]);
          if (op >= 0.5) rs.push([r[0] / SK, r[1] / SK, (r[2] - r[0]) / SK, (r[3] - r[1]) / SK].map(v => Math.round(v)));
        }
      }
      eintrag.g.push({ id: g.id, op: +maxOp.toFixed(3), l: ops, rs,
        r: x1 > x0 ? [x0 / SK, y0 / SK, (x1 - x0) / SK, (y1 - y0) / SK].map(v => Math.round(v)) : null });
    });
    const cs = getComputedStyle(cam);
    eintrag.cam = { m: cs.transform, clip: cs.clipPath, op: +cs.opacity };
    proben.push(eintrag);
  }
  const texte = {}; gs.forEach(g => { texte[g.id] = g.innerText.replace(/\\s+/g, ' ').trim(); });
  return { proben, texte, starts: Object.fromEntries(gs.map(g => [g.id, [+g.dataset.start, +g.dataset.duration]])) };
})()`);
writeFileSync(aus, JSON.stringify(ergebnis));
console.log(ergebnis.fehler ? 'FEHLER ' + ergebnis.fehler : `${ergebnis.proben.length} Proben, ${Object.keys(ergebnis.texte).length} Grafiken`);
process.exit(ergebnis.fehler ? 1 : 0);
