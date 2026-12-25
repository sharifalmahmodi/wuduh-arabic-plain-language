#!/usr/bin/env python3
"""Render docs/screenshots/05-gate-contract.png from REAL benchmark output
(docs/gate-contract.json, produced by scripts/gate_contract_benchmark.py).
Agent-drawn rendering of real numbers, labelled as such in the image footer,
following the existing flagship screenshot pattern
(scripts/screenshot_gate_robustness.py). Arabic text is passed raw with the
RAQM layout engine, per workspace convention.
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
GREEN, RED, AMBER, GREY = (19, 115, 51), (165, 14, 14), (176, 96, 0), (90, 84, 76)
VCOLOR = {"PASS": GREEN, "REVIEW": AMBER, "FAIL": RED,
          "ERROR": GREY, "refused": RED, "exit 0": GREEN, "exit 3": GREY}


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


with open(os.path.join(ROOT, "docs/gate-contract.json"),
          encoding="utf-8") as fh:
    data = json.load(fh)
headings = {h["variant"]: h for h in data["headings"]}
grid = {g["case"]: g for g in data["policy_grid"]}
summary = data["policy_summary"]
batch = {b["case"]: b for b in data["batch"]}
controls = {c["variant"]: c for c in data["controls"]}

W, H = 1400, 1180
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.text((1360, 36), "وضوح عقد البوابة", font=font(KUFI, 38),
       fill=INK, anchor="ra")
d.text((40, 44), "Gate contract: headings / policy / batch (0.3.0)",
       font=font(MONO_B, 29), fill=INK, anchor="la")


def pill(x, y, label):
    d.rounded_rectangle([x - 82, y + 2, x + 82, y + 46], 22,
                        fill=VCOLOR[label])
    d.text((x, y + 24), label, font=font(MONO_B, 21),
           fill=(255, 255, 255), anchor="mm")


def section(y, title):
    d.text((40, y), title, font=font(MONO_B, 25), fill=INK, anchor="la")
    return y + 44


def row(y, label, legacy_label, legacy_note, current_label, current_note):
    d.rounded_rectangle([40, y - 4, 1360, y + 52], 10, fill=CARD,
                        outline=(227, 217, 200))
    d.text((54, y + 24), label, font=font(MONO, 22), fill=INK, anchor="lm")
    pill(725, y, legacy_label)
    d.text((817, y + 24), legacy_note, font=font(MONO, 20),
           fill=MUTED, anchor="lm")
    pill(1075, y, current_label)
    d.text((1167, y + 24), current_note, font=font(MONO, 20),
           fill=MUTED, anchor="lm")
    return y + 62


def outcome(rowdict):
    out = rowdict["outcome"]
    return "ERROR" if out.startswith("error:") else out


y = section(112, "1. Headings: hard text prefixed '# '  (0.2.0 rule -> 0.3.0)")
d.text((725, y + 2), "0.2.0", font=font(MONO_B, 20), fill=MUTED, anchor="ma")
d.text((1075, y + 2), "0.3.0", font=font(MONO_B, 20), fill=MUTED, anchor="ma")
y += 34
for key, label in [
        ("hard_as_headings_plus_plain_sentence",
         "Hard example as headings + 1 plain sentence"),
        ("hard_all_lines_as_headings", "Hard example, all lines headings"),
        ("plain_all_lines_as_headings", "Plain example, all lines headings")]:
    leg = headings[key]["legacy_0_2_0_simulation"]
    cur = headings[key]["current"]
    y = row(y, label, outcome(leg),
            f"{leg['graded_words']}/{leg['doc_words']}w {leg['coverage_pct']:.1f}%",
            outcome(cur),
            f"{cur['graded_words']}/{cur['doc_words']}w {cur['coverage_pct']:.1f}%")

y = section(y + 16,
            f"2. Invalid policies: {summary['total']} cases on the plain doc")
d.text((40, y),
       f"0.2.0: {summary['legacy_silently_accepted']} silently accepted, "
       f"{summary['legacy_crashed']} crashed   ->   0.3.0: "
       f"{summary['current_refused']} refused "
       f"({summary['current_refused_by_name']} by name)",
       font=font(DEJAVU, 24), fill=INK, anchor="la")
y += 46
for key, label in [
        ("typo_key", "Typo'd key  target_levl: 11"),
        ("target_nan", "target_level: NaN"),
        ("target_99", "target_level: 99"),
        ("pct_above_string", "max_pct_above_target: '20' (string)")]:
    g = grid[key]
    legacy = g["legacy_0_2_0_simulation"]
    legacy_label = "ERROR" if legacy.startswith("crash:") else legacy
    y = row(y, label, legacy_label, "", "refused", "")

y = section(y + 16, "3. Batch: audited nothing must not pass CI")
for key, label in [("empty_dir", "batch on empty directory"),
                   ("missing_dir", "batch on missing directory"),
                   ("no_txt_md_dir", "batch, no .txt/.md files")]:
    b = batch[key]
    y = row(y, label,
            f"exit {b['legacy_0_2_0_simulation']['exit']}", "silent",
            f"exit {b['current']['exit']}", "stderr msg")

y += 18
d.rounded_rectangle([40, y - 4, 1360, y + 52], 10, fill=(243, 238, 228))
d.text((54, y + 24),
       "Controls unchanged:  plain @11 = "
       f"{controls['control_plain_target11']['outcome']}   "
       f"plain @9 = {controls['control_plain_target9']['outcome']}   "
       f"hard @9 = {controls['control_hard_target9']['outcome']}",
       font=font(MONO_B, 23), fill=INK, anchor="lm")
y += 84
d.text((40, y),
       "Headings > 8 words are graded as prose; invalid policies are refused by name;",
       font=font(DEJAVU, 24), fill=INK, anchor="la")
d.text((40, y + 36),
       "batch/input errors exit 3 (PASS 0 / REVIEW 1 / FAIL 2).",
       font=font(DEJAVU, 24), fill=INK, anchor="la")
d.text((1360, H - 78), "رسم من مخرجات تشغيل فعلي للبنشمارك",
       font=font(SANS, 21), fill=MUTED, anchor="ra")
d.text((40, H - 44),
       "Rendering of real benchmark output (agent-drawn sheet, real numbers): "
       "scripts/gate_contract_benchmark.py",
       font=font(DEJAVU, 19), fill=MUTED, anchor="la")

out = os.path.join(ROOT, "docs/screenshots/05-gate-contract.png")
img.save(out)
print(out, img.size)
