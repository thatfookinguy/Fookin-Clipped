import { useEffect, useState } from "react";

export function LandingOutlineStudio() {
  const [offer, setOffer] = useState("");
  const [outline, setOutline] = useState("");

  useEffect(() => {
    try {
      const t = sessionStorage.getItem("mx_desk_prompt") || "";
      if (t && !offer) setOffer(t);
    } catch {
      /* ignore */
    }
  }, [offer]);

  const build = () => {
    const o = offer.trim() || "your offer";
    setOutline(
      [
        `# Landing outline — ${o}`,
        ``,
        `## Hero`,
        `- Headline: clear outcome in one line`,
        `- Subhead: who it’s for + main mechanism`,
        `- Primary CTA`,
        ``,
        `## Problem`,
        `- 3 pain points your audience already feels`,
        ``,
        `## Solution`,
        `- How ${o} fixes each pain`,
        ``,
        `## Proof`,
        `- Testimonials / numbers / demo`,
        ``,
        `## Offer stack`,
        `- What’s included`,
        `- Bonus / guarantee`,
        ``,
        `## FAQ + final CTA`,
      ].join("\n"),
    );
  };

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Page studio</h1>
          <p className="mx-studio-sub">Offer → landing page outline (hero → proof → CTA).</p>
        </div>
      </header>
      <section className="mx-studio-form">
        <label>
          Offer / campaign
          <input value={offer} onChange={(e) => setOffer(e.target.value)} placeholder="Product or campaign name" />
        </label>
        <button type="button" className="mx-btn primary" onClick={build} disabled={!offer.trim()}>
          Build outline
        </button>
      </section>
      {outline && (
        <section className="mx-outline">
          <pre className="mx-script">{outline}</pre>
          <button
            type="button"
            className="mx-btn ghost"
            onClick={() => void navigator.clipboard?.writeText(outline)}
          >
            Copy
          </button>
        </section>
      )}
      <style>{`
        .mx-studio { max-width: 640px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0 0 20px; color: var(--mx-muted); font-size: 13px; }
        .mx-studio-form { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; display: flex; flex-direction: column; gap: 12px; margin-bottom: 16px; }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted); }
        .mx-studio-form input { border-radius: 10px; border: 1px solid var(--mx-line); background: var(--mx-bg); color: var(--mx-text); padding: 10px 12px; font: inherit; }
        .mx-outline { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; }
        .mx-script { white-space: pre-wrap; font-family: var(--mx-mono); font-size: 12px; margin: 0 0 12px; line-height: 1.5; }
      `}</style>
    </div>
  );
}
