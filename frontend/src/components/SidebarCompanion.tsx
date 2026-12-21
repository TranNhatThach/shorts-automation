import { Activity, Check, Copy, HardDrive, Terminal, Trash2 } from "lucide-react";
import { useState } from "react";
import type { JobDTO, SystemStatus } from "../lib/api";
import { ConfirmDialog } from "./ConfirmDialog";

interface Props {
  status: SystemStatus | null;
  jobs: JobDTO[];
  onCleanup: (deletePublishedMp4s: boolean) => Promise<void>;
}

export function SidebarCompanion({ status, jobs, onCleanup }: Props) {
  const [logFilter, setLogFilter] = useState<"all" | "active" | "failed">("all");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [confirmCleanupOpen, setConfirmCleanupOpen] = useState(false);

  const running = jobs.some((j) => j.status === "running" || j.status === "queued");
  const filteredJobs = jobs.filter((j) => {
    if (logFilter === "active") return j.status === "running" || j.status === "queued";
    if (logFilter === "failed") return j.status === "failed";
    return true;
  });

  const copyLog = (id: string, text: string) => {
    navigator.clipboard?.writeText(text).then(() => {
      setCopiedId(id);
      setTimeout(() => setCopiedId((cur) => (cur === id ? null : cur)), 1500);
    }).catch(() => {});
  };

  return (
    <aside className="space-y-4 lg:sticky lg:top-24">
      {/* System Pulse Card */}
      <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)] space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Activity className="w-4 h-4 text-amber-500" /> Nhịp đập hệ thống
          </h2>
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
              running
                ? "bg-amber-400/20 text-amber-700 dark:text-amber-300"
                : "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
            }`}
          >
            <span className={`w-1.5 h-1.5 rounded-full ${running ? "bg-amber-400 animate-pulse" : "bg-emerald-400"}`} />
            {running ? "Đang chạy…" : "Sẵn sàng"}
          </span>
        </div>

        {!status ? (
          <div className="text-xs text-slate-400 animate-pulse">Đang tải thông số…</div>
        ) : (
          <div className="space-y-2.5 text-xs">
            <div className="rounded-2xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200/60 dark:border-[#1E2F29] p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-300 font-medium">
                  <HardDrive className="w-3.5 h-3.5 text-emerald-500" /> Dung lượng trống
                </span>
                <span className="font-mono font-semibold text-slate-700 dark:text-slate-200">
                  {status.storage.workspace_free_gb ?? "?"} GB (Workspace)
                </span>
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                <span>Hệ thống: {status.storage.system_free_gb ?? "?"} GB</span>
                <span>Output: {status.storage.output_mb} MB</span>
              </div>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => onCleanup(false)}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-100 dark:bg-[#16231F] hover:opacity-90 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Dọn tạm
          </button>
          <button
            type="button"
            onClick={() => setConfirmCleanupOpen(true)}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-amber-500/15 text-amber-800 dark:text-amber-300 hover:bg-amber-500/25 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Xóa MP4 đã đăng
          </button>
        </div>
      </div>

      {/* Persistent Live Job Console */}
      <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)] space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Terminal className="w-4 h-4 text-amber-500" /> Nhật ký tiến trình
          </h2>
          <div className="inline-flex rounded-lg bg-slate-100 dark:bg-[#0A1310] p-0.5 text-[10px] font-bold">
            {(["all", "active", "failed"] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setLogFilter(f)}
                className={`px-2 py-0.5 rounded-md cursor-pointer ${
                  logFilter === f
                    ? "bg-white dark:bg-[#16231F] text-slate-900 dark:text-amber-300 shadow-xs"
                    : "text-slate-500"
                }`}
              >
                {f === "all" ? "Tất cả" : f === "active" ? "Chạy" : "Lỗi"}
              </button>
            ))}
          </div>
        </div>

        {!filteredJobs.length ? (
          <div className="rounded-2xl border border-dashed border-slate-200 dark:border-[#1E2F29] p-5 text-center text-xs text-slate-500 dark:text-slate-400">
            {logFilter === "all"
              ? "Chưa có tiến trình nào. Bấm Render MP4 hoặc Đăng để theo dõi log tại đây."
              : "Không có tiến trình nào khớp bộ lọc."}
          </div>
        ) : (
          <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
            {filteredJobs.slice(0, 8).map((j) => (
              <div
                key={j.id}
                className="rounded-2xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200/70 dark:border-[#1E2F29] p-3 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold truncate">{j.label}</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {j.log_text && (
                      <button
                        type="button"
                        onClick={() => copyLog(j.id, j.log_text)}
                        aria-label="Sao chép log"
                        title="Sao chép log"
                        className="p-1 rounded-md text-slate-400 hover:text-amber-400 cursor-pointer"
                      >
                        {copiedId === j.id ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                      </button>
                    )}
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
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
                </div>
                {j.log_text && (
                  <pre className="text-[11px] font-mono bg-[#060B09] text-emerald-100 rounded-xl p-2.5 max-h-28 overflow-auto whitespace-pre-wrap break-words border border-[#1E2F29]">
                    {j.log_text}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmCleanupOpen}
        danger
        title="Xóa các MP4 đã đăng?"
        description="Hệ thống sẽ xóa file .mp4, .srt và ảnh preview của những tập có trạng thái published để giải phóng dung lượng ổ cứng."
        confirmLabel="Xóa để dọn ổ"
        onCancel={() => setConfirmCleanupOpen(false)}
        onConfirm={async () => {
          setConfirmCleanupOpen(false);
          await onCleanup(true);
        }}
      />
    </aside>
  );
}
