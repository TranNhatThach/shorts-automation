import { ChevronRight, Cpu, ExternalLink, Film, Layers, Menu, Play, Plus, RefreshCw, Search, Sparkles, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { CreateEpisodeModal } from "./components/CreateEpisodeModal";
import { MediaGallery } from "./components/MediaGallery";
import { SidebarCompanion } from "./components/SidebarCompanion";
import { StoryboardEditor } from "./components/StoryboardEditor";
import { ThemeToggle } from "./components/ThemeToggle";
import { api, type EpisodeDetail, type EpisodeSummary, type JobDTO, type OutputMedia, type SystemStatus } from "./lib/api";

const STATUS_CHIPS = ["all", "draft", "ready", "rendered", "published", "failed"] as const;

function safeExternalUrl(raw: string): string | null {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export function App() {
  const [view, setView] = useState<"episodes" | "editor" | "gallery">("episodes");
  const [channelFilter, setChannelFilter] = useState<"all" | "tech" | "kids">("all");
  const [statusFilter, setStatusFilter] = useState<(typeof STATUS_CHIPS)[number]>("all");
  const [search, setSearch] = useState("");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [episodes, setEpisodes] = useState<EpisodeSummary[]>([]);
  const [selected, setSelected] = useState<EpisodeDetail | null>(null);
  const [outputs, setOutputs] = useState<OutputMedia[]>([]);
  const [jobs, setJobs] = useState<JobDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const searchRef = useRef<HTMLInputElement>(null);
  const prevActiveCountRef = useRef(0);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg((cur) => (cur === msg ? null : cur)), 3200);
  }, []);

  const refreshAll = useCallback(async (): Promise<boolean> => {
    try {
      const [st, eps, outs, jbs] = await Promise.all([
        api.status(),
        api.episodes({ channel_type: channelFilter, q: search }),
        api.outputs(),
        api.jobs(),
      ]);
      setStatus(st);
      setEpisodes(eps);
      setOutputs(outs.outputs);
      setJobs(jbs);
      return true;
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Lỗi tải dữ liệu");
      return false;
    } finally {
      setLoading(false);
    }
  }, [channelFilter, search, showToast]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setView("episodes");
        setTimeout(() => searchRef.current?.focus(), 40);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    const id = setInterval(() => {
      if (document.hidden) return;
      api
        .jobs()
        .then((nextJobs) => {
          setJobs(nextJobs);
          const activeNow = nextJobs.filter((j) => j.status === "running" || j.status === "queued").length;
          if (prevActiveCountRef.current > 0 && activeNow < prevActiveCountRef.current) {
            refreshAll();
          }
          prevActiveCountRef.current = activeNow;
        })
        .catch(() => {});
    }, 3500);
    return () => clearInterval(id);
  }, [refreshAll]);

  const openEditor = async (slug: string) => {
    try {
      const detail = await api.episodeDetail(slug);
      setSelected(detail);
      setView("editor");
      setMobileNavOpen(false);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Không mở được tập");
    }
  };

  const handleCreateEpisode = async (payload: {
    slug: string;
    channel_type: "tech" | "kids";
    title: string;
    voice: string;
  }) => {
    const isKids = payload.channel_type === "kids";
    const created = await api.createEpisode({
      slug: payload.slug,
      channel_type: payload.channel_type,
      title: payload.title,
      description: "",
      channel_tag: isKids ? "KHÁM PHÁ NHÍ" : "AI & GAME LAB",
      voice: payload.voice,
      tempo: isKids ? 1.02 : 1.05,
      scenes: [
        {
          position: 0,
          scene_type: isKids ? "cartoon" : "intro",
          label: "MỞ ĐẦU",
          headline: "TIÊU ĐỀ NỔI BẬT",
          narration: "Lời thoại mở đầu thu hút trong 3 giây đầu tiên!",
          image_path: isKids ? `assets/${payload.slug}/scene_01.png` : "",
          extra_json: {},
        },
      ],
    });
    showToast(`Đã tạo ${created.slug}`);
    setSelected(created);
    setView("editor");
    await refreshAll();
  };

  const goNav = (nextView: "episodes" | "gallery", nextFilter?: "all" | "kids" | "tech") => {
    setView(nextView);
    if (nextFilter) setChannelFilter(nextFilter);
    setMobileNavOpen(false);
  };

  const visibleEpisodes = episodes.filter((ep) => statusFilter === "all" || ep.status === statusFilter);
  const runningJobs = jobs.filter((j) => j.status === "running" || j.status === "queued").length;

  const sidebarContent = (
    <div className="flex flex-col h-full">
      {/* Brand */}
      <div className="h-12 px-4 flex items-center justify-between border-b border-zinc-200 dark:border-white/[0.08] shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-6 h-6 rounded-md bg-zinc-900 dark:bg-zinc-100 grid place-items-center shrink-0">
            <Play className="w-3 h-3 text-amber-400 fill-amber-400 dark:text-zinc-950 dark:fill-zinc-950 ml-0.5" />
          </div>
          <span className="text-[13px] font-semibold tracking-tight truncate">Shorts Studio</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileNavOpen(false)}
          aria-label="Đóng menu"
          className="lg:hidden p-1 rounded text-zinc-400 hover:text-zinc-100 cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation */}
      <nav aria-label="Điều hướng Studio" className="flex-1 px-2.5 py-3 space-y-5 overflow-y-auto">
        <div className="space-y-0.5">
          <div className="px-2 pb-1 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
            Workspace
          </div>
          <button
            type="button"
            onClick={() => goNav("episodes", "all")}
            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-[13px] font-medium transition cursor-pointer ${
              view === "episodes" && channelFilter === "all"
                ? "bg-zinc-200/80 dark:bg-white/[0.08] text-zinc-950 dark:text-zinc-100"
                : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/50 dark:hover:bg-white/[0.04]"
            }`}
          >
            <span className="inline-flex items-center gap-2">
              <Layers className="w-3.5 h-3.5 shrink-0" /> Tất cả kịch bản
            </span>
            <span className="text-[11px] font-mono tabular-nums text-zinc-500">
              {status?.counts.episodes_total ?? episodes.length}
            </span>
          </button>

          <button
            type="button"
            onClick={() => goNav("episodes", "kids")}
            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-[13px] font-medium transition cursor-pointer ${
              view === "episodes" && channelFilter === "kids"
                ? "bg-zinc-200/80 dark:bg-white/[0.08] text-zinc-950 dark:text-zinc-100"
                : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/50 dark:hover:bg-white/[0.04]"
            }`}
          >
            <span className="inline-flex items-center gap-2">
              <Sparkles className="w-3.5 h-3.5 shrink-0 text-sky-500" /> Hoạt hình (YT)
            </span>
            <span className="text-[11px] font-mono tabular-nums text-zinc-500">
              {status?.counts.kids_total ?? 0}
            </span>
          </button>

          <button
            type="button"
            onClick={() => goNav("episodes", "tech")}
            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-[13px] font-medium transition cursor-pointer ${
              view === "episodes" && channelFilter === "tech"
                ? "bg-zinc-200/80 dark:bg-white/[0.08] text-zinc-950 dark:text-zinc-100"
                : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/50 dark:hover:bg-white/[0.04]"
            }`}
          >
            <span className="inline-flex items-center gap-2">
              <Cpu className="w-3.5 h-3.5 shrink-0 text-amber-500" /> AI & Game (TikTok)
            </span>
            <span className="text-[11px] font-mono tabular-nums text-zinc-500">
              {status?.counts.tech_total ?? 0}
            </span>
          </button>
        </div>

        <div className="space-y-0.5">
          <div className="px-2 pb-1 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
            Assets
          </div>
          <button
            type="button"
            onClick={() => goNav("gallery")}
            className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-[13px] font-medium transition cursor-pointer ${
              view === "gallery"
                ? "bg-zinc-200/80 dark:bg-white/[0.08] text-zinc-950 dark:text-zinc-100"
                : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/50 dark:hover:bg-white/[0.04]"
            }`}
          >
            <span className="inline-flex items-center gap-2">
              <Film className="w-3.5 h-3.5 shrink-0" /> Thư viện MP4
            </span>
            <span className="text-[11px] font-mono tabular-nums text-zinc-500">{outputs.length}</span>
          </button>
        </div>

        {selected && (
          <div className="space-y-0.5">
            <div className="px-2 pb-1 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
              Đang mở
            </div>
            <button
              type="button"
              onClick={() => {
                setView("editor");
                setMobileNavOpen(false);
              }}
              className={`w-full text-left px-2.5 py-1.5 rounded-md text-xs font-mono truncate transition cursor-pointer ${
                view === "editor"
                  ? "bg-zinc-200/80 dark:bg-white/[0.08] text-zinc-950 dark:text-zinc-100"
                  : "text-zinc-500 hover:bg-zinc-200/50 dark:hover:bg-white/[0.04]"
              }`}
            >
              {selected.slug}
            </button>
          </div>
        )}
      </nav>

      {/* Bottom Auth & Theme Footer */}
      <div className="p-2.5 border-t border-zinc-200 dark:border-white/[0.08] space-y-2 shrink-0">
        <div className="px-2 py-1 space-y-1.5 text-[11px]">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-2 text-zinc-600 dark:text-zinc-400">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  status?.youtube.token_ready ? "bg-emerald-500" : "bg-red-500"
                }`}
              />
              YouTube Shorts
            </span>
            <span className="font-mono tabular-nums text-zinc-500">
              {status?.counts.youtube_published ?? 0}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-2 text-zinc-600 dark:text-zinc-400">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  status?.tiktok.token_ready ? "bg-emerald-500" : "bg-red-500"
                }`}
              />
              TikTok Inbox
            </span>
            <span className="font-mono tabular-nums text-zinc-500">
              {status?.counts.tiktok_published ?? 0}
            </span>
          </div>
        </div>
        <div className="border-t border-zinc-200 dark:border-white/[0.06] pt-1.5">
          <ThemeToggle />
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#FAFAFA] dark:bg-[#0A0A0B] text-zinc-950 dark:text-zinc-100">
      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:block w-[228px] shrink-0 border-r border-zinc-200 dark:border-white/[0.08] bg-[#F4F4F5]/70 dark:bg-[#0E0E10] sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Sidebar */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden bg-black/60 backdrop-blur-[2px]"
          onClick={() => setMobileNavOpen(false)}
        >
          <aside
            className="w-[248px] h-full bg-[#F4F4F5] dark:bg-[#0E0E10] border-r border-zinc-200 dark:border-white/[0.1]"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Right Main Column (Header + Workspace + Contextual Inspector) */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Thin 48px Sticky Command Header */}
        <header className="sticky top-0 z-30 h-12 px-4 flex items-center justify-between gap-3 border-b border-zinc-200 dark:border-white/[0.08] bg-[#FAFAFA]/90 dark:bg-[#0A0A0B]/90 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Mở menu điều hướng"
              className="lg:hidden p-1.5 -ml-1 rounded-md text-zinc-500 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] cursor-pointer"
            >
              <Menu className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-1.5 text-[13px] min-w-0">
              <button
                type="button"
                onClick={() => setView("episodes")}
                className="text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer shrink-0"
              >
                {view === "gallery" ? "Assets" : "Kịch bản"}
              </button>
              {view === "editor" && selected && (
                <>
                  <ChevronRight className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
                  <span className="font-mono text-xs font-medium truncate text-zinc-950 dark:text-zinc-100">
                    {selected.slug}
                  </span>
                </>
              )}
              {view === "gallery" && (
                <>
                  <ChevronRight className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
                  <span className="font-medium truncate">Thư viện MP4</span>
                </>
              )}
            </div>

            {runningJobs > 0 && (
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono bg-amber-500/15 text-amber-600 dark:text-amber-400">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
                {runningJobs} đang chạy
              </span>
            )}
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <div className="relative hidden md:block w-52">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-400" />
              <input
                ref={searchRef}
                id="ep-search"
                name="search"
                aria-label="Tìm kiếm kịch bản"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  if (view !== "episodes") setView("episodes");
                }}
                placeholder="Tìm tập… (Ctrl+K)"
                className="w-full pl-8 pr-2.5 py-1 rounded-md bg-zinc-100 dark:bg-[#141416] border border-zinc-200 dark:border-white/[0.08] text-xs focus:outline-none focus:border-amber-500"
              />
            </div>

            <button
              type="button"
              aria-label="Làm mới dữ liệu"
              title="Làm mới"
              onClick={() => refreshAll().then((ok) => { if (ok) showToast("Đã làm mới dữ liệu"); })}
              className="p-1.5 rounded-md border border-zinc-200 dark:border-white/[0.08] text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>

            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950 hover:opacity-90 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Tập mới</span>
            </button>
          </div>
        </header>

        {/* View Content */}
        {view === "editor" && selected ? (
          <StoryboardEditor
            episode={selected}
            voices={status?.voices || ["Hải Đăng", "Trúc Ly"]}
            onSave={async (payload) => {
              try {
                const updated = await api.updateEpisode(selected.slug, payload);
                setSelected(updated);
                showToast(`Đã lưu ${updated.slug}`);
                await refreshAll();
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Lưu thất bại");
              }
            }}
            onRender={async (engine) => {
              try {
                const job = await api.renderEpisode(selected.slug, engine);
                showToast(`Đã xếp hàng render (#${job.id})`);
                await refreshAll();
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Không thể render");
              }
            }}
            onPublish={async (platform, opts) => {
              try {
                const job = await api.publishEpisode(selected.slug, {
                  platform,
                  privacy: opts.privacy,
                  made_for_kids: opts.madeForKids,
                  dry_run: opts.dryRun,
                });
                showToast(`Đang đẩy lên ${platform} (#${job.id})`);
                await refreshAll();
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Không thể đẩy video");
              }
            }}
            onDelete={async () => {
              try {
                await api.deleteEpisode(selected.slug);
                setSelected(null);
                setView("episodes");
                showToast(`Đã xóa ${selected.slug}`);
                await refreshAll();
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Không thể xóa");
              }
            }}
          />
        ) : (
          <div className="flex-1 flex flex-col lg:flex-row min-h-0">
            <main className="flex-1 min-w-0">
              {view === "episodes" && (
                <div>
                  {/* Flat Hairline Metric Strip */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 divide-x divide-zinc-200 dark:divide-white/[0.08] border-b border-zinc-200 dark:border-white/[0.08] bg-white/60 dark:bg-[#0D0D0F]">
                    <div className="px-4 py-3">
                      <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">Tổng tập</div>
                      <div className="text-lg font-semibold font-mono tabular-nums mt-0.5">
                        {status?.counts.episodes_total ?? 0}
                      </div>
                    </div>
                    <div className="px-4 py-3">
                      <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">YouTube Shorts</div>
                      <div className="text-lg font-semibold font-mono tabular-nums mt-0.5">
                        {status?.counts.youtube_published ?? 0}
                      </div>
                    </div>
                    <div className="px-4 py-3">
                      <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">TikTok Nháp</div>
                      <div className="text-lg font-semibold font-mono tabular-nums mt-0.5">
                        {status?.counts.tiktok_published ?? 0}
                      </div>
                    </div>
                    <div className="px-4 py-3">
                      <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">File MP4</div>
                      <div className="text-lg font-semibold font-mono tabular-nums mt-0.5">
                        {status?.storage.rendered_mp4_count ?? 0}
                        <span className="text-[11px] font-normal text-zinc-500 ml-1.5">
                          {status?.storage.output_mb ?? 0} MB
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Status Filter Bar */}
                  <div className="px-4 py-2 border-b border-zinc-200 dark:border-white/[0.08] flex flex-wrap items-center justify-between gap-2 bg-zinc-50/70 dark:bg-[#0B0B0C]">
                    <div className="flex flex-wrap items-center gap-1">
                      {STATUS_CHIPS.map((st) => (
                        <button
                          key={st}
                          type="button"
                          aria-pressed={statusFilter === st}
                          onClick={() => setStatusFilter(st)}
                          className={`px-2 py-0.5 rounded text-[11px] font-medium transition cursor-pointer ${
                            statusFilter === st
                              ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950"
                              : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200 hover:bg-zinc-200/60 dark:hover:bg-white/[0.05]"
                          }`}
                        >
                          {st === "all" ? "Tất cả" : st}
                        </button>
                      ))}
                    </div>
                    <span className="text-[11px] font-mono tabular-nums text-zinc-500">
                      {visibleEpisodes.length} mục
                    </span>
                  </div>

                  {/* Linear-Style Flat Divided Episode List */}
                  {loading ? (
                    <div className="p-10 text-center text-xs text-zinc-500 animate-pulse">
                      Đang tải dữ liệu…
                    </div>
                  ) : !visibleEpisodes.length ? (
                    <div className="p-12 text-center space-y-3">
                      <p className="text-xs text-zinc-500">Không có tập nào khớp bộ lọc.</p>
                      <button
                        type="button"
                        onClick={() => setCreateOpen(true)}
                        className="px-3 py-1.5 rounded-md bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950 text-xs font-medium cursor-pointer"
                      >
                        + Tạo tập đầu tiên
                      </button>
                    </div>
                  ) : (
                    <div className="divide-y divide-zinc-200 dark:divide-white/[0.06]">
                      {visibleEpisodes.map((ep) => {
                        const ytPub = ep.publications.find((p) => p.platform === "youtube" && p.external_url);
                        const tkPub = ep.publications.find((p) => p.platform === "tiktok" && p.external_id);
                        const estSec = Math.max(3, Math.round(ep.word_count / (2.6 * Math.max(0.5, ep.tempo))));
                        const ytUrl = ytPub ? safeExternalUrl(ytPub.external_url) : null;

                        return (
                          <div
                            key={ep.slug}
                            role="button"
                            tabIndex={0}
                            onClick={() => openEditor(ep.slug)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                e.preventDefault();
                                openEditor(ep.slug);
                              }
                            }}
                            className="group px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-zinc-100/80 dark:hover:bg-white/[0.03] transition cursor-pointer"
                          >
                            <div className="flex items-start sm:items-center gap-3 min-w-0">
                              <span
                                title={ep.status}
                                className={`mt-1.5 sm:mt-0 w-2 h-2 rounded-full shrink-0 ${
                                  ep.status === "published"
                                    ? "bg-emerald-500"
                                    : ep.status === "rendered"
                                      ? "bg-sky-500"
                                      : ep.status === "rendering"
                                        ? "bg-amber-500 animate-pulse"
                                        : ep.status === "failed"
                                          ? "bg-red-500"
                                          : "bg-zinc-400 dark:bg-zinc-600"
                                }`}
                              />
                              <div className="min-w-0 space-y-0.5">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="text-[13px] font-medium text-zinc-950 dark:text-zinc-100 truncate">
                                    {ep.title}
                                  </span>
                                  {ep.missing_art > 0 && (
                                    <span className="text-[10px] font-mono text-amber-600 dark:text-amber-400">
                                      [thiếu {ep.missing_art} ảnh]
                                    </span>
                                  )}
                                </div>
                                <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono text-zinc-500 tabular-nums">
                                  <span>{ep.channel_type === "kids" ? "KIDS" : "TECH"}</span>
                                  <span>·</span>
                                  <span className="truncate">{ep.slug}</span>
                                  <span>·</span>
                                  <span>{ep.scene_count} cảnh</span>
                                  <span>·</span>
                                  <span>~{estSec}s</span>
                                  <span className="hidden md:inline">·</span>
                                  <span className="hidden md:inline font-sans">{ep.voice}</span>
                                </div>
                              </div>
                            </div>

                            <div className="flex items-center gap-2 shrink-0 pl-5 sm:pl-0" onClick={(e) => e.stopPropagation()}>
                              {ytUrl && (
                                <a
                                  href={ytUrl}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium border border-zinc-200 dark:border-white/[0.1] text-zinc-600 dark:text-zinc-300 hover:text-zinc-950 dark:hover:text-white"
                                >
                                  YT <ExternalLink className="w-2.5 h-2.5" />
                                </a>
                              )}
                              {tkPub && (
                                <span
                                  title={tkPub.external_id}
                                  className="px-2 py-0.5 rounded text-[11px] font-mono border border-zinc-200 dark:border-white/[0.1] text-zinc-500"
                                >
                                  TK ✓
                                </span>
                              )}
                              <span className="text-[11px] font-mono text-zinc-400 group-hover:text-zinc-700 dark:group-hover:text-zinc-200 hidden sm:inline">
                                →
                              </span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}

              {view === "gallery" && (
                <MediaGallery
                  outputs={outputs}
                  onDelete={async (filename) => {
                    try {
                      await api.deleteOutput(filename);
                      showToast(`Đã xóa ${filename}`);
                      await refreshAll();
                    } catch (err) {
                      showToast(err instanceof Error ? err.message : "Không thể xóa file");
                    }
                  }}
                />
              )}
            </main>

            <SidebarCompanion
              status={status}
              jobs={jobs}
              onCleanup={async (delPublished) => {
                try {
                  const res = await api.cleanup(delPublished);
                  showToast(`Đã dọn ${res.count} mục`);
                  await refreshAll();
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Dọn dẹp thất bại");
                }
              }}
            />
          </div>
        )}
      </div>

      <CreateEpisodeModal
        open={createOpen}
        defaultChannel={channelFilter === "kids" ? "kids" : "tech"}
        voices={status?.voices || ["Hải Đăng", "Trúc Ly"]}
        onClose={() => setCreateOpen(false)}
        onCreate={handleCreateEpisode}
      />

      {toastMsg && (
        <div
          role="status"
          className="fixed right-4 bottom-4 z-50 px-3.5 py-2 rounded-md bg-zinc-900 text-zinc-100 dark:bg-zinc-100 dark:text-zinc-950 border border-white/10 text-xs font-medium animate-modal-in"
        >
          {toastMsg}
        </div>
      )}
    </div>
  );
}
