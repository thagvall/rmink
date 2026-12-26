#!/bin/sh
# Everything from the body to the page: sh promo/bild3d/hegwaldr/allt.sh
set -e
cd "$(dirname "$0")/../../.."
B=output/verktyg/bpyenv/bin/python; H=promo/bild3d/hegwaldr
.venv/bin/python $H/logga.py
one() {
    BLENDER_USER_RESOURCES=$PWD/output/verktyg/mpfb $B $H/kropp.py $1 > output/bild3d/hegwaldr/$1.log 2>&1 && .venv/bin/python $H/bygg.py $1 && $B $H/glb.py $1 2>&1 | tail -1
}
one hjalm & a=$!
one kilt & b=$!
wait $a && wait $b
.venv/bin/python $H/sida.py
