// The 3D film: one tablet, one pen, nine worlds that rise out of the page. About three minutes.
// Everything is a pure function of the time, so any frame can be rendered on its own (render.py).
// Each scene has a clock of its own; timeline.json says in which order the scenes come and how
// fast each clock runs. In this file t is the scene's clock, and time the film's.
// The pages are rmink's own (pages.py); what rises out of them is illustration, but stands
// where the page has it: the houses, the ways, the walls, the bars, the boxes.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import * as S from "./stage.js";
const { clamp, P, eOut, eIn, eIO, eBack, mix, fade, pulse, rng, at, PW, PH, SW, SH, CM, GOLD, BLUE, ORANGE, scene, ctx, sign, glow, hot, ribbon, burst, swarm, canvas, texture, lamp, lamp2 } = S;

// ?film=sigurd plays that folder's timeline.json: a shorter film of the same scenes, without the row of areas
const FILM = new URLSearchParams(location.search).get("film"), SEG = await (await fetch(`${FILM ? FILM + "/" : ""}timeline.json`)).json();
SEG.reduce((at, s) => { s.start = at; s.end = at + (s.to - s.from) / s.rate; return s.end; }, 0);
window.DURATION = SEG[SEG.length - 1].end;
const seg = (name) => SEG.find((s) => s.name === name) || { start: 1e9, end: 1e9 };
const T = { ink: 700, bygg: 53, kal: 83, kons: 100, karta: 113, konst: 139, bered: 151, sig: 159, final: 166.5 };
const A = "../out/3d/";
const D = await (await fetch(A + "data.json")).json();
await Promise.all(['700 90px "Caveat"', '800 90px "Barlow Semi Condensed"', '700 60px "Barlow Semi Condensed"', '500 30px "Inter"', '600 30px "Inter"', '700 30px "Inter"'].map((f) => document.fonts.load(f)));
const NAMES = ["face-kontur", "face-prickar", "face-raster", "face-skraffering", "face-korsskraffering", "face-blyerts", "geo-fraga", "geo-karta", "geo-layer", "laxa-blank", "laxa-marked", "laxa-right", "bastu-r01", "bastu-r02", "bastu-r03", "kalender-r01", "kalender-r02", "radar", "karta", "huvud", "huvud-vinklar", ...[0, 1, 2, 3, 4, 5, 6, 7].map((i) => `ansikte-${i}`), ...[0, 1, 2, 3, 4, 5, 6, 7].flatMap((i) => [0, 1, 2, 3].map((k) => `omrade-${i}-${k}`)), "beredskap", "beredskap-b2", "beredskap-b3", "beredskap-b4", "art-vatten", "inventering", "behov", "matchning", ...[0, 1, 2, 3, 4, 5, 6, 7].map((i) => `artikel-${i}`), "sigurd", "laxa-layer", "garage-r01", "garage-alt", "garage-r02", "ops-layers", "ops-layers-off", "sheet-ink", "in-pdf-0", "in-pdf-1", "in-png", "in-svg", "innehall-skola", "innehall-metoder", ...[0, 1, 2, 3, 4].map((i) => `metod-${i}`), ...[0, 1, 2, 3, 4, 5].map((i) => `sig-${i}`), ...[0, 1, 2, 3, 4, 5].map((i) => `ops-l${i}`)];
const IMG = Object.fromEntries(await Promise.all(NAMES.map(async (n) => [n, await S.picture(A + n + ".png")])));
const STONES = [["ink", "Bild till bläck"], ["konst", "Konst"], ["skola", "Skola"], ["bygg", "Bygg"], ["kalender", "Kalender"], ["beredskap", "Beredskap"], ["karta", "Karta"], ["konsult", "Konsult"], ["sigurd", "Sigurd"]];
const SIMG = Object.fromEntries(await Promise.all(STONES.map(async ([k]) => [k, await S.picture(`${A}sten-${k}.png`)])));
const photo = await S.picture(A + "photo.jpg");

const WORLDS = [], world = (a, b) => { const g = new THREE.Group(); WORLDS.push(g); g.visible = false; g.a = a; g.b = b; scene.add(g); return g; };
const mesh = (geo, mat, parent, shadow = true) => { const m = new THREE.Mesh(geo, mat); m.castShadow = m.receiveShadow = shadow; parent.add(m); return m; };
const flat = (m) => { m.rotation.x = -Math.PI / 2; return m; };

// ================================================================ ink and pen
const INK = "#16181c";
const wobble = (pts, step = 14, amp = 2.2, seed = 9) => {
  const r = rng(seed), out = [];
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], n = Math.max(2, Math.round(Math.hypot(x1 - x0, y1 - y0) / step));
    let e = 0;
    for (let k = i > 1 ? 1 : 0; k <= n; k++) { e = e * .8 + (r() - .5) * amp; const f = k / n, q = Math.sin(f * Math.PI) * amp * .8; out.push([x0 + (x1 - x0) * f + e + q * (y1 - y0 ? 1 : 0), y0 + (y1 - y0) * f + e + q * (x1 - x0 ? 1 : 0)]); }
  }
  return out;
};
const ALL = [];     // every time the pen touches: { a, b, draw(f) → the tip }
const line = (a, b, pts, { w = 5, color = INK, until = 1e9, raw = false } = {}) => {
  const q = raw ? pts : wobble(pts, 14, 2.2, Math.round(a * 10) + 3);
  ALL.push({ a, b, until, tip: (f) => q[Math.min(q.length - 1, Math.floor(f * (q.length - 1)))], draw: (g, f) => {
    const n = f * (q.length - 1), k = Math.floor(n);
    g.strokeStyle = color; g.lineWidth = w; g.lineCap = g.lineJoin = "round"; g.beginPath(); g.moveTo(...q[0]);
    for (let i = 1; i <= k; i++) g.lineTo(...q[i]);
    if (k < q.length - 1) g.lineTo(mix(q[k][0], q[k + 1][0], n - k), mix(q[k][1], q[k + 1][1], n - k));
    g.stroke();
  } });
};
const write = (a, b, text, x, y, { size = 84, color = INK, until = 1e9 } = {}) => {
  ctx.font = `700 ${size}px Caveat`; const w = ctx.measureText(text).width + 8;
  ALL.push({ a, b, until, tip: (f) => [x + w * f, y - size * .22 + Math.sin(f * (6 + text.length * 5)) * size * .2], draw: (g, f) => {
    g.save(); g.beginPath(); g.rect(x - 10, y - size * 1.2, w * f + 10, size * 1.8); g.clip();
    g.font = `700 ${size}px Caveat`; g.fillStyle = color; g.fillText(text, x, y); g.restore();
  } });
};
const cross = (a, x, y, r, o = {}) => { line(a, a + .16, [[x - r, y - r], [x + r, y + r]], o); line(a + .24, a + .4, [[x + r, y - r], [x - r, y + r]], o); };
const PARK = [2100, 900, 9];
function penPose(t, sg) {
  const acts = sg.acts ||= ALL.filter((k) => k.a >= sg.from && k.a < sg.to);
  let i = acts.findIndex((k) => t < k.b); if (i < 0) i = acts.length;
  const cur = acts[i], prev = acts[i - 1];
  if (cur && t >= cur.a) { const [x, y] = cur.tip(P(t, cur.a, cur.b)); return [x, y, 0, Math.sin(t * 7) * .25, 1]; }
  const from = prev ? prev.tip(1) : [PARK[0], PARK[1]], to = cur ? cur.tip(0) : [PARK[0], PARK[1]];
  const gap = (cur ? cur.a : 1e9) - (prev ? prev.b : -1e9);
  if (gap < 2.6) { const f = P(t, prev.b, cur.a), e = eIO(f); return [mix(from[0], to[0], e), mix(from[1], to[1], e), Math.sin(f * Math.PI) * Math.min(1.1, gap * .9), 0, 1]; }
  if (prev && t < prev.b + 1.2) { const e = eIO(P(t, prev.b + .1, prev.b + 1.2)); return [mix(from[0], PARK[0], e), mix(from[1], PARK[1], e), e * PARK[2], 0, 1]; }
  const come = cur && Math.max(sg.from, cur.a - 1.3);
  if (cur && t > come) { const e = eIO(P(t, come, cur.a)); return [mix(PARK[0], to[0], e), mix(PARK[1], to[1], e), (1 - e) * PARK[2], 0, 1]; }
  return [0, 0, 0, 0, 0];
}

// ================================================================ pages: what lies on the e-paper
const FLIPS = [];
const flip = (t) => { FLIPS.push(t); return t; };
const paper = (g) => { g.fillStyle = "#fff"; g.fillRect(0, 0, PW, PH); };
const image = (g, n, alpha = 1) => { g.globalAlpha = alpha; g.drawImage(IMG[n], 0, 0, PW, PH); g.globalAlpha = 1; };

// ================================================================ 0 · hook: the pen touches, and the line leaves the page
const hook = world(-20, -9);
const TOUCH = -18.9, RING = -15.7, LEAVE = -14.3;
write(TOUCH, -17.5, "Känslan", 452, 860, { size: 190 }); write(-17.2, RING - .2, "av papper", 408, 1030, { size: 190 });
const spiral = []; for (let i = 0; i <= 60; i++) { const f = i / 60, a = -Math.PI / 2 + f * 5.2, r = 335 + f * 15; spiral.push([702 + Math.cos(a) * r, 900 + Math.sin(a) * r * .8]); }
line(RING, LEAVE, spiral, { w: 7, raw: true });
const ribPts = []; for (let i = 0; i <= 90; i++) { const f = i / 90, a = -Math.PI / 2 + 5.2 + f * 13, r = 350 * CM * (1 + f * 1.9), q = at(702, 900); ribPts.push(new THREE.Vector3(q.x + Math.cos(a) * r, f * f * 12 + f * 2.2 + .03, q.z + Math.sin(a) * r * .85)); }
const rib = ribbon(ribPts, GOLD, { radius: .075, heat: 3.4, segments: 900 }), rib2 = ribbon(ribPts.map((p, i) => p.clone().add(new THREE.Vector3(Math.sin(i * .5) * .5, Math.cos(i * .4) * .4 * i / 90, Math.cos(i * .5) * .5))), BLUE, { radius: .035, heat: 3, segments: 900 });
hook.add(rib, rib2);
const ring = (parent, color, k = 3) => { const m = flat(new THREE.Mesh(new THREE.RingGeometry(.93, 1, 96), glow(color, k, { side: THREE.DoubleSide, depthWrite: false }))); parent.add(m); m.go = (p, f, R = 14) => { m.visible = f > 0 && f < 1; m.position.copy(p); m.scale.setScalar(.01 + eOut(f) * R); m.material.opacity = (1 - f) * .9; }; return m; };
const ripple = ring(hook, GOLD), ripple2 = ring(hook, BLUE);
const spark0 = burst(at(470, 830, .1), GOLD, 320, 5, .09); hook.add(spark0);

// A page as a card in the air
const pageCard = (n, parent, w = 9) => { const g = new THREE.Group(), h = w * 4 / 3; const t = texture(IMG[n]); mesh(new RoundedBoxGeometry(w + .24, h + .24, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g); mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshPhysicalMaterial({ map: t, color: "#f1efe9", emissive: "#fff", emissiveMap: t, emissiveIntensity: .42, roughness: .8 }), g, false).position.z = .056; const b = g.children[1].clone(); b.position.z = -.056; b.rotation.y = Math.PI; g.add(b); parent.add(g); return g; };

// ================================================================ 1 · a photo becomes ink
const ink = world(696, 717.9);
const SCAN = [701.4, 702.9], STYLE = 703.2, PICKED = 705.3, FLY = [706.2, 708.8], ERASE = [709.3, 710.8], SHRINK = [711.3, 712.9];
const sheetGeo = new THREE.PlaneGeometry(12, 15, 40, 50);
{ const p = sheetGeo.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i); p.setZ(i, Math.pow(Math.abs(x) / 6, 2.4) * .5 + Math.pow(Math.max(0, y / 7.5), 3) * .7 + Math.sin(x * .7 + y * .4) * .05); } sheetGeo.computeVertexNormals(); }
const photoTex = texture(photo);
const lapp = mesh(sheetGeo, new THREE.MeshPhysicalMaterial({ map: photoTex, emissive: "#fff", emissiveMap: photoTex, emissiveIntensity: .3, side: THREE.DoubleSide, roughness: .75, transparent: true, bumpMap: S.paperBump, bumpScale: .3 }), ink);
const scan = mesh(new THREE.BoxGeometry(12.8, .07, .07), glow(GOLD, 5), ink, false);
const veil = mesh(new THREE.PlaneGeometry(12.6, 3.2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: hot(GOLD, .55) } }, vertexShader: "varying vec2 u; void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}", fragmentShader: "varying vec2 u; uniform vec3 c; void main(){gl_FragColor=vec4(c, pow(1.-u.y,2.)*.5);}" }), ink, false);
// The other files that can be the input: they land beside the photo, and leave before it is read
const inputs = [["in-png", "PNG", -16.6, 14.5, -9, 6.6, .75, .05], ["in-svg", "SVG", -18, 8.1, -8, 6.6, .75, -.04], ["in-pdf-1", "", -9.6, 11.9, -7.6, 5.6, 4 / 3, .07], ["in-pdf-0", "PDF", -10.2, 10.9, -6.4, 6, 4 / 3, -.03]].map(([n, tag, x, y, z, w, k, tilt], i) => {
  const g = new THREE.Group(), map = texture(IMG[n]), h = w * k; mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g);
  mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map, color: hot("#fff", .86) }), g, false).position.z = .056;
  ink.add(g); g.to = new THREE.Vector3(x, y, z); g.h = h; g.tilt = tilt; g.a = 699 + [.35, .7, 0, .05][i]; if (tag) { g.tag = sign(tag, { size: 1.05, face: "Barlow Semi Condensed", bold: 800 }); ink.add(g.tag); } return g;
});
const photoTag = sign("JPG · HEIC", { size: 1.05, face: "Barlow Semi Condensed", bold: 800 }); ink.add(photoTag);
const LP = { p: new THREE.Vector3(-1, 9.5, -7.5), rx: -.62, rz: .05 };
// rmink's six styles; the contour is chosen and comes forward, and its ink flies to the page
const styles = [["kontur", "Kontur"], ["prickar", "Prickar"], ["raster", "Raster"], ["skraffering", "Skraffering"], ["korsskraffering", "Korsskraffering"], ["blyerts", "Blyerts"]].map(([n, name], i) => {
  const g = pageCard(`face-${n}`, ink, 5); g.tag = sign(name, { size: .78, face: "Barlow Semi Condensed", bold: 800 }); ink.add(g.tag); g.a = STYLE + i * .13; g.x = (i - 2.5) * 5.4 + 2.5; return g;
});
const FRONT = new THREE.Vector3(3.6, 10.2, 1), styleRing = ring(ink, GOLD, 4);
let inkSwarm;
{
  const n = D.face.ink.length, from = new Float32Array(n * 3), to = new Float32Array(n * 3), col = new Float32Array(n * 3).fill(.09), del = new Float32Array(n);
  D.face.ink.forEach(([x, y], i) => { from.set([FRONT.x + (x / PW - .5) * 9, FRONT.y + (.5 - y / PH) * 12, FRONT.z + .15], i * 3); const q = at(x, y, .04); to.set([q.x, q.y, q.z], i * 3); del[i] = y / PH * .9 + (i % 13) / 130; });
  inkSwarm = swarm(from, to, col, { delay: del, size: .07, curl: 3, heat: 1.15, blend: THREE.NormalBlending }); ink.add(inkSwarm);
}
// The head alone: the strokes of the shirt are erased. Its box on the page, before and after the change of size
const head = canvas(PW, PH, (g) => {
  g.drawImage(IMG["face-kontur"], 0, 0); g.fillStyle = "#fff"; for (const q of [[0, 1445, PW, 430], [1100, 1370, 304, 90], [860, 90, 544, 46], [0, 90, 420, 80]]) g.fillRect(...q);
  const d = g.getImageData(0, 0, PW, PH), q = d.data; for (let i = 0; i < q.length; i += 4) { q[i + 3] = 255 - q[i]; q[i] = q[i + 1] = q[i + 2] = 18; } g.putImageData(d, 0, 0);
});
const [FX, FY, FX1, FY1] = [140, 100, 1275, 1460], FULL = [FX, FY, 1], SMALL = [372, 350, .62];
const lay = (g, [x, y, k]) => { g.imageSmoothingQuality = "high"; g.drawImage(head, x - FX * k, y - FY * k, PW * k, PH * k); };
const between = (a, b, f) => a.map((v, i) => mix(v, b[i], f)), corner = ([x, y, k]) => [x + (FX1 - FX) * k, y + (FY1 - FY) * k], shrinkAt = (f) => between(FULL, SMALL, eIO(f));
const piece = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ map: texture(head), transparent: true, depthWrite: false }), ink, false));
const chosen = (g, q) => { const [x, y] = q, [x1, y1] = corner(q); g.save(); g.strokeStyle = g.fillStyle = "#1F4E8C"; g.lineWidth = 5; g.setLineDash([20, 14]); g.strokeRect(x, y, x1 - x, y1 - y); g.setLineDash([]); for (const [u, v] of [[x, y], [x1, y], [x, y1], [x1, y1]]) { g.beginPath(); g.arc(u, v, 12, 0, 7); g.fill(); } g.restore(); };
const along = (pts, f) => { const k = f * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(k)); return [mix(pts[i][0], pts[i + 1][0], k - i), mix(pts[i][1], pts[i + 1][1], k - i)]; };
const RUB = [[1330, 1470], [1130, 1560], [700, 1570], [300, 1560], [60, 1570], [80, 1690], [500, 1710], [900, 1710], [1340, 1700]];
const drag = (a, b, tip) => ALL.push({ a, b, until: 1e9, tip, draw: () => {} });
drag(...ERASE, (f) => along(RUB, eIO(f))); drag(...SHRINK, (f) => corner(shrinkAt(f)));
// Glasses, drawn by hand round the eyes, as in the first film
{ const eye = (x, y) => [SMALL[0] + (38 + x * 1.44 - FX) * SMALL[2], SMALL[1] + (112 + y * 1.44 - FY) * SMALL[2]], [ax, ay] = eye(355, 505), [bx, by] = eye(620, 465), o = { w: 9, raw: true }, R = 92;
  const round = (x, y, from) => Array.from({ length: 50 }, (_, i) => { const a = from + i / 49 * 6.5; return [x + Math.cos(a) * R * (1 + i / 1500), y + Math.sin(a) * R * .86]; });
  line(713.6, 714.4, round(ax, ay, -.2), o); line(714.6, 714.9, [[ax + R, ay - 12], [(ax + bx) / 2, (ay + by) / 2 - 26], [bx - R, by + 6]], { ...o, raw: false }); line(715, 715.8, round(bx, by, 3), o); line(716, 716.3, [[bx + R, by - 8], eye(800, 440)], { ...o, raw: false }); }
// Soft puffs that rise: smoke from the chimney, steam in the sauna
const puffTex = texture(canvas(128, 128, (g) => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(.4, "rgba(255,255,255,.45)"); r.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = r; g.fillRect(0, 0, 128, 128); }));
function puffs(parent, origin, { n = 46, rise = 5, spread = 1.2, size = 1.5, life = 4, color = "#cfd9e8", max = .11 } = {}) {
  const r = rng(Math.round(origin.x * 100) + 501), list = Array.from({ length: n }, (_, i) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffTex, color, transparent: true, depthWrite: false })); parent.add(s);
    return { s, o: i / n, a: r() * 6.28, q: r(), w: r() };
  });
  return (t, on) => list.forEach(({ s, o, a, q, w }) => {
    const f = ((t / life + o) % 1 + 1) % 1, k = on * Math.sin(f * Math.PI) * max * (.5 + w);
    s.visible = k > .001; s.material.opacity = k; s.material.rotation = a + t * (q - .5) * .4;
    s.position.set(origin.x + (Math.cos(a) * spread + Math.sin(t * .6 + a) * .3) * f, origin.y + f * rise * (.7 + q * .5), origin.z + Math.sin(a) * spread * f);
    s.scale.setScalar(size * (.35 + f * 1.5));
  });
}

// ================================================================ 2 · school
const skola = world(199.9, 225), LX = D.laxa;
const MARK = flip(206.2), RIGHT = flip(222.4), ROWY = [LX.s1f1, LX.s1f2, LX.s1f3, LX.s1f4].map((q) => q[1]);
write(200.9, 201.7, "56", 190, ROWY[0] + 84, { size: 100, until: MARK }); write(202, 202.5, "9", 190, ROWY[1] + 84, { size: 100, until: MARK }); write(202.8, 203.6, "18", 190, ROWY[2] + 84, { size: 100, until: MARK });
write(204.2, 205.5, "17 kr", 190, ROWY[3] + 78, { size: 88, until: MARK }); write(220.7, 221.7, "3 kr", 190, ROWY[3] + 168, { size: 88, until: RIGHT });
const verdicts = ["Rätt", "Rätt", "Rätt", "Fel"].map((s, i) => { const m = sign(s, { size: .86, ...(i === 3 ? { back: "#ff6a3c", color: "#fff" } : {}) }); skola.add(m); m.p = at(1130, ROWY[i] + 50); m.a = MARK + .4 + i * .36; return m; });
// The fourth: three ice creams at 7 kr each, out of 24
const GX = [330, 660, 990], GY = 690, CY = 960;
const glass = ["#ff5f7e", "#ffb52e", "#4fc98a"].map((color, i) => {
  const g = new THREE.Group(), sh = new THREE.Shape(); sh.moveTo(-.72, 0); sh.lineTo(.72, 0); sh.lineTo(.72, 1.75); sh.absarc(0, 1.75, .72, 0, Math.PI); sh.closePath();
  const ice = mesh(new THREE.ExtrudeGeometry(sh, { depth: .42, bevelSize: .12, bevelThickness: .12, bevelSegments: 8, curveSegments: 32 }), new THREE.MeshPhysicalMaterial({ color, roughness: .22, clearcoat: 1, clearcoatRoughness: .1, emissive: color, emissiveIntensity: .16 }), g); ice.position.set(0, 1.15, -.21);
  for (const x of [-.3, .3]) { const q = mesh(new RoundedBoxGeometry(.16, 1.5, .1, 3, .05), ice.material, g); q.position.set(x, 2.2, .33); }
  mesh(new RoundedBoxGeometry(.34, 1.3, .14, 4, .06), new THREE.MeshStandardMaterial({ color: "#d9b07c", roughness: .7 }), g).position.y = .62;
  g.p = at(GX[i], GY); skola.add(g); g.tag = sign("7 kr", { size: .74 }); skola.add(g.tag); return g;
});
const coinGeo = new THREE.CylinderGeometry(.56, .56, .15, 48), coinM = new THREE.MeshPhysicalMaterial({ color: "#ffcb3d", metalness: 1, roughness: .24, envMapIntensity: 2, emissive: "#a86a00", emissiveIntensity: .32 });
const coins = Array.from({ length: 24 }, (_, i) => { const m = mesh(coinGeo, coinM, skola); m.s = Math.floor(i / 8); m.k = i % 8; return m; });
const sum1 = sign("3 · 7 = 21 kr", { size: 1.05 }), sum2 = sign("24 − 21 = 3 kr", { size: 1.05, back: "#5b9bff", color: "#fff" }), sum0 = sign("24 kr", { size: .8, back: "#eaf1fb" }), rightSign = sign("Rätt!", { size: 1.1 }); skola.add(sum0, sum1, sum2, rightSign);
const coinBurst = burst(at(660, CY, 1), GOLD, 260, 3.2, .085), rightBurst = burst(at(420, ROWY[3] + 120, .6), GOLD, 420, 5, .1); skola.add(coinBurst, rightBurst);
const LAYER = [216.3, 217.6];
const layerTex = texture(canvas(PW, PH, (g) => { g.drawImage(IMG["laxa-layer"], 0, 0); }));
const layerG = new THREE.Group(); skola.add(layerG);
const pane = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshPhysicalMaterial({ color: "#6ea4ff", transparent: true, opacity: .13, roughness: .08, clearcoat: 1, side: THREE.DoubleSide, depthWrite: false }), layerG, false));
const facit = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ map: layerTex, color: hot("#1d63ff", 1.2), transparent: true, depthWrite: false }), layerG, false)); facit.position.y = .02;
const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(SW, SH)), new THREE.LineBasicMaterial({ color: hot("#7fb2ff", 2.4), transparent: true })); flat(frame); layerG.add(frame);
const facitSign = sign("Facit · eget lager", { size: .8 }); skola.add(facitSign);

// ================================================================ 3 · the sauna
const bygg = world(T.bygg - .2, T.kal + .6);
const X0 = 360, Y0 = 213, X1 = 1277, Y1 = 822, XW = 667, HM = 6.1;
line(53.9, 55.7, [[X0, 644], [X0, Y1], [X1, Y1], [X1, Y0], [X0, Y0], [X0, 442]], { w: 7, until: 59.7 });
line(55.9, 56.4, [[XW, Y0], [XW, 419]], { w: 7, until: 59.7 }); line(56.5, 56.8, [[XW, 597], [XW, Y1]], { w: 7, until: 59.7 });
line(56.95, 57.45, [[705, 250], [820, 250], [820, 362], [705, 362], [705, 250]], { w: 6, until: 59.7 });
line(57.6, 57.9, [[1115, Y0], [1115, Y1]], { w: 5, until: 59.7 });
write(58, 58.35, "3,6 m", 730, 170, { size: 92, until: 59.7 }); write(58.45, 58.8, "2,4 m", 1296, 560, { size: 62, until: 59.7 }); write(58.9, 59.3, "Bastu", 830, 610, { size: 120, until: 59.7 });
const DRAWN = flip(59.7), R3 = flip(266.4);
const logCanvas = canvas(512, 512, (g) => {
  const r = rng(77);
  for (let i = 0; i < 8; i++) {
    const y = i * 64, v = 150 + r() * 34, gr = g.createLinearGradient(0, y, 0, y + 64);
    gr.addColorStop(0, "#3a2413"); gr.addColorStop(.12, `rgb(${v},${v * .68},${v * .42})`); gr.addColorStop(.5, `rgb(${v + 28},${v * .8},${v * .52})`); gr.addColorStop(.92, `rgb(${v - 30},${v * .56},${v * .34})`); gr.addColorStop(1, "#2a190d");
    g.fillStyle = gr; g.fillRect(0, y, 512, 64);
    for (let k = 0; k < 26; k++) { g.strokeStyle = `rgba(70,40,18,${.06 + r() * .16})`; g.lineWidth = .6 + r() * 1.4; const yy = y + 6 + r() * 52; g.beginPath(); g.moveTo(0, yy); g.bezierCurveTo(170, yy + r() * 8 - 4, 340, yy + r() * 8 - 4, 512, yy); g.stroke(); }
    if (r() > .4) { g.fillStyle = "rgba(66,36,16,.6)"; g.beginPath(); g.ellipse(r() * 512, y + 32, 9, 6, 0, 0, 7); g.fill(); }
  }
});
const logTex = texture(logCanvas); logTex.wrapS = logTex.wrapT = THREE.RepeatWrapping;
const logBump = texture(logCanvas, false); logBump.wrapS = logBump.wrapT = THREE.RepeatWrapping;
const wood = new THREE.MeshStandardMaterial({ map: logTex, bumpMap: logBump, bumpScale: 2.2, roughness: .72 });
const plain = new THREE.MeshStandardMaterial({ color: "#d9b07c", roughness: .62 });
// A box between two pixels of the page and two heights, with the logs the same size on every wall
const block = (x0, y0, x1, y1, h0, h1, mat, parent) => {
  const a = at(x0, y0), b = at(x1, y1), w = b.x - a.x, d = b.z - a.z, h = h1 - h0, g = new THREE.BoxGeometry(w, h, d), u = g.attributes.uv, n = g.attributes.normal, p = g.attributes.position;
  for (let i = 0; i < u.count; i++) { const along = Math.abs(n.getX(i)) > .5 ? p.getZ(i) : p.getX(i); Math.abs(n.getY(i)) > .5 ? u.setXY(i, p.getX(i) / 4.4, p.getZ(i) / 4.4) : u.setXY(i, along / 4.4, (p.getY(i) + (h0 + h1) / 2) / 4.4); }
  g.translate((a.x + b.x) / 2, (h0 + h1) / 2, (a.z + b.z) / 2); return mesh(g, mat, parent);
};
const TH = 15, DOOR = 5.0, walls = new THREE.Group(), walls2 = new THREE.Group(); bygg.add(walls, walls2);   // walls2 is cut down when the lens looks in
block(X0 - TH, Y0 - TH, 864, Y0 + TH, 0, HM, wood, walls); block(1071, Y0 - TH, X1 + TH, Y0 + TH, 0, HM, wood, walls); block(864, Y0 - TH, 1071, Y0 + TH, 0, 2.7, wood, walls); block(864, Y0 - TH, 1071, Y0 + TH, 4.9, HM, wood, walls);
block(X0 - TH, Y1 - TH, X1 + TH, Y1 + TH, 0, HM, wood, walls2); block(X1 - TH, Y0 + TH, X1 + TH, Y1 - TH, 0, HM, wood, walls);
block(X0 - TH, Y0 + TH, X0 + TH, 442, 0, HM, wood, walls2); block(X0 - TH, 644, X0 + TH, Y1 - TH, 0, HM, wood, walls2); block(X0 - TH, 442, X0 + TH, 644, DOOR, HM, wood, walls2);
block(XW - TH, Y0 + TH, XW + TH, 419, 0, HM, wood, walls); block(XW - TH, 597, XW + TH, Y1 - TH, 0, HM, wood, walls); block(XW - TH, 419, XW + TH, 597, DOOR, HM, wood, walls);
const floor = block(X0, Y0, X1, Y1, 0, .06, plain, walls);
const glassM = new THREE.MeshPhysicalMaterial({ color: "#a9c8e6", transparent: true, opacity: .34, roughness: .05, clearcoat: 1, envMapIntensity: 2, side: THREE.DoubleSide });
block(864, Y0 - 3, 1071, Y0 + 3, 2.7, 4.9, glassM, walls).castShadow = false;
for (const x of [864, 963, 1061]) block(x, Y0 - 18, x + 10, Y0 + 18, 2.7, 4.9, plain, walls);
// Stove, stones, fire
const stove = new THREE.Group(); bygg.add(stove);
const iron = new THREE.MeshStandardMaterial({ color: "#1b1d21", roughness: .46, metalness: .75 });
block(712, 256, 812, 354, .1, 2.6, iron, stove);
const fireM = glow("#ff8a2a", 4), fire = block(724, 353, 800, 357, .8, 1.9, fireM, stove); fire.castShadow = false;
{ const r = rng(41), stone = new THREE.MeshStandardMaterial({ color: "#6d7178", roughness: .9 }); for (let i = 0; i < 34; i++) { const s = mesh(new THREE.IcosahedronGeometry(.13 + r() * .1, 0), stone, stove); s.position.copy(at(722 + r() * 80, 266 + r() * 78, 2.68 + r() * .28)); s.rotation.set(r() * 6, r() * 6, 0); } }
const pipe = mesh(new THREE.CylinderGeometry(.2, .2, 7.4, 24), iron, stove); pipe.position.copy(at(735, 280, 6.2));
// Benches: lava in two heights
const lava = new THREE.Group(); bygg.add(lava);
for (let i = 0; i < 6; i++) block(1192 + i * 12.4, Y0 + TH, 1202 + i * 12.4, Y1 - TH, 2.5, 2.68, plain, lava);
for (let i = 0; i < 6; i++) block(1117 + i * 12.4, Y0 + TH, 1127 + i * 12.4, Y1 - TH, 1.3, 1.48, plain, lava);
for (const y of [270, 510, 760]) { block(1194, y, 1204, y + 10, 0, 2.5, plain, lava); block(1119, y, 1129, y + 10, 0, 1.3, plain, lava); }
// Doors turn on their hinges
const leaf = (len, mat) => { const g = new THREE.Group(); const m = mesh(new THREE.BoxGeometry(len, DOOR - .1, .1), mat, g); m.position.set(len / 2, DOOR / 2, 0); const h = mesh(new THREE.CylinderGeometry(.05, .05, 1.1, 12), new THREE.MeshStandardMaterial({ color: "#c9cdd3", metalness: 1, roughness: .25 }), g); h.position.set(len - .22, DOOR / 2, .13); bygg.add(g); return g; };
const outer = leaf(202 * CM, wood), inner = leaf(176 * CM, new THREE.MeshPhysicalMaterial({ color: "#d7a865", transparent: true, opacity: .55, roughness: .08, clearcoat: 1, envMapIntensity: 1.6 }));
outer.position.copy(at(X0, 644));
// Roof with gables
const roof = new THREE.Group(); bygg.add(roof);
{
  const c = at((X0 + X1) / 2, (Y0 + Y1) / 2), L = (X1 - X0) * CM, half = (Y1 - Y0) / 2 * CM, rise = 2.1, ang = Math.atan2(rise, half), tin = new THREE.MeshPhysicalMaterial({ color: "#22262d", roughness: .5, metalness: .4, clearcoat: .3 });
  for (const s of [-1, 1]) {
    const len = (half + .9) / Math.cos(ang), g = new THREE.Group(); mesh(new THREE.BoxGeometry(L + 1.6, .16, len), tin, g).position.z = s * len / 2;
    for (let i = 0; i <= 14; i++) mesh(new THREE.BoxGeometry(.06, .12, len), tin, g).position.set((i / 14 - .5) * (L + 1.4), .13, s * len / 2);
    g.position.y = rise + .1; g.rotation.x = s * ang; roof.add(g);
  }
  const tri = new THREE.Shape([new THREE.Vector2(-half - .1, 0), new THREE.Vector2(half + .1, 0), new THREE.Vector2(0, rise)]), tg = new THREE.ExtrudeGeometry(tri, { depth: .34, bevelEnabled: false }), u = tg.attributes.uv; for (let i = 0; i < u.count; i++) u.setXY(i, u.getX(i) / 4.4, u.getY(i) / 4.4);
  for (const s of [-1, 1]) { const m = mesh(tg, wood, roof); m.rotation.y = Math.PI / 2; m.position.x = s * L / 2 - .17; }
  roof.position.set(c.x, HM, c.z);
}
// Spruces at the edge of the forest
const forest = []; {
  const r = rng(123), mats = ["#16352a", "#1b4031", "#122c24"].map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: .95, flatShading: true })), trunk = new THREE.MeshStandardMaterial({ color: "#3b2a1c", roughness: 1 });
  const cone = (rad, h) => { const g = new THREE.ConeGeometry(rad, h, 13, 3, true), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const k = 1 + (r() - .5) * .34; p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); p.setY(i, p.getY(i) + (r() - .5) * .16); } g.computeVertexNormals(); return g; };
  for (let i = 0; i < 26; i++) {
    const g = new THREE.Group(), h = 7 + r() * 5.5, a = i / 26; mesh(new THREE.CylinderGeometry(.13, .2, h * .3, 8), trunk, g).position.y = h * .12;
    for (let k = 0; k < 7; k++) mesh(cone((1.75 - k * .23) * (h / 10), h * .26), mats[(i + k) % 3], g).position.y = h * (.24 + k * .125);
    const x = mix(-19, 19, a) + (r() - .5) * 2, z = -15.5 - Math.sin(a * Math.PI) * 4.5 - r() * 4.5; g.position.set(x, -.62, z); g.rotation.y = r() * 6; g.s = .85 + r() * .4; g.d = Math.abs(a - .5) * 1.2 + r() * .4; bygg.add(g); forest.push(g);
  }
}
const blue = [[[X0, 644], [X0, Y1], [X1, Y1], [X1, Y0], [X0, Y0], [X0, 442]], [[XW, Y0], [XW, 419]], [[XW, 597], [XW, Y1]], [[705, 250], [820, 250], [820, 362], [705, 362], [705, 250]], [[1115, Y0], [1115, Y1]]].map((q) => { const m = ribbon(q.map(([x, y]) => at(x, y, .06)), "#1f6bff", { radius: .07, heat: 1.7, smooth: false, segments: 220 }); bygg.add(m); return m; });
const bygg2 = world(259.9, 272);
line(261.7, 263, Array.from({ length: 50 }, (_, i) => { const a = i / 49 * 6.9 - 2.2, k = 1 + i / 49 * .05; return [742 + Math.cos(a) * 128 * k, 506 + Math.sin(a) * 142 * k]; }), { w: 8, raw: true, until: 266.4 });
write(263.4, 264.6, "Utåt!", 392, 740, { size: 130, until: 266.4 });
const turn = ribbon([...Array.from({ length: 31 }, (_, i) => { const a = -Math.PI / 2 - i / 30 * Math.PI / 2; return at(667 + Math.cos(a) * 179, 597 + Math.sin(a) * 179, .07); }), at(667, 597, .07)], ORANGE, { radius: .075, heat: 1.8, smooth: false, segments: 200 }); bygg2.add(turn);
const remark = sign("Dörren ska öppnas utåt", { size: .62, back: "#ff8a3c" }), turned = sign("Rev 3 · dörren är vänd", { size: .62 }); bygg2.add(remark, turned);
const steam = puffs(bygg, at(762, 305, 3), { n: 60, rise: 3.4, spread: 3.4, size: 2.4, max: .1 }), chimney = puffs(bygg, at(735, 280, 10), { n: 40, rise: 7, spread: 1.6, size: 1.5, max: .1 });
const mmSign = [sign("3 600 mm", { size: .95 }), sign("2 400 mm", { size: .95 })]; bygg.add(...mmSign);
// ================================================================ the garage: how thick a slab, and of what
const garage = world(499.9, 517);
const G = { x0: 301, y0: 402, x1: 1101, y1: 999 }, GALT = flip(504.2), GPICK = flip(510.3), GR2 = flip(513.4), HAND = { until: GALT };
line(500.6, 502, [[G.x0, G.y0], [G.x1, G.y0], [G.x1, G.y1], [G.x0, G.y1], [G.x0, G.y0]], { w: 7, ...HAND });
write(502.1, 502.5, "6000", 630, 378, { size: 88, ...HAND }); write(502.6, 502.95, "4500", 1122, 722, { size: 88, ...HAND }); write(503.05, 503.9, "Hur tjock? Alternativ?", 330, 1180, { size: 118, ...HAND });
{ const L = D.garage.answer.map((q) => q.reduce((n, p, i) => i ? n + Math.hypot(p[0] - q[i - 1][0], p[1] - q[i - 1][1]) : 0, 12)), sum = L.reduce((a, b) => a + b); let a = 511; D.garage.answer.forEach((q, i) => { const d = L[i] / sum * 1.9; line(a, a + d * .8, q, { w: 5, raw: true, until: GR2 }); a += d; }); }
const speckle = (base, dots, n, size) => { const r = rng(n + size), t = texture(canvas(512, 512, (g) => { g.fillStyle = base; g.fillRect(0, 0, 512, 512); for (let i = 0; i < n; i++) { g.fillStyle = dots[i % dots.length]; g.beginPath(); g.ellipse(r() * 512, r() * 512, size * (.5 + r()), size * (.4 + r() * .6), r() * 3, 0, 7); g.fill(); } })); t.wrapS = t.wrapT = THREE.RepeatWrapping; return new THREE.MeshStandardMaterial({ map: t, roughness: .85 }); };
const MAT = { betong: ["Betong", speckle("#a9aeb3", ["#9a9fa5", "#b7bbc0", "#8e9399"], 900, 3)], eps: ["EPS", speckle("#f3f0e6", ["#e6e2d5", "#fffdf6"], 1500, 6)], eps2: ["EPS 200", speckle("#e6dfc9", ["#d8d0b8", "#f1ebd8"], 1500, 6)], xps: ["XPS", speckle("#8fc4e8", ["#84b9de", "#9dcff0"], 500, 4)], makadam: ["Makadam", speckle("#6f685d", ["#8f8779", "#5a544a", "#a39b8c", "#7d7568"], 1300, 15)], skum: ["Skumglas", speckle("#54625a", ["#3f4b45", "#6a7a71"], 1300, 9)] };
// As printed on the alternatives page
const ALTS = [["A", 550, "låg", [["makadam", 150], ["eps", 300], ["betong", 100]]], ["B", 600, "medel", [["makadam", 150], ["eps2", 300], ["betong", 150]]], ["C", 550, "hög", [["makadam", 150], ["xps", 300], ["betong", 100]]], ["D", 500, "medel", [["skum", 400], ["betong", 100]]]].map(([k, mm, cost, layers], i) => {
  const g = new THREE.Group(); garage.add(g); let y = 0; g.position.copy(at(235 + i * 311, 1060)); g.k = k; g.a = 504.7 + i * .7;
  g.parts = layers.map(([m, h]) => {
    const H = h * .0085, b = new THREE.Group(); g.add(b); mesh(new THREE.BoxGeometry(2.9, H - .03, 2.4), MAT[m][1], b); b.home = y + H / 2; y += H;
    const c = canvas(580, Math.round(H * 200), (q, w, hh) => { q.font = '700 62px "Barlow Semi Condensed"'; q.textAlign = "center"; q.textBaseline = "middle"; q.fillStyle = m === "makadam" || m === "skum" ? "#fff" : "#14202f"; q.fillText(`${MAT[m][0]}${m === "eps2" ? " ·" : ""} ${h}`, w / 2, hh / 2 + 3); });
    mesh(new THREE.PlaneGeometry(2.9, H), new THREE.MeshBasicMaterial({ map: texture(c), transparent: true }), b, false).position.z = 1.215; return b;
  });
  g.top = y; g.tag = sign(`${k} · ${mm} mm`, { size: .74, face: "Barlow Semi Condensed", bold: 800 }); g.cost = sign(`Kostnad: ${cost}`, { size: .46, back: "#eaf1fb" }); garage.add(g.tag, g.cost); return g;
});
const slab = [["makadam", .75, "Makadam 150 mm"], ["eps2", 1.3, "EPS 200 · 300 mm"], ["betong", .75, "Betong 150 mm"]].map(([m, h, name], i) => {
  const mat = MAT[m][1].clone(); mat.map = mat.map.clone(); mat.map.repeat.set(3, m === "makadam" ? .5 : 1); const b = mesh(new THREE.BoxGeometry((G.x1 - G.x0) * CM, h, (G.y1 - G.y0) * CM), mat, garage); b.h = h; b.a = 513.55 + i * .42; b.tag = sign(name, { size: .62, ...(i === 2 ? {} : { back: "#eaf1fb" }) }); garage.add(b.tag); return b;
});

// ================================================================ Open PDF Studio: the drawing and its layers
const ops = world(519.9, 532);
const MW = 21, MH = MW * 1664 / 2337, desk = new THREE.Group(); ops.add(desk); desk.position.set(0, 8.9, -9.5);
{ const alu = new THREE.MeshPhysicalMaterial({ color: "#23272e", metalness: .8, roughness: .35 }); mesh(new RoundedBoxGeometry(MW + .5, MH + .5, .5, 5, .2), alu, desk).position.z = -.27; mesh(new THREE.BoxGeometry(2.6, 5, .4), alu, desk).position.set(0, -MH / 2 - .6, -.8); mesh(new RoundedBoxGeometry(8, .25, 4, 4, .1), alu, desk).position.set(0, -9.3, -1); }
const shotOn = texture(IMG["ops-layers"]), shotOff = texture(IMG["ops-layers-off"]);
const screenM = mesh(new THREE.PlaneGeometry(MW, MH), new THREE.MeshBasicMaterial({ map: shotOn }), desk, false);
// Where the sheet lies in the picture of the program
const px = (x, y) => [(x / 2337 - .5) * MW, (.5 - y / 1664) * MH], [SX, SY] = px(572.5 + 884.3, 364.5 + 625.3), SWI = 1768.6 / 2337 * MW, SHE = SWI / Math.SQRT2;
const sheetCard = mesh(new THREE.PlaneGeometry(SWI, SHE), new THREE.MeshBasicMaterial({ map: texture(IMG["sheet-ink"]), color: hot("#fff", .92), side: THREE.DoubleSide, transparent: true }), ops);
const layers = [["Ritningshuvud", "#c9d6ea"], ["Mått", "#7fb2ff"], ["Bärande", "#ffffff"], ["Text", "#a9c8ff"], ["Bläck", "#ffd633"], ["Mängder", "#ff8a4c"]].map(([name, color], i) => {
  const g = new THREE.Group(); desk.add(g); g.pane = mesh(new THREE.PlaneGeometry(SWI, SHE), new THREE.MeshBasicMaterial({ color: "#5b8fe6", transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }), g, false);
  g.ink = mesh(new THREE.PlaneGeometry(SWI, SHE), new THREE.MeshBasicMaterial({ map: texture(IMG[`ops-l${i}`]), color: hot(color, 2.3), transparent: true, side: THREE.DoubleSide, depthWrite: false }), g, false); g.ink.position.z = .02;
  g.edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(SWI, SHE)), new THREE.LineBasicMaterial({ color: hot(color, 1.6), transparent: true })); g.add(g.edge);
  g.tag = sign(name, { size: .62, back: color }); ops.add(g.tag); return g;
});
const row = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(118 * 2.6 / 2337 * MW, 24 * 2.6 / 1664 * MH)), new THREE.LineBasicMaterial({ color: hot(GOLD, 4), transparent: true })), rowGlow = mesh(new THREE.PlaneGeometry(118 * 2.6 / 2337 * MW, 24 * 2.6 / 1664 * MH), new THREE.MeshBasicMaterial({ color: hot(GOLD, 1.4), transparent: true, depthWrite: false }), desk, false); desk.add(row); row.position.set(...px(89 * 2.6, 398 * 2.6), .03); rowGlow.position.copy(row.position);
const OFF = 529.3, ON = 530.5;

// ================================================================ 4 · the week
const kal = world(T.kal - .1, T.kons + .6);
const KR2 = flip(96.4), HO = { until: KR2 };
write(84.6, 86, "Lunch Anna", 782, 803, { size: 64, ...HO }); line(86.25, 86.7, [[731, 748], [733, 856]], { w: 6, ...HO });
write(87, 88.3, "14–14.45 Offert", 782, 955, { size: 60, ...HO }); write(88.5, 89.4, "? Kundmöte", 782, 1030, { size: 62, ...HO });
const phone = new THREE.Group(); kal.add(phone);
mesh(new RoundedBoxGeometry(7.6, 15.6, .86, 8, .42), new THREE.MeshPhysicalMaterial({ color: "#1a1c20", metalness: .9, roughness: .25, envMapIntensity: 1.8 }), phone);
const pc = document.createElement("canvas"); pc.width = 760; pc.height = 1620; const pg = pc.getContext("2d"), pt = texture(pc);
{ const s = new THREE.Shape(), w = 7.2, h = 15.2, r = .55; s.moveTo(-w / 2 + r, -h / 2); s.lineTo(w / 2 - r, -h / 2); s.absarc(w / 2 - r, -h / 2 + r, r, -Math.PI / 2, 0); s.lineTo(w / 2, h / 2 - r); s.absarc(w / 2 - r, h / 2 - r, r, 0, Math.PI / 2); s.lineTo(-w / 2 + r, h / 2); s.absarc(-w / 2 + r, h / 2 - r, r, Math.PI / 2, Math.PI); s.lineTo(-w / 2, -h / 2 + r); s.absarc(-w / 2 + r, -h / 2 + r, r, Math.PI, Math.PI * 1.5);
  const g = new THREE.ShapeGeometry(s, 16), u = g.attributes.uv, p = g.attributes.position; for (let i = 0; i < u.count; i++) u.setXY(i, p.getX(i) / w + .5, p.getY(i) / h + .5);
  const m = mesh(g, new THREE.MeshBasicMaterial({ map: pt, color: hot("#ffffff", .92) }), phone, false); m.position.z = .436; }
const EV = [["Ståuppmöte", "09.00", 9, .5, "#7FA8DE", 1], ["Budget 2027", "10.00–11.00", 10, 1, "#7FA8DE", 1], ["Lunch Anna", "12.00–13.30", 12, 1.5, "#FFD633", 0], ["Offert", "14.00–14.45", 14, .75, "#FFD633", 0], ["Kundmöte ?", "15.00–16.00", 15, 1, "#FFD633", 0]];
const eventCard = (g, [name, when, , , color], x, y, w, h) => { g.fillStyle = color; g.beginPath(); g.roundRect(x, y, w, h, 18); g.fill(); g.fillStyle = "#0F2240"; g.textBaseline = "alphabetic"; g.font = "700 42px Inter"; g.fillText(name, x + 26, y + Math.min(h - 20, 54)); if (h > 100) { g.font = "500 32px Inter"; g.fillText(when, x + 26, y + 100); } };
const cards = EV.map((e, i) => {
  const c = canvas(640, 190, (g) => eventCard(g, e, 0, 0, 640, 190)), g = new THREE.Group();
  mesh(new RoundedBoxGeometry(4.6, 1.36, .14, 4, .06), new THREE.MeshPhysicalMaterial({ color: e[4], roughness: .25, clearcoat: 1 }), g); mesh(new THREE.PlaneGeometry(4.5, 1.3), new THREE.MeshBasicMaterial({ map: texture(c), transparent: true }), g, false).position.z = .075;
  kal.add(g); g.go = e[5] ? 93.6 + i * .5 : 90.2 + (i - 2) * .55; g.page = at(985, [598, 690, 790, 940, 1015][i], .1); g.fromPhone = !!e[5]; g.i = i;
  g.trail = null; return g;
});
phone.position.set(13.6, 6.6, -1.5); phone.rotation.set(-.16, -.42, 0);
const phoneSlot = (i) => { phone.updateMatrixWorld(); const y = (1 - (330 + (EV[i][2] + EV[i][3] / 2 - 8) * 128) / 1620 - .5) * 15.2; return new THREE.Vector3(.5, y, .55).applyMatrix4(phone.matrixWorld); };
phone.updateMatrix(); scene.updateMatrixWorld();
cards.forEach((g) => {
  const a = g.page.clone(), b = phoneSlot(g.i), m = a.clone().lerp(b, .5); m.y = 11.5 + g.i * .5; m.z -= 1;
  g.curve = new THREE.QuadraticBezierCurve3(a, m, b); const pts = g.curve.getPoints(60); if (g.fromPhone) pts.reverse();
  g.trail = ribbon(pts, g.fromPhone ? BLUE : GOLD, { radius: .035, heat: 2.6, segments: 200 }); kal.add(g.trail);
});

// ================================================================ 5 · the consultant's scale
const kons = world(T.kons - .1, T.karta + .5);
const RC = [742, 979], AX = [[0, -75], [71.5, -23.2], [43.5, 60], [-43.5, 60], [-71.5, -23.2]], NOW = [2, 3, 1.3, 2.8, 2.4], GOAL = [4, 4, 2.8, 3.3, 4.5];
const spotR = (i, v, h = 0) => at(RC[0] + AX[i][0] * v, RC[1] + AX[i][1] * v, h);
// The page without the marks of its example: what the pen puts back
const radarBlank = canvas(PW, PH, (g) => { g.drawImage(IMG.radar, 0, 0, PW, PH); const d = g.getImageData(0, 560, PW, 800); for (let i = 0; i < d.data.length; i += 4) if (d.data[i + 2] - d.data[i] > 14) d.data[i] = d.data[i + 1] = d.data[i + 2] = 255; g.putImageData(d, 0, 560); });
NOW.forEach((v, i) => cross(101 + i * .72, RC[0] + AX[i][0] * v, RC[1] + AX[i][1] * v, 19, { w: 6, color: "#1a2a8a", until: 1e9 }));
const numbers = NOW.map((v, i) => { const m = sign(v.toFixed(1).replace(".", ","), { size: 1.05, back: "#5b9bff", color: "#fff", face: "Barlow Semi Condensed", bold: 800 }); kons.add(m); return m; });
const goals = GOAL.map((v, i) => { const m = sign(v.toFixed(1).replace(".", ","), { size: 1.05, face: "Barlow Semi Condensed", bold: 800 }); kons.add(m); return m; });
const gaps = NOW.map((v, i) => { const m = sign(`+${(GOAL[i] - v).toFixed(1).replace(".", ",")}`, { size: 1.05, back: "#ff8a3c", face: "Barlow Semi Condensed", bold: 800 }); kons.add(m); return m; });
const poly = (vals, color, op) => {
  const s = new THREE.Shape(vals.map((v, i) => { const p = spotR(i, v); return new THREE.Vector2(p.x, -p.z); })), g = new THREE.Group();
  const body = mesh(new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }), new THREE.MeshPhysicalMaterial({ color, transparent: true, opacity: op, roughness: .12, clearcoat: 1, side: THREE.DoubleSide, depthWrite: false, emissive: color, emissiveIntensity: .35 }), g, false); body.rotation.x = -Math.PI / 2;
  const top = ribbon([...vals, vals[0]].map((v, i) => spotR(i % 5, v, 0)), color, { radius: .06, heat: 3, smooth: false, segments: 300 }); g.add(top); g.top = top; g.body = body; kons.add(g); return g;
};
const nowG = poly(NOW, BLUE, .42), goalG = poly(GOAL, GOLD, .13);

// ================================================================ 6 · the map
const karta = world(T.karta - .1, 132);
const M = D.karta, SQ = [M.square[0], M.square[1]], SP = at(...SQ);
const EXAG = 2.3 * M.metre * CM, CITY1 = 113.9, CITY2 = 125.6;
const clay = new THREE.MeshStandardMaterial({ color: "#e9e6df", roughness: .82 }), hit = new THREE.MeshStandardMaterial({ color: "#ff5a3c", roughness: .6, emissive: "#ff3a1c", emissiveIntensity: .9 });
const houses = M.houses.map((h) => {
  const s = new THREE.Shape(h.p[0].map(([x, y]) => { const p = at(x, y); return new THREE.Vector2(p.x, -p.z); }));
  for (const q of h.p.slice(1)) if (q.length > 3) s.holes.push(new THREE.Path(q.map(([x, y]) => { const p = at(x, y); return new THREE.Vector2(p.x, -p.z); })));
  const g = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); g.rotateX(-Math.PI / 2);
  const cx = h.p[0].reduce((a, p) => a + p[0], 0) / h.p[0].length, cy = h.p[0].reduce((a, p) => a + p[1], 0) / h.p[0].length;
  const m = mesh(g, clay, karta); m.h = h.h * EXAG; m.d = Math.hypot(cx - SQ[0], cy - SQ[1]) / 1000; m.c = [cx, cy]; return m;
});
const brf = houses.reduce((a, m) => (m.d < a.d ? m : a));
// A drop of water over the house that has none
const dropGeo = new THREE.LatheGeometry(Array.from({ length: 41 }, (_, i) => { const f = i / 40, a = f * Math.PI; return new THREE.Vector2(Math.sin(a) * Math.pow(Math.sin(a / 2), 1.5) * 1.1, Math.cos(a) * 1.5); }), 64);
const dropM = new THREE.MeshPhysicalMaterial({ color: "#2f7fe6", roughness: .04, clearcoat: 1, transparent: true, opacity: .88, envMapIntensity: 2.6, emissive: "#1b57b8", emissiveIntensity: .5 });
const drop = mesh(dropGeo, dropM, karta), dropAt = SP.clone().add(new THREE.Vector3(0, 3.4, 0));
const dropBurst = burst(dropAt, "#5aa8ff", 420, 5.5, .11); karta.add(dropBurst);
const noWater = sign("Vattnet är slut", { size: .66, back: "#d8432c", color: "#fff" }); karta.add(noWater);
const Q = 32;
line(120.7, 122.2, [[SQ[0] - Q, SQ[1] - Q], [SQ[0] + Q, SQ[1] - Q], [SQ[0] + Q, SQ[1] + Q], [SQ[0] - Q, SQ[1] + Q], [SQ[0] - Q, SQ[1] - Q]], { w: 6.5 });
write(122.6, 124.4, "V1 !!!", SQ[0] + 56, SQ[1] + 22, { size: 82 });
const alarm = [0, 1, 2].map(() => ring(karta, "#ff4a2e", 3));
const way = (k, h) => M.ways[k].väg.map(([x, y]) => at(x, y, h));
const wMat = ribbon(way("mat", .32), GOLD, { radius: .1, heat: 3.4, smooth: false, segments: 300 }); karta.add(wMat);
const pin = (p, color) => { const g = new THREE.Group(); const m = new THREE.MeshPhysicalMaterial({ color, roughness: .2, clearcoat: 1, emissive: color, emissiveIntensity: .35 }); mesh(new THREE.SphereGeometry(.62, 40, 28), m, g).position.y = 2.3; const c = mesh(new THREE.ConeGeometry(.5, 1.9, 40), m, g); c.position.y = .98; c.rotation.x = Math.PI; mesh(new THREE.SphereGeometry(.25, 24, 16), new THREE.MeshStandardMaterial({ color: "#fff" }), g).position.set(0, 2.4, .48); g.position.copy(p); karta.add(g); return g; };
const pMat = pin(at(...M.ways.mat.at, .1), "#FFD633");
const sMat = sign("Coop Rådhuset · 95 m · 1 min", { size: .56 }); karta.add(sMat);


// ================================================================ 7 · the head
const konst = world(T.konst - .1, T.bered + .5);
// Eight areas, one subject of each: the card steps between the angles that are ready to choose
const areas = D.konst.omraden.map((q, i) => {
  const g = new THREE.Group(), w = 5.5, h = w * 940 / 1000;
  mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g);
  g.maps = q.vinklar.map((_, k) => texture(canvas(1000, 940, (x) => {
    x.fillStyle = "#fff"; x.fillRect(0, 0, 1000, 940); x.drawImage(IMG[`omrade-${i}-${k}`], 0, 145); x.fillStyle = "#1F56C8"; x.fillRect(0, 0, 1000, 136);
    x.fillStyle = "#fff"; x.textBaseline = "middle"; x.font = '800 96px "Barlow Semi Condensed"'; x.fillText(q.namn.toUpperCase(), 40, 74);
    q.vinklar.forEach((v, n) => { const on = n === k, X = 40 + n * 235; x.fillStyle = on ? "#FFD633" : "#e6ebf4"; x.beginPath(); x.roundRect(X, 806, 215, 100, 20); x.fill(); x.fillStyle = on ? "#0F2240" : "#7a879c"; x.font = '700 62px "Inter"'; x.textAlign = "center"; x.fillText(v + "°", X + 108, 860); x.textAlign = "left"; });
  })));
  g.face = mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: g.maps[0], color: hot("#fff", .88) }), g, false); g.face.position.z = .056;
  g.x = (i % 4 - 1.5) * 5.95 + 5.9; g.y = 12.7 - Math.floor(i / 4) * 5.75; g.a = 139.3 + i * .13; konst.add(g); return g;
});
const STEPS = [142.2, 143.9, 145.6];   // when the next angle is chosen

// ================================================================ 8 · the binder and the model
const bered = world(T.bered - .1, T.sig + .5);
const DAYS = [["El", 2.5], ["Värme", 7], ["Vatten", 22.6], ["Mat", 11.3], ["Medicin", 8.2]];
const bars = D.bars.map(([x0, y0, x1, y1], i) => {
  const c = i === 0 ? "#ff6a3c" : "#5b9bff", m = mesh(new RoundedBoxGeometry((x1 - x0) * CM, 1, (y1 - y0) * CM, 3, .04), new THREE.MeshPhysicalMaterial({ color: c, roughness: .22, clearcoat: 1, emissive: c, emissiveIntensity: i ? .22 : .5 }), bered);
  const p = at((x0 + x1) / 2, (y0 + y1) / 2); m.position.copy(p); m.full = i ? .55 : .8; m.s = sign(`${DAYS[i][0]} ${String(DAYS[i][1]).replace(".", ",")} dygn`, { size: .5, back: i ? "#eaf1fb" : "#ff6a3c", color: i ? "#0F2240" : "#fff" }); bered.add(m.s); m.e = at(x1, (y0 + y1) / 2); return m;
});
const fan = ["beredskap-b2", "beredskap-b3", "beredskap-b4"].map((n) => pageCard(n, bered, 8.4));

const sig = world(T.sig - .1, T.final + .6);
const sigTex = texture(IMG.sigurd), ROWH = (y) => { const k = Math.floor((y - 120) / 230); return 1 + (5 - Math.max(0, Math.min(5, k))) * .85; };
const tiles = D.boxes.map(([x0, y0, x1, y1], i) => {
  const g = new THREE.BoxGeometry((x1 - x0) * CM, .16, (y1 - y0) * CM), u = g.attributes.uv; for (let k = 8; k < 12; k++) u.setXY(k, mix(x0, x1, u.getX(k)) / PW, 1 - mix(y1, y0, u.getY(k)) / PH);
  const side = new THREE.MeshPhysicalMaterial({ color: "#2f66c4", roughness: .25, clearcoat: 1, emissive: "#2f66c4", emissiveIntensity: .5 }), top = new THREE.MeshPhysicalMaterial({ map: sigTex, color: "#f6f8fc", roughness: .35, clearcoat: .6 });
  const m = mesh(g, [side, side, top, side, side, side], sig); m.position.copy(at((x0 + x1) / 2, (y0 + y1) / 2)); m.h = ROWH((y0 + y1) / 2); m.d = (y0 / PH) * .8 + (x0 / PW) * .5; return m;
});
const links = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: hot("#7fb2ff", 1.8), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })); sig.add(links);
const linkPos = new Float32Array(D.lines.length * 6); links.geometry.setAttribute("position", new THREE.BufferAttribute(linkPos, 3)); links.frustumCulled = false;
const beads = D.lines.filter((_, i) => i % 2 === 0).map((l) => { const m = mesh(new THREE.SphereGeometry(.075, 12, 8), glow(GOLD, 4), sig, false); m.l = l; return m; });

// ================================================================ ways in: contents to choose from, methods, tabs and layers
// A piece of the page lifted off it; page() leaves its place white meanwhile
const lift = ([x0, y0, x1, y1], parent, map, color = GOLD) => {
  const w = (x1 - x0) * CM, d = (y1 - y0) * CM, g = new THREE.BoxGeometry(w, .14, d), u = g.attributes.uv, o = new THREE.Group(); for (let k = 8; k < 12; k++) u.setXY(k, mix(x0, x1, u.getX(k)) / PW, 1 - mix(y1, y0, u.getY(k)) / PH);
  const side = new THREE.MeshPhysicalMaterial({ color: "#3b6fc9", roughness: .3, clearcoat: 1 }), top = new THREE.MeshPhysicalMaterial({ map, color: "#f6f8fc", roughness: .5, clearcoat: .4 });
  o.top = top; o.rect = [x0, y0, x1 - x0, y1 - y0]; mesh(g, [side, side, top, side, side, side], o); o.edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w + .05, .17, d + .05)), new THREE.LineBasicMaterial({ color: hot(color, 3), transparent: true })); o.add(o.edge);
  o.home = at((x0 + x1) / 2, (y0 + y1) / 2); o.mid = [(x0 + x1) / 2, (y0 + y1) / 2]; o.up = (h, lit = 0) => { o.visible = h > .004; o.position.copy(o.home); o.position.y = h; o.edge.material.opacity = lit; o.edge.visible = lit > .01; }; parent.add(o); return o;
};
const CLEAR = { w: 1, color: "rgba(0,0,0,0)", raw: true }, tap = (a, [x, y]) => line(a, a + .16, [[x, y], [x + 2, y]], CLEAR);

const skola0 = world(599.9, 609), partTex = texture(IMG["innehall-skola"]), partRows = D.innehall.skola.map((q) => lift(q, skola0, partTex)), PICK = [0, 3, 4, 6];   // the parts chosen
const tapRing = ring(skola0, GOLD, 4); tap(607.3, partRows[0].mid);

// The curriculum: nine years as steps, and what year 4 holds
const plan = world(739.9, 749), planSign = sign("Läroplanen Lgr22", { size: 1.05, face: "Barlow Semi Condensed", bold: 800 }); plan.add(planSign);
const steps = Array.from({ length: 9 }, (_, i) => {
  const g = new THREE.Group(), h = 1 + i * .42, m = new THREE.MeshPhysicalMaterial({ color: "#2f62b8", roughness: .3, clearcoat: 1, emissive: "#FFD633", emissiveIntensity: 0 }), b = mesh(new RoundedBoxGeometry(1.62, 1, 4.6, 3, .06), m, g); b.scale.y = h; b.position.y = h / 2;
  g.position.set((i - 4) * 1.72, 0, 1.5); g.m = m; g.h = h; g.no = sign(String(i + 1), { size: 1.5, back: "", color: "#fff", face: "Barlow Semi Condensed", bold: 800 }); g.no.position.set(0, h + .8, 1.4); g.add(g.no); plan.add(g); g.a = 740.4 + i * .13; return g;
});
const SUBJECTS = [["Geografi", "#2e9e6b", ["Sveriges landskap", "Städer på kartan", "Namn och läge"]], ["Matematik", "#1F56C8", ["Gånger och delat", "Bråk av ett antal", "Omkrets"]], ["Svenska", "#d9622b", ["Verb och tempus", "Stavning", "Skiljetecken"]], ["Engelska", "#7a4fc4", ["Tid och väder", "Skola och fritid", "Glosor"]]].map(([name, color, rows], i) => {
  const g = new THREE.Group(), w = 6.4, h = 4.7, c = canvas(1024, 752, (x) => {
    x.fillStyle = "#fff"; x.fillRect(0, 0, 1024, 752); x.fillStyle = color; x.fillRect(0, 0, 1024, 190); x.fillStyle = "#fff"; x.textBaseline = "middle"; x.font = '800 118px "Barlow Semi Condensed"'; x.fillText(name.toUpperCase(), 54, 104);
    rows.forEach((q, k) => { x.fillStyle = color; x.fillRect(56, 268 + k * 156, 44, 44); x.fillStyle = "#0F2240"; x.font = '600 76px "Inter"'; x.fillText(q, 134, 294 + k * 156); });
  });
  mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g); mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture(c), color: hot("#fff", .9) }), g, false).position.z = .056;
  g.x = (i - 1.5) * 7.1 + 1.5; g.a = 743.5 + i * .4; plan.add(g); return g;
});

// Geography: a riddle, the map to fill in, and all 25 landskap
const geo = world(749.9, 768), LAND = D.innehall.landskap, GMAP = flip(754.3), LIFT0 = 759.2, FACIT = 762.7, SIDES = { Götaland: ["#ffd633", 0], Svealand: ["#ff9a5c", .75], Norrland: ["#8fd0ff", 1.5] };
{ const [x0, y0, x1, y1] = D.innehall.gata; line(752.2, 752.5, [[x0 + 8, y0 + 8], [x1 - 8, y1 - 8]], { w: 7, until: GMAP }); line(752.65, 752.95, [[x1 - 6, y0 + 6], [x0 + 8, y1 - 8]], { w: 7, until: GMAP }); }
[["Lappland", -75, 10], ["Dalarna", -80, 15], ["Småland", -75, 25]].forEach(([n, dx, dy], i) => { const [x, y] = LAND.find((q) => q.n === n).a; write(755.2 + i * 1.3, 756.2 + i * 1.3, n, x + dx, y + dy, { size: 66 }); });
const lands = LAND.map((q) => {
  const g = new THREE.Group(), [color, wait] = SIDES[q.d], m = new THREE.MeshPhysicalMaterial({ color, roughness: .45, clearcoat: .5 }), rim = new THREE.LineBasicMaterial({ color: "#20345c" });
  q.r.forEach((ring3) => { const pts = ring3.map(([x, y]) => at(x, y)), s = new THREE.Shape(pts.map((v) => new THREE.Vector2(v.x, -v.z))), e = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); e.rotateX(-Math.PI / 2); mesh(e, m, g); g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([...pts, pts[0]].map((v) => new THREE.Vector3(v.x, 1.004, v.z))), rim)); });
  geo.add(g); g.a = LIFT0 + wait + (1700 - q.a[1]) / 1700 * .5; return g;
});
const geoInk = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ map: texture(canvas(PW, PH, (g) => g.drawImage(IMG["geo-layer"], 0, 0))), color: "#0b2a6b", transparent: true, depthWrite: false }), geo, false));
const parts3 = [["Götaland · 10", "#ffd633", 1430], ["Svealand · 6", "#ff9a5c", 1020], ["Norrland · 9", "#8fd0ff", 560]].map(([n, back, y], i) => { const m = sign(n, { size: 1.05, back }); m.position.copy(at(1290, y)); m.position.y = 2; m.a = LIFT0 + .3 + i * .7; geo.add(m); return m; }), tapRing4 = ring(geo, GOLD, 4);

const kons0 = world(619.9, 634), methodTex = texture(IMG["innehall-metoder"]), methodRows = D.innehall.metoder.map((q) => lift(q, kons0, methodTex)), tapRing2 = ring(kons0, GOLD, 4);
const TOOLS = [["Prioritering", 9, "Måste: A och C"], ["Fokus", 10, "Snabb vinst: A"], ["Referenser", 5, "78 %, målet är 90"], ["Bedömningar", 13, "Varmast: 11"], ["Betyg", 3, "2 av 5"]].map(([name, n, value], i) => {
  const g = new THREE.Group(), w = 6.1, h = w * 996 / 1290; mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g); mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture(IMG[`metod-${i}`]), color: hot("#fff", .9) }), g, false).position.z = .056;
  kons0.add(g); g.tag = sign(name, { size: .95, face: "Barlow Semi Condensed", bold: 800 }); g.val = sign(value, { size: .62, back: "#5b9bff", color: "#fff" }); kons0.add(g.tag, g.val); g.row = methodRows[n]; g.a = 622.3 + i * .85; g.x = (i - 2) * 6.6 + 1.7; return g;
});
tap(631.9, methodRows[11].mid);

// What Sigurd is: a whole organisation as nodes and relations; then one small part of it, documented,
// shown in three ways and changed. Names, relations and statuses are those of the made-up Kommun-demo.
const vad = world(899.9, 921.2), VDX = -5.3, VZ = -3, KIND = { v: ["#ffd633", "Verksamhet"], a: ["#5b9bff", "System"], t: ["#6fcf97", "Teknik"] };
vad.position.x = VDX;
const VN = [ // name, kind, what it is; its place in the network, the hierarchy and the catalogue
  ["Invånare", "v", "Aktör", [2.2, 14.6, -1]], ["Bygglov", "v", "Tjänst", [8.6, 15.6, 0]], ["Handlägga bygglov", "v", "Process", [15.4, 14.2, .8]],
  ["E-tjänst: Ansök om bygglov", "a", "Applikationstjänst", [10.4, 11, 1.4]], ["Bygglovs- och tillsynssystem", "a", "System", [17.2, 7.8, 0]], ["E-tjänsteplattform", "a", "System", [6.2, 7.4, .6]], ["Drift och hosting", "t", "Teknisk tjänst", [12.2, 3.9, -.6]],
  ["Ny e-tjänsteplattform", "a", "System", [1.4, 10.8, 1.2]],
].map(([name, kind, type, net], i) => {
  const [color] = KIND[kind], w = 6, h = 2.1, g = new THREE.Group(), c = canvas(960, 336, (x) => {
    x.fillStyle = "#f7f9fd"; x.fillRect(0, 0, 960, 336); x.fillStyle = color; x.fillRect(0, 0, 34, 336); x.fillStyle = "#0F2240"; let px = 76; do { x.font = `700 ${px}px "Inter"`; px -= 3; } while (x.measureText(name).width > 860); x.fillText(name, 68, 158); x.font = '500 54px "Inter"'; x.fillStyle = "#5a6b85"; x.fillText(type, 68, 250);
  });
  g.box = mesh(new RoundedBoxGeometry(w + .16, h + .16, .3, 3, .08), new THREE.MeshPhysicalMaterial({ color, roughness: .3, clearcoat: 1, emissive: color, emissiveIntensity: .35 }), g);
  g.front = mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture(c), color: hot("#fff", .9) }), g, false); g.front.position.z = .16;
  g.net = new THREE.Vector3(net[0] + 1.6, net[1] - .6, VZ + net[2]); const row = [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1], [2, 1], [1, 2]][i] || [0, 0];
  g.hier = new THREE.Vector3(3.6 + row[0] * 6.7, 14.1 - row[1] * 4.9, VZ + .3); g.kat = new THREE.Vector3(3.6, 14.4 - i * 1.72, VZ + .3); g.a = i < 7 ? 904.3 + [3, 2, 0, 1, 4, 5, 6][i] * .38 : 915.7; vad.add(g); return g;
});
const VL = [[2, 1], [1, 0], [3, 2], [4, 3], [5, 3], [6, 4], [6, 5], [7, 3]].map(([a, b]) => { const m = mesh(new THREE.CylinderGeometry(.05, .05, 1, 8), glow("#9cc4ff", 1.5), vad, false); m.ends = [VN[a], VN[b]]; m.a = Math.max(VN[a].a, VN[b].a) + .3; return m; });
const VPATH = [[5, 3], [3, 2], [2, 1], [1, 0]].map(([a, b], i) => { const m = mesh(new THREE.SphereGeometry(.2, 16, 12), glow("#ff8a3c", 4), vad, false); m.ends = [VN[a], VN[b]]; m.a = 914.5 + i * .27; return m; });
const VBOX = ["v", "a", "t"].map((k, i) => { const g = new THREE.Group(), w = 20.6, h = 4.3; g.add(new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(w, h)), new THREE.LineBasicMaterial({ color: hot(KIND[k][0], 1.6), transparent: true }))); g.pane = mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: KIND[k][0], transparent: true, opacity: .12, depthWrite: false }), g, false); g.position.set(10.3, 14.35 - i * 4.9, VZ - .3); g.tag = sign(KIND[k][1], { size: .7, back: KIND[k][0] }); vad.add(g, g.tag); g.tag.position.set(1.6, 16.5 - i * 4.9, VZ + .4); return g; });
const VSTAT = ["–", "–", "–", "–", "I drift", "Pågår / ses över", "–"], VTYPE = ["Aktör", "Tjänst", "Process", "Applikationstjänst", "System", "System", "Teknisk tjänst"];
const vtab = mesh(new THREE.PlaneGeometry(20.6, 13.8), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, map: texture(canvas(2060, 1380, (x) => {
  x.fillStyle = "rgba(247,249,253,.96)"; x.fillRect(0, 0, 2060, 1380); x.fillStyle = "#1F4E8C"; x.fillRect(0, 0, 2060, 130); x.fillStyle = "#fff"; x.font = '700 58px "Inter"'; [["Namn", 60], ["Typ", 760], ["Status", 1420]].forEach(([q, u]) => x.fillText(q, u, 86));
  VTYPE.forEach((q, i) => { const y = 218 + i * 172; x.fillStyle = "#0F2240"; x.font = '500 54px "Inter"'; x.fillText(q, 760, y + 18); x.fillText(VSTAT[i], 1420, y + 18); x.fillStyle = "#c9d6ea"; x.fillRect(40, y + 84, 1980, 3); });
})) }), vad, false); vtab.position.set(10.3, 9.65, VZ - .1);
const VWAY = ["Nätverk", "Hierarki", "Katalog"].map((n) => { const m = sign(n, { size: 1.5, face: "Barlow Semi Condensed", bold: 800 }); vad.add(m); return m; });
const vCount = sign("582 noder · 1 133 relationer", { size: 1 }), vStat = [["Ses över", "#ff8a3c", "#0F2240"], ["Avvecklas", "#d64545", "#fff"], ["Planerad", "#eaf1fb", "#0F2240"]].map(([n, back, color]) => sign(n, { size: .85, back, color })), vRound = [1, 2, 3].map((i) => sign(`Varv ${i}`, { size: 1.5, back: "#1F56C8", color: "#fff", face: "Barlow Semi Condensed", bold: 800 })); vad.add(vCount, ...vStat, ...vRound);
const VM = 582, cloud = new THREE.InstancedMesh(new RoundedBoxGeometry(.36, .2, .08, 1, .02), new THREE.MeshBasicMaterial({ transparent: true }), VM); cloud.frustumCulled = false; vad.add(cloud);
const cloudPts = (() => { const q = rng(582), out = []; for (let i = 0; i < VM; i++) { const k = i % 14, a = k / 14 * Math.PI * 2, c = [Math.cos(a) * 6.2 * (k % 2 ? 1 : .55), Math.sin(a * 2 + 1) * 3.2, Math.sin(a) * 5 * (k % 2 ? 1 : .55)], u = q() * 6.283, v = Math.acos(2 * q() - 1), R = 2.7 * Math.cbrt(q()); out.push(new THREE.Vector3(c[0] + R * Math.sin(v) * Math.cos(u), c[1] + R * Math.cos(v), c[2] + R * Math.sin(v) * Math.sin(u))); cloud.setColorAt(i, hot(i % 14 < 7 ? "#ffd633" : i % 14 < 12 ? "#5b9bff" : "#6fcf97", 1.25)); } return out; })();
const webPairs = (() => { const q = rng(1133), out = []; for (let i = 0; i < 1133; i++) { const a = i % VM; out.push([a, q() < .82 ? (a + 14 * (1 + Math.floor(q() * 6))) % VM : Math.floor(q() * VM)]); } return out; })();
const web = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: hot("#6ea4ff", .8), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })); web.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(1133 * 6), 3)); web.frustumCulled = false; vad.add(web);
const vRing = ring(vad, "#ff8a3c", 4), vLand = ring(vad, GOLD, 4), M4 = new THREE.Matrix4(), Q4 = new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0);
const VHIER = 910, VKAT = 911.7, VBACK = 913.3, VSINK = 918.1, VLANDED = flip(919.1);

const sig0 = world(639.9, 657), tabTex = [0, 1, 2, 3, 4, 5].map((i) => texture(IMG[`sig-${i}`])), tabs = D.innehall.flikar.map((q) => lift(q, sig0, tabTex[0])), NAV = [640, 641.5, 642.6, 643.7, 644.8, 645.9]; NAV.slice(1).forEach(flip); const MODEL = flip(647.2);
const tabRing = ring(sig0, GOLD, 4), tabSigns = ["Start", "14 vyer", "59 typer", "582 noder, A–Ö", "Taggar", "Status"].map((n) => { const m = sign(n, { size: .8 }); sig0.add(m); return m; });
const boxNear = (x, y) => D.boxes.reduce((a, b) => (Math.hypot((b[0] + b[2]) / 2 - x, (b[1] + b[3]) / 2 - y) < Math.hypot((a[0] + a[2]) / 2 - x, (a[1] + a[3]) / 2 - y) ? b : a));
const oval = (g, b) => { g.beginPath(); for (let i = 0; i <= 60; i++) { const a = i / 60 * 6.7 - 2, k = 1 + i / 60 * .06; g.lineTo((b[0] + b[2]) / 2 + Math.cos(a) * ((b[2] - b[0]) / 2 + 22) * k, (b[1] + b[3]) / 2 + Math.sin(a) * ((b[3] - b[1]) / 2 + 20) * k); } g.stroke(); };
const USES = [["Granskning", "#ff8a3c", "Rätt ägare?", 1500, (g) => oval(g, boxNear(257, 783))], ["Workshop", "#ffd633", "Slå ihop dem?", 1500, (g) => { const a = boxNear(257, 1115), b = boxNear(508, 1115); oval(g, [a[0], a[1], b[2], b[3]]); }], ["Beslut", "#6ea4ff", "Klart 14/12", 1500, (g) => { for (const y of [860, 945, 1030]) { const b = boxNear(775, y); g.beginPath(); g.moveTo(b[2] - 62, b[1] + 34); g.lineTo(b[2] - 36, b[3] - 8); g.lineTo(b[2] + 22, b[1] - 22); g.stroke(); } }]].map(([name, color, text, y, draw], i) => {
  const c = canvas(PW, PH, (g) => { g.strokeStyle = g.fillStyle = "#fff"; g.lineWidth = 11; g.lineCap = g.lineJoin = "round"; draw(g); g.font = "700 140px Caveat"; g.fillText(text, 720, y); }), g = new THREE.Group(); sig0.add(g);
  g.pane = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }), g, false)); g.ink = flat(mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ map: texture(c), color: new THREE.Color(color).lerp(new THREE.Color("#000"), .12), transparent: true, side: THREE.DoubleSide, depthWrite: false }), g, false)); g.ink.position.y = .02;
  g.edge = flat(new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(SW, SH)), new THREE.LineBasicMaterial({ color: hot(color, 2.4), transparent: true }))); g.add(g.edge); g.tag = sign(name, { size: .85, back: color }); sig0.add(g.tag); g.solo = [652 + i * 1.05, 653.05 + i * 1.05]; return g;
});


// ================================================================ 9 · everything, with one pen
const final = world(T.final - .1, 181);
const orbit = ["face-kontur", "laxa-right", "bastu-r03", "kalender-r02", "radar", "karta", "huvud-vinklar", "beredskap", "sigurd"].map((n) => pageCard(n, final, 7));
const SUCK = 171.4, BANG = 172.7;
const halo = burst(new THREE.Vector3(0, .4, 0), GOLD, 1400, 24, .13), halo2 = burst(new THREE.Vector3(.3, .5, .2), BLUE, 900, 18, .11); final.add(halo, halo2);
const waves = [ring(final, GOLD, 4), ring(final, BLUE, 3), ring(final, GOLD, 3)];

// ================================================================ the art books: a head from 25 sides, faces, and more
const konst2 = world(719.9, 738.5), OPEN = flip(724.6), vinklarTex = texture(IMG["huvud-vinklar"]), tapRing3 = ring(konst2, GOLD, 4);
const cells = D.konst.vinklar.map((q, i) => { const o = lift(q, konst2, vinklarTex); o.a = 720.5 + (i % 5) * .1 + Math.floor(i / 5) * .16; return o; }), CELL = cells[11];
tap(724, CELL.mid);
// A cap, drawn with the pen: the crown of the head is erased first, then stroke by stroke
{
  const smooth = (pts, n = 60) => new THREE.CatmullRomCurve3(pts.map(([x, y]) => new THREE.Vector3(x, y, 0)), false, "centripetal").getPoints(n).map((v) => [v.x, v.y]);
  const crown = smooth([[284, 580], [270, 470], [296, 350], [372, 240], [490, 172], [640, 150], [790, 172], [915, 240], [1005, 340], [1052, 446]], 90);
  const band = smooth([[284, 580], [420, 530], [570, 502], [700, 492], [860, 474], [1052, 446]]);
  const brim = smooth([[700, 492], [770, 540], [890, 578], [1030, 590], [1150, 572], [1206, 534], [1180, 492], [1120, 462], [1052, 446]], 80);
  const seam = smooth([[752, 508], [850, 545], [1000, 560], [1110, 546], [1160, 520]]), panel = smooth([[650, 152], [742, 230], [806, 340], [836, 474]]), back = smooth([[630, 152], [520, 236], [452, 360], [430, 526]]);
  const area = new Path2D(); [...crown, ...brim.slice().reverse()].forEach((q, n) => area[n ? "lineTo" : "moveTo"](...q)); [...band].forEach((q) => area.lineTo(...q)); area.closePath();
  const rub = smooth([[300, 480], [420, 250], [470, 480], [620, 190], [680, 470], [820, 210], [880, 460], [980, 330], [1040, 520], [860, 530], [1150, 540]], 90);
  ALL.push({ a: 724.95, b: 725.45, until: 1e9, tip: (f) => rub[Math.min(rub.length - 1, Math.floor(f * (rub.length - 1)))], draw: (g, f) => {
    g.save(); g.strokeStyle = "#fff"; g.lineJoin = g.lineCap = "round"; g.clip(area); g.lineWidth = 210; g.beginPath(); rub.slice(0, Math.max(2, Math.ceil(f * rub.length))).forEach((q) => g.lineTo(...q)); g.stroke();
    if (f === 1) { g.fillStyle = "#fff"; g.fill(area); } g.restore();
  } });
  const o = { w: 6.5, raw: true }, thin = { w: 3.6, raw: true };
  line(725.6, 726.2, crown, o); line(726.3, 726.56, band, o); line(726.66, 727.06, brim, o);
  line(727.14, 727.3, seam, thin); line(727.38, 727.52, panel, thin); line(727.6, 727.74, back, thin);
  line(727.8, 727.9, smooth([[604, 150], [618, 134], [650, 131], [668, 150]], 16), o);
}
// Eight faces
const artCards = Array.from({ length: 8 }, (_, i) => {
  const g = new THREE.Group(), w = 4.9, h = w * 1.25; konst2.add(g); mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g);
  const t = texture(IMG[`ansikte-${i}`]); mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshPhysicalMaterial({ map: t, color: "#f1efe9", emissive: "#fff", emissiveMap: t, emissiveIntensity: .42, roughness: .8 }), g, false).position.z = .056;
  const c = i % 4, row = Math.floor(i / 4); g.to = new THREE.Vector3((c - 1.5) * 5.6 + 6.4, 12.9 - row * 6.7, -3); g.a = 728.5 + c * .12 + row * .2; return g;
});

// ================================================================ preparedness: articles, stock-taking, needs, who can help
const forrad = world(769.9, 789.5), PPT = PW / 447.292, inPt = (q) => q.map((v) => v * PPT), INV = flip(777.4), NEED = flip(781.6), MATCH = flip(785.3), PENBLUE = "#1F56C8";
const wares = D.artiklar.map(([name, code], i) => {
  const g = new THREE.Group(), w = 5.2, h = w * 1.18, c = i % 4, row = Math.floor(i / 4), face = canvas(800, 944, (x) => {
    x.fillStyle = "#fff"; x.fillRect(0, 0, 800, 944); x.drawImage(IMG[`artikel-${i}`], 20, 60, 760, 570); x.fillStyle = "#0F2240"; x.textBaseline = "middle"; let size = 84; do x.font = `800 ${size}px "Barlow Semi Condensed"`; while (x.measureText(name).width > 700 && size-- > 40);
    x.fillText(name, 50, 748); x.fillStyle = "#1F56C8"; x.font = '700 50px "Inter"'; x.fillText(code, 50, 846);
  });
  mesh(new RoundedBoxGeometry(w + .2, h + .2, .1, 3, .04), new THREE.MeshPhysicalMaterial({ color: "#cfd6e0", roughness: .4, clearcoat: .5 }), g); mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture(face), color: hot("#fff", .88) }), g, false).position.z = .056;
  g.to = new THREE.Vector3((c - 1.5) * 5.8 + 6.2, 13 - row * 6.9, -3); g.a = 770.3 + c * .13 + row * .24; forrad.add(g); return g;
});
const tickBox = (a, box, until) => { const [x0, y0, x1, y1] = inPt(box); line(a, a + .26, [[x0 + 8, y0 + 8], [x1 - 8, y1 - 8]], { w: 7, color: PENBLUE, until }); line(a + .38, a + .64, [[x1 - 7, y0 + 7], [x0 + 8, y1 - 8]], { w: 7, color: PENBLUE, until }); return at((x0 + x1) / 2, (y0 + y1) / 2); };
write(774.9, 775.3, "2", 58 * PPT, 290 * PPT, { size: 84, color: PENBLUE, until: INV }); write(775.7, 776.2, "4", 107 * PPT, 290 * PPT, { size: 84, color: PENBLUE, until: INV });
const lacks = sign("Fattas: 2", { size: .8 }); forrad.add(lacks); lacks.position.copy(at(182 * PPT, 283 * PPT)).setY(.9);
const okAt = tickBox(779.1, [62, 131, 78, 147], NEED), swapAt = tickBox(780.3, [305, 251, 321, 267], NEED), helpAt = tickBox(786.4, [64, 291, 80, 307], 1e9), tick = [okAt, swapAt, helpAt].map((_, i) => ring(forrad, i === 1 ? "#ff6a3c" : GOLD, 4));
const stock = [108, 168, 228].map((y) => lift(inPt([40, y, 404, y + 56]), forrad, texture(IMG.inventering), "#ff6a3c")), needs = [123, 199, 275, 351, 427].map((y, i) => lift(inPt([40, y, 404, y + 74]), forrad, texture(IMG.behov), i ? GOLD : "#ff6a3c"));
const urgency = ["Akut", "I dag", "I dag", "I morgon", "I morgon"].map((n, i) => { const m = sign(n, { size: .72, back: i ? "#FFD633" : "#ff6a3c", color: i ? "#0F2240" : "#fff" }); forrad.add(m); return m; }), helper = sign("Familjen Lodjur tar det · 1,5 km", { size: .72 }); forrad.add(helper); helper.position.copy(helpAt).add(new THREE.Vector3(5.4, 1.5, -.4));

// ================================================================ which page lies on the tablet
ALL.sort((a, b) => a.a - b.a);
function page(g, t, sg, time) {
  paper(g);
  const n = sg.name;
  if (n === "ink") {
    const from = FLY[0] + 1;
    if (t > from && t < ERASE[1]) { g.save(); g.beginPath(); g.rect(0, 0, PW, 112 + 1662 * P(t, from, FLY[1])); g.clip(); image(g, "face-kontur"); g.restore(); }
    if (t > ERASE[0] && t < ERASE[1]) { const f = eIO(P(t, ...ERASE)); g.save(); g.strokeStyle = "#fff"; g.lineWidth = 230; g.lineCap = g.lineJoin = "round"; g.beginPath(); for (let i = 0; i <= 60; i++) g.lineTo(...along(RUB, f * i / 60)); g.stroke(); g.restore(); }
    if (t >= ERASE[1] && t < SHRINK[0]) lay(g, FULL);
    if (t >= SHRINK[0] - .3 && t < SHRINK[1] + .3) chosen(g, shrinkAt(P(t, ...SHRINK)));
    if (t >= SHRINK[1]) lay(g, SMALL);
  }
  else if (n === "skola0") image(g, "innehall-skola");
  else if (n === "geo") image(g, t < GMAP ? "geo-fraga" : "geo-karta");
  else if (n === "konsult0") image(g, "innehall-metoder");
  else if (n === "sigvad") { if (t >= VLANDED) image(g, "sig-0"); }
  else if (n === "sigurd0") image(g, t >= MODEL ? "sigurd" : `sig-${NAV.filter((a) => t >= a).length - 1}`);
  if (n === "skola0" || n === "konsult0" || n === "sigurd0") {
    const [set, a, step, b] = n === "skola0" ? [partRows, 600.65, .1, 608.2] : n === "konsult0" ? [methodRows, 620.45, .06, 632.85] : [tabs, 640.45, .08, 647.2];
    g.fillStyle = "#fff"; set.forEach((o, i) => { if (t > a + i * step && t < b) g.fillRect(o.rect[0] - 3, o.rect[1] - 3, o.rect[2] + 6, o.rect[3] + 6); });
  }
  else if (n === "skola") image(g, t < MARK ? "laxa-blank" : t < RIGHT ? "laxa-marked" : "laxa-right");
  else if (n === "bygg") { if (t >= DRAWN) image(g, "bastu-r01"); }          // blank for the drawing by hand
  else if (n === "bygg2") image(g, t < R3 ? "bastu-r02" : "bastu-r03");
  else if (n === "bygg3") image(g, "bastu-r03");
  else if (n === "garage") { if (t >= GALT) image(g, t < GPICK ? "garage-alt" : t < GR2 ? "garage-r01" : "garage-r02"); }
  else if (n === "ops") image(g, "garage-r02");
  else if (n === "kalender") image(g, t < KR2 ? "kalender-r01" : "kalender-r02");
  else if (n === "konsult") g.drawImage(radarBlank, 0, 0);
  else if (n === "karta") image(g, "karta");
  else if (n === "konst") image(g, "huvud-vinklar");
  else if (n === "konst2") {
    image(g, t < OPEN ? "huvud-vinklar" : "huvud");
    g.fillStyle = "#fff"; if (t < OPEN) cells.forEach((o) => { if (t > o.a) g.fillRect(...o.rect); });
  }
  else if (n === "beredskap" || n === "sigurd") image(g, n);
  else if (n === "forrad") {
    image(g, t < INV ? "art-vatten" : t < NEED ? "inventering" : t < MATCH ? "behov" : "matchning");
    g.fillStyle = "#fff"; stock.forEach((o, i) => { if (t > 777.62 + i * .15 && t < 778.78) g.fillRect(...o.rect); }); needs.forEach((o, i) => { if (t > 781.82 + i * .16 && t < 785.18) g.fillRect(...o.rect); });
  }
  for (const k of ALL) if (k.a >= sg.from && k.a < sg.to && t >= k.a && t < k.until) k.draw(g, P(t, k.a, k.b));
  const f = Math.max(...FLIPS.map((x) => pulse(t, x + .03, .075)), ...SEG.slice(2, -1).map((x) => pulse(time, x.start + .03, .075)));
  if (f > .01) { g.fillStyle = `rgba(20,22,26,${f * .9})`; g.fillRect(0, 0, PW, PH); }
  S.screenTexture.needsUpdate = true;
}

// ================================================================ the camera
// [t, page x, page y, height, distance, azimuth°, elevation°, shift, aperture]; azimuth 0 looks from the reader's side.
const CAM = [
  [-21, 640, 900, 0, 25, -20, 50, .17, .45], [-20, 640, 900, 0, 25, -18, 50, .17, .45], [-15.4, 680, 900, .2, 27, 4, 44, .17, .4], [-13, 702, 900, 2.5, 40, 20, 30, .17, .25], [-9, 702, 900, 4, 47, 40, 28, .17, .2],
  [52, 780, 520, 0, 25, -2, 62, .17, .4],
  [54.4, 780, 520, 0, 25, 0, 62, .17, .4], [59, 800, 520, 0, 25, 8, 56, .17, .4], [62.4, 800, 540, .4, 27, 22, 40, .17, .35], [66, 800, 520, 2.2, 31, 30, 42, .17, .3], [68.4, 830, 520, 2.4, 28, 14, 46, .17, .3], [70.8, 800, 520, 4.4, 37, -12, 18, .17, .25], [72.8, 740, 520, 2.6, 28, -32, 34, .17, .3], [74.8, 690, 520, 2.6, 22, -46, 36, .17, .4], [77.4, 710, 520, 2.6, 24, -54, 34, .17, .35], [79.4, 760, 540, 1.5, 30, -40, 44, .17, .3],
  [84.6, 900, 880, .2, 20, -10, 48, .17, .5], [88.8, 930, 920, .2, 20, 2, 46, .17, .5], [91.4, 1260, 800, 5.2, 41, -8, 22, .14, .24], [95.6, 1240, 800, 5.2, 40, -2, 22, .14, .24], [97.6, 1000, 780, 2.4, 29, 4, 36, .12, .3], [99.6, 940, 780, 1, 25, 6, 44, .17, .3],
  [101.4, 742, 960, 0, 23, -8, 52, .17, .4], [104.8, 742, 960, .4, 23, 8, 48, .17, .4], [108, 742, 960, 1.8, 26, 34, 28, .17, .3], [112.4, 742, 960, 1.6, 27, 66, 28, .17, .3],
  [114.4, 702, 760, 0, 34, -20, 48, .1, .3], [117.4, 760, 640, .6, 19, -38, 20, .1, .6], [119.2, 875, 420, 2, 16, -22, 26, .12, .5], [120.8, 900, 400, 0, 14, -4, 54, .17, .5], [124.6, 930, 400, 0, 14, 4, 54, .17, .5], [127.6, 1010, 430, .5, 15.5, 22, 36, .17, .45], [130.8, 1010, 420, .6, 17, 30, 33, .17, .4], [132.6, 1010, 420, .6, 16.4, 36, 32, .17, .4],
  [138.9, 702, 700, 7.6, 41, -6, 9, .02, .08], [148, 702, 700, 7.6, 40, 4, 9, .02, .08], [150, 702, 700, 7.6, 40, 5, 9, .02, .08], [150.6, 700, 820, 4, 30, 34, 26, .17, .3],
  [152.8, 860, 340, .3, 19, 10, 50, .17, .35], [155.2, 860, 360, .5, 21, -6, 44, .17, .3], [156.8, 700, 420, 3, 33, -14, 24, .17, .22], [158.6, 720, 520, 2.6, 31, -30, 24, .17, .25],
  [160.4, 640, 800, 1.6, 31, -18, 50, .17, .25], [163.6, 640, 760, 2.8, 29, 12, 38, .17, .25], [166, 660, 800, 2.8, 33, 34, 30, .17, .22],
  [168, 702, 936, 5, 50, 20, 20, .06, .12], [171.4, 702, 936, 4, 54, -12, 24, 0, .1], [173, 702, 936, .4, 32, -6, 50, 0, .2], [180, 702, 936, 0, 30, 0, 54, 0, .2],
  [199, 560, 640, 0, 25, -12, 54, .17, .4], [200.4, 560, 700, 0, 24, -10, 54, .17, .45], [205.4, 560, 1000, 0, 23, 2, 50, .17, .45], [207.4, 720, 900, .4, 31, 6, 48, .17, .3], [209.6, 690, 900, 1.5, 24, -8, 32, .17, .35], [213, 690, 880, 1.7, 23, 8, 30, .17, .35], [215.6, 690, 900, 1.6, 23, 16, 32, .17, .35], [218, 640, 1290, .5, 20, -4, 60, .17, .35], [221.4, 560, 1300, .1, 18, 2, 50, .17, .45], [225, 620, 1200, .3, 24, 8, 46, .17, .35],
  [259, 780, 500, 0, 23, 6, 58, .17, .4], [261.6, 730, 500, 0, 19, 4, 60, .17, .45], [265.8, 690, 520, 0, 18, -4, 58, .17, .45], [268.6, 640, 510, 0, 18, -8, 58, .17, .45], [271, 760, 640, 0, 27, -2, 56, .17, .35], [273, 780, 640, 0, 28, 4, 52, .17, .35],
  [279, 702, 936, 6.3, 48, -8, 16, 0, .12], [280.6, 702, 936, 6.6, 48, -5, 13, 0, .12], [286, 702, 936, 6.6, 47, 4, 12, 0, .12], [288.6, 702, 850, 4, 36, 0, 20, .05, .2],
  [299, 660, 520, 7, 47, 30, 28, .17, .3], [306, 660, 520, 7, 47, 26, 28, .17, .3],
  [499, 700, 760, 0, 27, -8, 54, .17, .35], [500.4, 700, 760, 0, 27, -5, 54, .17, .35], [503.8, 720, 800, 0, 26, 3, 52, .17, .35], [505.4, 702, 1040, 2.1, 31, -14, 20, .21, .22], [509.6, 702, 1040, 2.1, 30, 12, 18, .21, .22], [511.2, 700, 1540, 0, 19, 2, 56, .17, .4], [512.9, 760, 1560, 0, 18, 4, 54, .17, .4], [514.4, 702, 700, 1.2, 29, -20, 30, .17, .25], [517, 702, 700, 1.4, 30, -34, 24, .17, .25],
  [519, 702, 600, 3, 40, -20, 30, .15, .2], [520.6, 702, 400, 5, 44, -8, 24, .15, .2], [522.6, 702, 120, 8.4, 43, 0, 9, .17, .15], [525.2, 702, 480, 9, 43, -42, 12, .17, .1], [527.4, 702, 480, 9, 42, -50, 13, .17, .1], [529.1, 640, 100, 9, 35, -4, 5, .17, .15], [532, 640, 100, 9, 33, 3, 5, .17, .15],
  [599, 702, 800, 0, 31, -14, 48, .17, .3], [602, 702, 850, .5, 30, -8, 42, .17, .3], [606.4, 702, 880, .7, 28, 10, 36, .17, .3], [609, 660, 860, .2, 25, 6, 50, .17, .35],
  [739, 702, 936, 3, 34, -24, 22, .17, .15], [742.4, 702, 936, 3.4, 31, -8, 17, .17, .15], [744.2, 702, 936, 6.4, 38, -4, 9, .03, .1], [749, 702, 936, 6.4, 37, 4, 9, .03, .1],
  [749.5, 702, 800, 0, 31, -8, 54, .17, .3], [752, 640, 860, 0, 25, 3, 54, .17, .35], [754, 640, 860, 0, 24, 4, 54, .17, .35], [755, 702, 1070, 0, 38, 2, 60, .17, .3], [758.8, 702, 1070, 0, 37, -3, 58, .17, .3], [760.6, 702, 1080, .3, 40, -22, 42, .17, .2], [762.8, 702, 1070, .3, 39, -10, 50, .17, .2], [768, 702, 1070, .3, 38, 4, 62, .17, .25],
  [769, 702, 700, 6.9, 42, -4, 9, .02, .1], [773.6, 702, 700, 6.9, 40, 3, 9, .02, .1], [774.9, 520, 830, 0, 20, -4, 54, .17, .4], [777.1, 520, 850, 0, 18.5, 2, 54, .17, .4], [778, 702, 640, .3, 27, -8, 46, .17, .3], [780.4, 702, 660, 0, 24, 2, 54, .17, .35], [781.4, 702, 680, 0, 24, 4, 54, .17, .35], [782.6, 730, 930, .6, 31, -8, 42, .17, .3], [785, 730, 930, .6, 30, 3, 44, .17, .3], [786.3, 640, 900, 0, 23, 2, 54, .17, .35], [789.5, 640, 900, .2, 21, -3, 52, .17, .35],
  [619, 702, 980, 0, 32, -12, 48, .17, .3], [621.6, 702, 950, .8, 32, -6, 42, .17, .25], [623.4, 702, 700, 6.4, 43, -4, 11, .02, .1], [630, 702, 700, 6.4, 42, 4, 10, .02, .1], [631.8, 702, 1050, .4, 28, 4, 48, .17, .3], [634, 742, 1000, 0, 24, -4, 52, .17, .4],
  [899, 702, 700, 6.6, 43, -5, 9, .02, .1], [904, 702, 700, 6.6, 42, -1, 9, .02, .1], [913, 702, 700, 6.6, 41, 3, 9, .02, .1], [918, 702, 700, 6.6, 41, 5, 9, .02, .1], [919.2, 702, 800, 1.2, 36, 0, 40, .16, .2], [921, 740, 800, 0, 33, -7, 48, .16, .25],
  [639, 760, 800, 0, 33, -10, 48, .15, .25], [641, 960, 620, .6, 30, 6, 40, .12, .25], [646.8, 960, 700, .8, 29, 20, 34, .12, .25], [648.4, 702, 900, 1.6, 35, 0, 44, .17, .2], [650.6, 702, 900, 3, 38, -30, 24, .17, .15], [652.2, 702, 1120, 1.4, 35, -20, 42, .17, .15], [655, 702, 1120, 1, 33, -8, 50, .17, .2], [657, 660, 820, 1.6, 31, -16, 50, .17, .25],
  [695.8, 640, 520, 7, 47, 24, 28, .17, .3], [698.4, 500, 510, 7.2, 47, 16, 26, .13, .25], [701.3, 500, 510, 7.2, 46, 12, 26, .13, .25], [702.9, 650, 600, 6.8, 46, 8, 24, .17, .25], [704.3, 702, 700, 6.6, 43, -3, 11, .02, .1], [706.2, 702, 700, 6.6, 42, 3, 12, .02, .1], [708.8, 702, 900, 1, 37, -6, 50, .17, .25], [711, 702, 980, 0, 32, 5, 54, .17, .3], [713, 702, 820, .3, 28, -3, 52, .17, .3], [716.2, 702, 760, 0, 24, 4, 54, .17, .4], [718, 702, 760, .2, 25, 6, 50, .17, .3],
  [719, 702, 820, 0, 34, -10, 56, .17, .3], [722.4, 702, 820, .4, 32, 4, 50, .17, .3], [724.4, 640, 780, .5, 24, 8, 54, .17, .4], [725.4, 702, 640, 0, 25, 4, 56, .17, .4], [728, 702, 620, 0, 25, -4, 54, .17, .4], [729.6, 702, 700, 6.8, 42, -4, 9, .02, .1], [738.5, 702, 700, 6.8, 41, 4, 9, .02, .1],
  [399, 640, 900, 0, 25, -20, 50, .17, .45], [404, 640, 900, 0, 25, -18, 50, .17, .45], [409, 702, 936, 0, 30, 0, 54, 0, .2], [417, 702, 936, 0, 30, 0, 54, 0, .2],
];
CAM.sort((a, b) => a[0] - b[0]);
function spline(t, k) {
  let i = CAM.findIndex((q) => q[0] > t); if (i < 0) return CAM[CAM.length - 1][k]; if (i === 0) return CAM[0][k];
  const a = CAM[i - 1], b = CAM[i], z = CAM[i - 2] || a, c = CAM[i + 1] || b, h = b[0] - a[0], d = (b[k] - a[k]) / h;
  const slope = (p, q, r) => { const s0 = (q[k] - p[k]) / (q[0] - p[0] || 1), s1 = (r[k] - q[k]) / (r[0] - q[0] || 1); return s0 * s1 <= 0 ? 0 : 2 * s0 * s1 / (s0 + s1); };
  const ma = a === z ? 0 : slope(z, a, b), mb = b === c ? 0 : slope(a, b, c), x = (t - a[0]) / h, x2 = x * x, x3 = x2 * x;
  return (2 * x3 - 3 * x2 + 1) * a[k] + (x3 - 2 * x2 + x) * h * ma + (-2 * x3 + 3 * x2) * b[k] + (x3 - x2) * h * mb;
}
// Between two scenes the camera glides from the path of the one into that of the other
const GLIDE = .8;
function shootFrom(t, now) {
  const [x, y, h, d, az, el, sh, ap] = [1, 2, 3, 4, 5, 6, 7, 8].map((k) => now.reduce((sum, [clock, w]) => sum + spline(clock, k) * w, 0)), a = THREE.MathUtils.degToRad(az), e = THREE.MathUtils.degToRad(el), c = at(x, y, h), cam = S.camera;
  const n = (s) => Math.sin(t * .9 + s) * .5 + Math.sin(t * 1.7 + s * 2) * .3, shake = (pulse(t, BANG, .3) + pulse(t, 70.2, .12) * .5) * .25;
  cam.position.set(c.x + Math.sin(a) * Math.cos(e) * d, c.y + Math.sin(e) * d, c.z + Math.cos(a) * Math.cos(e) * d);
  cam.position.x += n(1) * d * .0025 + Math.sin(t * 90) * shake; cam.position.y += n(4) * d * .002 + Math.cos(t * 77) * shake;
  cam.lookAt(c.x, c.y, c.z); cam.setViewOffset(S.W, S.H, -sh * S.W, 0, S.W, S.H); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  return [d, ap];
}

// ================================================================ words
const BEATS = [
  [-19.6, -9.6, "rmink", 2, ["Penna och papper", "möter det digitala."], ""],
  [12.6, 16.4, "Bild till bläck", 1, ["Ett foto", "av en lapp."], "Rita på vad du vill. Ta en bild."],
  [697, 698.8, "Bild till bläck", 1, ["Ett foto", "i färg."], "Ta en bild, eller välj en du har."],
  [699, 703.1, "Bild till bläck", 1, ["Foto, bild", "eller PDF."], "JPG, PNG, HEIC, SVG och PDF."],
  [703.3, 705.9, "Bild till bläck", 1, ["Välj kontur", "eller gråskala."], "Samma foto, sex stilar."],
  [706.1, 709, "Bild till bläck", 1, ["Konturen", "blir streck."], `Ett porträtt på ${D.face.strokes.toLocaleString("sv-SE")} riktiga pennstreck.`],
  [709.2, 713.1, "Bild till bläck", 1, ["Sudda.", "Ändra storlek."], "Varje linje är ett eget streck."],
  [713.3, 716.9, "Bild till bläck", 1, ["Rita", "vidare."], "Precis som din egen handstil."],
  [740.3, 743.2, "Skola", 1, ["Börja i", "läroplanen."], "Lgr22, årskurs för årskurs."],
  [743.4, 748.1, "Skola", 1, ["Det här hör till", "årskurs 4."], "Ämne för ämne, moment för moment."],
  [600.2, 604, "Skola", 1, ["Välj delarna", "du behöver."], "Årskurs 4, som en länkad innehållssida."],
  [604.2, 608.2, "Skola", 1, ["Ett tryck", "till uppgiften."], "Varje rad är en länk på plattan."],
  [750.4, 754.1, "Skola", 1, ["Geografi", "med karta."], "Kryssa för rätt svar, direkt på sidan."],
  [754.6, 759, "Skola", 1, ["Skriv på", "Sverigekartan."], "Så många landskap du kan."],
  [759.3, 762.5, "Skola", 1, ["Tre delar,", "25 landskap."], "Götaland, Svealand och Norrland."],
  [762.8, 767.2, "Skola", 1, ["Tänd", "facit."], "Alla namn och gränser ligger på ett dolt lager."],
  [620.2, 626.9, "Konsult", 1, ["Metodkatalogen."], "Prioritering, fokus, referenser, bedömningar och betyg."],
  [627.1, 632.8, "Konsult", 1, ["Kvalificera och", "kvantifiera."], "Kryss blir ord, tal och ordning."],
  [900.3, 904, "Vad är Sigurd?", 2, ["Ett enkelt", "verktyg för", "arkitekturarbete."], "En hel verksamhet som modell, i webbläsaren."],
  [904.2, 908.2, "Sigurd", 2, ["Dokumentera."], "Vem gör vad, och med vilket system?"],
  [908.4, 913.1, "Sigurd", 2, ["Visualisera."], "Samma modell, tre sätt att se den."],
  [913.4, 918, "Sigurd", 2, ["Ändra, granska,", "förbättra."], "Se vad som påverkas. Ta ett varv till."],
  [918.6, 920.4, "Sigurd", 0, ["Modellen", "på plattan."], "Som en länkad pärm."],
  [640.2, 647.2, "Sigurd", 0, ["Många", "vägar in."], "Vyer, typer, A–Ö, taggar och status. Ett tryck bort."],
  [647.6, 651.8, "Sigurd", 0, ["Ett dokument,", "flera lager."], "Granskning, workshop och beslut, var för sig."],
  [652, 655.8, "Sigurd", 0, ["Tänd det lager", "du behöver."], "Samma sida, olika ändamål."],
  [200.2, 206, "Skola", 1, ["Alvas läxa", "i matte."], "Hon svarar med pennan, som på papper."],
  [206.2, 208.6, "Skola", 1, ["rmink läser", "och rättar."], "Tre rätt. Fråga 4 blev fel."],
  [208.8, 216, "Skola", 1, ["Tre glassar", "för 7 kr."], "Elias har 24 kr. Hur mycket har han kvar?"],
  [216.2, 220.4, "Skola", 1, ["Tänd facit."], "Uträkningen ligger i ett eget lager."],
  [220.6, 224.5, "Skola", 1, ["Alva rättar", "själv."], "Nu sitter det."],
  [53.2, 59.3, "Bygg", 1, ["Rita bastun", "för hand."], "Några streck och två mått räcker."],
  [59.5, 63.5, "Bygg", 1, ["Få en digital", "ritning."], "Raka väggar, måttlinjer och ritningshuvud."],
  [260.2, 266.1, "Bygg", 1, ["Snickaren", "anmärker."], "En ring och ett ord, direkt på ritningen."],
  [266.5, 271.5, "Bygg", 1, ["Nästa revision", "är klar."], "Dörren är vänd, och ändringen står i listan."],
  [64.4, 72.6, "Bygg", 1, ["Precis där", "du ritade."], "Så kan den se ut i verkligheten."],
  [73, 78.8, "Bygg", 1, ["Dörren", "öppnas utåt."], "Som snickaren ville ha den."],
  [500.3, 504.1, "Bygg", 1, ["Garagets platta.", "Hur tjock?"], "Rita rutan och ställ frågan på sidan."],
  [504.3, 510.2, "Bygg", 1, ["Fyra alternativ", "kommer tillbaka."], "Material, tjocklek, U-värde, vikt och kostnad."],
  [510.4, 513.3, "Bygg", 1, ["Välj med", "pennan."], "Isolerat, uppvärmt till 5 grader. Alternativ B."],
  [513.5, 516.5, "Bygg", 1, ["Alternativ B", "är inritat."], "Konstruktören bestämmer tjocklek och armering."],
  [520.3, 523.6, "Bygg", 1, ["Öppna i Open", "PDF Studio."], "Ritningen är en vanlig PDF med lager."],
  [523.8, 528.4, "Bygg", 1, ["Varje lager", "för sig."], "Stomme, mått, text, bläck och mängder."],
  [528.6, 531.3, "Bygg", 1, ["Tänd och", "släck."], "Här släcks bläcket. Ritningen ligger kvar."],
  [83.4, 89.3, "Kalender", 1, ["Skriv på", "timraden."], "En rad, en bokning."],
  [89.5, 99.8, "Kalender", 1, ["Veckan", "följer med."], "Dina bokningar i mobilen. Google Kalenders möten på plattan."],
  [100.4, 106.2, "Konsult", 1, ["Ett kryss", "blir ett tal."], "Sätt märket där ni är i dag."],
  [106.4, 112.8, "Konsult", 1, ["Se gapet."], "Nuläge i blått, målet i gult."],
  [113.4, 118.5, "Karta", 0, ["Kungsholmen,", "på plattan."], "Gator, hus och platser du kan rita på."],
  [118.7, 125.4, "Karta", 0, ["Märk ut", "behovet."], "En ruta, V1 för vatten och !!! för akut."],
  [125.7, 131.2, "Karta", 0, ["Svaret visar", "vägen."], "Närmaste matbutik, längs gatorna."],
  [139.3, 143.6, "Konst", 0, ["Välj motiv", "och vinkel."], "Alla vinklar är färdiga att välja."],
  [143.8, 148.8, "Konst", 0, ["Konturer", "och skuggor."], "Redan utritade, som digitalt bläck."],
  [720.3, 724.5, "Konst", 0, ["Ett huvud,", "25 vinklar."], "Tryck på en ruta, så öppnas den stort."],
  [724.7, 728.6, "Konst", 0, ["Rita", "vidare."], "Konturer och skuggor är streck på egna lager."],
  [728.9, 733.1, "Konst", 0, ["Ansikten", "och uttryck."], "Olika människor, frisyrer och miner."],
  [151.4, 158.8, "Beredskap", 0, ["Se vad som", "tar slut först."], "Hushåll, behov och förråd i en pärm."],
  [770.3, 773.8, "Beredskap", 0, ["65 artiklar", "att ha hemma."], "Vatten, mat, värme, ljus och medicin."],
  [774.1, 777.2, "Beredskap", 0, ["Har två,", "vill ha fyra."], "Det som fattas hamnar på sidan Att skaffa."],
  [777.5, 781.4, "Beredskap", 0, ["Inventera", "med ett kryss."], "Stämmer det, eller ska det bytas ut?"],
  [781.7, 785.1, "Beredskap", 0, ["Behoven,", "akut först."], "Vem, vad och hur bråttom."],
  [785.4, 788.8, "Beredskap", 0, ["Vem kan", "hjälpa?"], "Grannar med rätt resurser, och avståndet dit."],
  [159.3, 166.3, "Sigurd", 0, ["En hel", "verksamhet."], "Modellen som en länkad pärm att bläddra i."],
  [167, 171.3, "rmink", 2, ["Allt detta,", "med en penna."], ""],
];
const box = document.getElementById("beats");
const beatEls = BEATS.map(([, , c, now, lines, body]) => {
  const d = document.createElement("div"); d.className = "beat";
  d.innerHTML = `<div class="chapter disp"><span></span>${now === 2 ? "" : `<span class="chip ${now ? "" : "soon"}">${now ? "Finns nu" : "På väg"}</span>`}</div>${lines.map(() => '<div class="line disp"><span></span></div>').join("")}<div class="body"></div>`;
  d.querySelector(".chapter span").textContent = c === "rmink" ? "" : c.endsWith("?") ? c : now === 2 ? "Sigurd" : `rmink ${c === "Sigurd" ? "för Sigurd" : c === "Bild till bläck" ? "· bild till bläck" : c}`;
  if (c === "rmink") d.querySelector(".chapter").remove();
  const spans = [...d.querySelectorAll(".line span")]; spans.forEach((s, i) => { s.textContent = lines[i]; }); d.lines = spans; d.b = d.querySelector(".body"); d.b.textContent = body; box.appendChild(d); return d;
});
const RAIL = [["Bläck", "ink", "ink"], ["Konst", "konst", "konst2"], ["Skola", "plan", "skola"], ["Bygg", "bygg", "ops"], ["Kalender", "kalender", "kalender"], ["Beredskap", "beredskap", "forrad"], ["Karta", "karta", "karta"], ["Konsult", "konsult0", "konsult"], ["Sigurd", "sigvad", "sigurd"]];
const rail = document.getElementById("rail"), railEls = RAIL.map(([n]) => { const d = document.createElement("div"); d.innerHTML = "<i><b></b></i>"; d.append(n); rail.appendChild(d); return d; });
// The home page's stones: first all nine, then each one in the corner while its example begins
const stoneEls = STONES.map(([k, name], i) => {
  const d = document.createElement("div"); d.className = "sten disp"; d.append(SIMG[k]); const f = document.createElement("i"), l = document.createElement("span"); l.textContent = name; d.append(f, l); document.getElementById("stones").appendChild(d);
  const row = i < 5 ? 0 : 1, n = row ? 4 : 5, c = row ? i - 5 : i; return { d, f, l, k, i, x: 960 - (n * 250 + (n - 1) * 62) / 2 + c * 312, y: 232 + row * 398 };
});
// Between two areas: a blue sheet sweeps in, the area's stone stands large beside its name, and then flies to the corner,
// where it stays until the next area
const CORNER = [110, 50, .72], LARGE = [430, 196, 1.95], CHANGES = SEG.filter((s) => s.name.startsWith("in-")), LASTS = { ink: "ink", skola: "skola", bygg: "ops", kalender: "kalender", beredskap: "forrad", karta: "karta", konst: "konst2", konsult: "konsult", sigurd: "sigurd" };
function stones(time, sg, t) {
  const over = seg("oversikt"), all = sg === over; $("over").style.opacity = all ? P(t, 300, 300.3) : time < over.start || time >= over.end ? 0 : 1;
  $("overtext").style.opacity = 1 - P(t, 303.6, 304);
  const c = CHANGES.find((s) => time > s.start - .4 && time < s.end + .55), v = $("change");
  v.style.display = c ? "block" : "none";
  if (c) {
    const k = c.name.slice(3), came = P(time, c.start - .4, c.start), left = P(time, c.end, c.end + .5), a = time - c.start;
    v.querySelector("div").style.transform = `translateX(${left > 0 ? eIn(left) * 2500 : -(1 - eOut(came)) * 2500}px) skewX(-9deg)`;
    const said = 1 - P(time, c.end - .12, c.end + .12); v.querySelector("p").style.opacity = P(a, .1, .35) * said; v.querySelector("h2").style.opacity = P(a, .2, .45) * said;
    v.querySelector("h2").style.transform = `translateX(${(1 - eOut(P(a, .2, .7))) * 90}px)`; v.querySelector("h2").textContent = STONES.find(([n]) => n === k)[1]; v.querySelector("h2").style.fontSize = k === "ink" ? "112px" : "150px"; v.querySelector("h2").style.top = k === "ink" ? "470px" : "452px"; v.querySelector("b").style.transform = `scaleX(${eIO(P(a, .4, 1.1)) * said})`;
    v.querySelector("small").style.opacity = k === "karta" ? P(a, .2, .5) * said : 0;
  }
  for (const s of stoneEls) {
    let q = [s.x, s.y, 1], o = 0, ring = 0, label = 0;
    if (FILM && !SEG.some((q) => q.name === "in-" + s.k)) { s.d.style.display = "none"; continue; }
    const g = seg("in-" + s.k), last = seg(LASTS[s.k]);
    if (all) {
      const a = 300.15 + s.i * .11, go = s.k === "ink" ? eIO(P(t, 303.8, 304.6)) : 0, k = mix(.7, 1, eBack(P(t, a, a + .45))); o = P(t, a, a + .2); ring = Math.max(pulse(t, 301.6 + s.i * .24, .16), go);
      if (s.k !== "ink") o *= 1 - P(t, 303.8, 304.2); label = 1 - P(t, 303.7, 303.9);
      q = [s.x + (1 - k) * 125, s.y + (1 - k) * 165, k].map((x, i) => mix(x, LARGE[i], go));
    } else if (time >= g.start && time < last.end) {
      const up = s.k === "ink" ? 1 : eBack(P(time, g.start, g.start + .5)), go = eIO(P(time, g.end - .05, g.end + .6)), k = mix(.8, 1, up);
      q = [LARGE[0] + (1 - k) * 125 * LARGE[2], LARGE[1] + (1 - k) * 165 * LARGE[2], LARGE[2] * k].map((x, i) => mix(x, CORNER[i], go));
      o = Math.min(s.k === "ink" ? 1 : P(time, g.start, g.start + .2), 1 - P(time, last.end - .4, last.end - .1)); ring = 1 - P(time, g.end + .8, g.end + 1.6);
    }
    s.d.style.display = o > 0 ? "block" : "none"; s.d.style.opacity = o; s.d.style.transform = `translate(${q[0]}px, ${q[1]}px) scale(${q[2]})`; s.f.style.opacity = ring; s.l.style.opacity = label;
  }
}
const $ = (id) => document.getElementById(id);

// The question before the last card: rmink for what more? Each idea is drawn, and takes the place of the question marks
const IDEAS = [
  ["Sjukvård", ["M38 16h24v22h22v24H62v22H38V62H16V38h22z"]],
  ["Hälsa", ["M50 86C20 64 10 48 12 33 14 16 38 10 50 30 62 10 86 16 88 33 90 48 80 64 50 86z", "M20 50h18l6-14 11 28 7-14h18"]],
  ["Idrott", ["M50 26a32 32 0 1 1-.1 0z", "M42 10h16M50 10v16M76 28l7-7", "M50 58V38M50 58l12 8"]],
  ["Matlagning", ["M20 44h60v28a12 12 0 0 1-12 12H32a12 12 0 0 1-12-12z", "M14 44h72M8 54h12M80 54h12", "M36 32c-6-7 6-11 0-18M50 32c-6-7 6-11 0-18M64 32c-6-7 6-11 0-18"]],
  ["Resor", ["M14 34h72v48H14z", "M36 34V20h28v14", "M30 34v48M70 34v48"]],
  ["Trädgård", ["M50 88V44", "M50 56C28 58 18 44 18 28 38 26 50 38 50 56z", "M50 46C50 28 62 16 82 16 84 36 70 48 50 46z", "M26 88h48"]],
  ["Musik", ["M36 74V22l44-8v52", "M36 36l44-8", "M36 74a11 9 0 1 1-.1-.6zM80 66a11 9 0 1 1-.1-.6z"]],
  ["Din idé?", ["M30 34C30 8 72 10 70 34 69 50 50 48 50 66", "M50 84v1"]],
];
const ideas = IDEAS.map(([name, paths], i) => {
  const d = document.createElement("div"), own = i === IDEAS.length - 1; d.className = own ? "ide own" : "ide"; d.style.left = `${104 + i * 217}px`;
  d.innerHTML = `<i></i><svg viewBox="0 0 100 100">${paths.map((q) => `<path pathLength="1" stroke-dasharray="1.001" d="${q}"/>`).join("")}</svg><span class="disp">${name}</span>`;
  $("ask").append(d); return { name, own, d, ring: d.querySelector("i"), label: d.querySelector("span"), paths: [...d.querySelectorAll("path")], a: 432.6 + i * .68 };
});
function ask(time, sg, t) {
  const s = seg("fraga"), on = time > s.start - .4 && time < s.end; $("ask").style.display = on ? "block" : "none"; if (!on) return;
  const c = sg === s ? t : 430 + time - s.start, came = eOut(P(time, s.start - .4, s.start)), h = $("ask").querySelector("h2"), b = h.querySelector("b");
  $("ask").querySelector(".sheet").style.transform = `translateX(${-(1 - came) * 2500}px) skewX(-9deg)`;
  h.style.opacity = P(c, 430.05, 430.35); $("ask").querySelector("p").style.opacity = P(c, 430.9, 431.3); $("ask").querySelector("small").style.opacity = P(c, 433.2, 433.8);
  const now = ideas.filter((q) => c >= q.a).pop(), pop = eBack(P(c, now ? now.a : 430.4, (now ? now.a : 430.4) + .32));
  b.textContent = now && !now.own ? now.name + "?" : "???"; b.style.opacity = now ? 1 : P(c, 430.4, 430.6); b.style.transform = `scale(${mix(.86, 1, pop)})`;
  ideas.forEach((q, i) => {
    const e = P(c, 431.2 + i * .09, 431.7 + i * .09), lit = q === now ? P(c, q.a, q.a + .15) : 0, draw = P(c, q.a - .1, q.a + .6);
    q.d.style.opacity = e > 0 ? 1 : 0; q.d.style.transform = `translateY(${(1 - eBack(e)) * 520 - lit * 16}px) scale(${1 + lit * .05 + (q.own ? .03 * lit * Math.sin((c - q.a) * 6) : 0)})`;
    q.ring.style.opacity = lit; q.label.style.opacity = P(c, q.a, q.a + .25);
    q.paths.forEach((p, k) => { const f = clamp(draw * q.paths.length - k); p.style.strokeDashoffset = 1.001 * (1 - f); p.style.opacity = f > 0 ? 1 : 0; });
  });
}

// ================================================================ one frame
const V = new THREE.Vector3(), QN = new THREE.Quaternion();
function seek(time) {
  time = Math.min(time, window.DURATION - 1e-4);
  const at_ = SEG.findIndex((s) => time < s.end), sg = SEG[at_], clock = (s) => s.from + (time - s.start) * s.rate, t = clock(sg);
  const next = SEG[at_ + 1], prev = SEG[at_ - 1]; let now = [[t, 1]];
  const still = (s) => !s || s.name.startsWith("in-");   // the camera does not glide under the sheet
  if (!still(next) && !still(sg) && time > sg.end - GLIDE) { const w = .5 * Math.pow(P(time, sg.end - GLIDE, sg.end), 2); now = [[t, 1 - w], [clock(next), w]]; }
  else if (!still(prev) && !still(sg) && time < sg.start + GLIDE) { const w = .5 * Math.pow(1 - P(time, sg.start, sg.start + GLIDE), 2); now = [[t, 1 - w], [clock(prev), w]]; }
  const blend = (f) => now.reduce((sum, [c, w]) => sum + f(c) * w, 0);
  for (const g of WORLDS) g.visible = t >= g.a && t < g.b && t >= sg.from - .01 && t <= sg.to + .01;
  page(ctx, t, sg, time);
  const [focus, aperture] = shootFrom(t, now);
  S.scene.environmentRotation.y = Math.sin(time * .1) * .25; S.key.intensity = 2.1; S.scene.environmentIntensity = .55; S.rim.intensity = 1.1;
  { const front = blend((c) => (c > 111.5 && c < 180) || (c > 279 && c < 299) || c > 499 ? 1 : fade(c, 61.5, 84, 2)); S.key.position.set(mix(-16, -20, front), mix(34, 30, front), mix(-12, 13, front)); }
  lamp.intensity = lamp2.intensity = 0;
  const pose = penPose(t, sg); S.pen.visible = pose[4] > 0; if (S.pen.visible) S.penAt(...pose.slice(0, 4));

  if (hook.visible) {
    const f = eIO(P(t, LEAVE - .1, -10.4)); rib.draw(f, clamp((t + 10.9) / 1.6)); rib2.draw(eIO(P(t, LEAVE + .2, -10)), clamp((t + 10.7) / 1.5));
    const p0 = at(470, 830, .03); ripple.go(p0, P(t, TOUCH, TOUCH + 1.5)); ripple2.go(p0, P(t, TOUCH + .18, TOUCH + 2)); spark0.fire(t, TOUCH, 1.3);
    if (f > 0 && f < 1) { V.copy(rib.curve.getPointAt(f)); lamp.position.copy(V).y += .4; lamp.color.copy(GOLD); lamp.intensity = 90 * fade(t, LEAVE - .1, -10.2); }
    else { lamp.position.copy(p0).y = 1.4; lamp.color.copy(GOLD); lamp.intensity = 50 * pulse(t, TOUCH + .1, .5); }
  }
  if (ink.visible) {
    const inn = eOut(P(t, 696.6, 698)), out = eIn(P(t, 702.8, 704.1));
    lapp.visible = t < 704.1; lapp.position.set(LP.p.x - (1 - inn) * 16 - out * 4, LP.p.y + (1 - inn) * 9 + out * 14 + Math.sin(t * 1.3) * .08 * (1 - P(t, SCAN[1] - .4, SCAN[1])), LP.p.z - out * 14); lapp.rotation.set(LP.rx + (1 - inn) * .9 - out * .6, (1 - inn) * -1.1, LP.rz + (1 - inn) * .5);
    lapp.material.opacity = 1 - out; lapp.material.color.setScalar(.95);
    const s = eIO(P(t, ...SCAN)), on = fade(t, SCAN[0] - .1, SCAN[1] + .2, .2); scan.visible = veil.visible = on > 0;
    lapp.updateMatrixWorld(); scan.position.set(0, mix(7.4, -7.4, s), .75).applyMatrix4(lapp.matrixWorld); scan.quaternion.copy(lapp.quaternion);
    veil.position.set(0, mix(7.4, -7.4, s) + 1.6, .7).applyMatrix4(lapp.matrixWorld); veil.quaternion.copy(lapp.quaternion); scan.material.opacity = on; veil.material.uniforms.c.value.copy(GOLD).multiplyScalar(.55 * on);
    if (on > 0) { lamp.position.copy(scan.position).z += 1; lamp.color.copy(GOLD); lamp.intensity = 60 * on; }
    inputs.forEach((g, i) => {
      const k = eBack(P(t, g.a, g.a + .7)), off = eIn(P(t, 701.5 + i * .07, 702.2 + i * .07)); g.visible = t > g.a && off < 1; g.scale.setScalar(Math.max(.01, clamp(k * 1.2)));
      g.position.set(mix(-26, g.to.x, k) - off * 16, g.to.y + (1 - k) * 4 + Math.sin(t * 1.4 + i * 1.7) * .07, g.to.z); g.rotation.set(-.1, .3, g.tilt + (1 - k) * .4);
      if (g.tag) { g.tag.position.copy(g.position); g.tag.position.y -= g.h / 2 + .1; g.tag.position.z += .9; g.tag.show(g.visible ? P(t, g.a + .45, g.a + .7) * (1 - P(off, 0, .3)) : 0); }
    });
    photoTag.position.set(-1, 3.4, -1.6); photoTag.show(P(t, 698.9, 699.2) * (1 - P(t, 701.3, 701.5)));
    styles.forEach((g, i) => {
      const last = i === 0, up = eBack(P(t, g.a, g.a + .7)), go = last ? eIO(P(t, PICKED + .15, FLY[0] - .1)) : 0, off = last ? eIn(P(t, FLY[0] + .5, FLY[0] + 1.4)) : eIn(P(t, PICKED + .1 + i * .06, PICKED + .8 + i * .06));
      g.visible = t > g.a && off < 1; const k = Math.max(.001, up * mix(1, 1.8, go) * (1 - off)); g.scale.setScalar(k);
      g.position.set(mix(g.x, FRONT.x, go), mix(mix(3, 10.6, up), FRONT.y, go) + (last ? 0 : off * 6), mix(-4, FRONT.z, go)); g.rotation.set(0, (1 - go) * (-g.x * .012), 0);
      g.tag.position.copy(g.position); g.tag.position.y -= 4.15 * mix(1, 1.68, go); g.tag.position.z += .4; g.tag.show(g.visible ? P(t, g.a + .4, g.a + .7) * (1 - P(off, 0, .3)) * (last ? 1 : 1 - P(t, PICKED, PICKED + .2)) : 0, last ? mix(1, 1.15, go) : 1);
    });
    const pk = styles[0]; styleRing.go(pk.position, P(t, PICKED, PICKED + .9), 6); styleRing.rotation.x = 0; styleRing.position.z += .3;
    inkSwarm.at(P(t, ...FLY));
    if (t > FLY[0] && t < FLY[1]) { lamp.position.set(0, 4.5, -2); lamp.color.copy(GOLD); lamp.intensity = 9 * fade(t, FLY[0], FLY[1], 1); }
    piece.visible = t >= SHRINK[0] && t < SHRINK[1];
    if (piece.visible) { const [x, y, k] = shrinkAt(P(t, ...SHRINK)); piece.position.copy(at(x + (PW / 2 - FX) * k, y + (PH / 2 - FY) * k, .03 + Math.sin(P(t, ...SHRINK) * Math.PI) * 1.1)); piece.scale.set(k, k, 1); }
  }
  if (plan.visible) {
    steps.forEach((g, i) => { const k = eBack(P(t, g.a, g.a + .6)), on = i === 3 ? eIO(P(t, 742.6, 743.2)) : 0, dim = i === 3 ? 0 : eIO(P(t, 742.6, 743.4)); g.visible = t > g.a; g.scale.set(1, Math.max(.01, k), 1); g.position.y = on * .5; g.m.emissiveIntensity = on * .85; g.no.show(P(t, g.a + .3, g.a + .6) * (1 - .55 * dim), 1 + on * .5); });
    planSign.position.set(0, 7.4 + 6.9 * eIO(P(t, 743, 744)), 0); planSign.position.x = 1.5 * eIO(P(t, 743, 744)); planSign.show(P(t, 741.4, 741.8), eBack(P(t, 741.4, 742)) * mix(1.5, 1, P(t, 743, 744)));
    SUBJECTS.forEach((g, i) => { const k = eBack(P(t, g.a, g.a + .8)); g.visible = t > g.a; g.scale.setScalar(Math.max(.01, k)); g.position.set(mix(-1.7, g.x, k), mix(2.5, 9.8, k) + Math.sin(t * 1.5 + i) * .08, mix(1.5, -2.5, k)); g.rotation.y = -g.x * .012; });
    lamp.position.set(-1.7, 6, 5); lamp.color.copy(GOLD); lamp.intensity = 26 * fade(t, 742.6, 748, .6);
  }
  if (geo.visible) {
    tapRing4.go(V.copy(at((D.innehall.gata[0] + D.innehall.gata[2]) / 2, (D.innehall.gata[1] + D.innehall.gata[3]) / 2)).setY(.1), P(t, 752.95, 753.7), 3);
    lands.forEach((g) => { const k = eBack(P(t, g.a, g.a + .7)); g.visible = t > g.a; g.scale.y = Math.max(.01, k * .7); });
    const f = eIO(P(t, FACIT, FACIT + .9)); geoInk.visible = f > 0; geoInk.position.y = mix(2.6, .78, f); geoInk.material.opacity = f;
    parts3.forEach((m) => m.show(P(t, m.a, m.a + .3) * (1 - P(t, FACIT - .4, FACIT)), eBack(P(t, m.a, m.a + .6))));
  }
  if (skola0.visible) {
    const sink = 1 - eIO(P(t, 607.6, 608.3));
    partRows.forEach((o, i) => { const on = PICK.includes(i), k = PICK.indexOf(i), a = 600.6 + i * .1, p = eBack(P(t, 602.2 + k * .35, 602.8 + k * .35)); o.up((eBack(P(t, a, a + .5)) * .45 * (on ? 1 : 1 - .75 * P(t, 602.2, 603.4)) + (on ? p * 1.15 : 0)) * sink, on ? clamp(p) * sink : 0); });
    V.copy(partRows[0].home).y = 1.75 * sink + .1; tapRing.go(V, P(t, 607.35, 608.3), 3.4); lamp.position.set(0, 6, 5); lamp.color.copy(GOLD); lamp.intensity = 26 * fade(t, 602, 607.8, .6);
  }
  if (kons0.visible) {
    const sink = 1 - eIO(P(t, 632.3, 632.95));
    methodRows.forEach((o, i) => { const a = 620.4 + i * .06, wave = pulse(t, a + .35, .28) * .9, tool = TOOLS.find((g) => g.row === o), lit = tool ? P(t, tool.a - .35, tool.a) * (1 - P(t, 630.2, 630.8)) : i === 11 ? P(t, 631, 631.4) : 0; o.up((eOut(P(t, a, a + .4)) * .16 + wave + lit * .6) * sink, lit * sink); });
    TOOLS.forEach((g, i) => {
      const k = eIO(P(t, g.a, g.a + .8)), home = eIO(P(t, 630 + i * .08, 630.9 + i * .08)), q = k * (1 - home), front = pulse(t, g.a + .85, .3); g.visible = q > .002; const y = 9.4 + Math.sin(t * 1.4 + i) * .1;
      g.position.set(mix(g.row.home.x, g.x * (1 - front * .45), q), mix(.7, y, q) + Math.sin(q * Math.PI) * 1.2, mix(g.row.home.z, -4 - Math.abs(g.x) * .02, q) + front * 11); g.rotation.set(mix(-Math.PI / 2, -.03, q), -g.x * .012 * q, 0); g.scale.setScalar(mix(.25, 1, q) * (1 + front * .1));
      g.tag.position.set(g.position.x, g.position.y + 3.25, g.position.z + .2); g.tag.show(Math.min(P(t, g.a + .6, g.a + .75), 1 - P(t, 629.8, 630)), eBack(P(t, g.a + .6, g.a + 1.05)));
      const v = 627.3 + i * .22; g.val.position.set(g.position.x, g.position.y - 2.85, g.position.z + .3); g.val.show(Math.min(P(t, v, v + .15), 1 - P(t, 629.8, 630)), eBack(P(t, v, v + .45)));
    });
    tapRing2.go(V.copy(methodRows[11].home).setY(.95 * sink + .05), P(t, 631.95, 632.9), 3.4); lamp.position.set(0, 9, 9); lamp.color.set("#fff0d8"); lamp.intensity = 70 * fade(t, 622.4, 631, .6); lamp2.position.set(-10, 7, 5); lamp2.color.copy(BLUE); lamp2.intensity = 40 * fade(t, 622.4, 631, .6);
  }
  if (vad.visible) {
    // the whole model, slowly turning, gathers into one small part of it
    const inn = eOut(P(t, 899.9, 901.4)), gone = eIO(P(t, 903.7, 904.9)), turn = (t - 900) * .28, C = new THREE.Vector3(10, 9.6, -5); cloud.visible = web.visible = gone < 1;
    if (gone < 1) {
      const pos = cloudPts.map((q, i) => { const k = mix(.2, 1, inn), goal = VN[i % 7].net, x = (q.x * Math.cos(turn) + q.z * Math.sin(turn)) * k + C.x, z = (-q.x * Math.sin(turn) + q.z * Math.cos(turn)) * k + C.z, y = q.y * 1.25 * k + C.y, g = eIO(clamp(gone * 1.4 - (i % 40) / 100)); return new THREE.Vector3(mix(x, goal.x, g), mix(y, goal.y, g), mix(z, goal.z, g)); });
      pos.forEach((q, i) => { M4.compose(q, Q4.identity(), V.setScalar(Math.max(.001, P(inn, (i % 90) / 130, (i % 90) / 130 + .3) * (1 - P(gone, .75, 1))))); cloud.setMatrixAt(i, M4); }); cloud.instanceMatrix.needsUpdate = true;
      const w = web.geometry.attributes.position; webPairs.forEach(([a, b], i) => { w.setXYZ(i * 2, pos[a].x, pos[a].y, pos[a].z); w.setXYZ(i * 2 + 1, pos[b].x, pos[b].y, pos[b].z); }); w.needsUpdate = true; web.material.opacity = .34 * P(t, 900.8, 901.8) * (1 - P(gone, 0, .5));
    }
    vCount.position.set(10, 3.2, 0); vCount.show(P(t, 901.5, 901.8) * (1 - P(t, 903.6, 903.8)), eBack(P(t, 901.5, 902)));
    // seven nodes in three layouts, then changed, then down into the tablet
    const h = eIO(P(t, VHIER, VHIER + .8)), k = eIO(P(t, VKAT, VKAT + .8)), b = eIO(P(t, VBACK, VBACK + .8)), old = eIO(P(t, 916.7, 917.2)), q = new THREE.Vector3();
    VN.forEach((g, i) => {
      const up = eBack(P(t, g.a, g.a + .55)), s = eIn(P(t, VSINK + i * .06, VSINK + .95 + i * .06)); q.copy(g.net); if (i < 7) q.lerp(g.hier, h).lerp(g.kat, k).lerp(g.net, b); q.y += Math.sin(t * 1.3 + i * 1.9) * .08 * (1 - s) * (1 - Math.max(h, k) * (1 - b)); if (i === 7) q.x -= (1 - up) * 9; q.lerp(at(702, 700, .1).setX(-VDX), s); q.y += Math.sin(s * Math.PI) * 1.5;
      g.visible = t > g.a && s < 1; g.position.copy(q); g.scale.setScalar(Math.max(.01, up * mix(1, .06, s) * mix(1, .74, k * (1 - b)))); g.rotation.x = -s * 1.5; const dim = i === 5 ? old : 0; g.front.material.color.copy(hot("#fff", mix(.9, .34, dim))); g.box.material.emissiveIntensity = mix(.35, .06, dim) + pulse(t, 914.5 + [4, 3, 2, 1, 99, 0, 99, 99][i] * .27, .22) * 1.6;
    });
    const loose = 1 - Math.max(h * (1 - b), k * (1 - b)), sunk = P(t, VSINK, VSINK + .25);
    VL.forEach((m) => { const [p, r2] = m.ends, f = eIO(P(t, m.a, m.a + .4)), on = loose * (1 - sunk) * f * (m.ends.includes(VN[5]) ? 1 - .8 * old : 1); m.visible = on > .02; if (!m.visible) return; const a = p.position, e = V.copy(r2.position).sub(a), L = e.length() * f; m.position.copy(a).addScaledVector(e, f / 2); m.position.z -= .9; m.quaternion.setFromUnitVectors(UP, e.normalize()); m.scale.set(1, Math.max(.01, L), 1); m.material.opacity = on * .85; });
    VPATH.forEach((m) => { const f = P(t, m.a, m.a + .3); m.visible = f > 0 && f < 1; m.position.lerpVectors(m.ends[0].position, m.ends[1].position, eIO(f)); m.position.z += .3; });
    VBOX.forEach((g, i) => { const f = eIO(P(t, VHIER + .25 + i * .1, VHIER + .8 + i * .1)) * (1 - P(t, VKAT, VKAT + .3)); g.visible = f > .01; g.scale.set(mix(.9, 1, f), 1, 1); g.children[0].material.opacity = f; g.pane.material.opacity = .13 * f; g.tag.show(f); });
    const kt = eIO(P(t, VKAT + .3, VKAT + .8)) * (1 - P(t, VBACK, VBACK + .3)); vtab.visible = kt > .01; vtab.material.opacity = kt;
    [[908.4, VHIER], [VHIER, VKAT], [VKAT, VBACK]].forEach(([a, e], i) => { VWAY[i].position.set(-4.4, 8.4, -2); VWAY[i].show(P(t, a + .1, a + .3) * (1 - P(t, e - .1, e + .05)), eBack(P(t, a + .1, a + .55))); });
    const put = (m, n, dx = 1.9) => { m.position.copy(n.position); m.position.x += dx; m.position.y += 1.35; m.position.z += .6; }, bye = 1 - P(t, VSINK - .2, VSINK);
    put(vStat[0], VN[5]); vStat[0].show(P(t, 914.1, 914.25) * (1 - P(t, 916.6, 916.75)), eBack(P(t, 914.1, 914.6))); put(vStat[1], VN[5]); vStat[1].show(P(t, 916.75, 916.9) * bye, eBack(P(t, 916.75, 917.2))); put(vStat[2], VN[7]); vStat[2].show(P(t, 916.1, 916.25) * bye, eBack(P(t, 916.1, 916.6)));
    [[913.9, 915.6], [915.6, 916.7], [916.7, VSINK]].forEach(([a, e], i) => { vRound[i].position.set(-4.4, 8.4, -2); vRound[i].show(P(t, a, a + .15) * (1 - P(t, e - .1, e)), eBack(P(t, a, a + .45))); });
    vRing.go(V.copy(VN[5].position), P(t, 914.1, 914.9), 4.5); vRing.rotation.x = 0; vRing.position.z += .4; vLand.go(at(702, 700, .12).setX(-VDX), P(t, VSINK + .95, VSINK + 2.1), 9);
    lamp.position.set(5, 9, 7); lamp.color.set("#fff0d8"); lamp.intensity = 50 * fade(t, 900, VSINK + .6, .6); lamp2.position.set(-4, 8, 6); lamp2.color.copy(BLUE); lamp2.intensity = 40 * fade(t, 900, VSINK + 1, .6);
  }
  if (sig0.visible) {
    const now0 = NAV.filter((a) => t >= a).length - 1, off = 1 - eIO(P(t, 646.9, 647.5));
    tabs.forEach((o, i) => { o.top.map = tabTex[now0]; const a = NAV[i], b = NAV[i + 1] ?? 647, on = i ? fade(t, a - .3, b - .05, .28) : fade(t, 640.6, b - .1, .25); o.up((eBack(P(t, 640.4 + i * .08, 640.9 + i * .08)) * .35 + eBack(on) * .9) * off, on * off); const m = tabSigns[i]; m.position.copy(o.home); m.position.x -= 1.2; m.position.y = 2.7; m.show(on, eBack(on)); });
    const q = NAV[Math.max(1, now0 + (t > (NAV[now0 + 1] ?? 1e9) - .2 ? 1 : 0))]; tabRing.go(V.copy(tabs[NAV.indexOf(q)].home).setY(1.45), P(t, q - .15, q + .65), 2.6);
    const up = eIO(P(t, 647.9, 649.4)) * (1 - eIO(P(t, 655.2, 655.95)));
    USES.forEach((g, i) => {
      const solo = t < USES[0].solo[0] ? 1 : fade(t, g.solo[0] - .1, g.solo[1] + .1, .2), last = P(t, USES[2].solo[1], USES[2].solo[1] + .2), show = Math.max(solo, last), flatten = eIO(P(t, 651.5, 652.1)); g.visible = up > .002; g.position.y = .05 + mix((i + 1) * 1.9, .5 + i * .06, flatten) * up;
      g.ink.material.opacity = Math.min(1, up * 2) * show; g.pane.material.opacity = .1 * up * show; g.edge.material.opacity = up * mix(.12, 1, show);
      const a = 649 + i * .3; g.tag.position.set(SW / 2 - 2.4, g.position.y + .5 + (flatten ? 0 : 0), mix(-SH / 2 + .4, -SH / 2 + 1 + i * 1.75, flatten)); g.tag.show(Math.min(P(t, a, a + .15), 1 - P(t, 655.2, 655.5)) * mix(.28, 1, show), eBack(P(t, a, a + .45)) * mix(.9, 1.08, show));
    });
    lamp.position.set(8, 6, 6); lamp.color.copy(GOLD); lamp.intensity = 24 * fade(t, 640.6, 647, .5); lamp2.position.set(0, 9, 6); lamp2.color.set("#dfe9ff"); lamp2.intensity = 40 * up;
  }
  if (skola.visible) {
    verdicts.forEach((m) => { const f = eBack(P(t, m.a, m.a + .5)); m.position.copy(m.p); m.position.y += .3 + f * .7; m.show(Math.min(P(t, m.a, m.a + .15), 1 - P(t, 208.3, 208.8)), Math.max(.01, f)); });
    const bye = 1 - eIn(P(t, 215.7, 216.5));
    glass.forEach((g, i) => {
      const a = 208.7 + i * .32, up = eBack(P(t, a, a + .6)) * bye, paid = 211.3 + i * .75; g.visible = up > .01; g.position.copy(g.p); g.position.y = .02 + Math.sin(clamp(P(t, paid + .5, paid + .95)) * Math.PI) * .5; g.rotation.y = Math.sin(t * 1.1 + i) * .22 + eIO(P(t, paid + .4, paid + 1.2)) * Math.PI * 2; g.scale.setScalar(Math.max(.01, up));
      g.tag.position.copy(g.p).add(V.set(0, 4.3, 0)); g.tag.show(Math.min(P(t, a + .4, a + .6), 1 - P(t, 213.5, 213.8)), eBack(P(t, a + .4, a + .8)));
    });
    coins.forEach((m) => {
      const a = 209.5 + m.k * .09 + m.s * .13, fall = P(t, a, a + .35), base = at(GX[m.s], CY, .09 + m.k * .155), top = 7 - m.k, pay = 211.3 + m.s * .75 + top * .055;
      m.visible = fall > 0 && bye > .01; m.position.copy(base); m.position.y += (1 - eIn(fall)) * 7; m.rotation.set(0, 0, 0); m.scale.setScalar(Math.max(.01, bye));
      if (m.k > 0) { const f = eIO(P(t, pay, pay + .55)); const to = at(GX[m.s] + 118, GY + 40, .09 + top * .155); m.position.lerp(to, f); m.position.y += Math.sin(f * Math.PI) * 2.6; m.rotation.x = f * Math.PI * 4; }
      else { const f = eIO(P(t, 214, 214.7)), to = at(GX[1] + (m.s - 1) * 125, CY, .75 + Math.sin(t * 3 + m.s) * .06); m.position.lerp(to, f); m.rotation.x = f * Math.PI / 2 - f * .5; m.rotation.y = f * Math.sin(t * 2 + m.s) * .4; m.scale.multiplyScalar(1 + f * .35); }
    });
    coinBurst.fire(t, 214.65, 1);
    sum0.position.copy(at(660, CY, 2.3)); sum0.show(fade(t, 210.6, 211.6, .25), eBack(P(t, 210.6, 211)));
    sum1.position.copy(at(660, GY - 60, 5.1)); sum1.show(Math.min(P(t, 213.6, 213.8), 1 - P(t, 215.7, 216.1)), eBack(P(t, 213.6, 214.1)));
    sum2.position.copy(at(660, CY + 260, .5)); sum2.show(Math.min(P(t, 214.7, 214.9), 1 - P(t, 215.9, 216.3)), eBack(P(t, 214.7, 215.2)));
    const l = eIO(P(t, ...LAYER)), back = eIO(P(t, 219.6, 220.6)); layerG.visible = l > 0 && t < RIGHT; layerG.position.set(0, .04 + 1.1 * l * (1 - back * .97), 0); layerG.rotation.set(0, 0, 0);
    pane.material.opacity = .13 * l * (1 - back); frame.material.opacity = l * (1 - back); facit.material.opacity = P(t, LAYER[0], LAYER[0] + .8); facit.material.color.copy(hot("#1d63ff", mix(1.5, .9, back)));
    facitSign.position.copy(at(700, 1500, 1.4)); facitSign.show(fade(t, 217.6, 219.8, .3), eBack(P(t, 217.6, 218.1)));
    if (l > 0) { lamp2.position.set(0, 1.6, 4); lamp2.color.copy(BLUE); lamp2.intensity = 34 * l * (1 - back); }
    rightBurst.fire(t, RIGHT + .1, 1.4); rightSign.position.copy(at(760, ROWY[3] + 60, 1.3)); rightSign.show(P(t, RIGHT + .15, RIGHT + .3), eBack(P(t, RIGHT + .15, RIGHT + .65)));
    const g = Math.max(pulse(t, 214.75, .35), pulse(t, RIGHT + .2, .3)); if (g > .01) { lamp.position.copy(at(560, t > 220 ? ROWY[3] + 100 : CY, 2)); lamp.color.copy(GOLD); lamp.intensity = 90 * g; }
  }
  if (bygg.visible) {
    const sink = 1 - eIO(P(t, 77.6, 78.9)), g = (a, b) => eIO(P(t, a, b)) * sink;
    blue.forEach((m, i) => { m.draw(eIO(P(t, 60 + i * .22, 61.5 + i * .22))); m.material.opacity = 1 - P(t, 65.4, 66.4); if (m.material.opacity <= 0) m.visible = false; m.position.y = P(t, 62, 64) * .25; });
    mmSign[0].position.copy(at((X0 + X1) / 2, 130, 1.1)); mmSign[1].position.copy(at(1330, 520, 1.1)); mmSign.forEach((m, i) => m.show(fade(t, 60.8 + i * .4, 63.5, .3), eBack(P(t, 60.8 + i * .4, 61.4 + i * .4))));
    walls.visible = t > 64.2 && sink > 0; walls.scale.y = Math.max(.002, g(64.4, 66.8)); walls.position.y = walls2.position.y = .02; walls2.visible = walls.visible; walls2.scale.y = walls.scale.y * mix(1, .16, eIO(P(t, 72, 73.2)));
    const drop3 = (a) => (1 - eOut(P(t, a, a + .9))) * 13, land = (a) => t > a;
    stove.visible = land(66.6) && sink > .02; stove.position.y = drop3(66.6); stove.scale.setScalar(Math.max(.01, sink)); lava.visible = land(67.3) && sink > .02; lava.position.y = drop3(67.3); lava.scale.y = Math.max(.01, sink);
    for (const m of [outer, inner]) { m.visible = t > 66.7 && sink > .02; m.scale.y = Math.max(.01, g(66.7, 67.5)); }
    roof.visible = t > 68.6 && t < 73.4; const down = eOut(P(t, 68.6, 70.2)), off = eIO(P(t, 71.6, 73.3)); roof.position.y = HM + (1 - down) * 15 + off * 15; const rc = at((X0 + X1) / 2, (Y0 + Y1) / 2); roof.position.x = rc.x + off * 4; roof.position.z = rc.z - off * 14; roof.rotation.z = -off * .35;
    // Closed along the wall; the sauna door opens inward until the third revision turns it
    outer.visible = outer.visible && t < 73; outer.scale.y *= 1 - eIO(P(t, 72, 73)) * .84;
    outer.rotation.y = Math.PI / 2 + eIO(P(t, 71.8, 72.8)) * 1.25;
    inner.position.copy(at(XW, 597)); inner.rotation.y = Math.PI / 2 + eIO(P(t, 73.9, 75.4)) * 1.4;
    forest.forEach((m) => { const k = eOut(P(t, 63.2 + m.d, 64.9 + m.d)) * (1 - eIn(P(t, 77.6, 78.6))); m.visible = k > 0; m.scale.setScalar(Math.max(.001, k * m.s)); m.rotation.z = Math.sin(t * .8 + m.d * 9) * .012; });
    const lit = P(t, 67.6, 68.4) * sink, fl = .82 + .18 * Math.sin(t * 17) * Math.sin(t * 7.3) + .08 * Math.sin(t * 31); fireM.color.copy(hot("#ff7a1e", 4.4 * lit * fl + .01));
    if (lit > 0) { lamp.position.copy(at(800, 460, 2.2)); lamp.color.set("#ff9340"); lamp.intensity = 95 * lit * fl; lamp2.position.copy(at(1080, 520, 5.2)); lamp2.color.set("#ffb469"); lamp2.intensity = 34 * lit; }
    steam(t, P(t, 68.4, 69.6) * sink); chimney(t, P(t, 70.2, 71) * (1 - P(t, 71.4, 72)));
    if (t > 64) S.key.intensity = 1.7;
  }
  if (bygg2.visible) {
    remark.position.copy(at(760, 300, .9)); remark.show(fade(t, 264.7, 266.4, .25), eBack(P(t, 264.7, 265.1)));
    turn.draw(eIO(P(t, 266.9, 268.2))); turned.position.copy(at(560, 330, .9)); turned.show(P(t, 268, 268.2), eBack(P(t, 268, 268.5)));
    const g = fade(t, 266.8, 271, .6); lamp.position.copy(at(560, 520, 1.6)); lamp.color.copy(ORANGE); lamp.intensity = 16 * g;
  }
  if (garage.visible || ops.visible || kons0.visible || sig0.visible) S.rim.intensity = .05;
  if (garage.visible) {
    for (const g of ALTS) {
      const mine = g.k === "B", bye = 1 - eIO(P(t, mine ? 512.9 : 509.8, mine ? 513.4 : 510.4)), hop = mine ? pulse(t, 512.7, .16) * .5 : 0;
      g.parts.forEach((b, i) => { const a = g.a + i * .17, f = P(t, a, a + .38); b.visible = f > 0 && bye > .01; b.position.y = b.home + (1 - eIn(f)) * 9 + hop * (1 + i * .3); }); g.scale.setScalar(Math.max(.01, bye));
      const a = g.a + .75, o = Math.min(P(t, a, a + .15), 1 - P(t, mine ? 512.9 : 509.7, mine ? 513.1 : 509.9)); g.tag.position.copy(g.position); g.tag.position.y = g.top + .75 + hop * 1.6; g.tag.show(o, eBack(P(t, a, a + .45)) * (mine ? 1 + .25 * P(t, 510.3, 510.8) : 1));
      g.cost.position.copy(g.position); g.cost.position.z += 2.9; g.cost.position.y = .35; g.cost.show(Math.min(P(t, a + .2, a + .4), 1 - P(t, 509.7, 509.9)), eBack(P(t, a + .2, a + .6)));
    }
    const gap = .75 * (1 - eIO(P(t, 515.6, 516.3))); let y = .03;
    slab.forEach((b, i) => { const f = P(t, b.a, b.a + .5); b.visible = f > 0; b.position.copy(at((G.x0 + G.x1) / 2, (G.y0 + G.y1) / 2)); b.position.y = y + b.h / 2 + (1 - eOut(f)) * 9; y += b.h + gap; b.tag.position.set(b.position.x - 1.2, b.position.y, b.position.z + (G.y1 - G.y0) / 2 * CM + .25); b.tag.show(Math.min(P(t, b.a + .45, b.a + .6), 1 - P(t, 516.2, 516.5)), eBack(P(t, b.a + .45, b.a + .85))); });
    const on = fade(t, 504.4, 510, .6); lamp.position.set(-6, 7, 9); lamp.color.set("#fff0d8"); lamp.intensity = 70 * on + 80 * fade(t, 513.4, 516.6, .4); lamp2.position.set(9, 6, 7); lamp2.color.copy(BLUE); lamp2.intensity = 50 * on;
  }
  if (ops.visible) {
    const up = eOut(P(t, 520, 521.3)), fly = eIO(P(t, 520.9, 522.4)), lit = P(t, 522.2, 522.6), out = eIO(P(t, 523.4, 525.2)) * (1 - eIO(P(t, 527.7, 528.7)));
    desk.position.y = 8.9 - (1 - up) * 22; desk.updateMatrixWorld();
    screenM.material.map = t >= OFF && t < ON ? shotOff : shotOn; screenM.material.color.setScalar(mix(.015, .92, lit) * mix(1, .035, out));
    V.set(SX, SY, .05).applyMatrix4(desk.matrixWorld); sheetCard.visible = t > 520.3 && t < 522.6; sheetCard.position.set(mix(0, V.x, fly), mix(.3 + eOut(P(t, 520.3, 521)) * 2.5, V.y, fly) + Math.sin(fly * Math.PI) * 2, mix(0, V.z, fly)); sheetCard.rotation.set(mix(-Math.PI / 2, 0, fly), 0, 0); sheetCard.scale.setScalar(mix(.25, .85, eOut(P(t, 520.3, 521))) + .15 * fly); sheetCard.material.opacity = Math.min(P(t, 520.3, 520.5), 1 - P(t, 522.4, 522.6));
    layers.forEach((g, i) => {
      g.visible = out > .001; g.position.set(SX, SY, .06 + (1.2 + i * 2.1) * out); g.ink.material.opacity = Math.min(1, out * 3); g.edge.material.opacity = out * .7; g.pane.material.opacity = out * .045;
      g.tag.position.set(SX + SWI / 2 - 2, SY + SHE / 2 + .55 + (i % 2) * .95, g.position.z).add(desk.position); const a = 524.6 + i * .16; g.tag.show(Math.min(P(t, a, a + .15), 1 - P(t, 527.6, 527.9)), eBack(P(t, a, a + .45)));
    });
    const k = fade(t, 528.7, 531.3, .25); row.material.opacity = k; rowGlow.material.opacity = .12 * k + .4 * (pulse(t, OFF, .12) + pulse(t, ON, .12)); row.visible = rowGlow.visible = k > 0;
    lamp.position.set(0, 9, -4); lamp.color.set("#dfe9ff"); lamp.intensity = 60 * lit * (1 - out * .6) + 60 * pulse(t, 522.4, .2); lamp2.position.set(-8, 6, 2); lamp2.color.copy(BLUE); lamp2.intensity = 40 * out;
  }
  if (kal.visible) {
    const inn = eOut(P(t, 89, 90.4)), out = eIn(P(t, 98.6, 99.9)); phone.visible = inn > 0 && out < 1; phone.position.set(13.6 + (1 - inn) * 20 + out * 20, 6.6, -1.5); phone.rotation.y = -.42 - (1 - inn) * 1.6;
    pg.fillStyle = "#f7f9fc"; pg.fillRect(0, 0, 760, 1620); pg.fillStyle = "#0F2240"; pg.textBaseline = "alphabetic"; pg.font = '800 74px "Barlow Semi Condensed"'; pg.fillText("MÅN 14 DECEMBER", 50, 160); pg.font = "500 32px Inter"; pg.fillStyle = "#5a6b84"; pg.fillText("Kalender", 50, 216);
    for (let h = 8; h <= 17; h++) { const y = 330 + (h - 8) * 128; pg.strokeStyle = "#dde4ee"; pg.lineWidth = 2; pg.beginPath(); pg.moveTo(130, y); pg.lineTo(740, y); pg.stroke(); pg.font = "500 28px Inter"; pg.fillStyle = "#8494ab"; pg.fillText(String(h).padStart(2, "0"), 58, y + 10); }
    EV.forEach((e, i) => { const c = cards[i], k = e[5] ? 1 : eBack(P(t, c.go + 1.25, c.go + 1.65)); if (k <= 0) return; pg.save(); const y = 330 + (e[2] - 8) * 128 + 4, h = Math.max(62, e[3] * 128 - 8); pg.translate(435, y + h / 2); pg.scale(k, k); eventCard(pg, e, -300, -h / 2, 600, h); pg.restore(); }); pt.needsUpdate = true;
    for (const c of cards) {
      const f = P(t, c.go, c.go + 1.3), e = eIO(f); c.visible = f > 0 && f < 1; const u = c.fromPhone ? 1 - e : e; c.position.copy(c.curve.getPoint(u)); const s = c.fromPhone ? fade(f, 0, 1, .14) : fade(f, 0, 1.0, .14); c.scale.setScalar(Math.max(.01, s) * 1.05);
      c.quaternion.setFromEuler(new THREE.Euler(mix(-1.5, -.16, u), mix(0, -.42, u) + Math.sin(e * Math.PI) * .5, Math.sin(e * Math.PI) * .25)); c.trail.draw(e, clamp(e * 1.6 - .75)); if (f >= 1) c.trail.visible = false;
      if (c.visible) { lamp.position.copy(c.position).y += 1; lamp.color.copy(c.fromPhone ? BLUE : GOLD); lamp.intensity = 40 * s; }
    }
  }
  if (kons.visible) {
    const sink = 1 - eIO(P(t, 111.8, 113)), a = eIO(P(t, 104.6, 105.9)) * sink, b = eIO(P(t, 106.6, 108.2)) * sink, beat = 1 + Math.sin(t * 3.2) * .06;
    nowG.visible = t > 104; nowG.top.draw(eIO(P(t, 104.1, 105.1))); nowG.body.scale.z = Math.max(.001, a * 1.1); nowG.body.visible = a > 0; nowG.top.position.y = .04 + a * 1.1; nowG.top.visible = nowG.top.visible && sink > 0;
    goalG.visible = b > 0; goalG.top.draw(eIO(P(t, 106.5, 107.6))); goalG.body.scale.z = Math.max(.001, b * 2.6 * beat); goalG.top.position.y = .05 + b * 2.6 * beat;
    numbers.forEach((m, i) => { const q = 101.45 + i * .72, f = eBack(P(t, q, q + .4)); m.position.copy(spotR(i, NOW[i], .7 + a * 1.2)); m.show(Math.min(P(t, q, q + .1), 1 - P(t, 106.5, 106.9)), Math.max(.01, f)); });
    goals.forEach((m, i) => { const q = 107.4 + i * .16, f = eBack(P(t, q, q + .4)); m.position.copy(spotR(i, GOAL[i] + .45, .7 + b * 2.7)); m.show(Math.min(P(t, q, q + .1), 1 - P(t, 109.2, 109.5)), Math.max(.01, f)); });
    gaps.forEach((m, i) => { const q = 109.4 + i * .14, f = eBack(P(t, q, q + .4)); m.position.copy(spotR(i, GOAL[i] + .45, .7 + b * 2.7)); m.show(Math.min(P(t, q, q + .1), 1 - P(t, 111.6, 112.2)), Math.max(.01, f)); });
    if (a > 0) { lamp2.position.copy(at(...RC, 1.6)); lamp2.color.copy(BLUE); lamp2.intensity = 18 * a; lamp.position.copy(at(...RC, 4.4)); lamp.color.copy(GOLD); lamp.intensity = 20 * b * beat; }
  }
  if (karta.visible) {
    for (const m of houses) {
      const up = eBack(P(t, CITY1 + m.d * 1.3, CITY1 + .9 + m.d * 1.3)), off = eIO(P(t, 119.4, 120.4)), up2 = eBack(P(t, CITY2 + m.d * 1.5, CITY2 + .8 + m.d * 1.5)) * .55;
      const k = t < CITY2 ? up * (1 - off) : up2; m.visible = k > .004; m.scale.y = Math.max(.001, k * m.h); m.position.y = .015;
    }
    const bad = Math.max(fade(t, 117.8, 120.2, .3), P(t, CITY2, CITY2 + .5)); brf.material = bad > 0 ? hit : clay; hit.emissiveIntensity = .5 + .5 * Math.sin(t * 6);
    const dIn = eBack(P(t, 117.2, 117.9)), dry = P(t, 118.4, 119.5); drop.visible = dIn > 0 && dry < 1; drop.position.copy(dropAt); drop.position.y += Math.sin(t * 2.4) * .12; drop.scale.set(1, 1, 1).multiplyScalar(Math.max(.01, dIn * mix(1, .12, eIn(dry)) * .95)); drop.scale.x *= 1 + Math.sin(t * 9) * .02;
    dropBurst.fire(t, 119.45, 1.2); noWater.position.copy(SP).y = 2.2; noWater.position.x += .2; noWater.show(fade(t, 118.7, 120.6, .25), eBack(P(t, 118.7, 119.2)));
    if (drop.visible) { lamp2.position.copy(drop.position).z += 1.5; lamp2.color.set("#4a9bff"); lamp2.intensity = 26 * dIn; }
    alarm.forEach((m, i) => m.go(at(...SQ, .06 + i * .004), t > 124.3 && t < 128 ? ((t - 124.3) * .9 + i / 3) % 1 : 0, 3.4));
    const f1 = eIO(P(t, 126.6, 128.4)); wMat.draw(f1); const pin1 = eBack(P(t, 128.1, 128.7)); pMat.visible = pin1 > 0; pMat.scale.setScalar(Math.max(.01, pin1 * .8)); pMat.position.y = .1 + (1 - eOut(P(t, 128.1, 128.6))) * 4;
    sMat.position.copy(pMat.position).add(V.set(0, 3.1, 0)); sMat.show(P(t, 128.5, 128.8), eBack(P(t, 128.5, 129)));
    if (f1 > 0 && f1 < 1) { lamp.position.copy(wMat.curve.getPoint(f1)).y += .8; lamp.color.copy(GOLD); lamp.intensity = 22; }
  }
  if (konst.visible) {
    areas.forEach((g, i) => {
      const k = eBack(P(t, g.a, g.a + .8)), n = STEPS.filter((a) => t >= a + i * .1).length, hit = STEPS.reduce((m, a) => m + pulse(t, a + i * .1 + .1, .16), 0);
      g.visible = t > g.a; g.face.material.map = g.maps[n]; g.scale.setScalar(Math.max(.01, k) * (1 + hit * .045)); g.position.set(mix(0, g.x, k), mix(.4, g.y, k) + Math.sin(t * 1.4 + i) * .06, mix(-2, -3.5, k) + hit * .3); g.rotation.y = -g.x * .01;
    });
  }
  if (konst2.visible) {
    cells.forEach((o) => { const on = o === CELL, p = eBack(P(t, o.a, o.a + .5)); o.up(t < OPEN ? p * .35 + (on ? eBack(P(t, 722.9, 723.4)) * 1.3 : 0) + Math.sin(t * 2.2 + o.a * 9) * .06 * p : 0, on ? P(t, 722.9, 723.3) : 0); });
    tapRing3.go(V.copy(CELL.home).setY(1.8), P(t, 724.05, 724.8), 5);
    artCards.forEach((g, i) => { const k = eBack(P(t, g.a, g.a + .8)); g.visible = t > g.a; g.scale.setScalar(Math.max(.01, k)); g.position.set(mix(0, g.to.x, k), mix(.4, g.to.y, k) + Math.sin(t * 1.5 + i) * .07, mix(-2, g.to.z, k)); g.rotation.y = -g.to.x * .008; });
  }
  if (bered.visible) {
    const sink = 1 - eIO(P(t, 157.8, 159)); bars.forEach((m, i) => { const a = 152.2 + i * .22, k = eBack(P(t, a, a + .9)) * sink; m.visible = k > .004; m.scale.y = Math.max(.001, k * m.full); m.position.y = m.scale.y / 2; if (i === 0) m.material.emissiveIntensity = .5 + .6 * Math.max(0, Math.sin(t * 5)); m.s.position.copy(m.e); m.s.position.x += 1.75; m.s.position.y = m.scale.y * .6; m.s.show(Math.min(P(t, a + .5, a + .8), 1 - P(t, 157.6, 158)), eBack(P(t, a + .5, a + 1))); });
    fan.forEach((m, i) => { const k = eOut(P(t, 154 + i * .25, 155.6 + i * .25)) * sink; m.visible = k > 0; m.position.set(mix(0, -11 + i * 11, k), mix(.3, 7.4 + (i === 1 ? 1 : 0), k), mix(0, -15.5, k)); m.rotation.set(mix(-1.57, -.12, k), mix(0, (1 - i) * .35, k), 0); m.scale.setScalar(Math.max(.01, k)); });
    lamp.position.copy(bars[0].position).y += 1.6; lamp.position.z += .5; lamp.color.set("#ff6a3c"); lamp.intensity = 26 * P(t, 153, 154) * sink * (.6 + .4 * Math.sin(t * 5)); lamp2.position.set(3, 7, 0); lamp2.color.copy(BLUE); lamp2.intensity = 45 * sink * P(t, 153, 154);
  }
  if (forrad.visible) {
    wares.forEach((g, i) => { const k = eBack(P(t, g.a, g.a + .8)), off = eIn(P(t, 773.7 + i * .05, 774.4 + i * .05)); g.visible = t > g.a && off < 1; g.scale.setScalar(Math.max(.01, k * (1 - off))); g.position.set(mix(0, g.to.x, k * (1 - off)), mix(.4, g.to.y, k * (1 - off)) + Math.sin(t * 1.5 + i) * .07, mix(-2, g.to.z, k * (1 - off))); g.rotation.y = -g.to.x * .008; });
    lacks.show(P(t, 776.3, 776.5) * (1 - P(t, 777.1, 777.3)), eBack(P(t, 776.3, 776.7)));
    stock.forEach((o, i) => { const k = t > INV ? eBack(P(t, 777.6 + i * .15, 778.1 + i * .15)) * (1 - eIO(P(t, 778.3, 778.8))) : 0; o.up(k * .8, i === 2 ? clamp(k) : 0); });
    needs.forEach((o, i) => { const k = t > NEED && t < MATCH ? eBack(P(t, 781.8 + i * .16, 782.4 + i * .16)) * (1 - eIO(P(t, 784.8, 785.2))) : 0; o.up(k * (1.5 - i * .26), i === 0 ? clamp(k) : 0); urgency[i].position.copy(o.home).add(V.set(5.6, k * (1.5 - i * .26) + .5, 0)); urgency[i].show(P(t, 782.2 + i * .16, 782.5 + i * .16) * (1 - P(t, 784.6, 784.8)), eBack(P(t, 782.2 + i * .16, 782.7 + i * .16))); });
    [[okAt, 779.75], [swapAt, 780.95], [helpAt, 787.05]].forEach(([q, a], i) => tick[i].go(V.copy(q).setY(.1), P(t, a, a + .75), 2.8));
    helper.show(P(t, 787.1, 787.4), eBack(P(t, 787.1, 787.6)));
  }
  if (sig.visible) {
    const sink = 1 - eIO(P(t, 165, 166.3)), hAt = (x, y) => { let best = 1e9, h = 0; for (const m of tiles) { const p = m.position, q = at(x, y), d = (p.x - q.x) ** 2 + (p.z - q.z) ** 2; if (d < best) { best = d; h = m.position.y; } } return h; };
    for (const m of tiles) { const k = eIO(P(t, 159.7 + m.d, 161.2 + m.d)) * sink; m.visible = k > .002; m.position.y = .02 + k * m.h + Math.sin(t * 1.6 + m.d * 8) * .07 * k; }
    const lit = P(t, 161.4, 162.4) * sink; links.visible = lit > 0; links.material.opacity = lit * .75;
    if (lit > 0) { D.lines.forEach(([x0, y0, x1, y1], i) => { const a = at(x0, y0, 0), b = at(x1, y1, 0); if (seek.lh === undefined) seek.lh = []; const k = seek.lh[i] ||= [near(x0, y0), near(x1, y1)]; linkPos.set([a.x, k[0].position.y + .1, a.z, b.x, k[1].position.y + .1, b.z], i * 6); }); links.geometry.attributes.position.needsUpdate = true; }
    beads.forEach((m, i) => { const [x0, y0, x1, y1] = m.l, f = ((t * .55 + i * .137) % 1); m.visible = lit > 0; const k = m.n ||= [near(x0, y0), near(x1, y1)]; m.position.copy(at(mix(x0, x1, f), mix(y0, y1, f), mix(k[0].position.y, k[1].position.y, f) + .1)); m.scale.setScalar(Math.max(.01, lit * Math.sin(f * Math.PI))); });
    lamp2.position.set(0, 9, 3); lamp2.color.copy(BLUE); lamp2.intensity = 34 * lit; lamp.position.set(-4, 1, 6); lamp.color.copy(GOLD); lamp.intensity = 20 * lit;
  }
  if (final.visible) {
    orbit.forEach((m, i) => {
      const n = orbit.length, inn = eOut(P(t, 166.6 + i * .13, 168.4 + i * .13)), suck = eIn(P(t, SUCK + i * .05, BANG - .15 + i * .012)), a = i / n * Math.PI * 2 + (t - 166) * .42 + suck * 3.4, R = mix(3, 17, inn) * (1 - suck);
      m.visible = inn > 0 && suck < 1; m.position.set(Math.sin(a) * R, mix(.5, 6.4, inn) * (1 - suck) + Math.sin(t * 1.4 + i) * .3 * (1 - suck) + Math.sin(suck * Math.PI) * 3, Math.cos(a) * R * .8 - 1); m.rotation.set(-.08 - suck * 1.5, a * 1 + Math.PI * 0, suck * 2); m.rotation.order = "YXZ"; m.scale.setScalar(Math.max(.01, inn * mix(1, .12, suck)));
    });
    halo.fire(t, BANG, 2.4); halo2.fire(t, BANG + .08, 2.8); waves.forEach((w, i) => w.go(at(702, 936, .05 + i * .01), P(t, BANG + i * .14, BANG + 1.7 + i * .22), 30));
    lamp.position.set(0, 3.5, 0); lamp.color.copy(GOLD); lamp.intensity = 60 * P(t, 167, 169) * (1 - P(t, BANG, BANG + .2)) + 420 * pulse(t, BANG + .05, .28) + 26 * P(t, 173.4, 175); lamp2.position.set(-6, 6, 8); lamp2.color.copy(BLUE); lamp2.intensity = 60 * P(t, 167, 169);
  }

  const zap = Math.max(pulse(t, BANG, .22), pulse(t, TOUCH, .18) * .5, ...FLIPS.map((x) => pulse(t, x, .06) * .12), ...SEG.map((x) => pulse(time, x.start, .06) * .12));
  S.shoot(time, { focus, aperture, zap, strength: .5 + pulse(t, BANG, .3) * .9 });

  // Words
  let any = 0;
  BEATS.forEach(([a, b], i) => {
    const f = a >= sg.from && a < sg.to ? fade(t, a, Math.min(b, sg.to), .3) : 0, d = beatEls[i]; d.style.opacity = f; d.style.display = f > 0 ? "block" : "none"; any = Math.max(any, f); if (f <= 0) return;
    d.lines.forEach((s, k) => { s.style.transform = `translateY(${(1 - eOut(P(t, a + k * .12, a + .65 + k * .12))) * 105}%)`; }); d.b.style.opacity = P(t, a + .45, a + .9);
  });
  stones(time, sg, t);
  ask(time, sg, t);
  const wide = { final: .75 * (1 - P(t, 171.3, 171.9)) };
  $("scrim").style.opacity = sg.name === "ink" ? mix(mix(Math.max(any, .8), .12, fade(t, 703.1, 707.6, .6)), .3, fade(t, 698.6, 702.6, .5)) : sg.name === "konst2" ? mix(1, .3, fade(t, 728.2, 733.4, .5)) : sg.name === "forrad" ? mix(1, .35, fade(t, 768, 774.3, .6)) : sg.name === "konst" ? .35 : sg.name === "sigvad" ? mix(1, .5, fade(t, 900, 918.4, .8)) : sg.name === "plan" ? mix(1, .3, fade(t, 743, 750, .8)) : sg.name === "konsult0" ? mix(1, .12, fade(t, 622.2, 631, .8)) : Math.max(any, wide[sg.name] ?? .8);
  const first = FILM ? SEG.find((s) => s.name.startsWith("in-")).end : seg("ink").start, last = FILM ? seg("slut").start - 6 : seg("final").start;
  rail.style.opacity = Math.min(P(time, first + .3, first + 1.1), 1 - P(time, last + .3, last + 1)); $("corner").style.opacity = Math.min(P(time, first + .5, first + 1.3), 1 - P(time, last + 4.5, last + 5.1), 1 - (sg.name === "kalender" ? fade(t, 89.2, 99.6) : sg.name === "konst2" ? fade(t, 728.3, 734.6) : sg.name === "plan" ? fade(t, 743.2, 750) : sg.name === "konst" ? fade(t, 139.2, 149.8) : sg.name === "sigvad" ? fade(t, 900, 918.8) : sg.name === "forrad" ? fade(t, 770.1, 774.6) : sg.name === "ops" ? fade(t, 520.2, 531.4) : 0)) * .95;
  if (FILM) rail.style.display = "none";
  RAIL.forEach(([, a, b], i) => { const s0 = seg(a).start, s1 = seg(b).end; railEls[i].className = time >= s0 && time < s1 ? "on" : ""; railEls[i].querySelector("b").style.width = P(time, s0, s1) * 100 + "%"; });
  $("credit").style.opacity = sg.name === "karta" ? fade(t, T.karta + .2, 131.6, .3) : 0;
  $("intro").style.opacity = 1 - eIO(P(time, SEG[0].end - .1, SEG[0].end + .3)); $("intro").style.transform = `scale(${mix(1, 1.03, P(time, 0, SEG[0].end + .6))})`;
  const e = P(time, seg("slut").start - .32, seg("slut").start - .02); $("end").style.opacity = e; $("end").style.transform = `scale(${mix(1.05, 1, eOut(P(time, seg("slut").start - .32, seg("slut").start + .6)))})`;
}
const near = (x, y) => { const q = at(x, y); let b = 1e9, r = tiles[0]; for (const m of tiles) { const d = (m.position.x - q.x) ** 2 + (m.position.z - q.z) ** 2; if (d < b) { b = d; r = m; } } return r; };
window.seek = seek;
seek(5); seek(20);
window.gpu = (() => { const g = S.renderer.getContext(), x = g.getExtension("WEBGL_debug_renderer_info"); return x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : "?"; })();
window.ready = true;
