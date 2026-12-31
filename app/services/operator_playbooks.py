"""Operator skills/playbooks — engraved know-how, selected per request.

Each playbook: when to use, efficient defaults (model/duration/
orientation to avoid wasted retries/spend), prompt template,
negative prompt, checklist. Injected into Operator's system prompt
only when relevant (max 3) to keep tokens lean.
"""
from typing import Any, Dict, List

PLAYBOOKS: Dict[str, Dict[str, Any]] = {
 "fookin_hd": {
  "title": "Fookin HD realistic video",
  "keywords": ["realistic", "hd", "video", "cinematic", "product", "person", "sneaker", "ad"],
  "defaults": {"model": "kling-4.0-text-to-video", "duration": 5, "orientation": "vertical", "quality": "hd"},
  "template": "[subject + action], shot on ARRI Alexa 65, 85mm lens, shallow depth of field, golden key light + rim light, catchlight in eyes, slow dolly-in, one continuous take, natural skin texture with pores, subtle film grain, 1080x1920 vertical",
  "negative": "cartoon, CGI look, plastic skin, warped hands, extra fingers, text, watermark, logo, blurry, low-res, goofy proportions",
  "rules": ["One subject, one action, one camera move per clip — multi-action prompts cause retries",
            "Describe light + lens + motion every time; never write just 'realistic 8K'",
            "5s default; only go longer when the action needs it (cost scales with duration)",
            "Fix one variable per retry: subject, light, or motion — never all three"]},
 "cartoon_styles": {
  "title": "Cartoon style art (same-style, original characters)",
  "keywords": ["cartoon", "animated", "animation", "2d", "cel", "slapstick", "monster", "retro cartoon", "cut-paper", "flat"],
  "defaults": {"model": "kling-4.0-text-to-video", "duration": 5, "orientation": "vertical", "quality": "hd"},
  "template": "[original character + gag/action], [style: flat 2D cel animation | cut-paper collage | retro rubber-hose | gross-out monster cartoon | prime-time sitcom flat style], bold outlines, limited palette, squash-and-stretch, exaggerated expressions, clean background, vertical 9:16",
  "negative": "photorealistic, 3D render, copyrighted characters, logos, text, watermark, muddy colors",
  "rules": ["Name the STYLE generically, invent original characters — never copy exact copyrighted characters/shows for commercial posts",
            "Lock character description word-for-word across scenes for consistency",
            "One gag per clip; punchline in last second",
            "Flat styles render cleaner at Fast quality — save HD spend for realistic"]},
 "viral_hook": {
  "title": "Viral hook (first 2 seconds)",
  "keywords": ["viral", "hook", "views", "reel", "tiktok", "short", "caption", "post"],
  "defaults": {"duration": 5, "orientation": "vertical"},
  "template": "HOOK (0-2s, on-screen text + spoken): '[Stop/Still/Nobody tells you] + [pain]?' -> DEMO (2-20s): show result first, then how -> PAYOFF + CTA (last 3s): '[result]. Link in bio / comment KEYWORD'",
  "negative": "slow intro, logo first, 'hey guys', vague promise, fake results/sales claims",
  "rules": ["Result or pain in frame 1; brand/logo never first",
            "On-screen text readable muted; captions burned in",
            "One idea per video; end with a comment question",
            "Series > singles: same hook format daily beats random posts"]},
 "ad": {
  "title": "Ad creative that converts",
  "keywords": ["ad", "sell", "product", "offer", "affiliate", "convert", "promo", "shop"],
  "defaults": {"model": "kling-4.0-text-to-video", "duration": 5, "orientation": "vertical", "quality": "hd"},
  "template": "Problem close-up (2s) -> product in use, hands-on demo (5s) -> before/after or result (3s) -> offer + CTA on screen. Voiceover: '[pain]? [product] [mechanism]. [offer]. Tap to get yours.'",
  "negative": "fake discount, fake scarcity, fake reviews, medical/income claims, logo watermark",
  "rules": ["Show the product working, not floating renders",
            "Real price/offer only — never invent discounts or scarcity",
            "UGC style (phone look) usually beats polished for cold traffic; test both",
            "One CTA, repeated in caption + pinned comment"]},
 "coloring": {
  "title": "Coloring book pages that sell",
  "keywords": ["coloring", "colouring", "book", "pages", "kdp", "etsy", "printable"],
  "defaults": {"orientation": "square", "quality": "hd"},
  "template": "[theme subject], bold clean black outlines, white background, no shading, no grayscale, large open areas to color, centered composition, cute/simple for kids | intricate detail for adults",
  "negative": "logos, trademarks, branded clothing/shoes, text, letters, shading, gray fill, watermark, scary for kids",
  "rules": ["No logos/trademarks/branded items ever (KDP/Etsy rejection + legal)",
            "Kids = bold thick lines, big shapes; adults = intricate patterns",
            "Consistent style string on every page; vary subject only",
            "20 pages default; cover sells it — spend effort there"]},
 "lipsync": {
  "title": "Lipsync / talking avatar",
  "keywords": ["lipsync", "lip sync", "talking", "avatar", "voice", "speak", "face"],
  "defaults": {"orientation": "vertical", "quality": "hd"},
  "template": "Face: front-facing, mouth visible, neutral expression, good light. Audio: clean voice, no music under speech, under 30s per take. Script: hook line first, short sentences.",
  "negative": "side profile, sunglasses, hand over mouth, echoey audio, music louder than voice",
  "rules": ["Clean audio decides quality more than model choice",
            "Short takes (<30s) sync better and retry cheaper",
            "Only use faces/voices you own or have rights to",
            "Captions on — most views are muted"]},
 "caption": {
  "title": "Captions + hashtags",
  "keywords": ["caption", "hashtag", "description", "title", "post text"],
  "defaults": {},
  "template": "[Hook line with keyword] 👇\n[1-line value/demo]\n[CTA: comment KEYWORD / link in bio]\n#niche #specific #broad (5-8 total, mix sizes)",
  "negative": "hashtag spam 30+, fake claims, engagement bait that breaks platform rules",
  "rules": ["First line = searchable keyword + hook",
            "5-8 hashtags: 2 niche, 3 specific, 2 broad",
            "Pinned comment asks a question; reply to early comments fast",
            "Same caption adapted per platform, not identical copy-paste everywhere"]},
 "scheduler": {
  "title": "Scheduling / posting cadence",
  "keywords": ["schedule", "post", "publish", "when", "cadence", "calendar", "everywhere"],
  "defaults": {},
  "template": "1 post/day/platform minimum for growth tests, same local time, hook-format series Mon-Fri, best performer reposted with new hook after 14 days. Schedule in batches of 7.",
  "negative": "posting 10x one day then silent, identical file+caption spam across accounts, buying engagement",
  "rules": ["Consistency beats volume spikes; batch-create weekly",
            "Approval tap before publish — check caption/account/time",
            "Repurpose winners: new hook, same core demo",
            "Track saves/shares/comments over raw views"]},
}

def select(message: str, limit: int = 3) -> List[str]:
    t = (message or "").lower()
    scored = [(sum(1 for k in p["keywords"] if k in t), name)
              for name, p in PLAYBOOKS.items()]
    return [n for s, n in sorted(scored, reverse=True) if s > 0][:limit]

def prompt_block(names: List[str]) -> str:
    if not names:
        return ""
    out = ["\nPlaybooks to follow for this request:"]
    for n in names:
        p = PLAYBOOKS[n]
        out.append(f"\n[{p['title']}] defaults={p['defaults']}")
        out.append(f"Template: {p['template']}")
        out.append(f"Negative: {p['negative']}")
        out.extend(f"- {r}" for r in p["rules"])
    out.append("\nEfficiency: use defaults unless user asks otherwise; "
               "propose ONE strong generation, not variants, to save spend/retries.")
    return "\n".join(out)

def public_list() -> List[Dict[str, Any]]:
    return [{"id": k, "title": v["title"], "defaults": v["defaults"],
             "template": v["template"], "negative": v["negative"],
             "rules": v["rules"]} for k, v in PLAYBOOKS.items()]
