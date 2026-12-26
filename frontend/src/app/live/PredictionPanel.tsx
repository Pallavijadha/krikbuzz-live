
"use client";

import { useEffect, useState } from "react";
import { authenticatedFetch } from "@/lib/auth";

type PredictionPanelProps = {
  matchId: string;
  inningsNumber: number;
  legalBalls: number;
  inningsStatus: string;
  targetOver: number | null;
  refreshMatch: () => Promise<void>;
};

type LeaderboardEntry = {
  rank: number;
  user_id: number;
  name: string;
  points: number;
  correct_predictions: number;
  total_predictions: number;
};

const BUCKETS = ["0-5", "6-10", "11+"] as const;

export default function PredictionPanel({
  matchId,
  inningsNumber,
  legalBalls,
  inningsStatus,
  targetOver,
  refreshMatch,
}: PredictionPanelProps) {
  const [selectedBucket, setSelectedBucket] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState("");
  const [success, setSuccess] = useState(false);
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [leaderboardError, setLeaderboardError] = useState("");

  const predictionAllowed =
    inningsStatus === "in_progress" &&
    legalBalls < 120 &&
    targetOver !== null &&
    targetOver <= 20;

  const completedOvers = Math.floor(legalBalls / 6);

  async function loadLeaderboard() {
    try {
      const response = await authenticatedFetch(
        `/api/matches/${matchId}/leaderboard`
      );

      if (!response.ok) {
        throw new Error("Unable to load leaderboard.");
      }

      const data = await response.json();
      setLeaderboard(data);
      setLeaderboardError("");
    } catch {
      setLeaderboardError("Leaderboard is temporarily unavailable.");
    }
  }

  useEffect(() => {
    void loadLeaderboard();
  }, [matchId, completedOvers]);

  async function submitPrediction() {
    if (
      !selectedBucket ||
      submitting ||
      !predictionAllowed ||
      targetOver === null
    ) {
      return;
    }

    const submittedOver = targetOver;

    setSubmitting(true);
    setMessage("");
    setSuccess(false);

    try {
      const response = await authenticatedFetch(
        `/api/matches/${matchId}/predictions`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            innings: inningsNumber,
            over: submittedOver,
            bucket: selectedBucket,
          }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const errorMessage =
          typeof data.detail === "string"
            ? data.detail
            : "Prediction submission failed.";

        if (
          errorMessage.toLowerCase().includes("already predicted")
        ) {
          setSuccess(true);
          setMessage("You have already submitted a prediction for this over.");
        } else if (
          errorMessage.toLowerCase().includes("upcoming over")
        ) {
          setSelectedBucket("");
          setMessage(errorMessage);
          void refreshMatch();
        } else {
          setMessage(errorMessage);
        }

        return;
      }

      setSuccess(true);
      setMessage(`Prediction submitted for over ${submittedOver}!`);
      setSelectedBucket("");
    } catch {
      setMessage("Unable to connect to the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-[#101e30] p-5 text-white">
      <div className="mb-5">
        <p className="text-xs font-semibold tracking-widest text-blue-400">
          FAN PREDICTIONS
        </p>

        <h2 className="mt-1 text-xl font-bold">
          Predict the Over
        </h2>

        <p className="mt-2 text-sm text-slate-400">
          Predict the total runs scored in the upcoming over.
        </p>
      </div>

      <div className="mb-4 rounded-lg bg-[#17283d] p-4">
        <p className="text-sm text-slate-400">
          Prediction target
        </p>

        <p className="mt-1 text-2xl font-bold">
          Over {targetOver !== null ? targetOver : "Unavailable"}
        </p>

        <p className="mt-1 text-xs text-slate-400">
          Innings {inningsNumber}
        </p>
      </div>

      <p className="mb-3 text-sm font-medium">
        Select your predicted runs:
      </p>

      <div className="grid grid-cols-3 gap-2">
        {BUCKETS.map((bucket) => (
          <button
            key={bucket}
            type="button"
            disabled={!predictionAllowed || success || submitting}
            onClick={() => setSelectedBucket(bucket)}
            className={`rounded-lg border px-2 py-4 text-sm font-bold transition ${
              selectedBucket === bucket
                ? "border-blue-400 bg-blue-600 text-white"
                : "border-slate-600 bg-[#17283d] text-slate-200 hover:border-blue-400"
            } disabled:cursor-not-allowed disabled:opacity-50`}
          >
            {bucket}
          </button>
        ))}
      </div>

      <button
        type="button"
        onClick={submitPrediction}
        disabled={
          !predictionAllowed ||
          !selectedBucket ||
          submitting ||
          success
        }
        className="mt-4 w-full rounded-lg bg-blue-600 px-4 py-3 font-semibold text-white hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {submitting
          ? "Submitting..."
          : success
            ? "Prediction Submitted"
            : "Submit Prediction"}
      </button>

      {message && (
        <p
          className={`mt-3 text-sm ${
            success ? "text-green-400" : "text-red-400"
          }`}
        >
          {message}
        </p>
      )}

      {!predictionAllowed && (
        <p className="mt-3 text-sm text-amber-400">
          Predictions are currently unavailable for this innings.
        </p>
      )}

      <div className="mt-5 border-t border-slate-700 pt-4">
        <p className="font-semibold">Scoring rules</p>

        <div className="mt-2 space-y-1 text-sm text-slate-400">
          <p>Exact bucket: 10 points</p>
          <p>Adjacent bucket: 3 points</p>
          <p>Incorrect bucket: 0 points</p>
        </div>
      </div>

      <div className="mt-6 border-t border-slate-700 pt-4">
        <h3 className="text-lg font-bold">Leaderboard</h3>

        {leaderboardError && (
          <p className="mt-3 text-sm text-amber-400">
            {leaderboardError}
          </p>
        )}

        {!leaderboardError && leaderboard.length === 0 && (
          <p className="mt-3 text-sm text-slate-400">
            No leaderboard entries yet.
          </p>
        )}

        <div className="mt-3 space-y-2">
          {leaderboard.slice(0, 10).map((entry) => (
            <div
              key={entry.user_id}
              className="flex items-center justify-between rounded-lg bg-[#17283d] p-3"
            >
              <div>
                <p className="text-sm font-semibold">
                  #{entry.rank} {entry.name}
                </p>

                <p className="text-xs text-slate-400">
                  {entry.correct_predictions} exact correct ·{" "}
                  {entry.total_predictions} predictions
                </p>
              </div>

              <strong className="text-blue-400">
                {entry.points} pts
              </strong>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
