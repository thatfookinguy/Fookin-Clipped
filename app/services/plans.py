"""Fookin Clipped plan definitions — single source for pricing + limits.

PROPOSED pricing (pending Chris's approval, 2026-12-17): priced against
Opus Clip (~$15-29/mo for clipping alone) + a scheduler (~$15-30/mo).
Yearly = 10x monthly (two months free), same pattern as Cartelo.
"""

PLANS = {
    "free": {
        "name": "Free",
        "monthly_price": 0,
        "yearly_price": 0,
        "clips_per_month": 3,
        "source_minutes_per_month": 30,
        "features": ["3 clips/mo", "Karaoke captions", "Watermark"],
    },
    "creator": {
        "name": "Creator",
        "monthly_price": 19.99,
        "yearly_price": 199.99,
        "clips_per_month": 30,
        "source_minutes_per_month": 300,
        "features": [
            "30 clips/mo",
            "Hook titles + caption styles",
            "Face-aware crop, silence trim",
            "Schedule to TikTok/IG/FB/YouTube/X",
            "No watermark",
        ],
    },
    "pro": {
        "name": "Pro",
        "monthly_price": 29.99,
        "yearly_price": 299.99,
        "clips_per_month": 100,
        "source_minutes_per_month": 1000,
        "features": [
            "100 clips/mo",
            "Everything in Creator",
            "Brand kit + ad pack",
            "Priority rendering",
        ],
    },
}
