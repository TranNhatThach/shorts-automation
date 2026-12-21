import { Check, Copy, Terminal, Trash2 } from "lucide-react";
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
    navigator.clipboard
      ?.writeText(text)
      .then(() => {
        setCopiedId(id);
        setTimeout(() => setCopiedId((cur) => (cur === id ? null : cur)), 1500);
      })
      .catch(() => {});
  };

  return (
    <aside className="w-full lg:w-[320px] shrink-0 border-t lg:border-t-0 lg:border-l border-zinc-200 dark:border-white/[0.08] bg-zinc-50/50 dark:bg-[#0E0E10] flex flex-col divide-y divide-zinc-200 dark:divide-white/[0.08]">
      {/* Storage & Cleanup */}
      <div className="p-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Hệ thống
          </span>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-zinc-500">
            <span className={`w-1.5 h-1.5 rounded-full ${running ? "bg-amber-500 animate-pulse" : "bg-emerald-500"}`} />
            {running ? "running" : "idle"}
          </span>
        </div>

        {status && (
          <div className="space-y-1.5 text-xs font-mono tabular-nums text-zinc-600 dark:text-zinc-400">
            <div className="flex justify-between">
              <span className="font-sans text-zinc-500">Workspace trống</span>
              <span className="text-zinc-900 dark:text-zinc-200">{status.storage.workspace_free_gb ?? "?"} GB</span>
            </div>
            <div className="flex justify-between">
              <span className="font-sans text-zinc-500">Ổ hệ thống</span>
              <span>{status.storage.system_free_gb ?? "?"} GB</span>
            </div>
            <div className="flex justify-between">
              <span className="font-sans text-zinc-500">Thư viện output</span>
              <span>{status.storage.output_mb} MB</span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-1.5 pt-1">
          <button
            type="button"
            onClick={() => onCleanup(false)}
            className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-md text-[11px] font-medium border border-zinc-200 dark:border-white/[0.1] bg-white dark:bg-[#111113] hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
          >
            <Trash2 className="w-3 h-3" /> Dọn tạm
          </button>
          <button
            type="button"
            onClick={() => setConfirmCleanupOpen(true)}
            className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-md text-[11px] font-medium border border-zinc-200 dark:border-white/[0.1] bg-white dark:bg-[#111113] hover:border-amber-500/50 cursor-pointer"
          >
            <Trash2 className="w-3 h-3" /> Xóa đã đăng
          </button>
        </div>
      </div>

      {/* Live Job Console */}
      <div className="flex-1 flex flex-col min-h-0">
        <div className="px-4 py-2.5 flex items-center justify-between gap-2 border-b border-zinc-200 dark:border-white/[0.06]">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            <Terminal className="w-3 h-3" /> Activity
          </span>
          <div className="inline-flex rounded bg-zinc-200/70 dark:bg-white/[0.06] p-0.5 text-[10px] font-medium">
            {(["all", "active", "failed"] as const).map((f) => (
              <button
                key={f}
                type="button"
                aria-pressed={logFilter === f}
                onClick={() => setLogFilter(f)}
                className={`px-1.5 py-0.5 rounded transition cursor-pointer ${
                  logFilter === f
                    ? "bg-white dark:bg-zinc-800 text-zinc-950 dark:text-zinc-100"
                    : "text-zinc-500"
                }`}
              >
                {f === "all" ? "Tất cả" : f === "active" ? "Chạy" : "Lỗi"}
              </button>
            ))}
          </div>
        </div>

        {!filteredJobs.length ? (
          <div className="p-6 text-center text-xs text-zinc-500">
            Chưa có tiến trình nào.
          </div>
        ) : (
          <div className="divide-y divide-zinc-200 dark:divide-white/[0.06] overflow-y-auto max-h-[520px]">
            {filteredJobs.slice(0, 10).map((j) => (
              <div key={j.id} className="px-4 py-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium truncate text-zinc-900 dark:text-zinc-200">{j.label}</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {j.log_text && (
                      <button
                        type="button"
                        onClick={() => copyLog(j.id, j.log_text)}
                        aria-label="Sao chép log"
                        title="Sao chép log"
                        className="p-0.5 rounded text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
                      >
                        {copiedId === j.id ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
                      </button>
                    )}
                    <span
                      className={`text-[10px] font-mono uppercase ${
                        j.status === "done"
                          ? "text-emerald-600 dark:text-emerald-400"
                          : j.status === "failed"
                            ? "text-red-600 dark:text-red-400"
                            : "text-amber-600 dark:text-amber-400"
                      }`}
                    >
                      {j.status}
                    </span>
                  </div>
                </div>
                {j.log_text && (
                  <pre className="text-[10px] font-mono leading-relaxed bg-zinc-950 text-zinc-300 rounded-md p-2 max-h-24 overflow-auto whitespace-pre-wrap break-words border border-white/[0.06]">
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
        title="Xóa MP4 đã đăng?"
        description="Hệ thống sẽ xóa file .mp4, .srt và ảnh preview của các tập đã published để giải phóng ổ cứng."
        confirmLabel="Xóa"
        onCancel={() => setConfirmCleanupOpen(false)}
        onConfirm={async () => {
          setConfirmCleanupOpen(false);
          await onCleanup(true);
        }}
      />
    </aside>
  );
}
