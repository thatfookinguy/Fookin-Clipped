/** Model routing for MarketXyn agents — dropdown IDs, not user API keys. */
export type ModelRouting = {
  default?: string;
  research?: string;
  affiliate?: string;
  copy?: string;
  strategist?: string;
};

const KEY = "mx_bedrock_model_routing_v1";

export const BEDROCK_MODEL_OPTIONS = [
  { id: "anthropic.claude-3-5-sonnet-20241022-v2:0", label: "Claude 3.5 Sonnet" },
  { id: "anthropic.claude-3-5-haiku-20241022-v1:0", label: "Claude 3.5 Haiku" },
  { id: "anthropic.claude-3-opus-20240229-v1:0", label: "Claude 3 Opus" },
  { id: "amazon.nova-pro-v1:0", label: "Amazon Nova Pro" },
  { id: "amazon.nova-lite-v1:0", label: "Amazon Nova Lite" },
  { id: "meta.llama3-70b-instruct-v1:0", label: "Llama 3 70B" },
] as const;

export function loadModelRouting(): ModelRouting {
  if (typeof window === "undefined") return {};
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) {
      return {
        default: BEDROCK_MODEL_OPTIONS[0].id,
        research: BEDROCK_MODEL_OPTIONS[1].id,
        affiliate: BEDROCK_MODEL_OPTIONS[0].id,
        copy: BEDROCK_MODEL_OPTIONS[0].id,
      };
    }
    return JSON.parse(raw) as ModelRouting;
  } catch {
    return { default: BEDROCK_MODEL_OPTIONS[0].id };
  }
}

export function saveModelRouting(routing: ModelRouting) {
  if (typeof window === "undefined") return;
  localStorage.setItem(KEY, JSON.stringify(routing));
}
