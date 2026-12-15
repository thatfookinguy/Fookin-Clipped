/**
 * Fookin Clipped operator API
 * Run: node apps/web/server/mx-api-server.mjs
 *
 * Priority:
 *  1. MX_MODAL_URL  → Modal operator (OpenRouter when secret set)
 *  2. OPENROUTER_API_KEY → direct OpenRouter from this process
 *  3. local keyword routing
 *
 * Bedrock not required.
 */
import http from "node:http";
import { URL } from "node:url";

const PORT = Number(process.env.MX_API_PORT || 8787);

function json(res, status, body) {
  const data = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
  });
  res.end(data);
}

function routeDesk(text) {
  const t = (text || "").toLowerCase();
  if (/youtube\.com|youtu\.be|clip|short|repost|tiktok/.test(t)) return "clips";
  if (/publish|caption|instagram|reddit|pinterest|post to/.test(t)) return "publish";
  if (/coloring|ebook|checklist|digital product|gumroad|etsy/.test(t)) return "products";
  if (/landing|webpage|squeeze|sales page/.test(t)) return "web";
  if (/script|storyboard|story\b|voiceover/.test(t)) return "video";
  if (/http|affiliate|offer|ad\b|campaign|cta/.test(t)) return "affiliate";
  return "affiliate";
}

function localReply(message) {
  const studio = routeDesk(message);
  const actions = studio ? [{ type: "navigate", studio }] : [];
  let reply =
    "Operator online (local rules). Set OPENROUTER_API_KEY or MX_MODAL_URL for full answers.";
  if (studio === "clips") reply = "Opening Clip pack. Paste more context (length, platform) if you have it.";
  if (studio === "affiliate") reply = "Opening Ad Pack. I'll draft hooks once the offer link is clear.";
  if (studio === "publish") reply = "Publish hub — ready for captions.";
  if (studio === "products") reply = "Digital products — describe the brief.";
  if (studio === "video") reply = "Story & video — give a topic for a short script.";
  if (studio === "web") reply = "Page studio — outline a landing page from your offer.";
  return { reply, actions, meta: { backend: "local" } };
}

const SYSTEM = `You are Frank, the Fookin Clipped desk operator.
Help ship affiliate ads, clips, captions, and digital products.
Be concise. When useful, say which studio to open: Ad Pack, Clip pack, Publish hub, Digital products, Story & video, Page studio.`;

async function openRouterReply(message, history = []) {
  const key = (process.env.OPENROUTER_API_KEY || "").trim();
  if (!key) return null;

  const model =
    process.env.OPENROUTER_MODEL || "meta-llama/llama-3.2-3b-instruct";
  const base = (process.env.OPENROUTER_BASE_URL || "https://openrouter.ai/api/v1").replace(
    /\/$/,
    "",
  );

  const messages = [{ role: "system", content: SYSTEM }];
  for (const h of (history || []).slice(-8)) {
    if (h && (h.role === "user" || h.role === "assistant") && h.content) {
      messages.push({ role: h.role, content: String(h.content).slice(0, 4000) });
    }
  }
  messages.push({ role: "user", content: String(message).slice(0, 6000) });

  const r = await fetch(`${base}/chat/completions`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${key}`,
      "Content-Type": "application/json",
      "HTTP-Referer": "https://marketxyn.studio",
      "X-Title": "Fookin Clipped Operator",
    },
    body: JSON.stringify({
      model,
      messages,
      temperature: 0.6,
      max_tokens: 800,
    }),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(`OpenRouter ${r.status}: ${t.slice(0, 300)}`);
  }
  const data = await r.json();
  const reply = data?.choices?.[0]?.message?.content?.trim() || "";
  const studio = routeDesk(message);
  return {
    reply,
    actions: [{ type: "navigate", studio }],
    meta: { backend: "openrouter", model },
  };
}

const server = http.createServer(async (req, res) => {
  if (req.method === "OPTIONS") return json(res, 204, {});

  const url = new URL(req.url || "/", `http://127.0.0.1:${PORT}`);

  if (req.method === "GET" && url.pathname === "/health") {
    return json(res, 200, {
      ok: true,
      service: "mx-api",
      openrouter: Boolean(process.env.OPENROUTER_API_KEY),
      modal: Boolean(process.env.MX_MODAL_URL),
    });
  }

  if (
    req.method === "POST" &&
    (url.pathname === "/operator" || url.pathname === "/mx-api/operator")
  ) {
    let body = "";
    for await (const chunk of req) body += chunk;
    let message = "";
    let history = [];
    try {
      const parsed = JSON.parse(body || "{}");
      message = parsed.message || parsed.text || "";
      history = parsed.history || [];
    } catch {
      message = body;
    }

    const modalUrl = process.env.MX_MODAL_URL;
    if (modalUrl) {
      try {
        const r = await fetch(modalUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message, history }),
        });
        if (r.ok) return json(res, 200, await r.json());
      } catch (e) {
        console.warn("Modal forward failed", e.message);
      }
    }

    try {
      const or = await openRouterReply(message, history);
      if (or?.reply) return json(res, 200, or);
    } catch (e) {
      console.warn("OpenRouter failed", e.message);
    }

    return json(res, 200, localReply(message));
  }

  json(res, 404, { error: "not found" });
});

server.listen(PORT, () => {
  console.log(`Fookin Clipped API on http://127.0.0.1:${PORT}`);
  console.log(
    `  OpenRouter: ${process.env.OPENROUTER_API_KEY ? "yes" : "no"} | Modal: ${process.env.MX_MODAL_URL || "no"}`,
  );
});
