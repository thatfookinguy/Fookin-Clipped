import React, { useMemo, useState } from "react";
import {
  detectMusicMode,
  localMusicPlan,
  parseEditPlan,
  type EditPlan,
} from "./ClipPackMusicPlan";

function operatorUrl(): string {
  if (typeof window === "undefined") return "http://127.0.0.1:8787/operator";
  return localStorage.getItem("mx_operator_url") || "http://127.0.0.1:8787/operator";
}

async function askAi(prompt: string): Promise<{ reply: string; backend?: string } | null> {
  try {
    const res = await fetch(operatorUrl(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: prompt, history: [] }),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as { reply?: string; meta?: { backend?: string } };
    const reply = (data.reply || "").trim();
    if (!reply) return null;
    return { reply, backend: data.meta?.backend };
  } catch {
    return null;
  }
}

function splitLines(text: string): string[] {
  return text
    .split(/\r?\n|,|;|\u2022|\t/)
    .map((s) => s.replace(/^[-*\d.)\s]+/, "").trim())
    .filter(Boolean);
}

/**
 * Clip Pack — Option A slice: music/character selection sheet.
 * Full product-short path is being restored; this path is the music plan flow.
 */
export function ClipPackStudio() {
  const [lookingFor, setLookingFor] = useState("");
  const [notAccepted, setNotAccepted] = useState("");
  const [notes, setNotes] = useState("");
  const [targetSeconds, setTargetSeconds] = useState(60);
  const [uploadName, setUploadName] = useState<string | null>(null);
  const [plan, setPlan] = useState<EditPlan | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  const reqList = useMemo(() => splitLines(lookingFor), [lookingFor]);
  const banList = useMemo(() => splitLines(notAccepted), [notAccepted]);
  const musicLikely = detectMusicMode(lookingFor, notAccepted, notes, uploadName);

  const onFile = (file: File | null) => {
    if (!file) return;
    setUploadName(file.name);
  };

  const generatePlan = async () => {
    setBusy(true);
    setNote(null);
    const topic = notes || uploadName || "the source material";
    const prompt = [
      "You are a senior music-video / AMV / character-edit director for Fookin Clipped Clip Pack.",
      "SEAMLESS, PROFESSIONAL music-driven edit — not AI-slop.",
      `Target length: ~${targetSeconds}s.`,
      uploadName ? `Asset: ${uploadName}` : "",
      "Requirements:",
      reqList.length ? reqList.map((r) => `- ${r}`).join("\n") : "- cinematic character focus",
      "Avoid:",
      banList.length ? banList.map((r) => `- ${r}`).join("\n") : "- random comedy cuts",
      `Notes: ${topic}`,
      "Return ONLY JSON with keys: analysis {durationHint,energy,bpmHint,approach}, direction, progression [{label,description}], clips [{title,reason,suggestedInOut,musicSync,priority}], notes.",
    ]
      .filter(Boolean)
      .join("\n");

    const ai = await askAi(prompt);
    let next = ai?.reply ? parseEditPlan(ai.reply) : null;
    if (next && ai) next.backend = ai.backend || "openrouter";
    if (!next) {
      next = localMusicPlan(reqList, banList, topic, targetSeconds, uploadName);
      if (ai?.reply) {
        next.notes = (ai.reply.slice(0, 400) + "\n\n" + next.notes).trim();
        next.backend = (ai.backend || "openrouter") + "+local";
      }
    }
    setPlan(next);
    setNote(
      next.backend?.includes("local") && !ai
        ? "Local plan (start mx-api-server + OPENROUTER_API_KEY for AI)."
        : `Plan via ${next.backend || "AI"}`,
    );
    setBusy(false);
  };

  return (
    <div className="mx-studio" style={{ padding: 14, maxWidth: 720 }}>
      <h1 style={{ margin: "0 0 4px", fontSize: 20 }}>Clip pack</h1>
      <p style={{ margin: "0 0 14px", fontSize: 13, color: "#8b95a8" }}>
        Music / character plan mode (Option A). Paste Clipster requirements, optional track,
        get analysis + selection sheet. Timeline auto-place comes next.
      </p>

      <label style={{ display: "block", fontSize: 12, color: "#8b95a8", marginBottom: 10 }}>
        Looking for
        <textarea
          rows={4}
          value={lookingFor}
          onChange={(e) => setLookingFor(e.target.value)}
          style={fieldStyle}
          placeholder="Dark cinematic energy, character transformation, impact on the beat…"
        />
      </label>
      <label style={{ display: "block", fontSize: 12, color: "#8b95a8", marginBottom: 10 }}>
        Not accepted
        <textarea
          rows={3}
          value={notAccepted}
          onChange={(e) => setNotAccepted(e.target.value)}
          style={fieldStyle}
          placeholder="Random comedy cuts, weak openers, AI-slop…"
        />
      </label>
      <label style={{ display: "block", fontSize: 12, color: "#8b95a8", marginBottom: 10 }}>
        Notes / topic
        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          style={fieldStyle}
          placeholder="Character, show, vibe…"
        />
      </label>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 12 }}>
        <label style={{ fontSize: 12, color: "#8b95a8" }}>
          Target seconds
          <input
            type="number"
            min={15}
            max={180}
            value={targetSeconds}
            onChange={(e) => setTargetSeconds(Number(e.target.value) || 60)}
            style={{ ...fieldStyle, width: 100 }}
          />
        </label>
        <label style={{ fontSize: 12, color: "#8b95a8" }}>
          Track / clip
          <input
            type="file"
            accept="audio/*,video/*"
            onChange={(e) => onFile(e.target.files?.[0] || null)}
            style={{ display: "block", marginTop: 6 }}
          />
          {uploadName && <span style={{ fontSize: 12 }}>{uploadName}</span>}
        </label>
      </div>

      {musicLikely && (
        <p style={{ fontSize: 12, color: "#3dd6c6" }}>Music / character cues detected in brief.</p>
      )}

      <button
        type="button"
        disabled={busy}
        onClick={() => void generatePlan()}
        style={{
          border: "none",
          borderRadius: 10,
          padding: "10px 16px",
          fontWeight: 600,
          cursor: "pointer",
          background: "linear-gradient(135deg, #5b8cff, #4a6fd4)",
          color: "#fff",
        }}
      >
        {busy ? "Working…" : "Generate plan + selection sheet"}
      </button>
      {note && <p style={{ fontSize: 13, color: "#8b95a8" }}>{note}</p>}

      {plan && (
        <div style={{ marginTop: 18 }}>
          <h2 style={{ fontSize: 14 }}>Analysis</h2>
          <ul style={{ fontSize: 13, lineHeight: 1.45 }}>
            {plan.analysis.durationHint && <li>Duration: {plan.analysis.durationHint}</li>}
            {plan.analysis.energy && <li>Energy: {plan.analysis.energy}</li>}
            {plan.analysis.bpmHint && <li>BPM: {plan.analysis.bpmHint}</li>}
            {plan.analysis.approach && <li>Approach: {plan.analysis.approach}</li>}
          </ul>
          <h2 style={{ fontSize: 14 }}>Direction</h2>
          <p style={{ fontSize: 13 }}>{plan.direction}</p>
          <h2 style={{ fontSize: 14 }}>Visual progression</h2>
          <ol style={{ fontSize: 13, lineHeight: 1.45 }}>
            {plan.progression.map((b, i) => (
              <li key={i}>
                <strong>{b.label}</strong> — {b.description}
              </li>
            ))}
          </ol>
          <h2 style={{ fontSize: 14 }}>Selection sheet</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {plan.clips.map((c) => (
              <div
                key={c.id}
                style={{
                  border: "1px solid #2a3548",
                  borderRadius: 12,
                  padding: 12,
                  fontSize: 13,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <strong>{c.title}</strong>
                  <span style={{ fontSize: 11, border: "1px solid #2a3548", borderRadius: 999, padding: "2px 8px" }}>
                    {c.priority}
                  </span>
                </div>
                <p style={{ color: "#8b95a8", margin: "6px 0" }}>{c.reason}</p>
                {c.suggestedInOut && <span style={badge}>in/out: {c.suggestedInOut}</span>}{" "}
                {c.musicSync && <span style={badge}>sync: {c.musicSync}</span>}
              </div>
            ))}
          </div>
          {plan.notes && (
            <>
              <h2 style={{ fontSize: 14 }}>Notes</h2>
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  fontSize: 12,
                  background: "#0b0f17",
                  padding: 10,
                  borderRadius: 8,
                  border: "1px solid #2a3548",
                }}
              >
                {plan.notes}
              </pre>
            </>
          )}
        </div>
      )}
    </div>
  );
}

const fieldStyle: React.CSSProperties = {
  display: "block",
  width: "100%",
  marginTop: 6,
  borderRadius: 10,
  border: "1px solid #2a3548",
  background: "#121826",
  color: "inherit",
  padding: "10px 12px",
  font: "inherit",
  fontSize: 13,
};

const badge: React.CSSProperties = {
  fontSize: 11,
  padding: "2px 8px",
  borderRadius: 999,
  border: "1px solid #2a3548",
};
