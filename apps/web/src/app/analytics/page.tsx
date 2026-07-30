"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";

type AnalyticsData = {
  total_clips: number;
  total_pipelines: number;
  total_users: number;
  pro_users: number;
  recent_pipelines: { video_id: string; status: string; source_type: string; created_at: string }[];
};

type EventCount = { event: string; count: number };

export default function AnalyticsPage() {
  const { user, token } = useAuth();
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [events, setEvents] = useState<EventCount[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) return;
    Promise.all([
      fetch(`${API_BASE}/api/analytics/`, { headers: { Authorization: `Bearer ${token}` } }).then(r => r.ok ? r.json() : null),
      fetch(`${API_BASE}/api/analytics/events`, { headers: { Authorization: `Bearer ${token}` } }).then(r => r.ok ? r.json() : null),
    ]).then(([d, e]) => {
      setData(d);
      setEvents(e || []);
    }).catch(() => {}).finally(() => setLoading(false));
  }, [token]);

  if (!user || !user.is_pro) {
    return (
      <main className="flex-1 flex flex-col items-center justify-center gap-4">
        <p className="text-zinc-400">Pro subscription required</p>
        <Link href="/pricing" className="px-6 py-3 rounded-lg bg-blue-600 hover:bg-blue-700 font-medium">Upgrade to Pro</Link>
      </main>
    );
  }

  return (
    <main className="flex-1 max-w-4xl mx-auto w-full px-4 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-zinc-400 hover:text-zinc-200"><svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5m7-7-7 7 7 7"/></svg></Link>
          <h1 className="text-2xl font-bold">Analytics</h1>
        </div>
      </div>

      {loading ? (
        <p className="text-zinc-500">Loading...</p>
      ) : data ? (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label="Total Clips" value={data.total_clips} />
            <StatCard label="Total Videos" value={data.total_pipelines} />
            <StatCard label="Total Users" value={data.total_users} />
            <StatCard label="Pro Users" value={data.pro_users} />
          </div>

          {events.length > 0 && (
            <section className="space-y-2">
              <h2 className="text-lg font-semibold text-zinc-300">Events</h2>
              <div className="space-y-1">
                {events.map((ev) => (
                  <div key={ev.event} className="flex items-center justify-between px-4 py-2 rounded bg-zinc-800/30">
                    <span className="text-sm text-zinc-300">{ev.event}</span>
                    <span className="text-sm text-zinc-500 tabular-nums">{ev.count}</span>
                  </div>
                ))}
              </div>
            </section>
          )}

          {data.recent_pipelines.length > 0 && (
            <section className="space-y-2">
              <h2 className="text-lg font-semibold text-zinc-300">Recent Activity</h2>
              <div className="space-y-1">
                {data.recent_pipelines.map((p) => (
                  <Link key={p.video_id} href={`/clip/${p.video_id}`}
                    className="flex items-center justify-between px-4 py-2 rounded bg-zinc-800/30 hover:bg-zinc-800/50 transition-colors">
                    <span className="text-sm text-zinc-300 truncate flex-1 mr-4">{p.video_id}</span>
                    <div className="flex items-center gap-3 text-xs">
                      <span className="text-zinc-600">{p.source_type}</span>
                      <span className={`px-1.5 py-0.5 rounded ${p.status === "done" ? "bg-green-900/50 text-green-300" : p.status === "error" ? "bg-red-900/50 text-red-300" : "bg-yellow-900/50 text-yellow-300"}`}>{p.status}</span>
                    </div>
                  </Link>
                ))}
              </div>
            </section>
          )}
        </>
      ) : (
        <p className="text-zinc-500">Failed to load analytics.</p>
      )}
    </main>
  );
}

function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="p-4 rounded-xl bg-zinc-900/40 border border-zinc-800/50 space-y-1">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="text-2xl font-bold tabular-nums">{value}</p>
    </div>
  );
}
