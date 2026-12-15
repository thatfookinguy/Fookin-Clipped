import { useCallback, useEffect, useRef, useState } from "react";
import { runAffiliatePlan } from "../../../lib/mx-engine/affiliate-bridge";
import { extractUrl } from "../../marketxyn/brand";

type Creative = {
  id: string;
  hook: string;
  body: string;
  cta: string;
  angle: string;
};

const PREFILL_KEY = "mx_desk_prompt";

export function AdPackStudio() {
  const [url, setUrl] = useState("");
  const [product, setProduct] = useState("");
  const [audience, setAudience] = useState("");
  const [angle, setAngle] = useState("");
  const [busy, setBusy] = useState(false);
  const [source, setSource] = useState<"engine" | "local" | null>(null);
  const [creatives, setCreatives] = useState<Creative[]>([]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const bootstrapped = useRef(false);

  // Prefill from desk prompt once
  useEffect(() => {
    if (bootstrapped.current) return;
    bootstrapped.current = true;
    try {
      const text = sessionStorage.getItem(PREFILL_KEY) || "";
      if (!text) return;
      const u = extractUrl(text);
      if (u) setUrl(u);
      else if (text.length < 120) setProduct(text);
      else setProduct(text.slice(0, 80));
    } catch {
      /* ignore */
    }
  }, []);

  const generate = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const { plan, source: src } = await runAffiliatePlan({
        url: url || undefined,
        productName: product || undefined,
        audience: audience || undefined,
        angle: angle || undefined,
      });
      setSource(src);
      setNotes(plan.notes || "");

      const hooks = plan.hooks?.length ? plan.hooks : ["Hook your audience in one line"];
      const bodies = plan.primary_text?.length
        ? plan.primary_text
        : ["Primary ad text goes here."];
      const ctas = plan.ctas?.length ? plan.ctas : ["Learn more", "Shop now"];
      const angles = plan.angles?.length ? plan.angles : [angle || "default"];

      const next: Creative[] = hooks.slice(0, 6).map((hook, i) => ({
        id: `c-${i}-${Date.now()}`,
        hook,
        body: bodies[i % bodies.length],
        cta: ctas[i % ctas.length],
        angle: angles[i % angles.length],
      }));
      setCreatives(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, [url, product, audience, angle]);

  const copyText = (c: Creative) => {
    const block = `${c.hook}\n\n${c.body}\n\n${c.cta}`;
    void navigator.clipboard?.writeText(block);
  };

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Ad Pack</h1>
          <p className="mx-studio-sub">
            Affiliate / product link → hooks, primary text, CTAs. Engine when online, local stub offline.
          </p>
        </div>
        {source && (
          <span className="mx-badge">{source === "engine" ? "Engine" : "Local stub"}</span>
        )}
      </header>

      <section className="mx-studio-form">
        <label>
          Offer / affiliate URL
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://…"
          />
        </label>
        <label>
          Product name
          <input
            value={product}
            onChange={(e) => setProduct(e.target.value)}
            placeholder="What are you promoting?"
          />
        </label>
        <div className="mx-form-row">
          <label>
            Audience
            <input
              value={audience}
              onChange={(e) => setAudience(e.target.value)}
              placeholder="e.g. busy parents, indie hackers"
            />
          </label>
          <label>
            Angle
            <input
              value={angle}
              onChange={(e) => setAngle(e.target.value)}
              placeholder="speed, price, proof…"
            />
          </label>
        </div>
        <div className="mx-desk-actions">
          <button
            type="button"
            className="mx-btn primary"
            disabled={busy || (!url && !product)}
            onClick={generate}
          >
            {busy ? "Generating…" : "Generate Ad Pack"}
          </button>
        </div>
        {error && <p className="mx-error">{error}</p>}
        {notes && <p className="mx-notes">{notes}</p>}
      </section>

      <section className="mx-creative-grid">
        {creatives.map((c) => (
          <article key={c.id} className="mx-creative-card">
            <div className="mx-creative-angle">{c.angle}</div>
            <h3>{c.hook}</h3>
            <p>{c.body}</p>
            <div className="mx-creative-cta">{c.cta}</div>
            <button type="button" className="mx-btn ghost" onClick={() => copyText(c)}>
              Copy
            </button>
          </article>
        ))}
        {!creatives.length && !busy && (
          <p className="mx-empty">
            Paste a link or product name, then generate. Results appear here as copy-ready cards.
          </p>
        )}
      </section>

      <style>{`
        .mx-studio { max-width: 960px; }
        .mx-studio-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 20px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0; color: var(--mx-muted); font-size: 13px; max-width: 520px; line-height: 1.45; }
        .mx-badge { font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--mx-line); color: var(--mx-muted); }
        .mx-studio-form { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; margin-bottom: 20px; display: flex; flex-direction: column; gap: 12px; }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted); }
        .mx-studio-form input { border-radius: 10px; border: 1px solid var(--mx-line); background: var(--mx-bg); color: var(--mx-text); padding: 10px 12px; font: inherit; font-size: 14px; }
        .mx-form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        .mx-error { color: var(--mx-danger); font-size: 13px; margin: 0; }
        .mx-notes { font-size: 12px; color: var(--mx-muted); margin: 0; }
        .mx-creative-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
        .mx-creative-card { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 14px; display: flex; flex-direction: column; gap: 8px; }
        .mx-creative-card h3 { margin: 0; font-size: 15px; line-height: 1.35; }
        .mx-creative-card p { margin: 0; font-size: 13px; color: var(--mx-muted); line-height: 1.45; flex: 1; }
        .mx-creative-angle { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--mx-accent-2); }
        .mx-creative-cta { font-weight: 700; font-size: 13px; }
        .mx-empty { color: var(--mx-muted); font-size: 13px; grid-column: 1 / -1; }
        @media (max-width: 600px) { .mx-form-row { grid-template-columns: 1fr; } }
      `}</style>
    </div>
  );
}
