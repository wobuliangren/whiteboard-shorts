# Whiteboard Shorts Renderer

Storyboard JSON in, 1080×1920 vertical Shorts video out — or 1920×1080
landscape long-form with chapter title cards. One storyboard, switchable
visual styles. Built for our two sleep channels:

- Pillow and Particles (science for sleep): https://www.youtube.com/@PillowAndParticles
- The Sleeping Past (history for sleep): https://www.youtube.com/@TheSleepingPast

![eight styles](docs/eight-styles.jpg)

![elements](docs/elements.jpg) ![teaser](docs/sample-teaser.jpg)

## Styles

Same storyboard, eight built-in themes — add a theme by adding one dict to
`THEMES` in `whiteboard.py` (background, ink, two accents, subtitle band):

- `whiteboard` — cream board, red/blue marker
- `blackboard` — chalk on dark green
- `kraft` — kraft-paper journal
- `neon` — dark neon, night mood
- `blueprint` — engineering blueprint with grid
- `watercolor` — soft washes, muted ink
- `pixel` — chunky pixel-art rendering
- `flat` — flat colour illustration

Plus a **teaser mode**: a real cover/photo base with animated annotation
strokes (circle, arrow, hook words appearing one by one) and an end card
pointing to the long video — a real sample, not pure animation.

## V4 features — solid colour animation

- **Solid multi-colour fills**: every element fills with real colour after its
  outline draws (skin/shirt/pants, roof/walls/windows, green tree canopy,
  orange cat, blue bird, teal fish, yellow sun/star, snow-capped mountains).
  Fill roles resolve through each theme's palette, so all eight styles
  recolour the same storyboard. Earth scene: blue oceans, green continents,
  pale moon, translucent tide-bulge band. Bed scene: wooden posts, blue
  blanket, solid curtain cloth, orange candle flame.
- **Animated people**: `person_walk` (leg/arm swing + bob), `person_wave`
  (waving arm + motion arcs), `person_row` (leaning rower, sweeping oar,
  splash ripple, boat hull), `person_sleep` breathing blanket rise.
  Parametric phase animation, slow and steady.
- **Depth background**: `"background": ["depth", "stars", "sea", "clouds",
  "ground"]` — sky gradient, far mountain silhouette and mid hills drifting
  at different parallax speeds, solid sea/ground foreground.
- **Scene transitions**: `"transition": "page" | "wipe" | "pan"` — page-curl
  sweep, panel wipe, or camera pan-in at each scene change.
- **Landscape long-form mode**: `"landscape": true` renders 1920×1080 with
  the same storyboard; a scene may carry `"chapter": "Chapter 1 · ..."` for
  a fading chapter title card. See `examples/sample-landscape.json`.

## V3 features

- **Refined elements**: faces with expressions (`"expr": "open" | "sleep" |
  "smile"`), ears/whiskers/tails/paws on animals, detail layers on house
  (window crosses, smoke, path), boat (portholes, flag, sail seam), tree
  (apples, grass). Solid detail dots (eyes, knobs) draw last.
- **Background layer**: `"background": ["stars", "sea", "ground", "clouds"]`
  — faint twinkling stars, flowing sea waves, swaying ground grass, drifting
  clouds behind the subject.
- **Micro-animation**: element entrance pop (ease-out-back), gentle float,
  star/moon twinkle, candle flicker, fade+slide exits, scene fade-ins.
  Slow and steady, no jitter.
- **Karaoke subtitles**: words highlight one by one following narration
  progress; upcoming words dimmed. Hook words pop in staggered with a
  hand-drawn underline sweep.

## V2 features

- **Element library** (`elements.py`): parametric people (stand/sit/sleep),
  house, boat, tree, sun, moon, star, mountain, river, cat, dog, bird, fish,
  book, clock, arrows (straight/curved/double), map route with pins. Add via
  storyboard `elements`: `{type, x, y, scale, start, dur, until, color, flip}`.
  Fills fade in; elements can fade out with `until`.
- **Pen follower**: a marker tracks the current stroke tip, smoothed
  (`"pen": false` to disable).
- **Sound effects** (`sfx.py`): self-synthesized pencil scratch + emphasis
  ding, no samples, mixed low under the voice with a limiter. Storyboard
  `"sfx": {"enabled": true, "sleep_mode": true}` — sleep mode keeps only a
  very quiet scratch, no ding; set `enabled: false` for silence.
- **Auto-storyboard** (`storyboard_auto.py`): script paragraphs + duration in,
  timed scenes + keyword-suggested elements out.
  `python3 storyboard_auto.py examples/auto-input.json storyboard.json`
- Natural stroke wobble, fill fade-in, optional slow push-in (`"push_in": 0.04`).

## Usage

```bash
python3 whiteboard.py storyboard.json whiteboard out.mp4
python3 whiteboard.py storyboard.json blackboard out.mp4
# teaser mode is selected by "scene": "teaser" in the storyboard
```

Storyboard fields: `hook`, `duration`, `audio` (voice wav), `endcard`
(lines), `scenes` (list of `{dur, subtitle}`), optional `scene`
(`earth` default / `bed` / `elements` / `teaser`), `cover` (teaser base),
`elements`, `pen`, `push_in`, `sfx`, `theme`, `background`, `transition`,
`landscape`; scenes may carry `chapter` (landscape title card). Scene durations are
normalised to `duration` automatically.

Requires Python 3, Pillow, ffmpeg. Font: Noto Sans Bold (SIL OFL 1.1),
system font, not bundled.

## Design rules baked in

Subject fills ≥85% of frame width, no large empty areas; big high-contrast
subtitle band; hook text present from frame 0; elements accumulate instead
of clearing; smooth eased stroke drawing; end card with channel pointer.

## License

GPL-3.0 — if you modify and redistribute, your version must stay open source.

## Release checklist (owner)

- [ ] Sample videos approved by owner
- [ ] Create repo under GitHub @wobuliangren (owner's computer, logged-in session)
- [ ] Add LICENSE (GPL-3.0 full text), sample screenshots under `docs/`
- [ ] Production methods / channel pipeline details stay OUT of the repo
- [ ] README channel links verified live after publish
