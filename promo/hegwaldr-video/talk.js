// The word: the viking of today at the same desk, without helmet. He says two changes, the page follows, and he signs with the mark.
// Everything a pure function of s, the seconds since the scene began. The desk's scale (today.js): 8 units are a metre.
import * as THREE from "three";
import { figure, lines, G } from "./figure.js";
import { clamp, P, mix, eIO, eOut, sm, rng, axe, shield, scene } from "./world.js";
import { camera } from "./lens.js";
import { desk, first, pen, at, canvas, tex, std, oak, env, atDesk, SW, SH, PW, PH, TABLE } from "./today.js";
const V = (x, y, z) => new THREE.Vector3(x, y, z), M = 8, UP = V(0, 1, 0), pan = (a, b, k) => a.clone().lerp(b, k);
// The two spoken lines: when, the words, when each word comes, and how loud the take is ten times a second
export const SAYS = [
  { at: 4.1, text: "Ändra tredje mars till tionde mars.", told: [0, .48, .78, 1.10, 1.50, 1.94], loud: [.2, .93, .45, .75, .85, .17, .09, 1, .55, .49, .52, .32, .16, .11, .64, .41, .19, .12, .37, .48, .36, .44, .47, .37, .23, .15, .02] },
  { at: 7.6, text: "Lägg till: Vi hörs varje vecka.", told: [0, .30, .78, .88, 1.10, 1.34], loud: [.13, .88, .56, .44, .92, .42, .14, .19, .73, .9, .28, 1, .72, .46, .7, .13, .28, .12, .04] },
];
const talk = new THREE.Group(); talk.visible = false; desk.add(talk);
const voiceAt = (s) => { for (const q of SAYS) { const i = (s - q.at) * 10 - .5, a = Math.floor(i); if (i > -1 && a < q.loud.length) return mix(q.loud[a] || 0, q.loud[a + 1] || 0, i - a); } return 0; };

// ---- the man: the viking's figure with a pen in his hand. His jaw follows the voice
const man = await figure("idag"), parts = (await (await fetch("../out/hegwaldr/idag.json")).json()).parts, jaw = { value: 0 }, helmet = new THREE.Group(); talk.add(man.root);
const JAW = "uniform float jaw;\nvec3 jawMove(vec3 p){float k=smoothstep(1.6075,1.6005,p.y)*smoothstep(1.46,1.54,p.y)*smoothstep(.055,.135,p.z)*smoothstep(.085,.035,abs(p.x));return k*vec3(0.,mix(.0108,-.0050,jaw),mix(.0012,-.0022,jaw));}\n";
man.root.children.forEach((m, i) => { const n = parts[i].name;
  if (/^(hjalm|nitar|horn)/.test(n)) { m.visible = false; const c = new THREE.Mesh(m.geometry, m.material); c.castShadow = c.receiveShadow = true; lines(c, { map: m.material.map, color: "#ffffff" }); helmet.add(c); return; }
  if (!/^(hud|skagg|tander)$/.test(n)) return;
  if (n === "tander") { m.material = new THREE.MeshStandardMaterial({ color: "#f3ead8", roughness: .45, emissive: "#5d5549" }); m.material.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\nvBind=position;").replace("void main() {", "varying vec3 vBind;\nvoid main() {"); }; G.splice(G.findIndex((x) => x.mesh === m), 1); }      // clean teeth: no dots and no lines so near
  const base = m.material.onBeforeCompile;
  m.material.onBeforeCompile = (s) => { base(s); s.uniforms.jaw = jaw; s.vertexShader = s.vertexShader.replace("void main() {", JAW + "void main() {").replace("vBind=position;", "vBind=position;transformed+=jawMove(position);");
    if (n === "hud") s.fragmentShader = s.fragmentShader.replace("#include <opaque_fragment>", "if(abs(vBind.x)<.034&&vBind.y>1.566&&vBind.y<1.637&&vBind.z>.04&&vBind.z<.158)outgoingLight=vec3(.045,.012,.012);      // dark inside the mouth\n#include <opaque_fragment>"); }; });
{ man.root.children.forEach((m, i) => { if (!/^(hud|skagg)$/.test(parts[i].name)) return; const q = G.find((x) => x.mesh === m).ink; q.uniforms.jaw = jaw; q.vertexShader = q.vertexShader.replace("void main(){", JAW + "void main(){").replace("vec3 transformed=position,", "vec3 transformed=position+jawMove(position),"); }); }

// ---- the page: an agreement, set again for every frame
await Promise.all([document.fonts.load('800 100px "Barlow Semi Condensed"'), document.fonts.load("600 50px Inter")]);
const Q = 1.25, ink = canvas(PW * Q, PH * Q, () => {}), light = canvas(PW * Q / 2, PH * Q / 2, () => {}), inkMap = tex(ink), lightMap = tex(light), INK = "#16181d", BLUE = "#1f5fd0";
const TEXT = "600 60px Inter", X = 250, ROWS = [560, 720, 880, 1040], measure = (t) => { const g = ink.getContext("2d"); g.font = TEXT; return g.measureText(t).width; }, before = measure("Arbetet börjar den "), RING = { x: X + before + measure("3 mars.") / 2 + 8, y: ROWS[1] - 20, rx: measure("3 mars.") / 2 + 34, ry: 60 };
const SIGN = { x: 960, y: 1330, k: 3.5 }, MARK = [[[12, 13], [12.6, 40], [11.6, 67]], [[52, 12], [51.4, 40], [52.3, 68]], [[12, 47], [32, 33], [52, 46]], [[24.4, 25], [25.6, 26.6]], [[38.6, 25], [39.8, 26.6]], [[25, 53], [28, 56.6], [32, 58], [36, 56], [39.5, 51]]].map((l) => l.map(([x, y]) => [SIGN.x + (x - 32) * SIGN.k, SIGN.y + (y - 40) * SIGN.k]));
const SIGNED = [10.85, 12.75], CIRCLED = [4.6, 5.45], len = (l) => l.slice(1).reduce((q, p, i) => q + Math.hypot(p[0] - l[i][0], p[1] - l[i][1]), 0), along = (l, d) => { for (let i = 1; i < l.length; i++) { const n = Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]); if (d <= n || i === l.length - 1) { const k = clamp(d / n); return [mix(l[i - 1][0], l[i][0], k), mix(l[i - 1][1], l[i][1], k), i]; } d -= n; } };
const moves = []; { let t = 0; MARK.forEach((l, i) => { if (i) { const a = MARK[i - 1].at(-1), n = Math.hypot(l[0][0] - a[0], l[0][1] - a[1]) * .55 + 22; moves.push({ a: t, b: t += n, from: a, to: l[0] }); } moves.push({ a: t, b: t += len(l) + 16, line: l }); }); for (const m of moves) { m.a /= t; m.b /= t; } }
const ring = (f) => { const a = mix(-2.5, 4.35, f), k = 1 + .05 * Math.sin(a * 1.5); return [RING.x + Math.cos(a) * RING.rx * k + 5 * f, RING.y + Math.sin(a) * RING.ry * k]; };
const CHANGE = [6.8, 7.25], ADD = [9.55, 10.4];
let shown = "";
function writePage(s) {
  const key = s.toFixed(3); if (key === shown) return; shown = key;
  for (const [c, k, dark] of [[ink, Q, false], [light, Q / 2, true]]) { const g = c.getContext("2d"); g.setTransform(k, 0, 0, k, 0, 0); g.globalAlpha = 1; g.fillStyle = dark ? "#000" : "#f1efe8"; g.fillRect(0, 0, PW, PH); g.textBaseline = "alphabetic"; g.lineCap = g.lineJoin = "round";
    if (!dark) { g.fillStyle = INK; g.font = '800 124px "Barlow Semi Condensed"'; g.fillText("ÖVERENSKOMMELSE", X - 90, 330); g.fillRect(X - 90, 386, 1070, 5); }
    const word = (t, x, y, color, a = 1, wide = 1) => { if (a <= 0) return; g.save(); g.globalAlpha = a; if (wide < 1) { g.beginPath(); g.rect(x - 10, y - 80, (g.measureText(t).width + 20) * wide, 110); g.clip(); } g.fillStyle = color; g.fillText(t, x, y); g.restore(); };
    g.font = TEXT; const out = P(s, CHANGE[0] - .15, CHANGE[0] + .15), into = P(s, CHANGE[0] + .1, CHANGE[1]), warm = P(s, CHANGE[0] - .7, CHANGE[0] - .2), cool = P(s, CHANGE[1] + .5, CHANGE[1] + 2.4), add = P(s, ...ADD), dry = P(s, ADD[1] + .5, ADD[1] + 2.6), glow = (f) => dark ? `rgba(40,120,255,${f})` : null;
    if (!dark) { ROWS.slice(0, 3).forEach((y, i) => word(String(i + 1), X - 90, y, INK)); word("Vi bygger bron tillsammans.", X, ROWS[0], INK); word("Arbetet börjar den", X, ROWS[1], INK); word("Vi delar lika på kostnaden.", X, ROWS[2], INK); word("3 mars.", X + before, ROWS[1], INK, (1 - warm) * (1 - out)); word("3 mars.", X + before, ROWS[1], BLUE, warm * (1 - out)); word("10 mars.", X + before, ROWS[1], BLUE, into, into); word("10 mars.", X + before, ROWS[1], INK, cool); if (s > ADD[0]) { word("4", X - 90, ROWS[3], BLUE, add); word("Vi hörs varje vecka.", X, ROWS[3], BLUE, 1, add); word("4", X - 90, ROWS[3], INK, dry); word("Vi hörs varje vecka.", X, ROWS[3], INK, dry); } }
    else { word("3 mars.", X + before, ROWS[1], glow(.55), warm * (1 - out)); word("10 mars.", X + before, ROWS[1], glow(.9), into * (1 - cool), into); if (s > ADD[0]) { word("4", X - 90, ROWS[3], glow(.9), add * (1 - dry)); word("Vi hörs varje vecka.", X, ROWS[3], glow(.9), 1 - dry, add); } }
    if (dark) continue; g.strokeStyle = INK;
    const f = P(s, ...CIRCLED), gone = 1 - P(s, CHANGE[1], CHANGE[1] + .6); if (f > 0 && gone > 0) { g.globalAlpha = gone; g.lineWidth = 7; g.beginPath(); for (let i = 0; i <= 80 * f; i++) { const [x, y] = ring(i / 80); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); g.globalAlpha = 1; }
    g.fillStyle = "#8b8d92"; g.fillRect(600, 1500, 660, 4); g.font = "600 40px Inter"; g.fillText("Underskrift", 600, 1562);
    const w = P(s, ...SIGNED); g.lineWidth = 19; for (const m of moves) if (m.line && w > m.a) { const d = P(w, m.a, m.b) * len(m.line), [x, y, n] = along(m.line, d); g.beginPath(); g.moveTo(...m.line[0]); for (let i = 1; i < n; i++) g.lineTo(...m.line[i]); g.lineTo(x, y); g.stroke(); } }
  inkMap.needsUpdate = lightMap.needsUpdate = true;
}
{ const m = std({ map: inkMap, roughness: .8, emissive: "#ffffff", emissiveMap: lightMap, emissiveIntensity: 1.5 }); m.color.setScalar(.86); const p = new THREE.Mesh(new THREE.PlaneGeometry(SW, SH), m); p.rotation.x = -Math.PI / 2; p.position.y = .001; p.receiveShadow = true; talk.add(p); }

// ---- where the pen is: [point of the page, how high]
function penAt(s) {
  const rest = [1010, 640, .17 + .02 * Math.sin(s * 1.7)], r0 = [...ring(0), 0], r1 = [...ring(1), 0], off = [1120, 860, .22 + .015 * Math.sin(s * 1.6)], m0 = [...MARK[0][0], 0], end = [1190, 1400, .24], go = (a, b, k, hop = 0) => a.map((x, i) => mix(x, b[i], k) + (i === 2 ? Math.sin(k * Math.PI) * hop : 0));
  if (s < CIRCLED[0]) return go(rest, r0, eIO(P(s, CIRCLED[0] - .55, CIRCLED[0]))); if (s < CIRCLED[1]) return [...ring(P(s, ...CIRCLED)), 0]; if (s < SIGNED[0] - .5) return go(r1, off, eIO(P(s, CIRCLED[1], CIRCLED[1] + .7)));
  if (s < SIGNED[0]) return go(off, m0, eIO(P(s, SIGNED[0] - .5, SIGNED[0]))); if (s >= SIGNED[1]) return go([...MARK.at(-1).at(-1), 0], end, eIO(P(s, SIGNED[1], SIGNED[1] + .9)));
  const w = P(s, ...SIGNED), m = moves.find((q) => w <= q.b) || moves.at(-1), k = P(w, m.a, m.b); if (m.line) { const [x, y] = along(m.line, k * len(m.line)); return [x, y, 0]; } return go([...m.from, 0], [...m.to, 0], k, .05);
}

// ---- helmet and axe put down, the shield on the wall, the morning in the window
export function putDown() {
  helmet.scale.setScalar(M); helmet.position.set(2.15, TABLE - 1.75 * M, -.35 - .05 * M); helmet.rotation.y = 2.6; talk.add(helmet); { const c = V(0, 1.75, .05), q = helmet.position.clone(); helmet.position.copy(V(2.55, TABLE + .02, -.45)).sub(c.multiplyScalar(M).applyAxisAngle(UP, helmet.rotation.y)); }
  for (const [src, pos, turn, k] of [[axe, V(-2.35, 0, -.35), new THREE.Quaternion().setFromAxisAngle(UP, .35).multiply(new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), -Math.PI / 2)).multiply(new THREE.Quaternion().setFromAxisAngle(UP, Math.PI / 2)), 5.2], [shield, V(3.3, 4.0, 7.4), new THREE.Quaternion().setFromAxisAngle(UP, Math.PI), 6.5]]) {
    const c = src.clone(true), a = [], b = []; src.traverse((o) => a.push(o)); c.traverse((o) => b.push(o)); a.forEach((o, i) => { b[i].visible = true; if (o.isMesh) lines(b[i], { map: o.material.map, color: "#c9cdd4" }); });
    c.matrixAutoUpdate = true; c.position.copy(pos); c.quaternion.copy(turn); c.scale.setScalar(k); talk.add(c); c.updateMatrixWorld(true); if (src === axe) { const box = new THREE.Box3().setFromObject(c); c.position.y += TABLE - box.min.y; } }
}
{
  const top = new THREE.Mesh(new THREE.BoxGeometry(20, .34, 8.4), oak); top.position.set(0, TABLE - .17, -2.2); top.receiveShadow = top.castShadow = true; talk.add(top);
  const r = rng(23), room = tex(canvas(2048, 1024, (g, w, h) => { const s = g.createLinearGradient(0, 0, w, 0); s.addColorStop(0, "#7d6e60"); s.addColorStop(1, "#46506a"); g.fillStyle = s; g.fillRect(0, 0, w, h); g.filter = "blur(9px)";
    for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) { const q = g.createLinearGradient(0, 90 + j * 270, 0, 350 + j * 270); q.addColorStop(0, j ? "#ffd9a0" : "#b9d0ea"); q.addColorStop(1, j ? "#ffb765" : "#ffe6bd"); g.fillStyle = q; g.fillRect(250 + i * 190, 90 + j * 270, 172, 254); }
    for (let j = 0; j < 3; j++) { g.fillStyle = "#4a2f1e"; g.fillRect(1060, 240 + j * 200, 640, 16); for (let i = 0; i < 17; i++) if (r() > .2) { g.fillStyle = ["#8a4a2e", "#b08a4e", "#3d5a92", "#6e3c26", "#d0ad72"][Math.floor(r() * 5)]; const q = 80 + r() * 70; g.fillRect(1072 + i * 36, 240 + j * 200 - q, 26 + r() * 8, q); } } }));
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(30, 15), new THREE.MeshBasicMaterial({ map: room, fog: false })); wall.material.color.setRGB(.80, .88, 1.05); wall.rotation.y = Math.PI; wall.position.set(0, 3.6, 8); talk.add(wall);
}
const sun = new THREE.SpotLight("#ffeacb", 235, 40, .62, .7, 2), back = new THREE.DirectionalLight("#ffc98a", 1.5), sky = new THREE.HemisphereLight("#c4d4f0", "#5a4028", .95);
sun.position.set(-5.2, 7.6, -4.4); sun.target.position.set(0, 1.2, 1.2); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .02; sun.shadow.radius = 5; sun.shadow.camera.near = 2; sun.shadow.camera.far = 24; back.position.set(4, 6, 9); talk.add(sun, sun.target, back, back.target, sky);

const CAM = [       // [until, where, at what, angle, focus on, opening]
  [4.5, (s) => pan(V(-2.7, 5.6, -8.9), V(-2.1, 5.2, -8.1), sm(P(s, -.5, 5))), () => V(-.05, 1.84, .9), 32, () => V(0, 3.5, 2.4), .04],
  [7.5, (s) => pan(V(-.24, 2.55, 1.30), V(-.14, 2.32, 1.14), sm(P(s, 4.5, 7.5))), () => V(.05, 0, -.10), 30, () => V(0, 0, -.2), .05],
  [9, (s) => pan(V(-2.0, 3.55, -2.6), V(-1.75, 3.5, -2.3), sm(P(s, 7.5, 9))), () => V(.02, 3.25, 2.3), 30, () => V(0, 3.6, 2.1), .09],
  [10.5, (s) => pan(V(-.16, 2.36, 1.25), V(-.08, 2.20, 1.15), sm(P(s, 9, 10.5))), () => V(.0, 0, -.02), 30, () => V(0, 0, 0), .05],
  [99, (s) => pan(V(-.62, 1.32, 1.42), V(-.42, 2.40, 1.45), eIO(P(s, 12.4, 15.4))), (s) => pan(V(.30, .06, .36), V(.16, .02, .10), eIO(P(s, 12.4, 15.4))), 30, () => at(SIGN.x, SIGN.y), .07],
];
export function talkStage(s) {
  atDesk(true); first.visible = false; talk.visible = true; writePage(s); const loud = voiceAt(s); jaw.value = clamp(loud * 1.25 * (.72 + .28 * Math.sin(s * 23)));
  const [px, py, h] = penAt(s), tip = at(px, py, .004 + h), dir = V(.36, .82, .44).normalize(), up = sm(P(s, 7.15, 7.6)) * (1 - sm(P(s, 8.95, 9.4))), nod = loud * .05;
  pen.position.copy(tip); pen.quaternion.setFromUnitVectors(UP, dir);
  const R = man.root; R.scale.setScalar(M); R.position.set(.02, TABLE - .73 * M, 3.95); R.rotation.y = Math.PI; R.updateMatrixWorld(true);
  const hold = man.local(tip.clone().addScaledVector(dir, .036 * M)), rest = man.local(V(-1.22, TABLE + .30, .78)), eye = man.local(pan(V(tip.x * .5, .75, -1.7), V(-1.7, 3.55, -4), up)), br = Math.sin(s * 1.8) * .004;
  man.pose({ hips: [0, -.45 + br * .3, 0], hipsRot: [.04, 0, 0], spine: [.10 - .04 * up, -.02, 0], chest: [.10 - .05 * up + br, .03, 0], look: [eye.x, eye.y - nod, eye.z], tilt: .03 * Math.sin(s * .8), footL: [.17, 0, .42, .15], footR: [-.17, 0, .36, -.15],
    handR: { p: hold.toArray(), a: man.dir(dir).toArray(), f: man.dir(V(-.72, -.12, -.68)).toArray(), pole: [-1, -.80, -.10] }, handL: { p: rest.toArray(), a: man.dir(V(1, .12, .15)).toArray(), f: man.dir(V(.30, -.16, -.94)).toArray(), pole: [1, -.80, -.10] } });
  const c = CAM.find((q) => s < q[0]), pos = c[1](s), look = c[2](s), d = pos.distanceTo(look); pos.add(V(Math.sin(s * .9) * d * .002, Math.sin(s * 1.23 + 1) * d * .002, 0));
  camera.position.copy(pos); camera.fov = c[3]; camera.near = .06; camera.updateProjectionMatrix(); camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateMatrixWorld();
  scene.environment = env; scene.environmentIntensity = .6; scene.fog.color.set("#4a4038"); scene.fog.density = .004;
  return { focus: camera.position.distanceTo(c[4](s)), ap: c[5], paper: 0, draw: 1, at: new THREE.Vector2(.5, .5), day: 0, rays: 0, sun: null, ex: 1.15 };
}
export const hideTalk = () => { talk.visible = false; };
