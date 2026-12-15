import { useState } from "react";
import { OperatorChat } from "../editor/marketxyn/OperatorChat";
import {
  MX_BRAND,
  MX_NAV,
  routeDeskPrompt,
  type MxStudioId,
} from "./brand";

type Props = {
  onNavigate: (id: MxStudioId) => void;
  onDeskPrompt?: (text: string, mode: MxStudioId) => void;
};

const QUICK = [
  { label: "Turn affiliate link into Ad Pack", text: "Make an Ad Pack from this offer: " },
  { label: "Clip a YouTube video", text: "Clip highlights from this YouTube: " },
  { label: "Write captions for publish", text: "Write captions for Instagram, YouTube Shorts, Reddit: " },
  { label: "Digital product from brief", text: "Make a coloring book / guide from this idea: " },
];

export function MarketXynHome({ onNavigate, onDeskPrompt }: Props) {
  const [prompt, setPrompt] = useState("");
  const [showOperator, setShowOperator] = useState(true);

  const runDesk = () => {
    const text = prompt.trim();
    if (!text) return;
    const mode = routeDeskPrompt(text);
    onDeskPrompt?.(text, mode);
    onNavigate(mode);
  };

  return (
    <div className="mx-home">
      <header className="mx-home-hero">
        <div className="mx-home-mark">{MX_BRAND.mark}</div>
        <div>
          <h1>{MX_BRAND.name}</h1>
          <p className="mx-home-tag">{MX_BRAND.tagline}</p>
          <p className="mx-home-desc">{MX_BRAND.description}</p>
        </div>
      </header>

      <section className="mx-desk">
        <label className="mx-desk-label">Command desk</label>
        <textarea
          className="mx-desk-input"
          rows={3}
          placeholder="Paste an affiliate link, YouTube URL, or brief… Operator routes you to the right studio."
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) runDesk();
          }}
        />
        <div className="mx-desk-actions">
          <button type="button" className="mx-btn primary" onClick={runDesk}>
            Route & open studio
          </button>
          <button
            type="button"
            className="mx-btn ghost"
            onClick={() => setShowOperator((v) => !v)}
          >
            {showOperator ? "Hide operator" : "Show operator"}
          </button>
        </div>
        <div className="mx-quick">
          {QUICK.map((q) => (
            <button
              key={q.label}
              type="button"
              className="mx-chip"
              onClick={() => setPrompt(q.text)}
            >
              {q.label}
            </button>
          ))}
        </div>
      </section>

      {showOperator && (
        <section className="mx-operator-wrap">
          <OperatorChat
            prefill={prompt}
            onAction={(action) => {
              if (action.type === "navigate" && action.studio) {
                onNavigate(action.studio as MxStudioId);
              }
            }}
          />
        </section>
      )}

      <section className="mx-nav-grid">
        {MX_NAV.filter((n) => n.id !== "home").map((item) => (
          <button
            key={item.id}
            type="button"
            className="mx-nav-card"
            onClick={() => onNavigate(item.id)}
          >
            <span className="mx-nav-icon">{item.icon}</span>
            <span className="mx-nav-label">{item.label}</span>
            <span className="mx-nav-blurb">{item.blurb}</span>
          </button>
        ))}
      </section>
    </div>
  );
}
