"""Create Fookin Clipped's Stripe products and prices (idempotent).

Same Stripe account as Cartelo is fine: lookup keys and metadata are
namespaced `fookin_clipped_*` / app=fookin_clipped so the two products
never collide. Each app still gets its OWN webhook endpoint + signing
secret in Stripe.

Usage, from app/ with your Stripe secret key in the environment
(test key first, sk_test_... — never paste it in chat):

    STRIPE_SECRET_KEY=sk_test_... python scripts/setup_stripe.py

Prints STRIPE_PRICE_* lines to paste into the engine .env / Render env.
Re-running reuses prices with the same lookup keys. Stripe prices are
immutable; to change a price, edit services/plans.py and bump the
lookup-key suffix.
"""

import os
import sys

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from services.plans import PLANS  # noqa: E402

API = "https://api.stripe.com/v1"
KEY = os.environ.get("STRIPE_SECRET_KEY", "")


def post(path: str, data: dict) -> dict:
    r = httpx.post(f"{API}{path}", data=data, auth=(KEY, ""), timeout=30)
    r.raise_for_status()
    return r.json()


def get(path: str, params: dict) -> dict:
    r = httpx.get(f"{API}{path}", params=params, auth=(KEY, ""), timeout=30)
    r.raise_for_status()
    return r.json()


def find_price(lookup_key: str) -> dict | None:
    data = get("/prices", {"lookup_keys[]": lookup_key, "active": "true"}).get("data") or []
    return data[0] if data else None


def main() -> None:
    if not KEY:
        sys.exit("Set STRIPE_SECRET_KEY first (use a test key, sk_test_..., to start).")
    mode = "TEST" if KEY.startswith("sk_test_") else "LIVE"
    print(f"# Stripe {mode} mode — paste into engine .env / Render env")
    for plan_id in ("creator", "pro"):
        plan = PLANS[plan_id]
        product = None
        for interval, amount in (
            ("monthly", plan["monthly_price"]),
            ("yearly", plan["yearly_price"]),
        ):
            lookup_key = f"fookin_clipped_{plan_id}_{interval}"
            existing = find_price(lookup_key)
            if existing:
                price_id = existing["id"]
            else:
                if product is None:
                    product = post("/products", {
                        "name": f"Fookin Clipped {plan['name']}",
                        "description": "; ".join(plan["features"]),
                        "metadata[app]": "fookin_clipped",
                        "metadata[plan]": plan_id,
                    })
                price = post("/prices", {
                    "product": product["id"],
                    "currency": "usd",
                    "unit_amount": str(round(amount * 100)),
                    "recurring[interval]": "month" if interval == "monthly" else "year",
                    "lookup_key": lookup_key,
                    "metadata[app]": "fookin_clipped",
                    "metadata[plan]": plan_id,
                })
                price_id = price["id"]
            print(f"STRIPE_PRICE_{plan_id.upper()}_{interval.upper()}={price_id}")
    print(
        "\nAlso set STRIPE_SECRET_KEY + STRIPE_PUBLISHABLE_KEY in the engine env, "
        "and create a SEPARATE webhook endpoint for Fookin Clipped in Stripe "
        "(https://<engine-url>/billing/webhook; events: checkout.session.completed, "
        "customer.subscription.created/updated/deleted) — its signing secret goes in "
        "STRIPE_WEBHOOK_SECRET. Do not reuse Cartelo's webhook secret."
    )


if __name__ == "__main__":
    main()
