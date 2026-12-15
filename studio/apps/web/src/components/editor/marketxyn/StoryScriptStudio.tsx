import { useEffect, useState } from "react";

export function StoryScriptStudio() {
  const [topic, setTopic] = useState("");
  const [script, setScript] = useState("");

  useEffect(() => {
    try {
      const t = sessionStorage.getItem("mx_desk_prompt") || "";
      if (t && !topic) setTopic(t);
    } catch {
      /* ignore */
    }
  }, [topic]);

  const draft = () => {
    const t = topic.trim() || "your offer";
    setScript(
      [
        `HOOK (0–3s): "Wait — before you scroll, this is about ${t}."`,
        ``,
        `PROBLEM: Most people try X and burn time/money.`,
        ``,
        `TURN: Here’s what actually works with ${t}.`,
        ``,
        `PROOF: One concrete result or demo moment.`,
        ``,
        `CTA: Link in bio / comment KEYWORD / shop now.`,
        ``,
        `SHOT LIST:`,
        `1. Face cam hook`,
        `2. Screen or product B-roll`,
        `3. Result / reaction`,
        `4. CTA card`,
      ].join("\n"),
    );
  };

  return (
    <div className="mx-studio">
      <header className="mx-studio-head">
        <div>
          <h1>Story &amp; video</h1>
          <p className="mx-studio-sub">Topic or offer → short script + shot list.</p>
        </div>
      </header>
      <section className="mx-studio-form">
        <label>
          Topic / offer
          <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="What is the video about?" />
        </label>
        <button type="button" className="mx-btn primary" onClick={draft} disabled={!topic.trim()}>
          Draft script
        </button>
      </section>
      {script && (
        <section className="mx-outline">
          <pre className="mx-script">{script}</pre>
          <button
            type="button"
            className="mx-btn ghost"
            onClick={() => void navigator.clipboard?.writeText(script)}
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
