// 3B ofis: izometrik oda, masalar, maskotlar. Geometri tür başına bir kez üretilir ve paylaşılır.
import * as THREE from './vendor/three.module.js';
import { RoundedBoxGeometry } from './vendor/RoundedBoxGeometry.js';
import { MUDUR, DANISMAN, MONITOR_SINIRI } from './yerlesim.js';

const EL = Math.asin(130 / 205);
export const ADIM = 5;                               // ızgara adımı: tam kart komşu masaya taşmasın
const DW = 5.6, DBOY = 6.8;                          // dinlenme köşesinin eni ve boyu
const KENAR = 2.1;                                   // masa alanının sol/arka duvar payı
const KUCUK = .66;                                   // yardımcı masasının ölçeği
const DUVAR = 1.45;
const MX0 = .9, MX1 = 8.1, MZ0 = -8.9, PLAT = .3;     // müdür köşesi: masa alanının başında yüksek platform
const MUDUR_YERI = { x: 4.5, z: -6.4 };
const AZ0 = -6.7;                                    // danışman odasının arka duvarı (müdür köşesinin solunda)
const DANISMAN_YERI = { x: -.98, z: -5.5 };
const C = Math.SQRT1_2, SE = Math.sin(EL), CE = Math.cos(EL);

// dünya noktası -> izometrik düzlem (u sağa, w yukarı); ekran = (u,w)*k + kaydırma
const uw = (x, y, z) => ({ u: (x - z) * C, w: y * CE - SE * (x + z) * C });

/* ---------- parça toplama ve birleştirme ---------- */
const kutu = (w, h, d) => new THREE.BoxGeometry(w, h, d);
const yuv = (w, h, d, r = .06) => new RoundedBoxGeometry(w, h, d, 2, r);
const sil = (a, b, h, n = 14) => new THREE.CylinderGeometry(a, b, h, n);
const kure = (r, a = 16, b = 11) => new THREE.SphereGeometry(r, a, b);
const kapsul = (r, h) => new THREE.CapsuleGeometry(r, h, 4, 10);

function ekle(g, geo, renk, x = 0, y = 0, z = 0, o = {}) {
  const m = new THREE.Mesh(geo);
  m.position.set(x, y, z);
  m.userData = { renk, duz: false, kontur: 'cizgi', kalin: .025, ...o };
  g.add(m);
  return m;
}
const duz = (g, geo, renk, x, y, z, o = {}) => ekle(g, geo, renk, x, y, z, { duz: true, kontur: null, ...o });
const yalin = (g, geo, renk, x, y, z) => ekle(g, geo, renk, x, y, z, { kontur: null });
const top3 = (g, geo, renk, x, y, z, kalin = .025) => ekle(g, geo, renk, x, y, z, { kontur: kalin ? 'kabuk' : null, kalin });
function cubuk(g, p, q, r, renk) {
  const a = new THREE.Vector3(...p), b = new THREE.Vector3(...q), d = b.clone().sub(a);
  const m = top3(g, kapsul(r, d.length()), renk, 0, 0, 0, .02);
  m.position.copy(a.add(b).multiplyScalar(.5));
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
}

function pisir(kaynak) {
  const t = { p: [], n: [], c: [] }, d = { p: [], c: [] }, cizgi = [], kabuk = [];
  const renk = new THREE.Color(), v = new THREE.Vector3(), s = new THREE.Vector3();
  const atilacak = [];
  kaynak.updateMatrixWorld(true);
  kaynak.traverse(m => {
    if (!m.isMesh) return;
    const o = m.userData;
    const geo = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
    geo.applyMatrix4(m.matrixWorld);
    const P = geo.attributes.position, N = geo.attributes.normal;
    const hedef = o.duz ? d : t;
    for (let i = 0; i < P.count; i++) {
      v.fromBufferAttribute(P, i);
      hedef.p.push(v.x, v.y, v.z);
      if (!o.duz) hedef.n.push(N.getX(i), N.getY(i), N.getZ(i));
      if (typeof o.renk === 'function') o.renk(v.y, renk); else renk.set(o.renk);
      hedef.c.push(renk.r, renk.g, renk.b);
    }
    geo.dispose();
    if (o.kontur === 'cizgi') {
      const e = new THREE.EdgesGeometry(m.geometry, 28).applyMatrix4(m.matrixWorld);
      for (const x of e.attributes.position.array) cizgi.push(x);
      e.dispose();
    } else if (o.kontur === 'kabuk') {
      m.geometry.computeBoundingBox(); m.geometry.boundingBox.getSize(s);
      const h = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
      h.scale(1 + 2 * o.kalin / s.x, 1 + 2 * o.kalin / s.y, 1 + 2 * o.kalin / s.z).applyMatrix4(m.matrixWorld);
      for (const x of h.attributes.position.array) kabuk.push(x);
      h.dispose();
    }
    atilacak.push(m.geometry);
  });
  atilacak.forEach(g => g.dispose());
  const yap = (p, ek = {}) => {
    if (!p.length) return null;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    for (const [ad, a] of Object.entries(ek)) g.setAttribute(ad, new THREE.Float32BufferAttribute(a, 3));
    return g;
  };
  return {
    toon: yap(t.p, { normal: t.n, color: t.c }), duz: yap(d.p, { color: d.c }),
    cizgi: yap(cizgi), kabuk: yap(kabuk),
  };
}

/* ---------- ortak malzemeler (normal ve soluk) ---------- */
const grad = new THREE.DataTexture(new Uint8Array([150, 150, 150, 255, 210, 210, 210, 255, 255, 255, 255, 255]), 3, 1);
grad.magFilter = grad.minFilter = THREE.NearestFilter; grad.needsUpdate = true;
function solukYap(m) {
  m.onBeforeCompile = s => {
    s.fragmentShader = s.fragmentShader.replace('#include <dithering_fragment>',
      '#include <dithering_fragment>\n gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(.91,.875,.81), .5);');
  };
  return m;
}
const takim = () => ({
  toon: new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: grad }),
  duz: new THREE.MeshBasicMaterial({ vertexColors: true }),
  cizgi: new THREE.LineBasicMaterial({ color: 0x4a3626, transparent: true, opacity: .55 }),
  kabuk: new THREE.MeshBasicMaterial({ color: 0x4a3626, side: THREE.BackSide }),
});
const NORMAL = takim();
const SOLUK = takim(); Object.values(SOLUK).forEach(solukYap);
const ISIK = {
  calisiyor: new THREE.MeshBasicMaterial({ color: 0xffa94a }),
  bekliyor: new THREE.MeshBasicMaterial({ color: 0xf2c230 }),
  bosta: new THREE.MeshBasicMaterial({ color: 0x9fb8ca }),
};
const ISIK_SOLUK = {
  calisiyor: solukYap(ISIK.calisiyor.clone()),
  bekliyor: solukYap(ISIK.bekliyor.clone()),
  bosta: solukYap(ISIK.bosta.clone()),
};

const onbellek = new Map();
function al(anahtar, kur) {
  let b = onbellek.get(anahtar);
  if (!b) { const g = new THREE.Group(); kur(g); onbellek.set(anahtar, b = pisir(g)); }
  return b;
}
function ornekle(b) {
  const g = new THREE.Group();
  if (b.toon) { const m = new THREE.Mesh(b.toon, NORMAL.toon); m.castShadow = m.receiveShadow = true; m.userData.rol = 'toon'; g.add(m); }
  if (b.duz) { const m = new THREE.Mesh(b.duz, NORMAL.duz); m.userData.rol = 'duz'; g.add(m); }
  if (b.cizgi) { const m = new THREE.LineSegments(b.cizgi, NORMAL.cizgi); m.userData.rol = 'cizgi'; g.add(m); }
  if (b.kabuk) { const m = new THREE.Mesh(b.kabuk, NORMAL.kabuk); m.userData.rol = 'kabuk'; g.add(m); }
  return g;
}

/* ---------- maskotlar: araç başına ayrı siluet ve renk ---------- */
export function maskotTuru(a) {
  const x = String(a.arac || '').toLowerCase();
  if (a.alt_tur === 'dot') return 'dot';
  if (x === 'fable' || x === 'otomasyon') return x;
  if (x.includes('claude')) return 'claude';
  if (x.includes('codex')) return 'codex';
  if (x.includes('agy') || x.includes('antigravity')) return 'agy';
  if (x.includes('gemini')) return 'gemini';
  if (x.includes('deepseek')) return 'deepseek';
  return 'diger';
}
const ton = a => (a.hesap === 'hesap2' ? 'koyu' : 'acik');

// masanın ön yüzü ve kartın kenar şeridi aynı renk: sahiplik gözle eşleşsin
const VURGU = { ana: 0xd97757, hesap2: 0xa9492a, codex: 0x1d1c20, agy: 0x4b3bb0, gemini: 0x8ea6f4, deepseek: 0x22357f, dot: 0x10a37f, fable: 0x6b2fa0, otomasyon: 0x5d6b78, diger: 0x8a8f96 };
const grubu = a => {
  const tur = maskotTuru(a);
  return tur !== 'claude' ? tur : a.hesap === 'hesap2' ? 'hesap2' : a.hesap === 'ana' ? 'ana' : 'diger';
};
export const vurguRengi = a => '#' + VURGU[grubu(a)].toString(16).padStart(6, '0');
/* ---------- amblemler: rozet, göğüs, isimlik ve lejant aynı çizimi kullanır ---------- */
export const ARAC_ADI = { claude: 'Claude', codex: 'Codex', agy: 'Antigravity', gemini: 'Gemini', deepseek: 'DeepSeek', dot: 'Dot', fable: 'Fable', otomasyon: 'Otomasyon', diger: 'Diğer' };

export function amblemCiz(c, tur, boy, iki = false) {
  c.save();
  c.clearRect(0, 0, boy, boy);
  c.scale(boy / 100, boy / 100);
  c.lineCap = c.lineJoin = 'round';
  const daire = (x, y, r, renk) => { c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = renk; c.fill(); };
  const gecis = (a, b) => { const g = c.createLinearGradient(18, 84, 82, 16); g.addColorStop(0, a); g.addColorStop(1, b); return g; };
  const cizgi = (renk, en) => { c.strokeStyle = renk; c.lineWidth = en; c.stroke(); };
  daire(50, 50, 50, tur === 'gemini' ? '#7f8fd0' : '#fff');
  daire(50, 50, 46, tur === 'claude' ? '#D97757' : tur === 'codex' ? '#0b0b0d' : tur === 'gemini' ? '#f7f8ff'
    : tur === 'agy' ? gecis('#2563eb', '#8b2fe0') : tur === 'deepseek' ? '#142a6b' : tur === 'dot' ? '#10a37f'
    : tur === 'fable' ? gecis('#3d1466', '#7a35b8') : tur === 'otomasyon' ? '#5d6b78' : '#8a8f96');
  if (tur === 'claude') {
    // turuncu zemin baskın kalır: krem ışınlar ince, merkezde dar, uca doğru incelir
    [[2, 33], [33, 27], [59, 34], [92, 29], [120, 33], [152, 26], [180, 32], [213, 30], [239, 34], [268, 27], [302, 33], [330, 28]]
      .forEach(([aci, uz]) => {
        const a = aci * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), px = -dy, py = dx;
        c.beginPath();
        c.moveTo(50 + px * 3.2, 50 + py * 3.2);
        c.lineTo(50 + dx * uz + px * 1.6, 50 + dy * uz + py * 1.6);
        c.arc(50 + dx * uz, 50 + dy * uz, 1.6, a + Math.PI / 2, a - Math.PI / 2, true);
        c.lineTo(50 - px * 3.2, 50 - py * 3.2);
        c.closePath(); c.fillStyle = '#FBF1E3'; c.fill();
      });
    daire(50, 50, 4.5, '#FBF1E3');
  } else if (tur === 'codex') {
    // 60 derece döndürülmüş altı ilmek: iç içe geçer, ortada altıgen boşluk kalır
    const ilmek = i => {
      c.save(); c.translate(50, 50); c.rotate(i * Math.PI / 3);
      c.beginPath(); c.roundRect(9.5, -25, 21, 38, 10.5);
      cizgi('#0b0b0d', 10); cizgi('#fff', 5.5);
      c.restore();
    };
    for (let i = 0; i < 6; i++) ilmek(i);
    c.save(); c.beginPath(); c.rect(50, 14, 36, 36); c.clip(); ilmek(0); c.restore();
  } else if (tur === 'gemini') {
    c.beginPath(); c.moveTo(50, 9);
    c.quadraticCurveTo(54, 46, 91, 50); c.quadraticCurveTo(54, 54, 50, 91);
    c.quadraticCurveTo(46, 54, 9, 50); c.quadraticCurveTo(46, 46, 50, 9);
    c.fillStyle = gecis('#1a73f5', '#a142e8'); c.fill();
  } else if (tur === 'agy') {
    // A'nın tepesi yukarı bakan ok ucu; bacakların altında kalkış izi
    c.beginPath(); c.ellipse(50, 58, 37, 12, -.32, 0, Math.PI * 2); cizgi('rgba(255,255,255,.85)', 4);
    c.beginPath(); c.moveTo(32, 74); c.lineTo(50, 30); c.lineTo(68, 74); cizgi('#fff', 10.5);
    c.beginPath(); c.moveTo(50, 7); c.lineTo(68, 36); c.lineTo(50, 29); c.lineTo(32, 36); c.closePath();
    c.fillStyle = '#fff'; c.fill();
    c.save(); c.globalAlpha = .75;
    for (const [x, y0, y1] of [[32, 82, 90], [50, 74, 93], [68, 82, 90]]) { c.beginPath(); c.moveTo(x, y0); c.lineTo(x, y1); cizgi('#fff', 3.5); }
    c.restore();
    daire(83, 42, 6, '#fff');
  } else if (tur === 'deepseek') {
    c.translate(50, 50); c.scale(.88, .88); c.translate(-51, -48);   // kuyruk da dairenin içinde
    c.beginPath(); c.moveTo(11, 53);
    c.bezierCurveTo(11, 33, 36, 27, 52, 39); c.bezierCurveTo(60, 45, 65, 55, 71, 49);
    c.quadraticCurveTo(74, 44, 73, 37);                      // kuyruk sapı ve iki kanat
    c.quadraticCurveTo(60, 34, 59, 20); c.quadraticCurveTo(72, 20, 77, 31);
    c.quadraticCurveTo(80, 18, 93, 18); c.quadraticCurveTo(93, 33, 82, 38);
    c.bezierCurveTo(86, 66, 66, 81, 45, 80); c.bezierCurveTo(24, 79, 11, 68, 11, 53);
    c.fillStyle = '#fff'; c.fill();
    daire(28, 51, 5.5, '#142a6b');
    c.beginPath(); c.moveTo(12, 61); c.quadraticCurveTo(28, 72, 46, 64); cizgi('#142a6b', 3.5);
  } else if (tur === 'dot') {
    // konuşma balonu içinde tek büyük nokta: Codex'in düğümünden uzaktan ayrılır
    c.beginPath(); c.roundRect(18, 21, 64, 49, 22); c.fillStyle = '#fff'; c.fill();
    c.beginPath(); c.moveTo(30, 62); c.lineTo(26, 84); c.lineTo(48, 68); c.closePath(); c.fill();
    daire(50, 45.5, 14, '#0c5c48');
  } else if (tur === 'fable') {
    // mor zemin, altın halka, dört köşeli yıldız ve altında açık kitap
    c.beginPath(); c.arc(50, 50, 40, 0, Math.PI * 2); cizgi('#f0c14b', 5);
    c.beginPath(); c.moveTo(50, 15);
    c.quadraticCurveTo(53, 36, 71, 39); c.quadraticCurveTo(53, 42, 50, 62);
    c.quadraticCurveTo(47, 42, 29, 39); c.quadraticCurveTo(47, 36, 50, 15);
    c.fillStyle = '#ffd76a'; c.fill();
    c.beginPath(); c.moveTo(24, 62); c.quadraticCurveTo(39, 58, 50, 69); c.quadraticCurveTo(61, 58, 76, 62); cizgi('#ffd76a', 6.5);
    c.beginPath(); c.moveTo(28, 73); c.quadraticCurveTo(40, 71, 50, 80); c.quadraticCurveTo(60, 71, 72, 73); cizgi('#ffd76a', 5);
  } else if (tur === 'otomasyon') {
    c.beginPath(); c.roundRect(24, 33, 52, 42, 11); c.fillStyle = '#fff'; c.fill();
    c.beginPath(); c.moveTo(50, 33); c.lineTo(50, 20); cizgi('#fff', 5);
    daire(50, 18, 6, '#fff'); daire(38, 50, 6.5, '#34414c'); daire(62, 50, 6.5, '#34414c');
    c.beginPath(); c.moveTo(38, 65); c.lineTo(62, 65); cizgi('#34414c', 5);
    for (const x of [19, 81]) { c.beginPath(); c.moveTo(x, 46); c.lineTo(x, 62); cizgi('#fff', 6); }
  } else {
    c.fillStyle = '#fff'; c.font = '700 52px "Segoe UI",sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    c.fillText('?', 50, 53);
  }
  if (iki) {
    // kontrast halkası: dış ak, iç koyu; hangi zeminde olursa olsun seçilir
    daire(76, 76, 24, '#fff'); daire(76, 76, 21.5, '#1d1a1c'); daire(76, 76, 18, '#fff');
    c.fillStyle = '#1d1a1c'; c.font = '800 30px "Segoe UI",sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    c.fillText('2', 76, 78);
  }
  c.restore();
}

// canvas -> doku malzemesi (normal ve soluk), anahtar başına bir kez
const dokular = new Map();
function dokuMalzemesi(anahtar, en, boy, ciz) {
  let m = dokular.get(anahtar);
  if (m) return m;
  const tuval = document.createElement('canvas');
  tuval.width = en; tuval.height = boy;
  ciz(tuval.getContext('2d'));
  const map = new THREE.CanvasTexture(tuval);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 8;
  const yap = () => new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: .4 });
  dokular.set(anahtar, m = { normal: yap(), soluk: solukYap(yap()) });
  return m;
}
const duzlem = new THREE.PlaneGeometry(1, 1);
function levha(malzeme, en, boy) {
  const m = new THREE.Mesh(duzlem, malzeme.normal);
  m.scale.set(en, boy, 1);
  m.userData = { rol: 'doku', malzeme };
  return m;
}
// müdür ekranının köşesindeki hesap 2 işareti: her zaman en üstte çizilir
const ikiLevhasi = () => {
  const m = dokuMalzemesi('iki', 192, 128, c => {
    c.fillStyle = '#fff'; c.strokeStyle = '#1d1a1c'; c.lineWidth = 10;
    c.beginPath(); c.roundRect(5, 5, 182, 118, 34); c.fill(); c.stroke();
    c.fillStyle = '#1d1a1c'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.font = '800 94px "Segoe UI",sans-serif';
    c.fillText('H2', 96, 70);
  });
  m.normal.depthTest = m.soluk.depthTest = false;
  return m;
};
const gogusAmblemi = (tur, iki) => dokuMalzemesi(`gogus|${tur}|${iki}`, 128, 128, c => amblemCiz(c, tur, 128, iki));
const isimlik = yazi => dokuMalzemesi(`isimlik|${yazi}`, 512, 144, c => {
  c.fillStyle = '#fffdf6'; c.strokeStyle = '#2d2a2e'; c.lineWidth = 9;
  c.beginPath(); c.roundRect(5, 5, 502, 134, 24); c.fill(); c.stroke();
  c.fillStyle = '#1d1a1c'; c.textAlign = 'center'; c.font = '800 100px "Segoe UI",sans-serif';
  // mürekkep kutusu ortalanır: g, p gibi alt uzantılar ve Ü noktaları kenara değmez
  const o = c.measureText(yazi);
  c.fillText(yazi, 256, 72 + (o.actualBoundingBoxAscent - o.actualBoundingBoxDescent) / 2, 468);
});
// göğüs ön yüzünün uzaklığı (gövde biçimine göre)
const GOGUS = { claude: .335, codex: .232, agy: .3, gemini: .3, deepseek: .245, dot: .335, fable: .335, otomasyon: .232, diger: .31 };

function degrade(alt, ust) {
  const a = new THREE.Color(alt), b = new THREE.Color(ust);
  return (y, c) => c.copy(a).lerp(b, THREE.MathUtils.clamp((y + .35) / (y > .4 ? 2.1 : .9), 0, 1));
}
// kafa kendi merkezinde (y=0) kurulduğu için degradenin aralığı ayrıdır
function degradeKafa(alt, ust) {
  const a = new THREE.Color(alt), b = new THREE.Color(ust);
  return (y, c) => c.copy(a).lerp(b, THREE.MathUtils.clamp((y + .3) / .65, 0, 1));
}

function renkler(tur, t) {
  const k = t === 'koyu';
  switch (tur) {
    case 'claude': return k ? { govde: 0xb5522f, kafa: 0xd27a55, el: 0xc2603c } : { govde: 0xd97757, kafa: 0xf0b595, el: 0xe39273 };
    case 'codex': return { govde: 0x2b2a2f, kafa: 0xf4f1ea, el: 0x2b2a2f };
    case 'agy': return { govde: degrade(0x2a2478, 0x5d3db8), kafa: degradeKafa(0x34309a, 0x7747c4), el: 0x453aa6 };
    case 'gemini': return { govde: degrade(0x86bdfa, 0xcaa9f2), kafa: degradeKafa(0x93c5fb, 0xd4b4f5), el: 0xa9b4f6 };
    case 'deepseek': return { govde: 0x1e2c66, kafa: 0x2b45a0, el: 0x2b45a0 };
    case 'dot': return { govde: 0x10a37f, kafa: 0xeaf7f2, el: 0x10a37f };
    case 'fable': return { govde: 0x5b2a8c, kafa: 0xd9c2f0, el: 0x7a45ad };
    case 'otomasyon': return { govde: 0x6d7c8a, kafa: 0xc4ced7, el: 0x6d7c8a };
    default: return { govde: 0x8a8f96, kafa: 0xa9aeb4, el: 0x8a8f96 };
  }
}

const KOYU = 0x2d2a2e, AK = 0xfdf8ee, GOZ = 0x1d1a1c;

function govdeKur(g, tur, r) {
  if (tur === 'claude' || tur === 'fable') {
    top3(g, kapsul(.31, .3), r.govde, 0, .72, 0);
  } else if (tur === 'dot') {
    top3(g, kure(.35, 18, 13), r.govde, 0, .72, 0);
  } else if (tur === 'otomasyon') {
    top3(g, yuv(.56, .6, .42, .04), r.govde, 0, .69, 0);
    for (const s of [-1, 1]) yalin(g, sil(.07, .07, .1, 8), 0x34414c, s * .3, .92, 0).rotation.z = Math.PI / 2;
  } else if (tur === 'codex') {
    top3(g, yuv(.56, .6, .42, .07), r.govde, 0, .69, 0);
  } else if (tur === 'agy') {
    top3(g, new THREE.ConeGeometry(.36, .62, 10), r.govde, 0, .74, 0).rotation.x = Math.PI;
    yalin(g, new THREE.TorusGeometry(.46, .045, 8, 28), 0xc9b6f2, 0, .62, 0).rotation.x = Math.PI / 2;
  } else if (tur === 'gemini') {
    top3(g, sil(.17, .38, .64, 6), r.govde, 0, .7, 0);
  } else if (tur === 'deepseek') {
    top3(g, yuv(.6, .6, .44, .22), r.govde, 0, .69, 0);
  } else {
    top3(g, sil(.24, .32, .6, 12), r.govde, 0, .7, 0);
  }
}

function kafaKur(g, tur, r, { uyku, cirak, t }) {
  const gozler = (y, z, ara, renk = GOZ) => {
    for (const s of [-1, 1]) {
      if (uyku) duz(g, kutu(.11, .028, .03), renk, s * ara, y, z);
      else duz(g, kure(.047, 10, 8), renk, s * ara, y, z);
    }
  };
  if (tur === 'dot') {
    top3(g, kure(.36, 20, 14), r.kafa, 0, 0, 0);
    top3(g, yuv(.48, .27, .12, .11), 0x0c3b30, 0, -.01, .29, 0);
    gozler(0, .37, .1, 0x9ff5d6);
    top3(g, kure(.13), 0x10a37f, 0, .48, 0);
  } else if (tur === 'fable') {
    top3(g, kure(.34), r.kafa, 0, 0, 0);
    top3(g, kure(.24), 0xfdf1de, 0, -.03, .13, 0);
    gozler(0, .37, .1);
    for (const s of [-1, 1]) yalin(g, new THREE.TorusGeometry(.082, .018, 6, 18), 0xe0b24c, s * .1, 0, .39);
    ekle(g, new THREE.ConeGeometry(.24, .38, 10), 0x4a1c78, 0, .45, -.02);
    yalin(g, new THREE.TorusGeometry(.23, .035, 6, 20), 0xf0c14b, 0, .29, -.02).rotation.x = Math.PI / 2;
    top3(g, kure(.065), 0xf0c14b, 0, .66, -.02);
  } else if (tur === 'otomasyon') {
    top3(g, yuv(.62, .48, .48, .05), r.kafa, 0, 0, 0);
    duz(g, kutu(.46, .2, .03), 0x34414c, 0, .02, .245);
    gozler(.02, .275, .12, 0x8fe0ff);
    for (const s of [-1, 1]) top3(g, sil(.08, .08, .08, 10), 0x6d7c8a, s * .35, 0, 0).rotation.z = Math.PI / 2;
    yalin(g, sil(.022, .022, .18, 6), KOYU, 0, .32, 0);
    top3(g, kure(.07), 0xf2c230, 0, .43, 0);
  } else if (tur === 'claude') {
    top3(g, kure(.34), r.kafa, 0, 0, 0);
    top3(g, kure(.24), 0xfdf1de, 0, -.03, .13, 0);
    gozler(0, .37, .1);
    if (cirak) {
      const sapka = t === 'koyu' ? 0x3f6f8f : 0x5c8a57;
      top3(g, new THREE.SphereGeometry(.355, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2.9), sapka, 0, .03, 0);
      ekle(g, yuv(.36, .05, .26, .02), sapka, 0, .21, .31);
    } else {
      yalin(g, new THREE.TorusGeometry(.37, .04, 8, 24, Math.PI), KOYU, 0, .02, 0);
      for (const s of [-1, 1]) top3(g, yuv(.1, .2, .16, .04), KOYU, s * .37, 0, 0);
      ekle(g, new THREE.ConeGeometry(.09, .22, 6), t === 'koyu' ? 0xfdf1de : 0xf6c453, 0, .47, 0);
    }
  } else if (tur === 'codex') {
    top3(g, yuv(.68, .52, .5, .08), r.kafa, 0, 0, 0);
    duz(g, kutu(.52, .36, .03), 0x17161a, 0, 0, .255);
    gozler(.02, .285, .13, 0xffffff);
    yalin(g, sil(.022, .022, .22, 6), KOYU, 0, .36, 0);
    top3(g, kure(.07), KOYU, 0, .49, 0);
  } else if (tur === 'agy') {
    top3(g, kure(.34, 20, 12), r.kafa, 0, .02, 0).scale.set(1.12, .92, 1);
    top3(g, yuv(.46, .24, .14, .1), AK, 0, 0, .27, 0);
    gozler(0, .35, .11);
    top3(g, kure(.09), 0xc9b6f2, 0, .47, 0);
  } else if (tur === 'gemini') {
    top3(g, new THREE.DodecahedronGeometry(.37, 0), r.kafa, 0, 0, 0);
    yalin(g, yuv(.44, .28, .1, .09), AK, 0, -.01, .31);
    gozler(0, .37, .1);
    for (const s of [-1, 1]) {
      const k = ekle(g, new THREE.OctahedronGeometry(.14, 0), s < 0 ? 0x5aa9e6 : 0xb98ae8, s * .27, .39, 0);
      k.scale.y = 1.5; k.rotation.z = -s * .5;
    }
  } else if (tur === 'deepseek') {
    top3(g, kure(.37), r.kafa, 0, 0, 0);
    yalin(g, new THREE.TorusGeometry(.22, .055, 8, 24), 0xcfd6e8, 0, 0, .32);
    top3(g, sil(.2, .2, .06, 20), 0xbfe8f5, 0, 0, .32, 0).rotation.x = Math.PI / 2;
    gozler(0, .37, .075);
    yalin(g, sil(.12, .15, .1, 10), 0xcfd6e8, 0, .39, 0);
    cubuk(g, [.12, .42, 0], [.36, .52, 0], .04, 0xcfd6e8);
  } else {
    top3(g, sil(.3, .3, .46, 8), r.kafa, 0, 0, 0);
    gozler(0, .31, .11);
  }
}

// poz: calisiyor | bekliyor | otur | uyku
function maskot(a, poz, cirak) {
  const tur = maskotTuru(a), t = ton(a), r = renkler(tur, t);
  const uyku = poz === 'uyku';
  const g = new THREE.Group();
  const kok = `${tur}|${t}`;

  const govde = ornekle(al(`govde|${kok}`, x => govdeKur(x, tur, r)));
  const amblem = levha(gogusAmblemi(tur, a.hesap === 'hesap2'), .4, .4);
  amblem.position.set(.04, .88, GOGUS[tur] + .02);
  amblem.rotation.y = .3;
  govde.add(amblem);
  g.add(govde);
  const kafa = ornekle(al(`kafa|${kok}|${uyku}|${cirak}`, x => kafaKur(x, tur, r, { uyku, cirak, t })));
  kafa.position.set(0, 1.31, .02);
  kafa.rotation.y = .5;
  g.add(kafa);

  // kollar omuzdan döner; geometri omuz noktasına göre kurulur
  const kol = (s, bicim) => {
    const o = ornekle(al(`kol|${kok}|${bicim}|${s}`, x => {
      if (bicim === 'yaz') {
        cubuk(x, [0, 0, 0], [-s * .1, -.05, .46], .075, r.el);
        top3(x, kure(.085), r.el, -s * .12, -.04, .51);
      } else if (bicim === 'kaldir' || bicim === 'kaldirCirak') {
        // küçük masada el uzaktan seçilsin: kol dışa ve yukarı daha uzun, el daha iri
        const c = bicim === 'kaldirCirak';
        cubuk(x, [0, 0, 0], c ? [.46, .3, .02] : [.32, .24, .02], c ? .11 : .09, r.el);
        cubuk(x, c ? [.46, .3, .02] : [.32, .24, .02], c ? [.62, 1.12, .02] : [.42, .9, .02], c ? .115 : .095, r.el);
        top3(x, kure(c ? .22 : .15), r.el, c ? .64 : .44, c ? 1.3 : 1.03, .02);
      } else {
        cubuk(x, [0, 0, 0], [s * .08, -.3, .16], .075, r.el);
        cubuk(x, [s * .08, -.3, .16], [-s * .16, -.34, .38], .075, r.el);
      }
    }));
    o.position.set(s * .32, .92, .04);
    g.add(o);
    return o;
  };
  const dinlen = uyku || poz === 'otur';
  const sol = kol(-1, dinlen ? 'kucak' : 'yaz');
  const sag = kol(1, dinlen ? 'kucak' : poz === 'bekliyor' ? (cirak ? 'kaldirCirak' : 'kaldir') : 'yaz');
  if (uyku) { kafa.position.set(.07, 1.24, .1); kafa.rotation.set(.3, .45, -.34); }
  return { g, govde, kafa, sol, sag };
}

/* ---------- istasyonlar ---------- */
function masaGeo(kucuk, grup) {
  return al(`masa|${kucuk}|${grup}`, g => {
    ekle(g, yuv(.64, .12, .54), 0x6f6a72, 0, .38, -.12);
    ekle(g, yuv(.66, .78, .12), 0x6f6a72, 0, .8, -.42);
    yalin(g, sil(.06, .06, .34, 8), 0x4a464d, 0, .17, -.12);
    ekle(g, sil(.3, .34, .06, 10), 0x4a464d, 0, .03, -.12);
    const w = kucuk ? 1.65 : 1.9;
    const ust = grup === 'ana' ? 0xfcf1d8 : grup === 'hesap2' ? 0xb8673f : 0xe8c795;
    ekle(g, yuv(w, .1, .84, .03), ust, 0, .73, .72);
    for (const s of [-1, 1]) ekle(g, kutu(.08, .68, .7), 0xb08a62, s * (w / 2 - .12), .34, .72);
    ekle(g, kutu(w - .3, .4, .04), VURGU[grup], 0, .49, 1.02);
    yalin(g, kutu(w - .04, .02, .13), VURGU[grup], 0, .785, 1.06);
    ekle(g, yuv(.16, .05, .05, .015), 0x34313a, 0, .8, 1.1);
    ekle(g, yuv(.58, .04, .22, .015), AK, 0, .8, .54);
    const e = new THREE.Group(); e.position.set(-w / 2 + .27, .78, .74); e.rotation.y = 2.25; g.add(e);
    ekle(e, yuv(.6, .4, .06, .025), 0x34313a, 0, .34, 0);
    yalin(e, kutu(.08, .16, .06), 0x34313a, 0, .08, 0);
    ekle(e, kutu(.26, .03, .18), 0x34313a, 0, .015, 0);
  });
}
const ekranGeo = {};
function ekranKur(kucuk) {
  // monitörün iki yüzü ve masanın ön durum lambası: tek ışık geometrisi
  if (!ekranGeo[kucuk]) {
    const w = kucuk ? 1.65 : 1.9;
    const g = new THREE.Group();
    const e = new THREE.Group(); e.position.set(-w / 2 + .27, .78, .74); e.rotation.y = 2.25; g.add(e);
    yalin(e, kutu(.52, .32, .01), 0, 0, .34, .036);
    yalin(e, kutu(.52, .32, .01), 0, 0, .34, -.036);
    yalin(g, yuv(.46, .045, .05, .02), 0, 0, .815, 1.11);
    ekranGeo[kucuk] = pisir(g).toon;
  }
  return ekranGeo[kucuk];
}

// monitörün masa koordinatındaki köşeleri (etiketler üstüne binmesin)
function monitorKutusu(kucuk) {
  const w = kucuk ? 1.65 : 1.9, o = kucuk ? KUCUK : 1;
  const e = new THREE.Object3D(); e.position.set(-w / 2 + .27, .78, .74); e.rotation.y = 2.25; e.updateMatrix();
  const n = [];
  for (const x of [-.3, .3]) for (const y of [0, .54]) for (const z of [-.03, .03]) {
    const v = new THREE.Vector3(x, y, z).applyMatrix4(e.matrix).multiplyScalar(o);
    n.push(uw(v.x, v.y, v.z));
  }
  return {
    u0: Math.min(...n.map(p => p.u)), u1: Math.max(...n.map(p => p.u)),
    w0: Math.min(...n.map(p => p.w)), w1: Math.max(...n.map(p => p.w)),
  };
}

const vurusGeo = new THREE.BoxGeometry(1.9, 1.7, 1.7);
const vurusMat = new THREE.MeshBasicMaterial({ visible: false });

/* ---------- müdür masası: geniş makam masası, yüksek koltuk, oturum başına bir ekran ---------- */
// sıra: önce iki yanın iç ekranları, sonra dışlar, en son üst sıra
const MONITORLER = [[-1, 0], [1.06, 0], [-1.67, 0], [1.72, 0], [-1.34, .55], [1.39, .55]];
// her ekranın H2 köşesi: ekran ortasından [kamerada sağa, yukarı]
const IKI_KOSE = [[-.28, -.22], [-.16, -.22], [-.28, -.22], [.28, -.22], [-.28, .22], [.28, .22]];
function mudurKur(o) {
  const grup = new THREE.Group(), ic = new THREE.Group(), masa = new THREE.Group(), isaretler = [], yuzler = [], sira = [];
  grup.add(ic);
  ic.scale.setScalar(1.12);
  ic.add(ornekle(al('mudur-koltuk', g => {
    ekle(g, yuv(.86, .14, .64), 0x5a2e24, 0, .38, -.12);
    ekle(g, yuv(.92, 1.4, .18, .09), 0x5a2e24, 0, 1.08, -.5);
    yalin(g, yuv(.6, .2, .06, .03), 0x7a4334, 0, 1.6, -.4);
    for (const x of [-.52, .52]) ekle(g, yuv(.14, .1, .56, .04), 0x41211a, x, .68, -.1);
    yalin(g, sil(.08, .08, .34, 8), 0x2d2a2e, 0, .17, -.12);
    ekle(g, sil(.4, .46, .07, 10), 0x2d2a2e, 0, .035, -.12);
  })));
  masa.add(ornekle(al('mudur-masa', g => {
    ekle(g, yuv(3.9, .13, 1.02, .04), 0x6e3f27, 0, .725, .76);
    for (const s of [-1, 1]) ekle(g, yuv(.5, .66, .86, .04), 0x57301d, s * 1.62, .33, .76);
    ekle(g, kutu(2.76, .56, .06), 0x57301d, 0, .38, 1.17);
    yalin(g, kutu(3.9, .035, .05), 0xe0b24c, 0, .74, 1.285);
    ekle(g, yuv(.66, .04, .24, .015), AK, 0, .81, .56);
  })));
  const ad = levha(isimlik('MÜDÜR'), 1.9, .53);
  ad.position.set(0, .4, 1.215);
  masa.add(ad);
  o.ekranlar.forEach((durum, i) => {
    const [x, y] = MONITORLER[i], m = new THREE.Group();
    m.position.set(x, .79 + y, y ? .58 : .72);
    m.rotation.y = x < 0 ? .32 : -.32;
    m.add(ornekle(al('mudur-monitor', g => {
      ekle(g, yuv(.64, .47, .06, .025), 0x34313a, 0, .285, 0);
      yalin(g, kutu(.07, .1, .05), 0x34313a, 0, .03, 0);
    })));
    const ekran = new THREE.Mesh(al('mudur-ekran', g => {
      yalin(g, kutu(.54, .37, .01), 0, 0, .285, .036);
      yalin(g, kutu(.54, .37, .01), 0, 0, .285, -.036);
    }).toon, ISIK[durum] || ISIK.bosta);
    ekran.userData = { rol: 'isik', durum };
    m.add(ekran);
    yuzler.push(ekran);
    if (o.ikiler[i]) {
      // işaret kendi ekranının dış köşesine biner; derinlik testi kapalı olduğundan komşu monitör ve masa onu kesemez
      const iki = levha(ikiLevhasi(), .5, .33);
      const [sag, yukari] = IKI_KOSE[i], ry = m.rotation.y, a = sag * Math.SQRT1_2;   // sag: ekranda yatay = dünyada (+a, -a)
      iki.position.set(a * (Math.cos(ry) + Math.sin(ry)), .285 + yukari, a * (Math.sin(ry) - Math.cos(ry)));
      iki.renderOrder = 10;
      iki.rotation.y = Math.PI / 4 - m.rotation.y;   // yan duran ekranda da kameraya dönük
      isaretler.push(iki);
      sira.push(i);
      iki.userData.cerceve = m;
      m.add(iki);
    }
    masa.add(m);
  });
  ic.add(masa);
  let m = null;
  if (o.durum) {
    m = maskot({ arac: 'claude', hesap: 'ana' }, o.durum === 'bosta' ? 'otur' : o.durum, false);
    ic.add(m.g);
  }
  const vurus = new THREE.Mesh(vurusGeo, vurusMat);
  vurus.scale.set(2.2, 1.25, 1.1);
  vurus.position.set(0, 1, .35);
  vurus.userData.anahtar = o.anahtar;
  grup.add(vurus);
  return { grup, ic, m, vurus, ekran: null, masa, isaretler, yuzler, sira, govdeler: yuzler.map(e => e.parent), isimlik: ad };
}

/* ---------- danışman masası: yüksek mor koltuk, altın şeritli küçük masa, tek ekran ---------- */
function danismanKur(o) {
  const grup = new THREE.Group(), ic = new THREE.Group();
  grup.add(ic);
  ic.add(ornekle(al('danisman-koltuk', g => {
    ekle(g, yuv(.74, .13, .58), 0x4a1c78, 0, .38, -.12);
    ekle(g, yuv(.78, 1.35, .15, .07), 0x4a1c78, 0, 1.06, -.46);
    yalin(g, yuv(.8, .07, .17, .03), 0xf0c14b, 0, 1.74, -.46);
    for (const x of [-.45, .45]) ekle(g, yuv(.12, .09, .5, .04), 0xc99a35, x, .66, -.1);
    yalin(g, sil(.07, .07, .34, 8), 0x2d2a2e, 0, .17, -.12);
    ekle(g, sil(.34, .4, .07, 10), 0x2d2a2e, 0, .035, -.12);
  })));
  const masa = new THREE.Group();
  masa.add(ornekle(al('danisman-masa', g => {
    ekle(g, yuv(2.1, .1, .86, .03), 0xefe3fb, 0, .73, .72);
    for (const s of [-1, 1]) ekle(g, kutu(.09, .68, .72), 0x4a1c78, s * .92, .34, .72);
    ekle(g, kutu(1.76, .46, .05), 0x5b2a8c, 0, .46, 1.04);
    yalin(g, kutu(2.1, .035, .05), 0xf0c14b, 0, .75, 1.14);
    ekle(g, yuv(.5, .04, .22, .015), AK, 0, .8, .54);
    ekle(g, yuv(.3, .09, .24, .02), 0xc99a35, .72, .82, .74);
    ekle(g, yuv(.28, .08, .22, .02), 0x5b2a8c, .72, .9, .74);
  })));
  const e = new THREE.Group(); e.position.set(-.72, .78, .74); e.rotation.y = 2.25;
  e.add(ornekle(al('danisman-monitor', g => {
    ekle(g, yuv(.6, .4, .06, .025), 0x34313a, 0, .34, 0);
    yalin(g, kutu(.08, .16, .06), 0x34313a, 0, .08, 0);
  })));
  const yanik = o.durum === 'calisiyor' || o.durum === 'bekliyor';
  const ekran = new THREE.Mesh(al('danisman-ekran', g => {
    yalin(g, kutu(.52, .32, .01), 0, 0, .34, .036);
    yalin(g, kutu(.52, .32, .01), 0, 0, .34, -.036);
  }).toon, ISIK[yanik ? o.durum : 'bosta']);
  ekran.userData.rol = 'isik';
  e.add(ekran);
  masa.add(e);
  const ad = levha(isimlik('DANIŞMAN'), 1.4, .39);
  ad.position.set(0, .47, 1.072);
  masa.add(ad);
  ic.add(masa);
  let m = null;
  if (o.durum !== 'bos') {
    m = maskot({ arac: 'fable', hesap: 'ana' }, o.durum === 'bitti' ? 'otur' : o.durum, false);
    ic.add(m.g);
  }
  if (yanik) ic.add(ornekle(al('danisman-hale', g => {
    duz(g, new THREE.RingGeometry(1.2, 1.36, 40).rotateX(-Math.PI / 2), 0xf0c14b, 0, .02, .3);
  })));
  const vurus = new THREE.Mesh(vurusGeo, vurusMat);
  vurus.scale.set(1.2, 1.15, 1.1);
  vurus.position.set(0, .95, .35);
  vurus.userData.anahtar = o.anahtar;
  grup.add(vurus);
  return { grup, ic, m, vurus, ekran: null, masa };
}

/* ---------- bekleme odası koltukları: en yakın saatli iş en önde ---------- */
function istasyonKur(o) {
  if (o.tip === 'mudur') return mudurKur(o);
  if (o.tip === 'danisman') return danismanKur(o);
  const grup = new THREE.Group(), ic = new THREE.Group();
  grup.add(ic);
  let m, ekran = null;
  const kup = ton(o.ajan) === 'koyu' ? 0xb5522f : 0xd97757;
  if (o.tip === 'masa') {
    const k = o.kucuk;
    ic.scale.setScalar(k ? KUCUK : 1);
    ic.add(ornekle(masaGeo(k, grubu(o.ajan))));
    m = maskot(o.ajan, o.ajan.durum === 'bekliyor' ? 'bekliyor' : 'calisiyor', k);
    ic.add(m.g);
    ekran = new THREE.Mesh(ekranKur(k), ISIK[o.ajan.durum] || ISIK.calisiyor);
    ekran.userData.rol = 'isik';
    ic.add(ekran);
    const tur = maskotTuru(o.ajan);
    const ad = levha(isimlik(ARAC_ADI[tur]), 1.5, .43);
    ad.position.set(0, .49, 1.047);
    ic.add(ad);
    const bardak = tur === 'claude' ? kup : tur === 'codex' ? 0x2b2a2f : tur === 'deepseek' ? 0x2b45a0 : 0x7a74da;
    const b = ornekle(al(`bardak|${bardak}`, x => ekle(x, sil(.075, .06, .15, 10), bardak, 0, 0, 0)));
    b.position.set((k ? 1.65 : 1.9) / 2 - .24, .855, .62);
    ic.add(b);
  } else if (o.tip === 'bekleme') {
    m = maskot(o.ajan, 'otur', false);
    ic.add(m.g);
    ic.position.y = .04;
  } else {
    m = maskot(o.ajan, 'uyku', false);
    ic.add(m.g);
    ic.position.y = .06;
  }
  const vurus = new THREE.Mesh(vurusGeo, vurusMat);
  if (o.tip === 'masa') vurus.position.set(0, .85, .35);
  else { vurus.scale.set(.6, 1, .65); vurus.position.set(0, .95, .1); }
  vurus.userData.anahtar = o.anahtar;
  grup.add(vurus);
  return { grup, ic, m, vurus, ekran };
}

// maskotun ekran dikdörtgeni (izometrik düzlemde): bütün köşe noktalarından
// nesnenin yerel köşeleri izometrik düzlemde, ve onları saran kutu
function koseler(o, xler, yler, zler) {
  o.updateWorldMatrix(true, false);
  return xler.flatMap(x => yler.flatMap(y => zler.map(z => {
    const v = new THREE.Vector3(x, y, z).applyMatrix4(o.matrixWorld);
    return uw(v.x, v.y, v.z);
  })));
}
const kutuSar = n => ({
  u0: Math.min(...n.map(p => p.u)), u1: Math.max(...n.map(p => p.u)),
  w0: Math.min(...n.map(p => p.w)), w1: Math.max(...n.map(p => p.w)),
});

function maskotKutusu(m) {
  let u0 = 1e9, u1 = -1e9, w0 = 1e9, w1 = -1e9;
  const v = new THREE.Vector3();
  m.updateWorldMatrix(true, true);
  m.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
      const q = uw(v.x, v.y, v.z);
      if (q.u < u0) u0 = q.u; if (q.u > u1) u1 = q.u;
      if (q.w < w0) w0 = q.w; if (q.w > w1) w1 = q.w;
    }
  });
  return { u0, u1, w0, w1 };
}

/* ---------- dinlenme köşesi yerleri ---------- */
const XD = -KENAR, Z0 = -KENAR;                       // masa alanının duvarları
const X0 = XD - 1.4 - DW, DZ = Z0 + 2.4;              // dinlenme köşesi: soldaki boş köşeye çıkma
function koltukYeri(i) {
  // 0-2: arka duvardaki kanepe, 3-5: sol duvardaki kanepe
  if (i < 3) return { x: X0 + 2.2 + i * 1.35, z: DZ + .72, ry: 0 };
  return { x: X0 + .72, z: DZ + 2.15 + (i - 3) * 1.4, ry: Math.PI / 2 };
}
const MUDUR_KOSE = [[MX0, DUVAR, MZ0 - .22], [MX1, DUVAR, MZ0 - .22], [MX1, 0, Z0], [XD, DUVAR, AZ0 - .22]];
// bekleme odası: dinlenme köşesinin arkasındaki boş köşe (ekran genişliğini artırmaz)
const BZ0 = DZ - 4.9;
const BEKLEME_KOSE = [[X0 - .22, DUVAR, BZ0 - .22], [XD, DUVAR, BZ0 - .22], [X0 - .22, 0, DZ]];
// koltuk sırası önden arkaya: [sütun, sıra]
const KOLTUK_SIRASI = [[2, 0], [2, 1], [1, 0], [1, 1], [0, 0], [0, 1]];
export const beklemeYeri = i => {
  const [s, r] = KOLTUK_SIRASI[i];
  return { x: X0 + 1.05 + s * 2.45, z: DZ - 1.15 - r * 2.5 };
};
export const masaYeri = (sutun, satir) => ({ x: sutun * ADIM, z: satir * ADIM });

const AILE = [[0xefbfa0, 0x9c3d20], [0xbcd3e8, 0x2f5f8f], [0xcfe0b4, 0x55752e], [0xdcc8ec, 0x6b4590]];

export function sahneKur(kap) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  kap.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, .1, 600);
  const yon = new THREE.Vector3(CE * C, SE, CE * C);
  cam.position.copy(yon).multiplyScalar(220);
  cam.lookAt(0, 0, 0);

  scene.add(new THREE.HemisphereLight(0xfff6e8, 0xb39a7c, 1.55));
  const gunes = new THREE.DirectionalLight(0xfff0d8, 1.5);
  gunes.castShadow = true;
  gunes.shadow.mapSize.set(2048, 2048);
  gunes.shadow.radius = 4;
  scene.add(gunes, gunes.target);

  const oda = new THREE.Group(), baglar = new THREE.Group(), istasyonlar = new Map();
  scene.add(oda, baglar);

  const disk = new THREE.Mesh(new THREE.CircleGeometry(1.5, 48),
    new THREE.MeshBasicMaterial({ color: 0xfff0a8, transparent: true, opacity: .6, depthWrite: false }));
  const halka = new THREE.Mesh(new THREE.RingGeometry(1.5, 1.66, 64), new THREE.MeshBasicMaterial({ color: 0xf07a10 }));
  for (const m of [disk, halka]) { m.rotation.x = -Math.PI / 2; m.visible = false; scene.add(m); }

  let boyut = '', W = 1, H = 1, golgeKirli = true, secili = null;
  let odaKose = [];                                  // sığdırmanın içine alacağı oda köşeleri

  const bosalt = grup => {
    grup.traverse(o => { if (o.geometry) o.geometry.dispose(); });
    grup.clear();
  };

  function odaKur(sutun, satir) {
    const imza = `${sutun}x${satir}`;
    if (imza === boyut) return;
    boyut = imza;
    bosalt(oda);
    const x1 = Math.max((sutun - 1) * ADIM + KENAR, MX1 + 1.4), z1 = Math.max((satir - 1) * ADIM + 2.4, DZ + DBOY);
    const en = x1 - X0, boy = z1 - Z0, mx = (X0 + x1) / 2, mz = (Z0 + z1) / 2;
    odaKose = [
      [X0 - .22, DUVAR, DZ - .22], [X0 - .22, -.35, DZ + DBOY], [XD - .22, DUVAR, Z0 - .22],
      [x1, DUVAR, Z0 - .22], [x1, -.35, z1], [XD - .22, -.35, z1], ...MUDUR_KOSE, ...BEKLEME_KOSE,
    ];
    const g = new THREE.Group();
    const zemin = (a, b, c, d) => {
      ekle(g, kutu(b - a, .35, d - c), 0xd9b98c, (a + b) / 2, -.18, (c + d) / 2);
      for (let x = a + .75; x < b; x += .75) duz(g, kutu(.018, .004, d - c - .04), 0xc7a575, x, .001, (c + d) / 2);
    };
    zemin(XD, x1, Z0, z1);
    zemin(X0, XD, DZ, DZ + DBOY);
    const arkaDuvar = (a, b, z) => ekle(g, kutu(b - a + .22, DUVAR, .22), 0xf1e4cf, (a + b) / 2 - .11, DUVAR / 2, z - .11);
    const solDuvar = (x, c, d) => d - c > .2 && ekle(g, kutu(.22, DUVAR, d - c), 0xe6d4ba, x - .11, DUVAR / 2, (c + d) / 2);
    if (x1 > MX1 + .3) arkaDuvar(MX1 + .22, x1, Z0);
    // müdür köşesi: yüksek platform, arka duvarda pencere, yanlarda cam bölme
    zemin(MX0, MX1, MZ0, Z0);
    ekle(g, yuv(MX1 - MX0 - .2, PLAT, Z0 - MZ0 - .3, .05), 0x8c5a3c, (MX0 + MX1) / 2, PLAT / 2, (MZ0 + Z0) / 2 - .05);
    yalin(g, yuv(MX1 - MX0 - .8, .02, Z0 - MZ0 - .9, .01), 0x9c3d34, (MX0 + MX1) / 2, PLAT + .005, (MZ0 + Z0) / 2 - .05);
    yalin(g, kutu(2.4, .15, .4), 0xb08a62, MUDUR_YERI.x, .075, Z0 - .05);
    arkaDuvar(MX0, MX1, MZ0);
    for (const x of [MX0 + 1.5, MX1 - 1.5]) {
      ekle(g, kutu(1.9, .85, .04), AK, x, .95, MZ0 + .02);
      duz(g, kutu(1.7, .67, .05), 0xbfe0ee, x, .95, MZ0 + .03);
    }
    for (const x of [MX0, MX1]) {
      ekle(g, kutu(.14, .42, Z0 - MZ0), 0x8c5a3c, x, .21, (MZ0 + Z0) / 2);
      for (let z = MZ0 + .1; z <= Z0; z += (Z0 - MZ0 - .2) / 3) ekle(g, kutu(.09, 1.05, .09), 0x6e3f27, x, .9, z);
      ekle(g, kutu(.1, .09, Z0 - MZ0), 0x6e3f27, x, 1.45, (MZ0 + Z0) / 2);
      for (const y of [.75, 1.1]) duz(g, kutu(.02, .035, Z0 - MZ0 - .4), 0xbfe0ee, x, y, (MZ0 + Z0) / 2);
    }
    // danışman odası: mor halı, altın çerçeveli arka duvar, solunda cam bölme; önü açık
    zemin(XD, MX0, AZ0, Z0);
    yalin(g, yuv(MX0 - XD - .3, .02, Z0 - AZ0 - .4, .01), 0x6b3fa0, (XD + MX0) / 2, .006, (AZ0 + Z0) / 2);
    arkaDuvar(XD, MX0 - .11, AZ0);
    ekle(g, kutu(1.5, .8, .04), 0xf0c14b, (XD + MX0) / 2, .95, AZ0 + .02);
    duz(g, kutu(1.36, .66, .05), 0x3d1466, (XD + MX0) / 2, .95, AZ0 + .03);
    ekle(g, kutu(.12, .36, Z0 - AZ0), 0x4a1c78, XD + .06, .18, (AZ0 + Z0) / 2);
    for (let z = AZ0 + .1; z <= Z0; z += (Z0 - AZ0 - .2) / 2) ekle(g, kutu(.08, 1.05, .08), 0xc99a35, XD + .06, .82, z);
    ekle(g, kutu(.09, .08, Z0 - AZ0), 0xc99a35, XD + .06, 1.36, (AZ0 + Z0) / 2);
    // bekleme odası: dinlenme köşesiyle arasında alçak bölme, altı koltuk
    zemin(X0, XD, BZ0, DZ);
    yalin(g, yuv(XD - X0 - .4, .02, DZ - BZ0 - .5, .01), 0x8fa9c4, (X0 + XD) / 2, .006, (BZ0 + DZ) / 2 - .05);
    arkaDuvar(X0, XD, BZ0);
    solDuvar(X0, BZ0, DZ);
    for (let i = 0; i < KOLTUK_SIRASI.length; i++) {
      const p = beklemeYeri(i);
      ekle(g, yuv(.74, .12, .6), 0x46678a, p.x, .38, p.z - .12);
      ekle(g, yuv(.74, .7, .12), 0x46678a, p.x, .76, p.z - .42);
      for (const s of [-1, 1]) yalin(g, kutu(.08, .34, .46), 0x34414c, p.x + s * .3, .17, p.z - .14);
    }
    ekle(g, kutu(XD - X0, .34, .16), 0xe6d4ba, (X0 + XD) / 2, .17, DZ - .08);
    solDuvar(X0, DZ, DZ + DBOY);
    solDuvar(XD, DZ + DBOY, z1);
    for (let x = XD + 3.3; x < x1 - 1; x += 4.6) {
      if (x > MX0 - 1 && x < MX1 + 1.2) continue;
      ekle(g, kutu(1.9, .85, .04), AK, x, .85, Z0 + .02);
      duz(g, kutu(1.7, .67, .05), 0xbfe0ee, x, .85, Z0 + .03);
      yalin(g, kutu(.06, .67, .06), AK, x, .85, Z0 + .04);
    }
    for (let z = DZ + DBOY + 2; z < z1 - 1; z += 4.6) {
      ekle(g, kutu(.04, .85, 1.9), AK, XD + .02, .85, z);
      duz(g, kutu(.05, .67, 1.7), 0xbfe0ee, XD + .03, .85, z);
      yalin(g, kutu(.06, .67, .06), AK, XD + .04, .85, z);
    }
    // dinlenme köşesi: halı, iki kanepe, sehpa, kahve makinesi, bitki
    ekle(g, yuv(DW - .5, .05, 6.6, .02), 0x9db5a0, X0 + DW / 2 - .05, 0, DZ + 3.35);
    yalin(g, yuv(DW - .78, .052, 6.32, .02), 0xc3d3bd, X0 + DW / 2 - .05, .004, DZ + 3.35);
    const kanepe = (x, z, ry, boyu) => {
      const k = new THREE.Group(); k.position.set(x, 0, z); k.rotation.y = ry; g.add(k);
      ekle(k, yuv(boyu, .32, .86, .09), 0x7f9a8a, 0, .22, 0);
      ekle(k, yuv(boyu, .74, .24, .09), 0x6d8879, 0, .6, -.44);
      for (const s of [-1, 1]) ekle(k, yuv(.24, .5, .92, .09), 0x6d8879, s * (boyu / 2 + .06), .38, -.02);
    };
    kanepe(X0 + 3.55, DZ + .72, 0, 3.8);
    kanepe(X0 + .72, DZ + 3.55, Math.PI / 2, 3.9);
    ekle(g, sil(.62, .62, .09, 20), 0xf0d3a4, X0 + 2.85, .42, DZ + 2.85);
    yalin(g, sil(.09, .13, .4, 8), 0xb08a62, X0 + 2.85, .2, DZ + 2.85);
    ekle(g, sil(.09, .07, .17), AK, X0 + 2.65, .55, DZ + 2.7);
    const kahve = new THREE.Group(); kahve.position.set(X0 + .7, 0, DZ + .7); g.add(kahve);
    ekle(kahve, yuv(.9, .8, .9), 0x9c744f, 0, .4, 0);
    ekle(kahve, yuv(.52, .7, .46), 0x6b4a32, 0, 1.15, 0);
    duz(kahve, kutu(.34, .15, .05), 0xf4a640, 0, 1.31, .24);
    duz(kahve, kutu(.26, .26, .05), 0x1f1c1a, 0, .98, .24);
    ekle(kahve, sil(.09, .07, .17), AK, 0, .9, .3);
    const bitki = (x, z, s) => {
      const b = new THREE.Group(); b.position.set(x, 0, z); b.scale.setScalar(s); g.add(b);
      ekle(b, sil(.3, .22, .5, 8), 0xc9704a, 0, .25, 0);
      for (const [px, py, pz, r] of [[0, .9, 0, .36], [.22, .72, .1, .24], [-.2, .74, -.08, .26], [.02, 1.22, .02, .22]])
        ekle(b, new THREE.IcosahedronGeometry(r, 0), 0x5f9a5a, px, py, pz);
    };
    bitki(X0 + .65, DZ + 6.2, 1.05);
    bitki(Math.max(x1, MX1 + 1.2) - .55, Z0 + .6, .95);
    bitki(MX0 + .65, MZ0 + .7, .9);
    oda.add(ornekle(pisir(g)));

    const yari = Math.hypot(en, boy) / 2 + 1;
    Object.assign(gunes.shadow.camera, { left: -yari, right: yari, top: yari, bottom: -yari, near: 1, far: 3 * yari + 30 });
    gunes.shadow.camera.updateProjectionMatrix();
    gunes.target.position.set(mx, 0, mz);
    gunes.position.set(mx + 3, 0, mz + 8).setY(Math.max(14, yari));
    golgeKirli = true;
  }

  function malzemele(s, soluk) {
    const set = soluk ? SOLUK : NORMAL, isik = soluk ? ISIK_SOLUK : ISIK;
    s.ic.traverse(o => {
      const rol = o.userData.rol;
      if (!rol) return;
      o.material = rol === 'isik' ? isik[o.userData.durum || s.durum] || isik.calisiyor
        : rol === 'doku' ? o.userData.malzeme[soluk ? 'soluk' : 'normal'] : set[rol];
    });
  }

  function secimUygula() {
    const s = secili && istasyonlar.get(secili);
    for (const [k, x] of istasyonlar) malzemele(x, !!s && k !== secili && x.ust !== secili);
    for (const m of [disk, halka]) m.visible = !!s;
    if (s) {
      const olcek = s.tip === 'mudur' ? 1.55 : s.tip === 'danisman' ? .9 : s.tip !== 'masa' ? .55 : s.kucuk ? KUCUK : 1;
      const p = s.grup.position;
      const ek = s.tip === 'koltuk' || s.tip === 'bekleme' ? 0 : .2;
      disk.position.set(p.x, p.y + .045, p.z + ek); halka.position.set(p.x, p.y + .055, p.z + ek);
      disk.scale.setScalar(olcek); halka.scale.setScalar(olcek);
    }
  }

  /** yerleşim sonucunu sahneye uygular; yalnız değişen istasyonlar yeniden kurulur */
  function guncelle(y, ilk) {
    odaKur(y.boyut.sutun, y.boyut.satir);
    const istenen = new Map();
    istenen.set(MUDUR, {
      anahtar: MUDUR, tip: 'mudur', durum: y.mudur.durum, yer: { ...MUDUR_YERI, y: PLAT },
      ajan: { arac: 'claude', hesap: 'ana', durum: y.mudur.durum || 'bosta' },
      ekranlar: y.mudur.oturumlar.slice(0, MONITOR_SINIRI).map(x => x.ajan.durum),
      ikiler: y.mudur.oturumlar.slice(0, MONITOR_SINIRI).map(x => x.ajan.hesap === 'hesap2'),
    });
    for (const m of y.masalar) istenen.set(m.anahtar, { ...m, tip: 'masa', kucuk: false, yer: masaYeri(m.sutun, m.satir) });
    for (const m of y.yardimcilar) istenen.set(m.anahtar, { ...m, tip: 'masa', kucuk: true, yer: masaYeri(m.sutun, m.satir) });
    for (const d of y.dinlenme) istenen.set(d.anahtar, { ...d, tip: 'koltuk', yer: koltukYeri(d.koltuk) });
    const dn = y.danisman?.durum ?? 'bos';
    istenen.set(DANISMAN, { anahtar: DANISMAN, tip: 'danisman', durum: dn, yer: DANISMAN_YERI,
      ajan: { arac: 'fable', hesap: 'ana', durum: dn === 'bitti' || dn === 'bos' ? 'bosta' : dn } });
    (y.bekleme ?? []).forEach((b, i) => istenen.set(b.anahtar, { anahtar: b.anahtar, tip: 'bekleme', yuva: i,
      ajan: { arac: b.arac, hesap: b.hesap, durum: 'bosta' }, yer: beklemeYeri(i) }));

    for (const [k, s] of istasyonlar) {
      const o = istenen.get(k);
      if (!o || o.tip !== s.tip || o.yer.x !== s.yer.x || o.yer.z !== s.yer.z) {
        istasyonlar.delete(k);
        scene.remove(s.vurus);
        s.grup.remove(s.vurus);
        // saati gelen iş koltuktan kalkıp masalara yürür (yalnız görsel)
        if (!o && s.tip === 'bekleme' && y.gelen?.has(k) && !ilk) yuruyen.push({ ...s, yol: 0 });
        else cikan.push(s);
      }
    }
    for (const [k, o] of istenen) {
      const imza = [o.tip, o.kucuk, maskotTuru(o.ajan), ton(o.ajan), o.ajan.durum, o.durum, o.ekranlar, o.ikiler].join('|');
      let s = istasyonlar.get(k);
      if (s && s.imza === imza) { s.ust = o.ustAnahtar ?? null; continue; }
      const yeni = istasyonKur(o);
      Object.assign(yeni, { imza, tip: o.tip, yer: o.yer, ust: o.ustAnahtar ?? null, kucuk: o.kucuk, durum: o.ajan.durum, faz: (o.yuva ?? o.koltuk ?? 0) * 1.7 });
      yeni.grup.position.set(o.yer.x, o.yer.y || 0, o.yer.z);
      yeni.grup.rotation.y = o.yer.ry || 0;
      if (o.tip === 'koltuk' && o.yer.ry) yeni.m.kafa.rotation.y = -.45;
      if (yeni.m) {                            // ölçek canlandırmasından önce
        yeni.kutu = maskotKutusu(yeni.m.g);
        yeni.bas = maskotKutusu(yeni.m.kafa);
      }
      if (o.tip === 'mudur') {
        yeni.monitor = maskotKutusu(yeni.masa);
        yeni.ikiKutulari = yeni.isaretler.map(maskotKutusu);
        yeni.yuzKutulari = yeni.yuzler.map(maskotKutusu);
        // işaretin görünen dikdörtgeni (kameraya dönük düzlem) ve monitör gövdelerinin köşeleri
        yeni.ikiYuzleri = yeni.isaretler.map(i => kutuSar(koseler(i, [-.5, .5], [-.5, .5], [0])));
        yeni.govdeKoseleri = yeni.govdeler.map(g => koseler(g, [-.32, .32], [.05, .52], [-.03, .03]));
        yeni.isimlikKutusu = maskotKutusu(yeni.isimlik);
      }
      if (o.tip === 'danisman') yeni.monitor = maskotKutusu(yeni.masa);
      if (o.tip === 'masa') {
        const q = uw(o.yer.x, 0, o.yer.z), k = monitorKutusu(o.kucuk);
        yeni.monitor = { u0: q.u + k.u0, u1: q.u + k.u1, w0: q.w + k.w0, w1: q.w + k.w1 };
      }
      if (s) { scene.remove(s.grup); yeni.t = s.t; }
      else yeni.t = ilk ? 1 : 0;
      yeni.grup.scale.setScalar(Math.max(.001, yeni.t));
      scene.add(yeni.grup);
      istasyonlar.set(k, yeni);
      golgeKirli = true;
    }
    // üst oturum -> yardımcı bağı: aile rengi halı; şerit yalnız bitişik masaya (başka masanın üstünden geçmez)
    const imza = y.yardimcilar.filter(m => m.ustAnahtar)
      .map(m => `${m.ustAnahtar}@${istenen.get(m.ustAnahtar)?.yuva}>${m.anahtar}@${m.yuva}`).join(';');
    if (imza !== baglar.userData.imza) {
      baglar.userData.imza = imza;
      bosalt(baglar);
      const g = new THREE.Group(), aileler = new Map();
      for (const m of y.yardimcilar) {
        const u = m.ustAnahtar && istenen.get(m.ustAnahtar);
        if (!u) continue;
        if (!aileler.has(m.ustAnahtar)) {
          const [hali, serit] = AILE[aileler.size % AILE.length];
          aileler.set(m.ustAnahtar, [hali, serit]);
          if (u.tip !== 'mudur') yalin(g, yuv(3.1, .04, 2.8, .02), hali, u.yer.x, .006, u.yer.z + .25);
        }
        const [hali, serit] = aileler.get(m.ustAnahtar);
        const a = { ...u.yer }, b = masaYeri(m.sutun, m.satir);
        yalin(g, yuv(2.2, .04, 2, .02), hali, b.x, .008, b.z + .2);
        const mudurden = u.tip === 'mudur';
        if (mudurden ? m.satir !== 0 || m.sutun > 2 : Math.max(Math.abs(m.sutun - u.sutun), Math.abs(m.satir - u.satir)) !== 1) continue;
        if (mudurden) a.z = Z0 - .2;
        const dx = b.x - a.x, dz = b.z - a.z, d = Math.hypot(dx, dz), aci = Math.atan2(-dz, dx);
        duz(g, kutu(d, .012, .16), serit, (a.x + b.x) / 2, .036, (a.z + b.z) / 2 + .25).rotation.y = aci;
        const ok = duz(g, new THREE.ConeGeometry(.24, .44, 3), serit, a.x + dx * .55, .04, a.z + dz * .55 + .25);
        ok.rotation.set(0, aci, -Math.PI / 2, 'YZX');
      }
      if (g.children.length) baglar.add(ornekle(pisir(g)));
    }
    secimUygula();
  }

  const cikan = [], yuruyen = [];
  const yumusak = t => 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2;   // hafif taşmalı

  const gorus = { u: 0, w: 0, k: 60 };
  function kameraYaz() {
    cam.left = gorus.u - W / 2 / gorus.k; cam.right = gorus.u + W / 2 / gorus.k;
    cam.top = gorus.w + H / 2 / gorus.k; cam.bottom = gorus.w - H / 2 / gorus.k;
    cam.updateProjectionMatrix();
  }

  function canlandir(sn, dt) {
    for (const [, s] of istasyonlar) {
      if (s.t < 1) {
        s.t = Math.min(1, s.t + dt / .45);
        s.grup.scale.setScalar(Math.max(.001, yumusak(s.t)));
        golgeKirli = true;
      }
      if (!s.m) continue;
      const { kafa, sol, sag, govde } = s.m, f = sn + s.faz;
      if (s.tip === 'koltuk') {
        const n = Math.sin(f * 1.6);
        kafa.position.y = 1.24 + n * .018;
        govde.scale.y = 1 + n * .012;
      } else if (s.durum === 'bosta' || s.durum === 'bitti' || s.durum === 'bos') {
        govde.scale.y = 1 + Math.sin(f * 1.8) * .01;
      } else if (s.durum === 'bekliyor') {
        sag.rotation.z = Math.sin(f * 3.2) * .14;
        kafa.rotation.z = Math.sin(f * 1.3) * .08;
      } else {
        sol.rotation.x = Math.max(0, Math.sin(f * 13)) * -.14;
        sag.rotation.x = Math.max(0, Math.sin(f * 13 + Math.PI)) * -.14;
        kafa.position.y = 1.31 + Math.sin(f * 6.5) * .012;
      }
    }
    for (let i = yuruyen.length - 1; i >= 0; i--) {
      const s = yuruyen[i];
      s.yol = Math.min(1, s.yol + dt / 3.5);
      // önce odanın sağ kapısına, sonra masa alanına
      const duraklar = [s.yer, { x: XD + .5, z: DZ - 1 }, { x: 0, z: .4 }];
      const bacak = s.yol < .45 ? 0 : 1, t = bacak ? (s.yol - .45) / .55 : s.yol / .45;
      const a = duraklar[bacak], b = duraklar[bacak + 1];
      s.grup.position.set(a.x + (b.x - a.x) * t, Math.abs(Math.sin(s.yol * 34)) * .14, a.z + (b.z - a.z) * t);
      s.grup.rotation.y = Math.atan2(b.x - a.x, b.z - a.z) * .6;
      golgeKirli = true;
      if (s.yol === 1) { yuruyen.splice(i, 1); cikan.push(s); }
    }
    for (let i = cikan.length - 1; i >= 0; i--) {
      const s = cikan[i];
      s.t = Math.max(0, s.t - dt / .3);
      s.grup.scale.setScalar(Math.max(.001, s.t));
      golgeKirli = true;
      // geometri ve malzeme ortaktır; istasyonun kendine ait kaynağı yok
      if (s.t === 0) { scene.remove(s.grup); cikan.splice(i, 1); }
    }
    const p = .5 + .5 * Math.sin(sn * 7) * Math.sin(sn * 2.3);
    ISIK.calisiyor.color.setHex(0xf59a38).lerp(beyaz, p * .45);
    ISIK_SOLUK.calisiyor.color.copy(ISIK.calisiyor.color);
  }
  const beyaz = new THREE.Color(0xfff0cc);

  const piksel = b => ({
    x0: (b.u0 - gorus.u) * gorus.k + W / 2, x1: (b.u1 - gorus.u) * gorus.k + W / 2,
    y0: (gorus.w - b.w1) * gorus.k + H / 2, y1: (gorus.w - b.w0) * gorus.k + H / 2,
  });

  const isinlayici = new THREE.Raycaster(), nokta = new THREE.Vector2();

  return {
    guncelle,
    gorus,
    kameraYaz,
    tuval: renderer.domElement,
    // panel kipi: dar ekran ya da düşük FPS'de piksel oranı ≤1, gölge kapalı
    dusukGuc(a) {
      renderer.setPixelRatio(a ? Math.min(window.devicePixelRatio || 1, 1) : Math.min(window.devicePixelRatio || 1, 2));
      renderer.shadowMap.enabled = !a;
      gunes.castShadow = !a;
      renderer.setSize(W, H);
      golgeKirli = true;
    },
    boyutla(w, h) { W = w; H = h; renderer.setSize(w, h); kameraYaz(); },
    ciz(sn, dt) {
      canlandir(sn, dt);
      if (golgeKirli) { renderer.shadowMap.needsUpdate = true; golgeKirli = false; }
      renderer.render(scene, cam);
    },
    sec(k) { secili = k; secimUygula(); },
    // dünya noktasının ekran pikseli
    ekran(x, y, z) {
      const q = uw(x, y, z);
      return { x: (q.u - gorus.u) * gorus.k + W / 2, y: (gorus.w - q.w) * gorus.k + H / 2 };
    },
    maskotEkran(k) {
      const s = istasyonlar.get(k);
      return s?.kutu ? piksel(s.kutu) : null;
    },
    basEkran(k) {
      const s = istasyonlar.get(k);
      return s?.bas ? piksel(s.bas) : null;
    },
    monitorEkran(k) {
      const s = istasyonlar.get(k);
      return s?.monitor ? piksel(s.monitor) : null;
    },
    // müdür masasındaki hesap 2 işaretlerinin (i: ait olduğu ekran) ve ekranların kutuları (kanıt denetimi için)
    ikiEkran: () => {
      const s = istasyonlar.get(MUDUR);
      return (s?.ikiKutulari ?? []).map((k, n) => ({ ...piksel(k), i: s.sira[n], yuz: piksel(s.ikiYuzleri[n]),
        doku: s.isaretler[n].material.map.image.toDataURL() }));
    },
    mudurEkranlari: () => {
      const s = istasyonlar.get(MUDUR);
      return (s?.yuzKutulari ?? []).map((k, i) => ({ ...piksel(k),
        govde: s.govdeKoseleri[i].map(p => { const q = piksel(kutuSar([p])); return [q.x0, q.y0]; }) }));
    },
    isimlikEkran: () => piksel(istasyonlar.get(MUDUR).isimlikKutusu),
    // sığdırılacak içerik: izometrik düzlem kutuları (u,w) + etiketlerin piksel payı (l,r,t)
    icerik(odaDahil = true, ekPay = 0) {
      const n = [];
      let masalar = [...istasyonlar.values()].filter(s => s.tip === 'masa').map(s => s.yer);
      if (!masalar.length) masalar = [masaYeri(0, 0), masaYeri(1, 0), masaYeri(0, 1), masaYeri(1, 1)];
      for (const p of masalar) {
        const q = uw(p.x, 0, p.z);
        n.push({ u0: q.u - 1.5, u1: q.u + .8, w0: q.w - 1, w1: q.w + 1.55, l: 0, r: 0, t: 0 });
        n.push({ u0: q.u, u1: q.u, w0: q.w + 1.55, w1: q.w + 1.55, l: 102, r: 102, t: 80 + ekPay });
      }
      // müdür masasının kartı ve rozeti her kadrajda sığsın
      const m = uw(MUDUR_YERI.x, PLAT, MUDUR_YERI.z);
      n.push({ u0: m.u, u1: m.u, w0: m.w + 1.9, w1: m.w + 1.9, l: 112, r: 112, t: 108 + ekPay });
      const dm = uw(DANISMAN_YERI.x, 0, DANISMAN_YERI.z);
      n.push({ u0: dm.u, u1: dm.u, w0: dm.w + 1.9, w1: dm.w + 1.9, l: 105, r: 105, t: 96 });
      // bekleme odasının arka koltuk etiketleri
      for (const i of [1, 5]) {
        const p = beklemeYeri(i), q = uw(p.x, 0, p.z);
        n.push({ u0: q.u, u1: q.u, w0: q.w + 1.5, w1: q.w + 1.5, l: 48, r: 48, t: 40 });
      }
      // odaDahil değilse yalnız dinlenme köşesi, müdür köşesi ve masalar (kalabalıkta kartlar büyük kalsın)
      const kose = odaDahil ? odaKose
        : [[X0, DUVAR, DZ], [X0, 0, DZ + DBOY], [X0 + DW, DUVAR, DZ], [X0 + DW, -.35, DZ + DBOY], ...MUDUR_KOSE, ...BEKLEME_KOSE];
      for (const [x, y, z] of kose) {
        const q = uw(x, y, z);
        n.push({ u0: q.u, u1: q.u, w0: q.w, w1: q.w, l: 0, r: 0, t: 0 });
      }
      return n;
    },
    odaEkran() {
      const n = odaKose.map(([x, y, z]) => uw(x, y, z));
      return piksel({
        u0: Math.min(...n.map(p => p.u)), u1: Math.max(...n.map(p => p.u)),
        w0: Math.min(...n.map(p => p.w)), w1: Math.max(...n.map(p => p.w)),
      });
    },
    dinlenmeMerkezi: { x: X0 + 2.85, y: .5, z: DZ + 2.85 },
    dinlenmeOnu: { x: X0 + DW / 2, y: 0, z: DZ + 6.4 },
    beklemeTabelasi: { x: X0 + 1.2, y: DUVAR, z: BZ0 },
    vur(px, py) {
      nokta.set(px / W * 2 - 1, 1 - py / H * 2);
      scene.updateMatrixWorld();
      isinlayici.setFromCamera(nokta, cam);
      const h = isinlayici.intersectObjects([...istasyonlar.values()].map(s => s.vurus), false)[0];
      return h ? h.object.userData.anahtar : null;
    },
    cizimSayisi: () => renderer.info.render.calls,
  };
}
