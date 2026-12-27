// Muñecos y objetos 3D, armados con formas simples. Medidas: el piso es y=0 y una persona mide unos 2,6.
import * as T from './three.module.js';
export {T};
const mats = new Map(), geos = new Map();
export function mat(c, o = {}) {
  const k = c + JSON.stringify(o); if (!mats.has(k)) mats.set(k, new T.MeshStandardMaterial({color: c, roughness: o.r ?? .55, metalness: o.m ?? 0, emissive: o.e ?? 0x000000, emissiveIntensity: o.ei ?? 1, transparent: !!o.a, opacity: o.a ?? 1, side: o.d ? T.DoubleSide : T.FrontSide}));
  return mats.get(k);
}
const geo = (k, f) => (geos.has(k) || geos.set(k, f()), geos.get(k));
export const rb = (w, h, d, r = .1, n = 7) => geo(`rb${w},${h},${d},${r}`, () => { // caja redondeada
  r = Math.min(r, w/2, h/2, d/2); const g = new T.BoxGeometry(w, h, d, n, n, n), p = g.attributes.position, q = g.attributes.normal, v = new T.Vector3(), i = new T.Vector3(), L = new T.Vector3(w/2-r, h/2-r, d/2-r);
  for (let k = 0; k < p.count; k++) { v.fromBufferAttribute(p, k); // los cortes se juntan en los bordes para que la curva sea suave
    for (const [a, m] of [['x', w/2], ['y', h/2], ['z', d/2]]) { const s = v[a]/m; v[a] = Math.sign(s)*m*Math.sin(Math.abs(s)*Math.PI/2)**.75; }
    i.copy(v).clamp(L.clone().negate(), L); const n2 = v.clone().sub(i); if (n2.lengthSq() < 1e-9) n2.fromBufferAttribute(q, k); n2.normalize(); v.copy(i).addScaledVector(n2, r); p.setXYZ(k, v.x, v.y, v.z); q.setXYZ(k, n2.x, n2.y, n2.z); }
  return g; });
export const sph = (r = 1) => geo('s'+r, () => new T.SphereGeometry(r, 24, 18));
export const cap = (r, l) => geo(`c${r},${l}`, () => new T.CapsuleGeometry(r, l, 6, 16));
export const cyl = (a, b, h, n = 28) => geo(`y${a},${b},${h},${n}`, () => new T.CylinderGeometry(a, b, h, n));
export const tor = (R, r, arc = Math.PI*2) => geo(`t${R},${r},${arc}`, () => new T.TorusGeometry(R, r, 10, 32, arc));
export function M(padre, g, m, x = 0, y = 0, z = 0, s, rot) {
  const o = new T.Mesh(g, typeof m === 'string' ? mat(m) : m); o.position.set(x, y, z); if (s) Array.isArray(s) ? o.scale.set(...s) : o.scale.setScalar(s); if (rot) o.rotation.set(...rot); o.castShadow = o.receiveShadow = true; padre.add(o); return o;
}
export const G = (padre, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); padre?.add(g); return g; };
export const mezcla = (a, b, k) => '#' + new T.Color(a).lerp(new T.Color(b), k).getHexString();
export function lienzo(w, h, f) { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t; }
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = x => (x = clamp(x), x*x*(3-2*x)), resorte = x => x <= 0 ? 0 : 1-Math.exp(-6*x)*Math.cos(11*x);

const florido = c => lienzo(256, 256, (g) => { g.fillStyle = c; g.fillRect(0, 0, 256, 256); let s = 5; const r = () => (s = s*16807 % 2147483647)/2147483647; for (let i = 0; i < 26; i++) { const x = r()*256, y = r()*256; g.fillStyle = ['#F2C46B', '#F08C7A', '#FBF3E2'][i % 3]; for (let k = 0; k < 5; k++) { g.beginPath(); g.arc(x+9*Math.cos(k*1.257), y+9*Math.sin(k*1.257), 7, 0, 7); g.fill(); } g.fillStyle = '#A8483F'; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); } });

export function persona(p, estampa) {
  const raiz = G(), cuerpoTodo = G(raiz), alto = p.alto ?? 1; raiz.scale.setScalar(alto < 1 ? .78 : p.alto && alto > 1 ? 1.06 : 1);
  const piel = mat(p.piel, {r: .5}), osc = mat(mezcla(p.piel, '#7a2f35', .3), {r: .5}), pelo = mat(p.pelo, {r: .38}), ropa = p.flores ? new T.MeshStandardMaterial({map: florido(p.ropa), roughness: .7}) : mat(p.ropa, {r: .72}), tinta = mat('#1d1216', {r: .15});
  const torso = G(cuerpoTodo, 0, .62, 0), largo = p.tunica || p.guardapolvo;
  // piernas
  const piernas = [-1, 1].map(s => { const g = G(cuerpoTodo, s*.2, .66, 0); M(g, cap(.15, .28), p.falda || p.tunica ? piel : mat(p.guardapolvo ? '#4a5878' : '#3f4d74', {r: .8}), 0, -.24, 0); const z = M(g, rb(.3, .2, .46, .1), p.tunica ? '#6b4128' : p.mayor ? '#4b2f2a' : '#f3f1ec', 0, -.55, .07); return g; });
  // torso
  if (p.tunica) { const g = geo('tun', () => new T.LatheGeometry([[0, 0], [.62, .0], [.64, .06], [.52, .5], [.43, .95], [.36, 1.2], [.2, 1.3], [0, 1.32]].map(a => new T.Vector2(...a)), 32)); M(torso, g, ropa, 0, -.52, 0, [1, 1, .82]); M(torso, tor(.475, .045), mezcla(p.ropa, '#3a1c18', .5), 0, .1, 0, [1, .82, 1], [Math.PI/2, 0, 0]); }
  else { M(torso, rb(.92, .84, .6, .24), ropa, 0, .36, 0); if (p.falda) M(torso, cyl(.44, .66, .5), mezcla(p.ropa, '#20303a', .2), 0, -.14, 0, [1, 1, .85]); else if (!p.guardapolvo) M(torso, rb(.84, .3, .56, .14), '#3f4d74', 0, -.03, 0); }
  if (p.guardapolvo) { M(torso, cyl(.44, .58, .62), ropa, 0, -.08, 0, [1, 1, .78]); for (let i = 0; i < 4; i++) M(torso, sph(.03), mezcla(p.ropa, '#403040', .5), .0, .56-i*.2, i < 3 ? .31 : .36); M(torso, rb(.2, .05, .02, .01), mezcla(p.ropa, '#403040', .25), -.24, .36, .305); }
  if (p.manto) { const m = mat(p.manto, {r: .85, d: 1}), g = geo('manto', () => new T.LatheGeometry([[.72, .0], [.71, .3], [.6, .75], [.5, 1.1], [.42, 1.3], [.24, 1.4]].map(a => new T.Vector2(...a)), 36, Math.PI*.17, Math.PI*1.66)); M(torso, g, m, 0, -.42, 0, [1, .95, .86]); M(torso, sph(.07), '#e2ae4a', .0, .74, .3); } // capa abierta adelante
  if (p.buzo) { M(torso, tor(.32, .13), ropa, 0, .8, -.1, [1, .85, 1], [1.25, 0, 0]); M(torso, rb(.56, .3, .08, .05), mezcla(p.ropa, '#ffffff', .1), 0, .1, .3); for (const s of [-1, 1]) M(torso, cap(.015, .16), '#e6e6ea', s*.1, .6, .33); }
  if (estampa) { const k = Math.min(.6/estampa.image.width*estampa.image.height, .6), w = k*estampa.image.width/estampa.image.height, g = new T.PlaneGeometry(w, k, 8, 1), q = g.attributes.position; for (let i = 0; i < q.count; i++) q.setZ(i, -.12*q.getX(i)**2); g.computeVertexNormals(); const m = new T.Mesh(g, new T.MeshStandardMaterial({map: estampa, transparent: true, roughness: .7, polygonOffset: true, polygonOffsetFactor: -2})); m.position.set(0, p.buzo ? .42 : .4, .318); torso.add(m); }
  if (p.alas) for (const s of [-1, 1]) { const a = G(torso, s*.2, .6, -.36); a.name = 'ala'; for (let i = 0; i < 5; i++) M(a, rb(.22, 1.1-i*.13, .06, .03), mat('#fffaf0', {r: .5, e: '#fff0c8', ei: .25}), s*(.22+i*.2), .28-i*.13, -.02*i, 1, [0, 0, -s*(.35+i*.22)]); }
  // brazos: hombro, codo y mano
  const brazos = [-1, 1].map(s => { const h = G(torso, s*.5, .64, 0), c = G(h, 0, -.34, 0); const lar = p.buzo || p.tunica || p.guardapolvo; M(h, cap(lar ? .16 : .115, .24), lar ? ropa : piel, 0, -.15, 0); if (!lar) M(h, cap(.165, .1), ropa, 0, -.08, 0); M(c, cap(lar ? .15 : .11, .2), lar ? ropa : piel, 0, -.13, 0); const m = G(c, 0, -.37, 0); M(m, sph(.155), piel); M(m, sph(.07), piel, -s*.11, .03, .07); return {h, c, m}; });
  // cabeza
  const cab = G(torso, 0, .74, 0), C = G(cab, 0, .58, 0), k = p.cabeza ? 1.12 : 1; C.scale.setScalar(k);
  M(C, rb(1.14, 1.06, 1, .4, 9), piel); M(torso, cyl(.17, .19, .2), osc, 0, .78, 0);
  for (const s of [-1, 1]) { M(C, sph(.15), piel, s*.58, -.04, 0, [.55, 1, .85]); if (!p.barba) M(C, sph(.1), mat('#f07a6a', {a: .38, r: .9}), s*.37, -.17, .455, [1.25, .75, .3]).castShadow = false; }
  const ojos = [-1, 1].map(s => { const o = G(C, s*.235, .03, .485); M(o, sph(.1), tinta, 0, 0, 0, [.82, 1.28, .5]); const b = new T.MeshBasicMaterial({color: '#fff'}); M(o, sph(.034), b, .028, .05, .045); M(o, sph(.017), b, -.03, -.045, .046); if (p.mujer) M(o, cap(.014, .07), tinta, s*.1, .1, .02, 1, [0, 0, -s*1.0]); return o; });
  const cejas = [-1, 1].map(s => M(C, cap(.032, .17), mat(p.mayor ? mezcla(p.pelo, '#555', .2) : mezcla(p.pelo, '#000', .25), {r: .5}), s*.235, .275, .5, 1, [0, 0, Math.PI/2]));
  M(C, sph(.085), osc, 0, -.09, .53, [1, .85, .8]);
  const zb = p.barba ? .585 : .5, arco = p.barba ? .55 : .9, sonrisa = M(C, tor(.12, .02, Math.PI*arco), p.barba ? '#d98a78' : tinta, 0, -.2, zb, 1, [0, 0, Math.PI*(1.5-arco/2)]), abierta = G(C, 0, -.27, zb-.02); M(abierta, sph(.13), mat('#4a1220', {r: .6}), 0, 0, 0, [1, 1, .3]); M(abierta, sph(.08), mat('#e0707a', {r: .5}), 0, -.06, .022, [1, .55, .28]); M(abierta, rb(.15, .035, .02, .01), '#fffdf6', 0, .085, .034);
  if (p.barba) { M(C, rb(1.2, .56, .98, .3), pelo, 0, -.33, .07); if (p.barba === 'larga') M(C, rb(.78, .6, .42, .2), pelo, 0, -.68, .24); for (const s of [-1, 1]) M(C, cap(.055, .16), pelo, s*.12, -.165, .55, 1, [0, 0, s*1.25]); }
  if (p.bigote) for (const s of [-1, 1]) M(C, cap(.075, .17), pelo, s*.13, -.185, .53, 1, [0, 0, s*1.2]);
  if (p.lentes) { for (const s of [-1, 1]) M(C, tor(.2, .025), '#7a3e2b', s*.235, .03, .56); M(C, cap(.02, .06), '#7a3e2b', 0, .06, .58, 1, [0, 0, Math.PI/2]); }
  if (p.mayor) for (const s of [-1, 1]) M(C, cap(.012, .1), osc, s*.42, .0, .46, 1, [0, 0, s*1.2]);
  // pelo
  const e = p.est, gorro = p.gorro, cola = [];
  if (!p.velo) {
    if (e === 'rulos') { let s = 11; const r = () => (s = s*16807 % 2147483647)/2147483647; for (let i = 0; i < 62; i++) { const a = i*2.399963, y = 1-i/61*1.15, q = Math.sqrt(Math.max(0, 1-y*y)), x = q*Math.cos(a), z = q*Math.sin(a); if (z > .45 && y < .62) continue; M(C, sph(.17), pelo, x*.55, .16+y*.42, z*.48-.03, .85+r()*.35); } }
    else { M(C, rb(1.24, .5, 1.1, .3), pelo, 0, .4, -.05); M(C, rb(1.22, e === 'largo' ? 1.5 : .95, .5, .22), pelo, 0, e === 'largo' ? -.2 : .12, -.36);
      const n = 5; for (let i = 0; i < n; i++) M(C, rb(.34, .3, .24, .11), pelo, -.46+i*.23, .42-(p.mujer ? .05*Math.abs(i-1) : .03*(i % 2)), .47-.05*Math.abs(i-2), 1, [.1, 0, (i-1.6)*.13]);
      for (const s of [-1, 1]) M(C, rb(.16, e === 'largo' ? 1.35 : p.mujer ? .5 : .36, .42, .07), pelo, s*.585, e === 'largo' ? -.24 : .16, .06); }
    if (e === 'rodete') M(C, sph(.29), pelo, 0, .82, -.12); if (e === 'cola') { M(C, tor(.1, .05), '#e2ae4a', 0, .42, -.64); const q = G(C, 0, .42, -.68); cola.push(q); M(q, cap(.15, .5), pelo, 0, -.32, -.1, 1, [.25, 0, 0]); }
  } else { const v = mat(p.velo, {r: .85}); M(C, rb(1.32, .56, 1.16, .34), v, 0, .44, -.07); M(C, rb(1.34, 1.75, .62, .28), v, 0, -.26, -.36); for (const s of [-1, 1]) M(C, rb(.24, 1.5, .72, .1), v, s*.6, -.3, -.02, 1, [0, 0, s*.05]); }
  if (gorro === 'casco') { M(C, geo('casco', () => new T.SphereGeometry(.7, 28, 14, 0, 7, 0, 1.45)), mat('#f2b544', {r: .25}), 0, .3, 0, [1, .85, .95]); M(C, cyl(.76, .78, .07), mat('#f2b544', {r: .25}), 0, .36, .05); M(C, rb(.16, .12, 1.1, .05), '#e09a2e', 0, .86, 0); }
  if (gorro === 'sombrero') { M(C, cyl(1.02, 1.04, .06), '#2b2226', 0, .5, 0); M(C, rb(.95, .5, .85, .2), '#2b2226', 0, .74, 0); M(C, cyl(.5, .5, .09), '#8e2f3c', 0, .57, 0); }
  if (gorro === 'boina') { M(C, sph(.72), '#6b5b4e', .06, .52, 0, [1, .36, .95]); M(C, sph(.05), '#5a4b40', .06, .8, 0); }
  if (gorro === 'gorra') { M(C, geo('gorra', () => new T.SphereGeometry(.67, 28, 14, 0, 7, 0, 1.5)), '#d9573f', 0, .28, -.02, [1, .9, .95]); M(C, rb(.8, .07, .55, .03), '#b8432f', 0, .38, .7, 1, [.12, 0, 0]); }
  if (gorro === 'cofia') { M(C, rb(.7, .3, .3, .08), '#ffffff', 0, .74, .25, 1, [-.2, 0, 0]); M(C, rb(.05, .16, .02, .01), '#d9573f', 0, .76, .41, 1, [-.2, 0, 0]); M(C, rb(.16, .05, .02, .01), '#d9573f', 0, .76, .412, 1, [-.2, 0, 0]); }
  if (p.aureola) M(C, tor(.5, .035), mat('#ffdf8a', {e: '#ffcf5a', ei: 2.2}), 0, .98, -.1, 1, [1.35, 0, 0]);
  return {raiz, cuerpoTodo, torso, piernas, brazos, cab, C, ojos, cejas, sonrisa, abierta, cola, p, fase: 0};
}

// Pose completa para el segundo t: no guarda estado, así cualquier cuadro se puede dibujar suelto.
export function posar(m, modo, t, o = {}) {
  const f = m.fase, [I, D] = m.brazos, S = Math.sin; t += f*.7; m.cuerpoTodo.position.set(0, 0, 0); m.cuerpoTodo.rotation.set(0, 0, 0); m.cuerpoTodo.scale.set(1, 1, 1); m.torso.rotation.set(0, 0, 0);
  const R = (b, x, y, z, codo = -.15, cz = 0) => { b.h.rotation.set(x, y, z); b.c.rotation.set(codo, 0, cz); };
  m.piernas.forEach(q => q.rotation.set(0, 0, 0)); m.piernas.forEach(q => q.visible = true);
  R(I, .05*S(t*2), 0, -.14-.03*S(t*2.1)); R(D, -.05*S(t*2), 0, .14+.03*S(t*2.1)); m.cab.rotation.set(.03*S(t*1.7), .06*S(t*.9+f), .035*S(t*1.3+f)); m.torso.scale.set(1, 1+.012*S(t*2.4), 1);
  const animo = o.animo ?? 1, b = o.boca ?? 0;
  if (modo === 'habla') { const e = .35+b; R(I, -.55-.35*S(t*3.1)*e, 0, -.2, -1.15-.35*S(t*4.3)*e); R(D, -.6-.35*S(t*2.7+2)*e, 0, .22, -1.2-.35*S(t*3.9+1)*e); m.cab.rotation.set(-.05-.12*b, .1*S(t*1.9), .07*S(t*2.7)); m.cuerpoTodo.rotation.y = .06*S(t*1.6); m.cuerpoTodo.position.y = .035*b; }
  if (modo === 'festeja') { const y = Math.abs(S(t*5.2)), a = 1-y; m.cuerpoTodo.position.y = .42*y; m.cuerpoTodo.scale.set(1+.07*a*a, 1-.09*a*a, 1+.07*a*a); R(I, 0, 0, -2.55-.3*S(t*10), -.1, .25); R(D, 0, 0, 2.55+.3*S(t*10), -.1, -.25); m.piernas[0].rotation.set(.35*y, 0, -.22*y); m.piernas[1].rotation.set(-.25*y, 0, .22*y); m.cab.rotation.set(-.14, .12*S(t*2.6), .10*S(t*5.2)); }
  if (modo === 'alegre') { R(I, -.5, 0, -1.75-.1*S(t*2.2), -.35); R(D, -.5, 0, 1.75+.1*S(t*2.2), -.35); m.cuerpoTodo.position.y = .05*Math.abs(S(t*2.2)); m.cab.rotation.set(-.12, .1*S(t*1.3), .05*S(t*1.7)); }
  if (modo === 'camina') { const w = t*7.5; m.piernas[0].rotation.x = .62*S(w); m.piernas[1].rotation.x = -.62*S(w); R(I, -.6*S(w), 0, -.16, -.35); R(D, .6*S(w), 0, .16, -.35); m.cuerpoTodo.position.y = .07*Math.abs(S(w)); m.torso.rotation.set(.04, .10*S(w), .035*S(w)); m.cab.rotation.set(0, -.08*S(w), -.04*S(w)); }
  if (modo === 'triste') { m.torso.rotation.x = .10; m.cab.rotation.set(.34+.03*S(t*1.4), .08*S(t*.8), .04); R(I, .05, 0, -.06, -.08); R(D, .05, 0, .06, -.08); }
  if (modo === 'sostiene') { R(I, -.95+.03*S(t*2), 0, .16, -.55); R(D, -.95+.03*S(t*2), 0, -.16, -.55); m.cab.rotation.x = .12+.05*S(t*1.7); }
  if (modo === 'reza') { R(I, -.95, 0, .42, -1.05); R(D, -.95, 0, -.42, -1.05); m.cab.rotation.set(.22+.03*S(t*1.2), 0, 0); }
  if (modo === 'señala') { R(D, -1.62+.08*S(t*4), -.35, .1, -.04); R(I, 0, 0, -.35, -1.2); m.cab.rotation.set(-.12, -.2, 0); m.cuerpoTodo.rotation.y = .12; }
  if (modo === 'arrodilla') { m.cuerpoTodo.position.y = -.42; m.piernas.forEach(q => q.rotation.x = 1.45); R(I, -.95, 0, .42, -1.05); R(D, -.95, 0, -.42, -1.05); m.cab.rotation.set(.2+.03*S(t*1.4), 0, 0); }
  if (modo === 'abraza') { const u = o.u ?? 1; R(I, -1.32*u, 0, .30*u-.12, -.5*u); R(D, -1.42*u, 0, -.30*u+.12, -.5*u); m.cab.rotation.set(.06, 0, (o.lado ?? 1)*.16*u+.03*S(t*2)); m.cuerpoTodo.rotation.z = .035*S(t*1.8); }
  if (modo === 'mesa') { R(I, -.9+.1*S(t*2.2), 0, -.02, -.75); R(D, -.95+.25*Math.max(0, S(t*1.6)), 0, .05, -.85-.4*Math.max(0, S(t*1.6))); m.cab.rotation.set(.05, .16*S(t*1.1+f*2), .05*S(t*1.7)); }
  if (modo === 'bendice') { R(D, -1.25, 0, .12, -.25); m.cab.rotation.x = .28; }
  if (modo === 'baila') { const w = t*5.2; m.cuerpoTodo.position.y = .13*Math.abs(S(w)); m.cuerpoTodo.rotation.z = .07*S(w); R(I, 0, 0, -1.6-.9*S(w), -.2, .5); R(D, 0, 0, 1.6-.9*S(w), -.2, -.5); m.cab.rotation.set(0, 0, .10*S(w+.6)); m.piernas[0].rotation.x = -.3*Math.max(0, S(w)); m.piernas[1].rotation.x = -.3*Math.max(0, -S(w)); }
  const c = (t+f*1.7) % 3.1, par = 1-Math.exp(-(((c-2.7)/.06)**2)); m.ojos.forEach(q => q.scale.y = Math.max(.08, par));
  m.cejas.forEach((q, i) => { const s = i ? 1 : -1; q.position.y = .275+.05*b+.02*animo; q.rotation.z = Math.PI/2+s*(animo < 0 ? -.36 : -.12); });
  m.sonrisa.visible = b < .12; m.sonrisa.rotation.z = animo < 0 ? 0.15 : Math.PI*1.05; m.sonrisa.position.y = animo < 0 ? -.33 : -.2; m.abierta.visible = b >= .12; m.abierta.scale.set(1.05-.15*b, .25+.95*b, 1);
  m.cola.forEach(q => q.rotation.set(.15*S(t*3), 0, .25*S(t*2.6))); m.torso.traverse(q => { if (q.name === 'ala') q.rotation.y = Math.sign(q.position.x)*(.25+.2*S(t*3)); });
}

export function prenda(contorno, color, estampa, buzo) { // remera o buzo suelto, inflado como si tuviera un cuerpo adentro
  const g = G(), k = 1/300, s = new T.Shape(contorno.map(([x, y]) => new T.Vector2(x*k, -y*k))), geom = new T.ExtrudeGeometry(s, {depth: .2, bevelEnabled: true, bevelThickness: .1, bevelSize: .05, bevelSegments: 5, steps: 1, curveSegments: 8}); geom.translate(0, 0, -.1);
  const m = mat(color, {r: .82}); M(g, geom, m);
  M(g, rb(1.27, 2.02, .58, .27, 12), m, 0, -.13, 0); if (buzo) { M(g, tor(.27, .13), m, 0, .86, -.04, [1.05, .9, 1.1], [1.2, 0, 0]); M(g, rb(.62, .36, .07, .04), mezcla(color, '#ffffff', .1), 0, -.66, .28); for (const x of [-.1, .1]) M(g, cap(.014, .28), '#e6e6ea', x, .56, .3); }
  else M(g, tor(.2, .03), mezcla(color, '#403030', .25), 0, .82, .06, [1.05, .55, 1], [.9, 0, 0]);
  if (estampa) { const a = buzo ? .62 : .78, w = Math.min(a*estampa.image.width/estampa.image.height, .82), h = w*estampa.image.height/estampa.image.width, pg = new T.PlaneGeometry(w, h, 10, 1), v = pg.attributes.position; for (let i = 0; i < v.count; i++) v.setZ(i, -.10*v.getX(i)**2); const e = new T.Mesh(pg, new T.MeshStandardMaterial({map: estampa, transparent: true, roughness: .75})); e.position.set(0, buzo ? .12 : .16, .305); g.add(e); }
  return g;
}
