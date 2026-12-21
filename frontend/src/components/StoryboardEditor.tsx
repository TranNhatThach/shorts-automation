import { ArrowDown, ArrowUp, Film, Plus, Save, Send, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import type { EpisodeDetail, SceneDTO } from "../lib/api";

interface Props {
  episode: EpisodeDetail;
  voices: string[];
  onSave: (payload: {
    title: string;
    description: string;
    channel_tag: string;
    voice: string;
    tempo: number;
    scenes: SceneDTO[];
  }) => Promise<void>;
  onRender: (engine: string) => Promise<void>;
  onPublish: (platform: "youtube" | "tiktok", opts: { privacy: "public" | "unlisted" | "private"; madeForKids: boolean; dryRun: boolean }) => Promise<void>;
  onDelete: () => Promise<void>;
}

export function StoryboardEditor({ episode, voices, onSave, onRender, onPublish, onDelete }: Props) {
  const [title, setTitle] = useState(episode.title);
  const [description, setDescription] = useState(episode.description);
  const [channelTag, setChannelTag] = useState(episode.channel_tag);
  const [voice, setVoice] = useState(episode.voice);
  const [tempo, setTempo] = useState(episode.tempo);
  const [engine, setEngine] = useState("vieneu");
  const [privacy, setPrivacy] = useState<"public" | "unlisted" | "private">("public");
  const [madeForKids, setMadeForKids] = useState(episode.channel_type === "kids");
  const [scenes, setScenes] = useState<SceneDTO[]>(episode.scenes);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(episode.title);
    setDescription(episode.description);
    setChannelTag(episode.channel_tag);
    setVoice(episode.voice);
    setTempo(episode.tempo);
    setMadeForKids(episode.channel_type === "kids");
    setScenes(episode.scenes);
  }, [episode]);

  const updateScene = (idx: number, patch: Partial<SceneDTO>) => {
    setScenes((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const moveScene = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= scenes.length) return;
    setScenes((prev) => {
      const next = [...prev];
      const [moved] = next.splice(idx, 1);
      next.splice(target, 0, moved);
      return next.map((s, i) => ({ ...s, position: i }));
    });
  };

  const addScene = () => {
    setScenes((prev) => [
      ...prev,
      {
        position: prev.length,
        scene_type: episode.channel_type === "kids" ? "cartoon" : "item",
        label: `CẢNH ${prev.length + 1}`,
        headline: "",
        narration: "Lời thoại cảnh mới...",
        image_path:
          episode.channel_type === "kids"
            ? `assets/${episode.slug}/scene_${String(prev.length + 1).padStart(2, "0")}.png`
            : "",
        extra_json: {},
      },
    ]);
  };

  const removeScene = (idx: number) => {
    if (scenes.length <= 1) return;
    setScenes((prev) => prev.filter((_, i) => i !== idx).map((s, i) => ({ ...s, position: i })));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave({ title, description, channel_tag: channelTag, voice, tempo, scenes });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header & Primary Controls */}
      <div className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-5 shadow-[0_4px_24px_rgba(0,0,0,0.04)] space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-400/20 text-amber-700 dark:text-amber-300">
                {episode.channel_type === "kids" ? "Hoạt hình YouTube" : "AI & Game TikTok"}
              </span>
              <span className="text-xs font-mono text-slate-500 dark:text-emerald-300/70">{episode.slug}</span>
            </div>
            <h2 className="text-lg font-bold leading-snug">Storyboard Editor</h2>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-semibold bg-slate-900 text-white dark:bg-emerald-800 hover:opacity-90 disabled:opacity-50 cursor-pointer"
            >
              <Save className="w-4 h-4" />
              {saving ? "Đang lưu…" : "Lưu kịch bản"}
            </button>
            <button
              type="button"
              onClick={() => onRender(engine)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-bold bg-amber-400 text-slate-950 hover:opacity-90 cursor-pointer"
            >
              <Film className="w-4 h-4" />
              Render MP4
            </button>
            <button
              type="button"
              onClick={onDelete}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl text-sm font-semibold text-rose-600 dark:text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 cursor-pointer"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Metadata fields */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <label className="block md:col-span-2">
            <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Tiêu đề video</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400"
            />
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Giọng đọc (VieNeu-TTS)</span>
            <select
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm"
            >
              {voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Tốc độ (0.5–2.0)</span>
              <input
                type="number"
                step="0.01"
                min="0.5"
                max="2.0"
                value={tempo}
                onChange={(e) => setTempo(parseFloat(e.target.value) || 1.05)}
                className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Engine TTS</span>
              <select
                value={engine}
                onChange={(e) => setEngine(e.target.value)}
                className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm"
              >
                <option value="vieneu">vieneu (offline 48kHz)</option>
                <option value="auto">auto</option>
                <option value="gtts">gtts</option>
              </select>
            </label>
          </div>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Nhãn kênh trên video</span>
            <input
              value={channelTag}
              onChange={(e) => setChannelTag(e.target.value)}
              className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 dark:text-emerald-200/70">Mô tả ngắn</span>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/90 dark:border-emerald-800/70 px-3 py-2 text-sm"
            />
          </label>
        </div>

        {/* Publish Bar */}
        <div className="pt-3 border-t border-slate-200/70 dark:border-emerald-900/70 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <select
              value={privacy}
              onChange={(e) => setPrivacy(e.target.value as "public" | "unlisted" | "private")}
              className="rounded-lg bg-slate-100 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 px-2.5 py-1.5 text-xs font-medium"
            >
              <option value="public">YouTube: Public</option>
              <option value="unlisted">YouTube: Unlisted</option>
              <option value="private">YouTube: Private</option>
            </select>
            <label className="inline-flex items-center gap-1.5 cursor-pointer text-slate-600 dark:text-emerald-200/80">
              <input type="checkbox" checked={madeForKids} onChange={(e) => setMadeForKids(e.target.checked)} />
              Made for Kids
            </label>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onPublish("youtube", { privacy, madeForKids, dryRun: false })}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-rose-600 text-white hover:opacity-90 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" /> Đăng YouTube Shorts
            </button>
            <button
              type="button"
              onClick={() => onPublish("tiktok", { privacy, madeForKids, dryRun: false })}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-sky-600 text-white hover:opacity-90 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" /> Đẩy Nháp TikTok
            </button>
          </div>
        </div>
      </div>

      {/* Visual Storyboard Scene Cards */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500 dark:text-emerald-300/80">
            Danh sách cảnh ({scenes.length})
          </h3>
          <button
            type="button"
            onClick={addScene}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold bg-amber-400/20 text-amber-800 dark:text-amber-300 hover:bg-amber-400/30 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> Thêm cảnh
          </button>
        </div>

        {scenes.map((sc, idx) => (
          <div
            key={idx}
            className="rounded-2xl bg-white/90 dark:bg-[#0f2e26] border border-slate-200/80 dark:border-emerald-900/70 p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] space-y-2.5"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="w-7 h-7 rounded-lg bg-amber-400 text-slate-950 font-bold text-xs grid place-items-center">
                  {idx + 1}
                </span>
                <input
                  value={sc.label}
                  onChange={(e) => updateScene(idx, { label: e.target.value })}
                  placeholder="Nhãn / Sticker cảnh"
                  className="rounded-lg bg-slate-50 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 px-2.5 py-1 text-xs font-semibold w-48 sm:w-64"
                />
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => moveScene(idx, -1)}
                  disabled={idx === 0}
                  className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/60 disabled:opacity-30 cursor-pointer"
                  aria-label="Lên trên"
                >
                  <ArrowUp className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => moveScene(idx, 1)}
                  disabled={idx === scenes.length - 1}
                  className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/60 disabled:opacity-30 cursor-pointer"
                  aria-label="Xuống dưới"
                >
                  <ArrowDown className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => removeScene(idx)}
                  disabled={scenes.length <= 1}
                  className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500/10 disabled:opacity-30 cursor-pointer"
                  aria-label="Xóa cảnh"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {episode.channel_type === "kids" ? (
              <input
                value={sc.image_path}
                onChange={(e) => updateScene(idx, { image_path: e.target.value })}
                placeholder="assets/kids_epXX/scene_01.png"
                className="w-full rounded-lg bg-slate-50 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 px-2.5 py-1.5 text-xs font-mono"
              />
            ) : (
              <input
                value={sc.headline}
                onChange={(e) => updateScene(idx, { headline: e.target.value })}
                placeholder="Tiêu đề chính của slide"
                className="w-full rounded-lg bg-slate-50 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 px-2.5 py-1.5 text-xs font-semibold"
              />
            )}

            <textarea
              rows={2}
              value={sc.narration}
              onChange={(e) => updateScene(idx, { narration: e.target.value })}
              placeholder="Lời thoại đọc TTS..."
              className="w-full rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 px-3 py-2 text-sm leading-relaxed"
            />
          </div>
        ))}
      </div>
    </div>
  );
}
