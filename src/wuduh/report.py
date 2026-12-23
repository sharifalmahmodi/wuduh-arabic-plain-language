"""Self-contained RTL HTML report (no external assets, works offline)."""
from __future__ import annotations

import html

from .audit import DocumentAudit

_COLORS = {"PASS": "#137333", "REVIEW": "#b06000", "FAIL": "#a50e0e"}


def render_html(audit: DocumentAudit, title: str = "Wuduh audit") -> str:
    color = _COLORS[audit.verdict]
    rows = []
    for s in audit.sentences:
        flags = "، ".join(html.escape(f) for f in s.flags) or "—"
        hard = "، ".join(html.escape(h["word"]) for h in s.hard_words) or "—"
        rows.append(
            f"<tr><td>{html.escape(s.text)}</td><td>{s.level:.1f}</td>"
            f"<td>{s.low:.1f}–{s.high:.1f}</td><td>{html.escape(s.band)}</td>"
            f"<td>{flags}</td><td>{hard}</td></tr>")
    reasons = "".join(f"<li>{html.escape(r)}</li>" for r in audit.reasons) or "<li>—</li>"
    dist = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{v}</td></tr>"
        for k, v in sorted(audit.distribution.items()))
    act = audit.actionability
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
body{{font-family:'Noto Sans Arabic',Tahoma,sans-serif;margin:2rem;background:#faf7f2;color:#1c1a17}}
h1{{font-size:1.5rem}} .verdict{{display:inline-block;padding:.4rem 1.2rem;border-radius:999px;
background:{color};color:#fff;font-weight:700;font-size:1.2rem}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap;margin:1rem 0}}
.card{{background:#fff;border:1px solid #e3d9c8;border-radius:12px;padding:1rem 1.4rem;min-width:140px}}
.card b{{display:block;font-size:1.6rem}} table{{border-collapse:collapse;width:100%;background:#fff}}
td,th{{border:1px solid #e3d9c8;padding:.5rem;text-align:right;vertical-align:top}}
th{{background:#f0e7d8}} .note{{color:#5f5748;font-size:.9rem}}
</style></head><body>
<h1>وضوح Wuduh — تدقيق اللغة العربية المبسطة</h1>
<p><span class="verdict">{audit.verdict}</span></p>
<div class="cards">
<div class="card">المستوى المتوسط<b>{audit.mean_level:.1f}</b>من 19</div>
<div class="card">المتوسط الموزون بالكلمات<b>{audit.word_weighted_mean_level:.1f}</b>من 19</div>
<div class="card">الهدف<b>{audit.target_level:g}</b></div>
<div class="card">جمل فوق الهدف<b>{audit.pct_above_target:.0f}%</b></div>
<div class="card">كلمات فوق الهدف<b>{audit.pct_words_above_target:.0f}%</b></div>
<div class="card">المئوي 90<b>{audit.p90_level:.1f}</b></div>
<div class="card">الجمل / الكلمات<b>{len(audit.sentences)} / {audit.word_count}</b></div>
</div>
<h2>أسباب الحكم</h2><ul>{reasons}</ul>
<h2>التوزيع حسب النطاق</h2><table><tr><th>النطاق</th><th>جمل</th></tr>{dist}</table>
<h2>قابلية التنفيذ</h2>
<p>عناوين: {"نعم" if act["has_headings"] else "لا"} · قوائم: {"نعم" if act["has_lists"] else "لا"}
· إشارات فعل: {act["action_cues"]} · وسيلة تواصل/رابط: {"نعم" if act["has_contact_or_link"] else "لا"}</p>
<h2>الجمل</h2>
<table><tr><th>الجملة</th><th>المستوى</th><th>فاصل عدم اليقين</th><th>النطاق</th><th>ملاحظات</th><th>كلمات صعبة</th></tr>
{''.join(rows)}</table>
<p class="note">المستويات على مقياس BAREC من 1 (الأسهل) إلى 19 (الأصعب). النموذج مساعد قرار
وليس حكمًا نهائيًا على الفهم؛ راجع الجمل الأصعب بشريًا قبل النشر.</p>
</body></html>"""
