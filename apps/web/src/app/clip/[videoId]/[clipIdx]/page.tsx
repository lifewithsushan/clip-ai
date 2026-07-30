"use client";

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";

type Clip = {
  start: number; end: number; reason: string;
  landscape: string | null; vertical: string | null;
  gif: string | null; name: string; share_code: string | null;
};

type Pipeline = {
  video_id: string; status: string; clips: Clip[];
  title: string; hashtags: string; transcript_override: string | null;
};

function clipUrl(path: string | null): string {
  if (!path) return "";
  const idx = path.indexOf("/output/");
  return idx === -1 ? path : `${API_BASE}${path.slice(idx)}`;
}

export default function ClipDetailPage() {
  const { token } = useAuth();
  const params = useParams();
  const router = useRouter();
  const videoId = params.videoId as string;
  const clipIdx = parseInt(params.clipIdx as string);
  const [pipeline, setPipeline] = useState<Pipeline | null>(null);
  const [transcript, setTranscript] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/api/clips/${videoId}`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json()).then((d: Pipeline) => {
        setPipeline(d);
        setTranscript(d.transcript_override || "");
      });
  }, [videoId, token]);

  const clip = pipeline?.clips[clipIdx];

  const saveTranscript = async () => {
    if (!token || !pipeline) return;
    setSaving(true);
    await fetch(`${API_BASE}/api/clips/${videoId}/transcript`, {
      method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ segments: transcript.split("\n").filter(Boolean).map(l => {
        const m = l.match(/^(\d+\.\d+)\s+(\d+\.\d+)\s+(.+)/);
        return m ? { start: parseFloat(m[1]), end: parseFloat(m[2]), text: m[3] } : null;
      }).filter(Boolean) }),
    });
    setSaving(false);
  };

  const publish = async (platform: string) => {
    if (!token || !clip) return;
    await fetch(`${API_BASE}/api/publish`, {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ clip_video_id: videoId, clip_index: clipIdx, platform }),
    });
    alert(`Published to ${platform}!`);
  };

  if (!pipeline || !clip) return (
    <main className="flex-1 flex items-center justify-center"><p className="text-zinc-500">Loading...</p></main>
  );

  return (
    <main className="flex-1 max-w-3xl mx-auto w-full px-4 py-8 space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/" className="text-zinc-400 hover:text-zinc-200"><svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5m7-7-7 7 7 7"/></svg></Link>
        <h1 className="text-2xl font-bold">{clip.name || `Clip ${clipIdx + 1}`}</h1>
        {pipeline.title && <span className="text-zinc-400 text-sm">— {pipeline.title}</span>}
      </div>

      <div className="grid grid-cols-2 gap-4">
        {[clip.landscape, clip.vertical, clip.gif].filter(Boolean).map((path, i) => {
          const label = i === 0 ? "Landscape" : i === 1 ? "Vertical" : "GIF";
          return (
            <div key={i} className="space-y-2">
              <span className="text-xs text-zinc-500">{label}</span>
              {i === 2 ? (
                <img src={clipUrl(path)} alt="GIF" className="w-full rounded-lg border border-zinc-800" />
              ) : (
                <video src={clipUrl(path)} controls preload="metadata" className="w-full rounded-lg border border-zinc-800" />
              )}
              <div className="flex gap-2">
                <a href={clipUrl(path)} download className="text-xs px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-700">Download</a>
                {clip.share_code && (
                  <Link href={`/share/${clip.share_code}`} className="text-xs px-3 py-1.5 rounded bg-zinc-800 hover:bg-zinc-700">Share</Link>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-zinc-300">Transcript</h2>
        <textarea value={transcript} onChange={e => setTranscript(e.target.value)}
          className="w-full h-40 px-4 py-3 rounded-lg bg-zinc-900 border border-zinc-700 text-zinc-100 font-mono text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
          placeholder="00.000 05.000 Hello world&#10;05.000 10.000 This is a clip" />
        <button onClick={saveTranscript} disabled={saving}
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:bg-zinc-700 text-sm">{saving ? "Saving..." : "Save Transcript & Re-cut"}</button>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-zinc-300">Publish</h2>
        <div className="flex gap-3">
          {["youtube", "tiktok", "instagram"].map(p => (
            <button key={p} onClick={() => publish(p)}
              className="px-4 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-sm capitalize">{p}</button>
          ))}
        </div>
      </section>
    </main>
  );
}
