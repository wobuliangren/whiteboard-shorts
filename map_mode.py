#!/usr/bin/env python3
"""Map mode for the whiteboard renderer — original code, no third-party assets.

Storyboard JSON in, animated map video out. Vertical 1080x1920 (Shorts) or
landscape 1920x1080 (long-form opening insert) from the same storyboard.

What it does (all drawn in code with Pillow, muxed with ffmpeg):
  - stylised landmass with a soft extruded shadow (2.5D relief feel)
  - region polygons that change colour on cue (territory / trade zones)
  - camera push-in / pull-back / pan between per-scene keyframes (eased)
  - animated dashed routes with a moving marker (caravan / army / voyage)
  - place pins + labels that pop in when their scene arrives
  - hook text from frame 0, karaoke-style subtitle band, end card

Storyboard fields:
  hook        big text shown from the first frame (<=3 words works best)
  duration    total seconds (scene durations are normalised to it)
  audio       narration wav (optional; silent track if absent)
  landscape   true -> 1920x1080, false/absent -> 1080x1920
  endcard     list of lines shown over the last seconds
  land        polygon [[x,y],...] in 0..100 map coords (y grows southward)
  regions     [{name, polygon, color, active_color, scene}]  scene = index
              from which the region takes active_color (colour change cue)
  river       optional polyline [[x,y],...]
  routes      [{points, color, scene, label}] drawn progressively during
              their scene, marker travels the path
  places      [{name, x, y, scene, dx, dy}] pins appearing from scene on
  scenes      [{dur, subtitle, camera:{cx, cy, zoom}}]  zoom 1 = whole map
              width visible; 2 = half width visible, centred on cx,cy

Usage: python3 map_mode.py storyboard.json out.mp4
Requires Python 3, Pillow, ffmpeg. Font: Noto Sans Bold (SIL OFL 1.1).
"""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
MAP_W = 2400          # off-screen map canvas (square, 0..100 coords)
FPS = 24

SEA_TOP, SEA_BOT = (24, 62, 96), (10, 34, 58)
LAND = (222, 199, 152)
LAND_EDGE = (120, 92, 52)
INK = (26, 22, 16)


def font(size):
    return ImageFont.truetype(FONT_PATH, size)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def hexcol(s, alpha=255):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def mp(x, y):
    """Map coords 0..100 -> canvas pixels."""
    return x / 100 * MAP_W, y / 100 * MAP_W


def build_base(sb):
    """Static map: sea gradient, extruded land, base regions, river, dunes."""
    img = Image.new("RGB", (MAP_W, MAP_W), SEA_BOT)
    d = ImageDraw.Draw(img)
    for i in range(MAP_W):  # sea gradient
        t = i / MAP_W
        d.line([(0, i), (MAP_W, i)],
               fill=tuple(int(lerp(SEA_TOP[c], SEA_BOT[c], t)) for c in range(3)))
    # faint latitude graticule
    for g in range(10, 100, 10):
        x, _ = mp(g, 0); _, y = mp(0, g)
        d.line([(x, 0), (x, MAP_W)], fill=(255, 255, 255), width=1)
        d.line([(0, y), (MAP_W, y)], fill=(255, 255, 255), width=1)
    img = Image.blend(img, Image.new("RGB", img.size, SEA_BOT), 0.0)
    land = [mp(x, y) for x, y in sb["land"]]
    # extrusion: stacked offset silhouettes give the raised-relief edge
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for off in range(26, 0, -2):
        sd.polygon([(x, y + off) for x, y in land], fill=(8, 26, 40, 90))
    img.paste(Image.alpha_composite(img.convert("RGBA"),
                                    shadow.filter(ImageFilter.GaussianBlur(6))).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon(land, fill=LAND + (255,), outline=LAND_EDGE + (255,), width=5)
    for r in sb.get("regions", []):
        poly = [mp(x, y) for x, y in r["polygon"]]
        d.polygon(poly, fill=hexcol(r["color"], 235))
    # dune speckles inside land (deterministic pseudo-random)
    import random
    rng = random.Random(7)
    land_mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(land_mask).polygon(land, fill=255)
    px = land_mask.load()
    for _ in range(2600):
        x, y = rng.uniform(0, MAP_W), rng.uniform(0, MAP_W * 0.62)
        if px[int(x), int(y)]:
            w = rng.uniform(14, 42)
            d.arc([x - w, y - w * 0.32, x + w, y + w * 0.32], 200, 340,
                  fill=(176, 140, 84, 120), width=3)
    if sb.get("river"):
        raw = [mp(x, y) for x, y in sb["river"]]
        pts = []
        for i in range(len(raw) - 1):  # Catmull-Rom smoothing
            p0 = raw[max(0, i - 1)]; p1, p2 = raw[i], raw[i + 1]
            p3 = raw[min(len(raw) - 1, i + 2)]
            for j in range(24):
                u = j / 24; u2, u3 = u * u, u * u * u
                pts.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * u +
                    (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * u2 +
                    (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * u3) for c in (0, 1)))
        pts.append(raw[-1])
        d.line(pts, fill=(52, 116, 168, 255), width=13, joint="curve")
        d.line(pts, fill=(96, 160, 205, 255), width=6, joint="curve")
    return img


def build_region_layer(sb, region):
    """Transparent overlay of one region in its active colour."""
    layer = Image.new("RGBA", (MAP_W, MAP_W), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    poly = [mp(x, y) for x, y in region["polygon"]]
    d.polygon(poly, fill=hexcol(region["active_color"], 214),
              outline=(255, 255, 255, 220), width=4)
    return layer


def scene_at(sb, t):
    acc = 0.0
    for i, s in enumerate(sb["scenes"]):
        if t < acc + s["dur"] or i == len(sb["scenes"]) - 1:
            return i, t - acc
        acc += s["dur"]
    return len(sb["scenes"]) - 1, 0.0


def camera_at(sb, t):
    """Interpolate camera keyframes; each scene eases from prev to its own."""
    idx, local = scene_at(sb, t)
    cur = sb["scenes"][idx].get("camera", {"cx": 50, "cy": 50, "zoom": 1})
    if idx == 0:
        return cur["cx"], cur["cy"], cur["zoom"]
    prev = sb["scenes"][idx - 1].get("camera", {"cx": 50, "cy": 50, "zoom": 1})
    k = ease(min(1.0, local / max(0.01, sb["scenes"][idx]["dur"] * 0.85)))
    return (lerp(prev["cx"], cur["cx"], k), lerp(prev["cy"], cur["cy"], k),
            lerp(prev["zoom"], cur["zoom"], k))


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


def render_frame(sb, base, layers, t, W, H):
    idx, local = scene_at(sb, t)
    scene = sb["scenes"][idx]
    cx, cy, zoom = camera_at(sb, t)
    # visible window in map coords: width = 100/zoom, height by aspect
    vw = 100.0 / zoom
    vh = vw * H / W
    if vh > 100:  # landscape: fit height, widen
        vh = 100.0 / zoom
        vw = vh * W / H
    x0 = max(0.0, min(100 - vw, cx - vw / 2)) if vw < 100 else (100 - vw) / 2
    y0 = max(0.0, min(100 - vh, cy - vh / 2)) if vh < 100 else (100 - vh) / 2
    box = (int(x0 / 100 * MAP_W), int(y0 / 100 * MAP_W),
           int((x0 + vw) / 100 * MAP_W), int((y0 + vh) / 100 * MAP_W))
    def crop_pad(im):
        # box may extend past the canvas when zoomed out; pad with sea colour
        out = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]),
                        SEA_BOT + (255,) if im.mode != "RGBA" else (0, 0, 0, 0))
        ix0, iy0 = max(0, box[0]), max(0, box[1])
        ix1, iy1 = min(MAP_W, box[2]), min(MAP_W, box[3])
        if ix1 > ix0 and iy1 > iy0:
            out.paste(im.crop((ix0, iy0, ix1, iy1)), (ix0 - box[0], iy0 - box[1]))
        return out.resize((W, H), Image.LANCZOS)
    frame = crop_pad(base)
    # region colour changes: fade active colour in during its cue scene
    for r, layer in zip(sb.get("regions", []), layers):
        cue = r.get("scene", 0)
        if idx < cue:
            continue
        a = 1.0 if idx > cue else ease(local / max(0.01, scene["dur"] * 0.6))
        if a <= 0:
            continue
        ov = crop_pad(layer)
        if a < 1.0:
            ov.putalpha(ov.getchannel("A").point(lambda v: int(v * a)))
        frame.alpha_composite(ov)
    d = ImageDraw.Draw(frame, "RGBA")

    def sp(x, y):  # map coords -> screen
        return (x - x0) / vw * W, (y - y0) / vh * H

    # routes: dashed line draws during cue scene, marker travels it
    for r in sb.get("routes", []):
        cue = r.get("scene", 0)
        if idx < cue:
            continue
        prog = 1.0 if idx > cue else ease(local / max(0.01, scene["dur"] * 0.9))
        pts = [sp(x, y) for x, y in r["points"]]
        # resample polyline by arc length
        segs, total = [], 0.0
        for a, b in zip(pts, pts[1:]):
            ln = math.hypot(b[0] - a[0], b[1] - a[1]); segs.append(ln); total += ln
        target, drawn = total * prog, 0.0
        col = hexcol(r["color"])
        for (a, b), ln in zip(zip(pts, pts[1:]), segs):
            if drawn >= target:
                break
            take = min(ln, target - drawn)
            end = (a[0] + (b[0] - a[0]) * take / ln, a[1] + (b[1] - a[1]) * take / ln) if ln else a
            # dashed: 26px on, 16px off along the segment
            steps = max(1, int(take // 42))
            for s_i in range(steps + 1):
                s0 = s_i * 42 / max(1.0, take); s1 = min(1.0, (s_i * 42 + 26) / max(1.0, take))
                if s0 >= 1:
                    break
                p0 = (lerp(a[0], end[0], s0), lerp(a[1], end[1], s0))
                p1 = (lerp(a[0], end[0], s1), lerp(a[1], end[1], s1))
                d.line([p0, p1], fill=(255, 255, 255, 235), width=13)
                d.line([p0, p1], fill=col, width=8)
            drawn += take
            if take < ln:  # marker at the drawing head
                d.ellipse([end[0] - 17, end[1] - 17, end[0] + 17, end[1] + 17],
                          fill=col, outline=(255, 255, 255, 255), width=5)
        if prog >= 1.0 and pts:
            e = pts[-1]
            pulse = 20 + 6 * math.sin(t * 3.2)
            d.ellipse([e[0] - pulse, e[1] - pulse, e[0] + pulse, e[1] + pulse],
                      outline=col, width=5)

    # place pins + labels
    lf = font(44 if W < H else 40)
    for p in sb.get("places", []):
        if idx < p.get("scene", 0):
            continue
        x, y = sp(p["x"], p["y"])
        if not (-80 < x < W + 80 and -80 < y < H + 80):
            continue
        if p.get("pin", True):
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(196, 48, 42, 255),
                      outline=(255, 255, 255, 255), width=5)
        label = p["name"]
        tw = d.textlength(label, font=lf)
        lx = x + p.get("dx", 24); ly = y + p.get("dy", -30)
        lx = max(10, min(W - tw - 30, lx))
        d.rounded_rectangle([lx - 12, ly - 8, lx + tw + 12, ly + 58], 14,
                            fill=(16, 20, 26, 205))
        d.text((lx, ly), label, font=lf, fill=(255, 244, 214, 255))

    # hook from frame 0, fades after scene 0
    hook = sb.get("hook", "")
    if hook and (idx == 0 or local < 0.6):
        a = 255 if idx == 0 else int(255 * (1 - local / 0.6))
        hf = font(96 if W < H else 84)
        lines = wrap(d, hook, hf, W - 120)
        y = 70 if W < H else 46
        for ln in lines:
            tw = d.textlength(ln, font=hf)
            d.rounded_rectangle([(W - tw) / 2 - 26, y - 14, (W + tw) / 2 + 26, y + 122],
                                22, fill=(150, 30, 24, int(a * 0.92)))
            d.text(((W - tw) / 2, y), ln, font=hf, fill=(255, 255, 255, a))
            y += 128

    # subtitle band with word-by-word highlight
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
                      (255, 255, 255, 255) if wi < spoken else (168, 176, 188, 255)
                d.text((x, y), w, font=sf, fill=col)
                x += d.textlength(w + " ", font=sf)
                wi += 1
            y += 74

    # compass rose + honesty note
    cxp, cyp, r = W - 92, 104 if W < H else 92, 46
    d.ellipse([cxp - r, cyp - r, cxp + r, cyp + r], fill=(10, 14, 20, 170),
              outline=(255, 255, 255, 160), width=3)
    d.polygon([(cxp, cyp - r + 8), (cxp - 11, cyp + 6), (cxp + 11, cyp + 6)],
              fill=(255, 214, 64, 255))
    nf = font(30)
    d.text((cxp - d.textlength("N", font=nf) / 2, cyp + 8), "N", font=nf,
           fill=(255, 255, 255, 255))
    note = "stylised map"
    d.text((W - d.textlength(note, font=nf) - 30, H - 52), note, font=nf,
           fill=(255, 255, 255, 150))

    # end card over the final seconds
    end = sb.get("endcard", [])
    remain = sb["duration"] - t
    if end and remain < 4.0:
        a = ease((4.0 - remain) / 0.8)
        overlay = Image.new("RGBA", (W, H), (8, 10, 14, int(196 * a)))
        frame.alpha_composite(overlay)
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
    if len(sys.argv) != 3:
        print(__doc__); return 2
    sb = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    total = sum(s["dur"] for s in sb["scenes"])
    scale = sb["duration"] / total
    for s in sb["scenes"]:
        s["dur"] *= scale
    W, H = (1920, 1080) if sb.get("landscape") else (1080, 1920)
    base = build_base(sb)
    layers = [build_region_layer(sb, r) for r in sb.get("regions", [])]
    frames = int(sb["duration"] * FPS)
    with tempfile.TemporaryDirectory() as td:
        for i in range(frames):
            render_frame(sb, base, layers, i / FPS, W, H).save(
                os.path.join(td, f"f{i:05d}.jpg"), quality=90)
            if i % (FPS * 10) == 0:
                print(f"frame {i}/{frames}", flush=True)
        audio = sb.get("audio")
        cmd = ["ffmpeg", "-nostdin", "-y", "-framerate", str(FPS),
               "-i", os.path.join(td, "f%05d.jpg")]
        if audio and os.path.exists(audio):
            cmd += ["-i", audio]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        cmd += ["-t", str(sb["duration"]), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "19", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
                "-ar", "48000", "-shortest", out]
        subprocess.run(cmd, check=True)
    print(f"done {out} {W}x{H} {sb['duration']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
