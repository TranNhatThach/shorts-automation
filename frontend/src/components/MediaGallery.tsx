import { Maximize2, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { OutputMedia } from "../lib/api";
import { ConfirmDialog } from "./ConfirmDialog";

interface Props {
  outputs: OutputMedia[];
  onDelete: (filename: string) => Promise<void>;
}

export function MediaGallery({ outputs, onDelete }: Props) {
  const [lightbox, setLightbox] = useState<OutputMedia | null>(null);
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);

  useEffect(() => {
    if (!lightbox) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLightbox(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lightbox]);

  if (!outputs.length) {
    return (
      <div className="rounded-3xl border border-dashed border-slate-300 dark:border-[#1E2F29] bg-white/50 dark:bg-[#101916]/60 p-12 text-center text-sm text-slate-500 dark:text-slate-400">
        Chưa có file <code className="font-mono">.mp4</code> nào trong thư mục <code className="font-mono">output/</code>.
        Chọn một tập rồi bấm <strong>Render MP4</strong>.
      </div>
    );
  }

  return (
    <>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 animate-fade-up">
        {outputs.map((v) => (
          <article
            key={v.filename}
            className="group rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] hover:border-amber-400/70 p-3 shadow-[0_2px_16px_rgba(0,0,0,0.04)] flex flex-col gap-3 transition"
          >
            <div className="relative aspect-[9/16] w-full rounded-2xl overflow-hidden bg-black">
              <video
                controls
                preload="metadata"
                src={v.video_url}
                poster={v.preview_url ?? undefined}
                className="w-full h-full object-cover bg-black"
              />
              <button
                type="button"
                onClick={() => setLightbox(v)}
                aria-label={`Phóng to ${v.filename}`}
                title="Xem toàn màn hình"
                className="absolute top-2.5 right-2.5 p-1.5 rounded-xl bg-black/55 text-white hover:bg-amber-400 hover:text-slate-950 backdrop-blur-sm transition cursor-pointer opacity-80 group-hover:opacity-100"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="flex items-center justify-between gap-2 px-1">
              <div className="min-w-0">
                <div className="font-semibold text-xs truncate font-mono" title={v.filename}>
                  {v.filename}
                </div>
                <div className="text-[11px] font-mono text-slate-500 dark:text-slate-400">{v.size_mb} MB</div>
              </div>
              <button
                type="button"
                onClick={() => setPendingDelete(v.filename)}
                aria-label={`Xóa ${v.filename}`}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-rose-600 dark:text-rose-400 bg-rose-500/10 hover:bg-rose-500/20 shrink-0 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </article>
        ))}
      </div>

      {/* Video Lightbox Modal */}
      {lightbox && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={`Trình phát ${lightbox.filename}`}
          onClick={() => setLightbox(null)}
        >
          <div
            className="relative w-full max-w-sm rounded-3xl bg-[#101916] border border-[#1E2F29] p-3 shadow-2xl space-y-2 animate-fade-up"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-1">
              <span className="text-xs font-mono text-slate-200 truncate">{lightbox.filename}</span>
              <button
                type="button"
                onClick={() => setLightbox(null)}
                aria-label="Đóng trình phát"
                className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <video
              controls
              autoPlay
              src={lightbox.video_url}
              className="w-full aspect-[9/16] rounded-2xl bg-black"
            />
          </div>
        </div>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        danger
        title="Xóa file video đã render?"
        description={`File "${pendingDelete ?? ""}" cùng file phụ đề .srt và ảnh preview liên quan sẽ bị xóa khỏi output/.`}
        confirmLabel="Xóa file"
        onCancel={() => setPendingDelete(null)}
        onConfirm={async () => {
          const target = pendingDelete;
          setPendingDelete(null);
          if (target) await onDelete(target);
        }}
      />
    </>
  );
}
