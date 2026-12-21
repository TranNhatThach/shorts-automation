import { ArrowDown, ArrowUp, Film, Plus, Save, Send, Trash2 } from "lucide-react";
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
    <div className="flex flex-col xl:flex-row min-h-[calc(100vh-48px)]">
      {/* Center Pane: Descript-style flat Script & Scene Document */}
      <div className="flex-1 min-w-0 divide-y divide-zinc-200 dark:divide-white/[0.08]">
        {/* Compact Action & Metadata Header */}
        <div className="px-5 py-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0 space-y-0.5">
              <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono text-zinc-500">
                <span className="inline-flex items-center gap-1.5">
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      episode.channel_type === "kids" ? "bg-sky-400" : "bg-amber-500"
                    }`}
                  />
                  {episode.channel_type === "kids" ? "KIDS" : "TECH"}
                </span>
                <span>·</span>
                <span className="truncate">{episode.slug}</span>
                <span>·</span>
                <span className="tabular-nums">{totalWords} từ</span>
                <span>·</span>
                <span className="tabular-nums">~{estSeconds}s</span>
              </div>
              <input
                id="sb-title"
                name="title"
                aria-label="Tiêu đề video"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full bg-transparent text-lg font-semibold tracking-tight text-zinc-950 dark:text-zinc-100 focus:outline-none focus:ring-0 border-b border-transparent focus:border-amber-500 pb-0.5"
              />
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium border border-zinc-200 dark:border-white/[0.12] bg-white dark:bg-[#111113] hover:bg-zinc-100 dark:hover:bg-white/[0.06] disabled:opacity-50 cursor-pointer"
              >
                <Save className="w-3.5 h-3.5" />
                {saving ? "Đang lưu…" : "Lưu"}
              </button>
              <button
                type="button"
                onClick={() => onRender(engine)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950 hover:opacity-90 cursor-pointer"
              >
                <Film className="w-3.5 h-3.5" />
                Render MP4
              </button>
              <button
                type="button"
                onClick={() => setConfirmDeleteOpen(true)}
                aria-label={`Xóa tập ${episode.slug}`}
                title="Xóa tập"
                className="p-1.5 rounded-md text-zinc-400 hover:text-red-500 hover:bg-red-500/10 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="sb-tag" className="block text-[10px] font-medium uppercase tracking-wider text-zinc-500 mb-1">
                Nhãn kênh trên video
              </label>
              <input
                id="sb-tag"
                name="channel_tag"
                value={channelTag}
                onChange={(e) => setChannelTag(e.target.value)}
                className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.08] px-2.5 py-1.5 text-xs focus:outline-none focus:border-amber-500"
              />
            </div>
            <div>
              <label htmlFor="sb-desc" className="block text-[10px] font-medium uppercase tracking-wider text-zinc-500 mb-1">
                Mô tả ngắn
              </label>
              <input
                id="sb-desc"
                name="description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.08] px-2.5 py-1.5 text-xs focus:outline-none focus:border-amber-500"
              />
            </div>
          </div>
        </div>

        {/* Script / Scene Rows Header */}
        <div className="px-5 py-2.5 flex items-center justify-between bg-zinc-50/70 dark:bg-white/[0.015]">
          <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Kịch bản ({scenes.length} cảnh)
          </span>
          <button
            type="button"
            onClick={addScene}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> Thêm cảnh
          </button>
        </div>

        {/* Flat Hairline-Divided Scene Rows */}
        <div className="divide-y divide-zinc-200 dark:divide-white/[0.06]">
          {scenes.map((sc, idx) => {
            const isSelected = idx === activeSceneIdx;
            const wc = sc.narration.trim() ? sc.narration.trim().split(/\s+/).length : 0;
            return (
              <div
                key={sc.id ?? `${episode.slug}-new-${sc.position}`}
                onClick={() => setActiveSceneIdx(idx)}
                onFocusCapture={() => setActiveSceneIdx(idx)}
                className={`px-5 py-4 transition space-y-2.5 border-l-2 ${
                  isSelected
                    ? "border-l-amber-500 bg-zinc-100/60 dark:bg-white/[0.025]"
                    : "border-l-transparent hover:bg-zinc-50 dark:hover:bg-white/[0.015]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-[11px] font-mono tabular-nums text-zinc-400 w-6 shrink-0">
                      {String(idx + 1).padStart(2, "0")}
                    </span>
                    <input
                      id={`sc-label-${idx}`}
                      name={`scene_label_${idx}`}
                      aria-label={`Nhãn cảnh ${idx + 1}`}
                      value={sc.label}
                      onChange={(e) => updateScene(idx, { label: e.target.value })}
                      placeholder="Nhãn / Sticker"
                      className="rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.08] px-2 py-1 text-xs font-medium w-40 sm:w-52 focus:outline-none focus:border-amber-500"
                    />
                    <span className="hidden sm:inline text-[11px] font-mono tabular-nums text-zinc-500">
                      {wc} từ · ~{Math.max(2, Math.round(wc / 2.6))}s
                    </span>
                  </div>

                  <div className="flex items-center gap-0.5 shrink-0" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      onClick={() => moveScene(idx, -1)}
                      disabled={idx === 0}
                      aria-label={`Đưa cảnh ${idx + 1} lên trên`}
                      title="Lên"
                      className="p-1 rounded text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] disabled:opacity-25 cursor-pointer"
                    >
                      <ArrowUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => moveScene(idx, 1)}
                      disabled={idx === scenes.length - 1}
                      aria-label={`Đưa cảnh ${idx + 1} xuống dưới`}
                      title="Xuống"
                      className="p-1 rounded text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] disabled:opacity-25 cursor-pointer"
                    >
                      <ArrowDown className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeScene(idx)}
                      disabled={scenes.length <= 1}
                      aria-label={`Xóa cảnh ${idx + 1}`}
                      title="Xóa cảnh"
                      className="p-1 rounded text-zinc-400 hover:text-red-500 hover:bg-red-500/10 disabled:opacity-25 cursor-pointer"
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
                    className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.08] px-2.5 py-1.5 text-[11px] font-mono text-zinc-600 dark:text-zinc-400 focus:outline-none focus:border-amber-500"
                  />
                ) : (
                  <input
                    id={`sc-head-${idx}`}
                    name={`scene_headline_${idx}`}
                    aria-label={`Tiêu đề slide cảnh ${idx + 1}`}
                    value={sc.headline}
                    onChange={(e) => updateScene(idx, { headline: e.target.value })}
                    placeholder="Tiêu đề chính trên slide"
                    className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.08] px-2.5 py-1.5 text-xs font-medium focus:outline-none focus:border-amber-500"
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
                  className="w-full rounded-md bg-white dark:bg-[#0E0E10] border border-zinc-200 dark:border-white/[0.08] px-3 py-2 text-[13px] leading-relaxed focus:outline-none focus:border-amber-500"
                />
              </div>
            );
          })}
        </div>
      </div>

      {/* Contextual Right Inspector: Monitor 9:16 + Voice + Publish */}
      <aside className="w-full xl:w-[320px] shrink-0 border-t xl:border-t-0 xl:border-l border-zinc-200 dark:border-white/[0.08] bg-zinc-50/50 dark:bg-[#0E0E10] divide-y divide-zinc-200 dark:divide-white/[0.08]">
        <div className="p-4">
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

        {/* Voice & Audio Controls */}
        <div className="p-4 space-y-3">
          <span className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Giọng đọc & TTS
          </span>
          <div>
            <label htmlFor="sb-voice" className="block text-[11px] text-zinc-500 mb-1">
              Voice preset
            </label>
            <select
              id="sb-voice"
              name="voice"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.1] px-2.5 py-1.5 text-xs focus:outline-none focus:border-amber-500"
            >
              {voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label htmlFor="sb-tempo" className="text-[11px] text-zinc-500">
                Tốc độ đọc
              </label>
              <span className="text-[11px] font-mono tabular-nums text-zinc-900 dark:text-zinc-200">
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
              className="w-full accent-amber-500 cursor-pointer"
            />
          </div>

          <div>
            <label htmlFor="sb-engine" className="block text-[11px] text-zinc-500 mb-1">
              Engine
            </label>
            <select
              id="sb-engine"
              name="engine"
              value={engine}
              onChange={(e) => setEngine(e.target.value)}
              className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.1] px-2.5 py-1.5 text-xs focus:outline-none focus:border-amber-500"
            >
              <option value="vieneu">VieNeu-TTS (offline 48kHz)</option>
              <option value="auto">Auto</option>
              <option value="gtts">gTTS</option>
            </select>
          </div>
        </div>

        {/* Publish Controls */}
        <div className="p-4 space-y-3">
          <span className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Xuất bản
          </span>

          <select
            id="sb-privacy"
            name="privacy"
            aria-label="Chế độ hiển thị YouTube"
            value={privacy}
            onChange={(e) => setPrivacy(e.target.value as "public" | "unlisted" | "private")}
            className="w-full rounded-md bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.1] px-2.5 py-1.5 text-xs"
          >
            <option value="public">YouTube: Public</option>
            <option value="unlisted">YouTube: Unlisted</option>
            <option value="private">YouTube: Private</option>
          </select>

          <div className="flex flex-col gap-1.5 text-xs text-zinc-600 dark:text-zinc-400">
            <label htmlFor="sb-kids" className="inline-flex items-center gap-2 cursor-pointer">
              <input
                id="sb-kids"
                name="made_for_kids"
                type="checkbox"
                checked={madeForKids}
                onChange={(e) => setMadeForKids(e.target.checked)}
                className="accent-amber-500"
              />
              Made for Kids
            </label>
            <label htmlFor="sb-dryrun" className="inline-flex items-center gap-2 cursor-pointer">
              <input
                id="sb-dryrun"
                name="dry_run"
                type="checkbox"
                checked={dryRun}
                onChange={(e) => setDryRun(e.target.checked)}
                className="accent-amber-500"
              />
              Chạy thử (dry-run)
            </label>
          </div>

          <div className="space-y-1.5 pt-1">
            <button
              type="button"
              onClick={() => onPublish("youtube", { privacy, madeForKids, dryRun })}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-md text-xs font-medium border border-zinc-200 dark:border-white/[0.12] bg-white dark:bg-[#18181B] hover:border-amber-500/60 transition cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" /> Đăng YouTube Shorts
            </button>
            <button
              type="button"
              onClick={() => onPublish("tiktok", { privacy, madeForKids, dryRun })}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-md text-xs font-medium border border-zinc-200 dark:border-white/[0.12] bg-white dark:bg-[#18181B] hover:border-amber-500/60 transition cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" /> Đẩy Nháp TikTok
            </button>
          </div>
        </div>
      </aside>

      <ConfirmDialog
        open={confirmDeleteOpen}
        danger
        title={`Xóa tập "${episode.slug}"?`}
        description="Toàn bộ cảnh, lịch sử job và bản ghi xuất bản của tập sẽ bị xóa khỏi SQLite."
        confirmLabel="Xóa tập"
        onCancel={() => setConfirmDeleteOpen(false)}
        onConfirm={async () => {
          setConfirmDeleteOpen(false);
          await onDelete();
        }}
      />
    </div>
  );
}
