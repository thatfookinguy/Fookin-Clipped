# Fookin Clipped AI wiring (no Bedrock required)

## Providers

| Provider | Use |
|----------|-----|
| **Ollama** | Local models for engine scripts / planning (`LLM_PROVIDER=ollama`) |
| **OpenRouter** | Cloud chat for operator + engine (`LLM_PROVIDER=openrouter` or `OPENROUTER_API_KEY` on API) |
| **Modal** | Cloud operator endpoint; uses OpenRouter when secret is set |
| Bedrock | Parked until AWS account is ready |

## Operator (Frank)

1. Local rules (always works offline)
2. `OPENROUTER_API_KEY` on `mx-api-server.mjs` → live answers
3. Or deploy Modal and set `MX_MODAL_URL`

```bash
# API with OpenRouter
export OPENROUTER_API_KEY=sk-or-v1-...
export OPENROUTER_MODEL=meta-llama/llama-3.2-3b-instruct
node apps/web/server/mx-api-server.mjs

# Modal (optional)
modal secret create openrouter OPENROUTER_API_KEY=sk-or-v1-...
modal deploy modal/operator_app.py
export MX_MODAL_URL=https://...modal.run
```

## Engine

```bash
cd engine
cp .env.example .env
# edit: LLM_PROVIDER=ollama  OR  openrouter + OPENROUTER_API_KEY
pip install -r requirements.txt
# Ollama: ollama pull llama3.2 && ollama serve
```

`services/llm_service.py` routes `generate()` to Ollama or OpenRouter.
`services/ollama_service.py` builds production scripts via that router.
