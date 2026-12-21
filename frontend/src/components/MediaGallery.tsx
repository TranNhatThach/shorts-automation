import { Trash2 } from "lucide-react";
import type { OutputMedia } from "../lib/api";

interface Props {
  outputs: OutputMedia[];
  onDelete: (filename: string) => Promise<void>;
}

export function MediaGallery({ outputs, onDelete }: Props) {
  if (!outputs.length) {
    return (
      <div className="rounded-3xl border border-dashed border-slate-300 dark:border-emerald-800/80 p-10 text-center text-sm text-slate-500 dark:text-emerald-200/70">
        Chưa có file <code>.mp4</code> nào trong thư mục <code>output/</code>. Chọn một tập rồi bấm <strong>Render MP4</strong>.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      {outputs.map((v) => (
        <div
          key={v.filename}
          className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-4 shadow-[0_4px_20px_rgba(0,0,0,0.04)] flex flex-col gap-3"
        >
          <video
            controls
            preload="metadata"
            src={v.video_url}
            poster={v.preview_url ?? undefined}
            className="w-full max-h-80 rounded-2xl bg-black"
          />
          <div className="flex items-center justify-between gap-2">
            <div className="truncate">
              <div className="font-semibold text-sm truncate" title={v.filename}>
                {v.filename}
              </div>
              <div className="text-xs text-slate-500 dark:text-emerald-200/70">{v.size_mb} MB</div>
            </div>
            <button
              type="button"
              onClick={() => onDelete(v.filename)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-rose-600 dark:text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 shrink-0 cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" /> Xóa
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
