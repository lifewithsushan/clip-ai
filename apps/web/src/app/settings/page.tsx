"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth, API_BASE } from "@/lib/auth";


function BillingSection({ token }: { token: string | null }) {
  const [loadingPortal, setLoadingPortal] = useState(false);

  const openPortal = async () => {
    if (!token) return;
    setLoadingPortal(true);
    try {
      const res = await fetch(`${API_BASE}/api/billing/create-portal-session`, {
        method: "POST", headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json();
      if (data.url) window.location.href = data.url;
    } catch (e) {
      alert("Failed to open billing portal.");
    }
    setLoadingPortal(false);
  };

  return (
    <button onClick={openPortal} disabled={loadingPortal}
      className="px-4 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-sm transition-all disabled:opacity-50">
      {loadingPortal ? "Loading..." : "Manage Subscription"}
    </button>
  );
}

const FONTS = ["Arial", "Helvetica", "Verdana", "Georgia", "Times New Roman", "Courier New", "Trebuchet MS", "Impact", "Comic Sans MS"];
const POSITIONS = ["bottom", "middle", "top"];
const QUALITY = ["720p", "1080p", "4K"];
const MODELS = ["llama3.2:latest", "qwen3:4b", "mistral", "llama3.1:8b", "gemma2:9b"];

type Prefs = {
  font_family: string; font_size: number; font_color: string; outline_color: string;
  outline_width: number; caption_position: string; watermark_text: string;
  language: string; quality: string; ollama_model: string;
  background_music: boolean; music_url: string; music_volume: number;
  remove_silence: boolean; active_template: string | null;
  num_moments: number; export_formats: string[]; enable_gif: boolean;
};

const DEFAULTS: Prefs = {
  font_family: "Arial", font_size: 18, font_color: "#FFFFFF", outline_color: "#000000",
  outline_width: 2, caption_position: "bottom", watermark_text: "",
  language: "en", quality: "720p", ollama_model: "llama3.2:latest",
  background_music: false, music_url: "", music_volume: 0.15,
  remove_silence: false, active_template: null,
  num_moments: 3, export_formats: ["landscape", "vertical"], enable_gif: false,
};

type Template = { name: string; prefs: Partial<Prefs> };

export default function SettingsPage() {
  const { user, token, logout } = useAuth();
  const [prefs, setPrefs] = useState<Prefs>(DEFAULTS);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [saved, setSaved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [templateName, setTemplateName] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.all([
      fetch(`${API_BASE}/api/settings/`, { headers: { Authorization: `Bearer ${token}` } }).then(r => r.json()),
      fetch(`${API_BASE}/api/settings/templates`, { headers: { Authorization: `Bearer ${token}` } }).then(r => r.json()),
    ]).then(([prefsData, tmpls]) => {
      setPrefs({ ...DEFAULTS, ...prefsData });
      setTemplates(tmpls);
    }).finally(() => setLoading(false));
  }, [token]);

  const save = async () => {
    if (!token) return;
    const res = await fetch(`${API_BASE}/api/settings/`, {
      method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(prefs),
    });
    if (res.ok) { setSaved(true); setTimeout(() => setSaved(false), 2000); }
  };

  const applyTemplate = (t: Template) => {
    setPrefs(p => ({ ...p, ...t.prefs }));
  };

  const saveTemplate = async () => {
    if (!token || !templateName.trim()) return;
    const res = await fetch(`${API_BASE}/api/settings/templates`, {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ name: templateName, prefs }),
    });
    if (res.ok) { setTemplates(await res.json()); setTemplateName(""); }
  };

  const deleteTemplate = async (name: string) => {
    if (!token) return;
    const res = await fetch(`${API_BASE}/api/settings/templates/${name}`, {
      method: "DELETE", headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) setTemplates(await res.json());
  };

  const update = (key: keyof Prefs, value: unknown) => setPrefs(p => ({ ...p, [key]: value }));

  if (!user) return (
    <main className="flex-1 flex flex-col items-center justify-center gap-4">
      <p className="text-zinc-400">Log in to access settings</p>
      <Link href="/login" className="px-6 py-3 rounded-lg bg-blue-600 hover:bg-blue-700 font-medium">Log In</Link>
    </main>
  );
  if (loading) return <main className="flex-1 flex items-center justify-center"><p className="text-zinc-500">Loading...</p></main>;

  return (
    <main className="flex-1 max-w-3xl mx-auto w-full px-4 py-8 space-y-8">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-zinc-400 hover:text-zinc-200"><svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5m7-7-7 7 7 7"/></svg></Link>
          <h1 className="text-2xl font-bold">Settings</h1>
        </div>
        <button onClick={save} className={`px-6 py-2 rounded-lg font-medium transition-all ${saved ? "bg-green-600 scale-105" : "bg-blue-600 hover:bg-blue-700 hover:scale-105"}`}>{saved ? "Saved!" : "Save"}</button>
      </div>

      <section className="space-y-6">
        {/* Templates */}
        <div className="p-5 rounded-xl bg-zinc-900/40 border border-zinc-800/50 space-y-3">
          <label className="text-sm font-medium text-zinc-400">Templates</label>
          <div className="flex gap-2 flex-wrap">
            {templates.map(t => (
              <button key={t.name} onClick={() => applyTemplate(t)} className="px-3 py-1.5 rounded-lg bg-zinc-800 text-xs text-zinc-300 hover:bg-zinc-700 flex items-center gap-2">
                {t.name}
                <span onClick={(e) => { e.stopPropagation(); deleteTemplate(t.name); }} className="text-zinc-600 hover:text-red-400 cursor-pointer">x</span>
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <input value={templateName} onChange={e => setTemplateName(e.target.value)} placeholder="Save current as..." className="flex-1 px-3 py-2 rounded bg-zinc-800 border border-zinc-700 text-sm text-zinc-100 placeholder-zinc-600 focus:outline-none focus:ring-1 focus:ring-blue-500" />
            <button onClick={saveTemplate} className="px-4 py-2 rounded bg-zinc-700 hover:bg-zinc-600 text-xs">Save</button>
          </div>
        </div>

        {/* Style */}
        <div className="grid grid-cols-2 gap-4">
          <Section label="Font">
            <select value={prefs.font_family} onChange={e => update("font_family", e.target.value)} className="w-full px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100" style={{ fontFamily: prefs.font_family }}>
              {FONTS.map(f => <option key={f} value={f} style={{ fontFamily: f }}>{f}</option>)}
            </select>
          </Section>
          <Section label="Size">
            <div className="flex items-center gap-3">
              <input type="range" min={10} max={36} value={prefs.font_size} onChange={e => update("font_size", Number(e.target.value))} className="flex-1 accent-blue-500" />
              <span className="text-zinc-400 w-8 text-right tabular-nums">{prefs.font_size}</span>
            </div>
          </Section>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Section label="Text Color">
            <input type="color" value={prefs.font_color} onChange={e => update("font_color", e.target.value)} className="w-10 h-10 rounded cursor-pointer bg-transparent border-0" />
          </Section>
          <Section label="Outline Color">
            <input type="color" value={prefs.outline_color} onChange={e => update("outline_color", e.target.value)} className="w-10 h-10 rounded cursor-pointer bg-transparent border-0" />
          </Section>
        </div>

        <Section label="Outline Width">
          <input type="range" min={0} max={5} value={prefs.outline_width} onChange={e => update("outline_width", Number(e.target.value))} className="w-full accent-blue-500" />
        </Section>

        <Section label="Caption Position">
          <div className="flex gap-2">
            {POSITIONS.map(p => (
              <button key={p} onClick={() => update("caption_position", p)} className={`flex-1 px-4 py-3 rounded-lg text-sm font-medium capitalize transition-all ${prefs.caption_position === p ? "bg-blue-600 text-white" : "bg-zinc-800 text-zinc-400 hover:bg-zinc-700"}`}>{p}</button>
            ))}
          </div>
        </Section>

        <Section label="Watermark">
          <input value={prefs.watermark_text} onChange={e => update("watermark_text", e.target.value)} placeholder="@yourchannel" className="w-full px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-blue-500" />
        </Section>

        {/* AI & Processing */}
        <div className="border-t border-zinc-800 pt-6 space-y-4">
          <h2 className="text-lg font-semibold text-zinc-300">AI & Processing</h2>

          <div className="grid grid-cols-2 gap-4">
            <Section label="Language">
              <select value={prefs.language} onChange={e => update("language", e.target.value)} className="w-full px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100">
                <option value="en">English</option>
                <option value="es">Spanish</option>
                <option value="fr">French</option>
                <option value="de">German</option>
                <option value="ja">Japanese</option>
                <option value="ko">Korean</option>
                <option value="zh">Chinese</option>
                <option value="hi">Hindi</option>
                <option value="ar">Arabic</option>
                <option value="pt">Portuguese</option>
                <option value="ru">Russian</option>
                <option value="it">Italian</option>
                <option value="nl">Dutch</option>
                <option value="tr">Turkish</option>
                <option value="pl">Polish</option>
                <option value="vi">Vietnamese</option>
                <option value="th">Thai</option>
                <option value="id">Indonesian</option>
              </select>
            </Section>
            <Section label="Quality">
              <div className="flex gap-2">
                {QUALITY.map(q => (
                  <button key={q} onClick={() => update("quality", q)} className={`flex-1 px-4 py-3 rounded-lg text-sm font-medium transition-all ${prefs.quality === q ? "bg-blue-600 text-white" : "bg-zinc-800 text-zinc-400 hover:bg-zinc-700"}`}>{q}</button>
                ))}
              </div>
            </Section>
          </div>

          <Section label="AI Model">
            <select value={prefs.ollama_model} onChange={e => update("ollama_model", e.target.value)} className="w-full px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100 font-mono text-sm">
              {MODELS.map(m => <option key={m} value={m}>{m}</option>)}
            </select>
          </Section>

          <Section label="AI Moments per Video">
            <div className="flex items-center gap-3">
              <input type="range" min={1} max={10} value={prefs.num_moments} onChange={e => update("num_moments", Number(e.target.value))} className="flex-1 accent-blue-500" />
              <span className="text-zinc-400 w-6 text-right tabular-nums">{prefs.num_moments}</span>
            </div>
          </Section>

          <Section label="Export Formats">
            <div className="flex gap-2 flex-wrap">
              {["landscape", "vertical", "square"].map(f => (
                <label key={f} className="flex items-center gap-2 cursor-pointer px-4 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 transition-colors">
                  <input type="checkbox" checked={prefs.export_formats.includes(f)} onChange={e => {
                    const next = e.target.checked
                      ? [...prefs.export_formats, f]
                      : prefs.export_formats.filter(x => x !== f);
                    update("export_formats", next.length ? next : [f]);
                  }} className="w-4 h-4 accent-blue-500" />
                  <span className="text-sm capitalize">{f}</span>
                </label>
              ))}
            </div>
          </Section>

          <div className="flex items-center gap-4">
            <label className="flex items-center gap-3 cursor-pointer">
              <input type="checkbox" checked={prefs.background_music} onChange={e => update("background_music", e.target.checked)} className="w-4 h-4 accent-blue-500" />
              <span className="text-sm text-zinc-300">Background Music</span>
            </label>
            <label className="flex items-center gap-3 cursor-pointer">
              <input type="checkbox" checked={prefs.remove_silence} onChange={e => update("remove_silence", e.target.checked)} className="w-4 h-4 accent-blue-500" />
              <span className="text-sm text-zinc-300">Remove Silence</span>
            </label>
            <label className="flex items-center gap-3 cursor-pointer">
              <input type="checkbox" checked={prefs.enable_gif} onChange={e => update("enable_gif", e.target.checked)} className="w-4 h-4 accent-blue-500" />
              <span className="text-sm text-zinc-300">GIF Export (slower)</span>
            </label>
          </div>

          {prefs.background_music && (
            <div className="space-y-3 pl-6 border-l-2 border-zinc-800">
              <Section label="Music URL (YouTube)">
                <input value={prefs.music_url} onChange={e => update("music_url", e.target.value)} placeholder="https://youtube.com/watch?v=..." className="w-full px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-blue-500" />
              </Section>
              <Section label={`Volume: ${Math.round(prefs.music_volume * 100)}%`}>
                <input type="range" min={0} max={1} step={0.05} value={prefs.music_volume} onChange={e => update("music_volume", Number(e.target.value))} className="w-full accent-blue-500" />
              </Section>
            </div>
          )}
        </div>
      </section>

      <div className="border-t border-zinc-800 pt-6 space-y-4">
        <h2 className="text-lg font-semibold text-zinc-300">Notifications</h2>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-3 cursor-pointer">
            <input type="checkbox" defaultChecked={false} onChange={async (e) => {
              if (!token) return;
              await fetch(`${API_BASE}/api/auth/notifications`, {
                method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ email_notifications: e.target.checked }),
              });
            }} className="w-4 h-4 accent-blue-500" />
            <span className="text-sm text-zinc-300">Email me when clips are ready</span>
          </label>
        </div>
      </div>

      <div className="border-t border-zinc-800 pt-6 space-y-4">
        <h2 className="text-lg font-semibold text-zinc-300">Webhook</h2>
        <p className="text-xs text-zinc-500">Get notified via POST when a pipeline completes.</p>
        <WebhookSection token={token} />
      </div>

      <div className="border-t border-zinc-800 pt-6 space-y-4">
        <h2 className="text-lg font-semibold text-zinc-300">Billing</h2>
        {user.is_pro ? (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-gradient-to-r from-yellow-500/20 to-amber-500/20 text-yellow-400 text-xs font-bold border border-yellow-500/30">PRO</span>
              <span className="text-sm text-zinc-400">You have an active Pro subscription.</span>
            </div>
            <BillingSection token={token} />
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-zinc-400">Upgrade to Pro for higher quotas, local upload, analytics, and more.</p>
            <Link href="/pricing" className="inline-block px-6 py-3 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 font-semibold transition-all hover:scale-105">Upgrade to Pro</Link>
          </div>
        )}
      </div>

      <div className="pt-6 border-t border-zinc-800 flex items-center justify-between">
        <button onClick={logout} className="px-4 py-2 rounded-lg bg-red-800/50 hover:bg-red-800 text-sm text-red-300 transition-colors">Log Out</button>
      </div>
    </main>
  );
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="space-y-2"><label className="text-sm font-medium text-zinc-400 block">{label}</label>{children}</div>;
}

function WebhookSection({ token }: { token: string | null }) {
  const [url, setUrl] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/api/webhooks/`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json()).then(d => setUrl(d.url || ""));
  }, [token]);

  const save = async () => {
    if (!token) return;
    const res = await fetch(`${API_BASE}/api/webhooks/`, {
      method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ url }),
    });
    if (res.ok) { setSaved(true); setTimeout(() => setSaved(false), 2000); }
  };

  const remove = async () => {
    if (!token) return;
    await fetch(`${API_BASE}/api/webhooks/`, { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
    setUrl("");
  };

  return (
    <div className="flex gap-2">
      <input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://your-server.com/webhook" className="flex-1 px-4 py-3 rounded-lg bg-zinc-800 border border-zinc-700 text-zinc-100 placeholder-zinc-600 focus:outline-none focus:ring-1 focus:ring-blue-500 text-sm" />
      <button onClick={save} className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${saved ? "bg-green-600" : "bg-blue-600 hover:bg-blue-700"}`}>{saved ? "Saved!" : "Save"}</button>
      {url && <button onClick={remove} className="px-4 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-sm">Remove</button>}
    </div>
  );
}
