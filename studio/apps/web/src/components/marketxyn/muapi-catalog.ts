/**
 * Curated MuAPI model catalog for the in-app picker.
 *
 * MuAPI exposes 600+ models behind POST api.muapi.ai/api/v1/{model}.
 * This is a hand-picked shortlist of text-to-image, text-to-video and
 * lipsync/avatar endpoints verified against MuAPI's public catalog
 * pages (2026-12-31), grouped so creators can actually choose.
 * Any other catalog model can be entered by slug in the picker
 * ("Custom model") — the engine validates and forwards it per-request.
 *
 * `credits` is MuAPI's listed per-call credit cost at curation time;
 * actual cost can vary with duration/resolution and MuAPI pricing.
 * It is a guide for choosing, not a price quote.
 */
export type MuKind = "image" | "video" | "lipsync";

export type MuModel = {
  /** MuAPI endpoint slug, sent to the engine as `model`. */
  id: string;
  label: string;
  kind: MuKind;
  family: string;
  blurb: string;
  credits?: number;
  tags: string[];
  /** Lipsync only: which source media the model needs. */
  needs?: "image+audio" | "video+audio";
  /** Engine/env default for its kind. */
  isDefault?: boolean;
};

export const MUAPI_CATALOG: MuModel[] = [
  // ── Image ──────────────────────────────────────────────────────────
  { id: "flux-schnell-image", label: "Flux Schnell (engine default)", kind: "image", family: "Flux", blurb: "Fastest drafts, near-instant.", tags: ["fast", "cheap", "draft"], isDefault: true },
  { id: "flux-dev", label: "Flux Dev", kind: "image", family: "Flux", blurb: "Higher quality Flux, still quick.", credits: 0.015, tags: ["quality"] },
  { id: "flux-2-pro", label: "Flux 2 Pro", kind: "image", family: "Flux", blurb: "Premium cinematic realism.", credits: 0.032, tags: ["premium", "realistic", "cinematic"] },
  { id: "flux-2-klein-9b-turbo", label: "Flux 2 Klein Turbo", kind: "image", family: "Flux", blurb: "Speed + detail balance.", credits: 0.006, tags: ["fast", "cheap"] },
  { id: "nano-banana", label: "Nano Banana", kind: "image", family: "Google", blurb: "Hyper-real, physics-aware.", credits: 0.03, tags: ["realistic"] },
  { id: "nano-banana-2", label: "Nano Banana 2", kind: "image", family: "Google", blurb: "Character consistency, up to 4K.", credits: 0.06, tags: ["character", "4k", "quality"] },
  { id: "nano-banana-pro", label: "Nano Banana Pro", kind: "image", family: "Google", blurb: "Top-tier Google image model.", credits: 0.12, tags: ["premium", "quality"] },
  { id: "seedream-5.5", label: "Seedream 5.5", kind: "image", family: "ByteDance", blurb: "Photographic realism + aesthetics.", credits: 0.02, tags: ["realistic", "photo"] },
  { id: "gpt-image-2-text-to-image", label: "GPT Image 2", kind: "image", family: "OpenAI", blurb: "Precise prompt following, text in image.", credits: 0.09, tags: ["text", "poster", "quality"] },
  { id: "ideogram-v3-t2i", label: "Ideogram v3", kind: "image", family: "Ideogram", blurb: "Best for logos/posters with readable text.", credits: 0.02, tags: ["text", "logo", "poster"] },
  { id: "z-image-turbo", label: "Z-Image Turbo", kind: "image", family: "Z-Image", blurb: "Fast, detailed, high contrast.", credits: 0.007, tags: ["fast", "cheap"] },
  { id: "kling-o3-image", label: "Kling O3 Image", kind: "image", family: "Kling", blurb: "Photoreal + stylised, up to 4K.", tags: ["realistic", "4k"] },

  // ── Video ──────────────────────────────────────────────────────────
  { id: "kling-4.0-text-to-video", label: "Kling 4.0 (engine default)", kind: "video", family: "Kling", blurb: "Fookin HD default: 1080p vertical.", tags: ["hd", "cinematic"], isDefault: true },
  { id: "kling-o1-text-to-video", label: "Kling O1", kind: "video", family: "Kling", blurb: "Unified cinematic text-to-video.", tags: ["cinematic"] },
  { id: "kling-v2.1-master-t2v", label: "Kling 2.1 Master", kind: "video", family: "Kling", blurb: "Vivid scenes, natural motion.", tags: ["quality", "motion"] },
  { id: "veo3-text-to-video", label: "Veo 3", kind: "video", family: "Google", blurb: "Flagship cinematic + audio.", credits: 2.5, tags: ["premium", "cinematic", "audio"] },
  { id: "veo3-fast-text-to-video", label: "Veo 3 Fast", kind: "video", family: "Google", blurb: "Faster, cheaper Veo.", tags: ["fast", "audio"] },
  { id: "seedance-2.5-text-to-video", label: "Seedance 2.5", kind: "video", family: "ByteDance", blurb: "Cinematic, up to 4K.", credits: 1.7, tags: ["premium", "4k"] },
  { id: "seedance-2-mini-text-to-video", label: "Seedance 2 Mini", kind: "video", family: "ByteDance", blurb: "Fastest/cheapest Seedance, 720p.", credits: 0.2, tags: ["fast", "cheap"] },
  { id: "grok-imagine-text-to-video", label: "Grok Imagine Video", kind: "video", family: "xAI", blurb: "Fast creative clips, 6–30s.", credits: 0.15, tags: ["fast", "cheap", "creative"] },
  { id: "ltx-2-fast-text-to-video", label: "LTX-2 Fast", kind: "video", family: "Lightricks", blurb: "Speed-optimised video.", credits: 0.46, tags: ["fast"] },
  { id: "flux-3-text-to-video", label: "Flux 3 Video", kind: "video", family: "Flux", blurb: "Cinematic + native audio.", credits: 0.25, tags: ["cinematic", "audio"] },
  { id: "happy-horse-1.1-text-to-video", label: "Happy Horse 1.1", kind: "video", family: "Happy Horse", blurb: "Expressive character motion.", credits: 0.7, tags: ["character", "motion"] },
  { id: "motion-graphics", label: "Motion Graphics", kind: "video", family: "MuAPI", blurb: "Animated graphics from a prompt.", credits: 0.63, tags: ["graphics", "ads", "text"] },

  // ── Lipsync / talking avatar ───────────────────────────────────────
  { id: "sync-lipsync", label: "Sync Lipsync", kind: "lipsync", family: "Sync", blurb: "Highest-fidelity mouth sync.", credits: 0.04, tags: ["quality"], needs: "video+audio" },
  { id: "latent-sync", label: "LatentSync", kind: "lipsync", family: "LatentSync", blurb: "Fast video-to-video lipsync.", credits: 0.04, tags: ["fast", "cheap"], needs: "video+audio" },
  { id: "veed-lipsync", label: "VEED Lipsync", kind: "lipsync", family: "VEED", blurb: "Realistic sync from any audio.", credits: 0.04, tags: ["quality"], needs: "video+audio" },
  { id: "creatify-lipsync", label: "Creatify Lipsync", kind: "lipsync", family: "Creatify", blurb: "Speed + consistency for ads.", credits: 0.04, tags: ["fast", "ads"], needs: "video+audio" },
  { id: "infinitetalk-image-to-video", label: "InfiniteTalk (photo → talking)", kind: "lipsync", family: "InfiniteTalk", blurb: "Still portrait + audio → talking video.", credits: 0.2, tags: ["avatar", "photo"], needs: "image+audio" },
  { id: "kling-v2-avatar-standard", label: "Kling Avatar v2", kind: "lipsync", family: "Kling", blurb: "Talking avatar from one image + audio.", credits: 0.35, tags: ["avatar", "photo"], needs: "image+audio" },
  { id: "kling-v2-avatar-pro", label: "Kling Avatar v2 Pro", kind: "lipsync", family: "Kling", blurb: "Premium talking avatar, identity kept.", credits: 0.75, tags: ["avatar", "premium"], needs: "image+audio" },
  { id: "omnihuman-1-5", label: "OmniHuman 1.5", kind: "lipsync", family: "ByteDance", blurb: "Realistic talking head from portrait.", credits: 0.25, tags: ["avatar", "realistic"], needs: "image+audio" },
  { id: "ltx-2.3-lipsync", label: "LTX-2.3 Lipsync", kind: "lipsync", family: "Lightricks", blurb: "Identity + lighting preserved.", credits: 0.26, tags: ["avatar", "quality"], needs: "image+audio" },
  { id: "wan2.2-speech-to-video", label: "Wan 2.2 Speech-to-Video", kind: "lipsync", family: "Wan", blurb: "Image + speech → talking video.", credits: 0.2, tags: ["avatar"], needs: "image+audio" },
];

export function filterModels(
  kind: MuKind | "all",
  query: string,
): MuModel[] {
  const q = query.trim().toLowerCase();
  return MUAPI_CATALOG.filter((m) => {
    if (kind !== "all" && m.kind !== kind) return false;
    if (!q) return true;
    const hay = `${m.label} ${m.id} ${m.family} ${m.blurb} ${m.tags.join(" ")}`.toLowerCase();
    return q.split(/\s+/).every((word) => hay.includes(word));
  });
}

export function defaultModel(kind: MuKind): MuModel {
  return (
    MUAPI_CATALOG.find((m) => m.kind === kind && m.isDefault) ??
    MUAPI_CATALOG.find((m) => m.kind === kind)!
  );
}

/** MuAPI slugs: same rule the engine enforces. */
export function isValidModelSlug(slug: string): boolean {
  return /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(slug.trim()) &&
    !slug.includes("..");
}
