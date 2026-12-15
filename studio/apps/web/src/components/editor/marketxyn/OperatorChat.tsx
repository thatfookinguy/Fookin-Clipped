import { useCallback, useEffect, useRef, useState } from "react";
import {
  sendOperatorMessage,
  type OperatorAction,
  type OperatorMessage,
} from "../../../lib/operator/client";

type Props = {
  prefill?: string;
  onAction?: (action: OperatorAction) => void;
};

export function OperatorChat({ prefill = "", onAction }: Props) {
  const [messages, setMessages] = useState<OperatorMessage[]>([
    {
      id: "frank-hello",
      ts: Date.now(),
      role: "assistant",
      content:
        "Frank here. Paste a link, brief, or problem. I’ll route you to the right studio or draft the next step.",
    },
  ]);
  const [input, setInput] = useState(prefill);
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (prefill) setInput(prefill);
  }, [prefill]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setMessages((m) => [...m, { id: `u-${Date.now()}`, ts: Date.now(), role: "user", content: text }]);
    setBusy(true);
    try {
      const res = await sendOperatorMessage(text, messages);
      setMessages((m) => [
        ...m,
        { id: `a-${Date.now()}`, ts: Date.now(), role: "assistant", content: res.reply },
      ]);
      if (res.actions?.length) {
        for (const a of res.actions) onAction?.(a);
      }
    } catch (err) {
      setMessages((m) => [
        ...m,
        {
          id: `a-err-${Date.now()}`,
          ts: Date.now(),
          role: "assistant",
          content:
            "Local operator hit a snag. Check the API server or use the desk buttons above.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }, [input, busy, messages, onAction]);

  return (
    <div className="mx-operator">
      <div className="mx-operator-head">
        <strong>Operator</strong>
        <span className="mx-operator-sub">Frank · desk + Modal-ready</span>
      </div>
      <div className="mx-operator-thread">
        {messages.map((m, i) => (
          <div
            key={i}
            className={
              "mx-op-msg " + (m.role === "user" ? "user" : "assistant")
            }
          >
            {m.content}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
      <div className="mx-operator-compose">
        <textarea
          rows={2}
          value={input}
          placeholder="Ask Frank to route, draft, or fix…"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
        />
        <button
          type="button"
          className="mx-btn primary"
          disabled={busy || !input.trim()}
          onClick={send}
        >
          {busy ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
}
