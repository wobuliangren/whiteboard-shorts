#!/usr/bin/env python3
"""True-3D map mode — original software renderer, no third-party code or data.

Storyboard JSON in, animated 3D-globe map video out. Vertical 1080x1920
(Shorts) or landscape 1920x1080 (long-form opening insert), same storyboard.

How it works (renderer written for this project; numpy + Pillow + ffmpeg):
  - satellite earth texture: NASA Blue Marble: Next Generation w/
    Topography and Bathymetry (July 2004 MODIS true-colour composite,
    shaded-relief terrain + ocean bathymetry baked in), prepared to
    8192x4096 by prepare_satellite_texture.py; see assets/CREDITS.md
    for licence and credit. If the asset is missing, falls back to the
    hand-authored stylised texture painted in code. Storyboard field
    "satellite": false forces the hand-drawn fallback.
  - every frame is ray-cast against a sphere (perspective camera), so the
    globe curves, the horizon bends and the camera genuinely flies over
    the surface; diffuse sun shading, ocean specular, atmosphere rim and
    a parallax cloud layer sell the altitude
  - region polygons change colour on cue (territory / trade zones)
  - routes are great-circle arcs above the surface that draw themselves
    with a travelling marker; place pins + name/year labels pop in sync
  - hook text from frame 0, karaoke subtitle band, end card

Storyboard fields (lat/lon degrees; lon east positive):
  hook        big text from the first frame (<=3 words works best)
  duration    total seconds (scene durations normalised to it)
  audio       narration wav (optional)
  landscape   true -> 1920x1080, else 1080x1920
  endcard     lines shown over the last seconds
  regions     [{name, polygon:[[lon,lat],...], color, active_color, scene}]
  river       optional [[lon,lat],...]
  routes      [{points:[[lon,lat],...], color, scene}] great-circle arcs
  places      [{name, lat, lon, scene, dx, dy, pin, year}]
  scenes      [{dur, subtitle, camera:{lat, lon, alt, look_lat, look_lon,
               fov}, camera_from:{...}}]
              alt = camera height in earth radii above the surface
              (1.2 = whole globe, 0.25 = low flyover); each scene eases
              from the previous camera (or camera_from) to its own.

Usage: python3 map3d_mode.py storyboard.json out.mp4 [--scale 0.8]
Requires Python 3, numpy, Pillow, ffmpeg. Font: Noto Sans Bold (OFL 1.1).
No map tiles, no boundary datasets. Frames carry a small
"Earth imagery: NASA Earth Observatory" credit (satellite mode) or
"stylised 3D map" (fallback). Credit NASA in the video description too;
never imply NASA endorsement, never use NASA insignia.
"""
import json, math, os, subprocess, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
FPS = 24
TW, TH = 8192, 4096          # earth texture (satellite asset size)
HW, HH = 4096, 2048          # hand-drawn fallback painted at this size
SATELLITE_ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "assets",
                               "earth-nasa-blue-marble-topo-8192.jpg")
CW, CH = 2048, 1024          # cloud texture

# Hand-authored stylised continent outlines, [lon, lat]. Deliberately
# approximate: recognisable shapes, no surveyed boundaries, no modern
# country borders anywhere in this renderer.
CONTINENTS = [
    # Africa
    [(-6, 35), (3, 37), (10, 37), (11, 34), (15, 32), (20, 32), (25, 32),
     (30, 31), (32, 31), (34, 28), (35, 24), (37, 22), (38, 20), (39, 16),
     (41, 13), (43, 12), (46, 11), (51, 12), (51, 10), (48, 5), (44, 0),
     (41, -4), (40, -9), (39, -14), (37, -19), (35, -24), (33, -27),
     (30, -31), (26, -34), (20, -35), (18, -33), (16, -29), (15, -24),
     (13, -18), (13, -12), (12, -6), (9, -1), (9, 4), (5, 5), (0, 5),
     (-4, 5), (-8, 5), (-12, 8), (-16, 12), (-17, 15), (-17, 19),
     (-16, 23), (-15, 27), (-13, 28), (-10, 30), (-8, 33)],
    # Madagascar
    [(44, -13), (49, -14), (50, -17), (48, -21), (46, -24), (45, -25),
     (44, -21), (43, -17)],
    # Europe (stylised, merged eastward into Asia off-frame)
    [(-9, 37), (-9, 39), (-9, 43), (-4, 44), (-2, 44), (-1, 46), (-5, 48),
     (-2, 50), (1, 51), (5, 53), (7, 54), (8, 55), (8, 57), (11, 59),
     (5, 59), (5, 61), (8, 63), (13, 67), (18, 69), (25, 71), (32, 70),
     (40, 67), (50, 68), (60, 69), (75, 72), (90, 75), (105, 77),
     (120, 73), (140, 72), (160, 70), (178, 66), (170, 60), (158, 52),
     (142, 50), (140, 40), (130, 38), (126, 38), (122, 31), (118, 25),
     (110, 20), (107, 12), (104, 8), (100, 7), (98, 12), (94, 17),
     (91, 22), (88, 22), (85, 19), (80, 13), (77, 8), (74, 13), (72, 20),
     (66, 25), (61, 25), (57, 26), (52, 26), (50, 29), (48, 30), (50, 26),
     (55, 24), (59, 22), (55, 17), (48, 14), (44, 12), (43, 12), (40, 15),
     (38, 21), (35, 28), (36, 36), (30, 36), (27, 37), (26, 38), (23, 36),
     (22, 37), (21, 39), (19, 40), (18, 40), (16, 38), (15, 40), (13, 42),
     (12, 44), (10, 44), (7, 44), (6, 43), (3, 42), (0, 39), (-2, 37),
     (-6, 36)],
    # Britain + Ireland
    [(-5, 50), (-3, 53), (-5, 55), (-3, 58), (-6, 58), (-8, 55), (-6, 53),
     (-5, 51)],
    [(-10, 52), (-6, 52), (-6, 55), (-10, 55)],
    # North America (east side matters for Atlantic views)
    [(-168, 66), (-160, 70), (-145, 70), (-130, 70), (-118, 69),
     (-105, 68), (-95, 69), (-88, 66), (-85, 62), (-82, 58), (-78, 58),
     (-72, 62), (-65, 60), (-60, 55), (-65, 50), (-70, 44), (-72, 41),
     (-75, 38), (-76, 35), (-80, 32), (-81, 26), (-82, 28), (-85, 30),
     (-89, 30), (-94, 29), (-97, 26), (-97, 22), (-94, 18), (-90, 21),
     (-87, 21), (-88, 16), (-83, 9), (-79, 9), (-83, 14), (-88, 14),
     (-92, 15), (-97, 16), (-102, 18), (-105, 20), (-110, 24), (-114, 30),
     (-117, 33), (-122, 37), (-124, 42), (-124, 47), (-130, 54),
     (-140, 60), (-152, 60), (-162, 61), (-166, 63)],
    # Greenland
    [(-45, 60), (-42, 65), (-50, 68), (-55, 71), (-58, 76), (-65, 80),
     (-55, 82), (-35, 82), (-22, 80), (-20, 76), (-25, 71), (-32, 68),
     (-40, 62)],
    # South America
    [(-79, 9), (-72, 12), (-64, 10), (-55, 6), (-50, 0), (-44, -3),
     (-35, -8), (-39, -13), (-40, -20), (-48, -26), (-52, -33), (-57, -38),
     (-62, -41), (-65, -45), (-67, -50), (-69, -54), (-71, -54),
     (-73, -47), (-73, -40), (-71, -32), (-70, -23), (-70, -18),
     (-75, -15), (-78, -8), (-80, -4), (-80, 1), (-77, 4)],
    # Australia
    [(114, -22), (113, -26), (115, -33), (118, -35), (124, -33), (130, -32),
     (135, -35), (138, -36), (140, -38), (145, -38), (150, -37), (153, -30),
     (153, -25), (151, -22), (149, -20), (146, -19), (143, -15), (142, -11),
     (141, -14), (141, -17), (139, -18), (136, -15), (135, -12), (132, -11),
     (128, -14), (125, -16), (122, -17), (118, -20)],
]

# Mountain belts as [lon, lat] polylines, baked into the hillshade.
MOUNTAINS = [
    [(-8, 31), (-4, 33), (0, 35), (5, 36), (9, 37)],          # Atlas
    [(16, 21), (19, 21), (21, 20)],                            # Tibesti
    [(36, 13), (39, 11), (41, 9), (38, 6)],                    # Ethiopia
    [(28, -3), (30, -6), (32, -12), (34, -18)],                # E. Africa
    [(6, 46), (10, 47), (14, 47)],                             # Alps
    [(44, 37), (48, 34), (52, 31)],                            # Zagros
    [(70, 34), (78, 34), (86, 29), (93, 28)],                  # Himalaya
    [(-72, 5), (-74, -4), (-70, -14), (-69, -24), (-70, -34)],  # Andes
    [(-125, 48), (-118, 42), (-110, 36), (-106, 30)],          # Rockies
]


def font(size):
    return ImageFont.truetype(FONT_PATH, max(8, int(size)))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def hexcol(s, alpha=255):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def tex_xy(lon, lat):
    return (lon + 180) / 360 * TW, (90 - lat) / 180 * TH


def latlon_vec(lat, lon, r=1.0):
    la, lo = math.radians(lat), math.radians(lon)
    return np.array([r * math.cos(la) * math.sin(lo),
                     r * math.sin(la),
                     r * math.cos(la) * math.cos(lo)], dtype=np.float64)


def _smooth(a, radius):
    """Box blur via cumulative sums (no scipy dependency)."""
    if radius < 1:
        return a
    k = 2 * radius + 1
    pad = np.pad(a, ((0, 0), (radius, radius)), mode="wrap")
    cs = np.cumsum(pad, axis=1, dtype=np.float64)
    cs = np.pad(cs, ((0, 0), (1, 0)))
    a = (cs[:, k:] - cs[:, :-k]) / k
    pad = np.pad(a, ((radius, radius), (0, 0)), mode="edge")
    cs = np.cumsum(pad, axis=0, dtype=np.float64)
    cs = np.pad(cs, ((1, 0), (0, 0)))
    return ((cs[k:, :] - cs[:-k, :]) / k).astype(np.float32)


def build_satellite_texture(sb):
    """Load NASA satellite texture; land mask from ocean-blue heuristic.

    Returns (image, land) at TW x TH, or None if the asset is absent or
    the storyboard sets "satellite": false.
    """
    if sb.get("satellite") is False or not os.path.exists(SATELLITE_ASSET):
        return None
    img = Image.open(SATELLITE_ASSET).convert("RGB")
    if img.size != (TW, TH):
        img = img.resize((TW, TH), Image.LANCZOS)
    arr = np.asarray(img).astype(np.int16)
    # ocean in this composite is saturated blue; land/ice are not
    land = ~((arr[:, :, 2] > arr[:, :, 0] + 28) &
             (arr[:, :, 2] > arr[:, :, 1] + 12) & (arr[:, :, 2] > 70))
    return img, land


def build_earth_texture(sb):
    """Paint the equirectangular earth: biomes, hillshade, rivers, coast."""
    global TW, TH
    saved = (TW, TH)
    TW, TH = HW, HH
    try:
        img, land = _build_handdrawn(sb)
    finally:
        TW, TH = saved
    img = img.resize((TW, TH), Image.LANCZOS)
    land = np.asarray(Image.fromarray((land * 255).astype(np.uint8))
                      .resize((TW, TH), Image.NEAREST)) > 0
    return img, land


def _build_handdrawn(sb):
    rng = np.random.default_rng(11)
    land_mask = Image.new("L", (TW, TH), 0)
    md = ImageDraw.Draw(land_mask)
    for poly in CONTINENTS:
        md.polygon([tex_xy(lon, lat) for lon, lat in poly], fill=255)
    land = np.asarray(land_mask) > 0

    lat_row = (90 - (np.arange(TH) + 0.5) / TH * 180).astype(np.float32)
    lat_grid = np.repeat(lat_row[:, None], TW, axis=1)
    # biome colour ramp by latitude (sand Sahara, green tropics, pale poles)
    stops = [(-60, (225, 228, 232)), (-40, (150, 138, 96)),
             (-25, (176, 152, 96)), (-12, (96, 128, 72)), (0, (62, 116, 62)),
             (8, (86, 128, 70)), (14, (166, 148, 92)), (18, (216, 178, 110)),
             (26, (232, 192, 118)), (33, (220, 182, 116)), (38, (158, 142, 92)),
             (48, (110, 128, 78)), (62, (128, 136, 104)), (74, (225, 230, 234))]
    land_rgb = np.zeros((TH, TW, 3), np.float32)
    for c in range(3):
        land_rgb[:, :, c] = np.interp(
            lat_grid, [s[0] for s in stops], [s[1][c] for s in stops])
    # grain + broad mottling so no flat plastic fills
    grain = _smooth(rng.random((TH, TW), dtype=np.float32), 2)
    mottle = _smooth(rng.random((TH // 8, TW // 8), dtype=np.float32), 6)
    mottle = np.asarray(Image.fromarray((mottle * 255).astype(np.uint8))
                        .resize((TW, TH), Image.BILINEAR), np.float32) / 255
    land_rgb *= (0.80 + 0.28 * grain + 0.24 * mottle)[:, :, None]

    # procedural height: multi-scale noise on land + mountain belts + dunes
    height = np.zeros((TH, TW), np.float32)
    for div, amp, rad in ((32, 0.55, 10), (8, 0.30, 4), (2, 0.15, 2)):
        n = rng.random((TH // div, TW // div), dtype=np.float32)
        n = np.asarray(Image.fromarray((n * 255).astype(np.uint8))
                       .resize((TW, TH), Image.BILINEAR), np.float32) / 255
        height += amp * _smooth(n, rad)
    belt = Image.new("L", (TW, TH), 0)
    bd = ImageDraw.Draw(belt)
    for line in MOUNTAINS:
        bd.line([tex_xy(lon, lat) for lon, lat in line], fill=255, width=26,
                joint="curve")
    belt = _smooth(np.asarray(belt, np.float32) / 255, 14)
    height += 1.15 * belt
    dune_band = np.exp(-((lat_grid - 23) / 7.0) ** 2)
    yy, xx = np.mgrid[0:TH, 0:TW]
    height += 0.10 * dune_band * (0.5 + 0.5 * np.sin(xx * 0.11 + yy * 0.35)) * (0.4 + grain)
    height *= land
    gy, gx = np.gradient(height)
    shade = np.clip(1.0 + (-gx * 3.4 - gy * 2.4), 0.55, 1.45)
    land_rgb *= shade[:, :, None]
    # high ground pales toward rock/snow
    high = np.clip((height - 1.05) * 1.6, 0, 0.75)[:, :, None]
    land_rgb = land_rgb * (1 - high) + np.array([228, 226, 220]) * high

    # ocean: deep blue, lighter toward equator, faint current mottling
    ocean_rgb = np.zeros((TH, TW, 3), np.float32)
    eq = np.exp(-(lat_grid / 38.0) ** 2)
    for c, (deep, lite) in enumerate(zip((9, 32, 66), (18, 74, 116))):
        ocean_rgb[:, :, c] = deep + (lite - deep) * eq
    ocean_rgb *= (0.92 + 0.14 * mottle)[:, :, None]

    rgb = np.where(land[:, :, None], land_rgb, ocean_rgb)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img, "RGBA")
    for g in range(-180, 181, 15):      # graticule
        x, _ = tex_xy(g, 0)
        d.line([(x, 0), (x, TH)], fill=(255, 255, 255, 26), width=2)
    for g in range(-75, 76, 15):
        _, y = tex_xy(0, g)
        d.line([(0, y), (TW, y)], fill=(255, 255, 255, 26), width=2)
    for poly in CONTINENTS:             # shallow rim + coastline
        pts = [tex_xy(lon, lat) for lon, lat in poly]
        d.line(pts + [pts[0]], fill=(120, 200, 225, 90), width=6,
               joint="curve")
        d.line(pts + [pts[0]], fill=(52, 44, 30, 255), width=3, joint="curve")
    if sb.get("river"):
        pts = [tex_xy(lon, lat) for lon, lat in sb["river"]]
        d.line(pts, fill=(40, 105, 160, 255), width=5, joint="curve")
        d.line(pts, fill=(96, 165, 215, 255), width=2, joint="curve")
    return img, land


def build_cloud_texture():
    rng = np.random.default_rng(23)
    n = np.zeros((CH, CW), np.float32)
    for div, amp in ((16, 0.55), (4, 0.30), (1, 0.15)):
        r = rng.random((CH // div, CW // div), dtype=np.float32)
        r = np.asarray(Image.fromarray((r * 255).astype(np.uint8))
                       .resize((CW, CH), Image.BILINEAR), np.float32) / 255
        n += amp * _smooth(r, 3)
    lat_row = (90 - (np.arange(CH) + 0.5) / CH * 180).astype(np.float32)
    band = 0.75 + 0.45 * np.exp(-((np.abs(lat_row) - 8) / 16.0) ** 2)
    alpha = np.clip((_smooth(n, 5) * band[:, None] - 0.68) * 2.4, 0, 0.48)
    return alpha.astype(np.float32)


class Globe:
    def __init__(self, sb, W, H, scale=0.8):
        self.sb, self.W, self.H = sb, W, H
        self.rw, self.rh = max(2, int(W * scale)), max(2, int(H * scale))
        sat = build_satellite_texture(sb)
        self.satellite = sat is not None
        base, self.land = sat if sat else build_earth_texture(sb)
        self.base = np.asarray(base)
        self.cloud_alpha = build_cloud_texture()
        self._tex_cache = {}
        # background: deep space gradient + stars (deterministic)
        rng = np.random.default_rng(5)
        bg = np.zeros((self.rh, self.rw, 3), np.float32)
        grad = np.linspace(0, 1, self.rh, dtype=np.float32)[:, None]
        for c, (top, bot) in enumerate(zip((6, 10, 26), (2, 4, 12))):
            bg[:, :, c] = top + (bot - top) * grad
        sx = rng.integers(0, self.rw, 900)
        sy = rng.integers(0, self.rh, 900)
        sbri = rng.uniform(70, 255, 900)
        bg[sy, sx] = np.maximum(bg[sy, sx], sbri[:, None] *
                                np.array([0.9, 0.95, 1.0], np.float32))
        self.bg = bg
        xs = (np.arange(self.rw) + 0.5) / self.rw * 2 - 1
        ys = 1 - (np.arange(self.rh) + 0.5) / self.rh * 2
        self.ndc_x = np.repeat(xs[None, :], self.rh, axis=0).astype(np.float32)
        self.ndc_y = np.repeat(ys[:, None], self.rw, axis=1).astype(np.float32)
        self.sun = latlon_vec(24, -32)
        self.sun = (self.sun / np.linalg.norm(self.sun)).astype(np.float32)

    def texture_for(self, alphas):
        """Base texture with region active colours composited (cached)."""
        key = tuple(alphas)
        if key in self._tex_cache:
            return self._tex_cache[key]
        img = Image.fromarray(self.base).convert("RGBA")
        for region, a in zip(self.sb.get("regions", []), alphas):
            if a <= 0:
                continue
            layer = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            pts = [tex_xy(lon, lat) for lon, lat in region["polygon"]]
            col = hexcol(region["active_color"])
            ld.polygon(pts, fill=col[:3] + (int((78 if self.satellite else 148) * a),))
            ld.line(pts + [pts[0]], fill=(255, 255, 255, int((130 if self.satellite else 205) * a)),
                    width=3, joint="curve")
            img.alpha_composite(layer)
        tex = np.asarray(img.convert("RGB"))
        if len(self._tex_cache) > 6:
            self._tex_cache.clear()
        self._tex_cache[key] = tex
        return tex

    def camera(self, t):
        sb = self.sb
        idx, local = scene_at(sb, t)
        cur = sb["scenes"][idx]["camera"]
        if "camera_from" in sb["scenes"][idx]:
            prev = sb["scenes"][idx]["camera_from"]
        elif idx == 0:
            prev = cur
        else:
            prev = sb["scenes"][idx - 1]["camera"]
        k = ease(min(1.0, local / max(0.01, sb["scenes"][idx]["dur"] * 0.9)))
        cam = {f: lerp(prev[f], cur[f], k)
               for f in ("lat", "lon", "alt", "look_lat", "look_lon", "fov")}
        pos = latlon_vec(cam["lat"], cam["lon"], 1.0 + cam["alt"])
        look = latlon_vec(cam["look_lat"], cam["look_lon"], 1.0)
        # high altitude: aim nearer the globe centre so the planet sits
        # centred; low flyover: aim at the surface point itself
        aim = look * min(1.0, 0.68 / max(0.05, cam["alt"]))
        fwd = aim - pos
        fwd /= np.linalg.norm(fwd)
        up_hint = latlon_vec(90, 0)
        if abs(np.dot(fwd, up_hint)) > 0.92:
            up_hint = latlon_vec(cam["lat"], cam["lon"])
        right = np.cross(fwd, up_hint)
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        return cam, pos, right, up, fwd, idx, local

    def project(self, point, pos, right, up, fwd, fov):
        """3D point -> screen px (full res) or None if behind camera."""
        v = point - pos
        z = float(np.dot(v, fwd))
        if z <= 0.01:
            return None
        tan_v = math.tan(math.radians(fov) / 2)
        tan_h = tan_v * self.W / self.H
        x = (0.5 + 0.5 * float(np.dot(v, right)) / (z * tan_h)) * self.W
        y = (0.5 - 0.5 * float(np.dot(v, up)) / (z * tan_v)) * self.H
        return x, y

    def visible(self, lat, lon, pos):
        n = latlon_vec(lat, lon)
        return float(np.dot(n, pos / np.linalg.norm(pos))) > \
            1.0 / np.linalg.norm(pos) - 0.02

    def render_globe(self, t, cam, pos, right, up, fwd, idx, local):
        sb = self.sb
        # region colour cues, alpha quantised for texture caching
        alphas = []
        for r in sb.get("regions", []):
            cue = r.get("scene", 0)
            if idx < cue:
                alphas.append(0.0)
            elif idx > cue:
                alphas.append(1.0)
            else:
                a = ease(local / max(0.01, sb["scenes"][idx]["dur"] * 0.6))
                alphas.append(round(a * 4) / 4)
        tex = self.texture_for(alphas)
        tan_v = math.tan(math.radians(cam["fov"]) / 2)
        tan_h = tan_v * self.W / self.H
        dx = (self.ndc_x * tan_h).astype(np.float32)
        dy = (self.ndc_y * tan_v).astype(np.float32)
        # world ray directions
        dirs = np.empty((self.rh, self.rw, 3), np.float32)
        for c in range(3):
            dirs[:, :, c] = (right[c] * dx + up[c] * dy + fwd[c])
        norm = np.sqrt((dirs ** 2).sum(axis=2))
        dirs /= norm[:, :, None]
        pos32 = pos.astype(np.float32)
        b = (dirs * pos32).sum(axis=2)
        c0 = float((pos ** 2).sum() - 1.0)
        disc = b * b - c0
        frame = self.bg.copy()
        # atmosphere halo just outside the limb
        halo = np.clip(np.exp(disc * 55.0), 0, 1) * (disc < 0)
        frame += halo[:, :, None] * np.array([38, 92, 160], np.float32)
        hit = disc >= 0
        if not hit.any():
            return Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)) \
                .resize((self.W, self.H), Image.LANCZOS)
        tt = np.zeros_like(b)
        tt[hit] = -b[hit] - np.sqrt(disc[hit])
        pts = pos32[None, None, :] + dirs * tt[:, :, None]   # = surface normal
        lat = np.arcsin(np.clip(pts[:, :, 1], -1, 1))
        lon = np.arctan2(pts[:, :, 0], pts[:, :, 2])
        uf = (lon + math.pi) / (2 * math.pi) * TW - 0.5
        vf = (math.pi / 2 - lat) / math.pi * TH - 0.5
        u0 = np.floor(uf).astype(np.int32); v0 = np.floor(vf).astype(np.int32)
        fu = (uf - u0)[:, :, None].astype(np.float32)
        fv = (vf - v0)[:, :, None].astype(np.float32)
        u0m, u1m = u0 % TW, (u0 + 1) % TW
        v0c = np.clip(v0, 0, TH - 1); v1c = np.clip(v0 + 1, 0, TH - 1)
        surf = (tex[v0c, u0m] * (1 - fu) * (1 - fv) +
                tex[v0c, u1m] * fu * (1 - fv) +
                tex[v1c, u0m] * (1 - fu) * fv +
                tex[v1c, u1m] * fu * fv).astype(np.float32)
        u, v = u0m, v0c
        diffuse = np.clip((pts * self.sun).sum(axis=2), 0, 1)
        light = (0.58 + 0.52 * diffuse) if self.satellite else (0.34 + 0.78 * diffuse)
        surf *= light[:, :, None]
        # ocean sun glint
        ocean = ~self.land[v, u]
        view = -dirs
        refl = 2 * (pts * self.sun).sum(axis=2)[:, :, None] * pts - self.sun
        spec = np.clip((refl * view).sum(axis=2), 0, 1) ** 90
        surf += (spec * ocean * 75)[:, :, None]
        # clouds: parallax layer, slowly drifting, with soft shadow offset
        cu = (((lon + math.pi + t * 0.004) / (2 * math.pi) * CW)
              .astype(np.int32)) % CW
        cv = np.clip(((math.pi / 2 - lat) / math.pi * CH).astype(np.int32),
                     0, CH - 1)
        ca = self.cloud_alpha[cv, cu] * (0.42 if self.satellite else 1.0)
        shadow = self.cloud_alpha[np.clip(cv + 3, 0, CH - 1), (cu + 4) % CW]
        surf *= (1 - 0.35 * shadow)[:, :, None]
        cloud_rgb = (235 * (0.35 + 0.75 * diffuse))[:, :, None]
        surf = surf * (1 - ca[:, :, None]) + cloud_rgb * ca[:, :, None]
        # atmosphere rim (fresnel)
        facing = np.clip((pts * view).sum(axis=2), 0, 1)
        rim = (1 - facing) ** 3
        surf += rim[:, :, None] * np.array([46, 110, 190], np.float32)
        frame[hit] = surf[hit]
        return Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)) \
            .resize((self.W, self.H), Image.LANCZOS)


def scene_at(sb, t):
    acc = 0.0
    for i, s in enumerate(sb["scenes"]):
        if t < acc + s["dur"] or i == len(sb["scenes"]) - 1:
            return i, t - acc
        acc += s["dur"]
    return len(sb["scenes"]) - 1, 0.0


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=f) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def route_points(route, prog):
    """Great-circle arc points (3D) up to progress, with altitude bump."""
    wps = [latlon_vec(lat, lon) for lon, lat in route["points"]]
    dense = []
    for a, b in zip(wps, wps[1:]):
        ang = math.acos(max(-1.0, min(1.0, float(np.dot(a, b)))))
        steps = max(8, int(ang * 220))
        for i in range(steps):
            k = i / steps
            if ang < 1e-6:
                p = a.copy()
            else:
                p = (math.sin((1 - k) * ang) * a + math.sin(k * ang) * b) \
                    / math.sin(ang)
            dense.append(p)
    dense.append(wps[-1])
    total = len(dense)
    take = max(2, int(total * prog))
    out = []
    for i, p in enumerate(dense[:take]):
        bump = 1.0 + 0.045 * math.sin(math.pi * i / max(1, total - 1))
        out.append(p * bump)
    return out, prog >= 1.0


def render_frame(globe, t):
    sb, W, H = globe.sb, globe.W, globe.H
    cam, pos, right, up, fwd, idx, local = globe.camera(t)
    scene = sb["scenes"][idx]
    frame = globe.render_globe(t, cam, pos, right, up, fwd, idx, local) \
        .convert("RGBA")
    d = ImageDraw.Draw(frame, "RGBA")
    fov = cam["fov"]

    endcard_on = bool(sb.get("endcard")) and sb["duration"] - t < 4.0
    # routes: glowing dashed arcs + travelling marker
    for r in ([] if endcard_on else sb.get("routes", [])):
        cue = r.get("scene", 0)
        if idx < cue:
            continue
        prog = 1.0 if idx > cue else \
            ease(local / max(0.01, scene["dur"] * 0.9))
        pts3, done = route_points(r, prog)
        scr = [globe.project(p, pos, right, up, fwd, fov) for p in pts3]
        col = hexcol(r["color"])
        # arc-length dashes in screen space
        drawn, dash_on, prev = 0.0, True, None
        for p in scr:
            if p is None:
                prev = None
                continue
            if prev is not None:
                seg = math.hypot(p[0] - prev[0], p[1] - prev[1])
                if dash_on:
                    d.line([prev, p], fill=(20, 16, 8, 190), width=15)
                    d.line([prev, p], fill=col, width=9)
                drawn += seg
                if drawn > (34 if dash_on else 22):
                    drawn, dash_on = 0.0, not dash_on
            prev = p
        head = next((p for p in reversed(scr) if p), None)
        if head:
            if done:
                pulse = 22 + 7 * math.sin(t * 3.2)
                d.ellipse([head[0] - pulse, head[1] - pulse,
                           head[0] + pulse, head[1] + pulse],
                          outline=col, width=5)
            d.ellipse([head[0] - 16, head[1] - 16, head[0] + 16,
                       head[1] + 16], fill=col,
                      outline=(255, 255, 255, 255), width=5)

    # place pins + name/year labels
    lf = font(44 if W < H else 40)
    for p in ([] if endcard_on else sb.get("places", [])):
        if idx < p.get("scene", 0):
            continue
        if not globe.visible(p["lat"], p["lon"], pos):
            continue
        scr = globe.project(latlon_vec(p["lat"], p["lon"], 1.012),
                            pos, right, up, fwd, fov)
        if scr is None:
            continue
        x, y = scr
        if not (-80 < x < W + 80 and -80 < y < H + 80):
            continue
        if p.get("pin", True):
            d.ellipse([x - 13, y - 13, x + 13, y + 13],
                      fill=(196, 48, 42, 255), outline=(255, 255, 255, 255),
                      width=5)
        label = p["name"] + (f" · {p['year']}" if p.get("year") else "")
        tw = d.textlength(label, font=lf)
        lx = max(10, min(W - tw - 30, x + p.get("dx", 24)))
        ly = max(10, min(H - 80, y + p.get("dy", -30)))
        d.rounded_rectangle([lx - 12, ly - 8, lx + tw + 12, ly + 58], 14,
                            fill=(16, 20, 26, 210))
        d.text((lx, ly), label, font=lf, fill=(255, 244, 214, 255))

    # hook from frame 0, fades after scene 0
    hook = sb.get("hook", "")
    if hook and (idx == 0 or local < 0.6):
        a = 255 if idx == 0 else int(255 * (1 - local / 0.6))
        hf = font(96 if W < H else 84)
        y = 70 if W < H else 46
        for ln in wrap(d, hook, hf, W - 120):
            tw = d.textlength(ln, font=hf)
            d.rounded_rectangle([(W - tw) / 2 - 26, y - 14,
                                 (W + tw) / 2 + 26, y + 122], 22,
                                fill=(150, 30, 24, int(a * 0.92)))
            d.text(((W - tw) / 2, y), ln, font=hf, fill=(255, 255, 255, a))
            y += 128

    # subtitle band, word-by-word highlight
    sub = scene.get("subtitle", "")
    if sub and sb["duration"] - t >= 4.0:
        sf = font(58 if W < H else 50)
        lines = wrap(d, sub, sf, W - 140)
        band_h = len(lines) * 74 + 44
        band_y = H - band_h - (150 if W < H else 60)
        d.rounded_rectangle([36, band_y, W - 36, band_y + band_h], 26,
                            fill=(10, 12, 16, 218))
        words = sub.split()
        spoken = int(len(words) * min(1.0, local / max(0.01, scene["dur"])))
        wi, y = 0, band_y + 24
        for ln in lines:
            x = (W - d.textlength(ln, font=sf)) / 2
            for w in ln.split():
                col = (255, 214, 64, 255) if wi == spoken - 1 else \
                      (255, 255, 255, 255) if wi < spoken else \
                      (168, 176, 188, 255)
                d.text((x, y), w, font=sf, fill=col)
                x += d.textlength(w + " ", font=sf)
                wi += 1
            y += 74

    # compass: needle points to true north at the look target
    cxp, cyp, r = W - 92, 104 if W < H else 92, 46
    base = latlon_vec(cam["look_lat"], cam["look_lon"], 1.01)
    north_pt = latlon_vec(min(89, cam["look_lat"] + 6), cam["look_lon"], 1.01)
    b_scr = globe.project(base, pos, right, up, fwd, fov)
    n_scr = globe.project(north_pt, pos, right, up, fwd, fov)
    ang = -math.pi / 2
    if b_scr and n_scr:
        ang = math.atan2(n_scr[1] - b_scr[1], n_scr[0] - b_scr[0])
    d.ellipse([cxp - r, cyp - r, cxp + r, cyp + r], fill=(10, 14, 20, 170),
              outline=(255, 255, 255, 160), width=3)
    tip = (cxp + (r - 8) * math.cos(ang), cyp + (r - 8) * math.sin(ang))
    perp = ang + math.pi / 2
    d.polygon([tip,
               (cxp + 11 * math.cos(perp), cyp + 11 * math.sin(perp)),
               (cxp - 11 * math.cos(perp), cyp - 11 * math.sin(perp))],
              fill=(255, 214, 64, 255))
    nf = font(30)
    d.text((cxp - d.textlength("N", font=nf) / 2, cyp + 8), "N", font=nf,
           fill=(255, 255, 255, 255))
    note = sb.get("credit") or ("Earth imagery: NASA Earth Observatory" if globe.satellite else "stylised 3D map")
    d.text((W - d.textlength(note, font=nf) - 30, H - 52), note, font=nf,
           fill=(255, 255, 255, 150))

    # end card
    end = sb.get("endcard", [])
    remain = sb["duration"] - t
    if end and remain < 4.0:
        a = ease((4.0 - remain) / 0.8)
        frame.alpha_composite(Image.new("RGBA", (W, H),
                                        (8, 10, 14, int(196 * a))))
        d = ImageDraw.Draw(frame, "RGBA")
        y = H * 0.34
        for i, ln in enumerate(end):
            f = font(72 if i == 0 else 48)
            tw = d.textlength(ln, font=f)
            d.text(((W - tw) / 2, y), ln, font=f,
                   fill=(255, 214, 64, 255) if i == 0 else (255, 255, 255, 255))
            y += 104 if i == 0 else 72
    return frame.convert("RGB")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    scale = 0.8
    for a in sys.argv[1:]:
        if a.startswith("--scale="):
            scale = float(a.split("=", 1)[1])
    if len(args) != 2:
        print(__doc__)
        return 2
    sb = json.load(open(args[0]))
    out = args[1]
    total = sum(s["dur"] for s in sb["scenes"])
    for s in sb["scenes"]:
        s["dur"] *= sb["duration"] / total
    W, H = (1920, 1080) if sb.get("landscape") else (1080, 1920)
    t0 = time.time()
    globe = Globe(sb, W, H, scale=scale)
    print(f"texture built {time.time() - t0:.1f}s", flush=True)
    frames = int(sb["duration"] * FPS)
    with tempfile.TemporaryDirectory() as td:
        for i in range(frames):
            render_frame(globe, i / FPS).save(
                os.path.join(td, f"f{i:05d}.jpg"), quality=90)
            if i % (FPS * 5) == 0:
                el = time.time() - t0
                print(f"frame {i}/{frames} elapsed {el:.0f}s "
                      f"eta {el / max(1, i) * (frames - i):.0f}s", flush=True)
        audio = sb.get("audio")
        cmd = ["ffmpeg", "-nostdin", "-y", "-framerate", str(FPS),
               "-i", os.path.join(td, "f%05d.jpg")]
        if audio and os.path.exists(audio):
            cmd += ["-i", audio]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        cmd += ["-t", str(sb["duration"]), "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest",
                out]
        subprocess.run(cmd, check=True, timeout=1800)
    print(f"done {out} {W}x{H} {sb['duration']}s "
          f"render {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
