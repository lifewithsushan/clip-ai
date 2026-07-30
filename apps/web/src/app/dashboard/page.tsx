"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";

type PipelineSummary = {
  video_id: string;
  url: string;
  status: string;
  progress: number;
  clip_count: number;
  created_at: string | null;
};

export default function DashboardPage() {
  const { user, token, loading } = useAuth();
  const [pipelines, setPipelines] = useState<PipelineSummary[]>([]);
  const [fetching, setFetching] = useState(true);

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/api/pipelines/`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => r.json())
      .then(setPipelines)
      .catch(() => {})
      .finally(() => setFetching(false));
  }, [token]);

  if (loading) return <main className="flex-1 flex items-center justify-center"><p>Loading...</p></main>;
  if (!user) {
    return (
      <main className="flex-1 flex flex-col items-center justify-center gap-4">
        <p className="text-zinc-400">Log in to see your history</p>
        <Link href="/login" className="px-6 py-3 rounded-lg bg-blue-600 hover:bg-blue-700 font-medium">Log In</Link>
      </main>
    );
  }

  return (
    <main className="flex-1 max-w-4xl mx-auto w-full px-4 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">My Clips</h1>
        <Link href="/" className="text-sm text-blue-400 hover:underline">New Clip</Link>
      </div>

      {fetching ? (
        <p className="text-zinc-500">Loading...</p>
      ) : pipelines.length === 0 ? (
        <p className="text-zinc-500">No clips yet. <Link href="/" className="text-blue-400 hover:underline">Create your first one</Link>.</p>
      ) : (
        <div className="space-y-3">
          {pipelines.map((p) => (
            <Link
              key={p.video_id}
              href={`/clip/${p.video_id}`}
              className="block p-4 rounded-lg bg-zinc-800/50 border border-zinc-700 hover:border-zinc-600 transition-colors"
            >
              <div className="flex items-center justify-between">
                <div className="truncate flex-1 mr-4">
                  <p className="text-sm text-zinc-300 truncate">{p.url}</p>
                  <p className="text-xs text-zinc-500 mt-1">
                    {p.created_at ? new Date(p.created_at).toLocaleString() : ""}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-sm">
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    p.status === "done" ? "bg-green-900/50 text-green-300" :
                    p.status === "error" ? "bg-red-900/50 text-red-300" :
                    "bg-yellow-900/50 text-yellow-300"
                  }`}>
                    {p.status}
                  </span>
                  <span className="text-zinc-500">{p.clip_count} clips</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </main>
  );
}
