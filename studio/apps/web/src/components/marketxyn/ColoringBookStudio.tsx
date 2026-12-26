import { useEffect, useRef, useState } from "react";
import { getEngineBase } from "../../lib/mx-engine/client";

type Book = {
  id: string; title: string; status: string; progress: number;
  pages_done: number; page_count: number; image_source?: string;
  prompt_source?: string; error?: string; pdf_url?: string | null;
};

const inputStyle: React.CSSProperties = {
  display: "block", width: "100%", minHeight: 44, marginTop: 6,
  borderRadius: 10, border: "1px solid var(--mx-line, #3b2a5a)",
  background: "var(--mx-panel, #17102a)", color: "inherit", padding: "0 12px",
  fontSize: 16, boxSizing: "border-box",
};

export function ColoringBookStudio() {
  const [theme, setTheme] = useState("");
  const [title, setTitle] = useState("");
  const [audience, setAudience] = useState("kids");
  const [style, setStyle] = useState("cute");
  const [pages, setPages] = useState(20);
  const [book, setBook] = useState<Book | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(() => () => { if (timer.current) window.clearInterval(timer.current); }, []);

  async function generate() {
    setErr(""); setBusy(true); setBook(null);
    try {
      const token = localStorage.getItem("mx_token") || "";
      const res = await fetch(`${getEngineBase().replace(/\/$/, "")}/coloring-books`, {
        method: "POST",
        headers: { "Content-Type": "application/json",
                   ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify({ theme, title: title || undefined, audience,
                               style, page_count: pages }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `Engine error ${res.status}`);
      setBook(data);
      timer.current = window.setInterval(async () => {
        try {
          const r = await fetch(`${getEngineBase().replace(/\/$/, "")}/coloring-books/${data.id}`);
          const b = await r.json();
          setBook(b);
          if (b.status === "done" || b.status === "failed") {
            if (timer.current) window.clearInterval(timer.current);
            setBusy(false);
          }
        } catch { /* keep polling */ }
      }, 1500);
    } catch (e: any) {
      setErr(e.message || "Could not reach the engine");
      setBusy(false);
    }
  }

  const pdfHref = book?.pdf_url
    ? `${getEngineBase().replace(/\/$/, "")}${book.pdf_url}` : null;

  return (
    <div style={{ maxWidth: 560, margin: "0 auto", paddingBottom: 40 }}>
      <h2 style={{ marginTop: 0 }}>🎨 Coloring Book</h2>
      <p style={{ color: "var(--mx-muted)", fontSize: 14, lineHeight: 1.5 }}>
        Pick a theme, get a full printable coloring book PDF — cover plus
        10–50 line-art pages. Sell it on Etsy/KDP or print it at home.
        Free: 1 book/mo · Creator: 5 · Pro: 20.
      </p>

      <label style={{ display: "block", fontSize: 13, marginTop: 16 }}>
        Theme
        <input style={inputStyle} value={theme} placeholder="e.g. cute baby dinosaurs"
               onChange={(e) => setTheme(e.target.value)} />
      </label>
      <label style={{ display: "block", fontSize: 13, marginTop: 14 }}>
        Title (optional)
        <input style={inputStyle} value={title} placeholder="Auto-generated if blank"
               onChange={(e) => setTitle(e.target.value)} />
      </label>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 14 }}>
        <label style={{ fontSize: 13 }}>Audience
          <select style={inputStyle} value={audience} onChange={(e) => setAudience(e.target.value)}>
            <option value="kids">Kids</option>
            <option value="adults">Adults</option>
          </select>
        </label>
        <label style={{ fontSize: 13 }}>Style
          <select style={inputStyle} value={style} onChange={(e) => setStyle(e.target.value)}>
            <option value="cute">Cute</option>
            <option value="bold">Bold &amp; easy</option>
            <option value="intricate">Intricate</option>
          </select>
        </label>
      </div>
      <label style={{ display: "block", fontSize: 13, marginTop: 16 }}>
        Pages: <strong>{pages}</strong>
        <input type="range" min={10} max={50} step={5} value={pages}
               style={{ width: "100%", accentColor: "#a855f7" }}
               onChange={(e) => setPages(Number(e.target.value))} />
      </label>

      <button onClick={generate} disabled={busy || theme.trim().length < 2}
        style={{ width: "100%", minHeight: 50, marginTop: 20, border: 0,
                 borderRadius: 12, fontSize: 16, fontWeight: 700, cursor: "pointer",
                 color: "#fff", background: "linear-gradient(90deg,#a855f7,#d946ef)",
                 opacity: busy || theme.trim().length < 2 ? 0.55 : 1 }}>
        {busy ? "Generating…" : "Generate coloring book"}
      </button>

      {err && <p style={{ color: "#f87171", fontSize: 14 }}>{err}</p>}

      {book && (
        <div style={{ marginTop: 22, padding: 16, borderRadius: 14,
                      border: "1px solid var(--mx-line,#3b2a5a)",
                      background: "var(--mx-panel,#17102a)" }}>
          <strong>{book.title}</strong>
          <p style={{ fontSize: 13, color: "var(--mx-muted)", margin: "6px 0" }}>
            {book.status === "done"
              ? `Done — ${book.page_count} pages + cover`
              : book.status === "failed"
                ? `Failed: ${book.error || "unknown error"}`
                : `Drawing page ${book.pages_done} of ${book.page_count}…`}
            {book.image_source === "local-line-art" &&
              " · placeholder line art (add image provider key for AI pages)"}
          </p>
          <div style={{ height: 10, borderRadius: 6, background: "#2a1b47", overflow: "hidden" }}>
            <div style={{ height: "100%", width: `${book.progress}%`,
                          background: "linear-gradient(90deg,#a855f7,#d946ef)",
                          transition: "width .4s" }} />
          </div>
          {pdfHref && (
            <a href={pdfHref} download
               style={{ display: "block", textAlign: "center", marginTop: 16,
                        padding: "14px 0", borderRadius: 12, fontWeight: 700,
                        color: "#fff", textDecoration: "none",
                        background: "linear-gradient(90deg,#a855f7,#d946ef)" }}>
              ⬇ Download PDF
            </a>
          )}
        </div>
      )}
    </div>
  );
}
