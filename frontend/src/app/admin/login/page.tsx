
"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { login, logout } from "@/lib/auth";

export default function AdminLoginPage() {
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const result = await login(email.trim(), password);

      if (result.user.role !== "admin") {
        logout();
        setError("Access denied. This login is for administrators only.");
        return;
      }

      router.replace("/admin");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to login."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#07111f] px-4 py-10 text-white">
      <section className="w-full max-w-md rounded-2xl border border-slate-700 bg-[#101d2e] p-7 shadow-2xl">
        <div className="mb-7 text-center">
          <p className="mb-2 text-sm font-bold uppercase tracking-[0.25em] text-amber-400">
            KRIKBUZZ LIVE
          </p>
          <h1 className="text-3xl font-bold">Admin login</h1>
          <p className="mt-2 text-sm text-slate-400">
            Restricted access for match administrators.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="email" className="mb-1 block text-sm text-slate-300">
              Admin email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              autoComplete="username"
              placeholder="Admin email address"
              className="w-full rounded-lg border border-slate-600 bg-[#091524] px-4 py-3 outline-none focus:border-amber-400"
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-sm text-slate-300">
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              autoComplete="current-password"
              placeholder="Enter admin password"
              className="w-full rounded-lg border border-slate-600 bg-[#091524] px-4 py-3 outline-none focus:border-amber-400"
            />
          </div>

          {error && (
            <p role="alert" className="rounded-lg bg-red-950/60 p-3 text-sm text-red-300">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-amber-400 px-4 py-3 font-bold text-slate-950 transition hover:bg-amber-300 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Verifying..." : "Login as administrator"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm">
          <Link href="/login" className="text-slate-400 hover:text-amber-400">
            Back to fan login
          </Link>
        </p>
      </section>
    </main>
  );
}
