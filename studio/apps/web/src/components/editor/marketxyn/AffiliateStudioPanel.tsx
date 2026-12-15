import { useState } from "react";

export type AffiliateOffer = {
  id: string;
  name: string;
  url: string;
  network?: string;
  notes?: string;
};

export type AffiliatePlan = {
  hooks: string[];
  primary_text: string[];
  ctas: string[];
  angles: string[];
  notes?: string;
};

const STORAGE = "mx_offer_vault";

function loadOffers(): AffiliateOffer[] {
  try {
    const raw = localStorage.getItem(STORAGE);
    return raw ? (JSON.parse(raw) as AffiliateOffer[]) : [];
  } catch {
    return [];
  }
}

function saveOffers(list: AffiliateOffer[]) {
  localStorage.setItem(STORAGE, JSON.stringify(list));
}

export function AffiliateStudioPanel() {
  const [offers, setOffers] = useState<AffiliateOffer[]>(() => loadOffers());
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [network, setNetwork] = useState("");
  const [notes, setNotes] = useState("");

  const add = () => {
    if (!name.trim() || !url.trim()) return;
    const next = [
      {
        id: `o-${Date.now()}`,
        name: name.trim(),
        url: url.trim(),
        network: network.trim() || undefined,
        notes: notes.trim() || undefined,
      },
      ...offers,
    ];
    setOffers(next);
    saveOffers(next);
    setName("");
    setUrl("");
    setNetwork("");
    setNotes("");
  };

  const remove = (id: string) => {
    const next = offers.filter((o) => o.id !== id);
    setOffers(next);
    saveOffers(next);
  };

  const sendToAdPack = (o: AffiliateOffer) => {
    try {
      sessionStorage.setItem("mx_desk_prompt", `${o.name} ${o.url}`);
      sessionStorage.setItem("mx_desk_mode", "affiliate");
    } catch {
      /* ignore */
    }
    // Navigation is handled by shell when user opens Ad Pack
    alert(`Prefilled Ad Pack with ${o.name}. Open Ad Pack from the rail.`);
  };

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Offer vault</h1>
          <p className="mx-studio-sub">
            Save affiliate links and products. Send any offer straight into Ad Pack.
          </p>
        </div>
      </header>

      <section className="mx-studio-form">
        <div className="mx-form-row">
          <label>
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Product name" />
          </label>
          <label>
            Network
            <input value={network} onChange={(e) => setNetwork(e.target.value)} placeholder="Amazon, ShareASale…" />
          </label>
        </div>
        <label>
          URL
          <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" />
        </label>
        <label>
          Notes
          <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Audience, EPC, restrictions…" />
        </label>
        <button type="button" className="mx-btn primary" onClick={add} disabled={!name.trim() || !url.trim()}>
          Save offer
        </button>
      </section>

      <section className="mx-offer-list">
        {offers.length === 0 && (
          <p className="mx-empty">No offers yet. Add your first affiliate link above.</p>
        )}
        {offers.map((o) => (
          <article key={o.id} className="mx-offer-card">
            <div>
              <strong>{o.name}</strong>
              {o.network && <span className="mx-badge">{o.network}</span>}
              <div className="mx-offer-url">{o.url}</div>
              {o.notes && <p className="mx-notes">{o.notes}</p>}
            </div>
            <div className="mx-offer-actions">
              <button type="button" className="mx-btn primary" onClick={() => sendToAdPack(o)}>
                Ad Pack
              </button>
              <button type="button" className="mx-btn ghost" onClick={() => remove(o.id)}>
                Remove
              </button>
            </div>
          </article>
        ))}
      </section>

      <style>{`
        .mx-studio { max-width: 720px; }
        .mx-studio-head h1 { margin: 0 0 4px; font-size: 22px; }
        .mx-studio-sub { margin: 0 0 20px; color: var(--mx-muted); font-size: 13px; }
        .mx-studio-form { background: var(--mx-panel); border: 1px solid var(--mx-line); border-radius: var(--mx-radius); padding: 16px; display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px; }
        .mx-studio-form label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--mx-muted); }
        .mx-studio-form input { border-radius: 10px; border: 1px solid var(--mx-line); background: var(--mx-bg); color: var(--mx-text); padding: 10px 12px; font: inherit; font-size: 14px; }
        .mx-form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        .mx-offer-list { display: flex; flex-direction: column; gap: 10px; }
        .mx-offer-card { display: flex; justify-content: space-between; gap: 12px; padding: 14px; border-radius: var(--mx-radius); border: 1px solid var(--mx-line); background: var(--mx-panel); }
        .mx-offer-url { font-size: 12px; color: var(--mx-accent); word-break: break-all; margin-top: 4px; }
        .mx-offer-actions { display: flex; flex-direction: column; gap: 6px; }
        .mx-badge { margin-left: 8px; font-size: 11px; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--mx-line); color: var(--mx-muted); }
        .mx-notes { font-size: 12px; color: var(--mx-muted); margin: 6px 0 0; }
        .mx-empty { color: var(--mx-muted); font-size: 13px; }
        @media (max-width: 600px) {
          .mx-form-row { grid-template-columns: 1fr; }
          .mx-offer-card { flex-direction: column; }
        }
      `}</style>
    </div>
  );
}
