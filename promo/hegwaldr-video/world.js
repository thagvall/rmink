// The place: ground, grass, spruces, fire, sky, the rune stone, axe, shield and post. Metres; everything a pure function of t.
import * as THREE from "three";
import { mergeVertices } from "three/addons/utils/BufferGeometryUtils.js";
import { inked, lines, NOISE, G } from "./figure.js";
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), P = (t, a, b) => clamp((t - a) / (b - a)), mix = (a, b, x) => a + (b - a) * x;
export const eIO = (x) => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2, eOut = (x) => 1 - Math.pow(1 - x, 3), eIn = (x) => x * x * x, sm = (x) => x * x * (3 - 2 * x);
export const rng = (s) => () => (s = (s * 16807) % 2147483647) / 2147483647;
const V3 = (x, y, z) => new THREE.Vector3(x, y, z), canvas = (w, h, f) => { const c = document.createElement("canvas"); c.width = w; c.height = h; f(c.getContext("2d"), w, h); return c; };
const tex = (c, srgb = true) => { const t = new THREE.CanvasTexture(c); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t; };
export const scene = new THREE.Scene(); scene.fog = new THREE.FogExp2("#0b1830", .05);
export const night = new THREE.Group(), dawn = new THREE.Group(); scene.add(night, dawn);

// ---- sky
export const sky = new THREE.Mesh(new THREE.SphereGeometry(180, 48, 32), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { day: { value: 0 }, t: { value: 0 }, sun: { value: V3(0, .1, -1) }, moon: { value: V3(.42, .34, -.84).normalize() } },
  vertexShader: `varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader: `varying vec3 d;uniform float day,t;uniform vec3 sun,moon;${NOISE}
  float fb(vec3 p){return n3(p)*.5+n3(p*2.1)*.27+n3(p*4.3)*.15+n3(p*8.7)*.08;}
  void main(){vec3 v=normalize(d);float h=max(v.y,0.);
   vec3 n=mix(vec3(.035,.075,.16),vec3(.004,.010,.030),pow(h,.45));vec3 c=floor(v*230.);float s=h3(c);n+=step(.9982,s)*vec3(.8,.9,1.2)*(.5+.5*sin(t*2.+s*9e3))*smoothstep(.02,.2,h);
   float a=fb(vec3(v.x*3.+t*.02,v.y*1.2,v.z*3.));float band=smoothstep(.40,.62,a)*smoothstep(.05,.22,h)*smoothstep(.75,.3,h);n+=band*(.5+.5*n3(vec3(v.x*42.+t*.25,1.,v.z*42.)))*vec3(.02,.16,.17);
   float m=dot(v,moon);n+=smoothstep(.99955,.9997,m)*vec3(2.2,2.4,2.7)*(.75+.25*fb(v*60.))+pow(max(m,0.),260.)*vec3(.14,.2,.32)+pow(max(m,0.),14.)*vec3(.02,.035,.065);
   vec3 g=mix(vec3(1.25,.56,.22),vec3(.13,.21,.42),pow(h,.42));float q=max(dot(v,sun),0.);g+=pow(q,900.)*vec3(11.,7.,3.2)+pow(q,60.)*vec3(1.0,.48,.17)+pow(q,7.)*vec3(.55,.24,.08);
   float cl=smoothstep(.46,.70,fb(vec3(v.x*5.,v.y*19.,v.z*5.+t*.006)))*smoothstep(.02,.12,h);g=mix(g,vec3(.32,.19,.25)+pow(q,5.)*vec3(1.5,.62,.2),cl*.55);
   gl_FragColor=vec4(mix(n,g,day),1.);}` }));
sky.renderOrder = -10; sky.frustumCulled = false; scene.add(sky);

// ---- light
export const moonlight = new THREE.DirectionalLight("#86aef2", 1.5), sunlight = new THREE.DirectionalLight("#ffb066", 7.5), hemi = new THREE.HemisphereLight("#54719f", "#1b1a1c", .5), bounce = new THREE.DirectionalLight("#cfdcff", .8);
moonlight.position.set(7, 7, -9); night.add(moonlight, moonlight.target); dawn.add(sunlight, sunlight.target); scene.add(bounce, bounce.target); scene.add(hemi);
for (const [l, k] of [[moonlight, 3.2], [sunlight, 4]]) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -.0006; l.shadow.normalBias = .012; l.shadow.radius = 3; Object.assign(l.shadow.camera, { left: -k, right: k, top: k, bottom: -k, near: 1, far: 40 }); }
export const fires = [V3(1.72, 0, .70), V3(-1.75, 0, -.95)].map((p, i) => {
  const l = new THREE.PointLight("#ffae78", 0, 22, 1.7); l.position.set(p.x, 1.74, p.z); if (!i) { l.castShadow = true; l.shadow.mapSize.set(1024, 1024); l.shadow.bias = -.004; l.shadow.normalBias = .02; l.shadow.radius = 5; l.shadow.camera.near = .25; l.shadow.camera.far = 14; }
  const g = new THREE.Group(); g.position.copy(p); const iron = inked(new THREE.MeshStandardMaterial({ color: "#2c2523", roughness: .6, metalness: .6 }));
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(.024, .03, 1.5, 12), inked(new THREE.MeshStandardMaterial({ color: "#5b4029", roughness: .9 }))); pole.position.y = .75; pole.castShadow = true;
  const cup = new THREE.Mesh(new THREE.CylinderGeometry(.11, .05, .17, 20, 1, true), iron); cup.material.side = THREE.DoubleSide; cup.position.y = 1.54;
  const flame = new THREE.Mesh(new THREE.PlaneGeometry(.62, .95), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { t: { value: 0 }, s: { value: i * 7.3 } },
    vertexShader: `varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `varying vec2 u;uniform float t,s;${NOISE}void main(){vec2 p=vec2(u.x-.5,u.y);float n=n3(vec3(p.x*7.,p.y*5.-t*3.4,s+t*.6))-.5,m=n3(vec3(p.x*17.,p.y*12.-t*6.,s))-.5;p.x+=(n*.26+m*.10)*p.y*1.3;float w=.20*(1.-pow(p.y,1.25))*smoothstep(-.02,.16,p.y);float f=smoothstep(w,w*.12,abs(p.x))*smoothstep(1.,.45,p.y+n*.5);vec3 c=mix(vec3(2.6,.42,.05),vec3(6.5,3.4,1.05),f*f*smoothstep(.95,.05,p.y));gl_FragColor=vec4(c*f,f);}` }));
  flame.position.y = 1.97; g.add(pole, cup, flame); night.add(g, l); return { l, flame, p, g };
});

// ---- ground
const r0 = rng(17);
const gh = (x, z) => { const d = Math.hypot(x, z); return sm(P(d, 4, 16)) * (Math.sin(x * .31 + 1) * Math.cos(z * .27) * .55 + Math.sin(x * .11 - z * .13) * .9) + sm(P(d, 20, 70)) * 5; };
{ const c = canvas(2048, 2048, (g, w, h) => { g.fillStyle = "#4b4a36"; g.fillRect(0, 0, w, h); for (let i = 0; i < 52000; i++) { const x = r0() * w, y = r0() * h, k = r0(); g.fillStyle = k < .4 ? `rgba(36,34,24,${r0() * .4})` : k < .75 ? `rgba(108,104,66,${r0() * .32})` : `rgba(140,122,92,${r0() * .28})`; g.beginPath(); g.ellipse(x, y, 1 + r0() * 9, 1 + r0() * 5, r0() * 3, 0, 7); g.fill(); } });
  const a = tex(c), b = tex(c, false); for (const q of [a, b]) { q.wrapS = q.wrapT = THREE.RepeatWrapping; q.repeat.set(40, 40); }
  const g = new THREE.PlaneGeometry(200, 200, 220, 220).rotateX(-Math.PI / 2), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, gh(p.getX(i), p.getZ(i))); g.computeVertexNormals();
  const m = new THREE.Mesh(g, inked(new THREE.MeshStandardMaterial({ map: a, bumpMap: b, bumpScale: 2.2, roughness: .95 }), .5)); m.receiveShadow = true; scene.add(m); }
const wind = { value: 0 };
{ const n = 46000, g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute([-.0045, 0, 0, .0045, 0, 0, -.003, .55, .02, .003, .55, .02, 0, 1, .09], 3)); g.setIndex([0, 1, 2, 2, 1, 3, 2, 3, 4]); g.computeVertexNormals();
  const m = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: .85, side: THREE.DoubleSide }); m.onBeforeCompile = (s) => { s.uniforms.wind = wind; s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float wind;").replace("#include <begin_vertex>", `#include <begin_vertex>\nvec3 gp=(instanceMatrix*vec4(0.,0.,0.,1.)).xyz;transformed.xz+=vec2(sin(wind*1.7+gp.x*1.3+gp.z*.7),cos(wind*1.3+gp.x*.6))*.06*position.y*position.y;`); };
  const o = new THREE.InstancedMesh(g, m, n), M = new THREE.Matrix4(), q = new THREE.Quaternion(), c = new THREE.Color();
  for (let i = 0; i < n; i++) { const a = r0() * 6.283, d = Math.pow(r0(), .62) * 17, x = Math.cos(a) * d, z = Math.sin(a) * d, bare = Math.max(P(Math.hypot(x, z), .5, 2.4), .04), clump = .5 + .5 * Math.sin(x * 2.3 + Math.sin(z * 1.9) * 2) * Math.cos(z * 2.1), h = (.05 + r0() * .19 * clump) * bare; q.setFromEuler(new THREE.Euler((r0() - .5) * .7, r0() * 6.28, (r0() - .5) * .7));
    M.compose(V3(x, gh(x, z), z), q, V3(1.1, h, 1.1)); o.setMatrixAt(i, M); o.setColorAt(i, c.setHSL(.13 + r0() * .07, .30 + r0() * .2, .13 + r0() * .17)); } o.receiveShadow = true; o.frustumCulled = false; scene.add(o); }
{ let g = new THREE.IcosahedronGeometry(1, 7); g.deleteAttribute("normal"); g.deleteAttribute("uv"); g = mergeVertices(g, 1e-4); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const v = V3(p.getX(i), p.getY(i), p.getZ(i)), k = 1 + .20 * Math.sin(v.x * 3 + v.y * 2.4) * Math.cos(v.z * 3.4) + .07 * Math.sin(v.x * 9 - v.z * 7) * Math.cos(v.y * 8) + .025 * Math.sin(v.y * 23 + v.x * 19); p.setXYZ(i, v.x * k, v.y * k * .7, v.z * k); } g.computeVertexNormals();
  const o = new THREE.InstancedMesh(g, inked(new THREE.MeshStandardMaterial({ color: "#8e8a84", roughness: .92 })), 150), M = new THREE.Matrix4(); for (let i = 0; i < 150; i++) { const a = r0() * 6.283, d = i < 70 ? .5 + r0() * 1.4 : 2.2 + r0() * 13, s = i < 70 ? .012 + r0() * .028 : .05 + r0() * r0() * .5, x = Math.cos(a) * d + (i < 70 ? .35 : 0), z = Math.sin(a) * d; M.compose(V3(x, gh(x, z) + s * .2, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(r0(), r0() * 6, r0())), V3(s, s, s)); o.setMatrixAt(i, M); } o.castShadow = o.receiveShadow = true; o.frustumCulled = false; scene.add(o); }
{ const parts = [], add = (g, y) => { g.translate(0, y, 0); parts.push(g); }; add(new THREE.CylinderGeometry(.1, .16, 1.6, 7), .8); for (let i = 0; i < 15; i++) add(new THREE.ConeGeometry(1.7 * (1 - i / 15.6), 1.15, 40, 2, true), 1.45 + i * .53);
  const pos = [], nor = []; for (const g of parts) { const q = g.toNonIndexed(); const p = q.attributes.position; for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)), rr = Math.hypot(p.getX(i), p.getZ(i)), k = 1 + .06 * Math.sin(a * 10 + p.getY(i) * 3) * (rr > .5 ? 1 : .2); pos.push(p.getX(i) * k, p.getY(i) - rr * .16 * (1 + Math.sin(a * 13)), p.getZ(i) * k); nor.push(q.attributes.normal.getX(i), q.attributes.normal.getY(i), q.attributes.normal.getZ(i)); } }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3)); const n = 420, o = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ color: "#1d2a22", roughness: 1, side: THREE.DoubleSide, onBeforeCompile: (s) => { s.fragmentShader = s.fragmentShader.replace("#include <color_fragment>", "#include <color_fragment>\nif (!gl_FrontFacing) diffuseColor.rgb *= .12;"); } }), n), M = new THREE.Matrix4();
  for (let i = 0; i < n; i++) { const a = r0() * 6.283, d = 15 + Math.pow(r0(), .7) * 48, s = .8 + r0() * 1.25, x = Math.cos(a) * d, z = Math.sin(a) * d, gap = z < -8 && Math.abs(x + z * .95) < 9 ? .28 : 1; M.compose(V3(x, gh(x, z) - .2, z), new THREE.Quaternion().setFromEuler(new THREE.Euler((r0() - .5) * .06, r0() * 6, (r0() - .5) * .06)), V3(s, s * (1 + r0() * .4) * gap, s)); o.setMatrixAt(i, M); } o.frustumCulled = false; scene.add(o); }
// Mist in sheets, and what floats in the light
const puff = tex(canvas(256, 256, (g) => { const a = g.createRadialGradient(128, 128, 0, 128, 128, 128); a.addColorStop(0, "rgba(255,255,255,1)"); a.addColorStop(.45, "rgba(255,255,255,.42)"); a.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = a; g.fillRect(0, 0, 256, 256); }));
const mist = []; for (let i = 0; i < 44; i++) { const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: puff, transparent: true, depthWrite: false, opacity: .06, fog: false })), a = r0() * 6.283, d = 4.5 + r0() * 17; m.userData = { x: Math.cos(a) * d, z: Math.sin(a) * d, y: .3 + r0() * .8, k: r0() * 9, s: 5 + r0() * 8, near: d }; scene.add(m); mist.push(m); }
const points = (n, size, color, blend) => { const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3)); const p = new THREE.Points(g, new THREE.PointsMaterial({ size, map: puff, color, vertexColors: true, transparent: true, depthWrite: false, blending: blend ? THREE.AdditiveBlending : THREE.NormalBlending, fog: false })); p.frustumCulled = false; return p; };
const embers = points(170, .024, "#ffffff", true); night.add(embers); const motes = points(420, .017, "#ffffff", true); dawn.add(motes);
const seeds = Array.from({ length: 600 }, () => [r0(), r0(), r0(), r0()]);

// ---- the rune stone. Its front is flat; the marks are cut into it as far as `cut` says
export const RUNES = "ᚼᛂᚵᚢᛆᛚᛑᚱ", RX = -.44, RW = .11, RY = 1.205, RH = .21;
const half = (y) => { const u = y / 2.25; return .60 * (1 - .10 * (1 - u)) * Math.pow(Math.max(0, 1 - Math.pow(clamp((u - .58) / .42), 2.6)), .5) * (1 + .02 * Math.sin(y * 5)); };
export const stone = new THREE.Group(); scene.add(stone);
export const cut = { value: 0 }, shine = { value: 0 };
export const STONE_Z = .17;
export let stonePaper = () => {};
export async function makeStone() {
  const font = new FontFace("Runic", "url(../out/hegwaldr/noto-sans-runic-runic-400-normal.woff2)"); await font.load(); document.fonts.add(font);
  const logo = await new Promise((ok) => { const i = new Image(); i.onload = () => ok(i); i.src = "../out/hegwaldr/logga.png"; });
  const W = 1536, H = 2400, X = (x) => (x + .72) / 1.44 * W, Y = (y) => (1 - y / 2.25) * H, S = W / 1.44;
  const c = canvas(W, H, (g) => {
    g.fillStyle = "#000"; g.fillRect(0, 0, W, H); g.lineJoin = g.lineCap = "round";
    const edge = (inset) => { const p = []; for (let y = .55; y < 2.24; y += .01) { const h = half(y) - inset; if (h > 0 && y < 2.25 - inset * .9) p.push([h, y]); } return [...p, ...p.slice().reverse().map(([x, y]) => [-x, y])]; };
    const band = (pts, w) => { for (const [lw, col] of [[w, "#fff"], [w - .022, "#000"]]) { g.lineWidth = lw * S; g.strokeStyle = col; g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(X(x), Y(y)) : g.moveTo(X(x), Y(y))); g.stroke(); } };
    // the serpent: up one side, over the top and down the other, its two ends knotted below
    band(edge(.105), .115);
    const knot = (s) => Array.from({ length: 90 }, (_, i) => { const u = i / 89; return [s * (.42 * Math.cos(u * 4.4) * (1 - u * .25)), .62 - .02 * u + .17 * Math.sin(u * 8.8) * (1 - u * .3) - u * .10]; });
    band(knot(1), .085); band(knot(-1), .085);
    g.fillStyle = "#fff"; for (const s of [-1, 1]) { g.beginPath(); g.arc(X(s * .13), Y(.53), .012 * S, 0, 7); g.fill(); }
    const lh = .40 * S, lw = lh * logo.width / logo.height, q = canvas(Math.ceil(lw), Math.ceil(lh), (k) => { k.drawImage(logo, 0, 0, lw, lh); k.globalCompositeOperation = "source-in"; k.fillStyle = "#fff"; k.fillRect(0, 0, lw, lh); }); g.drawImage(q, X(0) - lw / 2, Y(1.745) - lh / 2);
    g.lineWidth = .010 * S; g.strokeStyle = "#fff"; for (const y of [RY + RH + .03, RY - .03]) { g.beginPath(); g.moveTo(X(-.42), Y(y)); g.lineTo(X(.42), Y(y)); g.stroke(); }
    g.font = `${.262 * S}px Runic`; g.textAlign = "center"; g.textBaseline = "alphabetic"; g.lineWidth = .009 * S;
    [...RUNES].forEach((r, i) => { const m = g.measureText(r), k = RH * S / (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent); g.save(); g.translate(X(RX + (i + .5) * RW), Y(RY) - m.actualBoundingBoxDescent * k); g.scale(Math.min(k, .080 * S / (m.actualBoundingBoxLeft + m.actualBoundingBoxRight)), k); g.translate((m.actualBoundingBoxLeft - m.actualBoundingBoxRight) / 2, 0); g.fillText(r, 0, 0); g.restore(); });
  });
  const soft = canvas(W, H, (g) => { g.filter = "blur(2.4px)"; g.drawImage(c, 0, 0); });
  const map = tex(soft, false); map.generateMipmaps = true;
  const N = 200, M = 220, pos = [], idx = [], sg = (x, p) => Math.sign(x) * Math.pow(Math.abs(x), p), n1 = (x, y, z) => Math.sin(x * 9 + y * 4) * Math.cos(y * 7 - z * 5) * .5 + Math.sin(x * 21 + z * 17) * Math.cos(y * 19) * .25;
  for (let j = 0; j <= M; j++) { const y = 2.249 * j / M, w = half(y), d = .17 * Math.pow(Math.min(1, w / .30), .6) + .001; for (let i = 0; i <= N; i++) { const a = i / N * 6.28318, x = sg(Math.cos(a), .36) * w, z = sg(Math.sin(a), .36) * d, back = z < d * .9 ? 1 : .0; pos.push(x + n1(x, y, z) * .018 * back, y, z + (z < 0 ? n1(x, y, 2) * .03 : n1(x, y, 1) * .003)); } }
  for (let j = 0; j < M; j++) for (let i = 0; i < N; i++) { const a = j * (N + 1) + i, b = a + N + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(pos.flatMap((_, i) => i % 3 ? [] : [(pos[i] + .72) / 1.44, pos[i + 1] / 2.25]), 2)); g.setIndex(idx); g.computeVertexNormals();
  const CUT = `uniform sampler2D carve;uniform float cut,shine;varying vec3 vBind;${NOISE}
    float cu(vec2 u){float x=(u.x*1.44-.72-(${RX}))/${RW},y=(u.y*2.25-(${RY.toFixed(3)}))/${RH};float c=texture2D(carve,u).r*step(.08,vBind.z);if(x>0.&&x<8.&&y>-.06&&y<1.06)c*=smoothstep(.0,.05,cut-(floor(x)+(1.-clamp(y,0.,1.))*.94));return c;}
    float rough(vec3 p){return n3(p*9.)*.45+n3(p*31.)*.28+n3(p*90.)*.17+n3(p*260.)*.10;}`;
  const m = new THREE.MeshStandardMaterial({ color: "#8f9299", roughness: .88 }); m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { carve: { value: map }, cut, shine }); s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vBind;varying vec2 vS;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvBind=position;vS=uv;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec2 vS;" + CUT)
      .replace("#include <map_fragment>", `float cv=cu(vS),rr=rough(vBind);diffuseColor.rgb*=mix(.62,1.22,rr)*mix(vec3(1.),vec3(.80,.86,.74),smoothstep(.55,.75,n3(vBind*3.1)));diffuseColor.rgb*=mix(1.,.50,cv);`)
      .replace("#include <normal_fragment_maps>", `{float hgt=rough(vBind)*.0062-cv*.017;vec3 sx=dFdx(-vViewPosition),sy=dFdy(-vViewPosition),R1=cross(sy,normal),R2=cross(normal,sx);float dt=dot(sx,R1)*faceDirection;vec3 gr=sign(dt)*(dFdx(hgt)*R1+dFdy(hgt)*R2);normal=normalize(abs(dt)*normal-gr);}`)
      .replace("#include <emissivemap_fragment>", `{float x=(vS.x*1.44-.72-(${RX}))/${RW};float w=shine*9.6-1.;totalEmissiveRadiance+=cv*vec3(1.,.52,.12)*(smoothstep(1.4,0.,abs(x-w))*3.2*step(.001,shine)*step(shine,.999)+.16*smoothstep(x,x+1.,w));}`)
      .replace("#include <opaque_fragment>", `float la=.5,lo=dot(outgoingLight,vec3(.3,.59,.11))/.25;outgoingLight*=1.-inkdots(vBind,smoothstep(.42,.02,lo)*.8)*.5;\n#include <opaque_fragment>`); };
  const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; stone.add(o);
  const drawn = (all) => tex(canvas(W, H, (g) => { g.fillStyle = "#e4e7ec"; g.fillRect(0, 0, W, H); const q = canvas(W, H, (k) => { k.drawImage(c, 0, 0); if (!all) { k.fillStyle = "#000"; k.fillRect(0, Y(RY + RH + .012), W, (RH + .024) / 2.25 * H); } const d = k.getImageData(0, 0, W, H); for (let i = 0; i < d.data.length; i += 4) { d.data[i + 3] = d.data[i]; d.data[i] = d.data[i + 1] = d.data[i + 2] = 52; } k.putImageData(d, 0, 0); }); g.drawImage(q, 0, 0); }));
  const blank = drawn(false), full = drawn(true); lines(o, { map: blank }); const inkMat = G[G.length - 1].ink; stonePaper = (all) => { inkMat.uniforms.map.value = all ? full : blank; };
  return map;
}
stone.position.set(.62, -.06, -.12); stone.rotation.y = -.20;
export const onStone = (x, y, out = 0) => V3(x, y, STONE_Z + out).applyEuler(stone.rotation).add(stone.position);
export const runeAt = (c) => { const i = clamp(Math.floor(c), 0, 7), f = clamp((c - i) / .94); return onStone(RX + (i + .5) * RW, RY + RH * (1 - f), -.004); };

// ---- tools: the shaft along y from the hand, the edge towards z
const wood = (a, b, w = 512, h = 1024, n = 160, s = 5) => canvas(w, h, (g) => { const r = rng(s); g.fillStyle = a; g.fillRect(0, 0, w, h); for (let i = 0; i < n; i++) { const x = r() * w, k = r() * 9; g.strokeStyle = r() < .5 ? b : "rgba(255,230,190,.12)"; g.globalAlpha = .2 + r() * .5; g.lineWidth = .6 + r() * 3; g.beginPath(); for (let y = 0; y <= h; y += 32) g.lineTo(x + Math.sin(y / 190 + k) * 8, y); g.stroke(); } });
const mesh = (g, m, o) => { const q = new THREE.Mesh(g, m); q.castShadow = q.receiveShadow = true; lines(q, o); return q; };
export const axe = new THREE.Group(), shield = new THREE.Group(), chisel = new THREE.Group(), post = new THREE.Group();
{ const t = tex(wood("#8a5c34", "#3c2413")), c = new THREE.CatmullRomCurve3([V3(0, -.17, -.012), V3(0, 0, 0), V3(0, .3, .010), V3(0, .60, -.004)]); axe.add(mesh(new THREE.TubeGeometry(c, 40, .013, 14), inked(new THREE.MeshStandardMaterial({ map: t, roughness: .7 })), { map: t }));
  const s = new THREE.Shape(); s.moveTo(-.028, .545); s.lineTo(.03, .548); s.bezierCurveTo(.07, .555, .10, .60, .165, .615); s.bezierCurveTo(.196, .54, .196, .44, .150, .355); s.bezierCurveTo(.115, .40, .085, .47, .03, .49); s.lineTo(-.028, .490); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: .034, bevelEnabled: true, bevelSize: .003, bevelThickness: .003, bevelSegments: 2, curveSegments: 28 }), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), k = Math.max(.04, 1 - P(x, .02, .175) * .97); p.setZ(i, (p.getZ(i) - .017) * k); } g.rotateY(-Math.PI / 2); g.computeVertexNormals();
  const steel = canvas(256, 256, (k) => { const r = rng(9); k.fillStyle = "#b8bdc6"; k.fillRect(0, 0, 256, 256); for (let i = 0; i < 900; i++) { k.fillStyle = `rgba(${r() < .5 ? "40,44,54" : "240,244,250"},${r() * .16})`; k.fillRect(r() * 256, r() * 256, 1 + r() * 18, 1); } });
  axe.add(mesh(g, inked(new THREE.MeshStandardMaterial({ map: tex(steel), roughness: .44, metalness: .85, envMapIntensity: .9 }), .4), { color: "#9ca1ab" })); }
{ const R = .43, art = canvas(1024, 1024, (g) => { const w = wood("#c9a672", "#6b4a28", 1024, 1024, 300, 8); g.drawImage(w, 0, 0); g.globalAlpha = .93; for (const [a, col] of [[0, "#1F4E8C"], [1, "#f1ead9"], [2, "#1F4E8C"], [3, "#f1ead9"]]) { g.fillStyle = col; g.beginPath(); g.moveTo(512, 512); g.arc(512, 512, 512, a * Math.PI / 2, (a + 1) * Math.PI / 2); g.fill(); } g.globalAlpha = .28; g.globalCompositeOperation = "multiply"; g.drawImage(w, 0, 0); g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; g.strokeStyle = "rgba(20,16,14,.8)"; g.lineWidth = 4; for (let i = 1; i < 8; i++) { g.beginPath(); g.moveTo(i * 128, 0); g.lineTo(i * 128, 1024); g.stroke(); } g.strokeStyle = "#e6b422"; g.lineWidth = 16; g.beginPath(); g.arc(512, 512, 392, 0, 7); g.stroke(); const r = rng(3); g.strokeStyle = "rgba(60,40,24,.55)"; for (let i = 0; i < 26; i++) { const a = r() * 6.28, d = r() * 420, x = 512 + Math.cos(a) * d, y = 512 + Math.sin(a) * d; g.lineWidth = 1 + r() * 4; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (r() - .5) * 130, y + (r() - .5) * 130); g.stroke(); } });
  const t = tex(art), g = new THREE.CylinderGeometry(R, R, .014, 96, 1); g.rotateX(Math.PI / 2); const uv = g.attributes.uv, p = g.attributes.position; for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / R / 2 + .5, p.getY(i) / R / 2 + .5);
  shield.add(mesh(g, inked(new THREE.MeshStandardMaterial({ map: t, roughness: .75 })), { map: t }), mesh(new THREE.TorusGeometry(R, .014, 12, 120), inked(new THREE.MeshStandardMaterial({ color: "#7b5535", roughness: .8 })), { color: "#8a6a48" }));
  const boss = mesh(new THREE.SphereGeometry(.095, 40, 20, 0, 6.2832, 0, Math.PI / 2).rotateX(Math.PI / 2), inked(new THREE.MeshStandardMaterial({ color: "#b9bec8", roughness: .32, metalness: .9, envMapIntensity: 1.8 })), { color: "#9ca1ab" }); boss.scale.z = .75; shield.add(boss); for (const o of shield.children) o.position.z = .052;
  const grip = () => inked(new THREE.MeshStandardMaterial({ color: "#6b4526", roughness: .8 })), ends = { color: "#8a6a48" };      // the handle his hand holds
  shield.add(mesh(new THREE.CylinderGeometry(.013, .013, .60, 16), grip(), ends)); for (const y of [-.285, .285]) { const b = mesh(new THREE.BoxGeometry(.036, .05, .062), grip(), ends); b.position.set(0, y, .022); shield.add(b); } }
{ const g = new THREE.CylinderGeometry(.0085, .0085, .17, 12).translate(0, .125, 0); chisel.add(mesh(g, inked(new THREE.MeshStandardMaterial({ color: "#a7adb8", roughness: .35, metalness: .85 })), { color: "#8d939e" }), mesh(new THREE.CylinderGeometry(.0085, .0030, .045, 12).translate(0, .0225, 0), inked(new THREE.MeshStandardMaterial({ color: "#d3d8e0", roughness: .25, metalness: .9 })), { color: "#8d939e" }), mesh(new THREE.CylinderGeometry(.0135, .0105, .02, 14).translate(0, .215, 0), inked(new THREE.MeshStandardMaterial({ color: "#a7adb8", roughness: .4, metalness: .8 })), { color: "#8d939e" })); }
export const POST_Z = 1.22, POST_R = .125; let topPiece;
{ const t = tex(wood("#8d6a45", "#33200f", 1024, 1024, 420, 12)), slope = (z, x) => 1.50 + z * .9 + x * .5 + Math.sin(x * 60 + z * 40) * .012, piece = (lo, hi, up) => { const g = new THREE.CylinderGeometry(POST_R, POST_R * 1.06, 1, 56, 40), p = g.attributes.position; for (let i = 0; i < p.count; i++) { let x = p.getX(i), z = p.getZ(i), a = Math.atan2(z, x), k = 1 + .025 * Math.sin(a * 5) + .012 * Math.sin(a * 13); x *= k; z *= k; const s = slope(z, x), u = p.getY(i) + .5; p.setXYZ(i, x, up ? mix(s, hi, u) : mix(lo, s, u), z); } g.computeVertexNormals(); return g; };
  const m = () => inked(new THREE.MeshStandardMaterial({ map: t, roughness: .88 })); post.add(mesh(piece(0, 0, false), m(), { map: t })); topPiece = mesh(piece(0, 1.93, true), m(), { map: t }); post.add(topPiece);
  for (const y of [.42, 1.02]) { const r = mesh(new THREE.TorusGeometry(POST_R + .012, .017, 10, 60).rotateX(Math.PI / 2), inked(new THREE.MeshStandardMaterial({ color: "#a98d60", roughness: .95 })), { color: "#b3a27f" }); r.position.y = y; const r2 = r.clone(); r2.position.y = y + .033; lines(r2, { color: "#b3a27f" }); post.add(r, r2); }
  post.position.set(0, 0, POST_Z); dawn.add(post); }
export const topAt = (s) => { const c = V3(0, 1.7, 0); topPiece.matrixAutoUpdate = false; if (s <= 0) { topPiece.matrix.identity(); return; } const k = Math.min(s, .71), q = new THREE.Quaternion().setFromAxisAngle(V3(.8, .15, -.5).normalize(), k * 6.2), p = V3(k * 1.35, Math.max(.13, 1.7 + k * 1.25 - 4.9 * k * k), k * .35); topPiece.matrix.compose(p, q, V3(1, 1, 1)).multiply(new THREE.Matrix4().makeTranslation(-c.x, -c.y, -c.z)); };
// A palisade with shields behind him
{ const t = tex(wood("#6d5237", "#22150b", 512, 1024, 200, 21)), g = new THREE.CylinderGeometry(.10, .11, 2.1, 12), tip = new THREE.ConeGeometry(.10, .24, 12), mat = inked(new THREE.MeshStandardMaterial({ map: t, roughness: .95 })), n = 34, a = new THREE.InstancedMesh(g, mat, n), b = new THREE.InstancedMesh(tip, mat, n), M = new THREE.Matrix4();
  for (let i = 0; i < n; i++) { const x = 3.6 + Math.sin(i * .09) * .8, z = -5.2 + i * .215, h = r0() * .22; M.compose(V3(x + r0() * .03, .95 + h, z), new THREE.Quaternion().setFromEuler(new THREE.Euler((r0() - .5) * .05, r0() * 6, (r0() - .5) * .05)), V3(1, 1, 1)); a.setMatrixAt(i, M); M.setPosition(x, 2.12 + h, z); b.setMatrixAt(i, M); } for (const o of [a, b]) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; dawn.add(o); lines(o, { map: t }); } }

// ---- chips and dust thrown by a blow
export const chips = (() => { const n = 90, g = new THREE.TetrahedronGeometry(1), o = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ roughness: .8, color: "#ffffff" }), n); o.castShadow = true; o.frustumCulled = false; scene.add(o);
  const sparks = points(90, .02, "#ffffff", true), dust = Array.from({ length: 10 }, () => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puff, transparent: true, depthWrite: false, fog: false })); scene.add(s); return s; }); scene.add(sparks); const M = new THREE.Matrix4(), q = new THREE.Quaternion(), C = new THREE.Color();
  return (hits, t, { color, size, force, spark, tone, big = 1 }) => { const live = hits.filter((h) => t >= h.t && t - h.t < 1.5).slice(-3), per = n / 3, sp = sparks.geometry.attributes, z0 = V3(0, 0, 0); let di = 0; for (let i = 0; i < n; i++) { M.compose(z0, q.identity(), z0); o.setMatrixAt(i, M); sp.color.setXYZ(i, 0, 0, 0); } for (const d of dust) d.visible = false;
    live.forEach((h, k) => { const r = rng(1 + Math.round(h.t * 1000)), s = t - h.t; for (let i = 0; i < per; i++) { const v = h.n.clone().multiplyScalar(.5 + r() * 2).add(V3((r() - .5) * 2.4, r() * 1.9, (r() - .5) * 2.4)).multiplyScalar(force * (.35 + r())), p = h.p.clone().addScaledVector(v, s * (1 - s * .18)); p.y = Math.max(.008, p.y - 4.9 * s * s); const e = size * (.25 + r() * r()) * (1 - P(s, 1.1, 1.5)); q.setFromEuler(new THREE.Euler(r() * 6 + s * 17 * r(), r() * 6 + s * 13, r() * 6)); M.compose(p, q, V3(e, e * .45, e * (1 + r() * big))); o.setMatrixAt(k * per + i, M); o.setColorAt(k * per + i, C.set(color).multiplyScalar(.7 + r() * .6));
        if (spark) { const u = P(s, 0, .22 + r() * .3), w = h.p.clone().addScaledVector(v, s * 1.5); sp.position.setXYZ(k * per + i, w.x, w.y - 3 * s * s, w.z); const b = (1 - u) * (r() < .45 ? 7 : 0); sp.color.setXYZ(k * per + i, b, b * .5, b * .12); } }
      for (let i = 0; i < 3; i++) { const d = dust[di++]; d.visible = s < 1.3; const u = P(s, 0, 1.3); d.position.copy(h.p).addScaledVector(h.n, .03 + eOut(u) * .22 * force).add(V3((r() - .5) * .2 * u, u * .10 + i * .03, 0)); d.scale.setScalar((.04 + eOut(u) * .42) * (.6 + r() * .6)); d.material.color.set(tone); d.material.opacity = .13 * (1 - u) * P(s, 0, .03); } });
    o.instanceMatrix.needsUpdate = true; if (o.instanceColor) o.instanceColor.needsUpdate = true; sp.position.needsUpdate = sp.color.needsUpdate = true; }; })();

export function world(t, day, cam, funt = false) {
  const wide = t >= 51; if (funt) { fires[0].p.set(...(t < 30 ? [1.32, 0, 2.05] : [1.55, 0, 2.55])); fires[1].p.set(...(t < 30 ? [-1.75, 0, -.55] : [-2.6, 0, .7])); } else { fires[0].p.set(wide ? 2.95 : 1.72, 0, wide ? 1.75 : .70); fires[1].p.set(wide ? -1.30 : -1.75, 0, wide ? -.25 : -.95); } for (const f of fires) f.g.position.copy(f.p);
  fires[0].g.visible = !(funt && t >= 30); night.visible = day < .5; dawn.visible = day >= .5; sky.material.uniforms.day.value = day; sky.material.uniforms.t.value = t; sky.position.copy(cam.position); wind.value = t;
  scene.fog.color.set(day ? "#b98577" : "#0a1730"); scene.fog.density = day ? .021 : .042; hemi.color.set(day ? "#93a7d6" : "#4d6da3"); hemi.groundColor.set(day ? "#5a4231" : "#15151b"); hemi.intensity = day ? 1.0 : .55;
  fires.forEach((f, i) => { const k = .82 + .12 * Math.sin(t * 11.3 + i * 2) * Math.sin(t * 7.1) + .10 * Math.sin(t * 23 + i); f.l.intensity = (i ? 5 : wide ? 17 : 11) * k; f.l.position.set(f.p.x + Math.sin(t * 9) * .012, 1.98 + Math.sin(t * 13) * .015, f.p.z + Math.cos(t * 8) * .012); f.flame.material.uniforms.t.value = t; f.flame.rotation.y = Math.atan2(cam.position.x - f.p.x, cam.position.z - f.p.z); });
  mist.forEach((m) => { const u = m.userData; m.position.set(u.x + Math.sin(t * .05 + u.k) * 1.4, gh(u.x, u.z) + u.y, u.z + Math.cos(t * .04 + u.k)); const d = m.position.distanceTo(cam.position); m.scale.set(u.s, u.s * .30, 1); m.material.color.set(day ? "#ffba80" : "#5c80bd"); m.material.opacity = (day ? .085 : .085) * P(d, 2.5, 7); });
  const e = embers.geometry.attributes; for (let i = 0; i < 170; i++) { const s = seeds[i], f = fires[i % 5 ? 0 : 1].p, u = (t * (.16 + s[0] * .2) + s[1]) % 1; e.position.setXYZ(i, f.x + (s[2] - .5) * .12 + Math.sin(t * 1.4 + s[3] * 20) * .28 * u + u * .5, 1.75 + u * 2.7, f.z + (s[3] - .5) * .12 + Math.cos(t * 1.1 + s[2] * 20) * .25 * u); const b = Math.pow(1 - u, 1.6) * 5 * (.4 + s[2]); e.color.setXYZ(i, b, b * .36, b * .06); } e.position.needsUpdate = e.color.needsUpdate = true;
  const o = motes.geometry.attributes; for (let i = 0; i < 420; i++) { const s = seeds[i], w = (a, k) => ((a + t * k) % 1 + 1) % 1; o.position.setXYZ(i, (w(s[0], .008) - .5) * 9, w(s[1], .006 - s[3] * .01) * 3.4, (w(s[2], .012) - .5) * 9); const b = .35 + .5 * Math.sin(t * 1.5 + s[3] * 40); o.color.setXYZ(i, b * 1.5, b * .95, b * .5); } o.position.needsUpdate = o.color.needsUpdate = true;
}
