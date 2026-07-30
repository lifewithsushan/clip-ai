"use client";

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { API_BASE } from "@/lib/auth";

type SharedClip = {
  start: number; end: number; reason: string; name: string;
  landscape: string; vertical: string; gif: string;
  url: string; title: string;
};

function clipUrl(path: string): string {
  const idx = path.indexOf("/output/");
  return idx === -1 ? path : `${API_BASE}${path.slice(idx)}`;
}

export default function SharePage() {
  const params = useParams();
  const [clip, setClip] = useState<SharedClip | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${API_BASE}/api/share/${params.shareCode}`)
      .then(r => r.ok ? r.json() : Promise.reject("Not found"))
      .then(setClip)
      .catch(() => setError("Clip not found"));
  }, [params.shareCode]);

  if (error) return (
    <main className="flex-1 flex flex-col items-center justify-center gap-4">
      <p className="text-zinc-400">{error}</p>
      <Link href="/" className="px-6 py-3 rounded-lg bg-blue-600 hover:bg-blue-700 font-medium">Go Home</Link>
    </main>
  );

  if (!clip) return (
    <main className="flex-1 flex items-center justify-center"><p className="text-zinc-500">Loading...</p></main>
  );

  return (
    <main className="flex-1 max-w-2xl mx-auto w-full px-4 py-12 space-y-6">
      <div className="text-center space-y-3">
        <h1 className="text-3xl font-bold">{clip.title || clip.name || "Shared Clip"}</h1>
        <p className="text-zinc-400">{clip.reason}</p>
        <p className="text-zinc-500 text-sm">Clip from {clip.url}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {clip.gif && (
          <div className="space-y-2">
            <span className="text-xs text-zinc-500">GIF</span>
            <img src={clipUrl(clip.gif)} alt="GIF" className="w-full rounded-lg border border-zinc-800" />
          </div>
        )}
        <div className="space-y-2">
          <span className="text-xs text-zinc-500">Landscape</span>
          <video src={clipUrl(clip.landscape)} controls preload="metadata" className="w-full rounded-lg border border-zinc-800" />
        </div>
        <div className="space-y-2">
          <span className="text-xs text-zinc-500">Vertical</span>
          <video src={clipUrl(clip.vertical)} controls preload="metadata" className="w-full rounded-lg border border-zinc-800" />
        </div>
      </div>

      <div className="flex gap-3 justify-center pt-4">
        {[clip.landscape, clip.vertical, clip.gif].filter(Boolean).map((path, i) => (
          <a key={i} href={clipUrl(path!)} download
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-sm flex items-center gap-1.5">
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>
            {["MP4", "Vertical", "GIF"][i]}
          </a>
        ))}
      </div>
    </main>
  );
}
