import { CheckCircle2, Film, HardDrive, Layers, Send, XCircle } from "lucide-react";
import type { SystemStatus } from "../lib/api";

interface Props {
  status: SystemStatus | null;
}

export function KpiRibbon({ status }: Props) {
  const total = status?.counts.episodes_total ?? 0;
  const kids = status?.counts.kids_total ?? 0;
  const tech = status?.counts.tech_total ?? 0;
  const ytPub = status?.counts.youtube_published ?? 0;
  const tkPub = status?.counts.tiktok_published ?? 0;
  const mp4Count = status?.storage.rendered_mp4_count ?? 0;
  const outMb = status?.storage.output_mb ?? 0;
  const freeGb = status?.storage.workspace_free_gb;

  return (
    <section
      aria-label="Chỉ số tổng quan hệ thống"
      className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4"
    >
      {/* Total Episodes */}
      <div className="rounded-2xl bg-white/95 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] flex flex-col justify-between gap-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Tổng kịch bản</span>
          <span className="w-7 h-7 rounded-xl bg-amber-500/15 text-amber-600 dark:text-amber-400 grid place-items-center shrink-0">
            <Layers className="w-3.5 h-3.5" />
          </span>
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-2xl font-extrabold font-mono tracking-tight">{total}</span>
          <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
            {kids} Kids · {tech} Tech
          </span>
        </div>
      </div>

      {/* YouTube Shorts */}
      <div className="rounded-2xl bg-white/95 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] flex flex-col justify-between gap-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">YouTube Shorts</span>
          <span className="w-7 h-7 rounded-xl bg-rose-500/15 text-rose-600 dark:text-rose-400 grid place-items-center shrink-0">
            <Send className="w-3.5 h-3.5" />
          </span>
        </div>
        <div className="flex items-center justify-between gap-2">
          <span className="text-2xl font-extrabold font-mono tracking-tight">{ytPub}</span>
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold ${
              status?.youtube.token_ready
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "bg-rose-500/15 text-rose-600 dark:text-rose-300"
            }`}
          >
            {status?.youtube.token_ready ? (
              <CheckCircle2 className="w-3 h-3" />
            ) : (
              <XCircle className="w-3 h-3" />
            )}
            {status?.youtube.token_ready ? "Sẵn sàng" : "Chưa nối"}
          </span>
        </div>
      </div>

      {/* TikTok Inbox */}
      <div className="rounded-2xl bg-white/95 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] flex flex-col justify-between gap-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">TikTok Inbox</span>
          <span className="w-7 h-7 rounded-xl bg-sky-500/15 text-sky-600 dark:text-sky-400 grid place-items-center shrink-0">
            <Film className="w-3.5 h-3.5" />
          </span>
        </div>
        <div className="flex items-center justify-between gap-2">
          <span className="text-2xl font-extrabold font-mono tracking-tight">{tkPub}</span>
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold ${
              status?.tiktok.token_ready
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "bg-rose-500/15 text-rose-600 dark:text-rose-300"
            }`}
          >
            {status?.tiktok.token_ready ? (
              <CheckCircle2 className="w-3 h-3" />
            ) : (
              <XCircle className="w-3 h-3" />
            )}
            {status?.tiktok.token_ready ? "Sẵn sàng" : "Chưa nối"}
          </span>
        </div>
      </div>

      {/* Storage & MP4s */}
      <div className="rounded-2xl bg-white/95 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_12px_rgba(0,0,0,0.03)] flex flex-col justify-between gap-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Thư viện MP4</span>
          <span className="w-7 h-7 rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 grid place-items-center shrink-0">
            <HardDrive className="w-3.5 h-3.5" />
          </span>
        </div>
        <div className="flex items-baseline justify-between gap-2">
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-extrabold font-mono tracking-tight">{mp4Count}</span>
            <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">{outMb} MB</span>
          </div>
          {freeGb != null && (
            <span className="text-[11px] font-mono font-semibold text-emerald-600 dark:text-emerald-400">
              {freeGb} GB trống
            </span>
          )}
        </div>
      </div>
    </section>
  );
}
