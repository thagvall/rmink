"""An ink document as a PDF on A4, line by line, so that it stays sharp: pdf.py IN.rmdoc OUT.pdf TITLE"""
import sys
from pathlib import Path

import numpy as np
import pymupdf
from rmscene.scene_items import Pen, PenColor

from rmink.devices import get_device
from rmink.ingest.rm import read_rmdoc

E = get_device("rm2")
A4 = (595.28, 841.89)
RGB = {PenColor.BLUE: (.169, .306, .839), PenColor.GRAY: (.59, .59, .60), PenColor.YELLOW: (.97, .80, .27)}
BLACK = (.08, .08, .10)
k = min(A4[0] / E.width, A4[1] / E.height)
off = np.array([(A4[0] - E.width * k) / 2, (A4[1] - E.height * k) / 2])

doc = pymupdf.open()
for page in read_rmdoc(Path(sys.argv[1]), E).pages:
    p = doc.new_page(width=A4[0], height=A4[1])
    sh = p.new_shape()
    for s in page.strokes:
        q = s.points * k + off
        w = s.widths if s.widths is not None else np.full(len(q), s.width)
        color = RGB.get(s.color, BLACK)
        pencil = s.pen in (Pen.PENCIL_1, Pen.PENCIL_2)
        press = s.pressures if s.pressures is not None else np.full(len(q), 80.)     # the pencil is lighter at low pressure
        if len(q) == 1:
            q, w, press = np.vstack([q, q + [.05, 0]]), np.repeat(w, 2), np.repeat(press, 2)
        # one line as long as the width is about the same
        a = 0
        for i in range(1, len(q)):
            if i == len(q) - 1 or abs(w[i] - w[a]) > .12 * max(w[a], .5) or (pencil and abs(press[i] - press[a]) > 10):
                sh.draw_polyline([tuple(map(float, z)) for z in q[a:i + 1]])
                if pencil: color = (1 - (40 + .75 * float(np.mean(press[a:i + 1]))) / 255,) * 3
                sh.finish(color=color, width=max(float(np.mean(w[a:i + 1])) * k, .2), lineCap=1, lineJoin=1, closePath=False)
                a = i
    sh.commit()
doc.set_metadata({"title": sys.argv[3]})
doc.save(sys.argv[2], deflate=True, garbage=4)
print(sys.argv[2], len(doc), "pages", Path(sys.argv[2]).stat().st_size // 1000, "kB")
