"""Coloring Book generator — theme -> page prompts -> line-art pages -> PDF.

Real path: page prompts via OpenRouter (llm_service) when a key is set, page
images via the configured image provider (IMAGE_PROVIDER=openai|stability|
replicate + IMAGE_API_KEY, or a BYOK vault key later).
Fallback path (no keys): template prompts + locally drawn printable line-art
pattern pages (mandala/geometric outlines). Fallback pages are labeled as
placeholder line art in the PDF footer — honest stub, still printable.
PDF is assembled with a minimal built-in writer (JPEG-embedded pages), so no
extra dependency is needed.
"""
from __future__ import annotations

import asyncio
import io
import json
import math
import random
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from config.settings import settings

BOOK_LIMITS = {"free": 1, "creator": 5, "starter": 5, "pro": 20}
AUDIENCES = ("kids", "adults")
STYLES = ("cute", "bold", "intricate")
PAGE_W, PAGE_H = 900, 1273  # A4 ratio, print-ok, keeps PDF lean

_SCENES = [
    "a happy main character in a garden", "friends on an adventure together",
    "a cozy house with a big tree", "animals having a picnic",
    "a magical castle on a hill", "under the sea with friendly creatures",
    "a rocket trip to the moon", "a busy little town street",
    "in the forest among tall trees", "a birthday party with balloons",
    "playing in the rain with umbrellas", "a farm with a red barn",
    "a treasure map adventure", "a winter day building a snowman",
    "a circus performance", "a quiet reading nook",
    "a garden full of giant flowers", "a train ride through mountains",
    "a beach day with kites", "a night sky full of stars",
]


def books_dir() -> Path:
    d = settings.OUTPUT_DIR / "coloring-books"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _meta_path(book_id: str) -> Path:
    return books_dir() / book_id / "meta.json"


def load_book(book_id: str) -> Optional[Dict[str, Any]]:
    if not re.fullmatch(r"[a-f0-9]{32}", book_id or ""):
        return None
    p = _meta_path(book_id)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def _save(meta: Dict[str, Any]) -> None:
    p = _meta_path(meta["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(meta, indent=2))


def count_books_this_month(user_id: str) -> int:
    month = datetime.utcnow().strftime("%Y-%m")
    n = 0
    for p in books_dir().glob("*/meta.json"):
        try:
            m = json.loads(p.read_text())
        except Exception:
            continue
        if m.get("user_id") == user_id and str(m.get("created_at", "")).startswith(month):
            n += 1
    return n


def public_book(meta: Dict[str, Any]) -> Dict[str, Any]:
    return {k: meta.get(k) for k in (
        "id", "title", "theme", "audience", "style", "page_count", "status",
        "progress", "pages_done", "image_source", "prompt_source", "error",
        "created_at")} | {"pdf_url": f"/coloring-books/{meta['id']}/pdf"
                          if meta.get("status") == "done" else None}


def create_book(theme: str, audience: str, style: str, page_count: int,
                title: str, user_id: Optional[str]) -> Dict[str, Any]:
    meta = {
        "id": uuid.uuid4().hex, "theme": theme, "audience": audience,
        "style": style, "page_count": page_count,
        "title": title or f"{theme.title()} Coloring Book",
        "user_id": user_id, "status": "queued", "progress": 0,
        "pages_done": 0, "image_source": None, "prompt_source": None,
        "error": None, "created_at": datetime.utcnow().isoformat(),
    }
    _save(meta)
    asyncio.create_task(_run(meta["id"]))
    return meta


async def _page_prompts(meta: Dict[str, Any]) -> List[str]:
    n, theme = meta["page_count"], meta["theme"]
    style_line = {
        "cute": "cute kawaii style, big simple shapes, thick clean outlines",
        "bold": "bold thick black outlines, large open areas to color",
        "intricate": "intricate detailed line art, fine patterns and textures",
    }[meta["style"]]
    aud = "for young kids, simple and friendly" if meta["audience"] == "kids" \
        else "for adults, relaxing and detailed"
    base = (f"black and white coloring book page, {style_line}, {aud}, "
            f"pure white background, no shading, no gray, no text, "
            f"no brand logos, no trademarks, no branded clothing or shoes")
    # Real AI prompts when OpenRouter key present
    if getattr(settings, "OPENROUTER_API_KEY", None):
        try:
            from services.llm_service import llm_service
            text = await llm_service.generate(
                f"List {n} distinct coloring book page scenes about '{theme}' "
                f"({aud}). One scene per line, no numbering, each under 15 words.")
            scenes = [s.strip(" -*0123456789.") for s in text.splitlines() if s.strip()]
            if len(scenes) >= max(3, n // 2):
                meta["prompt_source"] = "openrouter"
                scenes = (scenes * ((n // len(scenes)) + 1))[:n]
                return [f"{s}, {theme} theme, {base}" for s in scenes]
        except Exception as e:
            logger.warning(f"Coloring prompts via LLM failed, template fallback: {e}")
    meta["prompt_source"] = "template"
    return [f"{theme}: {_SCENES[i % len(_SCENES)]} (variation {i // len(_SCENES) + 1}), {base}"
            for i in range(n)]


def _line_art_page(seed: int, style: str, caption: str) -> bytes:
    """Locally drawn printable line-art pattern (fallback, labeled)."""
    from PIL import Image, ImageDraw
    rng = random.Random(seed)
    img = Image.new("RGB", (PAGE_W, PAGE_H), "white")
    d = ImageDraw.Draw(img)
    lw = {"cute": 10, "bold": 14, "intricate": 4}[style]
    cx, cy = PAGE_W // 2, PAGE_H // 2 - 60
    rings = {"cute": 4, "bold": 3, "intricate": 8}[style]
    petals0 = rng.choice([8, 10, 12, 16])
    for r_i in range(rings, 0, -1):
        R = int(120 + r_i * (420 / rings))
        petals = petals0 + (rings - r_i) * 2
        for k in range(petals):
            a = 2 * math.pi * k / petals + r_i * 0.15
            px, py = cx + R * 0.72 * math.cos(a), cy + R * 0.72 * math.sin(a)
            pr = R * 0.30
            d.ellipse([px - pr, py - pr, px + pr, py + pr], outline="black", width=lw)
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline="black", width=lw)
    d.ellipse([cx - 90, cy - 90, cx + 90, cy + 90], outline="black", width=lw)
    # corner motifs
    for (x, y) in [(140, 140), (PAGE_W - 140, 140), (140, PAGE_H - 300), (PAGE_W - 140, PAGE_H - 300)]:
        for rr in (70, 45, 20):
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline="black", width=max(3, lw - 2))
    d.rectangle([50, 50, PAGE_W - 50, PAGE_H - 50], outline="black", width=lw)
    try:
        from PIL import ImageFont
        font = ImageFont.load_default(size=34)
        small = ImageFont.load_default(size=24)
    except Exception:
        font = small = None
    cap = caption[:70]
    d.text(((PAGE_W - d.textlength(cap, font=font)) / 2, PAGE_H - 190), cap,
           fill="black", font=font)
    note = "Placeholder line art - add an image provider key for AI pages"
    d.text(((PAGE_W - d.textlength(note, font=small)) / 2, PAGE_H - 130), note,
           fill=(120, 120, 120), font=small)
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def _cover_page(meta: Dict[str, Any]) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (PAGE_W, PAGE_H), (24, 8, 40))
    d = ImageDraw.Draw(img)
    for rr in range(520, 80, -70):
        d.ellipse([PAGE_W//2-rr, 620-rr, PAGE_W//2+rr, 620+rr],
                  outline=(168, 85, 247), width=6)
    try:
        big = ImageFont.load_default(size=92); mid = ImageFont.load_default(size=44)
    except Exception:
        big = mid = None
    def center(text, y, font, fill):
        # wrap crudely by words
        words, lines, cur = text.split(), [], ""
        for w in words:
            if d.textlength(cur + " " + w, font=font) > PAGE_W - 160 and cur:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur: lines.append(cur)
        for ln in lines:
            d.text(((PAGE_W - d.textlength(ln, font=font)) / 2, y), ln, fill=fill, font=font)
            y += (font.size + 18) if font else 40
        return y
    y = center(meta["title"], 1050, big, "white")
    center(f"{meta['page_count']} coloring pages · {meta['audience']} · {meta['style']}",
           y + 30, mid, (216, 180, 254))
    center("Made with Fookin Clipped", PAGE_H - 160, mid, (168, 85, 247))
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _assemble_pdf(pages_jpeg, out: Path) -> None:  # [(jpeg, bilevel)]
    """Minimal PDF writer: one full-page JPEG per page (A4)."""
    objs: List[bytes] = []
    def add(body: bytes) -> int:
        objs.append(body); return len(objs)
    page_ids = []
    content_ids = []
    image_ids = []
    import zlib
    from PIL import Image
    for jpg, bilevel in pages_jpeg:
        im = Image.open(io.BytesIO(jpg))
        if bilevel:
            # 1-bit packed line art: tiny PDF, crisp print
            bw = im.convert("L").point(lambda v: 255 if v > 180 else 0).convert("1")
            raw = zlib.compress(bw.tobytes(), 9)
            image_ids.append(add(
                b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
                b"/ColorSpace /DeviceGray /BitsPerComponent 1 /Filter /FlateDecode "
                b"/Length %d >>\nstream\n" % (bw.width, bw.height, len(raw)) + raw + b"\nendstream"))
        else:
            image_ids.append(add(
                b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
                b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
                b"/Length %d >>\nstream\n" % (im.width, im.height, len(jpg)) + jpg + b"\nendstream"))
    for img_id in image_ids:
        stream = b"q 595 0 0 842 0 0 cm /Im0 Do Q"
        content_ids.append(add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"))
    pages_id_placeholder = None
    for img_id, content_id in zip(image_ids, content_ids):
        page_ids.append(add(
            b"<< /Type /Page /Parent PAGES_ID 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>"
            % (img_id, content_id)))
    kids = b" ".join(b"%d 0 R" % i for i in page_ids)
    pages_id = add(b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % len(page_ids))
    catalog_id = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)
    out_bytes = io.BytesIO()
    out_bytes.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(out_bytes.tell())
        body = body.replace(b"PAGES_ID", str(pages_id).encode())
        out_bytes.write(b"%d 0 obj\n" % i + body + b"\nendobj\n")
    xref = out_bytes.tell()
    out_bytes.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for off in offsets:
        out_bytes.write(b"%010d 00000 n \n" % off)
    out_bytes.write(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                    % (len(objs) + 1, catalog_id, xref))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(out_bytes.getvalue())


async def _run(book_id: str) -> None:
    meta = load_book(book_id)
    if not meta:
        return
    try:
        meta["status"] = "generating"; _save(meta)
        prompts = await _page_prompts(meta)
        meta["prompts"] = prompts; _save(meta)
        provider = (getattr(settings, "IMAGE_PROVIDER", "none") or "none").lower()
        use_ai = (provider in ("openai", "stability", "replicate") and
                  bool(getattr(settings, "IMAGE_API_KEY", None))) or \
            (provider == "muapi" and
             bool(getattr(settings, "MUAPI_API_KEY", "")))
        meta["image_source"] = provider if use_ai else "local-line-art"
        pages = [(_cover_page(meta), False)]
        book_dir = books_dir() / book_id
        for i, prompt in enumerate(prompts):
            jpg = None
            if use_ai:
                try:
                    from services.image_service import image_service
                    p = book_dir / f"page-{i+1:02d}.png"
                    await image_service.provider.generate(prompt, p, size="1024x1024")
                    from PIL import Image
                    im = Image.open(p).convert("RGB").resize((PAGE_W, PAGE_H))
                    buf = io.BytesIO(); im.save(buf, "JPEG", quality=88)
                    jpg = buf.getvalue()
                except Exception as e:
                    logger.warning(f"AI page {i+1} failed, local fallback: {e}")
                    meta["image_source"] = f"{provider}+local-fallback"
            if jpg is None:
                caption = prompt.split(", black and white")[0]
                jpg = _line_art_page(hash((book_id, i)) & 0xffffffff,
                                     meta["style"], caption)
            pages.append((jpg, True))
            meta["pages_done"] = i + 1
            meta["progress"] = round(100 * (i + 1) / len(prompts))
            _save(meta)
        _assemble_pdf(pages, book_dir / "book.pdf")
        meta["status"] = "done"; meta["progress"] = 100; _save(meta)
        logger.success(f"Coloring book done: {meta['title']} ({meta['page_count']} pages, {meta['image_source']})")
    except Exception as e:
        logger.exception("Coloring book failed")
        meta["status"] = "failed"; meta["error"] = str(e)[:300]; _save(meta)
