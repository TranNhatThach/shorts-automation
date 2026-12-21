import { ArrowDown, ArrowUp, Clock, Film, Plus, Save, Send, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import type { EpisodeDetail, SceneDTO } from "../lib/api";
import { ConfirmDialog } from "./ConfirmDialog";
import { PhonePreview } from "./PhonePreview";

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
  onPublish: (
    platform: "youtube" | "tiktok",
    opts: { privacy: "public" | "unlisted" | "private"; madeForKids: boolean; dryRun: boolean }
  ) => Promise<void>;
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
  const [dryRun, setDryRun] = useState(false);
  const [scenes, setScenes] = useState<SceneDTO[]>(episode.scenes);
  const [activeSceneIdx, setActiveSceneIdx] = useState(0);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  useEffect(() => {
    setTitle(episode.title);
    setDescription(episode.description);
    setChannelTag(episode.channel_tag);
    setVoice(episode.voice);
    setTempo(episode.tempo);
    setMadeForKids(episode.channel_type === "kids");
    setScenes(episode.scenes);
    setActiveSceneIdx(0);
  }, [episode]);

  const totalWords = scenes.reduce((sum, s) => sum + (s.narration.trim() ? s.narration.trim().split(/\s+/).length : 0), 0);
  const estSeconds = Math.max(3, Math.round(totalWords / (2.6 * Math.max(0.5, tempo))));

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
    setActiveSceneIdx(target);
  };

  const addScene = () => {
    const nextIdx = scenes.length;
    const newScene: SceneDTO = {
      position: nextIdx,
      scene_type: episode.channel_type === "kids" ? "cartoon" : "item",
      label: `CẢNH ${nextIdx + 1}`,
      headline: "",
      narration: "Lời thoại cảnh mới...",
      image_path:
        episode.channel_type === "kids"
          ? `assets/${episode.slug}/scene_${String(nextIdx + 1).padStart(2, "0")}.png`
          : "",
      extra_json: {},
    };
    setScenes((prev) => [...prev, newScene]);
    setActiveSceneIdx(nextIdx);
  };

  const removeScene = (idx: number) => {
    if (scenes.length <= 1) return;
    setScenes((prev) => prev.filter((_, i) => i !== idx).map((s, i) => ({ ...s, position: i })));
    setActiveSceneIdx((cur) => Math.max(0, Math.min(cur, scenes.length - 2)));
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
    <div className="space-y-4 animate-fade-up">
      {/* Header & Primary Controls */}
      <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-5 shadow-[0_2px_20px_rgba(0,0,0,0.04)] space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                  episode.channel_type === "kids"
                    ? "bg-sky-500/15 text-sky-600 dark:text-sky-300"
                    : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                }`}
              >
                {episode.channel_type === "kids" ? "Hoạt hình YouTube" : "AI & Game TikTok"}
              </span>
              <span className="text-xs font-mono text-slate-500 dark:text-slate-400">{episode.slug}</span>
              <span className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-full bg-slate-100 dark:bg-[#16231F] text-slate-600 dark:text-slate-300">
                <Clock className="w-3 h-3" /> ~{estSeconds}s · {totalWords} từ
              </span>
            </div>
            <h2 className="text-lg font-extrabold tracking-tight">Storyboard Studio</h2>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-semibold bg-slate-900 text-white dark:bg-[#1A2C26] dark:hover:bg-[#223931] hover:opacity-90 disabled:opacity-50 cursor-pointer"
            >
              <Save className="w-4 h-4 shrink-0" />
              {saving ? "Đang lưu…" : "Lưu kịch bản"}
            </button>
            <button
              type="button"
              onClick={() => onRender(engine)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-bold bg-amber-400 text-slate-950 hover:bg-amber-300 cursor-pointer shadow-xs"
            >
              <Film className="w-4 h-4 shrink-0" />
              Render MP4
            </button>
            <button
              type="button"
              onClick={() => setConfirmDeleteOpen(true)}
              aria-label={`Xóa tập ${episode.slug}`}
              title={`Xóa tập ${episode.slug}`}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl text-sm font-semibold text-rose-600 dark:text-rose-400 bg-rose-500/10 hover:bg-rose-500/20 cursor-pointer"
            >
              <Trash2 className="w-4 h-4 shrink-0" />
            </button>
          </div>
        </div>

        {/* Metadata fields */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          <div className="md:col-span-2">
            <label htmlFor="sb-title" className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">
              Tiêu đề video
            </label>
            <input
              id="sb-title"
              name="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            />
          </div>

          <div>
            <label htmlFor="sb-voice" className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">
              Giọng đọc (VieNeu-TTS)
            </label>
            <select
              id="sb-voice"
              name="voice"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            >
              {voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="sb-tempo" className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Tốc độ đọc
                </label>
                <span className="text-xs font-mono font-bold text-amber-600 dark:text-amber-400">
                  {tempo.toFixed(2)}x
                </span>
              </div>
              <input
                id="sb-tempo"
                name="tempo"
                type="range"
                min="0.75"
                max="1.35"
                step="0.01"
                value={tempo}
                onChange={(e) => setTempo(parseFloat(e.target.value))}
                className="w-full accent-amber-400 mt-1.5 cursor-pointer"
              />
            </div>

            <div>
              <label htmlFor="sb-engine" className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">
                Engine TTS
              </label>
              <select
                id="sb-engine"
                name="engine"
                value={engine}
                onChange={(e) => setEngine(e.target.value)}
                className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
              >
                <option value="vieneu">VieNeu 48kHz</option>
                <option value="auto">Auto</option>
                <option value="gtts">gTTS</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="sb-tag" className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">
              Nhãn kênh trên video
            </label>
            <input
              id="sb-tag"
              name="channel_tag"
              value={channelTag}
              onChange={(e) => setChannelTag(e.target.value)}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            />
          </div>

          <div>
            <label htmlFor="sb-desc" className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">
              Mô tả ngắn
            </label>
            <input
              id="sb-desc"
              name="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            />
          </div>
        </div>

        {/* Publish Bar */}
        <div className="pt-3 border-t border-slate-200/80 dark:border-[#1E2F29] flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <select
              id="sb-privacy"
              name="privacy"
              aria-label="Chế độ hiển thị YouTube"
              value={privacy}
              onChange={(e) => setPrivacy(e.target.value as "public" | "unlisted" | "private")}
              className="rounded-xl bg-slate-100 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-2.5 py-1.5 text-xs font-medium"
            >
              <option value="public">YouTube: Public</option>
              <option value="unlisted">YouTube: Unlisted</option>
              <option value="private">YouTube: Private</option>
            </select>

            <label htmlFor="sb-kids" className="inline-flex items-center gap-1.5 cursor-pointer text-slate-600 dark:text-slate-300">
              <input
                id="sb-kids"
                name="made_for_kids"
                type="checkbox"
                checked={madeForKids}
                onChange={(e) => setMadeForKids(e.target.checked)}
                className="accent-amber-400"
              />
              Made for Kids
            </label>

            <label htmlFor="sb-dryrun" className="inline-flex items-center gap-1.5 cursor-pointer text-slate-600 dark:text-slate-300">
              <input
                id="sb-dryrun"
                name="dry_run"
                type="checkbox"
                checked={dryRun}
                onChange={(e) => setDryRun(e.target.checked)}
                className="accent-amber-400"
              />
              Chạy thử (dry-run)
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onPublish("youtube", { privacy, madeForKids, dryRun })}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-rose-600 text-white hover:bg-rose-500 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5 shrink-0" /> Đăng YouTube Shorts
            </button>
            <button
              type="button"
              onClick={() => onPublish("tiktok", { privacy, madeForKids, dryRun })}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-sky-600 text-white hover:bg-sky-500 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5 shrink-0" /> Đẩy Nháp TikTok
            </button>
          </div>
        </div>
      </div>

      {/* Split Scene Timeline + Live 9:16 Phone Preview */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <div className="xl:col-span-8 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Timeline cảnh ({scenes.length})
            </h3>
            <button
              type="button"
              onClick={addScene}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold bg-amber-500/15 text-amber-700 dark:text-amber-300 hover:bg-amber-500/25 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5 shrink-0" /> Thêm cảnh
            </button>
          </div>

          <div className="space-y-3">
            {scenes.map((sc, idx) => {
              const isSelected = idx === activeSceneIdx;
              const wc = sc.narration.trim() ? sc.narration.trim().split(/\s+/).length : 0;
              return (
                <div
                  key={sc.id ?? `${episode.slug}-new-${sc.position}`}
                  onClick={() => setActiveSceneIdx(idx)}
                  onFocusCapture={() => setActiveSceneIdx(idx)}
                  className={`rounded-2xl bg-white dark:bg-[#101916] border p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] space-y-2.5 transition cursor-pointer ${
                    isSelected
                      ? "border-amber-400 ring-1 ring-amber-400/40"
                      : "border-slate-200/80 dark:border-[#1E2F29] hover:border-slate-300 dark:hover:border-emerald-700"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`w-7 h-7 rounded-lg font-bold text-xs grid place-items-center shrink-0 ${
                          isSelected
                            ? "bg-amber-400 text-slate-950"
                            : "bg-slate-100 dark:bg-[#16231F] text-slate-600 dark:text-slate-300"
                        }`}
                      >
                        {idx + 1}
                      </span>
                      <input
                        id={`sc-label-${idx}`}
                        name={`scene_label_${idx}`}
                        aria-label={`Nhãn cảnh ${idx + 1}`}
                        value={sc.label}
                        onChange={(e) => updateScene(idx, { label: e.target.value })}
                        placeholder="Nhãn / Sticker cảnh"
                        className="rounded-lg bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-2.5 py-1 text-xs font-semibold w-40 sm:w-56"
                      />
                      <span className="hidden sm:inline text-[11px] font-mono text-slate-400 shrink-0">
                        {wc} từ · ~{Math.max(2, Math.round(wc / 2.6))}s
                      </span>
                    </div>

                    <div className="flex items-center gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        onClick={() => moveScene(idx, -1)}
                        disabled={idx === 0}
                        className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-[#16231F] disabled:opacity-30 cursor-pointer"
                        aria-label={`Đưa cảnh ${idx + 1} lên trên`}
                        title="Lên trên"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveScene(idx, 1)}
                        disabled={idx === scenes.length - 1}
                        className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-[#16231F] disabled:opacity-30 cursor-pointer"
                        aria-label={`Đưa cảnh ${idx + 1} xuống dưới`}
                        title="Xuống dưới"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => removeScene(idx)}
                        disabled={scenes.length <= 1}
                        className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500/10 disabled:opacity-30 cursor-pointer"
                        aria-label={`Xóa cảnh ${idx + 1}`}
                        title="Xóa cảnh"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  {episode.channel_type === "kids" ? (
                    <input
                      id={`sc-img-${idx}`}
                      name={`scene_image_${idx}`}
                      aria-label={`Đường dẫn ảnh cảnh ${idx + 1}`}
                      value={sc.image_path}
                      onChange={(e) => updateScene(idx, { image_path: e.target.value })}
                      placeholder="assets/kids_epXX/scene_01.png"
                      className="w-full rounded-lg bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-2.5 py-1.5 text-xs font-mono"
                    />
                  ) : (
                    <input
                      id={`sc-head-${idx}`}
                      name={`scene_headline_${idx}`}
                      aria-label={`Tiêu đề slide cảnh ${idx + 1}`}
                      value={sc.headline}
                      onChange={(e) => updateScene(idx, { headline: e.target.value })}
                      placeholder="Tiêu đề chính của slide"
                      className="w-full rounded-lg bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-2.5 py-1.5 text-xs font-semibold"
                    />
                  )}

                  <textarea
                    id={`sc-nar-${idx}`}
                    name={`scene_narration_${idx}`}
                    aria-label={`Lời thoại cảnh ${idx + 1}`}
                    rows={2}
                    value={sc.narration}
                    onChange={(e) => updateScene(idx, { narration: e.target.value })}
                    placeholder="Lời thoại đọc TTS..."
                    className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3 py-2 text-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-amber-400/60"
                  />
                </div>
              );
            })}
          </div>
        </div>

        {/* Sticky Live 9:16 Phone Preview */}
        <div className="xl:col-span-4 xl:sticky xl:top-24">
          <PhonePreview
            slug={episode.slug}
            channelType={episode.channel_type}
            channelTag={channelTag}
            scene={scenes[activeSceneIdx]}
            sceneIndex={activeSceneIdx}
            totalScenes={scenes.length}
            hasRenderedVideo={Boolean(episode.output_mp4)}
          />
        </div>
      </div>

      <ConfirmDialog
        open={confirmDeleteOpen}
        danger
        title={`Xóa tập "${episode.slug}"?`}
        description="Hành động này sẽ xóa toàn bộ cảnh, lịch sử job và bản ghi xuất bản của tập khỏi SQLite."
        confirmLabel="Xóa hoàn toàn"
        onCancel={() => setConfirmDeleteOpen(false)}
        onConfirm={async () => {
          setConfirmDeleteOpen(false);
          await onDelete();
        }}
      />
    </div>
  );
}
