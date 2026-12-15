import { useMemo, useRef, useState } from "react";
import {
  addAssetToBrand,
  deleteBrand,
  fileToDataUrl,
  getActiveBrandId,
  loadBrandKits,
  removeAsset,
  setActiveBrandId,
  upsertBrand,
  type BrandAsset,
  type BrandKit,
} from "../../../lib/brand/store";

export function BrandStudio() {
  const [kits, setKits] = useState<BrandKit[]>(() => loadBrandKits());
  const [activeId, setActiveId] = useState<string | null>(() => getActiveBrandId());
  const [name, setName] = useState("");
  const [tagline, setTagline] = useState("");
  const [voice, setVoice] = useState("");
  const [lookingFor, setLookingFor] = useState("");
  const [notAccepted, setNotAccepted] = useState("");
  const [website, setWebsite] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const logoRef = useRef<HTMLInputElement>(null);
  const clipRef = useRef<HTMLInputElement>(null);

  const active = useMemo(
    () => kits.find((k) => k.id === activeId) || null,
    [kits, activeId],
  );

  const refresh = () => setKits(loadBrandKits());

  const startEdit = (k: BrandKit) => {
    setEditingId(k.id);
    setName(k.name);
    setTagline(k.tagline || "");
    setVoice(k.voice || "");
    setLookingFor(k.lookingFor || "");
    setNotAccepted(k.notAccepted || "");
    setWebsite(k.website || "");
  };

  const clearForm = () => {
    setEditingId(null);
    setName("");
    setTagline("");
    setVoice("");
    setLookingFor("");
    setNotAccepted("");
    setWebsite("");
  };

  const save = () => {
    if (!name.trim()) return;
    const kit = upsertBrand({
      id: editingId || undefined,
      name: name.trim(),
      tagline: tagline.trim() || undefined,
      voice: voice.trim() || undefined,
      lookingFor: lookingFor.trim() || undefined,
      notAccepted: notAccepted.trim() || undefined,
      website: website.trim() || undefined,
      assets: editingId
        ? kits.find((k) => k.id === editingId)?.assets || []
        : [],
    });
    refresh();
    setActiveId(kit.id);
    setActiveBrandId(kit.id);
    clearForm();
  };

  const activate = (id: string) => {
    setActiveBrandId(id);
    setActiveId(id);
  };

  const onLogo = async (file: File | null) => {
    if (!file || !active) return;
    const src = await fileToDataUrl(file);
    addAssetToBrand(active.id, {
      kind: "logo",
      name: file.name,
      src,
      notes: "Brand logo",
    });
    refresh();
  };

  const onClip = async (file: File | null) => {
    if (!file || !active) return;
    const src = await fileToDataUrl(file);
    const kind: BrandAsset["kind"] = file.type.startsWith("video")
      ? "clip"
      : file.type.startsWith("image")
        ? "image"
        : "other";
    addAssetToBrand(active.id, {
      kind,
      name: file.name,
      src,
      notes: kind === "clip" ? "Brand clip / product video" : undefined,
    });
    refresh();
  };

  const addClipUrl = () => {
    if (!active) return;
    const url = window.prompt("Paste clip or product video URL");
    if (!url?.trim()) return;
    addAssetToBrand(active.id, {
      kind: "clip",
      name: "Clip link",
      src: url.trim(),
      notes: "Linked clip",
    });
    refresh();
  };

  return (
    <div className="mx-studio mx-brand">
      <header className="mx-studio-head">
        <div>
          <h1>Brand kit</h1>
          <p className="mx-studio-sub">
            Your brands — not the Fookin Clipped software name. Add logos and clips, then use them on products and creatives.
          </p>
        </div>
        {active && (
          <span className="mx-badge">Active: {active.name}</span>
        )}
      </header>

      <section className="mx-studio-form">
        <h2 className="mx-section-title">
          {editingId ? "Edit brand" : "New brand"}
        </h2>
        <label>
          Brand name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Dream and Doodle Press"
          />
        </label>
        <label>
          Tagline
          <input
            value={tagline}
            onChange={(e) => setTagline(e.target.value)}
            placeholder="Optional"
          />
        </label>
        <label>
          Website
          <input
            value={website}
            onChange={(e) => setWebsite(e.target.value)}
            placeholder="https://…"
          />
        </label>
        <label>
          Voice / tone
          <textarea
            rows={2}
            value={voice}
            onChange={(e) => setVoice(e.target.value)}
            placeholder="Warm, clear, no hype…"
          />
        </label>
        <label>
          Default “looking for” (clips / ads)
          <textarea
            rows={3}
            value={lookingFor}
            onChange={(e) => setLookingFor(e.target.value)}
            placeholder="Paste requirements — used when this brand is active"
          />
        </label>
        <label>
          Default “not accepted”
          <textarea
            rows={3}
            value={notAccepted}
            onChange={(e) => setNotAccepted(e.target.value)}
            placeholder="Paste exclusions"
          />
        </label>
        <div className="mx-desk-actions">
          <button type="button" className="mx-btn primary" disabled={!name.trim()} onClick={save}>
            {editingId ? "Save changes" : "Create brand"}
          </button>
          {editingId && (
            <button type="button" className="mx-btn ghost" onClick={clearForm}>
              Cancel
            </button>
          )}
        </div>
      </section>

      <section className="mx-brand-list">
        <h2 className="mx-section-title">Your brands</h2>
        {kits.length === 0 && (
          <p className="mx-muted">No brands yet. Create one above — then add logos and clips.</p>
        )}
        {kits.map((k) => (
          <article
            key={k.id}
            className={"mx-brand-card" + (k.id === activeId ? " active" : "")}
          >
            <div className="mx-brand-card-top">
              <div>
                <strong>{k.name}</strong>
                {k.tagline && <p className="mx-muted">{k.tagline}</p>}
              </div>
              <div className="mx-brand-actions">
                <button type="button" className="mx-btn primary" onClick={() => activate(k.id)}>
                  {k.id === activeId ? "Active" : "Set active"}
                </button>
                <button type="button" className="mx-btn ghost" onClick={() => startEdit(k)}>
                  Edit
                </button>
                <button
                  type="button"
                  className="mx-btn ghost"
                  onClick={() => {
                    if (window.confirm(`Delete ${k.name}?`)) {
                      deleteBrand(k.id);
                      refresh();
                      setActiveId(getActiveBrandId());
                    }
                  }}
                >
                  Delete
                </button>
              </div>
            </div>
            <p className="mx-muted">
              {k.assets.length} asset{k.assets.length === 1 ? "" : "s"}
              {k.website ? ` · ${k.website}` : ""}
            </p>
          </article>
        ))}
      </section>

      {active && (
        <section className="mx-studio-form">
          <h2 className="mx-section-title">Assets for {active.name}</h2>
          <p className="mx-muted">
            Add logos for covers/products and clips for ads or product demos. These stay with the brand, not the Fookin Clipped software identity.
          </p>
          <div className="mx-upload-row">
            <input
              ref={logoRef}
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => void onLogo(e.target.files?.[0] || null)}
            />
            <input
              ref={clipRef}
              type="file"
              accept="video/*,image/*"
              hidden
              onChange={(e) => void onClip(e.target.files?.[0] || null)}
            />
            <button type="button" className="mx-btn primary" onClick={() => logoRef.current?.click()}>
              Upload logo
            </button>
            <button type="button" className="mx-btn ghost" onClick={() => clipRef.current?.click()}>
              Upload clip / image
            </button>
            <button type="button" className="mx-btn ghost" onClick={addClipUrl}>
              Add clip URL
            </button>
          </div>

          <div className="mx-asset-grid">
            {active.assets.length === 0 && (
              <p className="mx-muted">No logos or clips yet.</p>
            )}
            {active.assets.map((a) => (
              <article key={a.id} className="mx-asset-card">
                {a.kind === "logo" || a.kind === "image" || a.src.startsWith("data:image") ? (
                  <img src={a.src} alt={a.name} className="mx-asset-thumb" />
                ) : a.kind === "clip" && a.src.startsWith("data:video") ? (
                  <video src={a.src} className="mx-asset-thumb" muted playsInline />
                ) : (
                  <div className="mx-asset-link">{a.kind}</div>
                )}
                <div className="mx-asset-meta">
                  <strong>{a.name}</strong>
                  <span className="mx-badge">{a.kind}</span>
                  {a.src.startsWith("http") && (
                    <a href={a.src} target="_blank" rel="noreferrer" className="mx-link">
                      Open link
                    </a>
                  )}
                  <button
                    type="button"
                    className="mx-btn ghost"
                    onClick={() => {
                      removeAsset(active.id, a.id);
                      refresh();
                    }}
                  >
                    Remove
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      <style>{`
        .mx-brand { max-width: 800px; }
        .mx-studio-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0; color: var(--mx-muted, #8b9bb4); font-size: 13px; max-width: 480px; line-height: 1.45; }
        .mx-section-title { margin: 8px 0 4px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--mx-muted, #8b9bb4); }
        .mx-studio-form {
          background: var(--mx-panel, #121826); border: 1px solid var(--mx-line, #2a3548);
          border-radius: 14px; padding: 16px; display: flex; flex-direction: column; gap: 12px; margin-bottom: 16px;
        }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted, #8b9bb4); }
        .mx-studio-form input, .mx-studio-form textarea {
          border-radius: 10px; border: 1px solid var(--mx-line, #2a3548); background: var(--mx-bg, #0b0f17);
          color: var(--mx-text, #e8eef8); padding: 10px 12px; font: inherit; font-size: 14px;
        }
        .mx-muted { color: var(--mx-muted, #8b9bb4); font-size: 13px; }
        .mx-badge { font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--mx-line, #2a3548); }
        .mx-brand-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 16px; }
        .mx-brand-card {
          border: 1px solid var(--mx-line, #2a3548); border-radius: 14px; padding: 14px;
          background: var(--mx-panel, #121826);
        }
        .mx-brand-card.active { border-color: var(--mx-accent, #5b8cff); box-shadow: inset 0 0 0 1px rgba(91,140,255,0.35); }
        .mx-brand-card-top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; }
        .mx-brand-actions { display: flex; flex-wrap: wrap; gap: 6px; }
        .mx-upload-row { display: flex; flex-wrap: wrap; gap: 10px; }
        .mx-asset-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 12px; }
        .mx-asset-card {
          border: 1px solid var(--mx-line, #2a3548); border-radius: 12px; overflow: hidden;
          background: var(--mx-bg, #0b0f17); display: flex; flex-direction: column;
        }
        .mx-asset-thumb { width: 100%; aspect-ratio: 1; object-fit: contain; background: #0a0e16; }
        .mx-asset-link { padding: 24px; text-align: center; font-size: 12px; color: var(--mx-muted, #8b9bb4); }
        .mx-asset-meta { padding: 10px; display: flex; flex-direction: column; gap: 6px; font-size: 12px; }
        .mx-link { color: var(--mx-accent, #5b8cff); word-break: break-all; font-size: 11px; }
        .mx-desk-actions { display: flex; flex-wrap: wrap; gap: 10px; }
        .mx-btn {
          border: 1px solid var(--mx-line, #2a3548); background: var(--mx-panel-2, #1a2233);
          color: inherit; border-radius: 10px; padding: 9px 14px; font: inherit; font-size: 13px;
          font-weight: 600; cursor: pointer;
        }
        .mx-btn.primary { background: linear-gradient(135deg, #5b8cff, #4a6fd4); border-color: transparent; color: #fff; }
        .mx-btn.ghost { background: transparent; }
        .mx-btn:disabled { opacity: 0.5; cursor: not-allowed; }
      `}</style>
    </div>
  );
}
