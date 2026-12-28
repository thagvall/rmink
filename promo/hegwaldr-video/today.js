// Today: the same font, drawn by hand on a tablet. A spoken line, and the drawing gets up from the page as a model.
// Everything a pure function of s, the seconds since the scene began. The page lies at y = 0; 1 cm is .08, so that the
// model stands on the page in the size the font has in the rest of the film.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { lines, inked, G } from "./figure.js";
import { scene, clamp, P, mix, eIO, eOut, sm, rng } from "./world.js";
import { renderer, camera } from "./lens.js";
import { font, carve, TURN } from "./font.js";
export const CM = .08, PW = 1404, PH = 1872, SW = 15.72 * CM, SH = 20.96 * CM, TABLE = -.055;
const V = (x, y, z) => new THREE.Vector3(x, y, z), UP = V(0, 1, 0);
export const canvas = (w, h, f) => { const c = document.createElement("canvas"); c.width = w; c.height = h; f(c.getContext("2d", { willReadFrequently: true }), w, h); return c; };
export const tex = (c, srgb = true) => { const t = new THREE.CanvasTexture(c); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t; };
export const DRAWN = 4.1, SPOKEN = [4.5, 7.2], LIFT = [7.6, 8.8], FILL = [8.6, 10.0];     // sound.py and voice.json follow these
// When each word of the spoken line comes, in seconds, and how loud the take is, ten times a second
export const TOLD = [0, .24, .42, 1.36, 1.62], LOUD = [0.15, 1, 0.94, 0.54, 0.25, 0.76, 0.81, 0.7, 0.66, 0.52, 0.48, 0.7, 0.54, 0.23, 0.38, 0.62, 0.18, 0.07, 0.15, 0.49, 0.75, 0.1, 0.13, 0.94, 0.36, 0.11, 0.2, 0.04, 0.02];
export const desk = new THREE.Group(), first = new THREE.Group(); desk.visible = false; scene.add(desk); desk.add(first);     // first: what only this scene has

// ---- the drawing: only the font, cut out of the page, and when the pen comes to each place. The bowl is there already
const img = await new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => bad(new Error("missing skiss-dopfunt.png")); i.src = "../out/hegwaldr/skiss-dopfunt.png"; });
const EDGE = [222, 250, 245, 225, 330, 216, 560, 220, 735, 222, 748, 255, 745, 320, 728, 420, 700, 490, 650, 560, 618, 590, 618, 640, 592, 680, 582, 720, 574, 770, 592, 810, 617, 845, 642, 890, 652, 940, 644, 1000, 560, 1007, 450, 1013, 340, 1006, 314, 997, 309, 950, 318, 925, 326, 890, 342, 855, 365, 810, 380, 775, 340, 758, 328, 715, 328, 685, 345, 655, 385, 643, 393, 638, 380, 600, 378, 580, 340, 548, 300, 515, 280, 480, 245, 400, 226, 330];
const WAY = [[392, 596], [402, 640], [345, 664], [334, 700], [346, 748], [388, 768], [378, 805], [346, 865], [327, 930], [320, 990], [400, 1000], [520, 1004], [640, 990], [641, 930], [622, 870], [590, 818], [570, 760], [580, 700], [603, 640], [608, 598],     // round the stem and the foot
  [430, 610], [560, 622], [420, 650], [590, 660], [360, 690], [590, 700], [350, 725], [585, 735], [400, 760], [565, 772], [410, 800], [580, 815], [375, 845], [610, 850], [370, 872], [620, 905], [335, 920], [630, 935], [340, 955], [630, 975], [345, 985]];   // the heads, the braid and the dark band
export const at = (px, py, h = 0) => V((px / PW - .5) * SW, h, (py / PH - .5) * SH);      // a point of the page
const ON = 1.653, page = (x, y) => [(x - 485) * ON + PW / 2, (y - 613) * ON + PH / 2 + 4];
const run = []; { let sum = 0; for (let i = 0; i < WAY.length; i++) { if (i) sum += Math.hypot(WAY[i][0] - WAY[i - 1][0], WAY[i][1] - WAY[i - 1][1]) * (i < 20 ? 1.25 : 1); run.push(sum); } for (let i = 0; i < run.length; i++) run[i] /= sum; }
const curve = new THREE.CatmullRomCurve3(WAY.map(([x, y]) => V(x, y, 0)), false, "centripetal");
const tipAt = (f) => { let i = 1; while (i < run.length - 1 && f > run[i]) i++; const u = clamp((f - run[i - 1]) / (run[i] - run[i - 1])); return curve.getPoint((i - 1 + u) / (WAY.length - 1)); };
const TW = 2106, TH = 2808, K = TW / PW, sheet = (() => {
  const c = canvas(TW, TH, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); g.save(); const s = ON * K, [ox, oy] = page(0, 0); g.translate(ox * K, oy * K); g.scale(s, s); g.beginPath(); for (let i = 0; i < EDGE.length; i += 2) g[i ? "lineTo" : "moveTo"](EDGE[i], EDGE[i + 1]); g.clip(); g.imageSmoothingQuality = "high"; g.drawImage(img, 0, 0); g.restore(); });
  const d = c.getContext("2d").getImageData(0, 0, TW, TH).data, when = new Float32Array(TW * TH).fill(9), out = new Uint8Array(TW * TH * 2), R = 27 * ON * K;
  for (let k = 0; k <= 1400; k++) { const p = tipAt(k / 1400), [x, y] = page(p.x, p.y), cx = x * K, cy = y * K; for (let j = Math.max(0, Math.floor(cy - R)); j < Math.min(TH, cy + R); j++) { const w = Math.sqrt(Math.max(0, R * R - (j - cy) ** 2)); for (let i = Math.max(0, Math.floor(cx - w)); i < Math.min(TW, cx + w); i++) if (when[j * TW + i] > 8) when[j * TW + i] = k / 1400; } }
  const bowl = page(0, 598)[1] * K;                     // above this the pen has been before
  for (let j = 0; j < TH; j++) for (let i = 0; i < TW; i++) { const a = j * TW + i, b = (TH - 1 - j) * TW + i, v = 1 - d[a * 4] / 255, k = clamp((v - .28) / .42); out[b * 2] = 255 * k; out[b * 2 + 1] = j < bowl ? 0 : 255 * Math.min(1, when[a] > 8 ? 1 : .01 + when[a] * .98); }
  const t = new THREE.DataTexture(out, TW, TH, THREE.RGFormat); t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 16; t.unpackAlignment = 1; t.needsUpdate = true; return t;
})();

// ---- the tablet, after a reMarkable 2: 18.7 × 24.6 × 0.47 cm
const ink = { draw: { value: 0 }, scan: { value: -1 }, wake: { value: 0 } };
export const std = (o) => new THREE.MeshPhysicalMaterial(o), add = (m, o, to = desk) => { m.castShadow = m.receiveShadow = true; if (o) lines(m, o); to.add(m); return m; };
{
  const round = (w, h, r) => { const s = new THREE.Shape(), x = -w / 2, y = -h / 2; s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0); s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2); s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI); s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5); return s; };
  const slab = (w, h, d, r, mat, b) => { const m = new THREE.Mesh(new THREE.ExtrudeGeometry(round(w - b * 2, h - b * 2, r), { depth: d - b * 2, bevelSize: b, bevelThickness: b, bevelSegments: 6, curveSegments: 20 }), mat); m.rotation.x = -Math.PI / 2; return m; };
  const BW = 18.7 * CM, BH = 24.6 * CM, ox = -.42 * CM, oz = .18 * CM;
  const body = add(slab(BW, BH, .43 * CM, .5 * CM, std({ color: "#8e9298", metalness: 1, roughness: .3 }), .07 * CM), { color: "#aeb2b8" }); body.position.set(ox, TABLE + .005, oz);
  const front = add(slab(BW - .1 * CM, BH - .1 * CM, .06 * CM, .48 * CM, std({ color: "#cfcec8", roughness: .55, clearcoat: .2, clearcoatRoughness: .4 }), .02 * CM)); front.position.set(ox, -.06 * CM, oz);
  const spine = add(new THREE.Mesh(new RoundedBoxGeometry(.95 * CM, .5 * CM, BH, 5, .12 * CM), std({ color: "#3f4247", metalness: 1, roughness: .34 })), { color: "#55585e" }); spine.position.set(ox - BW / 2 + .47 * CM, -.2 * CM, oz);
  const m = std({ map: sheet, color: "#ffffff", roughness: .8 }); m.onBeforeCompile = (s) => { Object.assign(s.uniforms, ink); s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nuniform float draw,scan,wake;")
    .replace("#include <map_fragment>", "vec2 q=texture2D(map,vMapUv).rg;float k=q.r*smoothstep(q.g-.006,q.g+.002,draw+.002);diffuseColor.rgb=mix(vec3(.80,.80,.775),vec3(.018,.019,.024),k);")
    .replace("#include <opaque_fragment>", "float nr=exp(-pow((vMapUv.y-scan)/.045,2.));outgoingLight+=nr*(vec3(.01,.05,.16)+k*vec3(.25,.8,2.0))+k*wake*vec3(.06,.26,.80);\n#include <opaque_fragment>"); };
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SW, SH), m); screen.rotation.x = -Math.PI / 2; screen.position.y = .001; screen.receiveShadow = true; first.add(screen);
}

// ---- the pen: its tip is the origin and it stands along y
export const pen = new THREE.Group(); desk.add(pen);
{
  const v = (r, y) => new THREE.Vector2(r * CM, y * CM);
  add(new THREE.Mesh(new THREE.LatheGeometry([v(.11, .62), v(.2, .95), v(.33, 1.7), v(.42, 2.8), v(.445, 4), v(.445, 14.6), v(.42, 15), v(.33, 15.2), v(0, 15.25)], 48), std({ color: "#2a2c31", roughness: .42, clearcoat: .5, clearcoatRoughness: .3 })), { color: "#4a4d55" }, pen);
  add(new THREE.Mesh(new THREE.LatheGeometry([v(0, 0), v(.03, .02), v(.055, .12), v(.075, .4), v(.12, .66)], 24), std({ color: "#c9c9c4", roughness: .6 })), null, pen);
}
// ---- the old tools beside it: copies of the mason's own, in the table's scale
export function tools(hammer, chisel) {
  for (const [src, pos, way, k] of [[hammer, V(-1.52, 0, .30), .34, 3.9], [chisel, V(-1.10, 0, .66), .20, 3.9]]) {
    const was = src.visible; src.visible = true; const c = src.clone(true), a = [], b = []; src.visible = was; src.traverse((o) => a.push(o)); c.traverse((o) => b.push(o)); a.forEach((o, i) => { const g = G.find((q) => q.mesh === o); if (g) G.push({ mesh: b[i], lit: g.lit, ink: g.ink }); });
    c.matrixAutoUpdate = true; c.position.copy(pos); c.quaternion.setFromAxisAngle(UP, way).multiply(new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), -Math.PI / 2)).multiply(new THREE.Quaternion().setFromAxisAngle(UP, Math.PI / 2)); c.scale.setScalar(k); c.visible = true; first.add(c); c.updateMatrixWorld(true); const box = new THREE.Box3().setFromObject(c); c.position.y += TABLE - box.min.y;
  }
}

// ---- the table and the room behind it
export let oak;
{
  const r = rng(11), wood = canvas(2048, 2048, (g, w, h) => { g.fillStyle = "#4a3122"; g.fillRect(0, 0, w, h); for (let b = 0; b < 6; b++) { const x0 = b * w / 6; g.save(); g.beginPath(); g.rect(x0, 0, w / 6 - 4, h); g.clip(); g.fillStyle = `rgba(150,98,58,${.10 + r() * .22})`; g.fillRect(x0, 0, w / 6, h);
    for (let i = 0; i < 260; i++) { const x = x0 + r() * w / 6, amp = 6 + r() * 22, ph = r() * 9; g.strokeStyle = r() > .45 ? `rgba(24,12,6,${.10 + r() * .32})` : `rgba(206,150,98,${.04 + r() * .12})`; g.lineWidth = .6 + r() * 2.4; g.beginPath(); for (let y = 0; y <= h; y += 64) { const X = x + Math.sin(y / 420 + ph) * amp + Math.sin(y / 130 + ph * 2) * 2; y ? g.lineTo(X, y) : g.moveTo(X, y); } g.stroke(); } g.restore(); g.fillStyle = "#0c0603"; g.fillRect(x0 + w / 6 - 4, 0, 4, h); } });
  const map = tex(wood), bump = tex(wood, false); for (const q of [map, bump]) { q.wrapS = q.wrapT = THREE.RepeatWrapping; q.repeat.set(3, 3); q.rotation = Math.PI / 2; }
  oak = inked(std({ map, bumpMap: bump, bumpScale: .8, roughness: .62, clearcoat: .18, clearcoatRoughness: .5 }), .35); const top = new THREE.Mesh(new THREE.PlaneGeometry(22, 9), oak); top.rotation.x = -Math.PI / 2; top.position.set(0, TABLE, .4); top.receiveShadow = true; first.add(top);
  const room = tex(canvas(2048, 1024, (g, w, h) => { const s = g.createLinearGradient(0, 0, 0, h); s.addColorStop(0, "#070d1c"); s.addColorStop(1, "#0d1526"); g.fillStyle = s; g.fillRect(0, 0, w, h); g.filter = "blur(10px)";
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { g.fillStyle = j ? "#3b5f9c" : "#2c4a80"; g.fillRect(300 + i * 190, 120 + j * 250, 170, 232); }                                                        // the window, at dusk
    for (let j = 0; j < 3; j++) { g.fillStyle = "#2b1a10"; g.fillRect(1180, 250 + j * 190, 640, 16); for (let i = 0; i < 17; i++) if (r() > .2) { g.fillStyle = ["#6a3a24", "#8a6a3c", "#33476a", "#54301f", "#a98a5a"][Math.floor(r() * 5)]; const q = 70 + r() * 70; g.fillRect(1192 + i * 37, 250 + j * 190 - q, 26 + r() * 8, q); } }          // books
    const l = g.createRadialGradient(1010, 420, 10, 1010, 420, 420); l.addColorStop(0, "rgba(255,190,110,.75)"); l.addColorStop(.15, "rgba(255,150,70,.34)"); l.addColorStop(1, "rgba(255,130,50,0)"); g.fillStyle = l; g.fillRect(500, 0, 1100, h); }));
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(22, 11), new THREE.MeshBasicMaterial({ map: room, fog: false })); wall.material.color.setScalar(1.7); wall.position.set(.6, .9, -8); first.add(wall);
}

// ---- light: a warm lamp, the blue of the window, and a glow from the model
const key = new THREE.SpotLight("#ffd3a0", 120, 30, .62, .7, 2), window_ = new THREE.DirectionalLight("#7ea6f0", 1.1), soft = new THREE.HemisphereLight("#8fa6d0", "#2a1c14", .55), glow = new THREE.PointLight("#5b9bff", 0, 9, 1.8);
key.position.set(3.0, 4.7, 1.9); key.target.position.set(0, 0, .1); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0004; key.shadow.normalBias = .012; key.shadow.radius = 5; key.shadow.camera.near = 1; key.shadow.camera.far = 14;
window_.position.set(-5, 3.4, -3.2); first.add(key, key.target, window_, window_.target, soft, glow);
export const env = (() => { const e = new THREE.Scene(); e.background = new THREE.Color("#060a14"); const box = (w, h, x, y, z, c, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: 2 })); m.position.set(x, y, z); m.lookAt(0, 0, 0); e.add(m); }; box(5, 3, 5, 8, -4, "#ffdcb0", 9); box(3, 9, -10, 4, -4, "#86aef2", 5); box(12, 1.4, 0, 5, 12, "#ffffff", 1.4); box(40, 40, 0, -10, 0, "#3a2516", 1); return new THREE.PMREMGenerator(renderer).fromScene(e, .03).texture; })();

// ---- the model: the finished font, first as lines, then as a surface
carve(1, 1); const src = font.geometry, pts = src.attributes.position.array.slice(), ROWS = 520, COLS = pts.length / 3 / ROWS, TOP = 1.166, cutY = { value: 0 }, edge = { value: 1 };
const model = new THREE.Group(), turn = new THREE.Group(); model.add(turn); first.add(model);
const clay = inked(std({ color: "#c9d3e2", roughness: .62, clearcoat: .12, clearcoatRoughness: .5, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }), .5); {
  const base = clay.onBeforeCompile; clay.onBeforeCompile = (s) => { base(s); s.uniforms.cutY = cutY; s.uniforms.edge = edge; s.fragmentShader = s.fragmentShader.replace("void main() {", "uniform float cutY,edge;\nvoid main() {\nif(vBind.y>cutY)discard;").replace("#include <opaque_fragment>", "outgoingLight+=edge*(exp(-(cutY-vBind.y)/.006)*vec3(.30,.85,1.9)+exp(-(cutY-vBind.y)/.10)*vec3(.01,.05,.14));\n#include <opaque_fragment>"); };
}
const g2 = new THREE.BufferGeometry(); g2.setAttribute("position", new THREE.BufferAttribute(pts, 3)); g2.setAttribute("normal", new THREE.BufferAttribute(src.attributes.normal.array.slice(), 3)); g2.setIndex(src.index);
const solid = add(new THREE.Mesh(g2, clay), { color: "#c9d3e2" }, turn); solid.frustumCulled = false; { const q = G.at(-1).ink; q.uniforms.cutY = cutY; q.fragmentShader = q.fragmentShader.replace("void main(){", "uniform float cutY;void main(){if(vP.y>cutY)discard;"); const dm = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); dm.onBeforeCompile = (s) => { s.uniforms.cutY = cutY; s.vertexShader = s.vertexShader.replace("void main() {", "varying float vY;\nvoid main() {\nvY=position.y;"); s.fragmentShader = s.fragmentShader.replace("void main() {", "varying float vY;uniform float cutY;\nvoid main() {\nif(vY>cutY)discard;"); }; solid.customDepthMaterial = dm; }
const wire = []; {                                       // rings and uprights over the surface; each point knows when it is drawn
  const p = [], q = [], put = (r, c, r2, c2, late) => { for (const [a, b] of [[r, c], [r2, c2]]) { const i = 3 * (a * COLS + b); p.push(pts[i], pts[i + 1], pts[i + 2]); q.push(clamp(pts[i + 1] / TOP * .8 + late)); } };
  for (let r = 0; r < ROWS; r += 8) for (let c = 0; c < COLS - 1; c += 6) put(r, c, r, Math.min(COLS - 1, c + 6), .2 * (.5 + .5 * Math.sin(c / COLS * Math.PI * 2 + r * .9)));
  for (let c = 0; c < COLS - 1; c += 32) for (let r = 0; r < ROWS - 3; r += 3) put(r, c, r + 3, c, .2 * ((c * 7.13) % 1));
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); g.setAttribute("q", new THREE.Float32BufferAttribute(q, 1));
  for (const o of [[0, 0], [1, 0], [0, 1]]) { const m = new THREE.LineSegments(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { f: { value: 0 }, a: { value: 1 }, o: { value: new THREE.Vector2(o[0] / 1920 * 2, o[1] / 1080 * 2) } }, vertexShader: "attribute float q;varying float vq;varying float face;uniform vec2 o;void main(){vq=q;vec4 m=modelViewMatrix*vec4(position,1.);vec3 n=normalize(normalMatrix*vec3(position.x,.0001,position.z));face=dot(n,normalize(-m.xyz));gl_Position=projectionMatrix*m;gl_Position.xy+=o*gl_Position.w;}",
    fragmentShader: "varying float vq;varying float face;uniform float f,a;void main(){if(vq>f)discard;float n=exp(-(f-vq)/.05);gl_FragColor=vec4(mix(vec3(.10,.34,.95),vec3(.9,1.6,2.4),n)*a*mix(.10,1.,smoothstep(-.15,.35,face)),1.);}" })); m.frustumCulled = false; turn.add(m); wire.push(m); }
}

// ---- in and out of the scene: all else is put away, and comes back as it was
let kept = null;
export function atDesk(on) {
  if (on && !kept) { kept = new Map(); for (const o of scene.children) if (o !== desk) { kept.set(o, o.visible); o.visible = false; } desk.visible = true; }
  if (!on && kept) { for (const [o, v] of kept) o.visible = v; kept = null; desk.visible = false; }
}
const pan = (a, b, k) => a.clone().lerp(b, k), WRITE = V(.50, .78, .37).normalize(), REST = V(.10, .012, -1).normalize(), BASE = page(480, 1006), foot = at(BASE[0], BASE[1], .004);
export function todayStage(s) {
  atDesk(true); first.visible = true; const f = P(s, 0, DRAWN); ink.draw.value = f >= 1 ? 1.01 : f;
  const tip = tipAt(f), [px, py] = page(tip.x, tip.y), hand = at(px, py, .003 + .012 * Math.max(0, Math.sin(f * 90)) * (f < 1 ? .3 : 0)), next = tipAt(Math.min(1, f + .01)), lean = clamp((next.x - tip.x) * .004, -.07, .07), away = eIO(P(s, DRAWN + .05, DRAWN + 1.25)), lay = V(1.02, TABLE + .038, .78);
  pen.position.copy(hand).lerp(lay, away); pen.position.y += Math.sin(away * Math.PI) * .42; pen.quaternion.setFromUnitVectors(UP, WRITE.clone().add(V(lean, 0, 0)).normalize()).slerp(new THREE.Quaternion().setFromUnitVectors(UP, REST), away);
  ink.scan.value = s > 7.1 && s < 8.0 ? mix(1.0, .0, P(s, 7.1, 8.0)) : -9; ink.wake.value = .9 * P(s, 7.3, 7.9) * (1 - P(s, LIFT[0] + .3, LIFT[1] + .4));
  const up = eIO(P(s, ...LIFT)), fill = sm(P(s, ...FILL)), drawn = P(s, 7.3, 8.4);
  model.visible = s > 7.3; model.position.copy(foot).lerp(V(0, .004, .22), up); model.rotation.x = -Math.PI / 2 * (1 - up); model.scale.set(1, 1, mix(.012, 1, eOut(P(up, .02, .8)))); turn.rotation.y = TURN + .85 * sm(P(s, LIFT[0] + .5, 13));
  cutY.value = fill * (TOP + .02) - .001; edge.value = 1 - P(s, FILL[1], FILL[1] + .35); solid.visible = fill > 0;
  for (const m of wire) { m.visible = s > 7.3; m.material.uniforms.f.value = drawn * 1.05; m.material.uniforms.a.value = mix(.34, .06, fill); }
  glow.position.set(-.5, .5 + .3 * fill, 1.9); glow.intensity = 1.3 * P(s, 7.1, 7.9) * (1 - .8 * P(s, FILL[1], FILL[1] + .8));
  key.intensity = 105; const k = eIO(P(s, DRAWN - .1, 7.4)), rise = eIO(P(s, 7.1, 9.0)), out = sm(P(s, 7.4, 12)), pos = pan(pan(V(.62, 1.30, 1.95), V(.50, 1.24, 1.82), P(s, 0, 4)), pan(V(-.55, 1.46, 3.9), V(-.55, 1.42, 4.5), rise).lerp(V(.40, 1.16, 4.2), out), k), look = pan(V(.10, 0, .26), pan(V(0, .10, .22), V(0, .52, .12), rise), k), d = pos.distanceTo(look);
  pos.add(V(Math.sin(s * .9) * d * .002, Math.sin(s * 1.23 + 1) * d * .002, 0)); camera.position.copy(pos); camera.fov = 30; camera.near = .06; camera.updateProjectionMatrix(); camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateMatrixWorld();
  scene.environment = env; scene.environmentIntensity = .55; scene.fog.color.set("#070d1a"); scene.fog.density = .03;
  const focus = pan(hand, pan(V(0, .02, .2), V(0, .6, .55), P(s, LIFT[0], LIFT[1])), k);
  return { focus: camera.position.distanceTo(focus), ap: mix(.12, .09, k), paper: 0, draw: 1, at: new THREE.Vector2(.5, .5), day: 0, rays: 0, sun: null, ex: 1.25 };
}
