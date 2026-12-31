import { describe, expect, it } from "vitest";
import {
  MUAPI_CATALOG,
  defaultModel,
  filterModels,
  isValidModelSlug,
} from "./muapi-catalog";

describe("muapi catalog", () => {
  it("covers image, video and lipsync with unique valid slugs", () => {
    const kinds = new Set(MUAPI_CATALOG.map((m) => m.kind));
    expect(kinds).toEqual(new Set(["image", "video", "lipsync"]));
    const ids = MUAPI_CATALOG.map((m) => m.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const id of ids) expect(isValidModelSlug(id)).toBe(true);
  });

  it("defaults match the engine defaults", () => {
    expect(defaultModel("image").id).toBe("flux-schnell-image");
    expect(defaultModel("video").id).toBe("kling-4.0-text-to-video");
    expect(defaultModel("lipsync").needs).toBeTruthy();
  });

  it("filters by kind and search words", () => {
    expect(filterModels("video", "kling").every((m) => m.kind === "video"))
      .toBe(true);
    expect(filterModels("all", "fast cheap").length).toBeGreaterThan(0);
    expect(filterModels("image", "veo")).toHaveLength(0);
  });

  it("rejects path-like custom slugs", () => {
    expect(isValidModelSlug("../etc/passwd")).toBe(false);
    expect(isValidModelSlug("seedance-2-text-to-video")).toBe(true);
  });
});
