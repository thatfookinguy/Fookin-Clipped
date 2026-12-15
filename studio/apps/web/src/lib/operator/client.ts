import type { OperatorAction, OperatorMessage, OperatorResponse } from "./types";
import { localOperatorReply } from "./local-operator";

const API =
  (typeof window !== "undefined" &&
    (localStorage.getItem("mx_operator_url") || "/mx-api/operator")) ||
  "/mx-api/operator";

export type { OperatorAction, OperatorMessage, OperatorResponse };

export async function sendOperatorMessage(
  text: string,
  history: OperatorMessage[] = [],
): Promise<OperatorResponse> {
  try {
    const res = await fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history }),
    });
    if (res.ok) {
      return (await res.json()) as OperatorResponse;
    }
  } catch {
    // fall through to local
  }
  return localOperatorReply(text, history);
}
