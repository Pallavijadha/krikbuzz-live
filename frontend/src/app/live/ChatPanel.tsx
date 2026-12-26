"use client";

import { FormEvent, useEffect, useState } from "react";
import { authenticatedFetch } from "@/lib/auth";

export type ChatMessage = {
  id: number;
  user_id: number;
  match_id: string;
  text: string;
  created_at: string;
  user_name?: string;
};

type ChatPanelProps = {
  matchId: string;
  liveMessages: ChatMessage[];
};

function isChatMessage(value: unknown): value is ChatMessage {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  return (
    "id" in value &&
    typeof value.id === "number" &&
    "user_id" in value &&
    typeof value.user_id === "number" &&
    "match_id" in value &&
    typeof value.match_id === "string" &&
    "text" in value &&
    typeof value.text === "string" &&
    "created_at" in value &&
    typeof value.created_at === "string"
  );
}

function mergeMessages(
  current: ChatMessage[],
  incoming: ChatMessage[],
): ChatMessage[] {
  const messages = new Map<number, ChatMessage>();

  for (const message of [...current, ...incoming]) {
    messages.set(message.id, {
      ...messages.get(message.id),
      ...message,
    });
  }

  return Array.from(messages.values())
    .sort((a, b) => a.id - b.id)
    .slice(-100);
}

export default function ChatPanel({
  matchId,
  liveMessages,
}: ChatPanelProps) {
  const [history, setHistory] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [messageError, setMessageError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const messages = mergeMessages(history, liveMessages);

  useEffect(() => {
    let cancelled = false;

    async function loadHistory() {
      try {
        const response = await authenticatedFetch(
          `/api/matches/${matchId}/chat`,
        );

        if (!response.ok) {
          throw new Error("Unable to load chat history.");
        }

        const data: unknown = await response.json();

        if (!Array.isArray(data) || !data.every(isChatMessage)) {
          throw new Error("The chat service returned invalid history.");
        }

        if (!cancelled) {
          setHistory((current) => mergeMessages(current, data));
          setHistoryError("");
        }
      } catch (error) {
        if (!cancelled) {
          setHistoryError(
            error instanceof Error
              ? error.message
              : "Chat history is temporarily unavailable.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadHistory();

    return () => {
      cancelled = true;
    };
  }, [matchId]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();

    if (!text || submitting) {
      return;
    }

    setSubmitting(true);
    setMessageError("");

    try {
      const response = await authenticatedFetch(
        `/api/matches/${matchId}/chat`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ text }),
        },
      );

      const data: unknown = await response.json().catch(() => null);

      if (!response.ok) {
        const detail =
          typeof data === "object" &&
          data !== null &&
          "detail" in data &&
          typeof data.detail === "string"
            ? data.detail
            : "Unable to send your message.";

        setMessageError(detail);
        return;
      }

      if (!isChatMessage(data)) {
        throw new Error("The chat service returned an invalid message.");
      }

      setHistory((current) => mergeMessages(current, [data]));
      setDraft("");
    } catch (error) {
      setMessageError(
        error instanceof Error
          ? error.message
          : "Unable to connect to the chat service.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section
      id="chat"
      aria-labelledby="chat-heading"
      className="rounded-xl border border-slate-700 bg-[#101e30] p-5 text-white"
    >
      <div className="mb-4">
        <p className="text-xs font-semibold tracking-widest text-blue-400">
          FAN CHAT
        </p>
        <h2 id="chat-heading" className="mt-1 text-xl font-bold">
          Match discussion
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          Be respectful. You can send up to 5 messages every 10 seconds.
        </p>
      </div>

      <div
        role="log"
        aria-live="polite"
        aria-label="Match chat messages"
        className="mb-4 flex max-h-80 min-h-36 flex-col gap-3 overflow-y-auto rounded-lg bg-[#091524] p-3"
      >
        {loading && messages.length === 0 && (
          <p className="text-sm text-slate-400">Loading chat...</p>
        )}

        {!loading && !historyError && messages.length === 0 && (
          <p className="m-auto text-center text-sm text-slate-400">
            No messages yet. Start the discussion.
          </p>
        )}

        {messages.map((message) => (
          <article
            key={message.id}
            className="rounded-lg bg-[#17283d] px-3 py-2"
          >
            <div className="flex items-baseline justify-between gap-3">
              <strong className="truncate text-xs text-blue-300">
                {message.user_name || `Fan #${message.user_id}`}
              </strong>
              <time
                className="shrink-0 text-[10px] text-slate-500"
                dateTime={message.created_at}
              >
                {new Date(message.created_at).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </time>
            </div>
            <p className="mt-1 break-words text-sm text-slate-100">
              {message.text}
            </p>
          </article>
        ))}
      </div>

      {historyError && (
        <p role="alert" className="mb-3 text-sm text-amber-300">
          {historyError}
        </p>
      )}

      <form onSubmit={sendMessage} className="flex gap-2">
        <label htmlFor="chat-message" className="sr-only">
          Chat message
        </label>
        <input
          id="chat-message"
          type="text"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          maxLength={500}
          autoComplete="off"
          placeholder="Share your thoughts..."
          className="min-w-0 flex-1 rounded-lg border border-slate-600 bg-[#091524] px-3 py-3 text-sm text-white outline-none placeholder:text-slate-500 focus:border-blue-400"
        />
        <button
          type="submit"
          disabled={!draft.trim() || submitting}
          className="rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? "Sending..." : "Send"}
        </button>
      </form>

      {messageError && (
        <p role="alert" className="mt-3 text-sm text-red-300">
          {messageError}
        </p>
      )}

      <p className="mt-2 text-right text-xs text-slate-500">
        {draft.length}/500
      </p>
    </section>
  );
}
