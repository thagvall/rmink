// The stage of the 3D film: helpers, light, the table, the tablet, the pen and the lens.
// One unit is a centimetre. The page lies in the plane y = 0 with its middle at the origin;
// at(x, y, h) turns a pixel of the page (1404 × 1872) and a height into a point of the stage.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { TexturePass } from "three/addons/postprocessing/TexturePass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

export const W = 1920, H = 1080, PW = 1404, PH = 1872, SW = 15.72, SH = 20.96, CM = SW / PW;
export const GOLD = new THREE.Color("#FFD633"), BLUE = new THREE.Color("#5b9bff"), ORANGE = new THREE.Color("#ff7a2e");

// ---- helpers: everything is a pure function of t
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const P = (t, a, b) => clamp((t - a) / (b - a));
export const eOut = (x) => 1 - Math.pow(1 - x, 3);
export const eIn = (x) => x * x * x;
export const eIO = (x) => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
export const eBack = (x) => x <= 0 ? 0 : 1 + 2.5 * Math.pow(x - 1, 3) + 1.5 * Math.pow(x - 1, 2);
export const mix = (a, b, x) => a + (b - a) * x;
export const fade = (t, a, b, f = .4) => Math.min(P(t, a, a + f), 1 - P(t, b - f, b));
export const pulse = (t, a, w = .12) => Math.exp(-Math.pow((t - a) / w, 2));
export const rng = (seed) => () => (seed = (seed * 16807) % 2147483647) / 2147483647;
export const at = (x, y, h = 0) => new THREE.Vector3((x / PW - .5) * SW, h, (y / PH - .5) * SH);

export const loader = new THREE.TextureLoader();
export const picture = (src) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => bad(new Error("missing " + src)); i.src = src; });
export const canvas = (w, h, draw) => { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); return c; };
export const texture = (source, srgb = true) => {
  const x = source instanceof HTMLCanvasElement ? new THREE.CanvasTexture(source) : new THREE.Texture(source);
  if (srgb) x.colorSpace = THREE.SRGBColorSpace;
  x.anisotropy = 16; x.needsUpdate = true;
  return x;
};
// A colour brighter than paper: what the bloom picks up.
export const hot = (color, k) => new THREE.Color(color).multiplyScalar(k);
export const glow = (color, k = 3, o = {}) => new THREE.MeshBasicMaterial({ color: hot(color, k), transparent: true, ...o });

export const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById("c"), antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;
renderer.localClippingEnabled = true;

export const scene = new THREE.Scene();
scene.background = new THREE.Color("#060c18");
scene.fog = new THREE.Fog("#060c18", 55, 130);
export const camera = new THREE.PerspectiveCamera(30, W / H, .5, 260);

// ---- light: soft boxes for the reflections, one key light with shadows, coloured fills
{
  const env = new THREE.Scene();
  env.background = new THREE.Color("#04070e");
  const box = (w, h, x, y, z, color, k) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: hot(color, k), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); env.add(m);
  };
  box(9, 4, -4, 9, -5, "#fff4e2", 9);
  box(2, 12, -11, 3, 2, "#cfe0ff", 7);
  box(2, 12, 11, 4, -3, "#5b8fe8", 6);
  box(14, 1.2, 0, 4, 12, "#ffffff", 2.4);
  box(5, 5, 6, 11, 5, "#dfe9ff", 3);
  box(40, 40, 0, -12, 0, "#0b1424", 1);
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(env, .03).texture;
  scene.environmentIntensity = .55;
}
export const key = new THREE.DirectionalLight("#fff1dc", 2.1);
key.position.set(-16, 34, -12); key.castShadow = true;
key.shadow.mapSize.set(4096, 4096); key.shadow.radius = 5; key.shadow.bias = -.0004; key.shadow.normalBias = .03;
Object.assign(key.shadow.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 4, far: 90 });
scene.add(key, key.target);
export const fill = new THREE.HemisphereLight("#cfdcf5", "#3a4660", .45); scene.add(fill);
export const rim = new THREE.DirectionalLight("#5f93ee", 1.1);
rim.position.set(22, 12, -20); scene.add(rim);
export const lamp = new THREE.PointLight("#ffb45e", 0, 60, 1.6); scene.add(lamp);   // moves with what happens
export const lamp2 = new THREE.PointLight("#5b9bff", 0, 60, 1.6); scene.add(lamp2);
for (const l of [lamp, lamp2]) { l.castShadow = true; l.shadow.mapSize.set(1024, 1024); l.shadow.bias = -.004; l.shadow.normalBias = .05; l.shadow.radius = 4; l.shadow.camera.near = .2; l.shadow.camera.far = 60; }

// ---- the table: dark stained oak
{
  const r = rng(11);
  const wood = canvas(2048, 2048, (g, w, h) => {
    g.fillStyle = "#141d2c"; g.fillRect(0, 0, w, h);
    for (let b = 0; b < 8; b++) {
      const x0 = b * w / 8, shade = r() * .5;
      g.save(); g.beginPath(); g.rect(x0, 0, w / 8 - 3, h); g.clip();
      g.fillStyle = `rgba(70,90,124,${.10 + shade * .16})`; g.fillRect(x0, 0, w / 8, h);
      for (let i = 0; i < 210; i++) {
        const x = x0 + r() * w / 8, amp = 6 + r() * 20, ph = r() * 9;
        g.strokeStyle = r() > .45 ? `rgba(4,8,16,${.12 + r() * .34})` : `rgba(130,156,196,${.03 + r() * .1})`;
        g.lineWidth = .6 + r() * 2.2; g.beginPath();
        for (let y = 0; y <= h; y += 64) { const X = x + Math.sin(y / 420 + ph) * amp + Math.sin(y / 130 + ph * 2) * 2; y ? g.lineTo(X, y) : g.moveTo(X, y); }
        g.stroke();
      }
      g.restore();
      g.fillStyle = "#03060c"; g.fillRect(x0 + w / 8 - 3, 0, 3, h);
    }
  });
  const map = texture(wood); map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(3, 3);
  const bump = texture(wood, false); bump.wrapS = bump.wrapT = THREE.RepeatWrapping; bump.repeat.set(3, 3);
  const top = new THREE.Mesh(new THREE.PlaneGeometry(300, 300), new THREE.MeshPhysicalMaterial({ map, bumpMap: bump, bumpScale: .6, roughnessMap: bump, roughness: .95, metalness: 0, clearcoat: .35, clearcoatRoughness: .34 }));
  top.rotation.x = -Math.PI / 2; top.position.y = -.62; top.receiveShadow = true;
  scene.add(top);
}
// Dust in the light
const DUST = 420, dust = new THREE.Points(new THREE.BufferGeometry(), new THREE.PointsMaterial({ color: hot("#a9c4ee", .55), size: .07, transparent: true, opacity: .55, depthWrite: false, blending: THREE.AdditiveBlending }));
{
  const r = rng(5), a = new Float32Array(DUST * 3);
  for (let i = 0; i < DUST; i++) a.set([(r() - .5) * 70, r() * 26, (r() - .5) * 70], i * 3);
  dust.geometry.setAttribute("position", new THREE.BufferAttribute(a, 3)); scene.add(dust);
}

// ---- the tablet, after a reMarkable 2: 18.7 × 24.6 × 0.47 cm
export const tab = new THREE.Group(); scene.add(tab);
export const sheet = document.createElement("canvas"); sheet.width = PW; sheet.height = PH;
export const ctx = sheet.getContext("2d");
export const screenTexture = texture(sheet);
const grain = canvas(512, 512, (g, w, h) => {
  const d = g.createImageData(w, h), r = rng(3);
  for (let i = 0; i < d.data.length; i += 4) { const v = 118 + r() * 34; d.data.set([v, v, v, 255], i); }
  g.putImageData(d, 0, 0);
});
export const paperBump = texture(grain, false); paperBump.wrapS = paperBump.wrapT = THREE.RepeatWrapping; paperBump.repeat.set(6, 8);
export const screenMaterial = new THREE.MeshPhysicalMaterial({ map: screenTexture, color: "#f1efe9", roughness: .78, bumpMap: paperBump, bumpScale: .12, clearcoat: .12, clearcoatRoughness: .6, envMapIntensity: .7 });
{
  const round = (w, h, r) => {
    const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0); s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2);
    s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI); s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5);
    return s;
  };
  const BW = 18.7, BH = 24.6, ox = -.42, oz = .18;
  const metal = new THREE.MeshPhysicalMaterial({ color: "#9a9da2", metalness: 1, roughness: .27, envMapIntensity: 1.7 });
  const face = new THREE.MeshPhysicalMaterial({ color: "#d9d8d3", roughness: .5, clearcoat: .25, clearcoatRoughness: .4 });
  const slab = (w, h, d, r, mat, bevel) => {
    const m = new THREE.Mesh(new THREE.ExtrudeGeometry(round(w - bevel * 2, h - bevel * 2, r), { depth: d - bevel * 2, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 6, curveSegments: 20 }), mat);
    m.rotation.x = -Math.PI / 2; m.castShadow = m.receiveShadow = true; return m;
  };
  const body = slab(BW, BH, .43, .5, metal, .07); body.position.set(ox, -.47 + .07, oz); tab.add(body);
  const front = slab(BW - .1, BH - .1, .06, .48, face, .02); front.position.set(ox, -.06, oz); tab.add(front);
  // The darker metal spine down the left
  const spine = new THREE.Mesh(new RoundedBoxGeometry(.95, .5, BH, 5, .12), new THREE.MeshPhysicalMaterial({ color: "#4a4d52", metalness: 1, roughness: .3, envMapIntensity: 1.8 }));
  spine.position.set(ox - BW / 2 + .47, -.2, oz); spine.castShadow = spine.receiveShadow = true; tab.add(spine);
  const gap = new THREE.Mesh(new THREE.PlaneGeometry(SW + .1, SH + .1), new THREE.MeshStandardMaterial({ color: "#55575a", roughness: .8 }));
  gap.rotation.x = -Math.PI / 2; gap.position.y = -.008; tab.add(gap);
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SW, SH), screenMaterial);
  screen.rotation.x = -Math.PI / 2; screen.receiveShadow = true; tab.add(screen);
}

// ---- the pen; its tip is the origin
export const pen = new THREE.Group(); scene.add(pen);
{
  const body = new THREE.MeshPhysicalMaterial({ color: "#26282c", roughness: .42, clearcoat: .5, clearcoatRoughness: .3, envMapIntensity: 1.5 });
  const v = (r, y) => new THREE.Vector2(r, y);
  const shaft = new THREE.Mesh(new THREE.LatheGeometry([v(.11, .62), v(.2, .95), v(.33, 1.7), v(.42, 2.8), v(.445, 4), v(.445, 14.6), v(.42, 15), v(.33, 15.2), v(0, 15.25)], 64), body);
  const nib = new THREE.Mesh(new THREE.LatheGeometry([v(0, 0), v(.03, .02), v(.055, .12), v(.075, .4), v(.12, .66)], 32), new THREE.MeshStandardMaterial({ color: "#c9c9c4", roughness: .6 }));
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(.449, .449, .07, 64), new THREE.MeshPhysicalMaterial({ color: "#a9adb4", metalness: 1, roughness: .2 }));
  ring.position.y = 13.7;
  const inner = new THREE.Group(); inner.add(shaft, nib, ring); inner.rotation.set(.42, 0, -.62);
  inner.traverse((m) => { m.castShadow = true; });
  pen.add(inner);
}
// The pen at a pixel of the page, lifted, leaning a little with its way
export const penAt = (x, y, lift = 0, lean = 0) => { pen.position.copy(at(x, y, lift + .015)); pen.rotation.set(lean * .12, lean * .25, lean * .1); };

// ---- signs that always face the lens
const signs = [];
export function sign(text, { size = .9, color = "#0F2240", back = "#FFD633", bold = 700, face = "Inter", icon = "", edge = "" } = {}) {
  const px = 96, pad = back ? 40 : 10, font = `${bold} ${px}px "${face}"`;
  const probe = document.createElement("canvas").getContext("2d"); probe.font = font;
  const w = Math.ceil(probe.measureText(text).width) + pad * 2, h = back ? 156 : 130;
  const c = canvas(w, h, (g) => {
    if (back) { g.fillStyle = back; g.beginPath(); g.roundRect(3, 3, w - 6, h - 6, 22); g.fill(); if (edge) { g.strokeStyle = edge; g.lineWidth = 6; g.stroke(); } }
    g.font = font; g.fillStyle = color; g.textBaseline = "middle"; g.fillText(text, pad, h / 2 + 5);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(size * w / h, size), new THREE.MeshBasicMaterial({ map: texture(c), transparent: true, depthTest: false, depthWrite: false, fog: false }));
  m.renderOrder = 50; m.visible = false; signs.push(m);
  m.show = (f, k = 1) => { m.visible = f > .001; m.material.opacity = clamp(f); m.scale.setScalar(Math.max(.001, k)); };
  return m;
}

// ---- points that fly from one place to another, glowing on the way
export function swarm(from, to, colors, { delay, size = .1, curl = 3, heat = 3.2, tint = GOLD, blend = THREE.AdditiveBlending } = {}) {
  const n = from.length / 3, g = new THREE.BufferGeometry(), r = rng(29), seed = new Float32Array(n * 3);
  for (let i = 0; i < n * 3; i++) seed[i] = r();
  g.setAttribute("position", new THREE.BufferAttribute(from, 3));
  g.setAttribute("aTo", new THREE.BufferAttribute(to, 3));
  g.setAttribute("aColor", new THREE.BufferAttribute(colors, 3));
  g.setAttribute("aSeed", new THREE.BufferAttribute(seed, 3));
  g.setAttribute("aDelay", new THREE.BufferAttribute(delay || new Float32Array(n), 1));
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: blend,
    uniforms: { f: { value: 0 }, size: { value: size }, curl: { value: curl }, heat: { value: heat }, tint: { value: tint }, alpha: { value: 1 } },
    vertexShader: `attribute vec3 aTo, aColor, aSeed; attribute float aDelay; uniform float f, size, curl, heat; uniform vec3 tint; varying vec3 vC; varying float vA;
      void main() {
        float x = clamp(f * 1.6 - aDelay * .6, 0., 1.), e = x * x * (3. - 2. * x), mid = sin(e * 3.14159);
        vec3 p = mix(position, aTo, e);
        float a = aSeed.x * 6.283 + e * (4. + aSeed.y * 5.), s = curl * mid * (.25 + aSeed.z);
        p += vec3(cos(a) * s, sin(a * .7 + aSeed.y * 6.) * s * .55 + mid * curl * .5, sin(a) * s);
        vC = mix(aColor, tint * heat, smoothstep(0., .25, mid)); vA = x <= 0. ? 0. : (x >= 1. ? 0. : smoothstep(0., .08, x) * (1. - smoothstep(.93, 1., x)));
        vec4 mv = modelViewMatrix * vec4(p, 1.);
        gl_Position = projectionMatrix * mv; gl_PointSize = size * (.5 + aSeed.y) * (1. + mid) * ${(H / 2 / Math.tan(Math.PI / 12)).toFixed(1)} / -mv.z;
      }`,
    fragmentShader: `uniform float alpha; varying vec3 vC; varying float vA; void main() { float d = length(gl_PointCoord - .5); if (d > .5) discard; gl_FragColor = vec4(vC, vA * alpha * smoothstep(.5, .1, d)); }`,
  });
  const pts = new THREE.Points(g, m); pts.frustumCulled = false; pts.visible = false;
  pts.at = (f, alpha = 1) => { pts.visible = f > 0 && f < 1 && alpha > 0; m.uniforms.f.value = f; m.uniforms.alpha.value = alpha; };
  return pts;
}
// A burst of sparks from a point
export function burst(p, color, n = 260, reach = 5, size = .1) {
  const from = new Float32Array(n * 3), to = new Float32Array(n * 3), col = new Float32Array(n * 3), r = rng(Math.round(Math.abs(p.x * 97 + p.z * 31) * 10) + 7), c = new THREE.Color(color);
  for (let i = 0; i < n; i++) {
    const a = r() * 6.283, u = r() * 1.6 - .5, q = Math.sqrt(1 - Math.min(1, u * u)), d = reach * (.3 + r() * .7);
    from.set([p.x, p.y, p.z], i * 3); to.set([p.x + Math.cos(a) * q * d, p.y + u * d, p.z + Math.sin(a) * q * d], i * 3); col.set([c.r * 3, c.g * 3, c.b * 3], i * 3);
  }
  const s = swarm(from, to, col, { size, curl: .5, tint: c, heat: 3.5 });
  s.fire = (t, a, len = 1.1) => { const x = P(t, a, a + len); s.at(eOut(x) * .72, 1 - x); };
  return s;
}
// A glowing line along points, drawn from its start
export function ribbon(points, color, { radius = .06, heat = 3, segments = 400, tension = .2, smooth = true } = {}) {
  let curve;
  if (smooth) curve = new THREE.CatmullRomCurve3(points, false, "catmullrom", tension);
  else { curve = new THREE.CurvePath(); for (let i = 1; i < points.length; i++) if (points[i].distanceTo(points[i - 1]) > 1e-4) curve.add(new THREE.LineCurve3(points[i - 1], points[i])); }
  const g = new THREE.TubeGeometry(curve, segments, radius, 8), m = new THREE.Mesh(g, glow(color, heat));
  m.curve = curve; m.visible = false;
  m.draw = (f, from = 0) => { m.visible = f > from; const n = segments * 48; g.setDrawRange(Math.floor(from * segments) * 48, Math.max(0, Math.floor(f * segments) - Math.floor(from * segments)) * 48); return n; };
  return m;
}

// ---- the lens: render, depth of field, bloom, tone, grain
const target = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(W, H, THREE.FloatType) });
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType }));
const dof = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, tDepth: { value: null }, near: { value: 1 }, far: { value: 1 }, focus: { value: 30 }, aperture: { value: 1 } },
  vertexShader: `varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse, tDepth; uniform float near, far, focus, aperture; varying vec2 u;
    float z(vec2 p) { float d = texture2D(tDepth, p).x; return near * far / (far - d * (far - near)); }
    float coc(float d) { return clamp(aperture * 26. * abs(d - focus) / d, 0., 15.); }
    void main() {
      float d0 = z(u), c0 = coc(d0); vec3 sum = texture2D(tDiffuse, u).rgb; float w = 1.;
      for (int i = 1; i < 64; i++) {
        float r = sqrt(float(i) / 64.) * 15., a = float(i) * 2.39996;
        vec2 p = u + vec2(cos(a), sin(a)) * r / vec2(${W}., ${H}.);
        float d = z(p), c = coc(d); if (d > d0) c = min(c, c0 * 1.5);
        float k = smoothstep(r - 1.5, r + 1.5, c); sum += min(texture2D(tDiffuse, p).rgb, vec3(12.)) * k; w += k;
      }
      gl_FragColor = vec4(sum / w, 1.);
    }`,
});
dof.uniforms.tDepth.value = target.depthTexture;   // set here: ShaderPass clones what it is given
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), .5, .55, 1.35);
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, zap: { value: 0 } },
  vertexShader: `varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float time, zap; varying vec2 u;
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + time * 43.1) * 43758.5453); }
    void main() {
      vec2 c = u - .5; float r2 = dot(c, c); vec2 o = c * r2 * (.004 + zap * .05);
      vec3 x = vec3(texture2D(tDiffuse, u + o).r, texture2D(tDiffuse, u).g, texture2D(tDiffuse, u - o).b);
      x *= 1. - r2 * .85; x += (h(gl_FragCoord.xy) - .5) * .011;
      gl_FragColor = vec4(x, 1.);
    }`,
});
composer.addPass(new TexturePass(target.texture)); composer.addPass(dof); composer.addPass(bloom); composer.addPass(new OutputPass()); composer.addPass(grade);
composer.renderToScreen = true;

export function shoot(t, { focus, aperture = .35, zap = 0, strength = .5 }) {
  dust.position.set(Math.sin(t * .11) * 2, Math.sin(t * .17) * .8, Math.cos(t * .09) * 2); dust.rotation.y = t * .006;
  for (const s of signs) if (s.visible) { s.quaternion.copy(camera.quaternion); if (s.parent && s.parent !== scene) s.quaternion.premultiply(s.parent.getWorldQuaternion(new THREE.Quaternion()).invert()); }
  lamp.intensity *= .2; lamp2.intensity *= .3;
  dof.uniforms.near.value = camera.near; dof.uniforms.far.value = camera.far; dof.uniforms.focus.value = focus; dof.uniforms.aperture.value = aperture;
  bloom.strength = strength; grade.uniforms.time.value = t % 7; grade.uniforms.zap.value = zap;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setRenderTarget(target); renderer.render(scene, camera); renderer.setRenderTarget(null);
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.12;
  composer.render();
}
