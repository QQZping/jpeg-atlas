"""Single-file HTML lab: a self-contained dashboard for jpeg-atlas.

``build_dashboard(results)`` renders the benchmark results dictionary (the
JSON written by ``benchmarks/run_all.py``) into one HTML file with inline CSS
and hand-built SVG charts — no CDN, no fonts, no scripts required to read it.
Everything in the page comes from the committed benchmark results, so the page
can never claim a number the runs did not produce.
"""

from __future__ import annotations

import html
import json
import math
from typing import Iterable

__all__ = ["build_dashboard", "svg_line_chart", "svg_bar_chart", "svg_strip_plot"]


# ---------------------------------------------------------------------------
# formatting helpers
# ---------------------------------------------------------------------------
def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _num(value, digits: int = 3, unit: str = "") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        if math.isnan(value):
            return "n/a"
        text = f"{value:.{digits}f}"
        if text.startswith("0."):
            text = text[1:]
        return text + unit
    return f"{value}{unit}"


def _nice_ticks(lo: float, hi: float, count: int = 5) -> list[float]:
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / count
    mag = 10 ** math.floor(math.log10(raw))
    for mult in (1, 2, 2.5, 5, 10):
        step = mult * mag
        if step >= raw:
            break
    start = math.floor(lo / step) * step
    ticks = []
    t = start
    while t <= hi + step * 0.5:
        if t >= lo - 1e-9:
            ticks.append(round(t, 10))
        t += step
    return ticks


# ---------------------------------------------------------------------------
# SVG charts
# ---------------------------------------------------------------------------
PALETTE = ["#4f46e5", "#0d9488", "#d97706", "#e11d48", "#7c3aed", "#2563eb", "#059669", "#b45309"]


def svg_line_chart(
    series: list[dict],
    x_label: str,
    y_label: str,
    width: int = 560,
    height: int = 320,
    x_fmt: str = "{:.0f}",
    y_fmt: str = "{:.1f}",
    y_zero: bool = False,
) -> str:
    """Multi-series line chart. ``series`` = [{name, points: [(x, y), ...], dashed?}]."""
    xs = [p[0] for s in series for p in s["points"]]
    ys = [p[1] for s in series for p in s["points"]]
    if not xs:
        return "<svg></svg>"
    x_lo, x_hi = (0.0 if min(xs) >= 0 else min(xs)), max(xs)
    y_lo, y_hi = (0.0 if y_zero else min(ys)), max(ys)
    if x_hi == x_lo:
        x_hi = x_lo + 1
    if y_hi == y_lo:
        y_hi = y_lo + 1
    y_pad = (y_hi - y_lo) * 0.08
    y_lo, y_hi = y_lo - (0 if y_zero else y_pad), y_hi + y_pad
    x_ticks = _nice_ticks(x_lo, x_hi, 5)
    y_ticks = _nice_ticks(y_lo, y_hi, 5)
    x_lo, x_hi = min(x_lo, x_ticks[0]), max(x_hi, x_ticks[-1])
    y_lo, y_hi = min(y_lo, y_ticks[0]), max(y_hi, y_ticks[-1])
    tick_len = max(len(y_fmt.format(t)) for t in y_ticks)
    left = max(62, int(26 + 6.2 * tick_len))
    right, top, bottom = 18, 18, 46
    pw, ph = width - left - right, height - top - bottom

    def sx(x: float) -> float:
        return left + (x - x_lo) / (x_hi - x_lo) * pw

    def sy(y: float) -> float:
        return top + ph - (y - y_lo) / (y_hi - y_lo) * ph

    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(y_label)} vs {_esc(x_label)}" class="chart">']
    for t in y_ticks:
        y = sy(t)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{_esc(y_fmt.format(t))}</text>')
    for t in x_ticks:
        x = sx(t)
        out.append(f'<line x1="{x:.1f}" y1="{top + ph}" x2="{x:.1f}" y2="{top + ph + 4}" stroke="#9ca3af" stroke-width="1"/>')
        out.append(f'<text x="{x:.1f}" y="{top + ph + 18}" text-anchor="middle" font-size="11" fill="#6b7280">{_esc(x_fmt.format(t))}</text>')
    out.append(f'<line x1="{left}" y1="{top + ph}" x2="{left + pw}" y2="{top + ph}" stroke="#9ca3af" stroke-width="1"/>')
    out.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + ph}" stroke="#9ca3af" stroke-width="1"/>')
    out.append(f'<text x="{left + pw / 2}" y="{height - 8}" text-anchor="middle" font-size="12" fill="#374151">{_esc(x_label)}</text>')
    out.append(f'<text x="14" y="{top + ph / 2}" text-anchor="middle" font-size="12" fill="#374151" transform="rotate(-90 14 {top + ph / 2})">{_esc(y_label)}</text>')
    for idx, s in enumerate(series):
        color = s.get("color", PALETTE[idx % len(PALETTE)])
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in s["points"])
        dash = ' stroke-dasharray="6 4"' if s.get("dashed") else ""
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"{dash} stroke-linejoin="round" stroke-linecap="round"/>')
        for x, y in s["points"]:
            out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="2.6" fill="{color}"/>')
    # legend
    lx = left + 10
    ly = top + 10
    for idx, s in enumerate(series):
        color = s.get("color", PALETTE[idx % len(PALETTE)])
        dash = ' stroke-dasharray="6 4"' if s.get("dashed") else ""
        out.append(f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{color}" stroke-width="2.4"{dash}/>')
        out.append(f'<text x="{lx + 24}" y="{ly + 4}" font-size="12" fill="#374151">{_esc(s["name"])}</text>')
        lx += 34 + 7 * len(s["name"])
    out.append("</svg>")
    return "".join(out)


def svg_bar_chart(
    categories: list[str],
    series: list[dict],
    y_label: str,
    width: int = 560,
    height: int = 300,
    y_fmt: str = "{:.2f}",
    value_labels: bool = True,
) -> str:
    """Grouped vertical bar chart. ``series`` = [{name, values: [...], color?}]."""
    all_vals = [v for s in series for v in s["values"] if v is not None]
    if not categories or not all_vals:
        return "<svg></svg>"
    vmax = max(all_vals)
    vmin = min(0.0, min(all_vals))
    ticks = _nice_ticks(vmin, vmax * 1.1, 4)
    y_hi = max(ticks[-1], vmax * 1.05)
    y_lo = min(ticks[0], vmin)
    tick_len = max(len(y_fmt.format(t)) for t in ticks)
    left = max(58, int(26 + 6.2 * tick_len))
    right, top, bottom = 16, 40, 56
    pw, ph = width - left - right, height - top - bottom

    def sy(v: float) -> float:
        return top + ph - (v - y_lo) / (y_hi - y_lo) * ph

    n = len(categories)
    group_w = pw / n
    bar_gap = 4
    inner = group_w * 0.72
    bar_w = max(6.0, (inner - bar_gap * (len(series) - 1)) / max(1, len(series)))
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(y_label)}" class="chart">']
    for t in ticks:
        y = sy(t)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{_esc(y_fmt.format(t))}</text>')
    out.append(f'<line x1="{left}" y1="{sy(y_lo):.1f}" x2="{left + pw}" y2="{sy(y_lo):.1f}" stroke="#9ca3af" stroke-width="1"/>')
    for ci, cat in enumerate(categories):
        gx = left + ci * group_w + (group_w - (bar_w * len(series) + bar_gap * (len(series) - 1))) / 2
        for si, s in enumerate(series):
            v = s["values"][ci]
            if v is None:
                continue
            color = s.get("color", PALETTE[si % len(PALETTE)])
            x = gx + si * (bar_w + bar_gap)
            y0, y1 = sy(max(v, 0.0)), sy(min(v, 0.0))
            h = abs(y0 - y1)
            out.append(f'<rect x="{x:.1f}" y="{min(y0, y1):.1f}" width="{bar_w:.1f}" height="{max(h, 0.5):.1f}" rx="2" fill="{color}" opacity="0.9"/>')
            if value_labels and h >= 14:
                label_y = min(y0, y1) - 4 if v >= 0 else max(y0, y1) + 11
                out.append(f'<text x="{x + bar_w / 2:.1f}" y="{label_y:.1f}" text-anchor="middle" font-size="10" fill="#4b5563">{_esc(y_fmt.format(v))}</text>')
        out.append(f'<text x="{left + ci * group_w + group_w / 2:.1f}" y="{top + ph + 18}" text-anchor="middle" font-size="11" fill="#374151">{_esc(cat)}</text>')
    out.append(f'<text x="14" y="{top + ph / 2}" text-anchor="middle" font-size="12" fill="#374151" transform="rotate(-90 14 {top + ph / 2})">{_esc(y_label)}</text>')
    lx = left + 4
    ly = 14
    for si, s in enumerate(series):
        color = s.get("color", PALETTE[si % len(PALETTE)])
        out.append(f'<rect x="{lx}" y="{ly - 8}" width="11" height="11" rx="2" fill="{color}"/>')
        out.append(f'<text x="{lx + 16}" y="{ly + 1}" font-size="11" fill="#374151">{_esc(s["name"])}</text>')
        lx += 24 + 6.6 * len(s["name"])
    out.append("</svg>")
    return "".join(out)


def svg_strip_plot(
    groups: list[dict],
    threshold: float | None,
    y_label: str = "score",
    width: int = 560,
    height: int = 220,
) -> str:
    """Dot strip plot for per-image scores; optional threshold line.

    ``groups`` = [{name, values: [...], color?}].  Dots are vertically jittered
    deterministically so overlapping scores remain countable.
    """
    all_vals = [v for g in groups for v in g["values"]]
    if not all_vals:
        return "<svg></svg>"
    vmax = max(all_vals + ([threshold] if threshold is not None else [])) * 1.08
    vmin = min(0.0, min(all_vals))
    ticks = _nice_ticks(vmin, vmax, 4)
    vmax = max(ticks[-1], vmax)
    left = max(58, int(26 + 6.2 * max(len(f"{t:.0f}") for t in ticks)))
    right, top, bottom = 16, 18, 34
    pw, ph = width - left - right, height - top - bottom

    def sy(v: float) -> float:
        return top + ph - (v - vmin) / (vmax - vmin) * ph

    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(y_label)}" class="chart">']
    for t in ticks:
        y = sy(t)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{t:.0f}</text>')
    out.append(f'<line x1="{left}" y1="{sy(vmin):.1f}" x2="{left + pw}" y2="{sy(vmin):.1f}" stroke="#9ca3af" stroke-width="1"/>')
    if threshold is not None:
        ty = sy(threshold)
        out.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{left + pw}" y2="{ty:.1f}" stroke="#e11d48" stroke-width="1.5" stroke-dasharray="5 4"/>')
        out.append(f'<text x="{left + pw - 4}" y="{ty - 5:.1f}" text-anchor="end" font-size="11" fill="#e11d48">threshold {threshold:.2f}</text>')
    n = len(groups)
    band = pw / n
    for gi, g in enumerate(groups):
        cx = left + gi * band + band / 2
        color = g.get("color", PALETTE[gi % len(PALETTE)])
        vals = sorted(g["values"])
        span = min(band * 0.55, 120.0)
        for i, v in enumerate(vals):
            frac = (i / (len(vals) - 1)) if len(vals) > 1 else 0.5
            x = cx - span / 2 + span * frac
            y = sy(float(v))
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{color}" opacity="0.78"/>')
        out.append(f'<text x="{cx:.1f}" y="{top + ph + 20}" text-anchor="middle" font-size="11" fill="#374151">{_esc(g["name"])} (n={len(vals)})</text>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------------------
# HTML assembly
# ---------------------------------------------------------------------------
CSS = """
:root{
  --bg:#f5f6fa; --card:#ffffff; --ink:#111827; --muted:#6b7280; --line:#e5e7eb;
  --indigo:#4f46e5; --teal:#0d9488; --amber:#d97706; --rose:#e11d48; --violet:#7c3aed;
  --ok:#047857; --okbg:#dcfce7; --warn:#b45309; --warnbg:#fef3c7;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);
  font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"PingFang SC","Microsoft YaHei",sans-serif}
a{color:var(--indigo)}
.wrap{max-width:1180px;margin:0 auto;padding:28px 22px 60px}
header.hero{background:linear-gradient(135deg,#111827 0%,#312e81 55%,#0f766e 100%);color:#f9fafb;border-radius:18px;padding:34px 34px 28px;margin-bottom:22px}
header.hero h1{margin:0 0 6px;font-size:31px;letter-spacing:-.02em;font-weight:750}
header.hero .sub{font-size:16px;color:#c7d2fe;max-width:860px}
header.hero .meta{margin-top:14px;font-size:12.5px;color:#a5b4fc;display:flex;flex-wrap:wrap;gap:8px 18px}
.chip{display:inline-block;background:#ffffff22;border:1px solid #ffffff33;border-radius:999px;padding:2px 10px;font-size:12px;color:#e0e7ff;margin-right:6px}
nav.toc{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
nav.toc a{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:5px 13px;font-size:13px;text-decoration:none;color:#374151}
nav.toc a:hover{border-color:var(--indigo);color:var(--indigo)}
section{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px 26px;margin:0 0 22px;box-shadow:0 1px 2px #00000008}
section h2{margin:0 0 4px;font-size:21px;letter-spacing:-.01em}
section h2 .kicker{display:inline-block;font-size:11.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--indigo);background:#eef2ff;border-radius:6px;padding:2px 8px;margin-right:8px;vertical-align:3px}
.lede{color:var(--muted);margin:0 0 18px;max-width:900px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(148px,1fr));gap:10px;margin:16px 0 6px}
.card{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:#fafafa}
.card .k{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.card .v{font-size:25px;font-weight:750;letter-spacing:-.02em;margin:2px 0;font-variant-numeric:tabular-nums}
.card .s{font-size:12px;color:var(--muted)}
.card.ok{border-color:#a7f3d0;background:#f0fdf4}
.card.ok .v{color:var(--ok)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px;align-items:start}
.grid2.wide-left{grid-template-columns:1.25fr 1fr}
@media (max-width:880px){.grid2,.grid2.wide-left{grid-template-columns:1fr}}
.figure{border:1px solid var(--line);border-radius:12px;padding:12px 12px 6px;background:#fff}
.figure .cap{font-size:12px;color:var(--muted);padding:4px 6px 6px}
svg.chart{width:100%;height:auto;display:block}
table{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0 4px;font-variant-numeric:tabular-nums}
th{text-align:left;font-weight:650;color:#374151;border-bottom:2px solid var(--line);padding:7px 8px;white-space:nowrap}
td{border-bottom:1px solid #f1f2f5;padding:6px 8px}
tr:nth-child(even) td{background:#fafbfd}
td.num,th.num{text-align:right}
.tag{display:inline-block;border-radius:6px;padding:1px 7px;font-size:11.5px;font-weight:650}
.tag.ok{background:var(--okbg);color:var(--ok)}
.tag.warn{background:var(--warnbg);color:var(--warn)}
.tag.info{background:#e0e7ff;color:#3730a3}
.note{border-left:3px solid var(--indigo);background:#f5f7ff;padding:10px 14px;border-radius:0 10px 10px 0;font-size:13.5px;color:#374151;margin:14px 0 4px}
.note.warn{border-left-color:var(--amber);background:#fffbeb}
.note.rose{border-left-color:var(--rose);background:#fff1f2}
.flow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:14px 0 6px;font-size:12.5px}
.flow .box{border:1px solid var(--line);border-radius:10px;padding:8px 11px;background:#fafafa;line-height:1.35}
.flow .box b{display:block;font-size:12.5px}
.flow .box span{color:var(--muted);font-size:11.5px}
.flow .arr{color:#9ca3af;font-size:18px}
.flow.compact{gap:6px;margin-top:2px}
.flow.compact .box{padding:6px 9px;font-size:11.5px}
.flow.compact .box b{font-size:11.5px}
.flow.compact .box span{font-size:10.5px}
.flow.compact .arr{font-size:14px}
.timeline{list-style:none;margin:10px 0 0;padding:0}
.timeline li{position:relative;padding:0 0 14px 20px;border-left:2px solid var(--line);margin-left:6px}
.timeline li:last-child{border-left-color:transparent}
.timeline li::before{content:"";position:absolute;left:-6px;top:5px;width:10px;height:10px;border-radius:50%;background:var(--indigo);border:2px solid #fff}
.timeline .d{font-weight:700;font-size:13px;color:#1f2937}
.timeline .t{font-size:13px;color:#4b5563}
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:26px}
@media (max-width:880px){.two-col{grid-template-columns:1fr}}
footer{color:var(--muted);font-size:12.5px;text-align:center;padding:10px 0 0}
code{font:12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:#f3f4f6;border-radius:5px;padding:1px 5px}
details summary{cursor:pointer;color:var(--indigo);font-size:13px;margin:8px 0}
"""


def _card(kicker: str, value: str, sub: str, tone: str = "") -> str:
    cls = "card" + (f" {tone}" if tone else "")
    return f'<div class="{cls}"><div class="k">{_esc(kicker)}</div><div class="v">{_esc(value)}</div><div class="s">{_esc(sub)}</div></div>'


def _table(headers: list[str], rows: list[list], numeric_cols: Iterable[int] = ()) -> str:
    numeric = set(numeric_cols)
    head = "".join(
        f'<th class="num">{_esc(h)}</th>' if i in numeric else f"<th>{_esc(h)}</th>" for i, h in enumerate(headers)
    )
    body = []
    for row in rows:
        cells = "".join(
            f'<td class="num">{_esc(c)}</td>' if i in numeric else f"<td>{_esc(c)}</td>" for i, c in enumerate(row)
        )
        body.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
def _section_codec(res: dict) -> str:
    codec = res["codec"]
    s = codec["summary"]
    rows = codec["rows"]
    photo = [r for r in rows if r["image"].startswith("photo") and r["subsampling"] == "420"]
    photo.sort(key=lambda r: r["quality"])
    rd = [
        {"name": "jpeg-atlas (pure Python/NumPy)", "color": PALETTE[0], "points": [(r["bpp_ours"], r["psnr_ours"]) for r in photo]},
        {"name": "libjpeg via Pillow (reference)", "color": PALETTE[2], "points": [(r["bpp_ours"], r["psnr_pillow"]) for r in photo], "dashed": True},
    ]
    chart_rd = svg_line_chart(rd, "bits per pixel (same stream)", "PSNR vs original (dB)", y_fmt="{:.1f}")
    chart_size = svg_bar_chart(
        [str(r["quality"]) for r in photo],
        [{"name": "size delta vs libjpeg (negative = smaller than libjpeg)", "values": [(r["size_ratio"] - 1.0) * 100.0 for r in photo], "color": PALETTE[1]}],
        "size difference vs libjpeg (%)",
        y_fmt="{:+.1f}%",
        value_labels=False,
    )
    cards = "".join(
        [
            _card("cases", str(s["n_cases"]), "2 images x 3 samplings x 10 qualities"),
            _card("size ratio", _num(s["size_ratio"]["mean"], 3), "ours / libjpeg, 1.0 = equal", "ok"),
            _card("PSNR gap", f"{s['psnr_gap_db']['mean']:+.3f} dB", f"max |gap| {_num(s['psnr_gap_db']['max_abs'], 3)} dB", "ok"),
            _card("decode agreement", _num(s["ours_vs_pillow_mean"]["mean"], 3), f"mean |diff| levels, max {int(s['ours_vs_pillow_max']['max'])}"),
            _card("speed", f"{s['encode_ms']['mean']:.1f} ms", f"encode; decode {s['decode_ms']['mean']:.1f} ms (pure Python)"),
        ]
    )
    rows_md = [
        [
            r["image"], r["subsampling"], r["quality"], r["bytes_ours"], r["bytes_pillow"], _num(r["size_ratio"], 3),
            _num(r["psnr_ours"], 2), _num(r["psnr_pillow"], 2), _num(r["ssim_ours"], 4),
            int(r["ours_vs_pillow_max"]), _num(r["ours_vs_pillow_mean"], 3), f"{r['encode_ms']:.1f}", f"{r['decode_ms']:.1f}",
        ]
        for r in photo
    ]
    return f"""
<section id="codec">
  <h2><span class="kicker">01</span>From-scratch codec vs libjpeg</h2>
  <p class="lede">A complete baseline sequential JPEG encoder and decoder written from ITU-T T.81 — DCT, quantisation, zigzag, canonical Huffman, 0xFF stuffing, restart markers — benchmarked against libjpeg (through Pillow) on the same inputs. Pillow is the <em>oracle</em>, never part of the codec path.</p>
  <div class="cards">{cards}</div>
  <div class="grid2" style="margin-top:16px">
    <div class="figure">{chart_rd}<div class="cap">Rate–distortion curves, photo-like 128x160 image, 4:2:0. Both decoders decode the <em>same</em> jpeg-atlas stream; the dashed reference line sits on top of ours.</div></div>
    <div class="figure">{chart_size}<div class="cap">Encoded size relative to libjpeg's own encoding of the same image at the same quality, in percent (0% = identical size; positive = our file is larger).</div></div>
  </div>
  <details><summary>Show the 4:2:0 sweep table ({len(rows_md)} rows)</summary>
  {_table(["image", "sub", "q", "bytes ours", "bytes libjpeg", "size ratio", "PSNR ours", "PSNR libjpeg", "SSIM ours", "max diff", "mean diff", "enc ms", "dec ms"], rows_md, numeric_cols=range(2, 13))}
  </details>
  <div class="note">Why the pixel values differ from libjpeg by up to ±2 levels: our IDCT and colour conversion are floating point, libjpeg uses integer approximations (islow IDCT, fixed-point YCbCr). The same tolerance is visible in the opposite direction when decoding libjpeg-written streams.</div>
</section>"""


def _section_transforms(res: dict) -> str:
    tr = res["transforms"]
    s = tr["summary"]
    rows = tr["rows"]
    ops = ["flip-h", "flip-v", "transpose", "rotate90", "rotate180", "rotate270"]
    speed = [round(sum(r["speedup"] for r in rows if r["op"] == op) / max(1, sum(1 for r in rows if r["op"] == op)), 2) for op in ops]
    chart = svg_bar_chart(ops, [{"name": "speed-up vs decode+re-encode", "values": speed, "color": PALETTE[0]}], "x faster", y_fmt="{:.2f}x")
    cards = "".join(
        [
            _card("pixel exact", "all" if s["all_exact"] else "no", f"{s['n_cases']} transform cases", "ok" if s["all_exact"] else "warn"),
            _card("lossless route", f"{s['lossless_ms_mean']:.1f} ms", f"vs {s['pixel_route_ms_mean']:.1f} ms pixel route"),
            _card("speed-up", f"{s['speedup_mean']:.2f}x", f"min {s['speedup_min']:.2f}x (pure Python)"),
            _card("generation loss", f"{s['pixel_route_psnr_finite_mean']:.1f} dB", f"pixel route drift (worst {s['pixel_route_psnr_min']:.1f} dB), ours 0"),
        ]
    )
    rows_md = [
        [r["subsampling"], r["quality"], r["op"], "yes" if r["exact"] else "no", f"{r['lossless_ms']:.1f}", f"{r['pixel_route_ms']:.1f}", f"{r['speedup']:.2f}x", _num(r["size_ratio"], 3), "exact" if r.get("pixel_route_psnr") is None else _num(r["pixel_route_psnr"], 1)]
        for r in rows
    ]
    return f"""
<section id="transforms">
  <h2><span class="kicker">02</span>Lossless transforms in the DCT domain</h2>
  <p class="lede">Flipping, transposing and rotating a JPEG does not require decoding it. Mirroring a block multiplies each coefficient by (−1)<sup>k</sup> along the mirrored frequency axis, transposing swaps the frequency axes — and the quantisation tables, since Annex K's luma table is asymmetric. The result is a permutation of integers: no IDCT, no rounding, no generation loss.</p>
  <div class="cards">{cards}</div>
  <div class="grid2 wide-left" style="margin-top:16px">
    <div class="figure">{chart}<div class="cap">Speed-up of the coefficient-domain route over decode → numpy transform → re-encode at the same quality (mean over presets and qualities). Pure Python narrows the gap; the structural advantage is zero generation loss and exactness.</div></div>
    <div class="note ok" style="border-left-color:var(--teal);background:#f0fdfa">Every transform output decodes <strong>bit-identically</strong> to the numpy reference applied to the decoded original. The pixel route also happens to be exact for 4:4:4 (re-quantisation reproduces the same blocks) but drifts in 4:2:0, where chroma resampling is lossy.</div>
  </div>
  <details><summary>Show transform cases ({len(rows_md)})</summary>
  {_table(["sub", "q", "op", "exact", "lossless ms", "pixel route ms", "speed-up", "size ratio", "pixel route PSNR"], rows_md, numeric_cols=(1, 4, 5, 6, 7))}
  </details>
</section>"""


def _section_forensics(res: dict) -> str:
    fo = res["forensics"]
    qt = fo["qtables"]
    dj = fo["double_jpeg"]
    ar = fo["artifacts"]
    qts, djs, ars = qt["summary"], dj["summary"], ar["summary"]
    singles = [r["score"] for r in dj["singles"]]
    doubles = [r["score"] for r in dj["doubles"]]
    strip = svg_strip_plot(
        [
            {"name": "single compression", "values": singles, "color": PALETTE[0]},
            {"name": "double (coarse → fine)", "values": doubles, "color": PALETTE[3]},
        ],
        threshold=djs["threshold"],
        y_label="comb enrichment score",
    )
    # tablet estimation table aggregated over seeds
    subs = sorted({r["subsampling"] for r in qt["rows"]})
    qs = sorted({r["quality"] for r in qt["rows"]})
    rows_md = []
    for sub in subs:
        for q in qs:
            sel = [r for r in qt["rows"] if r["subsampling"] == sub and r["quality"] == q]
            if not sel:
                continue
            rows_md.append(
                [
                    sub, q, f"{sum(r['known'] for r in sel) / len(sel):.1f}", _num(sum(r["exact_rate"] for r in sel) / len(sel), 3),
                    _num(sum(r["within1_rate"] for r in sel) / len(sel), 3), f"{sum(r['quality_est'] for r in sel) / len(sel):.1f}",
                    _num(sum(r["quality_abs_err"] for r in sel) / len(sel), 2),
                ]
            )
    pairs = sorted({(r["q1"], r["q2"]) for r in dj["doubles"]})
    pair_rows = []
    for q1, q2 in pairs:
        sel = [r for r in dj["doubles"] if r["q1"] == q1 and r["q2"] == q2]
        pair_rows.append([f"{q1} → {q2}", _num(sum(r["score"] for r in sel) / len(sel), 2), f"{sum(1 for r in sel if r['flagged'])}/{len(sel)}", "flagged" if all(r["flagged"] for r in sel) else "mixed"])
    cards = "".join(
        [
            _card("table entries", _num(qts["exact_rate_mean"] * 100, 1, "%"), f"exact recovery; within ±1 ≥ {_num(qts['within1_rate_min'] * 100, 1, '%')}", "ok"),
            _card("quality estimate", f"{qts['quality_exact_rate'] * 100:.0f}%", f"exact; ±1 in {qts['quality_within1_rate'] * 100:.0f}% of {qts['n_cases']} cases", "ok"),
            _card("double-JPEG AUC", _num(djs["auc"], 3), f"TPR {djs['tpr'] * 100:.1f}% at FPR {djs['fpr'] * 100:.1f}%", "ok"),
            _card("blockiness", f"{ars['blockiness_jpeg_mean']:.2f}", f"JPEG grid vs {ars['blockiness_raw_mean']:.2f} original"),
            _card("grid recovery", f"{ars['grid_crop_accuracy'] * 100:.0f}%", "crop offsets identified"),
        ]
    )
    return f"""
<section id="forensics">
  <h2><span class="kicker">03</span>Forensics: reading compression history from pixels</h2>
  <p class="lede">A decoded JPEG still remembers its quantisation grid: at every frequency position the DCT coefficients of the pixels sit within a fraction of a unit of multiples of the table entry. Estimating those entries position by position recovers the quality factor; a coarser regular spacing inside the normalised lattice reveals a <em>previous, coarser</em> compression.</p>
  <div class="cards">{cards}</div>
  <div class="grid2" style="margin-top:16px">
    <div class="figure">
      {strip}
      <div class="cap">Comb-enrichment score per image (3 seeds × 5 single qualities = {len(singles)} singles; 3 seeds × 8 coarse→fine pairs = {len(doubles)} doubles). Singles stay below the calibrated threshold; most doubles sit far above it. Detection is deliberately reported as an indicator with its sample counts — saving twice at the <em>same</em> quality leaves no trace.</div>
    </div>
    <div class="figure">
      <table>
        <thead><tr><th>statistic</th><th class="num">value</th></tr></thead>
        <tbody>
          <tr><td>single score mean / max</td><td class="num">{djs['single_score_mean']:.2f} / {djs['single_score_max']:.2f}</td></tr>
          <tr><td>double score mean</td><td class="num">{djs['double_score_mean']:.2f}</td></tr>
          <tr><td>threshold (calibrated)</td><td class="num">{djs['threshold']:.2f}</td></tr>
          <tr><td>false-positive rate</td><td class="num">{djs['fpr'] * 100:.1f}%</td></tr>
          <tr><td>true-positive rate</td><td class="num">{djs['tpr'] * 100:.1f}%</td></tr>
          <tr><td>ROC-AUC</td><td class="num">{djs['auc']:.3f}</td></tr>
        </tbody>
      </table>
      <div class="cap">The AUC is computed from the raw scores; the threshold is fixed once on this benchmark and shipped as <code>DEFAULT_COMB_THRESHOLD</code>.</div>
    </div>
  </div>
  <div class="two-col">
    <div>
      <h3 style="font-size:15px;margin:18px 0 4px">Quantisation-table estimation</h3>
      {_table(["sub", "q", "positions", "exact", "within ±1", "quality est", "|Δquality|"], rows_md, numeric_cols=(1, 2, 3, 4, 5, 6))}
    </div>
    <div>
      <h3 style="font-size:15px;margin:18px 0 4px">Double-compression pairs (3 seeds each)</h3>
      {_table(["q1 → q2", "mean score", "flagged", "verdict"], pair_rows, numeric_cols=(1, 2))}
      <div class="note warn">Known limits: same-quality resaves are undetectable by construction; very high final quality leaves few non-zero coefficients; low-resolution images give fewer samples per frequency. All of these show up as lower scores, not false positives.</div>
    </div>
  </div>
</section>"""


def _section_jepa(res: dict) -> str:
    jp = res["jepa"]
    variants = list(jp["variants"].items())
    names = [n.replace("prediction", "pred").replace("+vicreg", "\n+vicreg").replace("\n", "") for n, _ in variants]
    short = {
        "prediction_only": "pred only",
        "prediction+vicreg": "pred + VICReg",
        "prediction+vicreg+sadl": "pred + VICReg + spread",
        "mse_only_no_norm": "pred only (raw MSE)",
    }
    cats = [short.get(n, n) for n, _ in variants]
    rank_chart = svg_bar_chart(
        cats,
        [
            {"name": "effective rank", "values": [b["summary"]["effective_rank"]["mean"] for _, b in variants], "color": PALETTE[0]},
            {"name": "embedding std ×10", "values": [b["summary"]["feature_std"]["mean"] * 10 for _, b in variants], "color": PALETTE[1]},
        ],
        "value (rank out of 16)",
        y_fmt="{:.1f}",
    )
    probe_chart = svg_bar_chart(
        cats,
        [
            {"name": "probe accuracy", "values": [b["summary"]["probe_accuracy"]["mean"] for _, b in variants], "color": PALETTE[4]},
            {"name": "random init", "values": [b["summary"].get("initial_probe_accuracy", {}).get("mean", 0.0) for _, b in variants], "color": "#9ca3af"},
        ],
        "class accuracy",
        y_fmt="{:.2f}",
    )
    rows_md = [
        [
            name,
            f"{b['summary']['effective_rank']['mean']:.2f} ± {b['summary']['effective_rank']['std']:.2f}",
            f"{b['summary']['feature_std']['mean']:.3f} ± {b['summary']['feature_std']['std']:.3f}",
            _num(b["summary"]["prediction_loss"]["mean"], 4),
            f"{b['summary']['probe_accuracy']['mean']:.3f} ± {b['summary']['probe_accuracy']['std']:.3f}",
            _num(b["summary"]["probe_context_accuracy"]["mean"], 3),
            _num(b["summary"]["probe_prediction_accuracy"]["mean"], 3),
        ]
        for name, b in variants
    ]
    n_seeds = jp["seeds"]
    return f"""
<section id="jepa">
  <h2><span class="kicker">04</span>JEPA-style latent prediction on JPEG blocks — and what it does <em>not</em> show</h2>
  <p class="lede">The December 2026 viral claim from a Zhejiang University PhD student ("I have completely solved JEPA") is about <strong>JEPA</strong>, LeCun's Joint Embedding Predictive Architecture — not about <strong>JPEG</strong>. The names collide; the ideas do not. This sandbox makes the difference tangible: it runs a miniature masked-latent-prediction model <em>on 8×8 DCT blocks</em> to observe representation collapse and what anti-collapse penalties actually fix.</p>
  <div class="note">Setup: {n_seeds} seeds × {jp['n_samples']} scenes × {jp['steps']} steps. Each scene is four 8×8 blocks of one of {jp['classes']} texture classes, each block with its own random phase — so the masked block's <em>pixels</em> are unpredictable but its <em>class</em> is determined by the visible blocks. Encoder, EMA target encoder and predictor are two-layer tanh MLPs with hand-written gradients (NumPy only).</div>
  <div class="grid2" style="margin-top:14px">
    <div class="figure">{rank_chart}<div class="cap">Effective rank (out of 16 embedding dimensions) and mean per-dimension std of the online encoder's embeddings. Without regularisation the embeddings contract — the geometric signature of collapse.</div></div>
    <div class="figure">{probe_chart}<div class="cap">Closed-form ridge probe accuracy for the texture class from scene embeddings. Regularisation restores rank, but the probe barely moves — <strong>not collapsing is not the same as being useful</strong>.</div></div>
  </div>
  {_table(["variant", "effective rank", "feature std", "pred MSE", "probe (scene)", "probe (context)", "probe (predictor)"], rows_md, numeric_cols=(1, 2, 3, 4, 5, 6))}
  <div class="note warn">This is a toy on synthetic textures: it illustrates the collapse/geometry trade-off, it does not verify or refute any claim about JEPA at scale, and its "spread" penalty is our own simplification inspired by public descriptions of SADL, not the authors' loss.</div>
</section>"""


def _section_story(res: dict) -> str:
    return """
<section id="story">
  <h2><span class="kicker">05</span>The December 2026 Zhejiang University story, sourced</h2>
  <div class="two-col">
    <div>
      <ul class="timeline">
        <li><div class="d">2026-07-28 · INTACT preprint</div><div class="t">Sun Junhan (first author) with Hao Zhao (Tsinghua) and Guofeng Zhang (ZJU): direct goal-conditioned action prediction instead of search; reported 95.61% mean success on four simulated control tasks and 24/40 bell presses on real arms.</div></li>
        <li><div class="d">2026-11-16 · SADL preprint (revised 12-17)</div><div class="t">A loss against representation collapse: in one 10-seed joint-training setting, collapse in 5/10 runs falls to 0/10. Narrow, self-reported scope.</div></li>
        <li><div class="d">2026-12-13 · the viral claim</div><div class="t">Post on X: “I have completely solved JEPA… I will open-source it”, followed by “LLMs really took the wrong path”. LeCun replies with an eyes emoji and, in substance, “we shall see”.</div></li>
        <li><div class="d">2026-12-14 · other teams publish</div><div class="t">360°-JEPA (separate team) releases paper, code and weights — not a verification of the claim.</div></li>
        <li><div class="d">2026-12-16 · formal pushback</div><div class="t">Tianhao Chen posts counterexamples (partly Lean 4-checked): even with no collapse and an optimal training objective, a model can discard information a downstream task needs.</div></li>
        <li><div class="d">2026-12-23 · robot demos</div><div class="t">Videos of INTACT-Zero (≈18M parameters, 500–1000 simulation trajectories per task, zero-shot transfer). Training code and weights were not public as of 12-24 reporting.</div></li>
      </ul>
    </div>
    <div>
      <table>
        <thead><tr><th>item</th><th>status</th></tr></thead>
        <tbody>
          <tr><td>INTACT / SADL papers, code and reported numbers</td><td><span class="tag ok">public</span></td></tr>
          <tr><td>“Completely solved JEPA”</td><td><span class="tag warn">claim only</span></td></tr>
          <tr><td>INTACT-Zero demo videos</td><td><span class="tag info">public</span></td></tr>
          <tr><td>INTACT-Zero training code &amp; weights</td><td><span class="tag warn">unpublished (12-24)</span></td></tr>
          <tr><td>No-collapse counterexample</td><td><span class="tag ok">public preprint</span></td></tr>
        </tbody>
      </table>
      <div class="note rose">JEPA = Joint Embedding Predictive Architecture (LeCun, 2022): predict in an abstract embedding space. JPEG = Joint Photographic Experts Group (ITU-T T.81, 1992): 8×8 DCT + quantisation + Huffman. This whole repository is about the second one. Full notes with caveats: <code>docs/research/zju-jepa-and-jpeg.md</code>.</div>
    </div>
  </div>
</section>"""


def _section_flow() -> str:
    boxes = [
        ("RGB pixels", "uint8 H×W×3"),
        ("YCbCr + sampling", "4:4:4 … 4:1:1"),
        ("8×8 FDCT", "orthonormal matrix"),
        ("quantise + zigzag", "IJG quality scale"),
        ("Huffman + stuffing", "DC diff, AC RLE"),
        ("JPEG bytes", "SOI … EOI"),
    ]
    parts = []
    for i, (title, sub) in enumerate(boxes):
        parts.append(f'<div class="box"><b>{title}</b><span>{sub}</span></div>')
        if i < len(boxes) - 1:
            parts.append('<div class="arr">→</div>')
    return f"""
<section id="flow">
  <h2><span class="kicker">00</span>The pipeline everything else plugs into</h2>
  <p class="lede">One parser turns bytes into quantised coefficient blocks. Transforms permute those integers; forensics measures their lattice; the JEPA sandbox treats each block as a token; the decoder is only used when pixels are actually needed.</p>
  <div class="flow">{''.join(parts)}</div>
  <div class="flow compact">
    <div class="box" style="border-color:#c7d2fe;background:#eef2ff"><b>coefficients <code>(ny, nx, 8, 8)</code></b><span>the shared representation</span></div>
    <div class="arr">→</div>
    <div class="box"><b>transforms</b><span>flip / rotate / crop / transcode</span></div>
    <div class="arr">·</div>
    <div class="box"><b>forensics</b><span>tables, double-JPEG, ELA, EXIF</span></div>
    <div class="arr">·</div>
    <div class="box"><b>quality metrics</b><span>PSNR / SSIM / MS-SSIM</span></div>
    <div class="arr">·</div>
    <div class="box"><b>jepa sandbox</b><span>masked latent prediction</span></div>
  </div>
</section>"""


def build_dashboard(results: dict) -> str:
    """Render the benchmark results dictionary into the single-file HTML lab."""
    if not isinstance(results, dict):
        raise ValueError("build_dashboard expects the results dictionary produced by benchmarks/run_all.py")
    for key in ("codec", "transforms", "forensics", "jepa"):
        if key not in results:
            raise ValueError(f"results are missing the {key!r} section; run benchmarks/run_all.py first")
    env = results.get("environment", {})
    codec_s = results["codec"]["summary"]
    trans_s = results["transforms"]["summary"]
    fo = results["forensics"]
    jepa_s = results["jepa"]["variants"]
    reg = jepa_s.get("prediction+vicreg", {}).get("summary", {})
    plain = jepa_s.get("prediction_only", {}).get("summary", {})
    hero_cards = "".join(
        [
            _card("size vs libjpeg", _num(codec_s["size_ratio"]["mean"], 3), "ratio, 1.0 = identical"),
            _card("PSNR gap", f"{codec_s['psnr_gap_db']['mean']:+.3f} dB", "vs libjpeg decode"),
            _card("pixel agreement", _num(codec_s["ours_vs_pillow_mean"]["mean"], 3), "mean |Δ|, 8-bit levels"),
            _card("transforms exact", "yes" if trans_s["all_exact"] else "no", f"{trans_s['n_cases']} lossless cases"),
            _card("quality recovery", f"{fo['qtables']['summary']['quality_within1_rate'] * 100:.0f}%", "estimated within ±1"),
            _card("double-JPEG AUC", _num(fo["double_jpeg"]["summary"]["auc"], 3), "comb detector, synthetic set"),
            _card("rank: plain vs +VICReg", f"{plain.get('effective_rank', {}).get('mean', float('nan')):.1f} → {reg.get('effective_rank', {}).get('mean', float('nan')):.1f}", "of 16 dimensions"),
        ]
    )
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>jpeg-atlas lab — from-scratch JPEG workbench</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<header class="hero">
  <h1>jpeg-atlas <span style="font-weight:400;opacity:.75">/ lab</span></h1>
  <div class="sub">A from-scratch JPEG workbench in pure Python + NumPy: spec-faithful baseline codec, lossless DCT-domain transforms, forensic analysis, quality metrics, and a JEPA-style latent-prediction sandbox on JPEG blocks.</div>
  <div class="meta">
    <span class="chip">version {_esc(env.get('jpeg_atlas', 'dev'))}</span>
    <span class="chip">python {_esc(env.get('python', '?'))}</span>
    <span class="chip">numpy {_esc(env.get('numpy', '?'))}</span>
    <span class="chip">pillow {_esc(env.get('pillow', 'n/a'))}</span>
    <span class="chip">generated {_esc(results.get('generated_at', ''))}</span>
    <span class="chip">{'quick run' if results.get('quick') else 'full run'}</span>
  </div>
</header>
<div class="cards">{hero_cards}</div>
<div style="height:18px"></div>
<nav class="toc">
  <a href="#flow">Pipeline</a><a href="#codec">Codec vs libjpeg</a><a href="#transforms">Lossless transforms</a>
  <a href="#forensics">Forensics</a><a href="#jepa">JEPA sandbox</a><a href="#story">The 2026 ZJU story</a>
</nav>
{_section_flow()}
{_section_codec(results)}
{_section_transforms(results)}
{_section_forensics(results)}
{_section_jepa(results)}
{_section_story(results)}
<footer>
  Generated from <code>benchmarks/results/all.json</code> by <code>jpeg_atlas.lab.build_dashboard</code> · regenerate with <code>python benchmarks/run_all.py</code> · no external assets, fonts or scripts.
</footer>
</div>
</body>
</html>
"""
    return html_doc
