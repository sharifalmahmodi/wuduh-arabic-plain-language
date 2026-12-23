#!/usr/bin/env python3
"""Render docs/screenshots/04-gate-robustness.png from REAL benchmark output
(docs/gate-robustness.json, produced by scripts/gate_robustness_benchmark.py).
Agent-drawn rendering of real numbers, labelled as such in the image footer,
following the existing flagship screenshot pattern (scripts/screenshots.py).
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..")
KUFI = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
SANS = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG, INK, MUTED, CARD = (250, 247, 242), (28, 26, 23), (95, 87, 72), (255, 255, 255)
GREEN, RED, AMBER = (19, 115, 51), (165, 14, 14), (176, 96, 0)
VCOLOR = {"PASS": GREEN, "REVIEW": AMBER, "FAIL": RED}


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


with open(os.path.join(ROOT, "docs/gate-robustness.json"), encoding="utf-8") as fh:
    data = json.load(fh)
rows = {r["variant"]: r for r in data["rows"]}
order = [
    ("single_hard+0_identical_fillers", "1 hard sentence (21 words)"),
    ("single_hard+3_identical_fillers", "+ 3 filler sentences"),
    ("single_hard+5_identical_fillers", "+ 5 filler sentences"),
    ("single_hard+10_identical_fillers", "+ 10 filler sentences"),
    ("hard_example+0_varied_fillers", "Hard example (95 words)"),
    ("hard_example+15_varied_fillers", "+ 15 varied fillers"),
    ("hard_example+30_varied_fillers", "+ 30 varied fillers"),
    ("control_plain_target11", "Control: plain @ target 11"),
    ("control_plain_target9", "Control: plain @ target 9"),
    ("control_hard_target9", "Control: hard @ target 9"),
]

W, H = 1400, 980
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.text((1360, 36), "وضوح متانة البوابة ضد الحشو", font=font(KUFI, 38),
       fill=INK, anchor="ra")
d.text((40, 44), "Gate robustness: filler gaming (0.2.0)",
       font=font(MONO_B, 30), fill=INK, anchor="la")
d.text((40, 92),
       "Filler (level 6.2, 2 words) appended to hard text, target 9:",
       font=font(DEJAVU, 24), fill=MUTED, anchor="la")
d.text((720, 92), "اشرب الماء.", font=font(SANS, 26), fill=INK, anchor="la")

# header
cols = [(40, "Variant", "la"), (470, "mean", "ma"), (575, "ww-mean", "ma"),
        (680, "sent%", "ma"), (780, "word%", "ma"),
        (920, "0.1.0 rule", "ma"), (1120, "0.2.0", "ma")]
y = 150
d.rounded_rectangle([40, y, 1360, y + 52], 10, fill=(240, 231, 216))
for x, label, anchor in cols:
    d.text((x + (14 if anchor == "la" else 0), y + 26), label,
           font=font(MONO_B, 23), fill=INK, anchor=anchor)
d.text((1300, y + 26), "words", font=font(MONO_B, 23), fill=INK, anchor="ma")
y += 66
for key, label in order:
    r = rows[key]
    if key.startswith("control"):
        d.rounded_rectangle([40, y - 4, 1360, y + 52], 10, fill=(243, 238, 228))
    else:
        d.rounded_rectangle([40, y - 4, 1360, y + 52], 10, fill=CARD,
                            outline=(227, 217, 200))
    d.text((54, y + 24), label, font=font(MONO, 23), fill=INK, anchor="lm")
    for x, val in [(470, f"{r['mean_level']:.2f}"),
                   (575, f"{r['word_weighted_mean_level']:.2f}"),
                   (680, f"{r['pct_sentences_above_target']:.1f}"),
                   (780, f"{r['pct_words_above_target']:.1f}")]:
        d.text((x, y + 24), val, font=font(MONO, 24), fill=INK, anchor="mm")
    for x, verdict in [(920, r["verdict_0_1_0_rule_simulation"]),
                       (1120, r["verdict_current"])]:
        d.rounded_rectangle([x - 78, y + 2, x + 78, y + 46], 22,
                            fill=VCOLOR[verdict])
        d.text((x, y + 24), verdict, font=font(MONO_B, 22),
               fill=(255, 255, 255), anchor="mm")
    d.text((1300, y + 24), str(r["words"]), font=font(MONO, 24),
           fill=MUTED, anchor="mm")
    y += 62

y += 14
d.text((40, y),
       "Sentence-count metrics alone flip FAIL → PASS with 5 fillers while 67.7% of words stay hard;",
       font=font(DEJAVU, 24), fill=INK, anchor="la")
d.text((40, y + 36),
       "the word-weighted gate (0.2.0) keeps FAIL. Controls keep their verdicts.",
       font=font(DEJAVU, 24), fill=INK, anchor="la")
d.text((1360, H - 78),
       "رسم من مخرجات تشغيل فعلي للبنشمارك",
       font=font(SANS, 21), fill=MUTED, anchor="ra")
d.text((40, H - 44),
       "Rendering of real benchmark output (agent-drawn sheet, real numbers): "
       "scripts/gate_robustness_benchmark.py",
       font=font(DEJAVU, 19), fill=MUTED, anchor="la")

out = os.path.join(ROOT, "docs/screenshots/04-gate-robustness.png")
img.save(out)
print(out, img.size)
