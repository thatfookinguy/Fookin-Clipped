import React, { useCallback, useMemo, useState } from "react";

const PLATFORMS = [
  { id: "instagram", label: "Instagram", limit: 2200 },
  { id: "youtube", label: "YouTube Shorts", limit: 100 },
  { id: "tiktok", label: "TikTok", limit: 2200 },
  { id: "reddit", label: "Reddit", limit: 40000 },
  { id: "pinterest", label: "Pinterest", limit: 500 },
  { id: "x", label: "X / Twitter", limit: 280 },
] as const;

type PlatformId = (typeof PLATFORMS)[number]["id"];

function draftCaption(core: string, platform: PlatformId): string {
  const t = core.trim();
  if (!t) return "";
  switch (platform) {
    case "instagram":
      return `${t}\n\n#creator #affiliate #reels`;
    case "youtube":
      return t.length > 90 ? t.slice(0, 97) + "…" : t;
    case "tiktok":
      return `${t}\n\n#fyp #viral`;
    case "reddit":
      return t;
    case "pinterest":
      return t.length > 480 ? t.slice(0, 477) + "…" : t;
    case "x":
      return t.length > 270 ? t.slice(0, 277) + "…" : t;
    default:
      return t;
  }
}

export function PublishHub() {
  const [core, setCore] = useState("");
  const [selected, setSelected] = useState<PlatformId[]>([
    "instagram",
    "youtube",
    "tiktok",
  ]);
  const [outputs, setOutputs] = useState<Record<string, string>>({});

  const toggle = (id: PlatformId) => {
    setSelected((s) =>
      s.includes(id) ? s.filter((x) => x !== id) : [...s, id],
    );
  };

  const generate = useCallback(() => {
    const next: Record<string, string> = {};
    for (const id of selected) {
      next[id] = draftCaption(core, id);
    }
    setOutputs(next);
  }, [core, selected]);

  const copyAll = () => {
    const block = selected
      .map((id) => {
        const label = PLATFORMS.find((p) => p.id === id)?.label || id;
        return `### ${label}\n${outputs[id] || ""}`;
      })
      .join("\n\n");
    void navigator.clipboard?.writeText(block);
  };

  const prefilled = useMemo(() => {
    try {
      return sessionStorage.getItem("mx_desk_prompt") || "";
    } catch {
      return "";
    }
  }, []);

  React.useEffect(() => {
    if (prefilled && !core) setCore(prefilled);
  }, [prefilled, core]);

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Publish hub</h1>
          <p className="mx-studio-sub">
            One core message → platform-native captions. Copy per channel or all at once.
          </p>
        </div>
      </header>

      <section className="mx-studio-form">
        <label>
          Core message / asset description
          <textarea
            rows={4}
            value={core}
            onChange={(e) => setCore(e.target.value)}
            placeholder="What are you posting? Hook + proof + CTA…"
          />
        </label>
        <div className="mx-platform-pills">
          {PLATFORMS.map((p) => (
            <button
              key={p.id}
              type="button"
              className={"mx-chip" + (selected.includes(p.id) ? " on" : "")}
              onClick={() => toggle(p.id)}
            >
              {p.label}
            </button>
          ))}
        </div>
        <div className="mx-desk-actions">
          <button
            type="button"
            className="mx-btn primary"
            disabled={!core.trim() || !selected.length}
            onClick={generate}
          >
            Generate captions
          </button>
          {Object.keys(outputs).length > 0 && (
            <button type="button" className="mx-btn ghost" onClick={copyAll}>
              Copy all
            </button>
          )}
        </div>
      </section>

      <section className="mx-publish-grid">
        {selected.map((id) => {
          const meta = PLATFORMS.find((p) => p.id === id)!;
          const text = outputs[id] || "";
          return (
            <article key={id} className="mx-publish-card">
              <div className="mx-publish-card-head">
                <strong>{meta.label}</strong>
                <span className="mx-muted">
                  {text.length}/{meta.limit}
                </span>
              </div>
              <textarea
                rows={5}
                value={text}
                onChange={(e) =>
                  setOutputs((o) => ({ ...o, [id]: e.target.value }))
                }
                placeholder="Generate to fill…"
              />
              <button
                type="button"
                className="mx-btn ghost"
                onClick={() => void navigator.clipboard?.writeText(text)}
                disabled={!text}
              >
                Copy
              </button>
            </article>
          );
        })}
      </section>

      <style>{`
        .mx-studio { max-width: 960px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0 0 20px; color: var(--mx-muted); font-size: 13px; line-height: 1.45; }
        .mx-studio-form { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px; }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted); }
        .mx-studio-form textarea { border-radius: 10px; border: 1px solid var(--mx-line); background: var(--mx-bg); color: var(--mx-text); padding: 10px 12px; font: inherit; font-size: 14px; resize: vertical; }
        .mx-platform-pills { display: flex; flex-wrap: wrap; gap: 8px; }
        .mx-chip.on { border-color: var(--mx-accent); background: rgba(91,140,255,0.15); }
        .mx-publish-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
        .mx-publish-card { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 12px; display: flex; flex-direction: column; gap: 8px; }
        .mx-publish-card-head { display: flex; justify-content: space-between; font-size: 13px; }
        .mx-publish-card textarea { border-radius: 8px; border: 1px solid var(--mx-line); background: var(--mx-bg); color: var(--mx-text); padding: 8px 10px; font: inherit; font-size: 13px; resize: vertical; }
        .mx-muted { color: var(--mx-muted); font-size: 12px; }
      `}</style>
    </div>
  );
}
