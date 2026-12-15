"use client";

import { useCallback, useEffect, useState } from "react";

type VideoProject = {
  id: string;
  name: string;
  prompt: string;
  format: string;
  voiceover: boolean;
  status: string;
  createdAt: string;
};

type ProductionJob = {
  id: string;
  projectId?: string;
  projectName?: string;
  status: string;
  createdAt: string;
  message?: string;
  progress?: number;
  videoUrl?: string;
};

const FOOKIN_CLIPPED_API =
  process.env.NEXT_PUBLIC_FOOKIN_CLIPPED_API_URL || "http://127.0.0.1:8741";

export default function Home() {
  const [tab, setTab] = useState<"create" | "clip">("clip");
  const [prompt, setPrompt] = useState("");
  const [project, setProject] = useState("");
  const [format, setFormat] = useState("16:9 YouTube");
  const [voiceover, setVoiceover] = useState(true);
  const [projects, setProjects] = useState<VideoProject[]>([]);
  const [jobs, setJobs] = useState<ProductionJob[]>([]);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [queueingId, setQueueingId] = useState<string | null>(null);

  const [clipTitle, setClipTitle] = useState("");
  const [clipUrl, setClipUrl] = useState("");
  const [clipFile, setClipFile] = useState<File | null>(null);
  const [clipNiche, setClipNiche] = useState("");
  const [clipVo, setClipVo] = useState(false);
  const [clipping, setClipping] = useState(false);
  const [clipJobs, setClipJobs] = useState<any[]>([]);

  const loadProjects = useCallback(async () => {
    try {
      const [projectResponse, jobResponse] = await Promise.all([
        fetch("/api/projects", { cache: "no-store" }),
        fetch("/api/jobs", { cache: "no-store" }),
      ]);
      if (projectResponse.ok) {
        const projectData = (await projectResponse.json()) as {
          projects: VideoProject[];
        };
        setProjects(projectData.projects || []);
      }
      if (jobResponse.ok) {
        const jobData = (await jobResponse.json()) as { jobs: ProductionJob[] };
        setJobs(jobData.jobs || []);
      }
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not reach the project API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const loadClipJobs = useCallback(async () => {
    try {
      const res = await fetch(`${FOOKIN_CLIPPED_API}/jobs?limit=30`, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      const items = (data.jobs || data.items || data || []) as any[];
      const list = Array.isArray(items) ? items : [];
      setClipJobs(
        list.filter(
          (j) =>
            j?.metadata?.job_type === "clip" ||
            String(j?.prompt || "").startsWith("clip:")
        )
      );
    } catch {
      /* backend offline */
    }
  }, []);

  useEffect(() => {
    void loadProjects();
    void loadClipJobs();
    const timer = setInterval(() => {
      void loadProjects();
      void loadClipJobs();
    }, 4000);
    return () => clearInterval(timer);
  }, [loadProjects, loadClipJobs]);

  async function createProject() {
    if (!prompt.trim()) {
      setMessage("Please describe your video first.");
      return;
    }
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: project.trim() || "Untitled video",
          prompt: prompt.trim(),
          format,
          voiceover,
        }),
      });
      const data = (await response.json()) as {
        project?: VideoProject;
        error?: string;
      };
      if (!response.ok || !data.project)
        throw new Error(data.error || "The project could not be saved.");
      setProjects((current) => [data.project!, ...current]);
      setMessage("Project saved.");
      setProject("");
      setPrompt("");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function queueProject(item: VideoProject) {
    setQueueingId(item.id);
    setMessage("");
    try {
      const response = await fetch("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ projectId: item.id }),
      });
      const data = (await response.json()) as {
        job?: ProductionJob;
        message?: string;
        error?: string;
        source?: string;
      };
      if (!response.ok || !data.job)
        throw new Error(data.error || "Could not queue this project.");
      setMessage(
        data.message ||
          `"${item.name}" queued${data.source === "fookin-clipped" ? " (Fookin Clipped)" : ""}.`
      );
      await loadProjects();
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not queue this project."
      );
    } finally {
      setQueueingId(null);
    }
  }

  async function submitClip() {
    if (!clipUrl.trim() && !clipFile) {
      setMessage("Paste a video link or upload a file.");
      return;
    }
    setClipping(true);
    setMessage("");
    try {
      if (clipFile) {
        const fd = new FormData();
        fd.append("file", clipFile);
        if (clipTitle) fd.append("title", clipTitle);
        if (clipNiche) fd.append("niche", clipNiche);
        fd.append("target_duration_min", "15");
        fd.append("target_duration_max", "30");
        fd.append("add_voiceover", String(clipVo));
        const res = await fetch(`${FOOKIN_CLIPPED_API}/clips/upload`, {
          method: "POST",
          body: fd,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || data.error || "Upload failed");
        setMessage(`Clip job queued: ${data.id || "ok"}`);
      } else {
        const res = await fetch(`${FOOKIN_CLIPPED_API}/clips`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: clipTitle || "Highlight Clip",
            source_url: clipUrl.trim(),
            niche: clipNiche || undefined,
            target_duration_min: 15,
            target_duration_max: 30,
            add_voiceover: clipVo,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || data.error || "Clip failed");
        setMessage(`Clip job queued: ${data.id}`);
      }
      setClipFile(null);
      setClipUrl("");
      await loadClipJobs();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Clip request failed.");
    } finally {
      setClipping(false);
    }
  }

  const statusColor = (s: string) => {
    const v = (s || "").toLowerCase();
    if (v.includes("complete")) return "#22c55e";
    if (v.includes("fail")) return "#ef4444";
    if (v.includes("queue") || v.includes("pending")) return "#94a3b8";
    return "#a78bfa";
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#0f1115",
        color: "#e5e7eb",
        fontFamily:
          "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
      }}
    >
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "16px 28px",
          borderBottom: "1px solid #1f2430",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              background: "linear-gradient(135deg,#8b5cf6,#06b6d4)",
              display: "grid",
              placeItems: "center",
              fontWeight: 800,
            }}
          >
            A
          </div>
          <div>
            <div style={{ fontWeight: 700 }}>FOOKIN_CLIPPED</div>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>AI Content Studio</div>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {(["clip", "create"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{
                border: "none",
                borderRadius: 999,
                padding: "8px 16px",
                cursor: "pointer",
                background: tab === t ? "#7c3aed" : "#1a1f2b",
                color: tab === t ? "white" : "#cbd5e1",
                fontWeight: 600,
                fontSize: 13,
              }}
            >
              {t === "clip" ? "Clipping" : "Create video"}
            </button>
          ))}
        </div>
      </header>

      <main
        style={{
          maxWidth: 1180,
          margin: "0 auto",
          padding: "24px 20px 48px",
          display: "grid",
          gridTemplateColumns: "1.05fr 0.95fr",
          gap: 20,
        }}
      >
        <section
          style={{
            background: "#151922",
            border: "1px solid #232a3a",
            borderRadius: 16,
            padding: 22,
          }}
        >
          {tab === "clip" ? (
            <>
              <h2 style={{ margin: "0 0 6px", fontSize: 20 }}>Make a clip</h2>
              <p style={{ margin: "0 0 18px", color: "#94a3b8", fontSize: 13 }}>
                Upload a video or paste a shared link. Fookin Clipped finds highlights,
                burns captions, and exports TikTok / Reels ready files.
              </p>

              <label style={labelStyle}>Title (optional)</label>
              <input
                value={clipTitle}
                onChange={(e) => setClipTitle(e.target.value)}
                placeholder="e.g. Best moment from stream"
                style={inputStyle}
              />

              <label style={labelStyle}>Video link</label>
              <input
                value={clipUrl}
                onChange={(e) => setClipUrl(e.target.value)}
                placeholder="YouTube, TikTok, direct mp4 URL…"
                style={inputStyle}
              />

              <div style={{ textAlign: "center", color: "#64748b", margin: "10px 0" }}>
                or
              </div>

              <label style={labelStyle}>Upload video</label>
              <input
                type="file"
                accept="video/*"
                onChange={(e) => setClipFile(e.target.files?.[0] || null)}
                style={{ ...inputStyle, padding: 10 }}
              />
              {clipFile && (
                <div
                  style={{
                    fontSize: 12,
                    color: "#a78bfa",
                    marginTop: -8,
                    marginBottom: 12,
                  }}
                >
                  Selected: {clipFile.name}
                </div>
              )}

              <label style={labelStyle}>Niche (helps titles & hashtags)</label>
              <input
                value={clipNiche}
                onChange={(e) => setClipNiche(e.target.value)}
                placeholder="affiliate tech, fitness, comedy…"
                style={inputStyle}
              />

              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  margin: "14px 0 18px",
                }}
              >
                <span style={{ fontSize: 13, color: "#cbd5e1" }}>
                  Polly voiceover intro
                </span>
                <button
                  type="button"
                  onClick={() => setClipVo((v) => !v)}
                  style={{
                    width: 46,
                    height: 26,
                    borderRadius: 999,
                    border: "none",
                    cursor: "pointer",
                    background: clipVo ? "#7c3aed" : "#334155",
                    position: "relative",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      top: 3,
                      left: clipVo ? 24 : 3,
                      width: 20,
                      height: 20,
                      borderRadius: "50%",
                      background: "white",
                    }}
                  />
                </button>
              </div>

              <button
                onClick={() => void submitClip()}
                disabled={clipping}
                style={primaryBtnStyle}
              >
                {clipping ? "Queuing…" : "Generate 15–30s clip"}
              </button>

              <p
                style={{
                  marginTop: 14,
                  fontSize: 12,
                  color: "#64748b",
                  lineHeight: 1.5,
                }}
              >
                Titles, description, and hashtags use your LLM setting
                (OpenRouter or Ollama). Whisper turns speech into text; the LLM
                scores highlights and writes the package. Neither model watches
                raw video frames.
              </p>
            </>
          ) : (
            <>
              <h2 style={{ margin: "0 0 6px", fontSize: 20 }}>New Video Project</h2>
              <p style={{ margin: "0 0 18px", color: "#94a3b8", fontSize: 13 }}>
                Create a full AI-powered video project.
              </p>

              <label style={labelStyle}>Project name</label>
              <input
                value={project}
                onChange={(e) => setProject(e.target.value)}
                placeholder="Enter project name…"
                style={inputStyle}
              />

              <label style={labelStyle}>Video description / prompt</label>
              <textarea
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Describe style, scenes, and key points…"
                rows={5}
                style={{ ...inputStyle, resize: "vertical" }}
              />

              <label style={labelStyle}>Format</label>
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value)}
                style={inputStyle}
              >
                <option>16:9 YouTube</option>
                <option>9:16 TikTok/Reels</option>
                <option>1:1 Feed</option>
              </select>

              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  margin: "14px 0 18px",
                }}
              >
                <span style={{ fontSize: 13 }}>Voiceover</span>
                <button
                  type="button"
                  onClick={() => setVoiceover((v) => !v)}
                  style={{
                    width: 46,
                    height: 26,
                    borderRadius: 999,
                    border: "none",
                    cursor: "pointer",
                    background: voiceover ? "#7c3aed" : "#334155",
                    position: "relative",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      top: 3,
                      left: voiceover ? 24 : 3,
                      width: 20,
                      height: 20,
                      borderRadius: "50%",
                      background: "white",
                    }}
                  />
                </button>
              </div>

              <button
                onClick={() => void createProject()}
                disabled={saving}
                style={primaryBtnStyle}
              >
                {saving ? "Saving…" : "Save Project"}
              </button>
            </>
          )}
        </section>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section style={cardStyle}>
            <div style={cardHeaderStyle}>
              <strong>{tab === "clip" ? "Clip jobs" : "Saved Projects"}</strong>
            </div>
            {tab === "clip" ? (
              !clipJobs.length ? (
                <p style={{ color: "#64748b", fontSize: 13 }}>
                  {loading
                    ? "Loading…"
                    : "No clip jobs yet. Upload a file or paste a link."}
                </p>
              ) : (
                clipJobs.slice(0, 8).map((j) => (
                  <div key={j.id} style={rowStyle}>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: 14 }}>
                        {j.title || j.id}
                      </div>
                      <div style={{ fontSize: 12, color: "#94a3b8" }}>
                        {(j.status || "").toString()}
                        {typeof j.progress === "number"
                          ? ` · ${Math.round(j.progress * 100)}%`
                          : ""}
                      </div>
                    </div>
                    <span
                      style={{
                        fontSize: 11,
                        fontWeight: 700,
                        color: statusColor(j.status),
                        textTransform: "uppercase",
                      }}
                    >
                      {j.status}
                    </span>
                  </div>
                ))
              )
            ) : projects.length === 0 ? (
              <p style={{ color: "#64748b", fontSize: 13 }}>No projects yet.</p>
            ) : (
              projects.map((item) => (
                <div key={item.id} style={rowStyle}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>{item.name}</div>
                    <div style={{ fontSize: 12, color: "#94a3b8" }}>
                      {item.format} · {item.status}
                    </div>
                  </div>
                  <button
                    onClick={() => void queueProject(item)}
                    disabled={queueingId === item.id}
                    style={smallBtnStyle}
                  >
                    {queueingId === item.id ? "…" : "Queue"}
                  </button>
                </div>
              ))
            )}
          </section>

          <section style={cardStyle}>
            <div style={cardHeaderStyle}>
              <strong>Production Queue</strong>
            </div>
            {jobs.length === 0 ? (
              <p style={{ color: "#64748b", fontSize: 13 }}>Queue is empty.</p>
            ) : (
              jobs.slice(0, 6).map((job) => (
                <div key={job.id} style={rowStyle}>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      {job.projectName || job.id}
                    </div>
                    <div
                      style={{
                        marginTop: 6,
                        height: 6,
                        background: "#1f2937",
                        borderRadius: 99,
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          width: `${Math.round((job.progress || 0) * 100)}%`,
                          height: "100%",
                          background: "linear-gradient(90deg,#8b5cf6,#06b6d4)",
                        }}
                      />
                    </div>
                  </div>
                  <span
                    style={{
                      fontSize: 11,
                      fontWeight: 700,
                      color: statusColor(job.status),
                      marginLeft: 12,
                    }}
                  >
                    {job.status}
                  </span>
                </div>
              ))
            )}
          </section>
        </div>
      </main>

      {message && (
        <div
          style={{
            position: "fixed",
            left: 20,
            bottom: 20,
            background: "#1e293b",
            border: "1px solid #334155",
            color: "#e2e8f0",
            padding: "12px 16px",
            borderRadius: 12,
            maxWidth: 420,
            fontSize: 13,
            boxShadow: "0 10px 40px rgba(0,0,0,0.4)",
          }}
        >
          {message}
          <button
            onClick={() => setMessage("")}
            style={{
              marginLeft: 12,
              border: "none",
              background: "transparent",
              color: "#94a3b8",
              cursor: "pointer",
            }}
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
}

const labelStyle: React.CSSProperties = {
  display: "block",
  fontSize: 12,
  color: "#94a3b8",
  marginBottom: 6,
  marginTop: 4,
};

const inputStyle: React.CSSProperties = {
  width: "100%",
  boxSizing: "border-box",
  background: "#0f141d",
  border: "1px solid #2a3344",
  borderRadius: 10,
  color: "#e5e7eb",
  padding: "12px 14px",
  marginBottom: 12,
  fontSize: 14,
  outline: "none",
};

const primaryBtnStyle: React.CSSProperties = {
  width: "100%",
  border: "none",
  borderRadius: 12,
  padding: "14px 16px",
  fontWeight: 700,
  fontSize: 14,
  cursor: "pointer",
  color: "white",
  background: "linear-gradient(90deg,#7c3aed,#2563eb)",
};

const cardStyle: React.CSSProperties = {
  background: "#151922",
  border: "1px solid #232a3a",
  borderRadius: 16,
  padding: 18,
};

const cardHeaderStyle: React.CSSProperties = {
  display: "flex",
  justifyContent: "space-between",
  marginBottom: 14,
  fontSize: 14,
};

const rowStyle: React.CSSProperties = {
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: 12,
  padding: "12px 0",
  borderTop: "1px solid #1f2937",
};

const smallBtnStyle: React.CSSProperties = {
  border: "1px solid #4c1d95",
  background: "#1e1b4b",
  color: "#c4b5fd",
  borderRadius: 8,
  padding: "8px 12px",
  fontSize: 12,
  fontWeight: 600,
  cursor: "pointer",
};
