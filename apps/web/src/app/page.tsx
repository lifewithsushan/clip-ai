"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth, API_BASE } from "@/lib/auth";
import UsageBadge from "@/components/UsageBadge";

type Clip = {
  start: number;
  end: number;
  reason: string;
  landscape: string | null;
  vertical: string | null;
  square: string | null;
  name?: string;
  gif?: string;
  share_code?: string;
};

type PipelineStatus = {
  video_id: string;
  status: string;
  progress: number;
  error?: string;
  clips: Clip[];
  title?: string;
  hashtags?: string;
  is_batch?: boolean;
  batch_group?: string;
};

const STAGES = [
  { key: "queued", label: "Queued" },
  { key: "downloading", label: "Downloading" },
  { key: "transcribing", label: "Transcribing" },
  { key: "analyzing", label: "AI Analysis" },
  { key: "cutting", label: "Cutting" },
];

const STAGE_EMOJIS: Record<string, string> = {
  queued: "⏳", downloading: "📥", transcribing: "🎙️",
  analyzing: "🧠", cutting: "✂️", done: "✅", error: "❌",
};

function clipUrl(outputPath: string | null): string {
  if (!outputPath) return "";
  const idx = outputPath.indexOf("/output/");
  if (idx === -1) return outputPath;
  return `${API_BASE}${outputPath.slice(idx)}`;
}

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function Particles() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    const particles: { x: number; y: number; vx: number; vy: number; size: number; alpha: number }[] = [];
    for (let i = 0; i < 60; i++) {
      particles.push({
        x: Math.random() * canvas.width, y: Math.random() * canvas.height,
        vx: (Math.random() - 0.5) * 0.3, vy: (Math.random() - 0.5) * 0.3,
        size: Math.random() * 2 + 0.5, alpha: Math.random() * 0.3 + 0.1,
      });
    }
    let anim: number;
    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const p of particles) {
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0) p.x = canvas.width; if (p.x > canvas.width) p.x = 0;
        if (p.y < 0) p.y = canvas.height; if (p.y > canvas.height) p.y = 0;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(59, 130, 246, ${p.alpha})`;
        ctx.fill();
      }
      anim = requestAnimationFrame(draw);
    };
    draw();
    const onResize = () => { canvas.width = window.innerWidth; canvas.height = window.innerHeight; };
    window.addEventListener("resize", onResize);
    return () => { cancelAnimationFrame(anim); window.removeEventListener("resize", onResize); };
  }, []);
  return <canvas ref={canvasRef} className="fixed inset-0 pointer-events-none z-0" />;
}

type Mode = "single" | "batch" | "custom" | "upload";

export default function Home() {
  const { user, token } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("single");
  const [url, setUrl] = useState("");
  const [batchUrls, setBatchUrls] = useState("");
  const [duration, setDuration] = useState(30);
  const [customClips, setCustomClips] = useState<{ start: number; end: number; name: string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [pollInterval, setPollInterval] = useState<ReturnType<typeof setInterval> | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const saved = sessionStorage.getItem("clip_url");
    if (saved) { setUrl(saved); sessionStorage.removeItem("clip_url"); }
    return () => { if (pollInterval) clearInterval(pollInterval); };
  }, [pollInterval]);

  const addCustomClip = () => {
    setCustomClips(c => [...c, { start: 0, end: 10, name: `Clip ${c.length + 1}` }]);
  };
  const updateCustomClip = (i: number, field: string, value: string | number) => {
    setCustomClips(c => c.map((clip, idx) => idx === i ? { ...clip, [field]: value } : clip));
  };
  const removeCustomClip = (i: number) => setCustomClips(c => c.filter((_, idx) => idx !== i));

  const startPipeline = useCallback(async () => {
    if (!user) { sessionStorage.setItem("clip_url", url); router.push("/login"); return; }
    setLoading(true);
    setStatus(null);
    if (pollInterval) clearInterval(pollInterval);

    const headers: Record<string, string> = { "Content-Type": "application/json", Authorization: `Bearer ${token}` };
    let res: Response;

    try {
      if (mode === "batch" && batchUrls.trim()) {
        const urls = batchUrls.split("\n").map(u => u.trim()).filter(Boolean);
        res = await fetch(`${API_BASE}/api/clips/batch`, {
          method: "POST", headers,
          body: JSON.stringify({ urls }),
        });
      } else if (mode === "custom" && customClips.length > 0) {
        res = await fetch(`${API_BASE}/api/clips/custom`, {
          method: "POST", headers,
          body: JSON.stringify({ url, clips: customClips }),
        });
      } else {
        res = await fetch(`${API_BASE}/api/clips/`, {
          method: "POST", headers,
          body: JSON.stringify({ url, duration }),
        });
      }

      const data = await res.json();
      const videoId: string = data.video_id;

      const interval = setInterval(async () => {
        const statusRes = await fetch(`${API_BASE}/api/clips/${videoId}`, { headers });
        const statusData: PipelineStatus = await statusRes.json();
        setStatus(statusData);
        if (statusData.status === "done" || statusData.status === "error") {
          clearInterval(interval);
          setPollInterval(null);
          setLoading(false);
        }
      }, 1500);
      setPollInterval(interval);
    } catch (e) {
      setLoading(false);
      setStatus({ video_id: "", status: "error", progress: 0, error: String(e), clips: [] });
    }
  }, [mode, url, batchUrls, customClips, user, token, pollInterval]);

  const stage = status?.status ?? "queued";
  const stageIndex = STAGES.findIndex((s) => s.key === stage);

  return (
    <>
      <Particles />
      <nav className="relative z-10 flex items-center justify-between px-6 py-4 border-b border-zinc-800/50 backdrop-blur-sm">
        <Link href="/" className="flex items-center gap-2 group">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-sm font-bold group-hover:scale-110 transition-transform">C</div>
          <span className="text-lg font-bold bg-gradient-to-r from-blue-400 to-violet-400 bg-clip-text text-transparent">Clip AI</span>
        </Link>
        <div className="flex items-center gap-4 text-sm">
          {user ? (
            <>
              <Link href="/dashboard" className="text-zinc-400 hover:text-zinc-200">History</Link>
              {user.is_pro && <Link href="/analytics" className="text-zinc-400 hover:text-zinc-200">Analytics</Link>}
              <Link href="/settings" className="text-zinc-400 hover:text-zinc-200">Settings</Link>
              <UsageBadge />
              <span className="text-zinc-700">|</span>
              <span className="text-zinc-500 flex items-center gap-1.5">
                <span className="w-5 h-5 rounded-full bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-[10px] font-bold">
                  {user.display_name?.charAt(0).toUpperCase() || "U"}
                </span>
                {user.display_name}
              </span>
            </>
          ) : (
            <>
              <Link href="/login" className="text-zinc-400 hover:text-zinc-200">Log In</Link>
              <Link href="/signup" className="px-4 py-2 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 transition-all hover:scale-105 font-medium shadow-lg shadow-blue-600/20">Sign Up</Link>
            </>
          )}
        </div>
      </nav>

      <main className="relative z-10 flex-1 flex flex-col items-center px-4 py-16 md:py-24">
        <div className="w-full max-w-3xl space-y-10">
          <div className="text-center space-y-4 animate-slide-up">
            <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-medium mb-2">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-400 animate-pulse-glow" />AI-Powered Video Clipping
            </div>
            <h1 className="text-5xl md:text-6xl font-bold tracking-tight">
              <span className="bg-gradient-to-r from-blue-400 via-violet-400 to-purple-400 bg-clip-text text-transparent animate-gradient">Create Shorts</span>
              <br /><span className="text-zinc-300">from any YouTube video</span>
            </h1>
            <p className="text-zinc-500 text-lg max-w-lg mx-auto">Paste a URL. AI finds the best moments. Export as MP4, GIF, or publish directly to social media.</p>
          </div>

          {/* Mode Tabs */}
          <div className="flex gap-2 justify-center flex-wrap">
            {(["single", "batch", "custom", "upload"] as Mode[]).map(m => (
              <button key={m} onClick={() => setMode(m)}
                className={`px-4 py-2 rounded-lg text-sm font-medium capitalize transition-all ${
                  mode === m ? "bg-blue-600 text-white" : "bg-zinc-800 text-zinc-400 hover:bg-zinc-700"
                }`}
              >{m} {m === "batch" ? "URLs" : ""} {m === "upload" ? "File" : "URL"}</button>
            ))}
          </div>

          {/* Input Area */}
          <div className="space-y-4 animate-slide-up" style={{ animationDelay: "0.15s" }}>
            {mode === "single" && (
              <div className="space-y-3">
                <div className="flex gap-3">
                  <div className="flex-1 relative group">
                    <div className="absolute -inset-0.5 bg-gradient-to-r from-blue-600 to-violet-600 rounded-lg opacity-0 group-focus-within:opacity-100 transition-opacity blur-sm" />
                    <input ref={inputRef} type="text" value={url} onChange={e => setUrl(e.target.value)}
                      onKeyDown={e => e.key === "Enter" && !loading && url.trim() && startPipeline()}
                      placeholder="https://youtube.com/watch?v=..."
                      className="relative w-full px-5 py-4 rounded-lg bg-zinc-900/80 border border-zinc-700/50 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500/50 transition-all text-base backdrop-blur-sm"
                      disabled={loading} />
                  </div>
                  <button onClick={startPipeline} disabled={loading || !url.trim()}
                    className="relative px-8 py-4 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 disabled:from-zinc-800 disabled:to-zinc-800 disabled:text-zinc-600 font-semibold transition-all hover:scale-105 active:scale-95 disabled:hover:scale-100 disabled:cursor-not-allowed shadow-lg shadow-blue-600/20 text-base flex items-center gap-2">
                    {loading ? (
                      <span className="flex items-center gap-2">
                        <svg className="animate-spin-slow w-5 h-5" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" opacity="0.25" /><path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" /></svg>Processing</span>
                    ) : <span className="flex items-center gap-2"><svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polygon points="23 7 16 12 23 17 23 7" /><rect x="1" y="5" width="15" height="14" rx="2" ry="2" /></svg>Clip</span>}
                  </button>
                </div>
                <div className="flex items-center gap-4 px-1">
                  <label className="text-sm text-zinc-400 whitespace-nowrap">Clip duration:</label>
                  <input type="range" min={5} max={120} value={duration} onChange={e => setDuration(Number(e.target.value))}
                    className="flex-1 h-1.5 rounded-full appearance-none bg-zinc-700 cursor-pointer accent-blue-500" />
                  <span className="text-sm text-zinc-300 tabular-nums w-12 text-right">{duration}s</span>
                </div>
              </div>
            )}

            {mode === "batch" && (
              <div className="space-y-3">
                <textarea value={batchUrls} onChange={e => setBatchUrls(e.target.value)}
                  placeholder="https://youtube.com/watch?v=...&#10;https://youtube.com/watch?v=...&#10;https://youtube.com/watch?v=..."
                  className="w-full px-5 py-4 rounded-lg bg-zinc-900/80 border border-zinc-700/50 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500/50 text-base backdrop-blur-sm h-32 resize-none"
                  disabled={loading} />
                <button onClick={startPipeline} disabled={loading || !batchUrls.trim()}
                  className="w-full px-8 py-4 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 disabled:from-zinc-800 disabled:to-zinc-800 disabled:text-zinc-600 font-semibold transition-all hover:scale-[1.02] active:scale-95 disabled:hover:scale-100 disabled:cursor-not-allowed shadow-lg shadow-blue-600/20">
                  {loading ? "Processing..." : `Process ${batchUrls.trim().split("\n").filter(Boolean).length} URLs`}
                </button>
              </div>
            )}

            {mode === "custom" && (
              <div className="space-y-3">
                <input type="text" value={url} onChange={e => setUrl(e.target.value)}
                  placeholder="https://youtube.com/watch?v=..."
                  className="w-full px-5 py-4 rounded-lg bg-zinc-900/80 border border-zinc-700/50 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500/50 text-base backdrop-blur-sm"
                  disabled={loading} />
                {customClips.map((clip, i) => (
                  <div key={i} className="flex gap-2 items-center">
                    <span className="text-xs text-zinc-500 w-6">{i + 1}.</span>
                    <input type="text" value={clip.name} onChange={e => updateCustomClip(i, "name", e.target.value)}
                      placeholder="Name" className="flex-1 px-3 py-2 rounded bg-zinc-800 border border-zinc-700 text-sm text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500" />
                    <input type="number" value={clip.start} onChange={e => updateCustomClip(i, "start", Number(e.target.value))}
                      placeholder="Start (s)" className="w-24 px-3 py-2 rounded bg-zinc-800 border border-zinc-700 text-sm text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500" />
                    <input type="number" value={clip.end} onChange={e => updateCustomClip(i, "end", Number(e.target.value))}
                      placeholder="End (s)" className="w-24 px-3 py-2 rounded bg-zinc-800 border border-zinc-700 text-sm text-zinc-100 placeholder-zinc-600 focus:outline-none focus:border-blue-500" />
                    <button onClick={() => removeCustomClip(i)} className="text-red-400 hover:text-red-300 text-xs">Remove</button>
                  </div>
                ))}
                <button onClick={addCustomClip} className="px-4 py-2 rounded bg-zinc-800 text-xs text-zinc-400 hover:bg-zinc-700">+ Add Clip</button>
                <button onClick={startPipeline} disabled={loading || !url.trim() || customClips.length === 0}
                  className="w-full px-8 py-4 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 disabled:from-zinc-800 disabled:to-zinc-800 disabled:text-zinc-600 font-semibold transition-all hover:scale-[1.02] active:scale-95 disabled:hover:scale-100 disabled:cursor-not-allowed shadow-lg shadow-blue-600/20">
                  {loading ? "Processing..." : "Create Custom Clips"}
                </button>
              </div>
            )}

            {mode === "upload" && (
              <div className="space-y-4 p-6 rounded-xl bg-zinc-900/40 border border-zinc-800/50 border-dashed">
                <div className="text-center space-y-2">
                  <svg className="w-10 h-10 mx-auto text-zinc-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                  <p className="text-sm text-zinc-400">Drop a video file or click to browse</p>
                  <p className="text-xs text-zinc-600">MP4, MOV, AVI, MKV, WEBM &mdash; max 500MB</p>
                </div>
                <input type="file" accept=".mp4,.mov,.avi,.mkv,.webm"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file || !token) return;
                    if (file.size > 500 * 1024 * 1024) {
                      alert("File too large. Maximum size is 500MB.");
                      return;
                    }
                    setLoading(true);
                    const form = new FormData();
                    form.append("file", file);
                    try {
                      const res = await fetch(`${API_BASE}/api/upload/`, {
                        method: "POST", headers: { Authorization: `Bearer ${token}` },
                        body: form,
                      });
                      const data = await res.json();
                      const videoId: string = data.video_id;
                      const interval = setInterval(async () => {
                        const statusRes = await fetch(`${API_BASE}/api/clips/${videoId}`, { headers: { Authorization: `Bearer ${token}` } });
                        const statusData: PipelineStatus = await statusRes.json();
                        setStatus(statusData);
                        if (statusData.status === "done" || statusData.status === "error") {
                          clearInterval(interval);
                          setPollInterval(null);
                          setLoading(false);
                        }
                      }, 1500);
                      setPollInterval(interval);
                    } catch (e) {
                      setLoading(false);
                      setStatus({ video_id: "", status: "error", progress: 0, error: String(e), clips: [] });
                    }
                  }}
                  className="w-full cursor-pointer file:mr-4 file:py-3 file:px-6 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-gradient-to-r file:from-blue-600 file:to-violet-600 file:text-white hover:file:from-blue-500 hover:file:to-violet-500 text-zinc-400" />
              </div>
            )}
          </div>

          {/* Progress */}
          {loading && (
            <div className="space-y-5 animate-slide-up p-6 rounded-xl bg-zinc-900/40 border border-zinc-800/50 backdrop-blur-sm">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="text-xl">{STAGE_EMOJIS[stage] || "⏳"}</span>
                  <span className="text-blue-400 font-medium">{STAGES.find((s) => s.key === stage)?.label || stage}</span>
                  <span className="dot-pulse text-blue-400"><span /><span /><span /></span>
                </div>
                <span className="text-zinc-500 text-sm tabular-nums">{status?.progress ?? 0}%</span>
              </div>
              <div className="h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                <div className="h-full bg-gradient-to-r from-blue-500 via-violet-500 to-purple-500 rounded-full transition-all duration-700 ease-out animate-gradient"
                  style={{ width: `${status?.progress ?? 0}%` }} />
              </div>
              <div className="flex justify-between">
                {STAGES.map((s, i) => {
                  const isActive = stageIndex >= i;
                  const isCurrent = stage === s.key;
                  return (
                    <div key={s.key} className="flex flex-col items-center gap-1.5">
                      <div className={`w-3 h-3 rounded-full transition-all duration-500 ${isCurrent ? "bg-blue-400 scale-125 animate-breathe" : isActive ? "bg-blue-500" : "bg-zinc-700"}`} />
                      <span className={`text-[10px] transition-colors ${isActive ? "text-zinc-400" : "text-zinc-700"}`}>{s.label}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Error */}
          {status?.status === "error" && (
            <div className="animate-slide-up p-5 rounded-xl bg-red-900/20 border border-red-800/30 backdrop-blur-sm">
              <div className="flex items-start gap-3">
                <span className="text-xl mt-0.5">❌</span>
                <div>
                  <p className="text-red-300 font-medium mb-1">Something went wrong</p>
                  <p className="text-red-400/70 text-sm font-mono text-balance">{status.error}</p>
                </div>
              </div>
            </div>
          )}

          {/* Results */}
          {status?.status === "done" && status.clips.length > 0 && (
            <div className="space-y-5 animate-slide-up">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-green-500/20 flex items-center justify-center">
                  <svg className="w-4 h-4 text-green-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12" /></svg>
                </div>
                <div className="flex-1">
                  <h2 className="text-xl font-semibold text-zinc-200">{status.clips.length} Clip{status.clips.length > 1 ? "s" : ""} Ready</h2>
                  {status.title && <p className="text-zinc-400 text-sm mt-0.5">{status.title}</p>}
                </div>
                <a href={`${API_BASE}/api/clips/${status.video_id}/zip`}
                  className="flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 transition-all"
                ><svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg> ZIP</a>
              </div>
              {status.hashtags && (
                <div className="flex gap-1.5 flex-wrap">
                  {status.hashtags.split(" ").filter(Boolean).slice(0, 10).map((tag, i) => (
                    <span key={i} className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 text-xs">{tag}</span>
                  ))}
                </div>
              )}

              <div className="grid gap-6">
                {status.clips.map((clip, i) => (
                  <div key={i} className="animate-clip-reveal rounded-xl bg-zinc-900/40 border border-zinc-800/50 overflow-hidden backdrop-blur-sm hover:border-zinc-700/50 transition-all hover:shadow-xl hover:shadow-blue-500/5">
                    <div className="p-5 space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-2 text-sm font-medium text-blue-400">
                          <span className="w-6 h-6 rounded-md bg-blue-500/10 flex items-center justify-center text-xs font-bold">{i + 1}</span>
                          {clip.name || `Clip ${i + 1}`}
                        </span>
                        <span className="text-sm text-zinc-500 tabular-nums">
                          {formatTime(clip.start)} – {formatTime(clip.end)}
                          <span className="text-zinc-700 ml-1">({(clip.end - clip.start).toFixed(0)}s)</span>
                        </span>
                      </div>
                      <p className="text-sm text-zinc-400 italic">&ldquo;{clip.reason}&rdquo;</p>
                    </div>

                    <div className="grid grid-cols-2 gap-px bg-zinc-800/30">
                      {[["landscape", "Landscape", clip.landscape], ["square", "Square 1:1", clip.square], ["vertical", "Vertical 9:16", clip.vertical], ["gif", "GIF", clip.gif]].filter(([, , p]) => p).map(([key, label, path], j) => (
                        <div key={j} className="bg-zinc-900/60 p-4 space-y-3 hover:bg-zinc-900/80 transition-colors">
                          <div className="flex items-center gap-1.5 text-xs text-zinc-500 font-medium">
                            {label}
                          </div>
                          <div className="relative rounded-lg overflow-hidden border border-zinc-800/50 bg-black group/video">
                            {key === "gif" ? (
                              <img src={clipUrl(path as string)} alt="GIF" className="w-full max-h-36 object-contain" />
                            ) : (
                              <video src={clipUrl(path as string)} controls preload="metadata" className="w-full max-h-36" />
                            )}
                          </div>
                          <div className="flex gap-2 flex-wrap">
                            {clip.share_code && (
                              <Link href={`/share/${clip.share_code}`}
                                className="flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 transition-all"
                              ><svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="18" cy="5" r="3" /><circle cx="6" cy="12" r="3" /><circle cx="18" cy="19" r="3" /><line x1="8.59" y1="13.51" x2="15.42" y2="17.49" /><line x1="15.41" y1="6.51" x2="8.59" y2="10.49" /></svg> Share</Link>
                            )}
                            <a href={clipUrl(path as string)} download
                              className="flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg bg-gradient-to-r from-blue-600/80 to-blue-700/80 hover:from-blue-600 hover:to-blue-700 transition-all hover:scale-105"
                            ><svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg> {key === "gif" ? "GIF" : "MP4"}</a>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="p-3 bg-zinc-900/80 border-t border-zinc-800/30">
                      <Link href={`/clip/${status.video_id}/${i}`}
                        className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-blue-400 transition-colors"
                      ><svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg> Edit Transcript, Publish, Customize</Link>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </main>
    </>
  );
}
