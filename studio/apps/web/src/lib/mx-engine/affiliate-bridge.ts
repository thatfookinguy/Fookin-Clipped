import type {
  AffiliatePlan,
} from "../../components/editor/marketxyn/AffiliateStudioPanel";
import { createAffiliatePlan, getEngineBase } from "./client";

/**
 * Bridge Ad Pack / Offer vault UI to the engine affiliate service.
 * Falls back to a local stub plan when engine is offline.
 */
export async function runAffiliatePlan(input: {
  url?: string;
  productName?: string;
  audience?: string;
  angle?: string;
}): Promise<{ plan: AffiliatePlan; source: "engine" | "local" }> {
  try {
    const res = await createAffiliatePlan({
      url: input.url,
      product_name: input.productName,
      audience: input.audience,
      angle: input.angle,
    });

    if ("plan" in res && res.plan) {
      return { plan: res.plan as AffiliatePlan, source: "engine" };
    }

    // Job-based response — caller can poll; for now return a placeholder
    return {
      plan: {
        hooks: ["Engine job queued — refresh in a moment."],
        primary_text: [],
        ctas: [],
        angles: [],
        notes: `Job: ${JSON.stringify(res)}`,
      },
      source: "engine",
    };
  } catch {
    // Local fallback so the desk stays usable offline
    const name = input.productName || "this offer";
    return {
      plan: {
        hooks: [
          `Stop scrolling — ${name} just changed the game`,
          `Why creators are switching to ${name}`,
          `The honest take on ${name}`,
        ],
        primary_text: [
          `If you care about results, ${name} is worth a look. Link in bio.`,
        ],
        ctas: ["Shop now", "Learn more", "Get the deal"],
        angles: [input.angle || "speed + simplicity", "social proof", "risk reversal"],
        notes: `Local stub (engine offline at ${getEngineBase()})`,
      },
      source: "local",
    };
  }
}
