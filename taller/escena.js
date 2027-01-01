import * as T from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
const W = 720, H = 1280, R = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
R.setSize(W, H); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.toneMapping = T.ACESFilmicToneMapping; document.body.append(R.domElement);
const S = new T.Scene(), C = new T.PerspectiveCamera(38, W / H, .05, 60); S.background = new T.Color('#05070d'); S.fog = new T.FogExp2('#070a14', .06);
let sem = 7; const az = (a = 0, b = 1) => { sem = (sem * 16807) % 2147483647; return a + (b - a) * sem / 2147483647; };
const mat = (c, o = {}) => new T.MeshStandardMaterial({ color: c, roughness: .85, flatShading: true, ...o });
const luzm = (c, k = 2) => new T.MeshStandardMaterial({ color: '#000', emissive: c, emissiveIntensity: k });
function m(geo, material, x = 0, y = 0, z = 0, padre = S) { const o = new T.Mesh(geo, material); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; padre.add(o); return o; }
const caja = (w, h, d) => new T.BoxGeometry(w, h, d), cil = (a, b, h, n = 7) => new T.CylinderGeometry(a, b, h, n), g = (p = S, x = 0, y = 0, z = 0) => { const o = new T.Group(); o.position.set(x, y, z); p.add(o); return o; };
function deforma(geo, k) { const p = geo.attributes.position, v = new Map(); for (let i = 0; i < p.count; i++) { const c = [p.getX(i), p.getY(i), p.getZ(i)].map(n => n.toFixed(3)).join(); if (!v.has(c)) v.set(c, [az(-k, k), az(-k, k), az(-k, k)]); const d = v.get(c); p.setXYZ(i, p.getX(i) + d[0], p.getY(i) + d[1], p.getZ(i) + d[2]); } geo.computeVertexNormals(); return geo; }
function lienzo(w, h, f) { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t; }

/* ---------- elenco ---------- */
const PIEL = '#e39a6b', PELO = '#3a1a30';
/** Una persona. pelo: rulos | corto | nada; con sombrero, barba, aros y saco largo si hace falta. */
export function persona({ piel = PIEL, pelo = PELO, ropa = '#1f8f86', ropa2 = '#176f68', remera = '#fff1d6', pantalon = '#27305c', peinado = 'rulos', aros = false, sombrero = null, barba = null, saco = false, alto = 1 }) {
  const raiz = g(), PIEL = piel, PELO = pelo, CAMP = ropa; raiz.scale.setScalar(alto); const c = raiz.c = g(raiz), t = c.torso = g(c, 0, .92, 0);
  m(deforma(cil(.2, .17, .34, 8), .008), mat(CAMP), 0, .3, 0, t).scale.z = .72; m(cil(.17, .19, .2, 8), mat(CAMP), 0, .06, 0, t).scale.z = .75;
  m(caja(.12, .36, .03), mat(remera), 0, .28, .137, t);
  for (const s of [-1, 1]) m(caja(.05, .15, .03), mat(ropa2), s * .075, .42, .14, t).rotation.z = s * .35;
  m(cil(.055, .06, .12, 6), mat(new T.Color(piel).multiplyScalar(.8)), 0, .5, 0, t);
  const h = c.cabeza = g(t, 0, .56, .01);
  const cr = deforma(new T.IcosahedronGeometry(.135, 3), .0022); cr.scale(1, 1.18, .98); m(cr, mat(PIEL), 0, .12, 0, h);
  m(new T.ConeGeometry(.018, .05, 4), mat(new T.Color(piel).multiplyScalar(.9)), 0, .1, .14, h).rotation.x = -.35;
  c.ojos = [-1, 1].map(s => { const o = g(h, s * .05, .13, .112); m(new T.SphereGeometry(.025, 10, 8), mat('#e9e2dc', { flatShading: false, roughness: .4 }), 0, 0, 0, o).scale.z = .5; const p = o.p = m(new T.SphereGeometry(.0145, 8, 6), mat('#2a120e', { roughness: .15, flatShading: false }), 0, 0, .009, o); p.scale.z = .6; o.brillo = m(new T.SphereGeometry(.004, 5, 4), luzm('#fff', 1.5), .006, .007, .018, o); return o; });
  c.cejas = [-1, 1].map(s => { const o = m(caja(.055, .011, .012), mat(PELO), s * .053, .182, .126, h); o.rotation.z = -s * .08; return o; });
  c.boca = m(new T.SphereGeometry(.026, 9, 7), mat('#4a0f1c', { roughness: .5 }), 0, .045, .122, h); c.boca.scale.set(1, .16, .4);
  c.labio = m(caja(.05, .007, .01), mat('#b5594e'), 0, .052, .128, h);
  const pg = mat(PELO, { roughness: .7 }); m(new T.IcosahedronGeometry(peinado === 'nada' ? .001 : .152, 1), pg, 0, .155, -.034, h);
  if (peinado === 'rulos') {
  for (let i = 0; i < 46; i++) { const a = az(.12, 1) * Math.PI * 2, e = az(-.35, 1.5), r = .165 + az(0, .03), x = Math.cos(a) * Math.cos(e) * r, y = Math.sin(e) * r, z = Math.sin(a) * Math.cos(e) * r; if (z > .06 && y < .1) continue; m(deforma(new T.IcosahedronGeometry(az(.05, .078), 0), .01), pg, x, .14 + y, z - .02, h); }
  for (const s of [-1, 1]) for (let i = 0; i < 6; i++) m(deforma(new T.IcosahedronGeometry(az(.045, .065), 0), .01), pg, s * az(.14, .19), az(-.06, .12), az(-.08, .02), h);
  }
  if (peinado === 'corto') for (let i = 0; i < 30; i++) { const a = az(0, 6.283), e = az(.35, 1.5), r = .148; const x = Math.cos(a) * Math.cos(e) * r, z = Math.sin(a) * Math.cos(e) * r; if (z > .09 && e < .7) continue; m(deforma(new T.IcosahedronGeometry(az(.03, .048), 0), .008), pg, x, .15 + Math.sin(e) * r * 1.1, z - .015, h); }
  if (barba) for (let i = 0; i < 34; i++) { const a = az(.25, 2.9), y = az(-.055, .055); m(deforma(new T.IcosahedronGeometry(az(.02, .034), 0), .006), mat(barba), Math.cos(a) * .118, y - (y > .02 && Math.abs(Math.cos(a)) < .5 ? .05 : 0), Math.sin(a) * .118 + .005, h); }
  const gorro = p => { const s = g(p); m(cil(.27, .27, .018, 14), mat(sombrero ?? '#30303f'), 0, .232, 0, s); m(cil(.125, .155, .15, 10), mat(sombrero ?? '#30303f'), 0, .3, 0, s); m(cil(.157, .159, .03, 10), mat('#5a1f1a'), 0, .25, 0, s); return s; };
  c.sombrero = gorro(h); c.usaSombrero = !!sombrero;
  if (saco) { m(deforma(cil(.2, .27, .75, 8), .006), mat(CAMP), 0, -.25, 0, t).scale.z = .75; }
  if (aros) for (const s of [-1, 1]) m(new T.TorusGeometry(.022, .006, 5, 10), mat('#f2b544', { metalness: .6, roughness: .3 }), s * .142, .03, .04, h);
  const brazo = s => { const b = g(t, s * .215, .43, 0); m(deforma(cil(.055, .048, .27, 6), .004), mat(CAMP), 0, -.13, 0, b); const f = b.f = g(b, 0, -.27, 0); m(cil(.045, .036, .23, 6), mat(CAMP), 0, -.1, 0, f); m(deforma(caja(.055, .08, .035), .005), mat(PIEL), 0, -.25, 0, f); for (let i = 0; i < 4; i++) m(caja(.012, .05, .016), mat(PIEL), -.021 + i * .014, -.305, 0, f); return b; };
  c.bi = brazo(-1); c.bd = brazo(1);
  const sm = c.sombreroMano = gorro(c.bi.f); sm.rotation.x = Math.PI / 2; sm.position.set(.0, -.5, -.2);
  const tel = c.tel = g(c.bd.f, -.02, -.27, .035); m(caja(.055, .11, .01), mat('#11131c'), 0, 0, 0, tel); m(caja(.048, .1, .002), luzm('#5fc9ff', 1.4), 0, 0, -.007, tel);
  for (const s of [-1, 1]) { const p = g(c, s * .085, .92, 0); (c.piernas ??= []).push(p); m(cil(.085, .065, .46, 6), mat(pantalon), 0, -.22, 0, p); const q = p.q = g(p, 0, -.45, 0); m(cil(.062, .05, .42, 6), mat(pantalon), 0, -.2, 0, q); m(caja(.085, .07, .19), mat('#e8e2d6'), 0, -.42, .035, q); }
  return raiz;
}
export const elenco = {
  caro: persona({ aros: true }),
  nico: persona({ ropa: '#c8752c', ropa2: '#8f4d18', remera: '#2b3350', pantalon: '#3a3a44', pelo: '#2a1a14', peinado: 'corto', alto: 1.06 }),
  hombre: persona({ piel: '#b98a6a', ropa: '#1b1d27', ropa2: '#0f1017', remera: '#4a4038', pantalon: '#15161d', pelo: '#8d8a88', peinado: 'nada', barba: '#a7a29c', sombrero: '#30303f', saco: true, alto: 1.1 }),
};
/* ---------- calle ---------- */
export const calle = g(); {
  const piso = m(new T.PlaneGeometry(16, 14), mat('#0c0f18', { roughness: .16, metalness: .55, flatShading: false }), 0, 0, 3, calle); piso.rotation.x = -Math.PI / 2;
  const pared = mat('#3a2f3d'); m(caja(3.2, 4.6, .3), pared, -2.95, 2.3, -.15, calle); m(caja(3.2, 4.6, .3), pared, 2.95, 2.3, -.15, calle); m(caja(9.2, 2.1, .3), pared, 0, 3.55, -.15, calle);
  for (let i = 0; i < 46; i++) { const x = az(-4.4, 4.4), y = az(.1, 4.4); if (Math.abs(x) < 1.5 && y < 2.7) continue; m(caja(az(.2, .42), .11, .03), mat(az() > .5 ? '#4a3c4c' : '#30263a'), x, y, .015, calle); }
  m(caja(9, .16, .7), mat('#20222e'), 0, .06, .4, calle);
  const tx = lienzo(1024, 220, (c, w, h) => { c.fillStyle = '#000'; c.fillRect(0, 0, w, h); c.font = 'bold 150px "Alfa"'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#ff5a3c'; c.fillText('ESTAMPADOS', w / 2, h / 2 + 6, w - 40); });
  m(caja(2.9, .66, .1), mat('#15161f'), 0, 3.05, .1, calle); calle.cartel = m(new T.PlaneGeometry(2.75, .58), new T.MeshStandardMaterial({ color: '#000', emissive: '#fff', emissiveMap: tx, emissiveIntensity: 1.6 }), 0, 3.05, .16, calle);
  calle.lc = new T.PointLight('#ff5230', 9, 7, 1.6); calle.lc.position.set(0, 2.8, .9); calle.add(calle.lc);
  m(cil(.05, .07, 4.2, 6), mat('#1b1d28'), -2.3, 2.1, 1.7, calle); m(caja(.7, .07, .16), mat('#1b1d28'), -2.0, 4.15, 1.7, calle); m(caja(.34, .04, .13), luzm('#ffd9a0', 5), -1.8, 4.1, 1.7, calle);
  const f = calle.farol = new T.SpotLight('#ffc98a', 60, 9, .62, .7, 1.4); f.position.set(-1.8, 4.05, 1.7); f.target.position.set(-.3, 0, 1.5); f.castShadow = true; f.shadow.mapSize.set(1024, 1024); f.shadow.bias = -.002; calle.add(f, f.target);
  const az2 = new T.DirectionalLight('#5a7dff', .9); az2.position.set(4, 5, 6); calle.relleno = new T.PointLight('#8fa8ff', 0, 5, 1.2); calle.add(calle.relleno); calle.add(az2, new T.HemisphereLight('#33457a', '#120d14', .9));
  const n = 900, p = new Float32Array(n * 6); calle.ll = Array.from({ length: n }, () => [az(-4, 4), az(0, 6), az(.5, 6.5), az(7, 10)]); const ge = new T.BufferGeometry(); ge.setAttribute('position', new T.BufferAttribute(p, 3)); calle.lluvia = new T.LineSegments(ge, new T.LineBasicMaterial({ color: '#a9c4ff', transparent: true, opacity: .33 })); calle.lluvia.frustumCulled = false; calle.add(calle.lluvia);
  calle.gotas = Array.from({ length: 34 }, () => { const o = m(new T.RingGeometry(.03, .038, 10), new T.MeshBasicMaterial({ color: '#8fb0ff', transparent: true }), az(-3, 3), .006, az(.9, 5), calle); o.rotation.x = -Math.PI / 2; o.f = az(); o.castShadow = false; return o; });
}
/* ---------- persiana, compartida ---------- */
export const persiana = g(); for (let i = 0; i < 18; i++) m(caja(2.75, .13, .05), mat(i % 2 ? '#565d73' : '#474d62', { metalness: .5, roughness: .5 }), 0, .075 + i * .145, -.05, persiana);
const humo = lienzo(64, 64, x => { const z = x.createRadialGradient(32, 32, 0, 32, 32, 32); z.addColorStop(0, '#ffffffcc'); z.addColorStop(1, '#ffffff00'); x.fillStyle = z; x.fillRect(0, 0, 64, 64); });
/* resplandor de la calle, visto desde adentro */
export const afuera = m(new T.PlaneGeometry(9, 7), new T.MeshBasicMaterial({ fog: false, map: lienzo(256, 200, (x, w, h) => { x.fillStyle = '#060a18'; x.fillRect(0, 0, w, h); const z = x.createRadialGradient(128, 105, 4, 128, 110, 95); z.addColorStop(0, '#cfe0ff'); z.addColorStop(.25, '#6f93e6'); z.addColorStop(1, '#0a122a00'); x.fillStyle = z; x.fillRect(0, 0, w, h); }) }), 0, 1.7, 5.2); afuera.rotation.y = Math.PI; afuera.castShadow = afuera.receiveShadow = false;
/** Diseños de remera (lienzo de 512). Para uno nuevo, sumá una función acá y nombrala en "tipo". */
export const DISENOS = {
  cara(c) {  c.fillStyle = '#1b2350'; c.beginPath(); c.arc(256, 220, 205, 0, 7); c.fill(); c.fillStyle = '#e9572f'; c.beginPath(); c.arc(256, 220, 188, 0, 7); c.fill(); c.save(); c.clip(); c.fillStyle = PELO; for (let i = 0; i < 26; i++) { const a = i / 26 * 6.283; c.beginPath(); c.arc(256 + Math.cos(a) * 88, 190 + Math.sin(a) * 92, 44, 0, 7); c.fill(); } c.fillStyle = '#1f8f86'; c.beginPath(); c.moveTo(90, 440); c.lineTo(190, 340); c.lineTo(322, 340); c.lineTo(422, 440); c.fill(); c.fillStyle = PIEL; c.beginPath(); c.ellipse(256, 222, 74, 96, 0, 0, 7); c.fill(); c.fillStyle = PELO; c.beginPath(); c.ellipse(256, 140, 84, 40, 0, 0, 7); c.fill(); for (const s of [-1, 1]) { c.fillStyle = '#fff'; c.beginPath(); c.arc(256 + s * 31, 218, 17, 0, 7); c.fill(); c.fillStyle = '#1a0a10'; c.beginPath(); c.arc(256 + s * 31, 218, 8, 0, 7); c.fill(); } c.fillStyle = '#5a1020'; c.beginPath(); c.ellipse(256, 276, 15, 21, 0, 0, 7); c.fill(); c.restore(); c.font = 'bold 74px "Alfa"'; c.textAlign = 'center'; c.lineWidth = 14; c.strokeStyle = '#1b2350'; c.strokeText('CARO', 256, 486); c.fillStyle = '#fff1d6'; c.fillText('CARO', 256, 486); },
  puerta(c, { nombre }) { c.fillStyle = '#1b2350'; c.beginPath(); c.arc(256, 210, 200, 0, 7); c.fill(); c.fillStyle = '#ffd166'; c.fillRect(176, 60, 160, 290); c.beginPath(); c.moveTo(176, 350); c.lineTo(336, 350); c.lineTo(400, 400); c.lineTo(112, 400); c.fill(); c.fillStyle = '#1b2350'; c.beginPath(); c.arc(256, 150, 32, 0, 7); c.fill(); c.beginPath(); c.roundRect(214, 188, 84, 100, 22); c.fill(); c.fillRect(222, 270, 28, 92); c.fillRect(262, 270, 28, 92); c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.font = 'bold 110px "Alfa"'; c.lineWidth = 16; c.lineJoin = 'round'; c.strokeStyle = '#1b2350'; c.strokeText(nombre, 256, 494); c.fillStyle = '#e9572f'; c.fillText(nombre, 256, 494); },
  texto(c, { lineas = [], color = '#c8321f' }) { const n = lineas.length; c.textAlign = 'center'; c.textBaseline = 'middle'; lineas.forEach((l, i) => { let t = 190 - n * 25; do { c.font = `bold ${t}px "Alfa"`; t -= 4; } while (c.measureText(l).width > 480 && t > 30); c.lineWidth = 12; c.lineJoin = 'round'; c.strokeStyle = '#1b2350'; const y = 256 + (i - (n - 1) / 2) * (420 / n); c.strokeText(l, 256, y); c.fillStyle = color; c.fillText(l, 256, y); }); },
};
/* ---------- taller ---------- */
export const taller = g(); {
  const piso = m(new T.PlaneGeometry(9, 9), mat('#3b2a22', { roughness: .6 }), 0, 0, -4.3, taller); piso.rotation.x = -Math.PI / 2; for (let i = 0; i < 9; i++) m(caja(9, .004, .02), mat('#20150f'), 0, .003, -.5 - i * .9, taller);
  m(caja(9, 4, .2), mat('#4a3a34'), 0, 2, -8, taller); m(caja(.2, 4, 9), mat('#40322f'), -3.4, 2, -4, taller); m(caja(.2, 4, 9), mat('#40322f'), 3.4, 2, -4, taller); m(caja(9, .2, 9), mat('#1a1416'), 0, 3.7, -4.3, taller);
  const cols = ['#c94a35', '#d99a35', '#2e8f8a', '#e8dcc0', '#3b5fa4', '#a8365f'];
  const rem = (x, y, z, c, r = 0, p = taller) => { const s = new T.Shape(); [[-.08, 0], [-.27, -.07], [-.35, -.23], [-.23, -.29], [-.19, -.2], [-.2, -.62], [.2, -.62], [.19, -.2], [.23, -.29], [.35, -.23], [.27, -.07], [.08, 0], [0, -.05]].forEach(([a, b], i) => i ? s.lineTo(a, b) : s.moveTo(a, b)); const o = m(new T.ExtrudeGeometry(s, { depth: .035, bevelEnabled: false }), mat(c), x, y, z, p); o.rotation.y = r; return o; };
  taller.rem = [];
  for (const z of [-2.3, -5.2]) { m(cil(.012, .012, 6.6, 5), mat('#8a7f70'), 0, 2.72, z, taller).rotation.z = Math.PI / 2; for (let i = 0; i < 7; i++) if (Math.abs(-2.7 + i * .9) > .8 || z < -4) taller.rem.push(rem(-2.7 + i * .9, 2.68, z, cols[(i * 5 + (z < -4 ? 2 : 0)) % 6], az(-.35, .35))); }
  for (const s of [-1, 1]) { for (let k = 0; k < 3; k++) { m(caja(.45, .05, 3.4), mat('#5b4130'), s * 3.05, .55 + k * .65, -4.2, taller); for (let i = 0; i < 8; i++) { const h = az(.12, .3); m(caja(.32, h, .3), mat(cols[Math.floor(az(0, 6))]), s * 3.05, .58 + k * .65 + h / 2, -5.7 + i * .42, taller); } } }
  for (let i = 0; i < 9; i++) m(cil(.05, .05, .2, 7), mat(['#25b7d3', '#e23a86', '#f7c92e', '#222'][i % 4]), 1.15 + (i % 3) * .15, 1.0, -4.0 - Math.floor(i / 3) * .15, taller);
  m(caja(2.9, .08, 1), mat('#6b4a33'), .1, .86, -4.1, taller); for (const s of [-1, 1]) for (const z of [-3.7, -4.5]) m(caja(.09, .84, .09), mat('#4c3325'), .1 + s * 1.3, .42, z, taller);
  const p = taller.pl = g(taller, -.15, .9, -4.1); m(caja(.8, .16, .62), mat('#8c2a24', { metalness: .3, roughness: .5 }), 0, .08, 0, p); m(caja(.7, .035, .54), mat('#cfc9da', { metalness: .7, roughness: .35 }), 0, .18, 0, p); m(caja(.14, .62, .12), mat('#3a3550'), 0, .38, -.34, p);
  const tapa = p.tapa = g(p, 0, .3, -.3); m(caja(.76, .2, .6), mat('#c23f31', { metalness: .3, roughness: .45 }), 0, .03, .3, tapa); m(caja(.7, .03, .54), luzm('#ff5a1f', 1.1), 0, -.085, .3, tapa); p.manija = m(cil(.022, .022, .5, 6), mat('#d9d4ea', { metalness: .8, roughness: .3 }), 0, .2, .62, tapa); p.manija.rotation.z = Math.PI / 2; for (const s of [-1, 1]) m(caja(.03, .03, .3), mat('#8b85ab'), s * .22, .16, .5, tapa).rotation.x = -.4;
  p.dt = lienzo(256, 128, () => {}); p.pinta = (s, c) => { const q = p.dt.image.getContext('2d'); q.fillStyle = '#120608'; q.fillRect(0, 0, 256, 128); q.fillStyle = c; q.font = 'bold 82px monospace'; q.textAlign = 'center'; q.textBaseline = 'middle'; q.fillText(s, 128, 68); p.dt.needsUpdate = true; }; p.pinta('165°', '#ff4a2a');
  m(new T.PlaneGeometry(.26, .12), new T.MeshStandardMaterial({ color: '#000', emissive: '#fff', emissiveMap: p.dt, emissiveIntensity: 2 }), 0, .04, .602, tapa);
  p.led = m(new T.SphereGeometry(.018, 8, 6), luzm('#ff2a10', 6), .3, .05, .605, tapa);
  p.rem = g(p, 0, .205, .02); rem(0, .3, 0, '#f3ead6', 0, p.rem); p.rem.rotation.x = -Math.PI / 2; p.rem.scale.setScalar(.85);
  const dorso = (z, r) => { const t = lienzo(512, 512, () => {}), o = m(new T.PlaneGeometry(.32, .32), new T.MeshStandardMaterial({ map: t, transparent: true, roughness: .9 }), 0, .0, z, p.rem); o.rotation.y = r; o.castShadow = false; return t; };
  p.rem.caras = { frente: dorso(.039, 0), espalda: dorso(-.004, Math.PI) };
  p.estampar = (lado, d) => { const t = p.rem.caras[lado], c = t.image.getContext('2d'), k = JSON.stringify(d ?? null); if (t.que === k) return; t.que = k; c.clearRect(0, 0, 512, 512); if (d) (DISENOS[d.tipo] ?? DISENOS.texto)(c, d); t.needsUpdate = true; };
  p.l = new T.PointLight('#ff5a20', 0, 3.2, 1.6); p.l.position.set(0, .42, .75); p.add(p.l);
  p.vapor = Array.from({ length: 16 }, () => { const o = m(new T.PlaneGeometry(.3, .3), new T.MeshBasicMaterial({ map: humo, transparent: true, opacity: .3, depthWrite: false, color: '#ffb08a' }), 0, 0, 0, p); o.castShadow = false; o.f = az(); o.dx = az(-.36, .36); return o; });
  const re = taller.reloj = g(taller, -1.15, 2.15, -7.86); m(cil(.36, .36, .07, 20), mat('#2a1c18'), 0, 0, 0, re).rotation.x = Math.PI / 2; const cr = m(new T.CircleGeometry(.32, 28), mat('#efe4cc', { emissive: '#efe4cc', emissiveIntensity: .12 }), 0, 0, .037, re); cr.castShadow = false;
  for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6, o = m(caja(i % 3 ? .012 : .022, i % 3 ? .035 : .06, .006), mat('#2a1c18'), Math.sin(a) * .275, Math.cos(a) * .275, .042, re); o.rotation.z = -a; }
  const aguja = (w, h, c, z) => { const e = g(re, 0, 0, z); m(caja(w, h, .006), mat(c), 0, h / 2 - .03, 0, e); return e; }; re.h = aguja(.026, .19, '#1a0f0c', .048); re.m = aguja(.018, .27, '#1a0f0c', .054); re.s = aguja(.008, .28, '#c8321f', .06);
  taller.amb = new T.HemisphereLight('#35508a', '#1a0f0c', .55); taller.add(taller.amb);
  const pu = taller.puerta = new T.SpotLight('#9db8ff', 70, 14, .5, .5, 1.3); pu.position.set(0, 3.2, 3.6); pu.target.position.set(0, .6, -4.4); pu.castShadow = true; pu.shadow.mapSize.set(1024, 1024); pu.shadow.bias = -.002; taller.add(pu, pu.target);
  const cl = taller.contra = new T.SpotLight('#ff8a4a', 14, 8, .8, .8, 1.4); cl.position.set(2.6, 2.9, -6.6); cl.target.position.set(0, 1.2, -3); taller.add(cl, cl.target);
  taller.cara = new T.PointLight('#ffb48a', 1.2, 2.6, 1.5); taller.add(taller.cara);
  const pg = new T.BufferGeometry(), pp = new Float32Array(260 * 3); taller.mo = Array.from({ length: 260 }, () => [az(-2.6, 2.6), az(.2, 3.2), az(-7, -.4), az(0, 6.28)]); pg.setAttribute('position', new T.BufferAttribute(pp, 3)); taller.polvo = new T.Points(pg, new T.PointsMaterial({ color: '#ffe2c0', size: .02, map: humo, transparent: true, opacity: .6, depthWrite: false })); taller.polvo.frustumCulled = false; taller.add(taller.polvo);
}
const comp = new EffectComposer(R); comp.setSize(W, H); comp.addPass(new RenderPass(S, C)); const bl = new UnrealBloomPass(new T.Vector2(W / 2, H / 2), .4, .5, .92); comp.addPass(bl); comp.addPass(new OutputPass());
export { T, S, C, R, comp, bl, W, H };
