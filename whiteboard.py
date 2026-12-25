#!/usr/bin/env python3
"""Whiteboard Shorts renderer V4 — original code, GPL-3.0.
Storyboard (JSON) -> 1080x1920 vertical Shorts, or 1920x1080 landscape
long-form mode ("landscape": true, chapter title cards per scene).
Same storyboard, switchable visual styles (themes). Add a theme = add one dict.
V4 colour: solid multi-colour fills per element role (skin/shirt/roof/leaf/
fur...) resolved through each theme's palette, sky gradient + parallax depth
layers, animated people (walk/wave/row/breathing sleep), scene transitions
("transition": "page" | "wipe" | "pan").
Fonts: Noto Sans Bold (SIL OFL 1.1) / DejaVu Sans Bold (free license), system fonts.
No third-party code or stroke data; all drawing is parametric (math + PIL).
"""
import functools, json, math, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elements import ELEMENTS
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
_FONT_CANDIDATES = ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf"]
FONT_BOLD = next((f for f in _FONT_CANDIDATES if os.path.exists(f)), None)

THEMES = {
    "whiteboard": dict(bg=(250,247,240), ink=(28,32,40), accent=(200,40,40),
        accent2=(25,90,200), faint=(170,175,185), sub_bg=(20,28,48), sub_fg=(255,255,255),
        hook_fg=(200,40,40), fill=(225,238,250), grid=None),
    "blackboard": dict(bg=(34,52,44), ink=(245,245,238), accent=(255,210,90),
        accent2=(140,220,255), faint=(120,150,135), sub_bg=(18,30,25), sub_fg=(255,255,245),
        hook_fg=(255,210,90), fill=(52,78,66), grid=None),
    "kraft": dict(bg=(196,158,110), ink=(62,42,24), accent=(150,40,30),
        accent2=(40,80,110), faint=(160,128,88), sub_bg=(74,52,30), sub_fg=(255,244,220),
        hook_fg=(150,40,30), fill=(214,182,138), grid=None),
    "neon": dict(bg=(10,12,28), ink=(220,235,255), accent=(255,90,180),
        accent2=(60,220,255), faint=(70,85,130), sub_bg=(22,28,58), sub_fg=(235,245,255),
        hook_fg=(255,90,180), fill=(24,34,72), grid=None),
    "blueprint": dict(bg=(24,64,120), ink=(240,248,255), accent=(255,200,80),
        accent2=(150,220,255), faint=(90,140,190), sub_bg=(14,44,86), sub_fg=(255,255,255),
        hook_fg=(255,200,80), fill=(36,86,150), grid=(48,96,160)),
    "watercolor": dict(bg=(248,244,236), ink=(52,58,72), accent=(205,92,92),
        accent2=(84,138,180), faint=(178,188,196), sub_bg=(52,64,84), sub_fg=(255,252,246),
        hook_fg=(185,70,80), fill=(196,222,238), grid=None, style="watercolor"),
    "pixel": dict(bg=(24,26,48), ink=(240,244,255), accent=(255,205,70),
        accent2=(90,220,200), faint=(110,120,170), sub_bg=(14,16,36), sub_fg=(255,255,255),
        hook_fg=(255,205,70), fill=(52,72,140), grid=None, style="pixel"),
    "flat": dict(bg=(255,246,230), ink=(34,40,54), accent=(238,92,66),
        accent2=(28,150,160), faint=(190,196,205), sub_bg=(34,40,54), sub_fg=(255,255,255),
        hook_fg=(238,92,66), fill=(150,220,205), grid=None, style="flat"),
}


# V4 solid-colour palettes: element fill roles -> RGB per theme. Light themes
# get full cartoon colour; dark themes keep colour but muted for the board.
_PAL_LIGHT = dict(skin=(255,205,165), hair=(70,45,30), shirt=(52,120,210),
    pants=(58,64,92), wall=(252,224,178), roof=(198,72,58), wood=(150,102,62),
    window=(255,226,130), hull=(176,96,58), sail=(255,250,238), sail2=(255,214,120),
    accent_fill=(220,60,60), trunk=(122,84,50), leaf=(74,168,84), leaf2=(52,140,70),
    sun_fill=(255,205,64), moon_fill=(250,232,170), star_fill=(255,205,64),
    mountain=(116,138,172), snow=(250,252,255), sea=(64,150,220),
    fur_cat=(244,150,64), fur_dog=(196,138,84), fur_dog2=(150,96,56),
    bird=(84,156,232), bird2=(52,112,196), beak=(250,170,50),
    fish_fill=(64,186,196), fish2=(36,140,160), page=(255,250,235),
    book=(198,72,58), clock_face=(255,246,220), pillow=(255,252,246),
    blanket=(92,140,220), curtain=(120,170,225), earth_sea=(52,128,214),
    earth_land=(92,184,104), sky_top=(168,216,250), sky_bot=(250,247,240),
    hill_far=(168,196,222), hill_mid=(128,186,140), ground=(150,205,140))
_PAL_DARK = dict(skin=(238,190,150), hair=(40,30,24), shirt=(70,130,190),
    pants=(70,76,104), wall=(214,186,140), roof=(168,74,62), wood=(140,98,62),
    window=(255,214,110), hull=(156,92,58), sail=(240,236,220), sail2=(232,196,120),
    accent_fill=(232,96,84), trunk=(110,78,48), leaf=(70,150,86), leaf2=(52,124,70),
    sun_fill=(255,205,80), moon_fill=(246,230,170), star_fill=(255,210,90),
    mountain=(96,116,150), snow=(238,244,252), sea=(56,128,196),
    fur_cat=(232,142,64), fur_dog=(186,130,82), fur_dog2=(140,92,56),
    bird=(84,150,220), bird2=(56,108,184), beak=(246,168,56),
    fish_fill=(60,176,188), fish2=(36,132,152), page=(246,240,224),
    book=(186,76,64), clock_face=(248,240,218), pillow=(246,242,234),
    blanket=(84,128,204), curtain=(110,160,214), earth_sea=(46,116,196),
    earth_land=(82,168,96), sky_top=(16,24,52), sky_bot=(34,52,44),
    hill_far=(52,76,96), hill_mid=(48,96,74), ground=(56,110,78))
_PAL_KRAFT = dict(_PAL_LIGHT, sky_top=(222,186,138), sky_bot=(196,158,110),
    wall=(246,222,186), leaf=(96,150,74), sea=(84,140,180), earth_sea=(70,128,186))
_PAL_NEON = dict(_PAL_DARK, sky_top=(8,10,34), sky_bot=(26,16,52),
    shirt=(255,90,180), leaf=(40,220,160), sea=(40,160,255), earth_sea=(30,110,230),
    fur_cat=(255,150,80), roof=(255,90,120))
_PAL_BLUE = dict(_PAL_DARK, sky_top=(18,52,104), sky_bot=(24,64,120),
    wall=(200,220,246), roof=(255,200,80), leaf=(90,210,190), sea=(90,190,255),
    earth_sea=(70,150,240), hill_far=(44,88,150), hill_mid=(52,110,170), ground=(60,130,190))
_PAL_WC = dict(_PAL_LIGHT, shirt=(120,160,205), roof=(205,110,96), leaf=(120,186,130),
    sea=(130,186,224), earth_sea=(110,170,220), sky_top=(196,226,246))
_PAL_PIXEL = dict(_PAL_DARK, sky_top=(24,26,64), sky_bot=(24,26,48),
    shirt=(90,220,200), roof=(255,205,70), leaf=(80,220,120), sea=(70,170,255))
_PAL_FLAT = dict(_PAL_LIGHT, shirt=(238,92,66), pants=(28,150,160), roof=(34,40,54),
    leaf=(46,196,140), sea=(64,190,220), sky_top=(150,220,205), sky_bot=(255,246,230))
for _name, _pal in [("whiteboard", _PAL_LIGHT), ("blackboard", _PAL_DARK),
                    ("kraft", _PAL_KRAFT), ("neon", _PAL_NEON),
                    ("blueprint", _PAL_BLUE), ("watercolor", _PAL_WC),
                    ("pixel", _PAL_PIXEL), ("flat", _PAL_FLAT)]:
    THEMES[_name]["palette"] = _pal

def pal(th, role):
    return th.get("palette", _PAL_LIGHT).get(role, th["fill"])

@functools.lru_cache(maxsize=64)
def font(size):
    if FONT_BOLD: return ImageFont.truetype(FONT_BOLD, size)
    return ImageFont.load_default(size)
def ease(x): x = max(0.0, min(1.0, x)); return x*x*(3-2*x)
def lerp(a, b, t): return a + (b-a)*t

def arc_pts(cx, cy, rx, ry, a0, a1, n=140):
    return [(cx+rx*math.cos(a0+(a1-a0)*i/n), cy+ry*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]

PEN_TIP = [None]
def _wobble(pts, amp=1.15, seed=0):
    out=[]; acc=0.0
    for i,(x,y) in enumerate(pts):
        if i: acc+=math.dist(pts[i-1],pts[i])
        if i in (0,len(pts)-1): out.append((x,y)); continue
        dx,dy=pts[i+1][0]-pts[i-1][0],pts[i+1][1]-pts[i-1][1]
        n=math.hypot(dx,dy) or 1
        off=amp*math.sin(acc/46.0+seed)+amp*0.45*math.sin(acc/17.0+seed*2)
        out.append((x-dy/n*off,y+dx/n*off))
    return out

def draw_stroke(d, pts, color, width, frac, wobble=True):
    """Hand-drawn feel: reveal polyline progressively, natural wobble, width taper at tip.
    Records the current pen tip in PEN_TIP for the hand/pen follower."""
    if frac <= 0 or len(pts) < 2: return
    if wobble and len(pts)>4: pts=_wobble(pts, seed=(pts[0][0]+pts[0][1])%7)
    total = sum(math.dist(pts[i], pts[i+1]) for i in range(len(pts)-1))
    budget, acc = total*frac, 0.0
    for i in range(len(pts)-1):
        seg = math.dist(pts[i], pts[i+1])
        if acc + seg <= budget:
            d.line([pts[i], pts[i+1]], fill=color, width=width)
            d.ellipse([pts[i][0]-width/2, pts[i][1]-width/2, pts[i][0]+width/2, pts[i][1]+width/2], fill=color)
            acc += seg
        else:
            t = (budget-acc)/seg if seg else 0
            tip = (lerp(pts[i][0], pts[i+1][0], t), lerp(pts[i][1], pts[i+1][1], t))
            d.line([pts[i], tip], fill=color, width=max(3, int(width*0.8)))
            r = width*0.62
            d.ellipse([tip[0]-r, tip[1]-r, tip[0]+r, tip[1]+r], fill=color)
            if frac < 1: PEN_TIP[0]=tip
            return

def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur+" "+w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def _rand01(i):
    x = math.sin(i * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)

def draw_background(d, th, sb, t):
    """Scene layers behind the subject (V4 depth): sky gradient, far mountain
    silhouette + mid hills parallax slow-drifting, solid sea/ground foreground,
    plus stars/clouds. Storyboard: "background": ["depth", "stars", ...].
    All slow motion only, never jitter."""
    kinds = sb.get("background") or []
    if isinstance(kinds, str): kinds = [kinds]
    faint = th["faint"]
    if "depth" in kinds or "gradient" in kinds:
        top, bot = pal(th, "sky_top"), pal(th, "sky_bot")
        bands = 48
        for i in range(bands):                      # vertical sky gradient
            c = tuple(int(lerp(top[k], bot[k], i / (bands - 1))) for k in range(3))
            d.rectangle([0, H * i / bands, W, H * (i + 1) / bands + 1], fill=c)
        if th["grid"]:
            for x in range(0, W, 60): d.line([(x, 0), (x, H)], fill=th["grid"], width=1)
            for y in range(0, H, 60): d.line([(0, y), (W, y)], fill=th["grid"], width=1)
    if "depth" in kinds:
        off = 26 * math.sin(t * 0.05)               # far mountains, slowest drift
        base = H * 0.66
        pts = [(-60, base)]
        for i, fx in enumerate([0.02, 0.16, 0.3, 0.46, 0.6, 0.76, 0.9, 1.04]):
            peak = base - H * (0.16 if i % 2 else 0.09)
            pts.append((W * fx + off, peak))
            pts.append((W * (fx + 0.07) + off, base - H * 0.03))
        pts.append((W + 60, base))
        d.polygon(pts, fill=pal(th, "hill_far") + (150,))
        off2 = 44 * math.sin(t * 0.08 + 1.3)        # mid hills, faster drift
        pts = [(-60, H * 0.78)]
        for i in range(9):
            x = -60 + (W + 120) * i / 8 + off2 * (1 if i % 2 else -0.4)
            pts.append((x, H * (0.70 if i % 2 else 0.76)))
        pts += [(W + 60, H * 0.78), (W + 60, H), (-60, H)]
        d.polygon(pts, fill=pal(th, "hill_mid") + (120,))
    if "stars" in kinds:
        for i in range(70):
            x, y = _rand01(i) * W, H * 0.11 + _rand01(i + 100) * H * 0.6
            tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 1.6 + i * 1.7))
            r = (2.5 + 3.5 * _rand01(i + 200)) * tw
            a = int(150 * tw)
            d.ellipse([x - r, y - r, x + r, y + r], fill=faint + (a,))
            if i % 9 == 0:
                d.line([(x - r * 3, y), (x + r * 3, y)], fill=faint + (a // 2,), width=3)
                d.line([(x, y - r * 3), (x, y + r * 3)], fill=faint + (a // 2,), width=3)
    if "clouds" in kinds:
        for i, (cy, sc, sp) in enumerate([(0.17, 1.0, 7), (0.27, 0.7, 11), (0.13, 0.55, 5)]):
            cx = ((_rand01(i + 300) * (W + 320) + t * sp) % (W + 420)) - 210
            for ox, oy, r in [(-90, 10, 62), (0, -22, 84), (95, 8, 66), (0, 26, 78)]:
                d.ellipse([cx + (ox - r) * sc, H * cy + (oy - r * 0.62) * sc,
                           cx + (ox + r) * sc, H * cy + (oy + r * 0.62) * sc],
                          fill=(255, 255, 255, 70), outline=faint + (110,), width=6)
    if "sea" in kinds:
        y_sea = H * 0.677
        d.rectangle([0, y_sea, W, H], fill=pal(th, "sea") + (235,))   # solid sea
        for row in range(4):
            y0 = y_sea + row * H * 0.032
            pts = [(x, y0 + 13 * math.sin(x / 95.0 + t * 0.9 + row * 1.4))
                   for x in range(-20, W + 21, 28)]
            d.line(pts, fill=(255, 255, 255, 110 - row * 18), width=7)
    if "ground" in kinds:
        gy = H * 0.756
        d.rectangle([0, gy, W, H], fill=pal(th, "ground") + (235,))  # solid ground
        d.line([(30, gy), (W - 30, gy)], fill=faint + (170,), width=7)
        for i in range(26):
            x = 50 + _rand01(i + 400) * (W - 100)
            sway = 5 * math.sin(t * 1.1 + i)
            d.line([(x, gy), (x - 7 + sway, gy - 30)], fill=faint + (140,), width=5)
            d.line([(x + 12, gy), (x + 17 + sway, gy - 24)], fill=faint + (140,), width=5)

def _ease_out_back(x):
    x = max(0.0, min(1.0, x)); c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

def draw_subtitle(d, th, sub, local, band_bg=None, fg=None, hi=None, fsize=64):
    """Subtitle band with karaoke word highlight following narration progress.
    local = 0..1 progress through the current scene."""
    if not sub: return 0
    sf = font(fsize)
    lines = wrap(d, sub, sf, W - 170)
    while len(lines) > 3 and sf.size > 42:
        sf = font(sf.size - 6); lines = wrap(d, sub, sf, W - 170)
    lh = int(sf.size * 1.28)
    band_h = 104 + len(lines) * lh
    band_y = H - band_h - 46
    fade = ease(min(1.0, local * 6))          # scene transition fade-in
    bg = band_bg or (th["sub_bg"] + (255,))
    d.rounded_rectangle([36, band_y, W - 36, H - 46], radius=34,
                        fill=bg[:3] + (int(bg[3] * (0.35 + 0.65 * fade)),))
    words_total = max(1, len(sub.split()))
    spoken = local * words_total              # current word index (float)
    fg = fg or th["sub_fg"]; hi = hi or (255, 205, 60)
    ty = band_y + 38; wi = 0
    space = d.textlength(" ", font=sf)
    for ln in lines:
        ws = ln.split()
        widths = [d.textlength(w, font=sf) for w in ws]
        x = (W - (sum(widths) + space * (len(ws) - 1))) / 2
        for w, ww in zip(ws, widths):
            if wi < spoken - 0.5: col = fg                       # already spoken
            elif wi < spoken + 0.5: col = hi                     # being spoken
            else: col = tuple(int(c * 0.62) for c in fg)         # upcoming, dimmed
            a = int(255 * (0.45 + 0.55 * fade))
            d.text((x, ty), w, font=sf, fill=col + (a,))
            x += ww + space; wi += 1
        ty += lh
    return band_y

def draw_hook(d, th, hook, t):
    """Hook words pop in staggered over the first ~1s (visible from frame 0),
    then a hand-drawn underline sweeps under the hook."""
    hf = font(118)
    while d.textlength(hook, font=hf) > W - 90: hf = font(hf.size - 6)
    words = hook.split(); space = d.textlength(" ", font=hf)
    widths = [d.textlength(w, font=hf) for w in words]
    x = (W - (sum(widths) + space * (len(words) - 1))) / 2
    for i, (w, ww) in enumerate(zip(words, widths)):
        p = ease((t - i * 0.16) / 0.45)
        dy = int((1 - p) * -26)
        a = int(90 + 165 * p)
        d.text((x, 56 + dy), w, font=hf, fill=th["hook_fg"] + (a,))
        x += ww + space
    total_w = sum(widths) + space * (len(words) - 1)
    ux = (W - total_w) / 2
    draw_stroke(d, [(ux, 56 + hf.size + 26), (ux + total_w, 56 + hf.size + 26)],
                th["accent2"] + (230,), 9, ease((t - 0.55) / 0.7))

def draw_earth(d, th, sb, t, scenes):
    cx, cy, R = W//2, 900, 400          # subject: earth diameter 800 + bulge 1000 wide = 93% of width
    # earth fill + outline drawn in first 1.2s, then stays (cumulative)
    fill_a = int(255*ease(min(1, t/1.0)))
    d.ellipse([cx-R, cy-R, cx+R, cy+R], fill=pal(th, "earth_sea")+(fill_a,))
    draw_stroke(d, arc_pts(cx, cy, R, R, -math.pi/2, 1.5*math.pi), th["ink"], 11, ease(min(1, t/1.4)))
    # latitude / longitude guides accumulate
    if t > 1.2: draw_stroke(d, arc_pts(cx, cy+90, R*0.97, R*0.34, 0, math.pi), th["faint"], 5, ease((t-1.2)/1.2))
    if t > 2.0: draw_stroke(d, arc_pts(cx, cy, R*0.42, R, -math.pi/2, 1.5*math.pi), th["faint"], 5, ease((t-2.0)/1.4))
    # continents hint: two blobs
    if t > 3.0:
        for (bx, by, br) in [(cx-170, cy-150, 95), (cx+150, cy+170, 80)]:
            pts = [(bx+br*math.cos(a)*(1+0.25*math.sin(3*a)), by+br*0.8*math.sin(a)) for a in [i*0.15 for i in range(43)]]
            d.polygon(pts, fill=pal(th, "earth_land")+(int(255*ease((t-3.0)/1.6)),))
            draw_stroke(d, pts, th["accent2"], 7, ease((t-3.0)/1.6))

    # moon (scene>=1) top-right, cumulative
    moon_t = [s["dur"] for s in scenes]
    t_moon = sum(moon_t[:1])
    if t > t_moon:
        mx, my, mr = 880, 330 + 6 * math.sin(t * 0.8), 105
        p = ease((t-t_moon)/1.2)
        d.ellipse([mx-mr, my-mr, mx+mr, my+mr], fill=pal(th, "moon_fill")+(int(255*p),))
        draw_stroke(d, arc_pts(mx, my, mr, mr, -math.pi/2, 1.5*math.pi), th["ink"], 9, p)
        for (ox, oy, orr) in [(-30,-20,20),(35,30,15),(10,-48,12)]:
            draw_stroke(d, arc_pts(mx+ox, my+oy, orr, orr, 0, 2*math.pi, 40), th["faint"], 4, p)
        lf = font(52)
        d.text((mx-d.textlength("Moon", font=lf)/2, my+mr+14), "Moon", font=lf, fill=th["ink"])
        # gravity arrows moon -> earth
        if t > t_moon+1.4:
            ap = ease((t-t_moon-1.4)/1.0)
            for k in range(3):
                sx, sy = mx-120-k*8, my+70+k*95
                ex, ey = cx+300-k*40, cy-330+k*150
                ex, ey = lerp(sx, ex, ap), lerp(sy, ey, ap)
                d.line([(sx, sy), (ex, ey)], fill=th["accent"], width=8)
                ang = math.atan2(ey-sy, ex-sx)
                for da in (2.6, -2.6):
                    d.line([(ex, ey), (ex+34*math.cos(ang+da), ey+34*math.sin(ang+da))], fill=th["accent"], width=8)

    # ocean bulges: near side scene>=1 late, far side scene>=2, full ellipse scene>=3
    t_near = sum(moon_t[:1]) + 3.2
    t_far = sum(moon_t[:2]) + 3.0
    t_full = sum(moon_t[:3])
    if t > t_full:  # translucent ocean-bulge band under the outline
        d.ellipse([cx-500, cy-300, cx+500, cy+300], outline=pal(th, "sea")+(90,), width=46)
    if t > t_near:
        draw_stroke(d, arc_pts(cx, cy, 500, 300, -1.15, 1.15), th["accent2"], 13, ease((t-t_near)/1.6))
    if t > t_far:
        draw_stroke(d, arc_pts(cx, cy, 500, 300, math.pi-1.15, math.pi+1.15), th["accent2"], 13, ease((t-t_far)/1.6))
    if t > t_full:
        draw_stroke(d, arc_pts(cx, cy, 500, 300, 1.15, math.pi-1.15), th["accent2"], 8, ease((t-t_full)/1.4))
        draw_stroke(d, arc_pts(cx, cy, 500, 300, math.pi+1.15, 2*math.pi-1.15), th["accent2"], 8, ease((t-t_full)/1.4))

    # spin arrow + coast marker scene>=4
    t_spin = sum(moon_t[:4])
    if t > t_spin:
        p = ease((t-t_spin)/1.6)
        draw_stroke(d, arc_pts(cx, cy, 520, 520, 2.5, 5.6), th["accent"], 10, p)
        if p > 0.95:
            ex, ey = cx+520*math.cos(5.6), cy+520*math.sin(5.6)
            ang = 5.6+math.pi/2
            for da in (2.7, -2.7):
                d.line([(ex, ey), (ex+42*math.cos(ang+da), ey+42*math.sin(ang+da))], fill=th["accent"], width=10)
        # coast dot travels around
        a = -0.6 + ease(min(1, (t-t_spin)/scenes[min(4, len(scenes)-1)]["dur"]))*2*math.pi
        px, py = cx+455*math.cos(a), cy+330*math.sin(a)
        d.ellipse([px-26, py-26, px+26, py+26], fill=th["accent"])
        d.ellipse([px-26, py-26, px+26, py+26], outline=th["bg"], width=5)

    # labels accumulate
    lab = font(56)
    if t > t_near+1.8:
        s = "bulge 1"; d.text((cx+300, cy+250), s, font=lab, fill=th["accent2"])
    if t > t_far+1.8:
        s = "bulge 2"; d.text((cx-300-d.textlength(s, font=lab), cy+250), s, font=lab, fill=th["accent2"])



def draw_elements(d, th, sb, t):
    """Generic parametric elements from storyboard['elements'] (V3 library).
    Entrance pop (ease-out-back), gentle float after drawing, star/moon
    twinkle, fade+slide exit via until. expr: open/sleep/smile."""
    for ei, el in enumerate(sb.get("elements", [])):
        start, dur = el.get("start", 0), el.get("dur", 2.2)
        if t < start: continue
        until = el.get("until")
        fade, slide = 1.0, 0.0
        if until is not None:
            if t > until + 0.6: continue
            fade = max(0.0, 1.0 - max(0.0, t - until) / 0.6)
            slide = (1 - fade) * 46
        fn = ELEMENTS.get(el["type"])
        if not fn: continue
        pop = _ease_out_back((t - start) / 0.55) if t - start < 0.55 else 1.0
        scale = el.get("scale", 300) * (0.82 + 0.18 * pop)
        fy = el.get("y", 900) + slide
        if el.get("float", True) and t > start + dur:
            fy += 7 * math.sin(t * 0.85 + ei * 1.9)      # slow bob, never jitter
        if el["type"] in ("star", "moon"):
            fade *= 0.78 + 0.22 * math.sin(t * 2.0 + ei * 2.4)
        try:
            strokes, fills, dots = fn(el.get("x", W // 2), fy, scale,
                                      el.get("flip", 1), el.get("expr", "open"),
                                      phase=t)
        except TypeError:
            strokes, fills, dots = fn(el.get("x", W // 2), fy, scale,
                                      el.get("flip", 1), el.get("expr", "open"))
        col = th.get(el.get("color", "ink"), th["ink"]) + (int(255 * fade),)
        fill_a = int(255 * fade * ease((t - start - dur * 0.35) / dur))
        for poly, role in fills:                          # solid colour after outline
            d.polygon(poly, fill=pal(th, role) + (fill_a,))
        n = max(1, len(strokes))
        for i, pts in enumerate(strokes):
            frac = ease(((t - start) / dur) * n - i)
            draw_stroke(d, pts, col, el.get("width", 10), frac)
        if t > start + dur * 0.55:                        # eyes/knobs/apples last
            da = int(255 * fade * ease((t - start - dur * 0.55) / (dur * 0.4)))
            for cx, cy, r, role in dots:
                dc = pal(th, role) if role else col[:3]
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dc + (da,))

def draw_pen(d, th, sb):
    """Marker/hand follower at the current stroke tip, smoothed across frames."""
    tip = PEN_TIP[0]
    if not tip: return
    pos = sb.get("_pen_pos")
    if pos is None: pos = tip
    pos = (lerp(pos[0], tip[0], 0.45), lerp(pos[1], tip[1], 0.45))
    sb["_pen_pos"] = pos
    x, y = pos
    # marker body angled up-right, nib at the tip
    body = [(x, y), (x + 46, y - 150), (x + 96, y - 132), (x + 34, y + 8)]
    d.polygon(body, fill=th["accent"])
    d.polygon([(x, y), (x + 20, y - 52), (x + 46, y - 40), (x + 26, y + 4)],
              fill=th["ink"])
    d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=th["ink"])

def apply_style(img, th):
    style = th.get("style")
    if style == "pixel":
        small = img.resize((img.width // 6, img.height // 6), Image.NEAREST)
        return small.resize((img.width, img.height), Image.NEAREST)
    if style == "watercolor":
        from PIL import ImageFilter
        wash = img.filter(ImageFilter.GaussianBlur(6))
        return Image.blend(img, wash, 0.35)
    return img

def push_in(img, sb, t):
    k = sb.get("push_in", 0)
    if not k: return img
    scale = 1.0 + k * ease(min(1, t / sb["duration"]))
    nw, nh = int(W * scale), int(H * scale)
    big = img.resize((nw, nh), Image.LANCZOS)
    x, y = (nw - W) // 2, (nh - H) // 2
    return big.crop((x, y, x + W, y + H))


def set_dims(sb):
    """Landscape long-form mode: 1920x1080. Default vertical 1080x1920."""
    global W, H
    if sb.get("landscape"):
        W, H = 1920, 1080
    else:
        W, H = 1080, 1920

def apply_transition(img, th, sb, idx, local_t):
    """Scene transition for the first 0.65s of a scene (idx>0):
    page (curl sweep) | wipe (panel slide) | pan (camera pan-in)."""
    kind = sb.get("transition")
    if not kind or idx == 0 or local_t >= 0.65:
        return img
    p = ease(local_t / 0.65)
    if kind == "pan":
        off = int((1 - p) * W * 0.16)
        canvas = Image.new("RGB", (W, H), th["bg"])
        canvas.paste(img, (off, 0))
        return canvas
    d = ImageDraw.Draw(img, "RGBA")
    if kind == "wipe":
        x = int(W * (1 - p))
        d.rectangle([x, 0, W, H], fill=th["sub_bg"] + (255,))
        d.rectangle([x, 0, x + 14, H], fill=th["accent"] + (255,))
    elif kind == "page":
        x = int(W * (1 - p))
        d.rectangle([x, 0, W, H], fill=th["bg"] + (255,))
        curl = [(x, 0), (x + int(W * 0.16 * (1 - p)) + 30, H // 2), (x, H)]
        d.polygon(curl, fill=th["faint"] + (160,))
        d.line([(x, 0), (x, H)], fill=th["accent"] + (255,), width=10)
    return img

def draw_chapter_card(d, th, title, local_t):
    """Landscape chapter title card: fades in, holds, fades out by 2.8s."""
    if local_t > 2.8:
        return
    a = ease(min(1, local_t / 0.5)) * (1 - ease((local_t - 2.2) / 0.6))
    d.rectangle([0, 0, W, H], fill=th["sub_bg"] + (int(225 * a),))
    f = font(104)
    while d.textlength(title, font=f) > W - 240 and f.size > 48:
        f = font(f.size - 6)
    d.text(((W - d.textlength(title, font=f)) / 2, H * 0.42), title, font=f,
           fill=th["hook_fg"] + (int(255 * a),))
    uw = min(520, d.textlength(title, font=f))
    draw_stroke(d, [((W - uw) / 2, H * 0.42 + f.size + 34),
                    ((W + uw) / 2, H * 0.42 + f.size + 34)],
                th["accent2"] + (int(255 * a),), 9, ease(local_t / 0.9))

def render_frame(sb, theme_name, t):
    set_dims(sb)
    th = THEMES[theme_name]
    img = Image.new("RGB", (W, H), th["bg"])
    d = ImageDraw.Draw(img, "RGBA")
    if th["grid"]:
        for x in range(0, W, 60): d.line([(x,0),(x,H)], fill=th["grid"], width=1)
        for y in range(0, H, 60): d.line([(0,y),(W,y)], fill=th["grid"], width=1)
    scenes = sb["scenes"]
    total = sb["duration"]
    PEN_TIP[0] = None
    # current scene + local progress
    acc, cur, local = 0.0, scenes[-1], 1.0
    for s in scenes:
        if t < acc + s["dur"]:
            cur, local = s, (t-acc)/s["dur"]; break
        acc += s["dur"]
    idx = scenes.index(cur)
    local_t = t - sum(s["dur"] for s in scenes[:idx])

    draw_background(d, th, sb, t)
    draw_hook(d, th, sb["hook"], t)
    PEN_TIP[0] = None  # pen follows subject strokes only, not hook underline

    if sb.get("scene") == "bed":
        draw_bed(d, th, sb, t, scenes)
    elif sb.get("scene") == "elements":
        pass
    else:
        draw_earth(d, th, sb, t, scenes)
    draw_elements(d, th, sb, t)
    if sb.get("pen", True) and t < total - 3.2:
        draw_pen(d, th, sb)

    band_y = draw_subtitle(d, th, cur["subtitle"], local) or (H - 300)
    # progress dots above band
    for i in range(len(scenes)):
        dx = W/2 + (i-(len(scenes)-1)/2)*56
        r = 13 if i == idx else 9
        d.ellipse([dx-r, band_y-52-r, dx+r, band_y-52+r],
                  fill=th["accent"] if i <= idx else th["faint"])

    if cur.get("chapter"):
        draw_chapter_card(d, th, cur["chapter"], local_t)
    img = apply_transition(img, th, sb, idx, local_t)
    d = ImageDraw.Draw(img, "RGBA")
    # end card last 3.2s: fade overlay
    if t > total-3.2:
        a = int(235*ease((t-(total-3.2))/0.8))
        d.rectangle([0, 0, W, H], fill=th["bg"]+(a,))
        if a > 120:
            ef, sf2 = font(96), font(58)
            for j, ln in enumerate(sb["endcard"]):
                f = ef if j == 0 else sf2
                col = th["hook_fg"] if j == 0 else th["ink"]
                d.text(((W-d.textlength(ln, font=f))/2, H*0.36+j*150), ln, font=f, fill=col)
    return apply_style(push_in(img, sb, t), th)


def render_teaser_frame(sb, t):
    """Teaser mode: real cover image base + animated annotation strokes + hook words
    appearing one by one + end card pointing to the long video. Keeps a real sample."""
    from PIL import ImageFilter
    if "_cover_cache" not in sb:
        im = Image.open(sb["cover"]).convert("RGB")
        im.thumbnail((1500, 2600))
        sb["_cover_cache"] = im
    bg = sb["_cover_cache"]
    # cover-crop to 1080x1920 with slow push-in
    scale = max(W/bg.width, H/bg.height) * (1.0 + 0.06*ease(min(1, t/sb["duration"])))
    nw, nh = int(bg.width*scale), int(bg.height*scale)
    bg = bg.resize((nw, nh))
    x, y = (nw-W)//2, (nh-H)//2
    img = bg.crop((x, y, x+W, y+H))
    d = ImageDraw.Draw(img, "RGBA")
    th = THEMES["whiteboard"]
    PEN_TIP[0] = None
    d.rectangle([0, 0, W, H], fill=(8, 10, 24, 70))
    # hook words appear one by one, top
    words = sb["hook"].split()
    hf = font(124)
    lines, cur = [], ""
    for w in words:
        if d.textlength((cur+" "+w).strip(), font=hf) <= W-100: cur = (cur+" "+w).strip()
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    shown = int(ease(min(1, t/1.8)) * len(words) + 0.999)
    count = 0
    for li, ln in enumerate(lines):
        parts = []
        for w in ln.split():
            count += 1
            if count <= shown: parts.append(w)
        if parts:
            txt = " ".join(parts)
            tx = (W-d.textlength(txt, font=hf))/2
            d.text((tx+5, 90+li*150+5), txt, font=hf, fill=(0,0,0,200))
            d.text((tx, 90+li*150), txt, font=hf, fill=(255, 205, 60))
    # animated circle around subject centre + arrow (annotation strokes)
    if t > 2.0:
        draw_stroke(d, arc_pts(W//2, 980, 430, 430, -math.pi/2, 1.5*math.pi),
                    (255, 80, 80), 14, ease((t-2.0)/1.6))
    if t > 3.8:
        p = ease((t-3.8)/0.9)
        sx, sy = 880, 560
        ex, ey = lerp(sx, 790, p), lerp(sy, 720, p)
        d.line([(sx, sy), (ex, ey)], fill=(255, 80, 80), width=13)
        ang = math.atan2(ey-sy, ex-sx)
        for da in (2.6, -2.6):
            d.line([(ex, ey), (ex+44*math.cos(ang+da), ey+44*math.sin(ang+da))],
                   fill=(255, 80, 80), width=13)
        lf = font(60)
        tw = d.textlength("real crystal", font=lf)
        d.rounded_rectangle([688, 458, 688+tw+36, 548], radius=20, fill=(220, 60, 60, 235))
        d.text((706, 470), "real crystal", font=lf, fill=(255,255,255))
    if sb.get("pen", True) and t < sb["duration"] - 3.4:
        draw_pen(d, THEMES["whiteboard"], sb)
    # subtitle band (same as board mode)
    scenes = sb["scenes"]; acc, cur = 0.0, scenes[-1]
    for sc in scenes:
        if t < acc + sc["dur"]: cur = sc; break
        acc += sc["dur"]
    acc2 = 0.0
    for sc in scenes:
        if t < acc2 + sc["dur"]: break
        acc2 += sc["dur"]
    draw_subtitle(d, th, cur["subtitle"], (t - acc2) / max(0.01, cur["dur"]),
                  band_bg=(14, 18, 38, 225), fg=(255, 255, 255), fsize=60)
    # end card
    total = sb["duration"]
    if t > total-3.4:
        a = int(238*ease((t-(total-3.4))/0.8))
        d.rectangle([0, 0, W, H], fill=(10, 12, 28, a))
        if a > 120:
            ef, sf2 = font(92), font(56)
            for j, ln in enumerate(sb["endcard"]):
                f = ef if j == 0 else sf2
                col = (255, 205, 60) if j == 0 else (240, 245, 255)
                d.text(((W-d.textlength(ln, font=f))/2, 680+j*145), ln, font=f, fill=col)
    return img

def main():
    if len(sys.argv) < 2:
        print("usage: whiteboard.py storyboard.json [theme] [out.mp4]"); return 2
    if not os.path.exists(sys.argv[1]):
        print("storyboard not found:", sys.argv[1]); return 2
    sb = json.load(open(sys.argv[1]))
    set_dims(sb)
    theme = sys.argv[2] if len(sys.argv) > 2 else sb.get("theme", "whiteboard")
    out = sys.argv[3] if len(sys.argv) > 3 else "out.mp4"
    audio = sb.get("audio")
    # normalise scene durations to the declared total (audio length wins)
    tot = sum(sc["dur"] for sc in sb["scenes"])
    if tot and abs(tot - sb["duration"]) > 0.01:
        for sc in sb["scenes"]: sc["dur"] *= sb["duration"] / tot
    sfx_path = None
    sfx_cfg = sb.get("sfx") or {}
    if audio and sfx_cfg.get("enabled"):
        from sfx import synth_sfx, write_wav
        starts, acc = [], 0.0
        for sc in sb["scenes"][:-1]:
            acc += sc["dur"]; starts.append(acc)
        windows = [(el.get("start", 0), el.get("start", 0) + el.get("dur", 2.2))
                   for el in sb.get("elements", [])]
        if not windows:  # board scenes draw through most of each scene
            acc = 0.0
            for sc in sb["scenes"][:-1]:
                windows.append((acc + 0.3, acc + min(sc["dur"] - 0.5, 6.0))); acc += sc["dur"]
        sleep = sfx_cfg.get("sleep_mode", False)
        samples = synth_sfx(sb["duration"], starts, windows,
                            ding=not sleep, scratch=True,
                            scratch_gain=0.028 if sleep else 0.05)
        fd, sfx_path = tempfile.mkstemp(suffix=".wav"); os.close(fd)
        write_wav(sfx_path, samples)
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio: cmd += ["-i", audio]
    if sfx_path: cmd += ["-i", sfx_path]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium"]
    if audio and sfx_path:
        cmd += ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.80:level=false[a]",
                "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    elif audio: cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += [out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(sb["duration"]*FPS)
    try:
        for i in range(n):
            frame = render_teaser_frame(sb, i/FPS) if sb.get("scene")=="teaser" else render_frame(sb, theme, i/FPS)
            proc.stdin.write(frame.convert("RGB").tobytes())
    except BrokenPipeError:
        print("ffmpeg exited early", file=sys.stderr)
    finally:
        try: proc.stdin.close()
        except BrokenPipeError: pass
        rc = proc.wait()
        if sfx_path and os.path.exists(sfx_path): os.unlink(sfx_path)
    if rc != 0:
        print("ffmpeg failed rc", rc, file=sys.stderr); return rc
    print("done", out, "frames", n)


def draw_bed(d, th, sb, t, scenes):
    """Four-poster bed, cumulative: frame -> canopy -> curtains -> candle/drafts -> warmth."""
    durs = [s["dur"] for s in scenes]
    def at(i): return sum(durs[:i])
    x0, x1, ytop, ybase = 90, 990, 430, 1330   # subject width 900 = 83% + curtains to 94%
    # bed base + mattress (first 1.5s)
    p = ease(min(1, t/1.5))
    d.rounded_rectangle([x0, 1080, x1, 1220], radius=26, fill=pal(th, "blanket")+(int(255*p),))
    draw_stroke(d, [(x0,1080),(x1,1080),(x1,1220),(x0,1220),(x0,1080)], th["ink"], 10, p)
    draw_stroke(d, [(x0,1220),(x0,ybase)], th["ink"], 12, p)
    draw_stroke(d, [(x1,1220),(x1,ybase)], th["ink"], 12, p)
    # pillow + sleeper head
    if t > 1.2:
        q = ease((t-1.2)/1.2)
        d.rounded_rectangle([x0+40, 990, x0+330, 1085], radius=34, fill=pal(th, "pillow")+(int(255*q),))
        d.ellipse([x0+123, 927, x0+247, 1043], fill=pal(th, "skin")+(int(255*q),))
        draw_stroke(d, arc_pts(x0+185, 985, 62, 58, 0, 2*math.pi, 60), th["ink"], 8, q)
        draw_stroke(d, arc_pts(x0+185, 975, 62, 40, math.pi, 2*math.pi, 40), th["accent"], 9, q)  # nightcap
    # four posts + canopy (scene 1)
    if t > at(1)-2.5:
        q = ease((t-(at(1)-2.5))/2.2)
        for px in (x0, x1):
            draw_stroke(d, [(px, ybase), (px, ytop)], pal(th, "wood"), 22, q)
            draw_stroke(d, arc_pts(px, ytop-26, 26, 26, 0, 2*math.pi, 40), th["accent"], 8, q)
        draw_stroke(d, [(x0, ytop), (x1, ytop)], th["ink"], 12, q)
        draw_stroke(d, [(x0, ytop+58), (x1, ytop+58)], th["faint"], 6, q)
    # curtains closing (scene 2): wavy drapes from both sides
    if t > at(2):
        q = ease((t-at(2))/3.0)
        for side in (0, 1):
            edge = x0 if side == 0 else x1
            inward = 1 if side == 0 else -1
            width = 330*q
            panel = [(edge, ytop+58), (edge+inward*width, ytop+58),
                     (edge+inward*width, 1230), (edge, 1230)]
            d.polygon(panel, fill=pal(th, "curtain")+(int(165*q),))   # solid curtain cloth
            for k in range(5):
                fx = edge + inward*(30+k*width/5)
                pts = [(fx+16*math.sin((y-ytop)/95+k), y) for y in range(ytop+58, 1230, 26)]
                draw_stroke(d, pts, th["accent2"], 9, min(1, q*1.4-k*0.08))
            hem = [(edge+inward*width+16*math.sin((y-ytop)/95), y) for y in range(ytop+58, 1230, 26)]
            draw_stroke(d, hem, th["accent"], 11, q)
    # candle + cold draft arrows outside (scene 1-2), blocked later
    if t > at(1):
        q = ease((t-at(1))/1.2)
        cxp, cyp = 540, 330
        draw_stroke(d, [(cxp, cyp+70), (cxp, cyp)], th["ink"], 16, q)
        flick = 1 + 0.1 * math.sin(t * 7.3) + 0.05 * math.sin(t * 13.1)
        flame = [(cxp+22*math.sin(a)*math.sin(a/2)+3*math.sin(t*5.0), cyp-14-58*flick*(1-math.cos(a))/2) for a in [i*0.2 for i in range(32)]]
        d.polygon(flame, fill=(255, 160, 50, int(230*q)))
        draw_stroke(d, flame, th["accent"], 8, q)
        if t < at(3):
            for k in range(3):
                sy = 620+k*210
                pts = [(30+((t*140+k*90) % 90)+i*9, sy+16*math.sin(i/2.4+t*3)) for i in range(9)]
                draw_stroke(d, pts, th["accent2"], 7, 1)
                pts = [(1050-((t*140+k*90) % 90)-i*9, sy+16*math.sin(i/2.4+t*3)) for i in range(9)]
                draw_stroke(d, pts, th["accent2"], 7, 1)
    # warmth glow inside curtains (scene 3+)
    if t > at(3):
        q = ease((t-at(3))/2.0)
        for r in (300, 230, 160):
            d.ellipse([540-r*1.5, 900-r, 540+r*1.5, 900+r],
                      fill=th["accent"]+(int(26*q),))
        lab = font(58)
        s = "a room inside the room"
        d.text(((W-d.textlength(s, font=lab))/2, 1370), s, font=lab, fill=th["accent"])

if __name__ == "__main__":
    sys.exit(main() or 0)
