/** Fookin Clipped — product chrome + nav (not user brand kits) */
export const MX_BRAND = {
  name: "Fookin Clipped",
  shortName: "Fookin Clipped",
  productLine: "STUDIOS",
  tagline: "Create · Automate · Profit",
  description:
    "Your AI production desk for affiliates and creators — offers, campaigns, clips, pages, and video in one studio.",
  logoSrc: "/brand/marketxyn-logo.png",
  splashSrc: "/brand/marketxyn-splash.png",
  loadingSrc: "/brand/marketxyn-loading.gif",
  mark: "MX",
} as const;

export type MxStudioId =
  | "home"
  | "affiliate"
  | "clips"
  | "editor"
  | "video"
  | "web"
  | "offers"
  | "settings"
  | "publish"
  | "products"
  | "brand"
  | "coloring"
  | "prompt"
  | "generate"
  | "operator"
  | "account";

export type MxNavItem = {
  id: MxStudioId;
  label: string;
  icon: string;
  section: "desk" | "produce" | "grow" | "system";
  blurb: string;
  native?: boolean;
};

export const MX_NAV: MxNavItem[] = [
  {
    id: "home",
    label: "Command desk",
    icon: "◈",
    section: "desk",
    blurb: "Prompt the studio, jump into work.",
    native: true,
  },
  {
    id: "brand",
    label: "Brand kit",
    icon: "◐",
    section: "desk",
    blurb: "Your logos, clips, voice — not the software name.",
    native: true,
  },
  {
    id: "affiliate",
    label: "Ad Pack",
    icon: "◇",
    section: "desk",
    blurb: "Affiliate link → ad copy + PNG creatives.",
    native: true,
  },
  {
    id: "offers",
    label: "Offer vault",
    icon: "◎",
    section: "desk",
    blurb: "Links, products, audiences.",
    native: true,
  },
  {
    id: "clips",
    label: "Clip pack",
    icon: "▹",
    section: "produce",
    blurb: "Brief → idea fit-check → sources → clips.",
    native: true,
  },
  {
    id: "publish",
    label: "Publish hub",
    icon: "⇧",
    section: "grow",
    blurb: "Captions for IG, YouTube, Reddit, Pinterest…",
    native: true,
  },
  {
    id: "products",
    label: "Digital products",
    icon: "▦",
    section: "produce",
    blurb: "Coloring books, guides — with your brand assets.",
    native: true,
  },
  {
    id: "coloring",
    label: "Coloring Book",
    icon: "🎨",
    section: "produce",
    blurb: "Theme → printable coloring book PDF, 10-50 pages.",
    native: true,
  },
  {
    id: "prompt",
    label: "Prompt Enhancer",
    icon: "✨",
    section: "produce",
    blurb: "Plain idea → pro camera/lighting/motion prompt.",
    native: true,
  },
  {
    id: "generate",
    label: "AI Generate",
    icon: "✨",
    section: "produce",
    blurb: "Pick any MuAPI model — image, video, lipsync.",
    native: true,
  },
  {
    id: "video",
    label: "Story & video",
    icon: "✦",
    section: "produce",
    blurb: "Scripts and shot lists from your offer.",
    native: true,
  },
  {
    id: "web",
    label: "Page studio",
    icon: "▣",
    section: "produce",
    blurb: "Landing outline from campaign plan.",
    native: true,
  },
  {
    id: "editor",
    label: "Timeline bay",
    icon: "☰",
    section: "produce",
    blurb: "Frame-level editor when you need it.",
  },
  {
    id: "operator",
    label: "Operator",
    icon: "🤖",
    section: "desk",
    blurb: "Agent chat — plan, generate, clip, schedule. Approval before spend.",
    native: true,
  },
  {
    id: "account",
    label: "Account",
    icon: "👤",
    section: "system",
    blurb: "Log in, your plan and usage.",
    native: true,
  },
  {
    id: "settings",
    label: "Control room",
    icon: "⚙",
    section: "system",
    blurb: "Engine URL, models, theme.",
    native: true,
  },
];

export function routeDeskPrompt(text: string): MxStudioId {
  const t = text.toLowerCase();
  if (/brand kit|my logo|our brand/.test(t)) return "brand";
  if (/youtube\.com|youtu\.be|clip|short|repost|tiktok/.test(t)) return "clips";
  if (/publish|caption|instagram|reddit|pinterest|post to/.test(t)) return "publish";
  if (/generate|ai video|ai image|lipsync|talking avatar|flux|seedance/.test(t)) return "generate";
  if (/prompt|enhance|runway|kling|luma|veo|sora/.test(t)) return "prompt";
  if (/coloring|ebook|checklist|digital product|gumroad|etsy/.test(t)) return "products";
  if (/landing|webpage|squeeze|sales page/.test(t)) return "web";
  if (/script|storyboard|story\b|voiceover/.test(t)) return "video";
  if (/http|affiliate|offer|ad\b|campaign|cta/.test(t)) return "affiliate";
  return "affiliate";
}

export function extractUrl(text: string): string | null {
  const m = text.match(/https?:\/\/[^\s]+/i);
  return m ? m[0].replace(/[.,);]+$/, "") : null;
}
