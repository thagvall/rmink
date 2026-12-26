// A figure of rig.py that can be posed: bones moved by the body, hands and feet put where they should be.
import * as THREE from "three";
const V = (a) => new THREE.Vector3(a[0], a[1], a[2]), Q = () => new THREE.Quaternion();
export const euler = (r) => Q().setFromEuler(new THREE.Euler(r[0], r[1], r[2] || 0, "YXZ"));
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const orth = (v, n) => v.clone().addScaledVector(n, -v.dot(n)).normalize();
const frame = (d, n) => { const a = d.clone().normalize(), b = orth(n, a), c = a.clone().cross(b); return Q().setFromRotationMatrix(new THREE.Matrix4().makeBasis(a, b, c)); };
const twist = (q, ax) => { const p = q.x * ax.x + q.y * ax.y + q.z * ax.z, t = new THREE.Quaternion(ax.x * p, ax.y * p, ax.z * p, q.w); return t.lengthSq() < 1e-9 ? Q() : t.normalize(); };

// ---- the drawn look: colour as on paper, and dots of ink where the light is gone
export const NOISE = `
float h3(vec3 p){uvec3 q=uvec3(ivec3(p)+4096)*uvec3(1597334673u,3812015801u,2798796415u);uint n=(q.x^q.y^q.z)*1597334673u;n^=n>>15;return float(n*2246822519u)/4294967295.;}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float inkdots(vec3 p,float dark){float px=length(fwidth(p))+1e-6,s=clamp(1./(px*1.25),120.,3000.),o=pow(2.,floor(log2(s)));float g=h3(floor(p*o))*.45+n3(p*o*.7+7.)*.55;return smoothstep(.0,.05,dark*.92-g+.02);}`;
export function inked(m, amount = .55) {                 // a lit material that keeps the pen's dots in its shadows
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vBind;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvBind=position;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vBind;" + NOISE)
      .replace("#include <opaque_fragment>", `float la=dot(diffuseColor.rgb,vec3(.3,.59,.11))+.02,lo=dot(outgoingLight,vec3(.3,.59,.11))/la;outgoingLight*=1.-inkdots(vBind,smoothstep(.50,.02,lo)*.8)*${amount.toFixed(2)};\n#include <opaque_fragment>`);
  };
  return m;
}
export const G = [];          // everything that gets ink lines: { mesh, lit, ink }
let ids = 0;
export function lines(mesh, { id = ++ids, map = null, color = "#ffffff", hair = 0 } = {}) {
  const ink = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, side: THREE.DoubleSide, uniforms: { map: { value: map }, has: { value: map ? 1 : 0 }, col: { value: new THREE.Color(color) }, id: { value: (id % 29 + 1) / 31 }, hair: { value: hair } },
    vertexShader: `#include <common>\n#include <skinning_pars_vertex>\nout vec3 vN,vP,vV;out vec2 vU;void main(){vP=position;vU=uv;vec3 transformed=position,objectNormal=normal;
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <skinning_vertex>
      vec4 m=modelViewMatrix*vec4(transformed,1.);
      #ifdef USE_INSTANCING
      m=modelViewMatrix*instanceMatrix*vec4(transformed,1.);
      #endif
      vN=normalize(normalMatrix*objectNormal);vV=m.xyz;gl_Position=projectionMatrix*m;}`,
    fragmentShader: `precision highp float;layout(location=0) out vec4 oN;layout(location=1) out vec4 oC;in vec3 vN,vP,vV;in vec2 vU;uniform sampler2D map;uniform vec3 col;uniform float has,id,hair;${NOISE}
      void main(){vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;vec3 c=has>.5?texture(map,vU).rgb:col;float lum=dot(c,vec3(.3,.59,.11)),d=dot(n,normalize(vec3(-.45,.55,.70))),rim=1.-abs(dot(n,normalize(-vV)));
      float dark=clamp(smoothstep(.86,-.35,d)*.95+smoothstep(.40,1.,rim)*.45+(n3(vP*22.)*.5+n3(vP*61.+3.)*.5-.5)*.55-.06,0.,.92),k=inkdots(vP,dark);
      if(hair>.5)k=smoothstep(.62,.68,dark*.5+n3(vec3(vU.x*900.,vU.y*9.,3.))*.42);
      oC=vec4(mix(c,lum>.15?c*.03:c,k*(lum>.75?1.:.75)),1.);oN=vec4(n*.5+.5,id+hair*2.);}` });
  G.push({ mesh, lit: mesh.material, ink });
  return mesh;
}

const LOOK = {           // the drawing is white; in the light each cloth and metal has its own tone
  hud: ["#e9b994", .62], tander: ["#fff4e0", .4], ogon: ["#ffffff", .25], bryn: ["#ffffff", .9], skagg: ["#d8b182", .85], tatuering: ["#ffffff", .7],
  vast: ["#e3d3b4", .85], tunika: ["#e9dcc0", .9], arm: ["#e9dcc0", .9], kjol: ["#dccbaa", .92], byxben: ["#c9b796", .9], sko: ["#a87a4e", .75], skaft: ["#c29a6a", .75], armband: ["#8d6a4a", .55, .1],
  hjalm: ["#ffffff", .34, .8], nitar: ["#776c5a", .35, .9], horn: ["#f0dcb4", .5], slagga: ["#b9bcc4", .42, .75], balte: ["#b98f60", .8],
};
export async function figure(name) {
  const at = `../out/hegwaldr/`, spec = await (await fetch(`${at}${name}.json`)).json(), bin = await (await fetch(`${at}${name}.bin`)).arrayBuffer();
  const root = new THREE.Group(), tool = new THREE.Group(), J = {}, bones = spec.bones.map((b) => { const o = new THREE.Bone(); o.matrixAutoUpdate = false; o.matrixWorldAutoUpdate = false; o.name = b; J[b] = V(spec.joints[b]); return o; });
  const inv = spec.bones.map((b) => new THREE.Matrix4().makeTranslation(-J[b].x, -J[b].y, -J[b].z)), skeleton = new THREE.Skeleton(bones, inv);
  const base = ids; ids += 40; const mark = new THREE.Vector3(), face = new THREE.Vector3(); let marks = 0;
  for (const [i, p] of spec.parts.entries()) {
    const g = new THREE.BufferGeometry(), f = (k, C, n) => g.setAttribute(k, new THREE.BufferAttribute(new C(bin, p[n][0], p[n][1]), n === "v" ? 3 : n === "uv" ? 2 : 4));
    f("position", Float32Array, "v"); f("uv", Float32Array, "uv"); if (!p.tool) { f("skinIndex", Uint16Array, "si"); f("skinWeight", Float32Array, "sw"); }
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(bin, p.f[0], p.f[1]), 1)); g.computeVertexNormals();
    const key = p.name in LOOK ? p.name : p.name.split("-")[0], [tint, rough, metal = 0] = LOOK[key];
    let map = null; if (p.tex) { map = await new THREE.TextureLoader().loadAsync(at + p.tex); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 16; }
    const color = p.tex ? new THREE.Color(tint) : new THREE.Color(...p.color).convertSRGBToLinear().multiply(new THREE.Color(tint));
    const m = inked(new THREE.MeshStandardMaterial({ map, color, roughness: rough, metalness: metal, side: THREE.DoubleSide, envMapIntensity: metal ? 1.6 : .8 }), p.name === "ogon" ? 0 : .5);
    if (p.name === "tatuering") Object.assign(m, { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 });
    const o = p.tool ? new THREE.Mesh(g, m) : new THREE.SkinnedMesh(g, m);
    if (!p.tool) { o.bindMode = "detached"; o.bind(skeleton, new THREE.Matrix4()); o.frustumCulled = false; root.add(o); } else tool.add(o);
    o.castShadow = p.name !== "tatuering"; o.receiveShadow = true;
    const group = { "byxben-v": 27, "byxben-h": 28 }[p.name] ?? i;
    lines(o, { id: base + (p.name === "tatuering" ? 0 : group), map, color: new THREE.Color(...p.color).convertSRGBToLinear(), hair: p.name === "skagg" ? 1 : 0 });
    if (p.name === "tatuering") { const a = g.attributes.position, ix = g.index; for (let k = 0; k < ix.count; k += 30) { mark.add(new THREE.Vector3().fromBufferAttribute(a, ix.getX(k))); face.add(new THREE.Vector3().fromBufferAttribute(g.attributes.normal, ix.getX(k))); marks++; } }
  }
  mark.divideScalar(marks || 1);
  const grips = Object.fromEntries(Object.entries(spec.grips).map(([s, g]) => { const a = V(g.a), f = orth(V(g.f), a); return [s, { o: V(g.o), q: Q().setFromRotationMatrix(new THREE.Matrix4().makeBasis(a.clone().cross(f), a, f)) }]; }));
  const w = {};                                    // each bone's place and turn in the figure's own space
  const set = (b, p, q) => { w[b] = { p, q }; };
  const child = (b, of, q) => set(b, w[of].p.clone().add(J[b].clone().sub(J[of]).applyQuaternion(w[of].q)), q);
  function limb(S, W, l1, l2, pole) {
    const d = W.clone().sub(S), l = clamp(d.length(), .12, (l1 + l2) * .997), u = d.normalize(), x = (l1 * l1 - l2 * l2 + l * l) / (2 * l), p = orth(pole, u);
    return { e: S.clone().addScaledVector(u, x).addScaledVector(p, Math.sqrt(Math.max(0, l1 * l1 - x * x))), w: S.clone().addScaledVector(u, l), n: u.clone().cross(p).normalize() };
  }
  const self = { root, tool, name, hands: {}, w, turn: {}, arm: {},
    toolAt(o, s, slide = 0) { const h = self.hands[s]; o.matrixAutoUpdate = false; o.matrix.copy(root.matrixWorld).multiply(new THREE.Matrix4().compose(h.p.clone().add(new THREE.Vector3(0, slide, 0).applyQuaternion(h.q)), h.q, o.userData.size || new THREE.Vector3(1, 1, 1))); o.matrixWorldNeedsUpdate = true; },
    markAt() { const b = w.uarbR; return mark.clone().sub(J.uarbR).applyQuaternion(b.q).add(b.p).applyMatrix4(root.matrixWorld); },
    markDir() { return face.clone().normalize().applyQuaternion(w.uarbR.q).transformDirection(root.matrixWorld); },
    pose(o) {
      const hq = euler(o.hipsRot); set("hips", J.hips.clone().add(V(o.hips)), hq);
      child("spine", "hips", hq.clone().multiply(euler(o.spine))); child("chest", "spine", w.spine.q.clone().multiply(euler(o.chest)));
      child("neck", "chest", w.chest.q.clone()); child("head", "neck", w.chest.q.clone());
      const eye = w.head.p.clone().add(new THREE.Vector3(0, .09, .02)), to = V(o.look).sub(eye).normalize();
      const lq = euler([-Math.asin(clamp(to.y, -1, 1)), Math.atan2(to.x, to.z), o.tilt || 0]); let hd = w.chest.q.clone().slerp(lq, .92);
      const nq = w.chest.q.clone().slerp(hd, .45); w.neck.q.copy(nq); child("head", "neck", hd);
      for (const [s, m] of [["L", 1], ["R", -1]]) {
        const h = o["hand" + s], T = V(h.p), rel = T.clone().sub(w.chest.p.clone().add(new THREE.Vector3(.2 * m, .22, 0).applyQuaternion(w.chest.q))).applyQuaternion(w.chest.q.clone().invert());
        child("clav" + s, "chest", w.chest.q.clone().multiply(euler([0, -m * clamp(rel.z / .6, -.4, 1) * .22, m * clamp((rel.y + .05) / .5, -.15, 1) * .42])));
        const S = w["clav" + s].p.clone().add(J["uarm" + s].clone().sub(J["clav" + s]).applyQuaternion(w["clav" + s].q)), l1 = J["farm" + s].distanceTo(J["uarm" + s]), l2 = J["hand" + s].distanceTo(J["farm" + s]);
        const pole = V(h.pole || [m * .8, -.75, -.45]), a = V(h.a).normalize(), g = grips[s]; let f = h.f ? orth(V(h.f), a) : orth(T.clone().sub(S), a), qh, k;
        const e = h.wrist && f.clone(); let slip = 0, flex = 0;
        for (let i = 0; i < (e ? 9 : 4); i++) {
          // The hand goes on from the forearm; the wrist bends towards the edge as far as it can, and the shaft turns in the hand for the rest
          if (e) { const n = k ? orth(k.w.clone().sub(k.e), a) : f, x = Math.atan2(n.clone().cross(e).dot(a), n.dot(e)); flex = .52 * Math.tanh(x / .52); slip = x - flex; f = n.clone().applyAxisAngle(a, flex); }
          qh = Q().setFromRotationMatrix(new THREE.Matrix4().makeBasis(a.clone().cross(f), a, f)).multiply(g.q.clone().invert()); k = limb(S, T.clone().add(J["hand" + s].clone().sub(g.o).applyQuaternion(qh)), l1, l2, pole); if (!h.f) f = orth(k.w.clone().sub(k.e), a); }
        const d1 = J["farm" + s].clone().sub(J["uarm" + s]), d2 = J["hand" + s].clone().sub(J["farm" + s]), n0 = d1.clone().cross(d2).normalize(), cq = w["clav" + s].q;
        const qu = frame(k.e.clone().sub(S), k.n.clone().negate()).multiply(frame(d1, n0).invert()), qf = frame(k.w.clone().sub(k.e), k.n.clone().negate()).multiply(frame(d2, n0).invert());
        const sw = Q().setFromUnitVectors(d1.clone().applyQuaternion(cq).normalize(), k.e.clone().sub(S).normalize()).multiply(cq);
        set("uarm" + s, S, sw.slerp(qu, .5)); set("uarb" + s, S.clone().add(J["uarb" + s].clone().sub(J["uarm" + s]).applyQuaternion(qu)), qu); set("farm" + s, k.e, qf);
        const dn = d2.clone().normalize(), tw = twist(qf.clone().invert().multiply(qh), dn); let turn = 2 * Math.atan2(tw.x * dn.x + tw.y * dn.y + tw.z * dn.z, tw.w); turn -= 2 * Math.PI * Math.round(turn / (2 * Math.PI)); self.turn[s] = turn;
        if (h.turn !== undefined) turn += 2 * Math.PI * Math.round((h.turn - turn) / (2 * Math.PI)); child("farb" + s, "farm" + s, qf.clone().multiply(Q().setFromAxisAngle(dn, turn * .6))); set("hand" + s, k.w, qh);
        const o_ = k.w.clone().add(g.o.clone().sub(J["hand" + s]).applyQuaternion(qh)); self.hands[s] = { p: o_, q: qh.clone().multiply(g.q) }; if (e) self.hands[s].q.premultiply(Q().setFromAxisAngle(a, slip));
        { const fo = k.w.clone().sub(k.e).normalize(), up = orth(S.clone().sub(k.e), fo), th = orth(a, fo); self.arm[s] = { S, e: k.e, w: k.w, side: Math.asin(clamp(fo.dot(a), -1, 1)), flex, slip, roll: Math.atan2(up.clone().cross(th).dot(fo), up.dot(th)), miss: o_.distanceTo(T) }; }
        const t = o["foot" + s], fq = euler([t[4] || 0, t[3], 0]), H = w.hips.p.clone().add(J["thigh" + s].clone().sub(J.hips).applyQuaternion(hq)), kp = new THREE.Vector3(Math.sin(t[3]) + m * .12, 0, Math.cos(t[3])).normalize();
        const b1 = J["shin" + s].clone().sub(J["thigh" + s]), b2 = J["foot" + s].clone().sub(J["shin" + s]), r = limb(H, new THREE.Vector3(t[0], t[1] + J["foot" + s].y, t[2]), b1.length(), b2.length(), kp), x0 = new THREE.Vector3(1, 0, 0), nk = r.n.clone().negate();
        if (nk.dot(new THREE.Vector3(Math.cos(t[3]), 0, -Math.sin(t[3]))) < 0) nk.negate();
        set("thigh" + s, H, frame(r.e.clone().sub(H), nk).multiply(frame(b1, x0).invert())); set("shin" + s, r.e, frame(r.w.clone().sub(r.e), nk).multiply(frame(b2, x0).invert())); set("foot" + s, r.w, fq);
      }
      root.updateMatrixWorld(true);
      spec.bones.forEach((b, i) => { bones[i].matrixWorld.compose(w[b].p, w[b].q, new THREE.Vector3(1, 1, 1)); }); skeleton.update();
    },
    local(p) { return p.clone().applyMatrix4(root.matrixWorld.clone().invert()); },
    dir(d) { return d.clone().transformDirection(root.matrixWorld.clone().invert()); },
  };
  return self;
}
