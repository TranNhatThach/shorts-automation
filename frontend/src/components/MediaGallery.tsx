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
      <div className="p-12 text-center text-[13px] text-zinc-500">
        Chưa có file <code className="font-mono text-zinc-400">.mp4</code> nào trong <code className="font-mono text-zinc-400">output/</code>. Chọn một tập và bấm <strong>Render MP4</strong>.
      </div>
    );
  }

  return (
    <div className="p-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {outputs.map((v) => (
          <article
            key={v.filename}
            className="group rounded-lg border border-zinc-200 dark:border-white/[0.08] bg-white dark:bg-[#111113] overflow-hidden flex flex-col"
          >
            <div className="relative aspect-[9/16] w-full bg-black border-b border-zinc-200 dark:border-white/[0.08]">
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
                title="Phóng to"
                className="absolute top-2 right-2 p-1.5 rounded-md bg-black/70 text-zinc-200 border border-white/10 hover:text-white hover:bg-black transition cursor-pointer opacity-0 group-hover:opacity-100 focus:opacity-100"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="px-3 py-2.5 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="font-mono text-xs font-medium truncate text-zinc-900 dark:text-zinc-200" title={v.filename}>
                  {v.filename}
                </div>
                <div className="text-[11px] font-mono tabular-nums text-zinc-500">{v.size_mb} MB</div>
              </div>
              <button
                type="button"
                onClick={() => setPendingDelete(v.filename)}
                aria-label={`Xóa ${v.filename}`}
                title="Xóa file"
                className="p-1.5 rounded-md text-zinc-400 hover:text-red-500 hover:bg-red-500/10 shrink-0 transition cursor-pointer"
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
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-label={`Trình phát ${lightbox.filename}`}
          onClick={() => setLightbox(null)}
        >
          <div
            className="w-full max-w-sm rounded-lg bg-[#111113] border border-white/[0.12] overflow-hidden animate-modal-in"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-3 py-2 border-b border-white/[0.08]">
              <span className="text-xs font-mono text-zinc-300 truncate">{lightbox.filename}</span>
              <button
                type="button"
                onClick={() => setLightbox(null)}
                aria-label="Đóng trình phát"
                className="p-1 rounded-md text-zinc-400 hover:text-white hover:bg-white/[0.08] cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
            <video controls autoPlay src={lightbox.video_url} className="w-full aspect-[9/16] bg-black" />
          </div>
        </div>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        danger
        title="Xóa file video?"
        description={`"${pendingDelete ?? ""}" cùng file .srt và ảnh preview liên quan sẽ bị xóa khỏi output/.`}
        confirmLabel="Xóa"
        onCancel={() => setPendingDelete(null)}
        onConfirm={async () => {
          const target = pendingDelete;
          setPendingDelete(null);
          if (target) await onDelete(target);
        }}
      />
    </div>
  );
}
