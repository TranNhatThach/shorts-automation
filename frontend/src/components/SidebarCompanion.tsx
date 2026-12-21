import { Activity, CheckCircle2, HardDrive, Sparkles, Terminal, Trash2, XCircle } from "lucide-react";
import type { JobDTO, SystemStatus } from "../lib/api";

interface Props {
  status: SystemStatus | null;
  jobs: JobDTO[];
  onCleanup: (deletePublishedMp4s: boolean) => Promise<void>;
}

export function SidebarCompanion({ status, jobs, onCleanup }: Props) {
  const running = jobs.some((j) => j.status === "running" || j.status === "queued");

  return (
    <aside className="space-y-4">
      {/* System Pulse Card */}
      <div className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-5 shadow-[0_4px_24px_rgba(0,0,0,0.04)] space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Activity className="w-4 h-4 text-amber-500" /> Nhịp đập hệ thống
          </h2>
          <span
            className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
              running ? "bg-amber-400/20 text-amber-600 dark:text-amber-300" : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
            }`}
          >
            {running ? "Đang chạy…" : "Sẵn sàng"}
          </span>
        </div>

        {!status ? (
          <div className="text-xs text-slate-400 animate-pulse">Đang tải thông số…</div>
        ) : (
          <div className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between rounded-2xl bg-slate-50/90 dark:bg-[#081d18] px-3.5 py-2.5">
              <span className="text-slate-600 dark:text-emerald-200/80">YouTube Shorts</span>
              <span className="inline-flex items-center gap-1.5 font-semibold text-xs">
                {status.youtube.token_ready ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : (
                  <XCircle className="w-4 h-4 text-rose-500" />
                )}
                {status.counts.youtube_published} đã đăng
              </span>
            </div>

            <div className="flex items-center justify-between rounded-2xl bg-slate-50/90 dark:bg-[#081d18] px-3.5 py-2.5">
              <span className="text-slate-600 dark:text-emerald-200/80">TikTok Inbox</span>
              <span className="inline-flex items-center gap-1.5 font-semibold text-xs">
                {status.tiktok.token_ready ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : (
                  <XCircle className="w-4 h-4 text-rose-500" />
                )}
                {status.counts.tiktok_published} bản nháp
              </span>
            </div>

            <div className="flex items-center justify-between rounded-2xl bg-slate-50/90 dark:bg-[#081d18] px-3.5 py-2.5">
              <span className="inline-flex items-center gap-1.5 text-slate-600 dark:text-emerald-200/80">
                <HardDrive className="w-4 h-4" /> Ổ cứng
              </span>
              <span className="font-mono text-xs font-semibold">
                D: {status.storage.workspace_free_gb ?? "?"}GB · C: {status.storage.system_free_gb ?? "?"}GB
              </span>
            </div>

            <div className="flex items-center justify-between rounded-2xl bg-slate-50/90 dark:bg-[#081d18] px-3.5 py-2.5">
              <span className="inline-flex items-center gap-1.5 text-slate-600 dark:text-emerald-200/80">
                <Sparkles className="w-4 h-4" /> Thư viện MP4
              </span>
              <span className="font-semibold text-xs">
                {status.storage.rendered_mp4_count} file ({status.storage.output_mb} MB)
              </span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2 pt-1">
          <button
            type="button"
            onClick={() => onCleanup(false)}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-100 dark:bg-[#13382f] hover:opacity-90 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Dọn tạm
          </button>
          <button
            type="button"
            onClick={() => onCleanup(true)}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-amber-400/20 text-amber-800 dark:text-amber-300 hover:bg-amber-400/30 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Xóa MP4 đã đăng
          </button>
        </div>
      </div>

      {/* Persistent Live Job Console */}
      <div className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-5 shadow-[0_4px_24px_rgba(0,0,0,0.04)] space-y-3">
        <h2 className="text-sm font-bold flex items-center gap-2">
          <Terminal className="w-4 h-4 text-amber-500" /> Nhật ký tiến trình (SQLite)
        </h2>

        {!jobs.length ? (
          <div className="rounded-2xl border border-dashed border-slate-200 dark:border-emerald-800/70 p-5 text-center text-xs text-slate-500 dark:text-emerald-200/70">
            Chưa có tiến trình nào. Bấm <strong>Render MP4</strong> hoặc <strong>Đăng</strong> để theo dõi log trực tiếp tại đây.
          </div>
        ) : (
          <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
            {jobs.slice(0, 8).map((j) => (
              <div
                key={j.id}
                className="rounded-2xl bg-slate-50/90 dark:bg-[#081d18] border border-slate-200/70 dark:border-emerald-900/70 p-3 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold truncate">{j.label}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold shrink-0 ${
                      j.status === "done"
                        ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                        : j.status === "failed"
                          ? "bg-rose-500/15 text-rose-600 dark:text-rose-300"
                          : "bg-amber-400/20 text-amber-700 dark:text-amber-300"
                    }`}
                  >
                    {j.status}
                  </span>
                </div>
                {j.log_text && (
                  <pre className="text-[11px] font-mono bg-slate-900 text-emerald-100 rounded-xl p-2.5 max-h-28 overflow-auto whitespace-pre-wrap break-words">
                    {j.log_text}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
