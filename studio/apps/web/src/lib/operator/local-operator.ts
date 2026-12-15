import type { OperatorMessage, OperatorResponse } from "./types";
import { routeDeskPrompt, extractUrl } from "../../components/marketxyn/brand";

/** Offline / fallback operator — routes and drafts without cloud. */
export function localOperatorReply(
  text: string,
  _history: OperatorMessage[] = [],
): OperatorResponse {
  const t = text.trim();
  const lower = t.toLowerCase();
  const url = extractUrl(t);
  const studio = routeDeskPrompt(t);

  const actions: OperatorResponse["actions"] = [];

  if (studio && studio !== "home") {
    actions.push({ type: "navigate", studio });
  }

  // Clip path
  if (studio === "clips" || /youtube|youtu\.be|tiktok|clip/.test(lower)) {
    return {
      reply: url
        ? `Got it — opening Clip pack for:\n${url}\n\nI’ll pull highlights + captions once the engine is up. You can also drop more context (length, style, platform).`
        : "Paste a YouTube or video URL and I’ll open Clip pack. Optional: target length, platform (Shorts / Reels / TikTok), and tone.",
      actions,
    };
  }

  // Affiliate / Ad Pack
  if (studio === "affiliate" || /affiliate|offer|ad pack|cta|campaign/.test(lower)) {
    return {
      reply: url
        ? `Routing to Ad Pack with:\n${url}\n\nI’ll draft hooks, primary text, and creative directions. Add product angle or audience if you have them.`
        : "Drop an affiliate or product link (or describe the offer) and I’ll open Ad Pack + draft the first set of ads.",
      actions,
    };
  }

  // Publish
  if (studio === "publish") {
    return {
      reply: "Opening Publish hub. Tell me the platforms and paste the core message or asset description — I’ll write platform-native captions.",
      actions,
    };
  }

  // Digital products
  if (studio === "products") {
    return {
      reply: "Digital Products studio. Describe the book/guide (topic, age range, page count, style) and I’ll outline pages + cover direction.",
      actions,
    };
  }

  // Story / video
  if (studio === "video") {
    return {
      reply: "Story & video. Give me the offer or topic and I’ll draft a short script + shot list.",
      actions,
    };
  }

  // Default helpful
  return {
    reply:
      "I can route you to Ad Pack, Clip pack, Publish hub, Digital products, or Story. Paste a link or say what you want to ship today.",
    actions: actions.length ? actions : [{ type: "navigate", studio: "affiliate" }],
  };
}
