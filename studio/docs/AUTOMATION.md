# Fookin Clipped — Automation runbook

Use this when scheduling Grok / agents to continue the build without re-explaining context.

---

## Automation prompt (copy-paste)

```
You are continuing Fookin Clipped on GitHub.

REPO: thatfookinguy/openreel-video
BRANCH: marketxyn-studios
READ FIRST: PROJECT.md and docs/AUTOMATION.md and docs/MARKETXYN_AI.md if present

CONTEXT:
- Fookin Clipped = software/desk. User brands = Brand kit (logos, clips).
- Clip pack = Clipster-style: paste looking-for + not-accepted, AI idea + fit-check, sources, clip job.
- AI: OpenRouter via apps/web/server/mx-api-server.mjs; Modal optional; Bedrock PARKED.
- Engine: engine/ for clip jobs; client at apps/web/src/lib/mx-engine/client.ts
- UI studios: apps/web/src/components/editor/marketxyn/
- Shell/nav: apps/web/src/components/marketxyn/

CURRENT PRIORITY (do in order unless user changed it):
1) Verify OpenRouter path works for Operator and Clip Pack idea/fit (no keys in client).
2) Engine clip job from public URL → status → output link.
3) Active brand looking-for / not-accepted prefill into Clip Pack.
4) Keep mobile-friendly desk; do not require Timeline on phone.

RULES:
- Commit only to marketxyn-studios.
- Small focused commits with clear messages.
- Never commit secrets.
- Prefer extending existing studios over new frameworks.
- After work: list files changed + what still blocked (keys, engine not running, etc.).

If stuck, write a short BLOCKERS section and stop rather than inventing AWS/Bedrock.
```

---

## Suggested automation cadence

| When | Goal |
|------|------|
| Daily / on demand | Advance CURRENT PRIORITY one step |
| After user message | Follow user ask; still respect BRANCH + PROJECT.md |
| Weekly | Summarize branch tip, open gaps, next 3 tasks |

---

## Checklist before an automated run

- [ ] Branch is `marketxyn-studios`
- [ ] `PROJECT.md` still accurate (update if structure changed)
- [ ] No secrets in diffs
- [ ] Clip/Brand/Digital paths still import without broken paths
- [ ] End with: Done / Next / Blockers

---

## Status report format (automation output)

```
## Done
- …

## Files
- path — why

## Next
- …

## Blockers
- …
```

---

## Secrets reminder (human only)

Set outside git:

```bash
export OPENROUTER_API_KEY=sk-or-v1-...
# optional
export OPENROUTER_MODEL=meta-llama/llama-3.2-3b-instruct
export MX_MODAL_URL=https://...
```

Base44: Dashboard → Secrets → same names.
