import { useCallback, useEffect, useRef, useState } from "react";

import { API_URL } from "../config";
import { cancelSpeech, createStreamingSpeaker, enqueueSpeak } from "../lib/speakReply";
import { isElectron } from "../lib/runtime";
import { readTextStream, StreamTimeoutError } from "../lib/streamWithTimeout";

export type ChatMessage = {
  id?: number;
  role: "user" | "assistant" | "system";
  content: string;
};

type ConversationMeta = { id: string; title: string };

export type SendMessageOptions = {
  speak?: boolean;
  /** @deprecated Use voiceMode — keeps stream off UI only */
  silent?: boolean;
  /** Voice-first UI: show messages, stream typewriter, speak sentences while streaming */
  voiceMode?: boolean;
  /** Voice orb: stream assistant text to the current turn display only */
  onAssistantDelta?: (text: string) => void;
};

export function useConversationChat() {
  const [conversations, setConversations] = useState<ConversationMeta[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [typing, setTyping] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const streamingRef = useRef(false);
  const activeIdRef = useRef<string | null>(null);

  const publishActiveConversation = useCallback((id: string | null) => {
    if (!isElectron() || typeof window.api?.conversations?.setActive !== "function") return;
    void window.api.conversations.setActive(id);
  }, []);

  const refreshList = useCallback(async () => {
    const res = await fetch(`${API_URL}/conversations?limit=40`);
    if (!res.ok) return;
    const rows = (await res.json()) as ConversationMeta[];
    setConversations(rows);
    return rows;
  }, []);

  const loadMessages = useCallback(async (conversationId: string) => {
    const res = await fetch(`${API_URL}/conversations/${encodeURIComponent(conversationId)}/messages`);
    if (!res.ok) return;
    const rows = (await res.json()) as ChatMessage[];
    setMessages(rows.filter((m) => m.role === "user" || m.role === "assistant"));
  }, []);

  const ensureConversation = useCallback(async () => {
    if (activeId) {
      publishActiveConversation(activeId);
      return activeId;
    }
    if (isElectron() && typeof window.api?.conversations?.getActive === "function") {
      const shared = await window.api.conversations.getActive();
      if (shared) {
        setActiveId(shared);
        publishActiveConversation(shared);
        return shared;
      }
    }
    const res = await fetch(`${API_URL}/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "New chat" }),
    });
    if (!res.ok) throw new Error(await res.text());
    const row = (await res.json()) as ConversationMeta;
    setActiveId(row.id);
    publishActiveConversation(row.id);
    await refreshList();
    return row.id;
  }, [activeId, publishActiveConversation, refreshList]);

  const newChat = useCallback(async () => {
    abortRef.current?.abort();
    const res = await fetch(`${API_URL}/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "New chat" }),
    });
    if (!res.ok) throw new Error(await res.text());
    const row = (await res.json()) as ConversationMeta;
    setActiveId(row.id);
    publishActiveConversation(row.id);
    setMessages([]);
    await refreshList();
  }, [publishActiveConversation, refreshList]);

  const cancelStream = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    cancelSpeech();
    streamingRef.current = false;
    setStreaming(false);
    setTyping(false);
  }, []);

  const sendMessage = useCallback(
    async (content: string, opts?: SendMessageOptions) => {
      const trimmed = content.trim();
      if (!trimmed) return "";
      const voiceMode = opts?.voiceMode === true;

      if (streamingRef.current) {
        if (!voiceMode) return "";
        cancelStream();
        await new Promise((r) => window.setTimeout(r, 200));
        if (streamingRef.current) {
          throw new Error("Still answering — try again in a moment");
        }
      }

      const cid = await ensureConversation();
      const showInUi = voiceMode || opts?.silent !== true;
      const shouldSpeak = opts?.speak !== false;
      if (shouldSpeak) cancelSpeech();

      if (showInUi) {
        setMessages((m) => [...m, { role: "user", content: trimmed }]);
      }
      streamingRef.current = true;
      setStreaming(true);
      setTyping(showInUi);

      if (showInUi) {
        setMessages((m) => [...m, { role: "assistant", content: "" }]);
      }

      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const useSentenceTts = shouldSpeak && !voiceMode;
      const speaker = useSentenceTts ? createStreamingSpeaker() : null;

      try {
        const res = await fetch(`${API_URL}/conversations/${encodeURIComponent(cid)}/send`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ content: trimmed, stream: true }),
          signal: ctrl.signal,
        });
        if (!res.ok) throw new Error(await res.text());
        if (!res.body) throw new Error("No response body");

        setTyping(false);

        const acc = await readTextStream(
          res.body,
          (snapshot) => {
            speaker?.feed(snapshot);
            opts?.onAssistantDelta?.(snapshot);
            if (showInUi) {
              setMessages((m) => {
                const next = [...m];
                const last = next[next.length - 1];
                if (last?.role === "assistant") next[next.length - 1] = { ...last, content: snapshot };
                return next;
              });
            }
          },
          {
            signal: ctrl.signal,
            idleMs: voiceMode ? 90_000 : 45_000,
            firstByteMs: voiceMode ? 120_000 : 45_000,
            totalMs: voiceMode ? 180_000 : 120_000,
          },
        );

        if (useSentenceTts) {
          speaker?.flush();
        } else if (shouldSpeak && acc.trim()) {
          await enqueueSpeak(acc.trim());
        }

        await refreshList();
        return acc;
      } catch (err) {
        if ((err as Error).name === "AbortError") return "";
        const msg =
          err instanceof StreamTimeoutError
            ? err.message
            : err instanceof Error
              ? err.message
              : "Send failed";
        if (showInUi) {
          setMessages((m) => {
            const next = [...m];
            const last = next[next.length - 1];
            if (last?.role === "assistant") next[next.length - 1] = { role: "assistant", content: `Error: ${msg}` };
            else next.push({ role: "assistant", content: `Error: ${msg}` });
            return next;
          });
        }
        window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: msg } }));
        if (shouldSpeak) await enqueueSpeak(msg.slice(0, 200));
        throw err;
      } finally {
        streamingRef.current = false;
        setStreaming(false);
        setTyping(false);
        abortRef.current = null;
      }
    },
    [ensureConversation, refreshList],
  );

  useEffect(() => {
    activeIdRef.current = activeId;
  }, [activeId]);

  useEffect(() => {
    void (async () => {
      if (isElectron() && typeof window.api?.conversations?.getActive === "function") {
        const shared = await window.api.conversations.getActive();
        if (shared) {
          setActiveId(shared);
          await loadMessages(shared);
          return;
        }
      }
      const rows = await refreshList();
      if (rows?.length && !activeIdRef.current) {
        const id = rows[0].id;
        setActiveId(id);
        publishActiveConversation(id);
        await loadMessages(id);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- bootstrap once
  }, []);

  useEffect(() => {
    if (typeof window.api?.conversations?.onActiveChange !== "function") return;
    return window.api.conversations.onActiveChange((id) => {
      if (id === activeIdRef.current) return;
      setActiveId(id);
      if (id) void loadMessages(id);
      else setMessages([]);
    });
  }, [loadMessages]);

  useEffect(() => {
    if (activeId) void loadMessages(activeId);
  }, [activeId, loadMessages]);

  return {
    conversations,
    activeId,
    setActiveId,
    messages,
    streaming,
    typing,
    newChat,
    sendMessage,
    cancelStream,
    refreshList,
  };
}
