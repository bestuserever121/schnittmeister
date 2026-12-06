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
  const blaetter = gs.map(g => [...g.querySelectorAll('*')].filter(x =>
      [...x.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) || ['IMG','SVG','CANVAS'].includes(x.tagName.toUpperCase())));
  const proben = [];
  for (let k = 0; k <= Math.round(D * FPS); k++) {
    const t = Math.min(k / FPS, D - 0.001);
    tl.seek(t, false);
    const eintrag = { t: +t.toFixed(3), g: [] };
    gs.forEach((g, i) => {
      const s = +g.dataset.start, d = +g.dataset.duration;
      if (!(t >= s && t < s + d)) return;
      let maxOp = 0, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      const ops = [];
      for (const el of blaetter[i]) {
        let op = 1, e = el;
        while (e && e !== g.parentElement) { op *= +getComputedStyle(e).opacity; e = e.parentElement; }
        ops.push(Math.round(op * 100) / 100);
        if (op > maxOp) maxOp = op;
        if (op > 0.05) { const r = el.getBoundingClientRect();
          if (r.width > 0 && r.height > 0) { x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); } }
      }
      eintrag.g.push({ id: g.id, op: +maxOp.toFixed(3), l: ops,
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
