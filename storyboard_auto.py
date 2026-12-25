#!/usr/bin/env python3
"""Auto-storyboard (original code, GPL-3.0).

Input: script paragraphs + total duration. Output: storyboard dict with
scenes (subtitle timing by word count), suggested elements per scene from
keyword matching, hook and end card. A starting point a human/agent then
tunes — element positions alternate left/right/centre to avoid monotony.
"""
import json
import re
import sys

KEYWORD_ELEMENTS = [
    (r"\bmoon\b", "moon"), (r"\bsun\b|sunrise|sunset", "sun"),
    (r"\bstar", "star"), (r"\bsea|ocean|tide|wave|ship|boat|sail", "boat"),
    (r"\briver|stream", "river"), (r"\bmountain|hill", "mountain"),
    (r"\btree|forest|wood", "tree"), (r"\bhouse|home|room|bed|curtain", "house"),
    (r"\bcat\b", "cat"), (r"\bdog\b", "dog"), (r"\bbird\b", "bird"),
    (r"\bfish\b", "fish"), (r"\bbook|read|letter|write", "book"),
    (r"\btime|clock|hour|century|year", "clock"),
    (r"\bsleep|night|dream", "person_sleep"),
    (r"\bjourney|road|map|travel|route", "map_route"),
    (r"\bman|woman|people|king|servant|farmer", "person_stand"),
]
POSITIONS = [(540, 880, 360), (330, 900, 270), (750, 900, 270)]


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def make_storyboard(paragraphs, duration, hook, endcard, scene="elements",
                    audio="voice.wav", theme="whiteboard", sfx=None,
                    pen=True, push_in=0.04):
    sentences = []
    for para in paragraphs:
        sentences.extend(split_sentences(para))
    if not sentences:
        raise ValueError("no sentences in script")
    # merge very short sentences into the previous scene
    merged = []
    for s in sentences:
        if merged and len(s.split()) < 5:
            merged[-1] += " " + s
        else:
            merged.append(s)
    body = max(10.0, duration - 3.75)          # reserve end card
    weights = [max(3, len(s.split())) for s in merged]
    total_w = sum(weights)
    scenes, elements, t, used = [], [], 0.0, set()
    for i, (sent, w) in enumerate(zip(merged, weights)):
        dur = body * w / total_w if total_w else 0
        scenes.append({"dur": round(dur, 3), "subtitle": sent})
        low = sent.lower()
        found = [el for pat, el in KEYWORD_ELEMENTS if re.search(pat, low) and el not in used]
        for j, el in enumerate(found[:2]):
            x, y, s = POSITIONS[(i + j) % len(POSITIONS)]
            used.add(el)
            elements.append({"type": el, "x": x, "y": y, "scale": s,
                             "start": round(t + 0.4 + j * 1.2, 3),
                             "dur": 2.2, "color": "accent2" if j else "ink"})
        t += dur
    scenes.append({"dur": round(duration - body, 3), "subtitle": ""})
    return {"scene": scene, "hook": hook, "duration": duration, "audio": audio,
            "theme": theme, "endcard": endcard, "scenes": scenes,
            "elements": elements, "pen": pen, "push_in": push_in,
            "sfx": sfx or {"enabled": True, "sleep_mode": True}}


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    sb = make_storyboard(spec["paragraphs"], spec["duration"], spec["hook"],
                         spec["endcard"], audio=spec.get("audio", "voice.wav"),
                         theme=spec.get("theme", "whiteboard"))
    json.dump(sb, open(sys.argv[2], "w"), indent=1)
    print("scenes", len(sb["scenes"]), "elements", len(sb["elements"]), "->", sys.argv[2])
