
"use client";

import { FormEvent, useState } from "react";
import { authenticatedFetch } from "@/lib/auth";

type AskMatchPanelProps = {
  matchId: string;
};

type AskResponse = {
  answer: string;
};

export default function AskMatchPanel({
  matchId,
}: AskMatchPanelProps) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || loading) {
      return;
    }

    setLoading(true);
    setError("");
    setAnswer("");

    try {
      const response = await authenticatedFetch(
        `/api/matches/${matchId}/ask`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            question: trimmedQuestion,
          }),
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
            : "Unable to get an answer. Please try again.";

        throw new Error(detail);
      }

      if (
        typeof data !== "object" ||
        data === null ||
        !("answer" in data) ||
        typeof data.answer !== "string"
      ) {
        throw new Error("The AI service returned an invalid response.");
      }

      setAnswer(data.answer);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to the AI service.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      id="ask-match"
      aria-labelledby="ask-match-heading"
      className="rounded-xl border border-purple-700/50 bg-[#101e30] p-5 text-white"
    >
      <div className="mb-4">
        <p className="text-xs font-semibold tracking-widest text-purple-400">
          AI MATCH ASSISTANT
        </p>

        <h2
          id="ask-match-heading"
          className="mt-1 text-xl font-bold"
        >
          Ask Match
        </h2>

        <p className="mt-2 text-sm text-slate-400">
          Ask questions about the current match and get AI-powered answers
          based on available match data.
        </p>
      </div>

      <form onSubmit={askQuestion} className="flex flex-col gap-3">
        <label htmlFor="ask-match-question" className="sr-only">
          Enter your match question
        </label>

        <textarea
          id="ask-match-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          rows={3}
          disabled={loading}
          placeholder="Example: Who is the current batting team?"
          className="w-full resize-y rounded-lg border border-slate-600 bg-[#091524] px-3 py-3 text-sm text-white outline-none placeholder:text-slate-500 focus:border-purple-400 disabled:opacity-60"
        />

        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500">
            {question.length}/500
          </span>

          <button
            type="submit"
            disabled={!question.trim() || loading}
            className="rounded-lg bg-purple-600 px-5 py-3 text-sm font-semibold text-white hover:bg-purple-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Thinking..." : "Ask AI"}
          </button>
        </div>
      </form>

      {loading && (
        <div
          role="status"
          className="mt-4 rounded-lg bg-[#091524] p-3 text-sm text-purple-300"
        >
          Analyzing the current match data...
        </div>
      )}

      {answer && (
        <div className="mt-4 rounded-lg border border-purple-700/40 bg-[#091524] p-4">
          <p className="mb-2 text-xs font-semibold tracking-wider text-purple-400">
            AI ANSWER
          </p>

          <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-100">
            {answer}
          </p>
        </div>
      )}

      {error && (
        <p role="alert" className="mt-4 text-sm text-red-300">
          {error}
        </p>
      )}
    </section>
  );
}
