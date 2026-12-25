"""Generate PNG infographics, Mermaid diagrams, HTML, and Markdown topic explanations."""

from __future__ import annotations

import html
import os
import re
import textwrap
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

from ai_providers import StructuredLesson
from youtube_extractor import VideoData


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    )
    windir = os.environ.get("WINDIR", "C:\\Windows")
    font_dirs = [os.path.join(windir, "Fonts"), "/usr/share/fonts/truetype/dejavu"]
    for name in candidates:
        for fdir in font_dirs:
            path = os.path.join(fdir, name)
            if os.path.exists(path):
                try:
                    return ImageFont.truetype(path, size)
                except OSError:
                    continue
    return ImageFont.load_default()


def _wrap_text(text: str, width: int) -> List[str]:
    lines: List[str] = []
    for para in text.splitlines():
        wrapped = textwrap.wrap(para.strip(), width=width)
        lines.extend(wrapped if wrapped else [""])
    return lines


def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[int, int, int, int],
    radius: int,
    fill: str,
    outline: str | None = None,
    width: int = 2,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def generate_flow_infographic(lesson: StructuredLesson, video: VideoData, out_path: Path) -> Path:
    """Create a clean overview + step-by-step flowchart PNG using Pillow."""
    W = 1280
    nodes = lesson.diagram_nodes or [s.heading for s in lesson.sections[:5]] or ["Giriş", "Gelişme", "Sonuç"]
    nodes = nodes[:6]

    font_title = _load_font(34, bold=True)
    font_sub = _load_font(18, bold=False)
    font_h2 = _load_font(22, bold=True)
    font_body = _load_font(18, bold=False)
    font_node = _load_font(17, bold=True)

    title_lines = _wrap_text(lesson.title, 58)[:2]
    summary_lines = _wrap_text(lesson.summary, 95)[:5]

    # Dynamic height calculation
    header_h = 155
    summary_h = 80 + len(summary_lines) * 28
    flow_rows = (len(nodes) + 2) // 3
    flow_h = 90 + flow_rows * 155
    H = header_h + summary_h + flow_h + 70

    img = Image.new("RGB", (W, H), "#F4F7FB")
    draw = ImageDraw.Draw(img)

    # Header banner
    draw.rectangle([0, 0, W, header_h], fill="#1E3A8A")
    y = 28
    for line in title_lines:
        draw.text((48, y), line, font=font_title, fill="#FFFFFF")
        y += 42
    draw.text((48, header_h - 42), f"Kanal: {video.author}  |  Ozetlee AI Konu Anlatımı", font=font_sub, fill="#BFDBFE")

    # Summary card
    sy = header_h + 24
    _draw_rounded_rect(draw, (48, sy, W - 48, sy + summary_h), 16, fill="#FFFFFF", outline="#DBEAFE", width=2)
    draw.text((72, sy + 18), "Video Özeti", font=font_h2, fill="#1E3A8A")
    ty = sy + 54
    for line in summary_lines:
        draw.text((72, ty), line, font=font_body, fill="#334155")
        ty += 28

    # Flowchart section
    fy = sy + summary_h + 28
    draw.text((48, fy), "Konu Akış Şeması", font=font_h2, fill="#0F172A")
    fy += 42

    card_w = 360
    card_h = 110
    gap_x = 48
    gap_y = 42
    palette = ["#EFF6FF", "#ECFEFF", "#F0FDF4", "#FEFCE8", "#FAF5FF", "#FFF1F2"]
    borders = ["#3B82F6", "#06B6D4", "#22C55E", "#EAB308", "#A855F7", "#F43F5E"]

    for idx, node in enumerate(nodes):
        row = idx // 3
        col = idx % 3
        x1 = 48 + col * (card_w + gap_x)
        y1 = fy + row * (card_h + gap_y)
        x2 = x1 + card_w
        y2 = y1 + card_h

        _draw_rounded_rect(
            draw,
            (x1, y1, x2, y2),
            14,
            fill=palette[idx % len(palette)],
            outline=borders[idx % len(borders)],
            width=2,
        )
        badge_x1, badge_y1 = x1 + 14, y1 + 14
        _draw_rounded_rect(draw, (badge_x1, badge_y1, badge_x1 + 32, badge_y1 + 26), 8, fill=borders[idx % len(borders)])
        draw.text((badge_x1 + 10, badge_y1 + 3), str(idx + 1), font=font_node, fill="#FFFFFF")

        node_lines = _wrap_text(node, 30)[:3]
        ny = y1 + 16
        for nline in node_lines:
            draw.text((x1 + 58, ny), nline, font=font_node, fill="#0F172A")
            ny += 25

        # Draw arrow to next node in same row
        if col < 2 and idx + 1 < len(nodes):
            ax1 = x2 + 6
            ax2 = x2 + gap_x - 8
            ay = (y1 + y2) // 2
            draw.line([(ax1, ay), (ax2, ay)], fill="#64748B", width=3)
            draw.polygon([(ax2, ay), (ax2 - 10, ay - 6), (ax2 - 10, ay + 6)], fill="#64748B")

    img.save(out_path, format="PNG")
    return out_path


def generate_key_concepts_card(lesson: StructuredLesson, out_path: Path) -> Path:
    """Create a PNG visual card summarizing sections and key takeaways."""
    W = 1280
    sections = lesson.sections[:6]
    takeaways = lesson.key_takeaways[:5]

    font_title = _load_font(28, bold=True)
    font_h2 = _load_font(20, bold=True)
    font_body = _load_font(17, bold=False)
    font_small = _load_font(15, bold=True)

    sec_heights = []
    for s in sections:
        lines = _wrap_text(s.explanation, 88)[:4]
        sec_heights.append(62 + len(lines) * 24)

    takeaway_lines_all = []
    for t in takeaways:
        takeaway_lines_all.extend(_wrap_text(f"• {t}", 92)[:2])

    H = 120 + sum(sec_heights) + len(sections) * 18 + 90 + len(takeaway_lines_all) * 26 + 60
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, W, 86], fill="#0F766E")
    draw.text((48, 25), "Bölüm Özetleri ve Ana Çıkarımlar", font=font_title, fill="#FFFFFF")

    y = 110
    for idx, s in enumerate(sections):
        sh = sec_heights[idx]
        _draw_rounded_rect(draw, (48, y, W - 48, y + sh), 12, fill="#F8FAFC", outline="#CBD5E1", width=1)
        ts = f" [{s.timestamp}]" if s.timestamp else ""
        draw.text((70, y + 14), f"{idx + 1}. {s.heading}{ts}", font=font_h2, fill="#0F172A")
        ey = y + 48
        for line in _wrap_text(s.explanation, 88)[:4]:
            draw.text((70, ey), line, font=font_body, fill="#334155")
            ey += 24
        y += sh + 18

    if takeaway_lines_all:
        th = 64 + len(takeaway_lines_all) * 26
        _draw_rounded_rect(draw, (48, y + 8, W - 48, y + 8 + th), 14, fill="#FEFCE8", outline="#FACC15", width=2)
        draw.text((70, y + 22), "Önemli Çıkarımlar", font=font_h2, fill="#854D0E")
        ty = y + 56
        for line in takeaway_lines_all:
            draw.text((70, ty), line, font=font_small, fill="#713F12")
            ty += 26

    img.save(out_path, format="PNG")
    return out_path


def _sanitize_slug(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text).strip("_")
    return slug[:40] or "video"


def export_lesson_package(lesson: StructuredLesson, video: VideoData, output_dir: Path) -> Tuple[Path, Path]:
    """Generate PNG visuals, HTML report, and Markdown file in a dedicated subfolder."""
    folder_name = f"{video.video_id}_{_sanitize_slug(video.title)}"
    target_dir = output_dir / folder_name
    target_dir.mkdir(parents=True, exist_ok=True)

    flow_img = generate_flow_infographic(lesson, video, target_dir / "akis_semasi.png")
    cards_img = generate_key_concepts_card(lesson, target_dir / "ozet_karti.png")

    # Mermaid flowchart
    nodes = lesson.diagram_nodes or [s.heading for s in lesson.sections[:5]]
    mermaid_lines = ["flowchart LR"]
    for i, node in enumerate(nodes):
        safe_label = node.replace('"', "'")
        mermaid_lines.append(f'    N{i}["{safe_label}"]')
        if i > 0:
            mermaid_lines.append(f"    N{i-1} --> N{i}")
    mermaid_code = "\n".join(mermaid_lines)

    # Save Markdown
    md_parts = [
        f"# {lesson.title}\n",
        f"> **Video:** [{video.title}]({video.url})  \n> **Kanal:** {video.author}\n",
        "## Özet\n",
        f"{lesson.summary}\n",
        f"![Konu Akış Şeması]({flow_img.name})\n",
        "## Akış Diyagramı\n",
        f"```mermaid\n{mermaid_code}\n```\n",
        "## Konu Anlatımı\n",
    ]
    for i, sec in enumerate(lesson.sections, 1):
        ts = f" *({sec.timestamp})*" if sec.timestamp else ""
        md_parts.append(f"### {i}. {sec.heading}{ts}\n")
        md_parts.append(f"{sec.explanation}\n")
        for kp in sec.key_points:
            md_parts.append(f"- {kp}")
        md_parts.append("")

    md_parts.append(f"![Bölüm Özetleri ve Ana Çıkarımlar]({cards_img.name})\n")
    if lesson.key_takeaways:
        md_parts.append("## Önemli Çıkarımlar\n")
        for kt in lesson.key_takeaways:
            md_parts.append(f"- {kt}")

    md_path = target_dir / "konu_anlatimi.md"
    md_path.write_text("\n".join(md_parts), encoding="utf-8")

    # Save HTML
    sections_html = []
    for i, sec in enumerate(lesson.sections, 1):
        ts_badge = f'<span class="badge">{html.escape(sec.timestamp)}</span>' if sec.timestamp else ""
        points_html = "".join(f"<li>{html.escape(kp)}</li>" for kp in sec.key_points)
        ul_block = f"<ul>{points_html}</ul>" if points_html else ""
        sections_html.append(
            f"""
            <div class="section-card">
                <h3>{i}. {html.escape(sec.heading)} {ts_badge}</h3>
                <p>{html.escape(sec.explanation)}</p>
                {ul_block}
            </div>
            """
        )

    takeaways_html = "".join(f"<li>{html.escape(kt)}</li>" for kt in lesson.key_takeaways)

    html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(lesson.title)} — Ozetlee</title>
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 32px 16px; }}
    .container {{ max-width: 980px; margin: 0 auto; background: #fff; border-radius: 16px; box-shadow: 0 10px 30px rgba(15,23,42,0.08); overflow: hidden; }}
    .hero {{ background: linear-gradient(135deg, #1e3a8a, #0f766e); color: #fff; padding: 36px 40px; }}
    .hero h1 {{ margin: 0 0 10px; font-size: 28px; }}
    .hero a {{ color: #bfdbfe; text-decoration: none; }}
    .content {{ padding: 32px 40px; }}
    .summary-box {{ background: #eff6ff; border-left: 5px solid #2563eb; padding: 18px 22px; border-radius: 8px; margin-bottom: 28px; line-height: 1.6; }}
    .visual {{ width: 100%; border-radius: 12px; border: 1px solid #e2e8f0; margin: 18px 0 28px; }}
    .section-card {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 20px 24px; margin-bottom: 18px; }}
    .section-card h3 {{ margin-top: 0; color: #1e293b; }}
    .badge {{ background: #dbeafe; color: #1e40af; font-size: 13px; padding: 3px 10px; border-radius: 999px; margin-left: 8px; font-weight: 600; }}
    .takeaways {{ background: #fefce8; border: 1px solid #fde047; border-radius: 12px; padding: 20px 26px; margin-top: 24px; }}
    .footer {{ text-align: center; color: #64748b; font-size: 13px; padding: 18px; border-top: 1px solid #e2e8f0; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="hero">
      <h1>{html.escape(lesson.title)}</h1>
      <div>Kanal: {html.escape(video.author)} &nbsp;|&nbsp; <a href="{html.escape(video.url)}" target="_blank">YouTube'da İzle ↗</a></div>
    </div>
    <div class="content">
      <div class="summary-box">
        <strong>Özet:</strong><br/>{html.escape(lesson.summary)}
      </div>

      <h2>Görsel Akış Şeması</h2>
      <img class="visual" src="{flow_img.name}" alt="Konu Akış Şeması" />

      <h2>Detaylı Konu Anlatımı</h2>
      {''.join(sections_html)}

      <h2>Konu Özeti Kartı</h2>
      <img class="visual" src="{cards_img.name}" alt="Bölüm Özetleri" />

      <div class="takeaways">
        <h3>Önemli Çıkarımlar</h3>
        <ul>{takeaways_html}</ul>
      </div>
    </div>
    <div class="footer">Ozetlee ile oluşturuldu</div>
  </div>
</body>
</html>
"""
    html_path = target_dir / "konu_anlatimi.html"
    html_path.write_text(html_content, encoding="utf-8")

    return html_path, md_path
