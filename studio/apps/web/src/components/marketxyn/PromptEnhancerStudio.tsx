import { useState } from "react";
import { getEngineBase } from "../../lib/mx-engine/client";

type Result = {
  enhanced_prompt: string;
  negative_prompt: string;
  breakdown: Record<string, string>;
  provider_notes?: string;
  source?: string;
};

const inputStyle: React.CSSProperties = {
  display: "block", width: "100%", minHeight: 44, marginTop: 6,
  borderRadius: 10, border: "1px solid var(--mx-line, #3b2a5a)",
  background: "var(--mx-panel, #17102a)", color: "inherit", padding: "0 12px",
  fontSize: 16, boxSizing: "border-box",
};

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        try { await navigator.clipboard.writeText(text); } catch { /* older browser */ }
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1600);
      }}
      style={{ minHeight: 40, padding: "0 16px", borderRadius: 10, border: 0,
               fontWeight: 700, cursor: "pointer", color: "#fff",
               background: "linear-gradient(90deg,#a855f7,#d946ef)" }}>
      {copied ? "Copied ✓" : label}
    </button>
  );
}

export function PromptEnhancerStudio() {
  const [idea, setIdea] = useState("");
  const [kind, setKind] = useState("video");
  const [style, setStyle] = useState("cinematic");
  const [provider, setProvider] = useState("generic");
  const [result, setResult] = useState<Result | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function enhance() {
    setErr(""); setBusy(true); setResult(null);
    try {
      const token = localStorage.getItem("mx_token") || "";
      const res = await fetch(
        `${getEngineBase().replace(/\/$/, "")}/prompt/enhance`, {
          method: "POST",
          headers: { "Content-Type": "application/json",
                     ...(token ? { Authorization: `Bearer ${token}` } : {}) },
          body: JSON.stringify({ idea, kind, style, provider }),
        });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `Engine error ${res.status}`);
      setResult(data);
    } catch (e: any) {
      setErr(e.message || "Could not reach the engine");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 560, margin: "0 auto", paddingBottom: 40 }}>
      <h2 style={{ marginTop: 0 }}>✨ Prompt Enhancer</h2>
      <p style={{ color: "var(--mx-muted)", fontSize: 14, lineHeight: 1.5 }}>
        Type a plain idea, get a pro prompt back. Generators don't respond to
        "realistic" — they respond to camera, lens, lighting, motion and
        texture language. We stack those terms for you, tuned to your style
        and provider.
      </p>

      <label style={{ display: "block", fontSize: 13, marginTop: 16 }}>
        Your idea
        <textarea
          style={{ ...inputStyle, minHeight: 84, padding: "10px 12px",
                   resize: "vertical" }}
          value={idea}
          placeholder="e.g. a barber giving a fresh fade in his shop, client smiling"
          onChange={(e) => setIdea(e.target.value)} />
      </label>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr",
                    gap: 12, marginTop: 14 }}>
        <label style={{ fontSize: 13 }}>Making
          <select style={inputStyle} value={kind}
                  onChange={(e) => setKind(e.target.value)}>
            <option value="video">Video</option>
            <option value="image">Image</option>
            <option value="coloring">Coloring page</option>
          </select>
        </label>
        <label style={{ fontSize: 13 }}>Style
          <select style={inputStyle} value={style}
                  onChange={(e) => setStyle(e.target.value)}>
            <option value="cinematic">Cinematic</option>
            <option value="ugc">UGC / selfie</option>
            <option value="product">Product</option>
            <option value="anime">Anime</option>
            <option value="realistic">Realistic</option>
          </select>
        </label>
        <label style={{ fontSize: 13 }}>Provider
          <select style={inputStyle} value={provider}
                  onChange={(e) => setProvider(e.target.value)}>
            <option value="generic">Any / generic</option>
            <option value="runway">Runway</option>
            <option value="kling">Kling</option>
            <option value="luma">Luma</option>
            <option value="veo">Veo</option>
            <option value="sora">Sora</option>
          </select>
        </label>
      </div>

      <button onClick={enhance} disabled={busy || idea.trim().length < 3}
        style={{ width: "100%", minHeight: 50, marginTop: 20, border: 0,
                 borderRadius: 12, fontSize: 16, fontWeight: 700,
                 cursor: "pointer", color: "#fff",
                 background: "linear-gradient(90deg,#a855f7,#d946ef)",
                 opacity: busy || idea.trim().length < 3 ? 0.55 : 1 }}>
        {busy ? "Enhancing…" : "Enhance my prompt"}
      </button>

      {err && <p style={{ color: "#f87171", fontSize: 14 }}>{err}</p>}

      {result && (
        <div style={{ marginTop: 22, padding: 16, borderRadius: 14,
                      border: "1px solid var(--mx-line,#3b2a5a)",
                      background: "var(--mx-panel,#17102a)" }}>
          <strong>Enhanced prompt</strong>
          {result.source === "openrouter" && (
            <span style={{ fontSize: 12, color: "var(--mx-muted)" }}>
              {" "}· AI-rewritten
            </span>
          )}
          <p style={{ fontSize: 14, lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
            {result.enhanced_prompt}
          </p>
          <CopyButton text={result.enhanced_prompt} label="Copy prompt" />

          <strong style={{ display: "block", marginTop: 20 }}>
            Negative prompt
          </strong>
          <p style={{ fontSize: 13, lineHeight: 1.6, color: "var(--mx-muted)",
                      whiteSpace: "pre-wrap" }}>
            {result.negative_prompt}
          </p>
          <CopyButton text={result.negative_prompt} label="Copy negative" />

          <strong style={{ display: "block", marginTop: 20 }}>
            Why it works
          </strong>
          <ul style={{ fontSize: 13, lineHeight: 1.7, paddingLeft: 18,
                       color: "var(--mx-muted)" }}>
            {Object.entries(result.breakdown || {}).map(([k, v]) => (
              <li key={k}>
                <span style={{ color: "#e879f9", textTransform: "capitalize" }}>
                  {k}:
                </span>{" "}{v}
              </li>
            ))}
          </ul>
          {result.provider_notes && (
            <p style={{ fontSize: 13, color: "var(--mx-muted)" }}>
              {result.provider_notes}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
