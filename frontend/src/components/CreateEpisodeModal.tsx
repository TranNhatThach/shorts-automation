import { X } from "lucide-react";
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
      setError("Mã tập chỉ được chứa chữ, số, dấu gạch dưới (_) hoặc gạch ngang (-).");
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
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-ep-title"
      onClick={onClose}
    >
      <form
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-lg bg-white dark:bg-[#111113] border border-zinc-200 dark:border-white/[0.1] animate-modal-in overflow-hidden"
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-zinc-200 dark:border-white/[0.08]">
          <h2 id="create-ep-title" className="text-sm font-semibold tracking-tight">
            Tạo tập mới
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="p-1 rounded-md text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {/* Channel segmented picker */}
          <div>
            <span className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500 mb-1.5">
              Định dạng kênh
            </span>
            <div className="grid grid-cols-2 gap-1.5 p-1 rounded-md bg-zinc-100 dark:bg-[#18181B] border border-zinc-200/80 dark:border-white/[0.06]">
              <button
                type="button"
                aria-pressed={channelType === "kids"}
                onClick={() => {
                  setChannelType("kids");
                  if (voices.includes("Trúc Ly")) setVoice("Trúc Ly");
                }}
                className={`py-1.5 px-2 rounded text-xs font-medium transition cursor-pointer ${
                  channelType === "kids"
                    ? "bg-white dark:bg-[#27272A] text-zinc-950 dark:text-zinc-100"
                    : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
                }`}
              >
                Hoạt hình (YT)
              </button>
              <button
                type="button"
                aria-pressed={channelType === "tech"}
                onClick={() => {
                  setChannelType("tech");
                  if (voices.includes("Hải Đăng")) setVoice("Hải Đăng");
                }}
                className={`py-1.5 px-2 rounded text-xs font-medium transition cursor-pointer ${
                  channelType === "tech"
                    ? "bg-white dark:bg-[#27272A] text-zinc-950 dark:text-zinc-100"
                    : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
                }`}
              >
                AI & Game (TikTok)
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="create-ep-slug" className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500 mb-1.5">
              Mã tập (slug)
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
              placeholder={channelType === "kids" ? "kids_ep08_ca_voi" : "w2d1_ai_tools"}
              className="w-full rounded-md bg-zinc-50 dark:bg-[#0A0A0B] border border-zinc-200 dark:border-white/[0.1] px-3 py-2 text-xs font-mono focus:outline-none focus:ring-1 focus:ring-amber-500 focus:border-amber-500"
            />
          </div>

          <div>
            <label htmlFor="create-ep-title" className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500 mb-1.5">
              Tiêu đề
            </label>
            <input
              id="create-ep-title"
              name="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Để trống sẽ tự điền mẫu..."
              className="w-full rounded-md bg-zinc-50 dark:bg-[#0A0A0B] border border-zinc-200 dark:border-white/[0.1] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-amber-500 focus:border-amber-500"
            />
          </div>

          <div>
            <label htmlFor="create-ep-voice" className="block text-[11px] font-medium uppercase tracking-wider text-zinc-500 mb-1.5">
              Giọng đọc
            </label>
            <select
              id="create-ep-voice"
              name="voice"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              className="w-full rounded-md bg-zinc-50 dark:bg-[#0A0A0B] border border-zinc-200 dark:border-white/[0.1] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-amber-500 focus:border-amber-500"
            >
              {voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </div>

          {error && (
            <div className="rounded-md bg-red-500/10 border border-red-500/25 text-red-600 dark:text-red-400 px-3 py-2 text-xs">
              {error}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 px-5 py-3 border-t border-zinc-200 dark:border-white/[0.08] bg-zinc-50/70 dark:bg-[#0E0E10]">
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1.5 rounded-md text-xs font-medium border border-zinc-200 dark:border-white/[0.1] text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-white/[0.05] cursor-pointer"
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={submitting || !trimmedSlug}
            className="px-3.5 py-1.5 rounded-md text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950 hover:opacity-90 disabled:opacity-40 cursor-pointer"
          >
            {submitting ? "Đang tạo…" : "Tạo tập"}
          </button>
        </div>
      </form>
    </div>
  );
}
