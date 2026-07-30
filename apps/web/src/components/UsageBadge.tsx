"use client";

import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "@/lib/auth";

export default function UsageBadge() {
  const { token } = useAuth();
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
    <span className={`text-xs ${color} tabular-nums`} title={`${usage.used} / ${usage.quota} daily`}>
      {usage.used}/{usage.quota}
    </span>
  );
}
