"use client";

import { useState } from "react";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";

const PLANS = [
  {
    name: "Free",
    price: "$0",
    description: "For casual users",
    features: ["5 clips per day", "YouTube URLs only", "Basic export (landscape, vertical)", "Community support"],
  },
  {
    name: "Pro",
    price: "$9",
    period: "/month",
    description: "For creators and power users",
    features: [
      "100 clips per day",
      "Local video upload",
      "Square format, GIF export",
      "Analytics dashboard",
      "Email notifications",
      "Priority support",
    ],
    popular: true,
  },
];

export default function PricingPage() {
  const { user, token } = useAuth();
  const [loading, setLoading] = useState(false);

  const upgrade = async () => {
    if (!token) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/billing/create-checkout-session`, {
        method: "POST", headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json();
      if (data.url) window.location.href = data.url;
    } catch (e) {
      alert("Failed to start checkout. Stripe may not be configured.");
    }
    setLoading(false);
  };

  return (
    <main className="flex-1 flex flex-col items-center px-4 py-16">
      <nav className="w-full max-w-4xl flex items-center justify-between mb-16">
        <Link href="/" className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-xs font-bold">C</div>
          <span className="font-bold">Clip AI</span>
        </Link>
        <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">Back</Link>
      </nav>

      <div className="text-center space-y-4 mb-12">
        <h1 className="text-4xl font-bold">Simple Pricing</h1>
        <p className="text-zinc-400">Start free, upgrade when you need more.</p>
      </div>

      <div className="grid md:grid-cols-2 gap-6 w-full max-w-2xl">
        {PLANS.map((plan) => (
          <div key={plan.name} className={`relative p-6 rounded-xl border ${plan.popular ? "border-blue-500/50 bg-zinc-900/60" : "border-zinc-800 bg-zinc-900/30"} backdrop-blur-sm`}>
            {plan.popular && (
              <span className="absolute -top-2.5 left-1/2 -translate-x-1/2 px-3 py-0.5 rounded-full bg-gradient-to-r from-blue-600 to-violet-600 text-xs font-semibold">Most Popular</span>
            )}
            <div className="space-y-4">
              <div>
                <h2 className="text-xl font-bold">{plan.name}</h2>
                <div className="mt-2 flex items-baseline gap-1">
                  <span className="text-3xl font-bold">{plan.price}</span>
                  {plan.period && <span className="text-zinc-500 text-sm">{plan.period}</span>}
                </div>
                <p className="text-sm text-zinc-500 mt-1">{plan.description}</p>
              </div>
              <ul className="space-y-2">
                {plan.features.map((feat) => (
                  <li key={feat} className="flex items-center gap-2 text-sm text-zinc-300">
                    <svg className="w-4 h-4 text-green-400 flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12"/></svg>
                    {feat}
                  </li>
                ))}
              </ul>
              {plan.name === "Pro" ? (
                user?.is_pro ? (
                  <button disabled className="w-full py-3 rounded-lg bg-gradient-to-r from-green-600 to-green-700 text-white font-semibold opacity-70 cursor-not-allowed">Current Plan</button>
                ) : (
                  <button onClick={upgrade} disabled={loading}
                    className="w-full py-3 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-white font-semibold transition-all hover:scale-[1.02] disabled:opacity-50">
                    {loading ? "Redirecting..." : "Upgrade to Pro"}
                  </button>
                )
              ) : (
                <p className="text-center text-sm text-zinc-500 py-3">Start using free &rarr;</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}
