import { useEffect, useRef, useState } from "react";
import { getEngineBase } from "../../lib/mx-engine/client";

/**
 * Operator — agent chat. Strong model + tools server-side.
 * Spend/publish actions arrive as approval cards; nothing spends
 * or posts until the user taps Approve. Token: mx_token.
 */
type Pending = { id: string; tool: string; args: Record<string, unknown>; status: string; result?: unknown };
type Msg = { role: "user" | "assistant"; content: string; pending?: Pending[] };

const SUGGESTIONS = [
  "Make a realistic HD video idea for my product and generate it",
  "Remember my brand voice is bold and funny, purple/black",
  "Clip this video and give me hooks: ",
  "Design a 20-page coloring book theme that sells",
];

export function OperatorStudio() {
  const [msgs, setMsgs] = useState<Msg[]>([{
    role: "assistant",
    content: "I'm Operator. Tell me the goal — I'll plan it, use the studio tools, and ask before anything spends or publishes.",
  }]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [status, setStatus] = useState<{ configured: boolean; model?: string } | null>(null);
  const [brand, setBrand] = useState<Record<string, string>>({});
  const [books, setBooks] = useState<any[]>([]);
  const [showBooks, setShowBooks] = useState(false);
  const [copied, setCopied] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  const engine = getEngineBase().replace(/\/$/, "");
  const token = () => localStorage.getItem("mx_token") || "";
  const headers = () => ({ "Content-Type": "application/json", Authorization: `Bearer ${token()}` });

  useEffect(() => {
    fetch(`${engine}/operator/playbooks`).then(r => r.json()).then(d => setBooks(d.playbooks || [])).catch(() => {});
    fetch(`${engine}/operator/status`).then(r => r.json()).then(setStatus).catch(() => {});
    if (token()) fetch(`${engine}/operator/brand`, { headers: headers() })
      .then(r => r.json()).then(d => setBrand(d.brand_memory || {})).catch(() => {});
  }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  async function send(text?: string) {
    const message = (text ?? input).trim();
    if (!message || busy) return;
    if (!token()) { setErr("Log in first (Account) — Operator needs your account."); return; }
    setErr(""); setInput(""); setBusy(true);
    const history = msgs.map(m => ({ role: m.role, content: m.content }));
    setMsgs(m => [...m, { role: "user", content: message }]);
    try {
      const r = await fetch(`${engine}/operator/chat`, {
        method: "POST", headers: headers(), body: JSON.stringify({ message, history }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `Operator error ${r.status}`);
      setMsgs(m => [...m, { role: "assistant", content: d.reply || "(no reply)", pending: d.pending_actions || [] }]);
    } catch (e) { setErr(String((e as Error).message || e)); }
    setBusy(false);
  }

  async function act(p: Pending, verb: "approve" | "reject") {
    setBusy(true); setErr("");
    try {
      const r = await fetch(`${engine}/operator/actions/${p.id}/${verb}`,
        { method: "POST", headers: headers() });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `Error ${r.status}`);
      setMsgs(m => m.map(msg => ({ ...msg, pending: msg.pending?.map(x =>
        x.id === p.id ? { ...x, status: d.status, result: d.result } : x) })));
    } catch (e) { setErr(String((e as Error).message || e)); }
    setBusy(false);
  }

  return (
    <div style={{ maxWidth: 760, margin: "0 auto", display: "flex", flexDirection: "column", gap: 12 }}>
      <h2 style={{ margin: 0 }}>🤖 Operator</h2>
      <p style={{ margin: 0, fontSize: 13, color: "var(--mx-muted,#b9a8d9)" }}>
        Agent with studio tools — generate, clip, coloring, schedule.
        Approval tap required before spend/publish.
        {status && !status.configured && " ⚠ Engine needs OPENROUTER_API_KEY set."}
        {status?.configured && status.model ? ` Model: ${status.model}` : ""}
      </p>
      {Object.keys(brand).length > 0 && (
        <div style={{ fontSize: 12, border: "1px solid #4c1d95", borderRadius: 10, padding: 10, background: "#17102a" }}>
          <strong>Brand memory:</strong>{" "}
          {Object.entries(brand).map(([k, v]) => `${k}: ${v}`).join(" · ")}
        </div>)}
      <div style={{ display: "flex", flexDirection: "column", gap: 10, minHeight: 280 }}>
        {msgs.map((m, i) => (
          <div key={i} style={{ alignSelf: m.role === "user" ? "flex-end" : "flex-start", maxWidth: "92%" }}>
            <div style={{ whiteSpace: "pre-wrap", fontSize: 15, lineHeight: 1.5, borderRadius: 14,
              padding: "10px 14px", color: "#fff",
              background: m.role === "user" ? "#6d28d9" : "#1e1433",
              border: "1px solid #4c1d95" }}>{m.content}</div>
            {m.pending?.map(p => (
              <div key={p.id} style={{ marginTop: 8, border: "1px solid #a855f7", borderRadius: 12,
                padding: 12, background: "#120a24", fontSize: 13 }}>
                <strong>⚡ {p.tool.replace(/_/g, " ")}</strong>
                <pre style={{ whiteSpace: "pre-wrap", margin: "6px 0", color: "#d8b4fe" }}>
                  {JSON.stringify(p.args, null, 1)}</pre>
                {p.status === "pending_approval" ? (
                  <div style={{ display: "flex", gap: 8 }}>
                    <button disabled={busy} onClick={() => act(p, "approve")}
                      style={{ minHeight: 44, flex: 1, borderRadius: 10, border: 0,
                        background: "#7c3aed", color: "#fff", fontWeight: 700 }}>Approve & run</button>
                    <button disabled={busy} onClick={() => act(p, "reject")}
                      style={{ minHeight: 44, flex: 1, borderRadius: 10,
                        border: "1px solid #4c1d95", background: "transparent", color: "#e9d5ff" }}>Reject</button>
                  </div>) : (
                  <div>{p.status}{p.result ? `: ${JSON.stringify(p.result).slice(0, 300)}` : ""}</div>)}
              </div>))}
          </div>))}
        {busy && <div style={{ color: "#c4b5fd", fontSize: 13 }}>Operator working…</div>}
        <div ref={endRef} />
      </div>
      {err && <div style={{ color: "#fca5a5", fontSize: 13 }}>{err}</div>}
      <button onClick={() => setShowBooks(!showBooks)} style={{ alignSelf: "flex-start", fontSize: 13,
        borderRadius: 999, border: "1px solid #a855f7", background: "#1e1433", color: "#e9d5ff", padding: "8px 14px" }}>
        📚 Skills & templates {showBooks ? "▲" : "▼"}</button>
      {showBooks && books.map(b => (
        <div key={b.id} style={{ border: "1px solid #4c1d95", borderRadius: 12, padding: 12, background: "#120a24", fontSize: 13 }}>
          <strong>{b.title}</strong>
          <pre style={{ whiteSpace: "pre-wrap", color: "#d8b4fe", margin: "8px 0" }}>{b.template}</pre>
          <div style={{ color: "#b9a8d9" }}>Avoid: {b.negative}</div>
          <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
            <button onClick={() => { navigator.clipboard?.writeText(b.template); setCopied(b.id); }}
              style={{ minHeight: 40, flex: 1, borderRadius: 10, border: 0, background: "#7c3aed", color: "#fff", fontWeight: 700 }}>
              {copied === b.id ? "Copied ✓" : "Copy template"}</button>
            <button onClick={() => setInput(`Use the ${b.title} playbook: `)}
              style={{ minHeight: 40, flex: 1, borderRadius: 10, border: "1px solid #4c1d95", background: "transparent", color: "#e9d5ff" }}>
              Use with Operator</button>
          </div>
        </div>))}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
        {SUGGESTIONS.map(s => (
          <button key={s} onClick={() => setInput(s)} style={{ fontSize: 12, borderRadius: 999,
            border: "1px solid #4c1d95", background: "#17102a", color: "#e9d5ff", padding: "6px 10px" }}>{s}</button>))}
      </div>
      <div style={{ display: "flex", gap: 8, position: "sticky", bottom: 8 }}>
        <textarea value={input} onChange={e => setInput(e.target.value)} rows={2}
          placeholder="Tell Operator what to make…"
          onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          style={{ flex: 1, fontSize: 16, borderRadius: 12, padding: 12, color: "#fff",
            border: "1px solid #4c1d95", background: "#17102a", boxSizing: "border-box" }} />
        <button disabled={busy || !input.trim()} onClick={() => send()}
          style={{ minWidth: 84, borderRadius: 12, border: 0, background: "#7c3aed",
            color: "#fff", fontWeight: 700, fontSize: 15 }}>Send</button>
      </div>
    </div>
  );
}
