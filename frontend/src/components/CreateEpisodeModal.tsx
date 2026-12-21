import { Cpu, Plus, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";

const SAFE_SLUG_RE = /^[A-Za-z0-9_-]+$/;

interface Props {
  open: boolean;
  defaultChannel: "tech" | "kids";
  voices: string[];
  onClose: () => void;
  onCreate: (payload: {
    slug: string;
    channel_type: "tech" | "kids";
    title: string;
    voice: string;
  }) => Promise<void>;
}

export function CreateEpisodeModal({ open, defaultChannel, voices, onClose, onCreate }: Props) {
  const [channelType, setChannelType] = useState<"tech" | "kids">(defaultChannel);
  const [slug, setSlug] = useState("");
  const [title, setTitle] = useState("");
  const [voice, setVoice] = useState(defaultChannel === "kids" ? "Trúc Ly" : "Hải Đăng");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setChannelType(defaultChannel);
    setSlug("");
    setTitle("");
    setVoice(defaultChannel === "kids" ? "Trúc Ly" : "Hải Đăng");
    setError(null);
  }, [open, defaultChannel]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const trimmedSlug = slug.trim();
  const slugValid = trimmedSlug.length >= 2 && SAFE_SLUG_RE.test(trimmedSlug);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!slugValid) {
      setError("Mã tập chỉ được chứa chữ cái, số, dấu gạch dưới (_) hoặc gạch ngang (-).");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const defaultTitle =
        channelType === "kids"
          ? "Khám phá động vật mới #hoathinh #khampha"
          : "Chủ đề AI & Game mới #ai #github";
      await onCreate({
        slug: trimmedSlug,
        channel_type: channelType,
        title: title.trim() || defaultTitle,
        voice,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể tạo tập mới.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-ep-title"
      onClick={onClose}
    >
      <form
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg rounded-3xl bg-white dark:bg-[#101916] border border-slate-200 dark:border-[#1E2F29] shadow-2xl p-6 space-y-5 animate-fade-up"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="create-ep-title" className="text-lg font-extrabold tracking-tight">
              Tạo tập Shorts mới
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Chọn định dạng kênh để khởi tạo sẵn mẫu cảnh, nhãn và giọng đọc phù hợp.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại tạo tập"
            className="p-1.5 rounded-xl text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-[#16231F] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Channel Template Selector */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => {
              setChannelType("kids");
              if (voices.includes("Trúc Ly")) setVoice("Trúc Ly");
            }}
            className={`text-left rounded-2xl p-3.5 border transition cursor-pointer ${
              channelType === "kids"
                ? "border-sky-500 bg-sky-500/10 ring-1 ring-sky-500/40"
                : "border-slate-200 dark:border-[#1E2F29] bg-slate-50 dark:bg-[#0A1310] hover:border-slate-300 dark:hover:border-slate-600"
            }`}
          >
            <div className="flex items-center gap-2 font-bold text-sm text-sky-600 dark:text-sky-400">
              <Sparkles className="w-4 h-4 shrink-0" /> Hoạt hình 3D Kids
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Ưu tiên YouTube Shorts thiếu nhi, cảnh minh họa 9:16 + Made for Kids.
            </p>
          </button>

          <button
            type="button"
            onClick={() => {
              setChannelType("tech");
              if (voices.includes("Hải Đăng")) setVoice("Hải Đăng");
            }}
            className={`text-left rounded-2xl p-3.5 border transition cursor-pointer ${
              channelType === "tech"
                ? "border-amber-500 bg-amber-500/10 ring-1 ring-amber-500/40"
                : "border-slate-200 dark:border-[#1E2F29] bg-slate-50 dark:bg-[#0A1310] hover:border-slate-300 dark:hover:border-slate-600"
            }`}
          >
            <div className="flex items-center gap-2 font-bold text-sm text-amber-600 dark:text-amber-400">
              <Cpu className="w-4 h-4 shrink-0" /> AI & Game Tech
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Slide lưới công nghệ tối giản, nhịp nhanh, tối ưu cho TikTok & Reels.
            </p>
          </button>
        </div>

        <div className="space-y-3">
          <div>
            <label htmlFor="create-ep-slug" className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              Mã tập (slug) <span className="text-rose-500">*</span>
            </label>
            <input
              id="create-ep-slug"
              name="slug"
              autoFocus
              value={slug}
              onChange={(e) => {
                setSlug(e.target.value);
                setError(null);
              }}
              placeholder={channelType === "kids" ? "vd: kids_ep08_ca_voi" : "vd: w2d1_ai_tools"}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3.5 py-2.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            />
          </div>

          <div>
            <label htmlFor="create-ep-title" className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              Tiêu đề video (tùy chọn)
            </label>
            <input
              id="create-ep-title"
              name="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Để trống sẽ tự điền tiêu đề mẫu..."
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            />
          </div>

          <div>
            <label htmlFor="create-ep-voice" className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              Giọng đọc mặc định (VieNeu-TTS)
            </label>
            <select
              id="create-ep-voice"
              name="voice"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="w-full rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
            >
              {voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-300 px-3.5 py-2 text-xs font-medium">
            {error}
          </div>
        )}

        <div className="flex items-center justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-sm font-semibold bg-slate-100 dark:bg-[#16231F] text-slate-700 dark:text-slate-200 hover:opacity-90 cursor-pointer"
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={submitting || !trimmedSlug}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-bold bg-amber-400 text-slate-950 hover:bg-amber-300 disabled:opacity-50 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            {submitting ? "Đang tạo…" : "Tạo & Mở Storyboard"}
          </button>
        </div>
      </form>
    </div>
  );
}
