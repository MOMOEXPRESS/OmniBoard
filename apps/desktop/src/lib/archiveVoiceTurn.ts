import { API_URL } from "../config";

/** Persist a completed voice turn summary to Chroma (chat lines are already stored in SQLite). */
export async function archiveVoiceTurn(
  userText: string,
  assistantText: string,
  conversationId?: string | null,
): Promise<void> {
  const user = userText.trim();
  const assistant = assistantText.trim();
  if (!user && !assistant) return;
  if (assistant.startsWith("Error:")) return;

  const summary =
    `Voice turn completed. User: ${user.slice(0, 280)}` +
    (assistant ? ` | Assistant: ${assistant.slice(0, 480)}` : "");

  try {
    await fetch(`${API_URL}/memory/add`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: summary,
        kind: "voice_turn_done",
        metadata: {
          conversation_id: conversationId ?? undefined,
          status: "completed",
        },
      }),
    });
  } catch {
    /* memory must not block the next listen */
  }
}
