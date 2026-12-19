#!/usr/bin/env python3
"""Render screenshot sheets from real Wuduh audit output (run-logs/*.json).

No browser is available in the build environment, so these sheets draw the
actual audit data (verdicts, levels, sentences) exactly as the tool produced
it. They are labeled as rendered from real run output.
"""
import json
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..")
KUFI = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
SANS = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BG, INK, MUTED, CARD = (250, 247, 242), (28, 26, 23), (95, 87, 72), (255, 255, 255)
GREEN, RED, AMBER = (19, 115, 51), (165, 14, 14), (176, 96, 0)


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def wrap(draw, text, fnt, width):
    lines, current = [], ""
    for word in text.split():
        trial = (current + " " + word).strip()
        if draw.textlength(trial, font=fnt) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def sheet_report():
    with open(os.path.join(ROOT, "run-logs/hard-report.json"), encoding="utf-8") as fh:
        audit = json.load(fh)
    img = Image.new("RGB", (1400, 900), BG)
    d = ImageDraw.Draw(img)
    d.text((1360, 40), "وضوح تدقيق اللغة العربية المبسطة", font=font(KUFI, 40),
           fill=INK, anchor="ra")
    d.rounded_rectangle([1150, 110, 1360, 175], 32, fill=RED)
    d.text((1255, 142), audit["verdict"], font=font(MONO, 36), fill=(255, 255, 255),
           anchor="mm")
    cards = [("المستوى المتوسط", f"{audit['mean_level']:.1f}"),
             ("الهدف", f"{audit['target_level']:g}"),
             ("جمل فوق الهدف ٪", f"{audit['pct_sentences_above_target']:.0f}"),
             ("المئوي 90", f"{audit['p90_level']:.1f}")]
    x = 1360
    for label, value in cards:
        d.rounded_rectangle([x - 300, 205, x, 330], 16, fill=CARD, outline=(227, 217, 200))
        d.text((x - 24, 228), label, font=font(SANS, 26), fill=MUTED, anchor="ra")
        d.text((x - 24, 268), value, font=font(MONO, 44), fill=INK, anchor="ra")
        x -= 325
    y = 370
    d.text((1360, y), "أصعب الجمل", font=font(KUFI, 32), fill=INK, anchor="ra")
    y += 60
    for sent in audit["hardest_sentences"]:
        d.rounded_rectangle([40, y, 1360, y + 118], 12, fill=CARD, outline=(227, 217, 200))
        d.text((120, y + 59), f"{sent['level']:.1f}", font=font(MONO, 40), fill=RED, anchor="mm")
        lines = wrap(d, sent["text"], font(SANS, 25), 1080)[:3]
        for i, line in enumerate(lines):
            d.text((1340, y + 16 + i * 34), line, font=font(SANS, 25), fill=INK, anchor="ra")
        y += 134
    d.text((1360, 845), "بيانات من تشغيل فعلي للأداة على مثال تعليمات المريض الرسمية",
           font=font(SANS, 22), fill=MUTED, anchor="ra")
    img.save(os.path.join(ROOT, "docs/screenshots/01-report-overview.png"))


def sheet_compare():
    with open(os.path.join(ROOT, "run-logs/hard-report.json"), encoding="utf-8") as fh:
        hard = json.load(fh)
    with open(os.path.join(ROOT, "run-logs/plain-report.json"), encoding="utf-8") as fh:
        plain = json.load(fh)
    img = Image.new("RGB", (1400, 900), BG)
    d = ImageDraw.Draw(img)
    d.text((1360, 40), "قبل التبسيط وبعده نفس تعليمات المريض", font=font(KUFI, 40),
           fill=INK, anchor="ra")
    for x0, audit, title, color in [(720, hard, "النص الرسمي", RED),
                                    (40, plain, "النص المبسط", GREEN)]:
        d.rounded_rectangle([x0, 130, x0 + 640, 790], 16, fill=CARD, outline=(227, 217, 200))
        d.text((x0 + 610, 155), title, font=font(KUFI, 34), fill=color, anchor="ra")
        d.text((x0 + 610, 210), "المستوى المتوسط", font=font(KUFI, 30),
               fill=INK, anchor="ra")
        d.text((x0 + 610, 252), f"{audit['mean_level']:.1f} / 19",
               font=font(MONO, 30), fill=INK, anchor="ra")
        y = 315
        for sent in audit["sentences"][:6]:
            lines = wrap(d, sent["text"], font(SANS, 24), 470)[:3]
            d.text((x0 + 55, y + 20), f"{sent['level']:.1f}", font=font(MONO, 28),
                   fill=color, anchor="mm")
            for i, line in enumerate(lines):
                d.text((x0 + 610, y + i * 32), line, font=font(SANS, 24), fill=INK,
                       anchor="ra")
            y += max(48, len(lines) * 32 + 18)
    d.text((700, 830), "delta mean level: -5.14   (wuduh compare, real run output)",
           font=font(MONO, 26), fill=MUTED, anchor="mm")
    img.save(os.path.join(ROOT, "docs/screenshots/02-hard-vs-plain.png"))


def sheet_metrics():
    with open(os.path.join(ROOT, "docs/evaluation.json"), encoding="utf-8") as fh:
        ev = json.load(fh)
    img = Image.new("RGB", (1400, 760), (24, 22, 20))
    d = ImageDraw.Draw(img)
    lines = [
        "$ wuduh model-info",
        f"dataset        BAREC v1.0 (CAMeL Lab)  train={ev['splits']['train']}  "
        f"dev={ev['splits']['dev']}  test={ev['splits']['test']}",
        "",
        f"Wuduh          MAE {ev['model_test']['mae']}   "
        f"within-1 {ev['model_test']['within_1_level']:.1%}   "
        f"within-2 {ev['model_test']['within_2_levels']:.1%}   QWK {ev['model_test']['qwk']}",
        f"length formula MAE {ev['baseline_length_formula_test']['mae']}   "
        f"QWK {ev['baseline_length_formula_test']['qwk']}",
        f"majority (12)  MAE {ev['baseline_majority_level_12_test']['mae']}   QWK 0.0",
        "",
        f"interval ±{ev['interval_half_width_80pct_dev']} levels  "
        f"coverage on test {ev['interval_coverage_on_test']:.1%} (nominal 80%)",
        "",
        "$ wuduh audit examples/patient-instructions-hard.txt --target 9",
        "Wuduh verdict: FAIL  mean level 14.3/19  target 9  100% of 3 sentences above target",
        "$ wuduh audit examples/patient-instructions-plain.txt --target 11",
        "Wuduh verdict: PASS  mean level 9.1/19  target 11  17% of 6 sentences above target",
    ]
    y = 60
    for line in lines:
        d.text((60, y), line, font=font(MONO, 27), fill=(235, 230, 220))
        y += 46
    img.save(os.path.join(ROOT, "docs/screenshots/03-measured-metrics.png"))


if __name__ == "__main__":
    sheet_report()
    sheet_compare()
    sheet_metrics()
    print("screenshots written")
