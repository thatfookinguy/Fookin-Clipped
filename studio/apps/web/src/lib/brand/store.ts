/**
 * Fookin Clipped — user brand kits (not the Fookin Clipped product chrome).
 * Logos, clips, voice, defaults for products / ads / clips.
 */

export type BrandAsset = {
  id: string;
  kind: "logo" | "clip" | "image" | "other";
  name: string;
  /** data URL or remote URL */
  src: string;
  notes?: string;
  createdAt: number;
};

export type BrandKit = {
  id: string;
  name: string;
  tagline?: string;
  website?: string;
  voice?: string;
  colors?: string;
  fonts?: string;
  lookingFor?: string;
  notAccepted?: string;
  assets: BrandAsset[];
  updatedAt: number;
};

const KITS_KEY = "mx_brand_kits";
const ACTIVE_KEY = "mx_brand_active";

function uid(prefix: string) {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

export function loadBrandKits(): BrandKit[] {
  try {
    const raw = localStorage.getItem(KITS_KEY);
    if (!raw) return [];
    const list = JSON.parse(raw) as BrandKit[];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

export function saveBrandKits(kits: BrandKit[]) {
  localStorage.setItem(KITS_KEY, JSON.stringify(kits));
}

export function getActiveBrandId(): string | null {
  try {
    return localStorage.getItem(ACTIVE_KEY);
  } catch {
    return null;
  }
}

export function setActiveBrandId(id: string | null) {
  if (!id) localStorage.removeItem(ACTIVE_KEY);
  else localStorage.setItem(ACTIVE_KEY, id);
}

export function getActiveBrand(): BrandKit | null {
  const id = getActiveBrandId();
  if (!id) return null;
  return loadBrandKits().find((k) => k.id === id) || null;
}

export function upsertBrand(partial: Partial<BrandKit> & { name: string }): BrandKit {
  const kits = loadBrandKits();
  const now = Date.now();
  if (partial.id) {
    const idx = kits.findIndex((k) => k.id === partial.id);
    if (idx >= 0) {
      const next = { ...kits[idx], ...partial, updatedAt: now } as BrandKit;
      kits[idx] = next;
      saveBrandKits(kits);
      return next;
    }
  }
  const created: BrandKit = {
    id: partial.id || uid("brand"),
    name: partial.name,
    tagline: partial.tagline,
    website: partial.website,
    voice: partial.voice,
    colors: partial.colors,
    fonts: partial.fonts,
    lookingFor: partial.lookingFor,
    notAccepted: partial.notAccepted,
    assets: partial.assets || [],
    updatedAt: now,
  };
  kits.unshift(created);
  saveBrandKits(kits);
  if (!getActiveBrandId()) setActiveBrandId(created.id);
  return created;
}

export function deleteBrand(id: string) {
  const kits = loadBrandKits().filter((k) => k.id !== id);
  saveBrandKits(kits);
  if (getActiveBrandId() === id) setActiveBrandId(kits[0]?.id || null);
}

export function addAssetToBrand(
  brandId: string,
  asset: Omit<BrandAsset, "id" | "createdAt">,
): BrandKit | null {
  const kits = loadBrandKits();
  const idx = kits.findIndex((k) => k.id === brandId);
  if (idx < 0) return null;
  const full: BrandAsset = {
    ...asset,
    id: uid("asset"),
    createdAt: Date.now(),
  };
  kits[idx] = {
    ...kits[idx],
    assets: [full, ...kits[idx].assets],
    updatedAt: Date.now(),
  };
  saveBrandKits(kits);
  return kits[idx];
}

export function removeAsset(brandId: string, assetId: string): BrandKit | null {
  const kits = loadBrandKits();
  const idx = kits.findIndex((k) => k.id === brandId);
  if (idx < 0) return null;
  kits[idx] = {
    ...kits[idx],
    assets: kits[idx].assets.filter((a) => a.id !== assetId),
    updatedAt: Date.now(),
  };
  saveBrandKits(kits);
  return kits[idx];
}

export function logosOf(brand: BrandKit | null): BrandAsset[] {
  if (!brand) return [];
  return brand.assets.filter((a) => a.kind === "logo" || a.kind === "image");
}

export function clipsOf(brand: BrandKit | null): BrandAsset[] {
  if (!brand) return [];
  return brand.assets.filter((a) => a.kind === "clip");
}

/** Read file as data URL for local brand library */
export function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}
