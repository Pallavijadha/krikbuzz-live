
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  authenticatedFetch,
  getToken,
  getUser,
  logout,
  AuthUser,
} from "@/lib/auth";

type Delivery = {
  seq: number;
  innings_number: number;
  over_number: number;
  ball_number: number;
  striker: string;
  bowler: string;
  batter_runs: number;
  extra_runs: number;
  total_runs: number;
  is_wicket: boolean;
  wicket_type?: string | null;
  innings_score: number;
  innings_wickets: number;
  innings_legal_balls: number;
};

export default function AdminDashboard() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [authorized, setAuthorized] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [delivery, setDelivery] = useState<Delivery | null>(null);

  useEffect(() => {
    const token = getToken();
    const currentUser = getUser();

    if (!token || !currentUser || currentUser.role !== "admin") {
      logout();
      router.replace("/admin/login");
      return;
    }

    setUser(currentUser);
    setAuthorized(true);
  }, [router]);

  async function simulateDelivery() {
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const response = await authenticatedFetch(
        "/api/admin/matches/demo/simulate",
        { method: "POST" }
      );

      const data = await response.json().catch(() => ({}));

      if (response.status === 401 || response.status === 403) {
        logout();
        router.replace("/admin/login");
        return;
      }

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to simulate the next delivery."
        );
      }

      if (data.type === "ball") {
        setDelivery(data as Delivery);
        setMessage("Delivery simulated successfully.");
      } else {
        setMessage(data.message || "Simulation request completed.");
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Something went wrong."
      );
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    logout();
    router.replace("/admin/login");
  }

  if (!authorized) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#07111f] text-white">
        Verifying administrator access...
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#07111f] px-4 py-8 text-white">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-slate-700 pb-5">
          <div>
            <p className="text-sm font-bold uppercase tracking-[0.2em] text-amber-400">
              KRIKBUZZ LIVE
            </p>
            <h1 className="mt-2 text-3xl font-bold">Admin Dashboard</h1>
            <p className="mt-1 text-sm text-slate-400">
              Manage the live demo match.
            </p>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <p className="text-sm font-semibold">
                {user?.name}
              </p>
              <p className="text-xs text-amber-400">Administrator</p>
            </div>

            <button
              onClick={handleLogout}
              className="rounded-lg border border-slate-600 px-4 py-2 text-sm hover:border-red-400 hover:text-red-300"
            >
              Logout
            </button>
          </div>
        </header>

        <section className="grid gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-700 bg-[#101d2e] p-6">
            <p className="text-sm text-slate-400">Match ID</p>
            <h2 className="mt-2 text-3xl font-bold">demo</h2>
            <div className="mt-4 flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-green-400" />
              <span className="text-sm text-green-400">
                Automatic live simulator enabled
              </span>
            </div>
            <p className="mt-4 text-sm leading-6 text-slate-400">
              The simulator continuously generates deliveries. You can also
              trigger an additional delivery manually using the admin control.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-700 bg-[#101d2e] p-6">
            <h2 className="text-xl font-bold">Match controls</h2>
            <p className="mt-2 text-sm text-slate-400">
              Trigger the next delivery for the demo match.
            </p>

            <button
              onClick={simulateDelivery}
              disabled={loading}
              className="mt-6 w-full rounded-lg bg-amber-400 px-5 py-3 font-bold text-slate-950 transition hover:bg-amber-300 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Simulating..." : "Simulate Next Delivery"}
            </button>

            <p className="mt-3 text-xs text-slate-500">
              This action requires an authenticated admin account.
            </p>
          </div>
        </section>

        {message && (
          <div
            role="status"
            className="mt-6 rounded-lg border border-green-800 bg-green-950/40 p-4 text-sm text-green-300"
          >
            {message}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-6 rounded-lg border border-red-800 bg-red-950/40 p-4 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        {delivery && (
          <section className="mt-6 rounded-2xl border border-slate-700 bg-[#101d2e] p-6">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-xl font-bold">Latest simulated delivery</h2>
              <span className="rounded-full bg-green-950 px-3 py-1 text-xs text-green-300">
                Sequence #{delivery.seq}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-slate-400">Innings</p>
                <p className="mt-1 font-semibold">{delivery.innings_number}</p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Over / Ball</p>
                <p className="mt-1 font-semibold">
                  {delivery.over_number}.{delivery.ball_number}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Score</p>
                <p className="mt-1 font-semibold">
                  {delivery.innings_score}/{delivery.innings_wickets}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Batter</p>
                <p className="mt-1 font-semibold">{delivery.striker}</p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Bowler</p>
                <p className="mt-1 font-semibold">{delivery.bowler}</p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Runs this delivery</p>
                <p className="mt-1 font-semibold">{delivery.total_runs}</p>
              </div>
            </div>

            {delivery.is_wicket && (
              <p className="mt-5 rounded-lg bg-red-950/50 p-3 text-sm font-semibold text-red-300">
                WICKET — {delivery.wicket_type || "Dismissal"}
              </p>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
