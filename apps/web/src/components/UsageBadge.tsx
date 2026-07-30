"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";

export default function UsageBadge() {
  const { token, user } = useAuth();
  const [usage, setUsage] = useState<{ used: number; quota: number; is_pro: boolean } | null>(null);

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/api/auth/usage`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json())
      .then(setUsage)
      .catch(() => {});
  }, [token]);

  if (!usage) return null;

  const pct = Math.round((usage.used / usage.quota) * 100);
  const color = pct >= 80 ? "text-red-400" : pct >= 50 ? "text-yellow-400" : "text-zinc-500";

  return (
    <div className="flex items-center gap-2">
      {user?.is_pro ? (
        <span className="px-1.5 py-0.5 rounded bg-gradient-to-r from-yellow-500/20 to-amber-500/20 text-yellow-400 text-[10px] font-bold border border-yellow-500/30">PRO</span>
      ) : (
        <Link href="/pricing" className="px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 text-[10px] font-medium hover:bg-blue-500/20 border border-blue-500/20">Upgrade</Link>
      )}
      <span className={`text-xs ${color} tabular-nums`} title={`${usage.used} / ${usage.quota} daily`}>
        {usage.used}/{usage.quota}
      </span>
    </div>
  );
}
