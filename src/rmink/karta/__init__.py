"""rmink karta: a map to draw on and ask questions of with the pen.

A map document knows which ground each of its pages shows. A line drawn on it is
then a distance, a way drawn along the streets a length, and a cross a place.
``rmink karta svara`` reads the new ink, works out the answers from the streets in
the map file, and leaves them on the tablet as a map of their own. The geometry is
read here; only handwriting needs Claude, and the answers do without it.
"""
