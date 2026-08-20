"""One-off script to build a 3-slide client overview deck for QE GenAI Studio.

Run:
    .venv/bin/python build_overview_deck.py

Output: QE_GenAI_Studio_Overview.pptx in the repo root.
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

NAVY = RGBColor(0x0B, 0x2E, 0x4F)
ACCENT = RGBColor(0x1F, 0x6F, 0xC4)
MUTED = RGBColor(0x55, 0x63, 0x74)
TEXT = RGBColor(0x1F, 0x25, 0x2D)
BG = RGBColor(0xF4, 0xF6, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def add_bg(slide, color):
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0,
        Inches(13.333), Inches(7.5),
    )
    bg.line.fill.background()
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    bg.shadow.inherit = False
    slide.shapes._spTree.remove(bg._element)
    slide.shapes._spTree.insert(2, bg._element)


def add_bar(slide, color, top=Inches(0), height=Inches(0.25)):
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, top, Inches(13.333), height
    )
    bar.line.fill.background()
    bar.fill.solid()
    bar.fill.fore_color.rgb = color
    return bar


def add_text(slide, left, top, width, height, text, size=18,
             bold=False, color=TEXT, italic=False):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = "Calibri"
    return tb


def add_bullets(slide, left, top, width, height, items, size=16,
                color=TEXT, bullet_color=ACCENT):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r = p.add_run()
        r.text = "•  "
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = bullet_color
        r.font.name = "Calibri"
        r2 = p.add_run()
        r2.text = item
        r2.font.size = Pt(size)
        r2.font.color.rgb = color
        r2.font.name = "Calibri"
    return tb


def add_pillar(slide, left, top, width, height, title, body):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                  left, top, width, height)
    card.adjustments[0] = 0.06
    card.fill.solid()
    card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = RGBColor(0xDC, 0xE3, 0xED)
    card.line.width = Pt(0.75)
    card.shadow.inherit = False

    header = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                    left, top,
                                    width, Inches(0.05))
    header.line.fill.background()
    header.fill.solid()
    header.fill.fore_color.rgb = ACCENT

    add_text(slide, left + Inches(0.25), top + Inches(0.18),
             width - Inches(0.5), Inches(0.5),
             title, size=18, bold=True, color=NAVY)
    add_text(slide, left + Inches(0.25), top + Inches(0.72),
             width - Inches(0.5), height - Inches(0.9),
             body, size=13, color=MUTED)


def add_screenshot(slide, path, left, top, width, caption=None,
                   caption_below=True):
    """Place a screenshot with a subtle rounded border. Width-driven:
    height is derived from the image's native aspect ratio so it never
    distorts. Returns the picture shape."""
    pic = slide.shapes.add_picture(path, left, top, width=width)
    # Thin rounded frame behind the picture.
    frame = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, left, top, pic.width, pic.height)
    frame.adjustments[0] = 0.025
    frame.fill.background()
    frame.line.color.rgb = RGBColor(0xC9, 0xD2, 0xE0)
    frame.line.width = Pt(1.0)
    frame.shadow.inherit = False
    if caption:
        cap_top = top + pic.height + Inches(0.08)
        add_text(slide, left, cap_top, width, Inches(0.3),
                 caption, size=11, bold=True, color=MUTED)
    return pic


def slide_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    add_bg(slide, BG)
    add_bar(slide, NAVY, top=Inches(0), height=Inches(0.35))

    add_text(slide, Inches(0.55), Inches(0.55), Inches(12), Inches(0.35),
             "QUALITY ENGINEERING  ·  GENERATIVE AI",
             size=12, bold=True, color=ACCENT)
    add_text(slide, Inches(0.55), Inches(0.9), Inches(8), Inches(0.9),
             "QE GenAI Studio", size=38, bold=True, color=NAVY)
    add_text(slide, Inches(0.55), Inches(1.7), Inches(6.4), Inches(0.45),
             "Grounded artifact generation and document chat for QE teams",
             size=14, color=MUTED)

    add_bullets(
        slide, Inches(0.55), Inches(2.35), Inches(6.2), Inches(2.5),
        [
            "Generate test cases, user stories, and automation from "
            "curated examples — grounded in your team's past work.",
            "Chat with your own document KBs and the curated "
            "generate-path stores, with inline citations.",
            "Local-first: runs on the analyst's laptop with OpenAI "
            "or Ollama.",
        ],
        size=12,
    )

    # Right column: home screenshot (top). At width 6.0 in, native aspect
    # produces ~3.7 in height, leaving room for KB screenshot below.
    add_screenshot(
        slide, "assets/deck/home.png",
        left=Inches(6.95), top=Inches(0.95), width=Inches(6.0),
        caption="Home  ·  one-click entry to Generate, KB Chat, and Add Context",
    )

    # Bottom-left: KB screenshot, scaled to fit remaining vertical.
    # width=5.6 in → ~3.45 in tall.
    add_screenshot(
        slide, "assets/deck/kb.png",
        left=Inches(0.55), top=Inches(4.85), width=Inches(5.6),
        caption="Knowledge Base Chat  ·  user KBs + read-only domain stores",
    )

    # Bottom-right: small value-prop panel under the home screenshot.
    panel_left = Inches(6.95)
    panel_top = Inches(4.85)
    panel_w = Inches(6.0)
    panel_h = Inches(2.15)
    panel = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                   panel_left, panel_top, panel_w, panel_h)
    panel.adjustments[0] = 0.08
    panel.fill.solid()
    panel.fill.fore_color.rgb = WHITE
    panel.line.color.rgb = RGBColor(0xDC, 0xE3, 0xED)
    panel.line.width = Pt(0.75)
    panel.shadow.inherit = False

    add_text(slide, panel_left + Inches(0.25), panel_top + Inches(0.15),
             panel_w - Inches(0.5), Inches(0.4),
             "Under the hood", size=14, bold=True, color=NAVY)
    add_bullets(
        slide, panel_left + Inches(0.25), panel_top + Inches(0.55),
        panel_w - Inches(0.5), panel_h - Inches(0.65),
        [
            "Hybrid BM25 + dense retrieval, cross-encoder rerank, MMR.",
            "Parent-document expansion + per-file summaries for long docs.",
            "Thumbs-up feedback biases future retrieval automatically.",
        ],
        size=11,
    )

    add_bar(slide, ACCENT, top=Inches(7.25), height=Inches(0.25))
    add_text(slide, Inches(0.55), Inches(7.28), Inches(12), Inches(0.2),
             "Client overview", size=10, bold=True, color=WHITE)


def slide_capabilities(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, BG)
    add_bar(slide, NAVY, top=Inches(0), height=Inches(0.35))

    add_text(slide, Inches(0.7), Inches(0.55), Inches(12), Inches(0.6),
             "What the platform does", size=32, bold=True, color=NAVY)
    add_text(slide, Inches(0.7), Inches(1.1), Inches(12), Inches(0.4),
             "Three capabilities on one unified retrieval engine",
             size=16, color=MUTED, italic=True)

    top = Inches(1.75)
    card_w = Inches(4.1)
    card_h = Inches(4.7)
    gap = Inches(0.15)
    left0 = Inches(0.55)

    add_pillar(
        slide, left0, top, card_w, card_h,
        "Artifact generation",
        "Seed a domain (Requirements → Test Cases, "
        "Epic → User Story, Manual → Automation) with curated "
        "examples, then generate new artifacts grounded in your team's "
        "past work.\n\n"
        "Augment any generation run with one or more application "
        "knowledge bases — architecture, wireframes, page specs — "
        "so output reflects the specific app under test.\n\n"
        "Thumbs-up / thumbs-down feedback biases future retrieval.",
    )
    add_pillar(
        slide, left0 + card_w + gap, top, card_w, card_h,
        "Knowledge Base chat",
        "Create named KBs, drop in PDFs, Word, PowerPoint, Markdown, "
        "and images. Ingestion builds parent / child chunks, per-page "
        "summaries, and a per-file executive summary.\n\n"
        "Chat with single or multiple KBs at once. Answers carry "
        "inline citations and a full References panel with similarity "
        "scores, so every claim is traceable.\n\n"
        "The curated generate-path stores are surfaced as read-only "
        "domain sources in the same chat UI.",
    )
    add_pillar(
        slide, left0 + 2 * (card_w + gap), top, card_w, card_h,
        "Unified retrieval engine",
        "Both worlds share one pipeline:\n"
        "  • Hybrid BM25 + dense with RRF fusion\n"
        "  • Cross-encoder rerank\n"
        "  • MMR diversification\n"
        "  • Priority boost from feedback\n"
        "  • Parent-document expansion (KB)\n\n"
        "Optional HyDE query expansion for terse questions.\n\n"
        "Every knob is runtime-editable per pipeline from the "
        "Settings page — no restart needed.",
    )

    add_bar(slide, ACCENT, top=Inches(7.25), height=Inches(0.25))


def slide_architecture(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, BG)
    add_bar(slide, NAVY, top=Inches(0), height=Inches(0.35))

    add_text(slide, Inches(0.7), Inches(0.55), Inches(12), Inches(0.6),
             "Architecture and tech stack", size=32, bold=True, color=NAVY)
    add_text(slide, Inches(0.7), Inches(1.1), Inches(12), Inches(0.4),
             "Local-first, modular, observable",
             size=16, color=MUTED, italic=True)

    layers = [
        ("Presentation",
         "Dash + dbc UI  ·  left-nav routing  ·  live ingestion progress  ·  multi-KB chat"),
        ("Orchestration",
         "TestCaseGenerator  ·  KBChatEngine  ·  MultiSource fan-out  ·  Feedback loop"),
        ("Retrieval",
         "HybridRetriever  ·  BM25 + dense + RRF  ·  Cross-encoder rerank  ·  MMR  ·  HyDE"),
        ("Models",
         "LLM: OpenAI (gpt-4 class) or Ollama  ·  Embeddings: MiniLM  ·  Reranker: ms-marco  ·  Images: CLIP"),
        ("Storage",
         "ChromaDB on disk per KB + shared generate store  ·  BM25 pickle sidecars  ·  Parent-doc JSON  ·  Uploaded file archive"),
    ]

    left = Inches(0.7)
    top = Inches(1.75)
    width = Inches(12)
    row_h = Inches(0.75)
    label_w = Inches(2.3)

    for i, (label, body) in enumerate(layers):
        y = top + row_h * i
        lbl_box = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, left, y + Inches(0.05),
            label_w, row_h - Inches(0.2),
        )
        lbl_box.adjustments[0] = 0.25
        lbl_box.fill.solid()
        lbl_box.fill.fore_color.rgb = NAVY
        lbl_box.line.fill.background()
        lbl_box.shadow.inherit = False
        tf = lbl_box.text_frame
        tf.margin_left = Inches(0.15)
        tf.margin_right = Inches(0.15)
        p = tf.paragraphs[0]
        p.alignment = 1  # center
        r = p.add_run()
        r.text = label
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = WHITE
        r.font.name = "Calibri"

        add_text(slide, left + label_w + Inches(0.3),
                 y + Inches(0.12),
                 width - label_w - Inches(0.3), row_h - Inches(0.2),
                 body, size=14, color=TEXT)

    panel_top = Inches(5.75)
    panel_h = Inches(1.3)
    panel = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, left, panel_top, width, panel_h)
    panel.adjustments[0] = 0.06
    panel.fill.solid()
    panel.fill.fore_color.rgb = WHITE
    panel.line.color.rgb = RGBColor(0xDC, 0xE3, 0xED)
    panel.line.width = Pt(0.75)
    panel.shadow.inherit = False

    add_text(slide, left + Inches(0.3), panel_top + Inches(0.15),
             width - Inches(0.6), Inches(0.4),
             "Why this approach", size=16, bold=True, color=NAVY)
    add_text(
        slide, left + Inches(0.3), panel_top + Inches(0.55),
        width - Inches(0.6), Inches(0.8),
        "Curated examples give grounded, style-consistent output. "
        "Multi-stage hybrid retrieval lifts recall on terse queries while "
        "the cross-encoder keeps precision high. The same engine powers "
        "generation and chat, so a single tuning decision propagates across "
        "both workflows.",
        size=13, color=MUTED,
    )

    add_bar(slide, ACCENT, top=Inches(7.25), height=Inches(0.25))


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide_title(prs)
    slide_capabilities(prs)
    slide_architecture(prs)

    out = "QE_GenAI_Studio_Overview.pptx"
    prs.save(out)
    print(f"Wrote {out} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
