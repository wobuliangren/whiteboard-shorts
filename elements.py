#!/usr/bin/env python3
"""Parametric hand-drawn element library V4 (original code, GPL-3.0).

Every element is f(x, y, s, flip, expr) -> (strokes, fills, dots) in a unit
box centred on (x, y) with half-size s. strokes = polylines drawn
progressively; fills = polygons alpha-faded in; dots = (cx, cy, r) solid
discs (eyes, knobs, apples) drawn in the element colour once the outline
is mostly drawn. expr: "open" (default, awake + smile), "sleep" (closed
eyes), "smile" (happy arc eyes). All coordinates computed with math;
no traced or third-party data.

V4 colour: fills are (polygon, role) pairs and dots may carry a role as a
4th item; roles (skin/shirt/roof/leaf/fur_cat/...) resolve through each
theme's palette in whiteboard.py, so one storyboard recolours per style.
Animated elements (person_walk/person_wave/person_row/person_sleep with
phase) take a phase in seconds; the renderer passes storyboard time.
"""
import math


def _arc(cx, cy, rx, ry, a0, a1, n=60):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def _t(pts, x, y, s, flip):
    return [(x + flip * px * s, y + py * s) for px, py in pts]


def _pack(strokes, fills, dots, x, y, s, flip):
    out_fills = []
    for f in fills:
        if isinstance(f, tuple):            # (polygon, colour-role)
            out_fills.append((_t(f[0], x, y, s, flip), f[1]))
        else:
            out_fills.append((_t(f, x, y, s, flip), "fill"))
    out_dots = []
    for dt in dots:
        role = dt[3] if len(dt) > 3 else None
        out_dots.append((x + flip * dt[0] * s, y + dt[1] * s, dt[2] * s, role))
    return ([_t(p, x, y, s, flip) for p in strokes], out_fills, out_dots)


def _face(cx, cy, r, expr):
    """Eyes + smile inside a head circle centred (cx, cy) radius r.
    Returns (strokes, dots)."""
    ex, ey = r * 0.38, cy - r * 0.08
    if expr == "sleep":      # closed curved eyelids
        st = [_arc(cx - ex, ey, r * 0.2, r * 0.14, 0.15 * math.pi, 0.85 * math.pi, 20),
              _arc(cx + ex, ey, r * 0.2, r * 0.14, 0.15 * math.pi, 0.85 * math.pi, 20)]
        dots = []
    elif expr == "smile":    # happy inverted-U eyes
        st = [_arc(cx - ex, ey + r * 0.1, r * 0.2, r * 0.18, math.pi, 2 * math.pi, 20),
              _arc(cx + ex, ey + r * 0.1, r * 0.2, r * 0.18, math.pi, 2 * math.pi, 20)]
        dots = []
    else:                    # open dot eyes with tiny brow arcs
        st = [_arc(cx - ex, ey - r * 0.3, r * 0.22, r * 0.12, 1.15 * math.pi, 1.85 * math.pi, 16),
              _arc(cx + ex, ey - r * 0.3, r * 0.22, r * 0.12, 1.15 * math.pi, 1.85 * math.pi, 16)]
        dots = [(cx - ex, ey, r * 0.11), (cx + ex, ey, r * 0.11)]
    st.append(_arc(cx, cy + r * 0.18, r * 0.34, r * 0.26, 0.2 * math.pi, 0.8 * math.pi, 24))
    return st, dots


def person_stand(x, y, s, flip=1, expr="open"):
    face_st, dots = _face(0, -0.72, 0.2, expr)
    hair = [_arc(0, -0.76, 0.21, 0.19, math.pi * 1.05, math.pi * 1.95, 30),
            [(-0.2, -0.78), (-0.12, -0.62)], [(0.2, -0.78), (0.12, -0.62)]]
    st = [_arc(0, -0.72, 0.2, 0.2, 0, 2 * math.pi)] + hair + face_st + [
          [(0, -0.52), (0, 0.25)],
          [(-0.09, -0.44), (0.09, -0.44)],                      # collar
          [(0, -0.35), (-0.4, 0.02), (-0.46, 0.1)],             # arm L + hand
          [(0, -0.35), (0.4, -0.14), (0.47, -0.2)],             # arm R waving up
          [(0, 0.25), (-0.32, 0.92)], [(0, 0.25), (0.32, 0.92)],
          [(-0.32, 0.92), (-0.44, 0.95)], [(0.32, 0.92), (0.44, 0.95)]]  # shoes
    dots += [(0, -0.28, 0.035), (0, -0.1, 0.035), (0, 0.08, 0.035)]     # buttons
    fills = [(_arc(0, -0.72, 0.2, 0.2, 0, 2 * math.pi, 40), "skin"),
             (_arc(0, -0.74, 0.21, 0.17, math.pi, 2 * math.pi, 30), "hair"),
             ([(-0.17, -0.5), (0.17, -0.5), (0.2, 0.28), (-0.2, 0.28)], "shirt"),
             ([(-0.2, 0.28), (0.2, 0.28), (0.34, 0.94), (0.1, 0.94), (0, 0.45),
               (-0.1, 0.94), (-0.34, 0.94)], "pants")]
    return _pack(st, fills, dots, x, y, s, flip)


def person_sit(x, y, s, flip=1, expr="open"):
    face_st, dots = _face(0.05, -0.72, 0.2, expr)
    hair = [_arc(0.05, -0.76, 0.21, 0.19, math.pi * 1.05, math.pi * 1.95, 30)]
    st = [_arc(0.05, -0.72, 0.2, 0.2, 0, 2 * math.pi)] + hair + face_st + [
          [(0.05, -0.52), (0, 0.15)],
          [(0.02, -0.3), (0.44, 0.02), (0.52, 0.06)],           # arm to book
          [(0.3, -0.18), (0.62, -0.26), (0.62, 0.14), (0.3, 0.2), (0.3, -0.18)],  # book
          [(0.46, -0.22), (0.46, 0.17)],
          [(0, 0.15), (0.55, 0.18), (0.55, 0.88)],
          [(0.55, 0.88), (0.68, 0.9)],                          # shoe
          [(-0.55, -0.35), (-0.55, 0.9)], [(-0.55, 0.18), (0.55, 0.18)],
          [(-0.55, -0.35), (-0.2, -0.35)],                       # chair back top
          [(-0.55, 0.9), (0.7, 0.9)]]
    fills = [(_arc(0.05, -0.72, 0.2, 0.2, 0, 2 * math.pi, 40), "skin"),
             (_arc(0.05, -0.74, 0.21, 0.17, math.pi, 2 * math.pi, 30), "hair"),
             ([(-0.13, -0.5), (0.22, -0.5), (0.18, 0.18), (-0.16, 0.18)], "shirt"),
             ([(-0.16, 0.15), (0.57, 0.18), (0.57, 0.9), (0.38, 0.9),
               (0.36, 0.36), (-0.16, 0.34)], "pants"),
             ([(0.3, -0.18), (0.62, -0.26), (0.62, 0.14), (0.3, 0.2)], "book"),
             ([(-0.58, -0.38), (-0.2, -0.38), (-0.2, 0.92), (-0.58, 0.92)], "wood")]
    return _pack(st, fills, dots, x, y, s, flip)


def person_sleep(x, y, s, flip=1, expr="sleep", phase=0.0):
    bed = [[(-0.95, 0.55), (0.95, 0.55), (0.95, 0.8), (-0.95, 0.8), (-0.95, 0.55)],
           [(-0.95, 0.55), (-0.95, -0.1)], [(-0.95, -0.1), (-0.78, -0.1)],
           [(-0.8, 0.8), (-0.8, 0.98)], [(0.8, 0.8), (0.8, 0.98)],
           [(-0.88, 0.42), (-0.4, 0.42), (-0.4, 0.58), (-0.88, 0.58), (-0.88, 0.42)]]  # pillow
    br = 0.035 * (0.5 + 0.5 * math.sin(phase * 1.5)) if phase else 0.0  # slow breathing rise
    face_st, dots = _face(-0.62, 0.28, 0.19, "sleep")
    body = [_arc(-0.62, 0.28, 0.19, 0.19, 0, 2 * math.pi),
            _arc(-0.62, 0.22, 0.2, 0.17, math.pi, 2 * math.pi, 30),   # nightcap band
            [(-0.42, 0.38 - br), (0.3, 0.3 - br), (0.85, 0.5)],       # blanket top (breathing)
            [(-0.1, 0.36 - br), (0.1, 0.52)], [(0.45, 0.36 - br * 0.6), (0.6, 0.52)]]  # folds
    zzz = [[(0.15, -0.55), (0.42, -0.55), (0.15, -0.28), (0.42, -0.28)],
           [(0.5, -0.95), (0.85, -0.95), (0.5, -0.6), (0.85, -0.6)]]
    fills = [([(-0.95, 0.55), (0.95, 0.55), (0.95, 0.8), (-0.95, 0.8)], "wood"),
             ([(-0.88, 0.42), (-0.4, 0.42), (-0.4, 0.58), (-0.88, 0.58)], "pillow"),
             (_arc(-0.62, 0.28, 0.19, 0.19, 0, 2 * math.pi, 36), "skin"),
             ([(-0.42, 0.4 - br), (0.3, 0.32 - br), (0.85, 0.52), (0.9, 0.58),
               (-0.4, 0.58)], "blanket")]
    return _pack(bed + body + face_st + zzz, fills, dots, x, y, s, flip)


def house(x, y, s, flip=1, expr="open"):
    st = [[(-0.7, 0.95), (-0.7, -0.1), (0.7, -0.1), (0.7, 0.95), (-0.7, 0.95)],
          [(-0.92, -0.06), (0, -0.88), (0.92, -0.06)],                       # roof
          [(-0.62, -0.3), (0.62, -0.3)], [(-0.4, -0.52), (0.4, -0.52)],     # shingle lines
          [(-0.16, 0.95), (-0.16, 0.32), (0.2, 0.32), (0.2, 0.95)],         # door
          _arc(0.02, 0.32, 0.18, 0.14, math.pi, 2 * math.pi, 24),            # door arch
          [(-0.58, 0.12), (-0.34, 0.12), (-0.34, 0.42), (-0.58, 0.42), (-0.58, 0.12)],
          [(-0.46, 0.12), (-0.46, 0.42)], [(-0.58, 0.27), (-0.34, 0.27)],   # window cross L
          [(0.36, 0.12), (0.6, 0.12), (0.6, 0.42), (0.36, 0.42), (0.36, 0.12)],
          [(0.48, 0.12), (0.48, 0.42)], [(0.36, 0.27), (0.6, 0.27)],        # window cross R
          [(0.38, -0.55), (0.38, -0.88), (0.58, -0.88), (0.58, -0.4)],      # chimney
          [(0.48, -1.0), (0.4, -1.12), (0.52, -1.24), (0.44, -1.36)],       # smoke curl
          [(-0.3, 0.95), (-0.42, 1.12)], [(0.34, 0.95), (0.46, 1.12)]]      # path edges
    dots = [(0.12, 0.66, 0.04),                                            # door knob
            (-0.05, 1.06, 0.05), (0.08, 1.16, 0.06)]                       # path stones
    fills = [([(-0.7, -0.1), (0.7, -0.1), (0.7, 0.95), (-0.7, 0.95)], "wall"),
             ([(-0.92, -0.06), (0, -0.88), (0.92, -0.06)], "roof"),
             ([(-0.16, 0.95), (-0.16, 0.32), (0.2, 0.32), (0.2, 0.95)], "wood"),
             ([(-0.58, 0.12), (-0.34, 0.12), (-0.34, 0.42), (-0.58, 0.42)], "window"),
             ([(0.36, 0.12), (0.6, 0.12), (0.6, 0.42), (0.36, 0.42)], "window"),
             ([(0.38, -0.55), (0.38, -0.88), (0.58, -0.88), (0.58, -0.4)], "wall")]
    return _pack(st, fills, dots, x, y, s, flip)


def boat(x, y, s, flip=1, expr="open"):
    st = [[(-0.95, 0.35), (0.95, 0.35), (0.62, 0.85), (-0.62, 0.85), (-0.95, 0.35)],
          [(-0.82, 0.58), (0.82, 0.58)],                                    # hull stripe
          [(0, 0.35), (0, -0.92)],
          [(0, -0.92), (0.34, -0.8), (0, -0.68)],                           # flag
          [(0.02, -0.88), (0.02, 0.2), (0.68, 0.2), (0.02, -0.88)],
          [(0.02, -0.5), (0.38, 0.2)],                                      # sail seam
          [(-0.04, -0.7), (-0.04, 0.2), (-0.55, 0.2), (-0.04, -0.7)],
          [(-0.95, 1.02), (-0.55, 0.9), (-0.15, 1.02), (0.25, 0.9), (0.65, 1.02), (0.95, 0.92)],
          [(-0.7, 1.18), (-0.35, 1.08), (0.05, 1.18), (0.45, 1.08), (0.8, 1.16)]]
    dots = [(-0.45, 0.72, 0.055), (0, 0.72, 0.055), (0.45, 0.72, 0.055)]   # portholes
    fills = [([(-0.95, 0.35), (0.95, 0.35), (0.62, 0.85), (-0.62, 0.85)], "hull"),
             ([(0.02, -0.88), (0.02, 0.2), (0.68, 0.2)], "sail"),
             ([(-0.04, -0.7), (-0.04, 0.2), (-0.55, 0.2)], "sail2"),
             ([(0, -0.92), (0.34, -0.8), (0, -0.68)], "accent_fill")]
    return _pack(st, fills, dots, x, y, s, flip)


def tree(x, y, s, flip=1, expr="open"):
    st = [[(-0.09, 0.95), (-0.05, 0.25)], [(0.09, 0.95), (0.05, 0.25)],
          [(0, 0.45), (-0.4, 0.05)], [(0, 0.35), (0.42, -0.05)],
          [(-0.03, 0.8), (0.03, 0.8)], [(-0.03, 0.6), (0.03, 0.6)],       # bark rings
          [(-0.55, 0.98), (-0.48, 0.84)], [(-0.35, 0.98), (-0.3, 0.86)],   # grass
          [(0.4, 0.98), (0.46, 0.84)], [(0.6, 0.98), (0.54, 0.86)]]
    for cx, cy, r in [(0, -0.45, 0.52), (-0.42, -0.12, 0.36), (0.42, -0.12, 0.36)]:
        st.append(_arc(cx, cy, r, r, 0, 2 * math.pi, 48))
    dots = [(-0.2, -0.55, 0.06), (0.22, -0.35, 0.06), (0, -0.15, 0.06),
            (-0.48, -0.05, 0.055), (0.5, -0.02, 0.055)]                    # apples
    fills = [([(-0.1, 0.95), (-0.05, 0.2), (0.05, 0.2), (0.1, 0.95)], "trunk"),
             (_arc(-0.42, -0.12, 0.36, 0.36, 0, 2 * math.pi, 36), "leaf2"),
             (_arc(0.42, -0.12, 0.36, 0.36, 0, 2 * math.pi, 36), "leaf2"),
             (_arc(0, -0.45, 0.52, 0.52, 0, 2 * math.pi, 40), "leaf")]
    dots = [(cx, cy, r, "accent_fill") for cx, cy, r in dots]
    return _pack(st, fills, dots, x, y, s, flip)


def sun(x, y, s, flip=1, expr="smile"):
    face_st, dots = _face(0, 0, 0.45, expr)
    st = [_arc(0, 0, 0.45, 0.45, 0, 2 * math.pi)] + face_st
    for i in range(8):
        a = i * math.pi / 4
        st.append([(0.62 * math.cos(a), 0.62 * math.sin(a)),
                   (0.92 * math.cos(a), 0.92 * math.sin(a))])
    return _pack(st, [(_arc(0, 0, 0.45, 0.45, 0, 2 * math.pi, 40), "sun_fill")], dots, x, y, s, flip)


def moon(x, y, s, flip=1, expr="sleep"):
    outer = _arc(0, 0, 0.8, 0.8, -1.25, 1.25, 60)
    inner = _arc(0.42, 0, 0.68, 0.68, 1.9, -1.9, 60)
    st = [outer + inner]
    for cx, cy, r in [(0.62, -0.38, 0.07), (0.66, 0.34, 0.06)]:   # craters in the crescent
        st.append(_arc(cx, cy, r, r, 0, 2 * math.pi, 24))
    face_st, dots = [], []
    return _pack(st + face_st, [(outer + inner, "moon_fill")], dots, x, y, s, flip)


def star(x, y, s, flip=1, expr="open"):
    pts = []
    for i in range(11):
        a = -math.pi / 2 + i * math.pi / 5
        r = 0.9 if i % 2 == 0 else 0.38
        pts.append((r * math.cos(a), r * math.sin(a)))
    face_st, dots = _face(0, 0.02, 0.3, expr)
    return _pack([pts] + face_st, [(pts, "star_fill")], dots, x, y, s, flip)


def mountain(x, y, s, flip=1, expr="open"):
    st = [[(-1.0, 0.85), (-0.35, -0.55), (0.05, 0.1), (0.45, -0.85), (1.0, 0.85)],
          [(-0.5, -0.22), (-0.35, -0.55), (-0.18, -0.2)],
          [(0.3, -0.5), (0.45, -0.85), (0.62, -0.48)],
          [(-0.72, 0.6), (-0.64, 0.38), (-0.56, 0.6)],       # pine silhouettes
          [(0.68, 0.62), (0.76, 0.4), (0.84, 0.62)],
          [(-0.2, 0.72), (-0.13, 0.52), (-0.06, 0.72)]]
    fills = [([(-1.0, 0.85), (-0.35, -0.55), (0.05, 0.1), (0.45, -0.85), (1.0, 0.85)], "mountain"),
             ([(-0.5, -0.22), (-0.35, -0.55), (-0.18, -0.2)], "snow"),
             ([(0.3, -0.5), (0.45, -0.85), (0.62, -0.48)], "snow")]
    return _pack(st, fills, [], x, y, s, flip)


def river(x, y, s, flip=1, expr="open"):
    st = []
    for off in (-0.35, 0.0, 0.35):
        st.append([(off + 0.28 * math.sin((yy + 1) * 2.2), yy)
                   for yy in [i / 10 - 1 for i in range(21)]])
    st.append(_arc(0.05, 0.3, 0.16, 0.09, 0, 2 * math.pi, 30))      # ripple
    st.append(_arc(-0.3, -0.45, 0.12, 0.07, 0, 2 * math.pi, 30))
    band = ([(-0.62 + 0.28 * math.sin((yy + 1) * 2.2), yy) for yy in [i / 10 - 1 for i in range(21)]] +
            [(0.62 + 0.28 * math.sin((yy + 1) * 2.2), yy) for yy in [1 - i / 10 for i in range(21)]])
    return _pack(st, [(band, "sea")], [], x, y, s, flip)


def cat(x, y, s, flip=1, expr="open"):
    st = [_arc(0, 0.35, 0.62, 0.45, 0, 2 * math.pi),                       # body
          _arc(0.62, -0.25, 0.34, 0.34, 0, 2 * math.pi),                   # head
          [(0.38, -0.5), (0.34, -0.88), (0.62, -0.58)],                    # ear L
          [(0.44, -0.56), (0.42, -0.76), (0.56, -0.6)],                    # inner ear L
          [(0.72, -0.56), (0.94, -0.84), (0.94, -0.45)],                   # ear R
          [(0.78, -0.58), (0.88, -0.74), (0.88, -0.52)],                   # inner ear R
          _arc(-0.78, 0.1, 0.3, 0.52, 2.5, 5.7, 44),                       # tail up
          [(-0.98, -0.18), (-0.82, -0.1)], [(-1.0, 0.02), (-0.84, 0.08)],  # tail stripes
          [(-0.35, 0.72), (-0.35, 0.95)], [(0.35, 0.72), (0.35, 0.95)],    # legs
          [(-0.44, 0.95), (-0.26, 0.95)], [(0.26, 0.95), (0.44, 0.95)],    # paws
          [(-0.15, 0.05), (-0.05, 0.3)], [(0.12, 0.02), (0.2, 0.28)],      # back stripes
          [(0.9, -0.18), (1.14, -0.26)], [(0.9, -0.08), (1.14, -0.04)],    # whiskers
          [(0.34, -0.18), (0.12, -0.26)], [(0.34, -0.08), (0.12, -0.04)]]
    face_st, dots = _face(0.62, -0.27, 0.3, expr)
    dots.append((0.62, -0.14, 0.045))                                       # nose
    fills = [(_arc(0, 0.35, 0.62, 0.45, 0, 2 * math.pi, 40), "fur_cat"),
             (_arc(0.62, -0.25, 0.34, 0.34, 0, 2 * math.pi, 36), "fur_cat"),
             ([(0.38, -0.5), (0.34, -0.88), (0.62, -0.58)], "fur_cat"),
             ([(0.72, -0.56), (0.94, -0.84), (0.94, -0.45)], "fur_cat")]
    return _pack(st + face_st, fills, dots, x, y, s, flip)


def dog(x, y, s, flip=1, expr="open"):
    st = [_arc(-0.1, 0.3, 0.68, 0.42, 0, 2 * math.pi),
          _arc(0.68, -0.28, 0.34, 0.32, 0, 2 * math.pi),
          _arc(0.4, -0.28, 0.13, 0.3, 1.2, 4.6, 30),                        # floppy ear, clear of face
          _arc(0.94, -0.04, 0.13, 0.11, 0, 2 * math.pi, 30),                # muzzle
          [(-0.72, 0.05), (-1.02, -0.42)],                                  # tail up
          [(-0.55, 0.65), (-0.55, 0.95)], [(0.35, 0.65), (0.35, 0.95)],
          [(-0.64, 0.95), (-0.46, 0.95)], [(0.26, 0.95), (0.44, 0.95)],    # paws
          _arc(-0.3, 0.18, 0.2, 0.15, 0, 2 * math.pi, 30)]                  # spot
    face_st, dots = _face(0.68, -0.34, 0.26, expr)
    dots.append((1.05, -0.08, 0.05))                                       # nose
    fills = [(_arc(-0.1, 0.3, 0.68, 0.42, 0, 2 * math.pi, 40), "fur_dog"),
             (_arc(0.68, -0.28, 0.34, 0.32, 0, 2 * math.pi, 36), "fur_dog"),
             (_arc(-0.3, 0.18, 0.2, 0.15, 0, 2 * math.pi, 28), "fur_dog2")]
    return _pack(st + face_st, fills, dots, x, y, s, flip)


def bird(x, y, s, flip=1, expr="open"):
    st = [_arc(0, 0.15, 0.62, 0.42, 0, 2 * math.pi),
          _arc(0.58, -0.3, 0.27, 0.27, 0, 2 * math.pi),
          [(0.82, -0.34), (1.1, -0.22), (0.82, -0.12)],                     # beak
          [(0.45, -0.55), (0.38, -0.78)], [(0.58, -0.57), (0.6, -0.82)],    # crest
          _arc(-0.05, 0.08, 0.38, 0.24, 0.2, 3.4, 40),                      # wing
          _arc(-0.08, 0.14, 0.26, 0.16, 0.2, 3.4, 36),                      # wing feather
          [(-0.58, 0.0), (-1.0, -0.3)], [(-0.6, 0.14), (-1.02, 0.02)],
          [(-0.58, 0.28), (-0.98, 0.36)],                                   # tail feathers
          [(-0.1, 0.55), (-0.1, 0.9)], [(0.18, 0.55), (0.18, 0.9)],
          [(-0.2, 0.92), (0.0, 0.92)], [(0.08, 0.92), (0.28, 0.92)]]        # feet
    face_st, dots = _face(0.56, -0.32, 0.24, expr)
    fills = [(_arc(0, 0.15, 0.62, 0.42, 0, 2 * math.pi, 40), "bird"),
             (_arc(0.58, -0.3, 0.27, 0.27, 0, 2 * math.pi, 32), "bird"),
             ([(0.82, -0.34), (1.1, -0.22), (0.82, -0.12)], "beak"),
             (_arc(-0.05, 0.08, 0.38, 0.24, 0.2, 3.4, 32), "bird2")]
    return _pack(st + face_st, fills, dots, x, y, s, flip)


def fish(x, y, s, flip=1, expr="open"):
    body = [(0.95 * math.cos(a), 0.42 * math.sin(a) * (1 - 0.25 * math.cos(a)))
            for a in [i * 2 * math.pi / 60 for i in range(61)]]
    st = [body, [(-0.85, 0), (-1.08, -0.48), (-0.92, 0), (-1.08, 0.48), (-0.85, 0)],
          _arc(0.38, 0, 0.22, 0.34, 1.9, 4.4, 36),                          # gill curve
          _arc(-0.05, 0.18, 0.3, 0.18, 0.4, 3.2, 30),                       # side fin
          [(0.0, -0.38), (0.22, -0.62), (0.42, -0.34)],                     # top fin
          _arc(0.78, 0.1, 0.12, 0.08, 0.2, 2.6, 20)]                        # mouth smile
    for cx, cy in [(-0.35, -0.12), (-0.15, 0.08), (-0.5, 0.14)]:            # scales
        st.append(_arc(cx, cy, 0.11, 0.09, 1.4, 4.6, 20))
    dots = [(0.58, -0.1, 0.06)] if expr != "sleep" else []
    if expr == "sleep":
        st.append(_arc(0.58, -0.08, 0.09, 0.06, 0.15 * math.pi, 0.85 * math.pi, 16))
    # bubbles
    for cx, cy, r in [(0.95, -0.55, 0.09), (1.08, -0.82, 0.13)]:
        st.append(_arc(cx, cy, r, r, 0, 2 * math.pi, 24))
    fills = [(body, "fish_fill"),
             ([(-0.85, 0), (-1.08, -0.48), (-0.92, 0), (-1.08, 0.48)], "fish2"),
             ([(0.0, -0.38), (0.22, -0.62), (0.42, -0.34)], "fish2")]
    return _pack(st, fills, dots, x, y, s, flip)


def book(x, y, s, flip=1, expr="open"):
    st = [[(0, -0.65), (-0.85, -0.85), (-0.85, 0.7), (0, 0.9), (0.85, 0.7),
           (0.85, -0.85), (0, -0.65)],
          [(0, -0.65), (0, 0.9)],
          [(-0.65, -0.48), (-0.2, -0.36)], [(-0.65, -0.2), (-0.2, -0.08)],
          [(-0.65, 0.08), (-0.2, 0.2)], [(-0.65, 0.36), (-0.32, 0.46)],
          [(0.2, -0.36), (0.65, -0.48)], [(0.2, -0.08), (0.65, -0.2)],
          [(0.2, 0.2), (0.65, 0.08)],
          [(0.62, 0.55), (0.62, 0.95), (0.74, 0.84), (0.86, 0.95), (0.86, 0.5)]]  # bookmark
    fills = [([(0, -0.65), (-0.85, -0.85), (-0.85, 0.7), (0, 0.9),
                (0.85, 0.7), (0.85, -0.85), (0, -0.65)], "page"),
             ([(0.62, 0.55), (0.62, 0.95), (0.74, 0.84), (0.86, 0.95), (0.86, 0.5)], "accent_fill")]
    return _pack(st, fills, [], x, y, s, flip)


def clock(x, y, s, flip=1, expr="open"):
    st = [_arc(0, 0, 0.88, 0.88, 0, 2 * math.pi),
          _arc(0, 0, 0.78, 0.78, 0, 2 * math.pi, 64),
          [(0, 0), (0, -0.55)], [(0, 0), (0.42, 0.28)],
          [(-0.45, -0.78), (-0.62, -1.0)], [(0.45, -0.78), (0.62, -1.0)],   # bells
          _arc(-0.68, -1.02, 0.14, 0.1, 0, 2 * math.pi, 24),
          _arc(0.68, -1.02, 0.14, 0.1, 0, 2 * math.pi, 24),
          [(-0.55, 0.72), (-0.68, 0.95)], [(0.55, 0.72), (0.68, 0.95)]]     # feet
    for i in range(12):
        a = i * math.pi / 6
        st.append([(0.66 * math.cos(a), 0.66 * math.sin(a)),
                   (0.75 * math.cos(a), 0.75 * math.sin(a))])
    fills = [(_arc(0, 0, 0.88, 0.88, 0, 2 * math.pi, 48), "clock_face"),
             (_arc(-0.68, -1.02, 0.14, 0.1, 0, 2 * math.pi, 20), "star_fill"),
             (_arc(0.68, -1.02, 0.14, 0.1, 0, 2 * math.pi, 20), "star_fill")]
    return _pack(st, fills, [(0, 0, 0.06)], x, y, s, flip)


def arrow(x, y, s, flip=1, expr="open"):
    st = [[(-0.9, 0), (0.85, 0)],
          [(0.85, 0), (0.45, -0.32)], [(0.85, 0), (0.45, 0.32)]]
    return _pack(st, [], [], x, y, s, flip)


def arrow_curve(x, y, s, flip=1, expr="open"):
    pts = _arc(0, 0.25, 0.8, 0.7, math.pi, 0.15, 50)
    ex, ey = pts[-1]
    st = [pts, [(ex, ey), (ex - 0.38, ey - 0.05)], [(ex, ey), (ex - 0.08, ey + 0.38)]]
    return _pack(st, [], [], x, y, s, flip)


def arrow_double(x, y, s, flip=1, expr="open"):
    st = [[(-0.85, 0), (0.85, 0)],
          [(0.85, 0), (0.48, -0.3)], [(0.85, 0), (0.48, 0.3)],
          [(-0.85, 0), (-0.48, -0.3)], [(-0.85, 0), (-0.48, 0.3)]]
    return _pack(st, [], [], x, y, s, flip)


def map_route(x, y, s, flip=1, expr="open"):
    route = [(-0.85, 0.75), (-0.45, 0.35), (-0.55, -0.1), (-0.05, -0.35),
             (0.3, -0.05), (0.62, -0.45)]
    st = []
    for i in range(len(route) - 1):
        a, b = route[i], route[i + 1]
        for k in range(3):
            t0, t1 = k / 3, k / 3 + 0.18
            st.append([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                       (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)])
    for px, py in (route[0], route[-1]):
        st.append(_arc(px, py - 0.22, 0.16, 0.2, 0, 2 * math.pi, 36))
        st.append([(px - 0.1, py - 0.08), (px, py + 0.12), (px + 0.1, py - 0.08)])
    st.append(_arc(-0.55, 0.72, 0.14, 0.14, 0, 2 * math.pi, 24))
    st.append([(0.78, 0.55), (0.78, 0.9)])          # compass needle
    st.append([(0.62, 0.72), (0.94, 0.72)])
    dots = [(route[0][0], route[0][1] - 0.22, 0.05),
            (route[-1][0], route[-1][1] - 0.22, 0.05)]
    fills = [(_arc(route[0][0], route[0][1] - 0.22, 0.16, 0.2, 0, 2 * math.pi, 28), "accent_fill"),
             (_arc(route[-1][0], route[-1][1] - 0.22, 0.16, 0.2, 0, 2 * math.pi, 28), "accent_fill")]
    return _pack(st, fills, dots, x, y, s, flip)



def _person_base(phase, mode):
    """Shared body for animated people. mode: walk | wave | row.
    Returns (strokes, fills, dots) in unit coords; phase in seconds.
    Slow parametric motion: ~1.6s walk cycle, gentle wave, slow rowing."""
    bob = 0.03 * abs(math.sin(phase * 3.9)) if mode == "walk" else 0.0
    lean = 0.10 * math.sin(phase * 1.9) if mode == "row" else 0.0
    hy = -0.72 - bob
    face_st, dots = _face(lean, hy, 0.2, "open")
    hair = [_arc(lean, hy - 0.04, 0.21, 0.17, math.pi * 1.05, math.pi * 1.95, 30)]
    st = [_arc(lean, hy, 0.2, 0.2, 0, 2 * math.pi)] + hair + face_st
    shoulder = (lean, -0.38 - bob)
    hip = (0, 0.25 - bob * 0.4)
    st.append([(lean, -0.52 - bob), hip])                       # torso
    if mode == "walk":
        sw = math.sin(phase * 3.9)
        for sign in (1, -1):                                    # legs swing opposite
            knee = (0.22 * sw * sign, 0.58)
            foot = (0.38 * sw * sign, 0.94 - 0.06 * max(0.0, -sw * sign))
            st.append([hip, knee, foot])
            st.append([foot, (foot[0] + 0.13, foot[1] + 0.02)])
        for sign in (1, -1):                                    # arms counter-swing
            hand = (0.34 * -sw * sign, 0.02 - bob)
            st.append([shoulder, ((shoulder[0] + hand[0]) / 2 + 0.06 * sign,
                                   (shoulder[1] + hand[1]) / 2), hand])
    elif mode == "wave":
        st.append([hip, (-0.3, 0.92)]); st.append([hip, (0.3, 0.92)])
        st.append([(-0.3, 0.92), (-0.43, 0.95)]); st.append([(0.3, 0.92), (0.43, 0.95)])
        st.append([shoulder, (-0.42, 0.04), (-0.48, 0.12)])    # resting arm
        wa = -2.25 + 0.38 * math.sin(phase * 4.4)               # waving arm angle
        elbow = (shoulder[0] + 0.3 * math.cos(wa + 0.5), shoulder[1] + 0.3 * math.sin(wa + 0.5))
        hand = (elbow[0] + 0.3 * math.cos(wa), elbow[1] + 0.3 * math.sin(wa))
        st.append([shoulder, elbow, hand])
        for k in range(3):                                      # wave motion arcs
            st.append(_arc(hand[0], hand[1], 0.16 + 0.09 * k, 0.16 + 0.09 * k,
                           -1.2, -0.2, 16))
    else:  # row: seated, torso leans, oar sweeps, small boat hull
        st.append([hip, (0.5, 0.32), (0.52, 0.78)])             # seated leg
        st.append([(0.52, 0.78), (0.66, 0.8)])
        oa = 0.55 + 0.42 * math.sin(phase * 1.9)                # oar angle
        grip = (shoulder[0] + 0.34, shoulder[1] + 0.3)
        blade = (grip[0] + 0.85 * math.cos(oa), grip[1] + 0.85 * math.sin(oa))
        st.append([shoulder, grip])
        st.append([(grip[0] - 0.18 * math.cos(oa), grip[1] - 0.18 * math.sin(oa)), blade])
        st.append(_arc(blade[0], blade[1], 0.16, 0.07, 0, 2 * math.pi, 24))  # splash ripple
        st.append([(-0.95, 0.62), (0.95, 0.62), (0.6, 0.95), (-0.6, 0.95), (-0.95, 0.62)])
        st.append([(-0.95, 1.1), (-0.5, 1.0), (0, 1.1), (0.5, 1.0), (0.95, 1.08)])
    fills = [(_arc(lean, hy, 0.2, 0.2, 0, 2 * math.pi, 36), "skin"),
             (_arc(lean, hy - 0.03, 0.21, 0.16, math.pi, 2 * math.pi, 28), "hair"),
             ([(lean - 0.17, -0.5 - bob), (lean + 0.17, -0.5 - bob),
               (0.2, 0.28 - bob * 0.4), (-0.2, 0.28 - bob * 0.4)], "shirt")]
    if mode == "row":
        fills.append(([(-0.95, 0.62), (0.95, 0.62), (0.6, 0.95), (-0.6, 0.95)], "hull"))
        fills.append(([(-0.2, 0.25), (0.52, 0.32), (0.54, 0.8), (0.3, 0.8),
                       (0.28, 0.48), (-0.2, 0.45)], "pants"))
    else:
        fills.append(([(-0.2, 0.28 - bob * 0.4), (0.2, 0.28 - bob * 0.4),
                       (0.34, 0.94), (0.08, 0.94), (0, 0.48),
                       (-0.08, 0.94), (-0.34, 0.94)], "pants"))
    return st, fills, dots


def person_walk(x, y, s, flip=1, expr="open", phase=0.0):
    st, fills, dots = _person_base(phase, "walk")
    return _pack(st, fills, dots, x, y, s, flip)


def person_wave(x, y, s, flip=1, expr="open", phase=0.0):
    st, fills, dots = _person_base(phase, "wave")
    return _pack(st, fills, dots, x, y, s, flip)


def person_row(x, y, s, flip=1, expr="open", phase=0.0):
    st, fills, dots = _person_base(phase, "row")
    return _pack(st, fills, dots, x, y, s, flip)


ELEMENTS = {name: fn for name, fn in list(globals().items())
            if callable(fn) and not name.startswith("_") and name != "math"}
