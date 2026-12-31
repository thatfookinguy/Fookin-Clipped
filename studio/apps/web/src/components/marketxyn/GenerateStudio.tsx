import { useEffect, useMemo, useRef, useState } from "react";
import { getEngineBase } from "../../lib/mx-engine/client";
import {
  MUAPI_CATALOG,
  defaultModel,
  filterModels,
  isValidModelSlug,
  type MuKind,
  type MuModel,
} from "./muapi-catalog";

/**
 * AI Generate — MuAPI model picker.
 *
 * Pick any curated image/video/lipsync model (or paste any MuAPI
 * catalog slug — 600+ models), describe it, generate. Fookin HD house
 * style is engraved server-side (prompt enhancer + 1080×1920 default);
 * quality/orientation here just steer it. Each generation counts as
 * one clip against the plan limit (owner unlimited); login required
 * so public traffic can't spend the MuAPI balance.
 *
 * Engine: GET /generate/status, POST /generate/{image|video|lipsync},
 * GET /generate/{id}, GET /generate/{id}/file. Token: localStorage
 * "mx_token" (same as Account / Coloring).
 */

type Job = {
  id: string;
  kind: MuKind;
  model: string;
  status: string;
  error?: string | null;
  file_url?: string;
};

type Status = {
  configured: boolean;
  image_model?: string;
  video_model?: string;
  note?: string;
};

const inputStyle: React.CSSProperties = {
  display: "block", width: "100%", minHeight: 44, marginTop: 6,
  borderRadius: 10, border: "1px solid var(--mx-line, #3b2a5a)",
  background: "var(--mx-panel, #17102a)", color: "inherit", padding: "0 12px",
  fontSize: 16, boxSizing: "border-box",
};

const KIND_TABS: { id: MuKind; label: string; icon: string }[] = [
  { id: "video", label: "Video", icon: "🎬" },
  { id: "image", label: "Image", icon: "🖼️" },
  { id: "lipsync", label: "Lipsync", icon: "👄" },
];

function engine(): string {
  return getEngineBase().replace(/\/$/, "");
}

export function GenerateStudio() {
  const [kind, setKind] = useState<MuKind>("video");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<MuModel>(() => defaultModel("video"));
  const [customSlug, setCustomSlug] = useState("");
  const [useCustom, setUseCustom] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [quality, setQuality] = useState(
    () => localStorage.getItem("mx_quality") || "hd");
  const [orientation, setOrientation] = useState(
    () => localStorage.getItem("mx_orientation") || "vertical");
  const [duration, setDuration] = useState(5);
  const [imageUrl, setImageUrl] = useState("");
  const [videoUrl, setVideoUrl] = useState("");
  const [audioUrl, setAudioUrl] = useState("");
  const [status, setStatus] = useState<Status | null>(null);
  const [statusErr, setStatusErr] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [favorites, setFavorites] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem("mx_muapi_favs") || "[]"); }
    catch { return []; }
  });
  const timer = useRef<number | null>(null);
  const loggedIn = Boolean(localStorage.getItem("mx_token"));

  useEffect(() => { localStorage.setItem("mx_quality", quality); }, [quality]);
  useEffect(() => {
    localStorage.setItem("mx_orientation", orientation);
  }, [orientation]);
  useEffect(() => () => {
    if (timer.current) window.clearInterval(timer.current);
  }, []);

  useEffect(() => {
    let alive = true;
    fetch(`${engine()}/generate/status`)
      .then(async (r) => {
        const data = await r.json().catch(() => ({}));
        if (!alive) return;
        if (!r.ok) throw new Error(data.detail || `Engine error ${r.status}`);
        setStatus(data);
      })
      .catch((e: any) => {
        if (alive) setStatusErr(
          e.message || "Can't reach the engine — generation needs it online.");
      });
    return () => { alive = false; };
  }, []);

  const models = useMemo(() => {
    const list = filterModels(kind, query);
    // Favorites first, then the kind default, then catalog order.
    return [...list].sort((a, b) => {
      const fa = favorites.includes(a.id) ? 0 : 1;
      const fb = favorites.includes(b.id) ? 0 : 1;
      if (fa !== fb) return fa - fb;
      return Number(b.isDefault ?? false) - Number(a.isDefault ?? false);
    });
  }, [kind, query, favorites]);

  function pickKind(next: MuKind) {
    setKind(next);
    setSelected(defaultModel(next));
    setUseCustom(false);
    setErr("");
  }

  function toggleFav(id: string) {
    setFavorites((prev) => {
      const next = prev.includes(id)
        ? prev.filter((f) => f !== id)
        : [...prev, id];
      localStorage.setItem("mx_muapi_favs", JSON.stringify(next));
      return next;
    });
  }

  const modelSlug = useCustom ? customSlug.trim() : selected.id;
  const needsImage = kind === "lipsync" && selected.needs === "image+audio";
  const needsVideo = kind === "lipsync" && selected.needs === "video+audio";
  const canGenerate =
    !busy &&
    isValidModelSlug(modelSlug) &&
    (kind === "lipsync"
      ? audioUrl.trim().startsWith("http") &&
        (useCustom
          ? imageUrl.trim().startsWith("http") ||
            videoUrl.trim().startsWith("http")
          : needsImage
            ? imageUrl.trim().startsWith("http")
            : videoUrl.trim().startsWith("http"))
      : prompt.trim().length >= 3);

  async function generate() {
    setErr(""); setBusy(true); setJob(null);
    if (timer.current) window.clearInterval(timer.current);
    try {
      const token = localStorage.getItem("mx_token") || "";
      const res = await fetch(`${engine()}/generate/${kind}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          prompt: prompt.trim() || "talking avatar",
          model: modelSlug,
          duration,
          quality,
          orientation,
          ...(kind === "lipsync"
            ? {
                image_url: imageUrl.trim() || undefined,
                video_url: videoUrl.trim() || undefined,
                audio_url: audioUrl.trim(),
              }
            : {}),
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (res.status === 401) {
          throw new Error(
            "Log in first (Account tab) — AI generation needs an account " +
            "so it counts against your plan, not the public.");
        }
        if (res.status === 402) {
          throw new Error(
            `${data.detail || "Plan limit reached."} Each generation ` +
            "counts as one clip on your plan.");
        }
        throw new Error(data.detail || `Engine error ${res.status}`);
      }
      setJob(data);
      timer.current = window.setInterval(async () => {
        try {
          const r = await fetch(`${engine()}/generate/${data.id}`);
          const j = await r.json();
          setJob(j);
          if (j.status === "done" || j.status === "failed") {
            if (timer.current) window.clearInterval(timer.current);
            setBusy(false);
            if (j.status === "failed") {
              setErr(j.error || "Generation failed on the provider.");
            }
          }
        } catch { /* keep polling */ }
      }, 3000);
    } catch (e: any) {
      setErr(e.message || "Could not reach the engine");
      setBusy(false);
    }
  }

  const fileHref = job?.file_url ? `${engine()}${job.file_url}` : null;

  return (
    <div style={{ maxWidth: 640, margin: "0 auto", paddingBottom: 48 }}>
      <h2 style={{ marginTop: 0 }}>✨ AI Generate</h2>
      <p style={{ color: "var(--mx-muted)", fontSize: 14, lineHeight: 1.5 }}>
        Pick a model — {MUAPI_CATALOG.length} curated from MuAPI's 600+ —
        describe it, generate. Fookin HD is engraved: pro camera/light/
        texture prompt + 1080×1920 by default. Each generation counts as
        one clip on your plan (owner unlimited).
      </p>

      {status && !status.configured && (
        <p style={{ fontSize: 13, lineHeight: 1.5, padding: 12,
                    borderRadius: 12, border: "1px solid #7c2d12",
                    background: "#2a1408", color: "#fdba74" }}>
          Generation isn't switched on yet: the engine needs its MuAPI key
          (server .env) + restart. You can still browse models.
        </p>
      )}
      {statusErr && (
        <p style={{ fontSize: 13, color: "#f87171" }}>{statusErr}</p>
      )}
      {!loggedIn && (
        <p style={{ fontSize: 13, color: "var(--mx-muted)" }}>
          You're signed out — log in on the Account tab to generate.
        </p>
      )}

      {/* Kind tabs */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr",
                    gap: 8, marginTop: 16 }} role="tablist"
           aria-label="Generation type">
        {KIND_TABS.map((t) => (
          <button key={t.id} type="button" role="tab"
            aria-selected={kind === t.id}
            onClick={() => pickKind(t.id)}
            style={{ minHeight: 48, borderRadius: 12, cursor: "pointer",
                     fontSize: 15, fontWeight: 700,
                     border: "1px solid var(--mx-line,#3b2a5a)",
                     color: kind === t.id ? "#fff" : "inherit",
                     background: kind === t.id
                       ? "linear-gradient(90deg,#a855f7,#d946ef)"
                       : "var(--mx-panel,#17102a)" }}>
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      <label style={{ display: "block", fontSize: 13, marginTop: 16 }}>
        Search models
        <input style={inputStyle} value={query}
          placeholder="e.g. kling, fast, realistic, avatar, cheap…"
          onChange={(e) => setQuery(e.target.value)} />
      </label>

      {/* Model list */}
      <div style={{ display: "grid", gap: 8, marginTop: 12 }}>
        {models.map((m) => {
          const active = !useCustom && selected.id === m.id;
          const fav = favorites.includes(m.id);
          return (
            <div key={m.id}
              style={{ display: "flex", gap: 8, alignItems: "stretch" }}>
              <button type="button" onClick={() => {
                  setSelected(m); setUseCustom(false);
                }}
                aria-pressed={active}
                style={{ flex: 1, textAlign: "left", cursor: "pointer",
                         padding: "12px 14px", borderRadius: 12,
                         color: "inherit",
                         border: active
                           ? "2px solid #d946ef"
                           : "1px solid var(--mx-line,#3b2a5a)",
                         background: active
                           ? "#2a1547" : "var(--mx-panel,#17102a)" }}>
                <span style={{ display: "flex", justifyContent: "space-between",
                               gap: 8, flexWrap: "wrap" }}>
                  <strong style={{ fontSize: 15 }}>{m.label}</strong>
                  <span style={{ fontSize: 12, color: "#e879f9" }}>
                    {m.family}
                    {typeof m.credits === "number" &&
                      ` · ~${m.credits} credits`}
                  </span>
                </span>
                <span style={{ display: "block", fontSize: 13,
                               color: "var(--mx-muted)", marginTop: 4,
                               lineHeight: 1.45 }}>
                  {m.blurb}
                  {m.needs && ` Needs ${m.needs.replace("+", " + ")} URLs.`}
                </span>
                <span style={{ display: "block", fontSize: 11,
                               color: "var(--mx-muted)", marginTop: 4 }}>
                  {m.id} · {m.tags.join(" · ")}
                </span>
              </button>
              <button type="button" onClick={() => toggleFav(m.id)}
                aria-label={fav ? `Unfavorite ${m.label}` : `Favorite ${m.label}`}
                style={{ width: 44, borderRadius: 12, cursor: "pointer",
                         fontSize: 18, color: fav ? "#facc15" : "var(--mx-muted)",
                         border: "1px solid var(--mx-line,#3b2a5a)",
                         background: "var(--mx-panel,#17102a)" }}>
                {fav ? "★" : "☆"}
              </button>
            </div>
          );
        })}
        {models.length === 0 && (
          <p style={{ fontSize: 14, color: "var(--mx-muted)" }}>
            No curated model matches “{query}”. Clear the search, or use a
            custom slug below — any MuAPI catalog model works.
          </p>
        )}
      </div>

      {/* Custom slug: the rest of the 600+ */}
      <details style={{ marginTop: 14, fontSize: 13 }}>
        <summary style={{ cursor: "pointer", color: "#e879f9" }}>
          Custom model (any MuAPI slug)
        </summary>
        <label style={{ display: "block", marginTop: 10 }}>
          Model slug
          <input style={inputStyle} value={customSlug}
            placeholder="e.g. seedance-2-text-to-video"
            onChange={(e) => {
              setCustomSlug(e.target.value);
              setUseCustom(e.target.value.trim().length > 0);
            }} />
        </label>
        <p style={{ color: "var(--mx-muted)", lineHeight: 1.5 }}>
          Find slugs in MuAPI's playground. Per-model inputs vary — if a
          model rejects the standard prompt/aspect payload, the provider
          error is shown as-is.
        </p>
      </details>

      {/* Prompt / lipsync inputs */}
      {kind !== "lipsync" ? (
        <label style={{ display: "block", fontSize: 13, marginTop: 16 }}>
          Your idea (Fookin HD does the prompt writing)
          <textarea style={{ ...inputStyle, minHeight: 84,
                             padding: "10px 12px", resize: "vertical" }}
            value={prompt}
            placeholder={kind === "video"
              ? "e.g. a barber giving a fresh fade, client smiling at camera"
              : "e.g. purple neon sneaker product shot on black"}
            onChange={(e) => setPrompt(e.target.value)} />
        </label>
      ) : (
        <div style={{ marginTop: 16, display: "grid", gap: 12 }}>
          {(needsImage || useCustom) && (
            <label style={{ fontSize: 13 }}>Face image URL
              <input style={inputStyle} value={imageUrl} inputMode="url"
                placeholder="https://…/portrait.jpg"
                onChange={(e) => setImageUrl(e.target.value)} />
            </label>
          )}
          {(needsVideo || useCustom) && (
            <label style={{ fontSize: 13 }}>Face video URL
              <input style={inputStyle} value={videoUrl} inputMode="url"
                placeholder="https://…/talking.mp4"
                onChange={(e) => setVideoUrl(e.target.value)} />
            </label>
          )}
          <label style={{ fontSize: 13 }}>Audio URL (MP3/WAV/M4A)
            <input style={inputStyle} value={audioUrl} inputMode="url"
              placeholder="https://…/voice.mp3"
              onChange={(e) => setAudioUrl(e.target.value)} />
          </label>
          <label style={{ fontSize: 13 }}>Direction (optional)
            <input style={inputStyle} value={prompt}
              placeholder="e.g. natural expressions, slight head movement"
              onChange={(e) => setPrompt(e.target.value)} />
          </label>
          <p style={{ fontSize: 12, color: "var(--mx-muted)", margin: 0,
                      lineHeight: 1.5 }}>
            Source files must be reachable by public URL for now.
          </p>
        </div>
      )}

      <div style={{ display: "grid",
                    gridTemplateColumns: kind === "video" ? "1fr 1fr 1fr" : "1fr 1fr",
                    gap: 12, marginTop: 14 }}>
        <label style={{ fontSize: 13 }}>Quality
          <select style={inputStyle} value={quality}
                  onChange={(e) => setQuality(e.target.value)}>
            <option value="hd">Fookin HD (default)</option>
            <option value="fast">Fast</option>
          </select>
        </label>
        <label style={{ fontSize: 13 }}>Orientation
          <select style={inputStyle} value={orientation}
                  onChange={(e) => setOrientation(e.target.value)}>
            <option value="vertical">Vertical 9:16</option>
            <option value="landscape">Landscape 16:9</option>
            <option value="square">Square 1:1</option>
          </select>
        </label>
        {kind === "video" && (
          <label style={{ fontSize: 13 }}>Seconds
            <select style={inputStyle} value={duration}
                    onChange={(e) => setDuration(Number(e.target.value))}>
              {[3, 5, 8, 10].map((s) => (
                <option key={s} value={s}>{s}s</option>
              ))}
            </select>
          </label>
        )}
      </div>

      <button onClick={generate} disabled={!canGenerate}
        style={{ width: "100%", minHeight: 52, marginTop: 20, border: 0,
                 borderRadius: 12, fontSize: 16, fontWeight: 700,
                 cursor: "pointer", color: "#fff",
                 background: "linear-gradient(90deg,#a855f7,#d946ef)",
                 opacity: canGenerate ? 1 : 0.55 }}>
        {busy
          ? `Generating with ${modelSlug}…`
          : `Generate ${kind} · ${useCustom ? modelSlug || "custom" : selected.label}`}
      </button>

      {err && <p style={{ color: "#f87171", fontSize: 14, lineHeight: 1.5 }}>{err}</p>}

      {job && (
        <div style={{ marginTop: 22, padding: 16, borderRadius: 14,
                      border: "1px solid var(--mx-line,#3b2a5a)",
                      background: "var(--mx-panel,#17102a)" }}>
          <strong>{job.model}</strong>
          <p style={{ fontSize: 13, color: "var(--mx-muted)", margin: "6px 0" }}>
            {job.status === "done"
              ? "Done — preview below."
              : job.status === "failed"
                ? `Failed: ${job.error || "provider error"}`
                : `Working… (${job.status}) video can take a few minutes.`}
          </p>
          {busy && (
            <div style={{ height: 10, borderRadius: 6, background: "#2a1b47",
                          overflow: "hidden" }}>
              <div style={{ height: "100%", width: "45%",
                            background: "linear-gradient(90deg,#a855f7,#d946ef)" }} />
            </div>
          )}
          {fileHref && job.kind === "image" && (
            <img src={fileHref} alt="Generated image"
              style={{ width: "100%", borderRadius: 12, marginTop: 12 }} />
          )}
          {fileHref && job.kind !== "image" && (
            <video src={fileHref} controls playsInline
              style={{ width: "100%", borderRadius: 12, marginTop: 12,
                       background: "#000" }} />
          )}
          {fileHref && (
            <a href={fileHref} download
              style={{ display: "block", textAlign: "center", marginTop: 14,
                       padding: "14px 0", borderRadius: 12, fontWeight: 700,
                       color: "#fff", textDecoration: "none",
                       background: "linear-gradient(90deg,#a855f7,#d946ef)" }}>
              ⬇ Download {job.kind === "image" ? "image" : "video"}
            </a>
          )}
        </div>
      )}
    </div>
  );
}
