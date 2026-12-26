// The baptismal font of Stånga: from a block of sandstone to its form, and from its form to the figures. font.py makes the points.
import * as THREE from "three";
import { lines, NOISE } from "./figure.js";
import { scene, clamp, P, sm } from "./world.js";
export const FONT = new THREE.Vector3(0, 0, 1), TURN = -(3.5 / 7) * Math.PI * 2;      // the two kings look at us
const spec = await (await fetch("../out/hegwaldr/funt.json")).json(), raw = new Float32Array(await (await fetch("../out/hegwaldr/funt.bin")).arrayBuffer());
const R = spec.rows, C = spec.cols, N = R * C, block = raw.subarray(0, 3 * N), form = raw.subarray(3 * N, 6 * N), done = raw.subarray(6 * N, 9 * N), lump = raw.subarray(9 * N, 10 * N), tone = raw.subarray(10 * N, 11 * N);
const pos = new Float32Array(3 * N), nor = new Float32Array(3 * N), col = new Float32Array(3 * N), g = new THREE.BufferGeometry(), idx = new Uint32Array((R - 1) * (C - 1) * 6);
{ let k = 0; for (let j = 0; j < R - 1; j++) for (let i = 0; i < C - 1; i++) { const a = j * C + i, b = a + C; idx.set([a, b, a + 1, a + 1, b, b + 1], k); k += 6; } }
for (const [n, a] of [["position", pos], ["normal", nor], ["color", col]]) g.setAttribute(n, new THREE.BufferAttribute(a, 3)); g.setIndex(new THREE.BufferAttribute(idx, 1));
// When each point is reached: the form from the rim downwards, the figures outwards from where he works
const f1 = new Float32Array(N), f2 = new Float32Array(N), low = new Float32Array(N), WORK = -.25 - TURN;
for (let i = 0; i < N; i++) { const y = form[3 * i + 1], a = Math.atan2(form[3 * i], form[3 * i + 2]); let d = Math.abs(a - WORK) % (2 * Math.PI); if (d > Math.PI) d = 2 * Math.PI - d;
  f1[i] = clamp((1.17 - y) / 1.17 * .86 + .045 * lump[i], 0, 1); f2[i] = clamp(Math.hypot(d * .4, (y - .98) * .55) / 1.26 + .012 * lump[i], 0, 1); low[i] = clamp(Math.hypot(form[3 * i] - done[3 * i], y - done[3 * i + 1], form[3 * i + 2] - done[3 * i + 2]) / .030); }
const mat = new THREE.MeshStandardMaterial({ color: "#ffffff", vertexColors: true, roughness: .9 }); mat.onBeforeCompile = (s) => {
  s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vBind;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvBind=position;");
  s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\nvarying vec3 vBind;${NOISE}\nfloat rough(vec3 p){return n3(p*11.)*.35+n3(p*40.)*.27+n3(p*130.)*.22+n3(p*330.)*.16;}`)
    .replace("#include <map_fragment>", "float rr=rough(vBind);diffuseColor.rgb*=mix(.74,1.20,rr)*mix(vec3(1.),vec3(1.05,.94,.90),smoothstep(.45,.7,n3(vBind*4.3+7.)));")
    .replace("#include <normal_fragment_maps>", `{float hgt=rough(vBind)*.0030;vec3 sx=dFdx(-vViewPosition),sy=dFdy(-vViewPosition),R1=cross(sy,normal),R2=cross(normal,sx);float dt=dot(sx,R1)*faceDirection;vec3 gr=sign(dt)*(dFdx(hgt)*R1+dFdy(hgt)*R2);normal=normalize(abs(dt)*normal-gr);}`)
    .replace("#include <opaque_fragment>", `float lo=dot(outgoingLight,vec3(.3,.59,.11))/.25;outgoingLight*=1.-inkdots(vBind,smoothstep(.42,.02,lo)*.8)*.45;\n#include <opaque_fragment>`); };
export const font = new THREE.Mesh(g, mat); font.castShadow = font.receiveShadow = true; font.frustumCulled = false; font.position.copy(FONT); font.rotation.y = TURN; font.visible = false; scene.add(font); lines(font, { color: "#cbb9b0" });
const PAINT = { 2: [.80, .47, .14], 5: [.62, .24, .15] };                              // what is left of the colours: ochre and red
let was = "";
export function carve(shape, figures) {                 // both 0 to 1
  const key = shape.toFixed(4) + figures.toFixed(4); if (key === was) return; was = key; const s1 = shape * 1.22, s2 = figures * 1.10;
  for (let i = 0; i < N; i++) { const a = sm(clamp((s1 - f1[i]) / .2)), b = a < 1 ? 0 : sm(clamp((s2 - f2[i]) / .085)), j = 3 * i, w = a * (1 - a) * .05 * Math.sin(lump[i] * 9);
    for (let k = 0; k < 3; k++) { const f = block[j + k] + (form[j + k] - block[j + k]) * a; pos[j + k] = f + (done[j + k] - f) * b; } pos[j] *= 1 + w; pos[j + 2] *= 1 + w;
    const l = b * low[i], p = PAINT[Math.round(tone[i])], m = p ? b * clamp(.34 + .30 * lump[i], 0, .55) * (1 - low[i] * .6) : 0, c = [.56 - .24 * l, .475 - .215 * l, .435 - .18 * l]; for (let k = 0; k < 3; k++) col[j + k] = p ? c[k] + (p[k] * .8 - c[k]) * m : c[k]; }
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) { const i = r * C + c, e = 3 * (r * C + (c + 1 === C ? 1 : c + 1)), w = 3 * (r * C + (c ? c - 1 : C - 2)), n = 3 * (r ? i - C : i), s = 3 * (r + 1 < R ? i + C : i), ax = pos[e] - pos[w], ay = pos[e + 1] - pos[w + 1], az = pos[e + 2] - pos[w + 2], bx = pos[s] - pos[n], by = pos[s + 1] - pos[n + 1], bz = pos[s + 2] - pos[n + 2]; let x = by * az - bz * ay, y = bz * ax - bx * az, z = bx * ay - by * ax; const l = Math.hypot(x, y, z) || 1; nor[3 * i] = x / l; nor[3 * i + 1] = y / l; nor[3 * i + 2] = z / l; }
  for (const n of ["position", "normal", "color"]) g.attributes[n].needsUpdate = true;
}
