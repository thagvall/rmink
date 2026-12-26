"""Put the page, three.js and the model in one file that opens without a server: output/bild3d/hegwaldr/hegwaldr.html"""
import base64, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
OUT = ROOT / "output/bild3d/hegwaldr"; T = ROOT / "promo/out/assets/three/node_modules/three"
data = lambda s: "data:text/javascript;base64," + base64.b64encode(s.encode()).decode()
js = {"three-core": T / "build/three.core.js", "three": T / "build/three.module.js"}
js |= {f"three/addons/{n}": T / "examples/jsm" / n for n in ("loaders/GLTFLoader.js", "controls/OrbitControls.js", "utils/BufferGeometryUtils.js", "utils/SkeletonUtils.js")}
fix = lambda s: re.sub(r"from '\.\./utils/", "from 'three/addons/utils/", s.replace("'./three.core.js'", "'three-core'"))
karta = json.dumps({"imports": {k: data(fix(p.read_text())) for k, p in js.items()}})
page = (HERE / "sida.html").read_text().replace("/*KARTA*/", karta)
for f in ("hjalm", "kilt"):
    page = page.replace(f"/*{f}*/", base64.b64encode((OUT / f"hegwaldr-{f}.glb").read_bytes()).decode())
(OUT / "hegwaldr.html").write_text(page); print(OUT / "hegwaldr.html", len(page) // 1000, "kB")
