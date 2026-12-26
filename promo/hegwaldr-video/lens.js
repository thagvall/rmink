// The lens: light, ink lines and paper in one picture; several moments a frame give the blur of movement
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { TexturePass } from "three/addons/postprocessing/TexturePass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { G, NOISE } from "./figure.js";
import { scene } from "./world.js";
export const W = 1920, H = 1080;
export const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById("c"), antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.toneMapping = THREE.NoToneMapping;
export const camera = new THREE.PerspectiveCamera(30, W / H, .08, 400);
const T = (o = {}) => new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, ...o }), depth = () => new THREE.DepthTexture(W, H, THREE.FloatType);
const lit = T({ samples: 4, depthTexture: depth() }), ink = T({ samples: 4, count: 2, depthTexture: depth() }), sumA = T({ type: THREE.FloatType }), sumB = T({ type: THREE.FloatType });
const flat = new THREE.Scene(), one = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), VERT = `out vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}`;
const near = { value: .08 }, far = { value: 400 }, share = { value: 1 };
const LINES = `precision highp float;in vec2 u;out vec4 o;uniform sampler2D A,N,C,D,Z;uniform float near,far,share,t,wide,draw;uniform vec2 at;${NOISE}
  float z(sampler2D s,vec2 p){float d=texture(s,p).x;return near*far/(far-d*(far-near));}
  float edge(vec2 p,float w){vec2 px=1./vec2(${W}.,${H}.);vec4 n0=texture(N,p);float z0=z(Z,p),e=0.,cl=smoothstep(3.4,1.2,z0);w*=.62+.75*n3(vec3(p*vec2(${W}.,${H}.)*.035,1.));
    for(int i=0;i<8;i++){float a=float(i)*.7854;vec2 s=p+vec2(cos(a),sin(a))*px*w;vec4 n=texture(N,s);float zz=z(Z,s);bool h0=n0.a>1.5,h1=n.a>1.5;
      float f=smoothstep(.012,.03,abs(zz-z0)/(1.+z0*.12)),tu=smoothstep(.55,1.,distance(n.xyz,n0.xyz)),id=smoothstep(.006,.02,abs(n.a-n0.a));if(h0&&h1){f*=.35+.5*cl;tu=0.;id=0.;}e=max(e,max(max(f,tu*.9),id));}return e;}`;
const quad = (frag, uniforms, o = {}) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, ...o })); m.frustumCulled = false; return m; };
const common = { A: { value: lit.texture }, N: { value: ink.textures[0] }, C: { value: ink.textures[1] }, D: { value: lit.depthTexture }, Z: { value: ink.depthTexture }, near, far, share, t: { value: 0 }, wide: { value: 1.6 }, draw: { value: 1 }, at: { value: new THREE.Vector2(.5, .5) } };
const inScene = quad(LINES + `void main(){vec3 c=min(texture(A,u).rgb,vec3(60.));float gz=z(Z,u),mz=z(D,u);vec2 px=1./vec2(${W}.,${H}.);float k=0.;for(int i=0;i<4;i++){float a=float(i)*1.5708;vec2 s=u+vec2(cos(a),sin(a))*px*2.;k=max(k,step(z(Z,s),z(D,s)+.05));}
  float e=edge(u,wide)*max(k,step(gz,mz+.05));float d=min(gz,mz);c=mix(c,vec3(.0035,.004,.006),e*.86*exp(-d*.055));o=vec4(c*share,share);}`, common);
const onPaper = quad(LINES + `void main(){vec3 p=vec3(.9131,.9301,.9560),c=texture(C,u).a>.02?mix(p,texture(C,u).rgb/max(texture(C,u).a,.02)*p,texture(C,u).a):p;c=mix(c,vec3(.006,.006,.008),edge(u,wide*1.15));
  float m=n3(vec3(u*vec2(16.,9.)*1.1,3.))*.55+n3(vec3(u*vec2(16.,9.)*5.,8.))*.25+u.x*.2;c=mix(p,c,smoothstep(m-.08,m+.05,draw*1.15));o=vec4(c*share,share);}`, common);
// A drawing made by hand, on the same paper; it comes from above and down
const sheet = new THREE.TextureLoader().load("../out/hegwaldr/skiss-dopfunt.png"); sheet.colorSpace = THREE.NoColorSpace; sheet.anisotropy = 8;
const byHand = quad(`precision highp float;in vec2 u;out vec4 o;uniform sampler2D S;uniform float share,draw,zoom;${NOISE}
  void main(){vec3 p=vec3(.9131,.9301,.9560);vec2 q=vec2(485.,525.)+vec2((u.x-.5)*${W}.,(.5-u.y)*${H}.)*zoom;float k=0.;if(q.x>2.&&q.x<990.&&q.y>2.&&q.y<1340.)k=1.-texture(S,vec2(q.x/998.,1.-q.y/1462.)).r;
  float m=q.y/1100.*.78+n3(vec3(q*.011,2.))*.16+n3(vec3(q*.05,6.))*.06;k*=smoothstep(m-.02,m+.03,draw*1.1);o=vec4(mix(p,vec3(.006,.006,.008),clamp(k,0.,1.))*share,share);}`, { S: { value: sheet }, share, draw: { value: 1 }, zoom: { value: 1.05 } });
const pass = (q, to, clear) => { flat.clear(); flat.add(q); renderer.setRenderTarget(to); renderer.autoClear = false; if (clear) { renderer.setClearColor(0, 0); renderer.clear(); } renderer.render(flat, one); renderer.autoClear = true; };

const composer = new EffectComposer(renderer, T());
const V = `varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}`;
const dof = new ShaderPass({ uniforms: { tDiffuse: { value: null }, tDepth: { value: null }, near, far, focus: { value: 3 }, ap: { value: 1 } }, vertexShader: V, fragmentShader: `uniform sampler2D tDiffuse,tDepth;uniform float near,far,focus,ap;varying vec2 u;
  float z(vec2 p){float d=texture2D(tDepth,p).x;return near*far/(far-d*(far-near));}float coc(float d){return clamp(ap*26.*abs(d-focus)/d,0.,22.);}
  void main(){float d0=z(u),c0=coc(d0);vec3 s=texture2D(tDiffuse,u).rgb;float w=1.;for(int i=1;i<96;i++){float r=sqrt(float(i)/96.)*22.,a=float(i)*2.39996;vec2 p=u+vec2(cos(a),sin(a))*r/vec2(${W}.,${H}.);float d=z(p),c=coc(d);if(d>d0)c=min(c,c0*1.5);float k=smoothstep(r-1.5,r+1.5,c);s+=min(texture2D(tDiffuse,p).rgb,vec3(14.))*k;w+=k;}gl_FragColor=vec4(s/w,1.);}` });
dof.uniforms.tDepth.value = lit.depthTexture; dof.uniforms.near = near; dof.uniforms.far = far;
const rays = new ShaderPass({ uniforms: { tDiffuse: { value: null }, sun: { value: new THREE.Vector2(.5, .5) }, k: { value: 0 } }, vertexShader: V, fragmentShader: `uniform sampler2D tDiffuse;uniform vec2 sun;uniform float k;varying vec2 u;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
  void main(){vec3 c=texture2D(tDiffuse,u).rgb;if(k>.001){vec2 d=(sun-u)/56.;vec2 p=u+d*h(gl_FragCoord.xy);vec3 s=vec3(0.);float w=1.;for(int i=0;i<52;i++){p+=d;vec3 q=texture2D(tDiffuse,clamp(p,0.,1.)).rgb;s+=max(q-vec3(1.1),0.)*w;w*=.965;}c+=min(s/52.,vec3(2.2))*k;}gl_FragColor=vec4(c,1.);}` });
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), .42, .62, 1.15);
const last = new ShaderPass({ uniforms: { tDiffuse: { value: null }, B: { value: sumB.texture }, paper: { value: 0 }, t: { value: 0 }, at: { value: new THREE.Vector2(.5, .5) }, flash: { value: 0 }, ex: { value: 1.1 }, day: { value: 0 } }, vertexShader: V, fragmentShader: `uniform sampler2D tDiffuse,B;uniform float paper,t,flash,ex,day;uniform vec2 at;varying vec2 u;${NOISE}
  float hs(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+t*43.1)*43758.5453);}
  vec3 aces(vec3 x){x*=.82;return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
  vec3 srgb(vec3 c){return mix(c*12.92,1.055*pow(max(c,vec3(1e-5)),vec3(1./2.4))-.055,step(.0031308,c));}
  void main(){vec2 c=u-.5;float r2=dot(c,c);vec2 o=c*r2*.006;vec3 x=vec3(texture2D(tDiffuse,u+o).r,texture2D(tDiffuse,u).g,texture2D(tDiffuse,u-o).b);x*=ex*(1.-r2*1.05);x+=flash*vec3(1.6,.95,.42);x=aces(x);
   float l=dot(x,vec3(.3,.59,.11));x=mix(vec3(l),x,1.10);x+=mix(vec3(-.004,.002,.012),vec3(.010,.002,-.004),smoothstep(.05,.6,l))*(1.-day*.6);x=srgb(max(x,0.));x+=(hs(gl_FragCoord.xy)-.5)*.026*(1.-l*.6);
   if(paper>0.){vec3 p=srgb(max(texture2D(B,u).rgb,0.));vec2 q=u*vec2(16.,9.);float m=length((u-at)*vec2(1.78,1.))*.62+(n3(vec3(q*.9,1.))-.5)*.36+(n3(vec3(q*4.,5.))-.5)*.11;float e=(1.-paper)*1.95-.25;float k=smoothstep(e-.012,e+.012,m);if(paper>=1.)k=1.;float rim=exp(-pow((m-e)/.028,2.))*step(paper,.999);
     p=mix(p,p*vec3(.32,.22,.16),smoothstep(e+.10,e,m)*step(paper,.999));x=mix(x,p,k)+rim*vec3(1.,.50,.12);}
   gl_FragColor=vec4(x,1.);}` });
last.uniforms.B.value = sumB.texture;
composer.addPass(new TexturePass(sumA.texture)); composer.addPass(dof); composer.addPass(rays); composer.addPass(bloom); composer.addPass(last); composer.renderToScreen = true;

export function shoot(t, stage, moments = 8, shutter = 1 / 60) {
  let look; const hid = [];
  for (let i = 0; i < moments; i++) {
    look = stage(t + i / moments * shutter); near.value = camera.near; far.value = camera.far; share.value = 1 / moments; common.t.value = t; common.draw.value = look.draw ?? 1;
    const jx = ((i * .7549) % 1) - .5, jy = ((i * .5698) % 1) - .5; camera.setViewOffset(W, H, jx, jy, W, H); camera.updateMatrixWorld();
    if (look.paper < 1) { renderer.setRenderTarget(lit); renderer.render(scene, camera); }
    const auto = renderer.shadowMap.autoUpdate; renderer.shadowMap.autoUpdate = false; const seen = new Set(G.map((g) => g.mesh));
    for (const g of G) g.mesh.material = g.ink; hid.length = 0; scene.traverse((o) => { if ((o.isMesh || o.isPoints || o.isSprite) && !seen.has(o) && o.visible) { hid.push(o); o.visible = false; } });
    const fog = scene.fog; scene.fog = null; renderer.setRenderTarget(ink); renderer.setClearColor(0, 0); renderer.clear(); renderer.render(scene, camera); scene.fog = fog; renderer.shadowMap.autoUpdate = auto;
    for (const o of hid) o.visible = true; for (const g of G) g.mesh.material = g.lit;
    if (look.paper < 1) pass(inScene, sumA, !i); if (look.paper > 0) { if (look.sheet) { byHand.material.uniforms.draw.value = look.draw; byHand.material.uniforms.zoom.value = look.sheet; } pass(look.sheet ? byHand : onPaper, sumB, !i); }
  }
  renderer.setRenderTarget(null); camera.clearViewOffset();
  dof.uniforms.focus.value = look.focus; dof.uniforms.ap.value = look.ap; const L = last.uniforms; L.paper.value = look.paper; L.t.value = t % 7; L.at.value.copy(look.at); L.flash.value = look.flash || 0; L.ex.value = look.ex || 1.1; L.day.value = look.day;
  rays.uniforms.k.value = look.rays || 0; if (look.sun) rays.uniforms.sun.value.copy(look.sun); bloom.strength = look.day ? .34 : .46; composer.render();
}
