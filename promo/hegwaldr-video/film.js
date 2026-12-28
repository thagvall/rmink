// Hegwaldr: the stonemason and the viking. Every frame is a pure function of t; the blows fall on the beat (0.75 s).
import * as THREE from "three";
import { figure } from "./figure.js";
import { scene, world, makeStone, onStone, runeAt, stonePaper, stone, cut, shine, axe, shield, chisel, post, topAt, chips, sunlight, moonlight, bounce, sky, POST_Z, POST_R, clamp, P, mix, eIO, eOut, eIn, sm } from "./world.js";
import { renderer, camera, shoot } from "./lens.js";
import { font, carve, FONT } from "./font.js";
import { todayStage, atDesk, tools, SPOKEN, TOLD, LOUD } from "./today.js";
import { talkStage, hideTalk, putDown, SAYS } from "./talk.js";
export const BEAT = .75, SECONDS = 94, V = (x, y, z) => new THREE.Vector3(x, y, z);
const UP = V(0, 1, 0), SUN = V(.95, .24, -1).normalize(), $ = (q) => document.querySelector(q);

// ---- light from the sky, for metal and shade
const envs = {}; { const pm = new THREE.PMREMGenerator(renderer); for (const [k, day] of [["night", 0], ["dawn", 1]]) { const s = new THREE.Scene(), m = sky.clone(); m.material = sky.material.clone(); m.material.uniforms.day.value = day; m.material.uniforms.sun.value = SUN; s.add(m); const b = (w, h, x, y, z, c, i) => { const q = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(i), side: 2 })); q.position.set(x, y, z); q.lookAt(0, 1, 0); s.add(q); }; if (day) b(8, 3, -5, 4, 6, "#ffd9b0", 1.4); else { b(1.2, 3, 5, 2, 2, "#ff8a3a", 9); b(5, 2, -4, 6, -4, "#7ba6ee", 2.2); } const g = new THREE.Mesh(new THREE.CircleGeometry(60, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: day ? "#4a3a2a" : "#0c0f16" })); g.position.y = -1; s.add(g); envs[k] = pm.fromScene(s, .02, .1, 300).texture; } }
sky.material.uniforms.sun.value.copy(SUN);

const mason = await figure("kilt"), viking = await figure("hjalm"); scene.add(mason.root, viking.root, mason.tool, axe, shield, chisel); await makeStone();
mason.tool.userData.size = V(.80, .80, .80); tools(mason.tool, chisel); putDown();

// ---- the stonemason. A blow on each beat of BLOWS; the cut grows a little with each
const shotsA = [{ a: 3, b: 9, c: .55 }, { a: 9, b: 12, c: 2.10 }, { a: 12, b: 15.75, c: 3.30 }, { a: 15.75, b: 18.75, c: 5.15 }, { a: 18.75, b: 21.01, c: 7.35 }];
export const BLOWS = []; for (let k = 5; k <= 28; k++) BLOWS.push(k * BEAT);
const wave = (f) => f < .10 ? mix(0, .10, eOut(f / .10)) : f < .60 ? mix(.10, 1, eIO((f - .10) / .50)) : f < .76 ? 1 : 1 - eIn((f - .76) / .24);
const cutAt = (t) => { const s = shotsA.find((q) => t < q.b) || shotsA[4]; let c = s.c; for (const b of BLOWS) if (b >= s.a - .01 && b <= t) c += (s.b > 21 ? .20 : .155) * eOut(P(t, b, b + .10)); return t >= 21 ? 8 : clamp(c, 1.01, 7.93); };   // never below the second rune: at the foot of the first the hammer arm is folded against the body
const REST = { hips: [0, -.012, 0], hipsRot: [0, 0, .02], spine: [.02, 0, 0], chest: [-.03, 0, -.01], look: [0, 1.6, 4], footL: [.17, 0, .04, .28], footR: [-.17, 0, -.02, -.28],
  handR: { p: [-.27, 1.26, .23], a: [.02, .80, -.60], pole: [-.6, -.9, .1] }, handL: { p: [.27, 1.0, .10], a: [-.9, .25, .35], f: [-.2, -.9, .25], pole: [1, .1, -.5] } };
function masonWorks(t) {
  const c = cutAt(t), tip = runeAt(c), s = shotsA.find((q) => t < q.b) || shotsA[4], mid = runeAt(s.c + .5), n = V(0, 0, 1).applyEuler(stone.rotation), R = mason.root;
  R.position.set(mid.x - .55, 0, mid.z + .33); R.rotation.y = Math.atan2(mid.x - R.position.x, mid.z - R.position.z) - .12; R.updateMatrixWorld(true);
  return strike(t, tip, n, BLOWS);
}
// On the rune stone the hammer is lifted to the same height however low the chisel stands: else it goes into the shoulder
function strike(t, tip, n, BLOWS, deep = 0) {
  const R = mason.root, him = R.position.clone().sub(tip).setY(0).normalize(), cd = n.clone().multiplyScalar(.62).addScaledVector(him, .50).addScaledVector(UP, .42).normalize(), next = BLOWS.find((b) => b > t), f = t < BLOWS[0] - BEAT ? .10 : next === undefined ? P(t, 21, 21.75) * .5 : 1 - (next - t) / BEAT, big = t > 20.25 && t < 21 ? 1.45 : 1, w = wave(f) * big, hit = Math.exp(-f * 16) * (t > BLOWS[0] ? 1 : 0);
  chisel.position.copy(tip).addScaledVector(cd, -.003 + hit * -.002); chisel.quaternion.setFromUnitVectors(UP, cd);
  const L = mason.local(tip.clone().addScaledVector(cd, .118)), la = mason.dir(cd), H = mason.local(tip.clone().addScaledVector(cd, .222)).add(V(0, deep ? 0 : Math.max(0, runeAt(.3).y - tip.y) * Math.min(w, 1), 0)), sh = V(-.30, 1.16, .10), a = H.clone().sub(sh); a.addScaledVector(la, -a.dot(la)).normalize();
  const ax = a.clone().cross(la.clone().negate()).normalize(), a2 = a.clone().applyAxisAngle(ax, -1.15 * w), f2 = la.clone().negate().applyAxisAngle(ax, -1.15 * w), p = H.clone().addScaledVector(la, .086 + .17 * w).addScaledVector(a, -.24).add(V(-.03 * w - .26 * Math.max(0, w - 1), .17 * w, -.05 * w));      // the big last blow: the hand further out, so that the shaft clears the beard
  const br = Math.sin(t * 1.9) * .006, look = L.clone().lerp(H, .1);
  mason.pose({ hips: [.0, -.045 - deep + br * .4, .01 + .012 * (1 - w)], hipsRot: [.05, -.10 - .05 * w, 0], spine: [.10 - .03 * w, -.02 - .07 * w, 0], chest: [.12 - .07 * w + br, .02 - .16 * w, .02 * w], look: look.toArray(), tilt: -.05, footL: [.17, 0, .15, .20], footR: [-.19, 0, -.12, -.45],
    handL: { p: L.toArray(), a: la.toArray(), pole: [.9, -.7, -.1] }, handR: { p: p.toArray(), a: a2.toArray(), f: f2.toArray(), pole: [-1, -.45 + .35 * w, -.35] } });
  mason.toolAt(mason.tool, "R", .10); return { tip, cd, n };
}
const blend = (a, b, k) => { const m = (x, y) => Array.isArray(x) ? x.map((v, i) => mix(v, y[i], k)) : mix(x, y, k), o = {}; for (const q in a) o[q] = q.startsWith("hand") ? Object.fromEntries(Object.keys(a[q]).map((j) => [j, m(a[q][j], (b[q][j] || a[q][j]))])) : m(a[q], b[q]); return o; };

// ---- the viking: whole poses in time, joined with speed kept through them
const F = { L: [.17, 0, .27, .12], R: [-.19, 0, -.24, -.75] };
const base = (o) => ({ hips: [0, -.075, 0], hipsRot: [.03, -.42, 0], spine: [.05, .04, 0], chest: [.03, .02, 0], look: [0, 1.45, 4], tilt: 0, footL: F.L, footR: F.R, ...o });
const hR = (p, a, pole = [-1, -.55, -.35]) => ({ p, a, f: [0, 0, 0], pole, wrist: true }), hL = (p, f, a = [0, 1, .05], pole = [.8, -.9, -.1]) => ({ p, a, f, pole, wrist: true });
const POSE = {
  guard: base({ handR: hR([-0.33, 1.399, 0.141], [-0.098, 0.945, -0.312], [-0.491, -0.728, -0.478]), handL: hL([0.17, 1.2, 0.47], [0.099, 0.04, 0.994], [0, 0.999, 0.05], [0.651, -0.651, -0.391]) }),
  ready: base({ hips: [0, -.10, -.03], handR: hR([-0.355, 1.429, 0.081], [0.051, 0.824, -0.564], [-0.392, -0.833, -0.391]), handL: hL([0.15, 1.24, 0.49], [0.049, 0.115, 0.992], [0, 0.999, 0.05], [0.774, -0.536, -0.339]) }),
  wind: base({ hips: [-.02, -.06, -.06], hipsRot: [-.02, -.55, 0], spine: [-.05, -.14, 0], chest: [-.10, -.24, -.08], handR: hR([-0.33, 1.72, -0.07], [0.3, 0.16, -0.94], [-0.268, -0.894, -0.358]), handL: hL([0.2, 1.3, 0.46], [0.143, 0.24, 0.96], [0, 0.999, 0.05], [0.619, -0.281, -0.734]) }),
  over: base({ hips: [0, -.07, .03], hipsRot: [.02, -.30, 0], spine: [.04, .02, 0], chest: [.02, .02, -.03], handR: hR([-0.41, 1.85, 0.342], [0.831, 0.531, 0.164], [-0.459, 0.121, -0.88]), handL: hL([0.28, 1.18, 0.34], [0.506, 0.051, 0.861], [0, 0.999, 0.05], [0.169, -0.507, -0.845]) }),
  hit: base({ hips: [.02, -.135, .10], hipsRot: [.08, -.12, 0], spine: [.13, .10, 0], chest: [.10, .22, .04], look: [0, 1.40, 1.3], handR: hR([-0.048, 1.047, 0.731], [-0.052, 0.866, 0.498], [-0.844, -0.476, -0.246]), handL: hL([0.389, 1.082, 0.166], [0.838, -0.133, 0.529], [0.063, 0.993, 0.097], [-0.614, 0.027, -0.789]) }),
  pull: base({ hips: [0, -.12, .0], hipsRot: [.05, -.30, 0], spine: [.08, .02, 0], chest: [.05, .05, 0], look: [0, 1.40, 1.3], handR: hR([-0.289, 1.081, 0.448], [-0.209, 0.859, 0.467], [-0.465, -0.116, -0.878]), handL: hL([0.24, 1.16, 0.4], [0.301, 0, 0.954], [0, 0.999, 0.05], [0.651, -0.651, -0.391]) }),
  wind2: base({ hips: [.03, -.10, .02], hipsRot: [.04, .10, 0], spine: [.04, .14, 0], chest: [.03, .26, .06], look: [0, 1.4, 1.6], handR: hR([0.177, 1.382, 0.393], [0.118, 0.881, -0.459], [-0.476, -0.041, 0.879]), handL: hL([0.364, 1.02, 0.197], [0.816, -0.305, 0.491], [0.011, 0.999, 0.045], [-0.216, -0.384, -0.898]) }),
  hit2: base({ hips: [-.02, -.13, .12], hipsRot: [.07, -.24, 0], spine: [.11, -.04, 0], chest: [.08, .06, -.03], look: [0, 1.3, 1.3], handR: hR([-0.136, 1.062, 0.783], [0.079, 0.845, 0.53], [-0.861, -0.218, -0.459]), handL: hL([0.325, 1.121, 0.286], [0.57, -0.317, 0.758], [0.025, 0.997, 0.077], [-0.058, -0.194, -0.979]) }),
  load: base({ hips: [0, -.16, -.07], hipsRot: [.05, -.25, 0], spine: [.10, .06, 0], chest: [.08, .12, 0], handR: hR([-0.398, 1.234, 0.063], [0.094, 0.827, -0.554], [-0.025, -0.584, -0.812]), handL: hL([0.163, 1.198, 0.329], [0.006, -0.279, 0.96], [0.013, 1, 0.022], [0.534, -0.341, -0.773]) }),
  bash: base({ hips: [.02, -.12, .20], hipsRot: [.06, -.62, 0], spine: [.10, -.12, 0], chest: [.06, -.26, 0], look: [0, 1.4, 1.6], handR: hR([-0.435, 1.251, -0.002], [0.113, 0.875, -0.47], [0.552, -0.732, -0.399]), handL: hL([0.05, 1.299, 0.85], [-0.019, -0.17, 0.985], [-0.003, 0.999, 0.034], [0.861, -0.438, 0.258]) }),
  high: base({ hips: [-.03, -.03, -.09], hipsRot: [-.04, -.58, 0], spine: [-.09, -.16, 0], chest: [-.15, -.26, -.10], handR: hR([-0.309, 1.803, -0.009], [-0.156, 0.678, -0.718], [-0.533, -0.846, -0.001]), handL: hL([0.22, 1.36, 0.44], [0.145, 0.21, 0.967], [0, 0.999, 0.05], [0.582, -0.298, -0.756]) }),
  block: base({ hips: [.01, -.21, -.02], hipsRot: [.10, -.42, 0], spine: [.10, .06, 0], chest: [.08, .08, 0], look: [-.12, 1.42, 4], handR: hR([-0.429, 1.127, 0.018], [-0.061, 0.909, -0.411], [0.398, -0.36, -0.844]), handL: hL([0.05, 1.03, 0.46], [-0.03, 0.119, 0.992], [0, 0.999, 0.05], [0.268, -0.894, -0.358]) }),
  split: base({ hips: [.03, -.24, .16], hipsRot: [.16, .02, 0], spine: [.22, .14, 0], chest: [.16, .28, .05], look: [.1, 1.0, 1.5], handR: hR([0.09, 0.757, 0.629], [0.274, 0.572, 0.773], [-0.798, -0.595, 0.099]), handL: hL([0.441, 1.015, 0.016], [0.915, -0.344, 0.212], [0.002, 0.995, 0.096], [-0.92, 0.065, -0.387]) }),
  clear: base({ hips: [0, -.10, 0], hipsRot: [.04, -.36, 0], spine: [.06, .03, 0], chest: [.04, .04, 0], look: [0, 1.42, 2.5], handR: hR([-0.433, 1.2, 0.354], [-0.426, 0.898, 0.11], [-0.228, -0.547, -0.805]), handL: hL([0.2, 1.18, 0.44], [0.196, 0.02, 0.98], [0, 0.999, 0.05], [0.651, -0.651, -0.391]) }),
  aside: base({ hips: [.01, -.13, .06], hipsRot: [.06, -.12, 0], spine: [.08, .06, 0], chest: [.04, .10, 0], look: [-.05, 1.35, 3], handR: hR([-0.421, 1.055, 0.361], [-0.593, 0.769, 0.238], [-0.224, -0.527, -0.82]), handL: hL([0.407, 1.037, 0.105], [0.668, 0.564, 0.485], [0.086, 0.987, 0.136], [-0.334, -0.341, -0.879]) }),
  proud: base({ hips: [0, -.03, 0], hipsRot: [0, -.16, 0], spine: [-.01, .02, 0], chest: [-.05, .05, 0], look: [-.25, 1.62, 4], handR: hR([-0.37, 1.2, 0.24], [-0.345, 0.912, -0.223], [-0.169, -0.507, -0.845]), handL: hL([0.374, 1.042, 0.135], [0.617, -0.163, 0.77], [0.083, 0.98, 0.18], [-0.331, -0.169, -0.928]) }),
};
// Where the axe's edge points in each pose: always the way the blow goes, never left to the forearm
const EDGE = { guard: [0, 0.181, 0.983], ready: [-0.119, 0.939, 0.324], wind: [0, 0.989, 0.148], over: [-0.68, -0.013, 0.733], hit: [0.199, -0.625, 0.755], pull: [-0.001, -0.377, 0.926], wind2: [0.824, 0.51, 0.247], hit2: [-0.167, -0.765, 0.622], load: [-0.345, 0.893, 0.289], bash: [-0.649, -0.249, 0.719], high: [-0.169, 0.966, -0.198], block: [-0.971, -0.043, 0.235], split: [0.363, -0.929, 0.075], clear: [0.002, -0.077, 0.997], aside: [-0.162, 0.298, 0.941], proud: [-0.682, 0, 0.731] };
for (const k in POSE) POSE[k].handR.f = EDGE[k];
const KEYS = [[24, "hit", 1], [24.85, "hit"], [25.35, "pull"], [25.8, "clear"], [26.4, "guard"], [27.05, "ready"], [27.9, "wind"], [28.28, "over"], [28.5, "hit", 1], [28.85, "hit"], [29.2, "pull"], [29.62, "wind2"], [30, "hit2", 1], [30.3, "hit2"], [30.85, "load"], [31.15, "load"], [31.5, "bash", 1], [31.75, "bash"], [32.4, "guard"], [33.0, "ready"], [34.6, "high"], [35.5, "high"], [36.4, "over"], [36.75, "hit", 1], [37.49, "hit"], [37.5, "guard"], [38.05, "block"], [39.5, "block"], [40.0, "load"], [40.5, "bash", 1], [40.8, "bash"], [41.24, "guard"], [41.25, "guard"], [42.0, "ready"], [42.8, "high"], [43.1, "high"], [43.36, "over"], [43.5, "split", 1], [44.3, "split"], [45.0, "aside"], [45.9, "proud"], [60, "proud"]];
export const HITS = KEYS.filter((k) => k[2]).map((k) => k[0]);
const flatten = (o) => Object.keys(o).sort().flatMap((k) => k.startsWith("hand") ? ["p", "a", "f", "pole"].flatMap((q) => o[k][q]) : [].concat(o[k]));
const unflat = (v) => { let i = 0; const o = {}; for (const k of Object.keys(POSE.guard).sort()) { if (k.startsWith("hand")) { o[k] = { wrist: true }; for (const q of ["p", "a", "f", "pole"]) o[k][q] = v.slice(i, i += 3); } else if (Array.isArray(POSE.guard[k])) o[k] = v.slice(i, i += POSE.guard[k].length); else o[k] = v[i++]; } return o; };
const flatPose = Object.fromEntries(Object.entries(POSE).map(([k, o]) => [k, flatten(o)]));
function vikingAt(t) {
  let i = KEYS.findIndex((k, j) => t >= k[0] && (j + 1 === KEYS.length || t < KEYS[j + 1][0])); i = clamp(i, 0, KEYS.length - 2);
  const k = (j) => KEYS[clamp(j, 0, KEYS.length - 1)], [A, B] = [k(i), k(i + 1)], h = B[0] - A[0], u = clamp((t - A[0]) / h), v = (j) => flatPose[k(j)[1]], a = v(i), b = v(i + 1), z = v(i - 1), y = v(i + 2), h0 = Math.max(.05, A[0] - k(i - 1)[0]), h1 = Math.max(.05, k(i + 2)[0] - B[0]);
  const out = a.map((x, j) => { let m0 = A[2] ? 0 : ((x - z[j]) / h0 * h + (b[j] - x) / h * h0) / (h0 + h), m1 = B[2] ? (b[j] - x) / h * 1.7 : ((b[j] - x) / h * h1 + (y[j] - b[j]) / h1 * h) / (h1 + h); if (a[j] === z[j] && k(i - 1)[1] === A[1]) m0 = 0; if (b[j] === y[j] && k(i + 2)[1] === B[1]) m1 = 0; const lim = 3 * Math.abs(b[j] - x) / h + .25; m0 = clamp(m0, -lim, lim); if (!B[2]) m1 = clamp(m1, -lim, lim); const u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * x + (u3 - 2 * u2 + u) * h * m0 + (3 * u2 - 2 * u3) * b[j] + (u3 - u2) * h * m1; });
  const o = unflat(out); const br = Math.sin(t * 2.3); o.hips[1] += br * .004; o.chest[0] -= br * .012; o.handL.p[1] += br * .004; const lastHit = HITS.filter((q) => q <= t).pop(); if (lastHit) { const s = t - lastHit, e = Math.exp(-s * 9) * Math.sin(s * 60) * .012; o.handR.p[1] += e; o.chest[0] += e; } return o;
}
// The elbows' way. A pole that comes in line with the arm throws the elbow to the other side from one frame to
// the next, so the pole counts only in the poses in KEYS. Between them the elbow turns evenly about the line from
// shoulder to hand, measured from a direction carried along with that line. The forearm's turn is kept whole too.
const STEP = 1 / 120, WAY = { t0: KEYS[0][0], t1: 51.2, R: [], L: [] };
function elbows() {
  const u = V(0, 0, 0), side = V(0, 0, 0), at = (s) => { u.copy(viking.w["hand" + s].p).sub(viking.w["uarm" + s].p).normalize(); return u; }, n = Math.round((WAY.t1 - WAY.t0) / STEP);
  const cuts = [WAY.t0, 37.5, WAY.t1];                // at 37.5 the picture changes and so does the pose
  for (let c = 0; c < 2; c++) {
    const i0 = Math.round((cuts[c] - WAY.t0) / STEP), i1 = c ? n : Math.round((cuts[1] - WAY.t0) / STEP) - 1, refs = { R: [], L: [] };
    for (let i = i0; i <= i1; i++) { viking.pose(vikingAt(WAY.t0 + i * STEP)); for (const s of "RL") { const d = at(s).clone(), last = refs[s].at(-1), ref = last ? last.ref.clone().applyQuaternion(new THREE.Quaternion().setFromUnitVectors(last.d, d)) : V(0, -1, 0); ref.addScaledVector(d, -ref.dot(d)).normalize(); refs[s].push({ d, ref }); } }
    const keys = KEYS.filter((k) => k[0] >= cuts[c] && k[0] < cuts[c + 1] || k[0] === 60 && c);
    for (const s of "RL") {
      const ks = []; for (const k of keys) { const j = Math.min(i1 - i0, Math.round((k[0] - cuts[c]) / STEP)), { d, ref } = refs[s][j]; side.set(...POSE[k[1]]["hand" + s].pole); side.addScaledVector(d, -side.dot(d)); let a = Math.atan2(side.dot(d.clone().cross(ref)), side.dot(ref)); if (ks.length) a += 2 * Math.PI * Math.round((ks.at(-1).a - a) / (2 * Math.PI)); ks.push({ t: k[0], a }); }
      const slope = ks.slice(1).map((k, j) => (k.a - ks[j].a) / Math.max(1e-3, k.t - ks[j].t)), m = ks.map((_, j) => { const p = slope[j - 1], q = slope[j]; return p === undefined || q === undefined || p * q <= 0 ? 0 : 2 * p * q / (p + q); });
      for (let i = i0; i <= i1; i++) { const t = WAY.t0 + i * STEP; let j = 0; while (j < ks.length - 2 && t >= ks[j + 1].t) j++; const h = Math.max(1e-3, ks[j + 1].t - ks[j].t), x = clamp((t - ks[j].t) / h), x2 = x * x, x3 = x2 * x, a = (2 * x3 - 3 * x2 + 1) * ks[j].a + (x3 - 2 * x2 + x) * h * m[j] + (3 * x2 - 2 * x3) * ks[j + 1].a + (x3 - x2) * h * m[j + 1], { d, ref } = refs[s][i - i0]; WAY[s][i] = { pole: ref.clone().multiplyScalar(Math.cos(a)).addScaledVector(d.clone().cross(ref), Math.sin(a)).toArray() }; }
    }
    for (let i = i0; i <= i1; i++) { const o = vikingAt(WAY.t0 + i * STEP); for (const s of "RL") o["hand" + s].pole = WAY[s][i].pole; viking.pose(o); for (const s of "RL") { const a = viking.turn[s], b = i > i0 ? WAY[s][i - 1].turn : 0; WAY[s][i].turn = a + 2 * Math.PI * Math.round((b - a) / (2 * Math.PI)); } }
  }
}
function vikingMoves(t) { const o = vikingAt(t), i = Math.round((clamp(t, WAY.t0, WAY.t1) - WAY.t0) / STEP + 1e-6); for (const s of "RL") Object.assign(o["hand" + s], WAY[s][i]); return o; }
elbows();
const poseViking = (o) => { viking.pose(o); viking.toolAt(axe, "R"); viking.toolAt(shield, "L"); };
const HITP = (t) => t === 31.5 || t === 40.5 ? V(0, 1.32, POST_Z - POST_R) : t === 43.5 ? V(.02, 1.42, POST_Z - POST_R * .8) : V(t === 30 ? -.03 : 0, 1.44, POST_Z - POST_R);

// ---- the camera: [from, to, day, where, at what, angle, focus on, opening]
const pan = (a, b, k) => a.clone().lerp(b, k), shots = [
  [0, 9, 0, (t) => pan(V(.75, 1.30, 4.6), V(1.25, 1.36, 3.55), eIO(P(t, 2.5, 9.6))), (t) => pan(V(.22, 1.06, .1), V(.28, 1.17, .1), eIO(P(t, 3, 9))), 28, () => mason.w.head.p.clone().applyMatrix4(mason.root.matrixWorld), .10],
  [9, 12, 0, (t) => runeAt(2.4).add(pan(V(.52, .16, .66), V(.40, .06, .56), P(t, 9, 12))), () => runeAt(2.35).add(V(-.045, .02, .05)), 28, () => runeAt(2.4), .20],
  [12, 15.75, 0, (t) => mason.root.position.clone().add(pan(V(1.45, 1.42, .95), V(1.20, 1.52, 1.22), sm(P(t, 12, 15.75)))), () => mason.root.position.clone().add(V(.16, 1.42, .02)), 24, () => mason.w.head.p.clone().applyMatrix4(mason.root.matrixWorld), .16],
  [15.75, 18.75, 0, (t) => runeAt(5.5).add(pan(V(.62, -.34, .50), V(.44, -.26, .70), sm(P(t, 15.75, 18.75)))), () => runeAt(5.0).add(V(-.03, .05, .03)), 34, () => runeAt(5.3), .14],
  [18.75, 21.35, 0, (t) => V(mix(1.75, 1.62, P(t, 18.75, 21.4)), 1.05, mix(2.35, 2.2, P(t, 18.75, 21.4))), () => V(.55, 1.30, .12), 30, () => runeAt(7.5), .09],
  [21.35, 24, 0, (t) => pan(V(.42, 1.36, 2.2), V(.52, 1.46, 3.5), eIO(P(t, 21.2, 24.3))), () => V(.48, 1.28, .05), 32, () => onStone(0, 1.3), .08],
  [24, 27, 1, (t) => pan(V(-.92, 1.56, 1.62), V(-1.25, 1.50, 1.95), eIO(P(t, 24.6, 27.2))), (t) => pan(V(-.02, 1.42, .92), V(-.02, 1.40, .5), eIO(P(t, 24.9, 27))), 31, (t) => t < 25.3 ? V(0, 1.45, 1.05) : viking.w.head.p, .14],
  [27, 33, 1, (t) => { const a = mix(-1.35, -.62, sm(P(t, 27, 33))); return V(Math.sin(a) * 3.35, 1.18, .55 + Math.cos(a) * 3.35); }, () => V(0, 1.12, .48), 32, () => V(0, 1.3, .3), .06],
  [33, 37.5, 1, (t) => pan(V(-1.45, .40, 2.25), V(-1.20, .55, 2.05), sm(P(t, 33, 37.5))), (t) => pan(V(-.10, 1.42, .15), V(-.03, 1.34, .5), sm(P(t, 35.8, 37))), 36, (t) => pan(viking.w.head.p, V(0, 1.44, .95), P(t, 36.2, 36.7)), .10],
  [37.5, 41.25, 1, (t) => pan(V(-.34, 1.36, 2.35), V(-.22, 1.40, 1.95), sm(P(t, 37.5, 39.7))), () => V(0, 1.40, .1), 27, (t) => pan(viking.w.head.p.clone().add(V(0, .08, .1)), V(0, 1.3, .8), P(t, 40.2, 40.45)), .15],
  [41.25, 47.25, 1, (t) => pan(V(-1.95, .62, 3.35), V(-1.05, 1.10, 3.75), eIO(P(t, 41.25, 46.5))), (t) => pan(V(.02, 1.12, .55), V(.06, 1.22, .3), eIO(P(t, 43.8, 46.2))), 31, () => V(0, 1.3, .3), .06],
  [47.25, 49.1, 0, (t) => mason.markAt().addScaledVector(mason.markDir(), .92).add(V(mix(.16, .04, P(t, 47.25, 49.2)), .05, 0)), () => mason.markAt(), 22, () => mason.markAt(), .16],
  [49.1, 51, 1, (t) => viking.markAt().addScaledVector(viking.markDir(), .92).add(V(mix(.12, .0, P(t, 49, 51)), .05, 0)), () => viking.markAt(), 22, () => viking.markAt(), .16],
  [51, 61, 0, (t) => pan(V(.60, 1.02, 4.6), V(.60, 1.18, 5.15), eIO(P(t, 50.5, 55.5))), () => V(.60, 1.10, .2), 30, () => V(.6, 1.2, .5), .04],
];
export const CUTS = shots.map((s) => s[0]);

// ---- the font, from FUNT on, and then today, from TODAY on. The viking comes MORE seconds later than his own clock says.
// SKIP: what is left out of his training, [from on his clock, how long], LESS seconds in all.
// At STOP on that clock comes the word, from TALK on, and what is after it another LONG seconds later
const FUNT = 24, TODAY = 39, MORE = 27, SKIP = [[25.5, 1.5], [30.75, 7.5]], LESS = 9, STOP = 47.25, TALK = STOP + MORE - LESS, LONG = 15, CUT = []; for (let k = 36; k <= 46; k++) CUT.push(k * BEAT);
const own = (t) => t < FUNT ? t : t < TALK ? SKIP.reduce((u, [a, d]) => u < a ? u : u + d, Math.max(FUNT, t - MORE)) : Math.max(STOP - 1e-4, t - MORE + LESS - LONG);
const step = (t, a, b) => CUT.filter((x) => x >= a && x < b && x <= t).reduce((s, x) => s + eOut(P(t, x, x + .16)), 0) / CUT.filter((x) => x >= a && x < b).length;
const mid = V(FONT.x, 0, FONT.z), around = (a, r, y) => V(FONT.x + Math.sin(a) * r, y, FONT.z + Math.cos(a) * r), fontShots = [
  [24, 30, (t) => pan(V(-.16, .92, 5.0), V(-.42, 1.02, 5.35), sm(P(t, 23, 30.2))), (t) => pan(V(-.16, .88, 1), V(-.24, .84, 1.1), sm(P(t, 23, 30))), 30, () => around(0, .4, 1), .05],
  [30, 33, (t) => around(mix(.85, .50, sm(P(t, 30, 33))), 3.15, mix(.70, .86, P(t, 30, 33))), () => V(-.20, .93, 1.05), 32, () => around(.4, .35, .9), .08],
  [33, 36, (t) => around(mix(.52, .30, sm(P(t, 33, 36))), mix(1.28, 1.12, P(t, 33, 36)), 1.13), () => around(-.10, .40, .955), 30, () => around(-.05, .41, .95), .12],
  [36, 39, (t) => around(mix(.62, -.30, sm(P(t, 35.6, 39.2))), mix(1.75, 3.9, eIO(P(t, 36, 38.8))), mix(1.15, 1.22, P(t, 36, 39))), (t) => V(mix(0, -.18, P(t, 36.5, 39)), mix(.92, .94, P(t, 36, 39)), 1), 32, () => around(.1, .4, .95), .07],
];
function fontStage(t) {
  const s = fontShots.find((q) => t < q[1]) || fontShots[3], shape = t < 33 ? step(t, 27, 33) : 1, figures = t < 33 ? 0 : t < 36 ? .05 + .40 * step(t, 33, 36) : 1; carve(shape, figures);
  for (const o of [viking.root, axe, shield, post]) o.visible = false; font.visible = mason.root.visible = mason.tool.visible = stone.visible = true; cut.value = 8; shine.value = 1; stonePaper(true);
  const a = -.25, n = around(a, 1, 0).sub(mid), side = V(n.z, 0, -n.x), wall = t < 33 ? mix(.475, .425, shape) : .425, tip = around(a + (t < 33 ? 0 : .05 * Math.sin(Math.floor(t / BEAT) * 2.1)), wall, t < 30 ? 1.08 : t < 33 ? .98 : .96 + .05 * Math.cos(Math.floor(t / BEAT) * 1.7)), R = mason.root; let hits = [];
  chisel.visible = t < 36; if (t < 36) { R.position.copy(around(a, wall, 0)).addScaledVector(side, -.55).addScaledVector(n, .33); R.rotation.y = Math.atan2(tip.x - R.position.x, tip.z - R.position.z) - .12; R.updateMatrixWorld(true); const w = strike(t, tip, n, CUT, .10); hits = CUT.map((b) => ({ t: b, p: tip.clone().addScaledVector(n, .01), n: w.cd })); }
  else { R.position.set(-1.02, 0, .52); R.rotation.y = .95; mason.pose({ ...REST, look: [.35, 1.25, 1.6], hips: [0, -.012 + Math.sin(t * 1.9) * .003, 0] }); mason.toolAt(mason.tool, "R", .10); }
  chips(hits, t, { color: "#c9b0a4", size: t < 33 ? .017 : .008, force: t < 33 ? 1.0 : .7, spark: false, tone: "#c0a89c", big: 2 });
  const pos = s[2](t), at = s[3](t), d = pos.distanceTo(at), last = CUT.filter((h) => h <= t).pop(), kick = last === undefined || t >= 36 ? 0 : Math.exp(-(t - last) * 11) * .0028, free = d * .0022; pos.add(V(Math.sin(t * .9) * free + Math.sin(t * 71) * kick * d * .3, Math.sin(t * 1.23 + 1) * free + Math.cos(t * 83) * kick * d * .4, 0));
  camera.position.copy(pos); camera.fov = s[4]; camera.near = .06; camera.updateProjectionMatrix(); camera.up.set(0, 1, 0); camera.lookAt(at); camera.updateMatrixWorld();
  scene.environment = envs.night; scene.environmentIntensity = .42; moonlight.position.set(-5, 7, -6); moonlight.target.position.set(0, .8, 1); bounce.position.copy(camera.position).add(V(-1.5, 2, 0)); bounce.target.position.set(0, .8, 1); bounce.intensity = .55; topAt(0); world(t, 0, camera, true);
  return { focus: camera.position.distanceTo(s[5](t)), ap: s[6], paper: 0, draw: 1, at: new THREE.Vector2(.5, .5), day: 0, rays: 0, sun: null, ex: 1.45 };
}
function stage(t0) {
  if (t0 >= TODAY && t0 < FUNT + MORE) return { ...todayStage(t0 - TODAY), flash: .9 * eIn(P(t0, 50.35, 51)) };
  if (t0 >= TALK && t0 < TALK + LONG) return talkStage(t0 - TALK); hideTalk(); atDesk(false);
  if (t0 >= FUNT && t0 < TODAY) return fontStage(t0); font.visible = false;
  const t = clamp(own(t0), 0, SECONDS - MORE + LESS - LONG), i = shots.findIndex((s) => t < s[1]), s = shots[i < 0 ? shots.length - 1 : i], day = s[2], pair = t >= 51, closeA = t >= 47.25 && t < 49.1;
  mason.root.visible = mason.tool.visible = !day; chisel.visible = !day && t < 21.4; viking.root.visible = axe.visible = shield.visible = !!day || pair; stone.visible = !day; post.visible = !!day && !(t >= 37.5 && t < 41.25); stonePaper(t > 30);
  cut.value = cutAt(t); shine.value = t < 21 ? 0 : t < 47 ? P(t, 21.05, 23.6) : 1; topAt(0); let hits = [], tip = null;
  if (!day) {
    if (t < 21.35) { const w = masonWorks(t); tip = w.tip; hits = BLOWS.map((b) => ({ t: b, p: runeAt(cutAt(b - .001)).addScaledVector(w.n, .01), n: w.cd })); }
    else { const R = mason.root; if (pair) { R.position.set(-.42, 0, .55); R.rotation.y = .22; mason.pose({ ...REST, look: [.35, 1.62, 4], hips: [0, -.012 + Math.sin(t * 1.9) * .003, 0] }); }
      else if (closeA) { R.position.set(-.30, 0, .62); R.rotation.y = 1.15; mason.pose({ ...REST, look: [.8, 1.55, 3], handR: { p: [-.24, 1.10 + Math.sin(t * 1.9) * .004, .34], a: [.25, .95, .1], pole: [-1, -.5, -.3] } }); }
      else { R.position.set(-.36, 0, .92); R.rotation.y = 2.25; mason.pose({ ...REST, look: [.18, 1.42 + .1 * P(t, 21.4, 23), 1.5], hips: [0, -.012, 0] }); }
      mason.toolAt(mason.tool, "R", .10); }
    if (pair) { viking.root.position.set(1.62, 0, .55); viking.root.rotation.y = -.20; poseViking({ ...POSE.proud, look: [.30, 1.62, 4], hips: [0, -.03 + Math.sin(t * 1.7 + 1) * .003, 0], handR: { p: [-.27, 1.24, .25], a: [-.10, .74, -.66], f: [-.92, .15, .35], pole: [-.7, -.9, .1] } }); }
    chips(hits, t, { color: "#a9adb6", size: .0085, force: .75, spark: true, tone: "#8f98ab" });
  } else {
    viking.root.position.set(0, 0, 0); viking.root.rotation.y = 0; poseViking(vikingMoves(t)); topAt(P(t, 43.5, 60) * 16.5);
    hits = HITS.filter((h) => h !== 31.5 && h !== 40.5).map((h) => ({ t: h, p: HITP(h), n: V(-.25, .35, -.8).normalize() })); chips(hits, t, { color: "#d9b07c", size: t >= 43.5 ? .020 : .013, force: t >= 43.5 ? 1.35 : 1, spark: false, tone: "#d8b48a", big: 4 });
    const q = HITS.filter((h) => h <= t).pop() || 0, k = Math.exp(-(t - q) * 8) * Math.sin((t - q) * 48); post.rotation.x = k * .012; }
  const pos = s[3](t), at = s[4](t); const lh = [...(day ? HITS : BLOWS)].filter((h) => h <= t).pop(), kick = lh === undefined || (t > 21.5 && t < 24) ? 0 : Math.exp(-(t - lh) * 11) * (day ? .010 : .0028) * (lh === 43.5 || lh === 24 ? 2 : 1), d = pos.distanceTo(at);
  const free = d * .0022; pos.add(V(Math.sin(t * .9) * free + Math.sin(t * 71) * kick * d * .3, Math.sin(t * 1.23 + 1) * free + Math.cos(t * 83) * kick * d * .4, 0));
  camera.position.copy(pos); camera.fov = s[5]; camera.near = .06; camera.updateProjectionMatrix(); camera.up.set(Math.sin(t * .7) * .003, 1, 0); if (t >= 47.25 && t < 51) { const w = (day ? viking : mason).w; camera.up.copy(w.uarmR.p).sub(w.farmR.p).transformDirection((day ? viking : mason).root.matrixWorld).multiplyScalar(day ? 1 : .6).add(V(0, .5, 0)); } camera.lookAt(at); camera.updateMatrixWorld();
  scene.environment = envs[day ? "dawn" : "night"]; scene.environmentIntensity = day ? .55 : .42; sunlight.position.copy(SUN).multiplyScalar(14).add(V(0, .8, .4)); sunlight.target.position.set(0, .8, .4); moonlight.position.set(5, 7, -8); moonlight.target.position.set(.3, .8, .2); bounce.position.copy(camera.position).add(V(-1.5, 2, 0)); bounce.target.position.set(0, 1.2, 0); bounce.intensity = day ? 1.9 : pair ? 1.5 : .12;
  world(t, day, camera);
  const sc = (p) => { const v = p.clone().project(camera); return new THREE.Vector2(v.x * .5 + .5, v.y * .5 + .5); }, sun = sc(camera.position.clone().addScaledVector(SUN, 100)), front = SUN.dot(camera.getWorldDirection(V(0, 0, 0))) > .2;
  const paper = t < 9 ? 1 - eIO(P(t, 5.25, 7.4)) : t > 52.9 ? eIO(P(t, 53.1, 55.1)) : 0, f = s[6](t);
  return { focus: camera.position.distanceTo(f), ap: s[7], paper, draw: t < 9 ? P(t, 2.7, 4.6) : 1, at: t < 9 ? sc(runeAt(cutAt(5.25))) : sc(onStone(0, 1.3)), day, rays: day && front ? .17 : 0, sun, flash: t < 24 ? 0 : .75 * (1 - eOut(P(t, 24, 24.3))) * (t < 25 ? 1 : 0), ex: day ? .92 : 1.45 };
}

// ---- the words
const LATER = (w) => { const d = w[0] < FUNT ? 0 : MORE - LESS + LONG; return [w[0] + d, w[1] + d, ...w.slice(2)]; }, WORDS = [...[[7.6, 11.6, "Hegwaldr", "Stenhuggaren", ""], [21.8, 23.7, "", "Ristat för hand", ""], [47.6, 50.8, "", "Samma märke", ""]].map(LATER), [36.2, 38.6, "Stånga kyrka, Gotland", "Dopfunten", ""], [39.6, 42.9, "Hegwaldr", "I dag", "onpage"], [52.5, 56.2, "Hegwaldr", "Vikingen", ""], [TALK + 1, TALK + 3.8, "Hegwaldr", "Har ordet", "right"]];
$("#words").innerHTML = WORDS.map((w) => `<div class="beat ${w[4]}">${w[2] ? `<div class="chapter disp">${w[2]}</div>` : ""}<div class="line disp"><span>${w[3]}</span></div></div>`).join("");
// What is said in the picture, each line in its own box: [from, how long, its element, the words, when they come, the bars, how loud]
const said = [{ at: TODAY + SPOKEN[0], text: "Gör en 3D-modell av dopfunten.", told: TOLD, loud: LOUD }, ...SAYS.map((q) => ({ ...q, at: TALK + q.at }))].map((q, i) => { const e = i ? $(".said").cloneNode(true) : $(".said"); if (i) $(".said").after(e); e.querySelector("p").innerHTML = q.text.split(" ").map((w) => `<span>${w}</span>`).join(" "); return { ...q, long: q.loud.length / 10, e, words: [...e.querySelectorAll("span")], bars: [...e.querySelectorAll("i")] }; });
const els = [...document.querySelectorAll(".beat")];
window.seek = (real) => {
  let t = real; shoot(t, stage, window.moments || 8);
  WORDS.forEach(([a, b], i) => { const e = els[i], o = Math.min(P(t, a, a + .5), 1 - P(t, b - .45, b)); e.style.opacity = o; e.querySelector("span").style.transform = `translateY(${(1 - eOut(P(t, a, a + .8))) * 105}%)`; });
  for (const q of said) { const u = t - q.at, now = u > 0 ? q.loud[Math.floor(u * 10)] || 0 : 0; q.e.style.opacity = Math.min(P(u, -.35, -.05), 1 - P(u, q.long + .2, q.long + .5));
    q.words.forEach((e, i) => { e.style.opacity = P(u, q.told[i], q.told[i] + .12); }); q.bars.forEach((e, i) => { e.style.transform = `scaleY(${.10 + .90 * now * (.35 + .65 * Math.abs(Math.sin(real * 9 + i * 1.7)))})`; }); }
  t = t >= FUNT && t < FUNT + MORE ? 23.99 : own(t);
  $("#intro").style.opacity = 1 - P(t, 2.55, 3.05); $("#end").style.opacity = P(t, 55.1, 55.8);
  const bars = Math.min(eIO(P(t, 5.6, 7.2)), 1 - eIO(P(t, 52.8, 54))); for (const [q, m] of [["#top", -1], ["#bot", 1]]) $(q).style.transform = `translateY(${m * (1 - bars) * 100}%)`;
  $("#corner").style.opacity = .92 * Math.min(P(t, 7.4, 8), 1 - P(t, 50.4, 50.9)); $("#scrim").style.opacity = Math.max(...els.map((e) => e.classList.contains("onpage") ? 0 : +e.style.opacity));
};
await document.fonts.ready; await Promise.all([...document.images].map((i) => i.decode().catch(() => {}))); window.seek(4); window.ready = true;
