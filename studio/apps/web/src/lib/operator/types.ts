export type OperatorRole = "user" | "assistant" | "system" | "tool";

export type OperatorMessage = {
  id: string;
  role: OperatorRole;
  content: string;
  ts: number;
  actions?: OperatorAction[];
};

export type OperatorAction = {
  id?: string;
  label?: string;
  type: "route" | "run" | "copy" | "open" | "navigate";
  studio?: string;
  payload?: Record<string, unknown>;
};

export type OperatorRequest = {
  message: string;
  history?: OperatorMessage[];
  context?: {
    studio?: string;
    url?: string;
    imageHint?: string;
  };
};

export type OperatorResponse = {
  reply: string;
  actions?: OperatorAction[];
  routeTo?: string;
};
