import { useCallback, useEffect, useMemo, useState } from "react";
import {
  clipsOf,
  getActiveBrand,
  logosOf,
  type BrandAsset,
  type BrandKit,
} from "../../../lib/brand/store";

type ProductKind = "coloring" | "guide" | "checklist" | "workbook";

type Outline = {
  title: string;
  kind: ProductKind;
  pages: { num: number; title: string; notes: string }[];
  cover: string;
  blurb: string;
  brandName?: string;
  logo?: BrandAsset | null;
  clip?: BrandAsset | null;
};

function buildOutline(
  brief: string,
  kind: ProductKind,
  pageCount: number,
  brand: BrandKit | null,
  logo: BrandAsset | null,
  clip: BrandAsset | null,
): Outline {
  const brandBit = brand ? ` under ${brand.name}` : "";
  const title =
    brief.trim().slice(0, 60) ||
    (kind === "coloring" ? "My Coloring Book" : "Creator Guide");
  const pages = Array.from({ length: pageCount }, (_, i) => {
    const n = i + 1;
    if (kind === "coloring") {
      return {
        num: n,
        title: n === 1 ? "Cover scene" : `Scene ${n - 1}`,
        notes:
          n === 1
            ? logo
              ? `Bold line art, title space, place ${brand?.name || "brand"} logo`
              : "Bold line art, title space"
            : "Simple shapes, kid-friendly",
      };
    }
    if (kind === "checklist") {
      return {
        num: n,
        title: `Checklist block ${n}`,
        notes: "5–7 actionable items + checkbox space",
      };
    }
    return {
      num: n,
      title: n === 1 ? "Introduction" : `Section ${n - 1}`,
      notes: "Short teaching block + one exercise",
    };
  });

  const coverParts = [
    `Clean cover for “${title}”${brandBit}`,
    "high contrast, readable title",
    logo ? `include uploaded logo (${logo.name})` : "optional logo mark",
    clip ? `optional promo still from clip (${clip.name})` : "",
  ].filter(Boolean);

  return {
    title,
    kind,
    pages,
    cover: coverParts.join(" — ") + ".",
    blurb: `A ${kind} built from your brief${brandBit}: ${brief.slice(0, 120)}${brief.length > 120 ? "…" : ""}`,
    brandName: brand?.name,
    logo,
    clip,
  };
}

export function DigitalProductStudio() {
  const [brief, setBrief] = useState("");
  const [kind, setKind] = useState<ProductKind>("coloring");
  const [pageCount, setPageCount] = useState(12);
  const [outline, setOutline] = useState<Outline | null>(null);
  const [brand, setBrand] = useState<BrandKit | null>(() => getActiveBrand());
  const [logoId, setLogoId] = useState<string>("");
  const [clipId, setClipId] = useState<string>("");

  const logos = useMemo(() => logosOf(brand), [brand]);
  const clips = useMemo(() => clipsOf(brand), [brand]);

  useEffect(() => {
    setBrand(getActiveBrand());
    try {
      const t = sessionStorage.getItem("mx_desk_prompt") || "";
      if (t && !brief) setBrief(t);
    } catch {
      /* ignore */
    }
  }, [brief]);

  useEffect(() => {
    if (logos[0] && !logoId) setLogoId(logos[0].id);
    if (clips[0] && !clipId) setClipId(clips[0].id);
  }, [logos, clips, logoId, clipId]);

  const selectedLogo = logos.find((a) => a.id === logoId) || null;
  const selectedClip = clips.find((a) => a.id === clipId) || null;

  const generate = useCallback(() => {
    setOutline(
      buildOutline(brief, kind, pageCount, brand, selectedLogo, selectedClip),
    );
  }, [brief, kind, pageCount, brand, selectedLogo, selectedClip]);

  const copyOutline = () => {
    if (!outline) return;
    const lines = [
      `# ${outline.title}`,
      outline.brandName ? `Brand: ${outline.brandName}` : "",
      outline.blurb,
      "",
      "## Cover",
      outline.cover,
      outline.logo ? `Logo asset: ${outline.logo.name}` : "",
      outline.clip ? `Clip asset: ${outline.clip.name}` : "",
      "",
      "## Pages",
      ...outline.pages.map((p) => `${p.num}. ${p.title} — ${p.notes}`),
    ].filter(Boolean);
    void navigator.clipboard?.writeText(lines.join("\n"));
  };

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Digital products</h1>
          <p className="mx-studio-sub">
            Brief → product outline. Attach your brand logo or clips from Brand kit.
          </p>
        </div>
        {brand && <span className="mx-badge">Brand: {brand.name}</span>}
      </header>

      {!brand && (
        <p className="mx-muted" style={{ marginBottom: 12 }}>
          No active brand. Open <strong>Brand kit</strong> to add a logo or clip, then set it active.
        </p>
      )}

      <section className="mx-studio-form">
        <label>
          Brief
          <textarea
            rows={3}
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            placeholder="e.g. Ocean animals coloring book for ages 4–8, 12 pages"
          />
        </label>
        <div className="mx-form-row">
          <label>
            Type
            <select value={kind} onChange={(e) => setKind(e.target.value as ProductKind)}>
              <option value="coloring">Coloring book</option>
              <option value="guide">Guide / ebook</option>
              <option value="checklist">Checklist pack</option>
              <option value="workbook">Workbook</option>
            </select>
          </label>
          <label>
            Pages
            <input
              type="number"
              min={4}
              max={40}
              value={pageCount}
              onChange={(e) => setPageCount(Number(e.target.value) || 12)}
            />
          </label>
        </div>

        {brand && (
          <div className="mx-form-row">
            <label>
              Cover logo
              <select value={logoId} onChange={(e) => setLogoId(e.target.value)}>
                <option value="">None</option>
                {logos.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Product clip / promo
              <select value={clipId} onChange={(e) => setClipId(e.target.value)}>
                <option value="">None</option>
                {clips.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}

        {selectedLogo && (
          <div className="mx-logo-preview">
            <img src={selectedLogo.src} alt={selectedLogo.name} />
            <span className="mx-muted">Logo on cover notes</span>
          </div>
        )}

        <div className="mx-desk-actions">
          <button
            type="button"
            className="mx-btn primary"
            disabled={!brief.trim()}
            onClick={generate}
          >
            Build outline
          </button>
          {outline && (
            <button type="button" className="mx-btn ghost" onClick={copyOutline}>
              Copy outline
            </button>
          )}
        </div>
      </section>

      {outline && (
        <section className="mx-outline">
          <h2>{outline.title}</h2>
          {outline.brandName && (
            <p className="mx-notes">Brand: {outline.brandName}</p>
          )}
          <p className="mx-notes">{outline.blurb}</p>
          <h3>Cover</h3>
          <p>{outline.cover}</p>
          {outline.logo && (
            <div className="mx-logo-preview">
              <img src={outline.logo.src} alt={outline.logo.name} />
            </div>
          )}
          <h3>Pages</h3>
          <ol className="mx-page-list">
            {outline.pages.map((p) => (
              <li key={p.num}>
                <strong>{p.title}</strong>
                <span>{p.notes}</span>
              </li>
            ))}
          </ol>
        </section>
      )}

      <style>{`
        .mx-studio { max-width: 720px; }
        .mx-studio-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0 0 20px; color: var(--mx-muted); font-size: 13px; line-height: 1.45; }
        .mx-badge { font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--mx-line); height: fit-content; }
        .mx-studio-form { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px; }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted); }
        .mx-studio-form input, .mx-studio-form select, .mx-studio-form textarea {
          border-radius: 10px; border: 1px solid var(--mx-line); background: var(--mx-bg);
          color: var(--mx-text); padding: 10px 12px; font: inherit; font-size: 14px;
        }
        .mx-form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        .mx-logo-preview { display: flex; align-items: center; gap: 12px; }
        .mx-logo-preview img { max-height: 64px; max-width: 120px; object-fit: contain; background: #0a0e16; border-radius: 8px; padding: 6px; }
        .mx-outline { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px 18px; }
        .mx-outline h2 { margin: 0 0 8px; font-size: 18px; }
        .mx-outline h3 { margin: 16px 0 8px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--mx-muted); }
        .mx-notes { color: var(--mx-muted); font-size: 13px; }
        .mx-page-list { margin: 0; padding-left: 18px; }
        .mx-page-list li { margin-bottom: 8px; font-size: 13px; }
        .mx-page-list li span { display: block; color: var(--mx-muted); font-size: 12px; }
        .mx-muted { color: var(--mx-muted); font-size: 13px; }
        .mx-desk-actions { display: flex; flex-wrap: wrap; gap: 10px; }
        .mx-btn {
          border: 1px solid var(--mx-line); background: var(--mx-panel-2); color: inherit;
          border-radius: 10px; padding: 9px 16px; font: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
        }
        .mx-btn.primary { background: linear-gradient(135deg, #5b8cff, #4a6fd4); border-color: transparent; color: #fff; }
        .mx-btn.ghost { background: transparent; }
        .mx-btn:disabled { opacity: 0.5; cursor: not-allowed; }
        @media (max-width: 600px) { .mx-form-row { grid-template-columns: 1fr; } }
      `}</style>
    </div>
  );
}
