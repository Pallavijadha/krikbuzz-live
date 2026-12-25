
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { getToken, getUser } from "@/lib/auth";

export default function Home() {
  const router = useRouter();
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    const token = getToken();
    const user = getUser();

    if (token && user?.role === "admin") {
      router.replace("/admin");
      return;
    }

    if (token && user?.role === "fan") {
      router.replace("/live");
      return;
    }

    setChecking(false);
  }, [router]);

  if (checking) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#07111f] text-white">
        Loading Krikbuzz Live...
      </main>
    );
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#07111f] px-5 py-12 text-white">
      <section className="w-full max-w-xl text-center">
        <div className="mb-8 flex items-center justify-center gap-3">
          <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-green-500 text-3xl font-black text-slate-950">
            K
          </div>
          <div className="text-left">
            <h1 className="text-3xl font-black tracking-tight">
              KRIK<span className="text-green-400">BUZZ</span>
            </h1>
            <p className="text-xs font-bold tracking-[0.35em] text-green-400">
              LIVE CRICKET CENTRE
            </p>
          </div>
        </div>

        <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-green-800 bg-green-950/50 px-4 py-2 text-sm text-green-300">
          <span className="h-2 w-2 animate-pulse rounded-full bg-green-400" />
          Live cricket. Real-time action.
        </div>

        <h2 className="text-4xl font-extrabold leading-tight sm:text-5xl">
          Every Ball.
          <br />
          Every Moment.
          <br />
          <span className="text-green-400">One Live Centre.</span>
        </h2>

        <p className="mx-auto mt-5 max-w-md text-base leading-7 text-slate-400">
          Follow live scores, ball-by-ball commentary, AI-powered
          match insights and predictions — all in one place.
        </p>

        <div className="mx-auto mt-9 grid max-w-md gap-4">
          <Link
            href="/signup"
            className="rounded-xl bg-green-500 px-6 py-4 text-base font-bold text-slate-950 transition hover:bg-green-400"
          >
            Create Fan Account
          </Link>

          <Link
            href="/login"
            className="rounded-xl border border-slate-600 bg-[#101d2e] px-6 py-4 text-base font-bold text-white transition hover:border-green-400"
          >
            Login
          </Link>
        </div>

        <div className="mt-9 border-t border-slate-800 pt-6">
          <Link
            href="/admin/login"
            className="text-sm text-slate-400 transition hover:text-amber-400"
          >
            Administrator? Admin Login
          </Link>
        </div>

        <p className="mt-8 text-xs text-slate-600">
          KRIKBUZZ LIVE · REAL-TIME CRICKET EXPERIENCE
        </p>
      </section>
    </main>
  );
}
