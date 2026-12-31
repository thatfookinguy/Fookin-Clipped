"""Operator — powerful agent layer for Fookin Clipped.

Strong OpenRouter model + tool-calling over the studio: generate
image/video/lipsync (MuAPI), clip a URL, coloring book, prompt
enhance, schedule/publish, brand memory.

Safety model (engraved):
- Login required (enforced in main.py); owner/admin unlimited,
  plan limits counted when a spend action actually executes.
- Safe tools (enhance, remember/get brand) run immediately.
- Spend/publish tools NEVER execute from the model alone: they
  become pending actions the user approves in the desk UI.
- No key configured -> honest 503, never fake output.
- Brand memory is per-user JSON on the engine, user-owned.
"""
import json, time, uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import httpx
from config.settings import settings

SAFE_TOOLS = {"enhance_prompt", "remember_brand", "get_brand_memory", "get_playbook"}
APPROVAL_TOOLS = {"generate_image", "generate_video", "generate_lipsync",
                  "clip_url", "coloring_book", "schedule_publish"}

def _tool(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}

S = {"type": "string"}
TOOLS = [
 _tool("enhance_prompt", "Enhance a plain idea into a pro Fookin HD prompt",
       {"idea": S, "kind": {"type": "string", "enum": ["video", "image", "coloring"]},
        "style": S}, ["idea"]),
 _tool("remember_brand", "Save a brand fact (voice, colors, audience, offers, style) to memory",
       {"key": S, "value": S}, ["key", "value"]),
 _tool("get_brand_memory", "Read saved brand memory", {}, []),
 _tool("get_playbook", "Read a skill playbook: fookin_hd, cartoon_styles, viral_hook, ad, coloring, lipsync, caption, scheduler",
       {"name": S}, ["name"]),
 _tool("generate_image", "Generate an image via MuAPI (spends balance, needs user approval)",
       {"prompt": S, "model": S, "orientation": S}, ["prompt"]),
 _tool("generate_video", "Generate a video via MuAPI (spends balance, needs user approval)",
       {"prompt": S, "model": S, "duration": {"type": "number"}, "orientation": S}, ["prompt"]),
 _tool("generate_lipsync", "Lipsync face image/video + audio via MuAPI (needs approval)",
       {"prompt": S, "model": S, "image_url": S, "video_url": S, "audio_url": S}, ["prompt", "audio_url"]),
 _tool("clip_url", "Clip highlights from a video URL (needs approval)",
       {"source_url": S, "title": S, "niche": S}, ["source_url"]),
 _tool("coloring_book", "Create a coloring book PDF (needs approval)",
       {"theme": S, "audience": S, "style": S, "page_count": {"type": "integer"}}, ["theme"]),
 _tool("schedule_publish", "Schedule/publish a finished job to a connected account (needs approval)",
       {"job_id": S, "account_id": S, "caption": S, "schedule_at": S}, ["job_id", "account_id"]),
]

SYSTEM = """You are Operator, the AI production agent inside Fookin Clipped.
You plan and act: scripts, hooks, captions, prompts, generation, clipping,
coloring books, scheduling. Use tools when action beats talk. Fookin HD is
the house style: realistic, high-end, camera/lens/lighting/motion/texture,
no goofy hype. Cartoon styles: describe the style generically, original
characters, never copy exact copyrighted characters/shows for commercial work.
Spend/publish tools require the user's approval tap — propose them clearly.
Use brand memory when present; save durable brand facts with remember_brand.
Never invent results, prices, or that something published/generated."""

def configured() -> bool:
    return bool(getattr(settings, "OPENROUTER_API_KEY", None))

def public_status() -> Dict[str, Any]:
    return {"configured": configured(),
            "model": getattr(settings, "OPERATOR_MODEL", ""),
            "fallback_model": getattr(settings, "OPERATOR_FALLBACK_MODEL", ""),
            "tools": sorted(SAFE_TOOLS | APPROVAL_TOOLS),
            "playbooks": ["fookin_hd", "cartoon_styles", "viral_hook", "ad",
                          "coloring", "lipsync", "caption", "scheduler"],
            "approval_required_for": sorted(APPROVAL_TOOLS),
            "note": None if configured() else
                    "Set OPENROUTER_API_KEY in the engine .env and restart"}

# ── per-user brand memory + pending actions (engine-local JSON) ──
def _dir() -> Path:
    d = Path(settings.OUTPUT_DIR) / "operator"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _safe_id(user_id: str) -> str:
    return "".join(c for c in str(user_id) if c.isalnum() or c in "-_")[:64] or "anon"

def get_brand(user_id: str) -> Dict[str, Any]:
    p = _dir() / f"brand-{_safe_id(user_id)}.json"
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        return {}

def remember_brand(user_id: str, key: str, value: str) -> Dict[str, Any]:
    mem = get_brand(user_id)
    mem[str(key)[:80]] = str(value)[:2000]
    (_dir() / f"brand-{_safe_id(user_id)}.json").write_text(json.dumps(mem))
    return mem

def _actions_path() -> Path:
    return _dir() / "actions.json"

def _load_actions() -> Dict[str, Any]:
    p = _actions_path()
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        return {}

def create_pending(user_id: str, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
    actions = _load_actions()
    aid = uuid.uuid4().hex[:16]
    rec = {"id": aid, "user_id": str(user_id), "tool": tool, "args": args,
           "status": "pending_approval", "created_at": time.time(), "result": None}
    actions[aid] = rec
    _actions_path().write_text(json.dumps(actions))
    return rec

def get_action(action_id: str) -> Optional[Dict[str, Any]]:
    return _load_actions().get(action_id)

def _save_action(rec: Dict[str, Any]) -> None:
    actions = _load_actions()
    actions[rec["id"]] = rec
    _actions_path().write_text(json.dumps(actions))

def public_action(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {k: rec.get(k) for k in ("id", "tool", "args", "status", "result")}

async def execute_action(rec: Dict[str, Any], executors: Dict[str, Callable]) -> Dict[str, Any]:
    fn = executors.get(rec["tool"])
    if fn is None:
        rec["status"] = "error"; rec["result"] = {"error": f"No executor for {rec['tool']}"}
    else:
        try:
            out = fn(rec["args"], rec["user_id"])
            if hasattr(out, "__await__"):
                out = await out
            rec["status"] = "done"; rec["result"] = out
        except Exception as e:
            rec["status"] = "error"; rec["result"] = {"error": str(e)[:500]}
    _save_action(rec)
    return rec

def reject_action(rec: Dict[str, Any]) -> Dict[str, Any]:
    rec["status"] = "rejected"; _save_action(rec); return rec

# ── OpenRouter tool-calling loop ──
async def _llm(messages: List[Dict[str, Any]], transport=None) -> Dict[str, Any]:
    models = [getattr(settings, "OPERATOR_MODEL", "anthropic/claude-sonnet-4.5")]
    fb = getattr(settings, "OPERATOR_FALLBACK_MODEL", "")
    if fb and fb not in models:
        models.append(fb)
    last_err = None
    async with httpx.AsyncClient(timeout=120, transport=transport) as client:
        for model in models:
            try:
                r = await client.post(
                    f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                             "Content-Type": "application/json"},
                    json={"model": model, "messages": messages, "tools": TOOLS,
                          "temperature": 0.7,
                          "max_tokens": getattr(settings, "OPERATOR_MAX_TOKENS", 4096)})
                r.raise_for_status()
                return r.json()["choices"][0]["message"]
            except Exception as e:
                last_err = e
    raise RuntimeError(f"Operator model unavailable: {last_err}")

async def chat(user_id: str, message: str, history: Optional[List[Dict[str, Any]]] = None,
               executors: Optional[Dict[str, Callable]] = None, transport=None) -> Dict[str, Any]:
    if not configured():
        raise RuntimeError("Operator is not configured: set OPENROUTER_API_KEY in the engine .env and restart")
    executors = executors or {}
    brand = get_brand(user_id)
    from services import operator_playbooks as pb
    chosen = pb.select(message)
    msgs: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM +
        (f"\nBrand memory: {json.dumps(brand)}" if brand else "") +
        pb.prompt_block(chosen)}]
    for h in (history or [])[-20:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:8000]})
    msgs.append({"role": "user", "content": message[:8000]})
    pending, tool_results = [], []
    for _ in range(getattr(settings, "OPERATOR_MAX_STEPS", 4)):
        reply = await _llm(msgs, transport=transport)
        calls = reply.get("tool_calls") or []
        if not calls:
            return {"reply": reply.get("content") or "", "pending_actions": pending,
                    "tool_results": tool_results}
        msgs.append(reply)
        for call in calls:
            name = call.get("function", {}).get("name", "")
            try:
                args = json.loads(call.get("function", {}).get("arguments") or "{}")
            except Exception:
                args = {}
            if name in APPROVAL_TOOLS:
                rec = create_pending(user_id, name, args)
                pending.append(public_action(rec))
                result = {"status": "pending_approval", "action_id": rec["id"],
                          "note": "Waiting for user approval tap before spending/publishing"}
            elif name == "remember_brand":
                result = {"brand_memory": remember_brand(user_id, args.get("key", ""), args.get("value", ""))}
            elif name == "get_playbook":
                from services import operator_playbooks as pb
                book = pb.PLAYBOOKS.get(args.get("name", ""))
                result = book or {"error": "unknown playbook", "available": list(pb.PLAYBOOKS)}
            elif name == "get_brand_memory":
                result = {"brand_memory": get_brand(user_id)}
            elif name in SAFE_TOOLS and name in executors:
                out = executors[name](args, user_id)
                if hasattr(out, "__await__"):
                    out = await out
                result = out if isinstance(out, dict) else {"result": out}
            else:
                result = {"error": f"Unknown or unavailable tool: {name}"}
            tool_results.append({"tool": name, "result": result})
            msgs.append({"role": "tool", "tool_call_id": call.get("id", name),
                         "content": json.dumps(result)[:6000]})
    return {"reply": "I proposed the actions below — approve to run them.",
            "pending_actions": pending, "tool_results": tool_results}
