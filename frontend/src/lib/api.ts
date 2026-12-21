export interface SceneDTO {
  id?: number;
  position: number;
  scene_type: string;
  label: string;
  headline: string;
  narration: string;
  image_path: string;
  extra_json: Record<string, unknown>;
}

export interface PublicationDTO {
  id: number;
  platform: "youtube" | "tiktok";
  mode: string;
  external_id: string;
  external_url: string;
  status: string;
  published_at: string;
}

export interface JobDTO {
  id: string;
  episode_id: number | null;
  job_type: string;
  label: string;
  status: "queued" | "running" | "done" | "failed";
  exit_code: number | null;
  log_text: string;
  created_at: string;
  finished_at: string | null;
}

export interface EpisodeSummary {
  id: number;
  slug: string;
  channel_type: "tech" | "kids";
  title: string;
  channel_tag: string;
  voice: string;
  tempo: number;
  status: string;
  output_mp4: string | null;
  scene_count: number;
  word_count: number;
  missing_art: number;
  publications: PublicationDTO[];
  created_at: string;
  updated_at: string;
}

export interface EpisodeDetail extends EpisodeSummary {
  description: string;
  tags_json: string[];
  category_id: string;
  scenes: SceneDTO[];
  jobs: JobDTO[];
}

export interface SystemStatus {
  app: string;
  voices: string[];
  youtube: { client_secret_ready: boolean; token_ready: boolean };
  tiktok: { env_configured: boolean; token_ready: boolean; default_mode: string };
  storage: {
    workspace_free_gb: number | null;
    system_free_gb: number | null;
    output_mb: number;
    rendered_mp4_count: number;
  };
  counts: {
    episodes_total: number;
    tech_total: number;
    kids_total: number;
    youtube_published: number;
    tiktok_published: number;
  };
}

export interface OutputMedia {
  filename: string;
  slug: string;
  size_mb: number;
  modified_ts: number;
  video_url: string;
  preview_url: string | null;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((data as { detail?: string }).detail || `HTTP ${res.status}`);
  }
  return data as T;
}

export const api = {
  status: () => request<SystemStatus>("/api/v2/status"),
  episodes: (params?: { channel_type?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.channel_type && params.channel_type !== "all") qs.set("channel_type", params.channel_type);
    if (params?.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<EpisodeSummary[]>(`/api/v2/episodes${suffix}`);
  },
  episodeDetail: (slug: string) => request<EpisodeDetail>(`/api/v2/episodes/${encodeURIComponent(slug)}`),
  createEpisode: (payload: {
    slug: string;
    channel_type: "tech" | "kids";
    title: string;
    description: string;
    channel_tag: string;
    voice: string;
    tempo: number;
    scenes: SceneDTO[];
  }) => request<EpisodeDetail>("/api/v2/episodes", { method: "POST", body: JSON.stringify(payload) }),
  updateEpisode: (
    slug: string,
    payload: {
      title: string;
      description: string;
      channel_tag: string;
      voice: string;
      tempo: number;
      scenes: SceneDTO[];
    }
  ) => request<EpisodeDetail>(`/api/v2/episodes/${encodeURIComponent(slug)}`, { method: "PUT", body: JSON.stringify(payload) }),
  deleteEpisode: (slug: string) => request<{ deleted: string }>(`/api/v2/episodes/${encodeURIComponent(slug)}`, { method: "DELETE" }),
  renderEpisode: (slug: string, engine: string = "vieneu") =>
    request<JobDTO>(`/api/v2/episodes/${encodeURIComponent(slug)}/render`, {
      method: "POST",
      body: JSON.stringify({ engine }),
    }),
  publishEpisode: (
    slug: string,
    payload: {
      platform: "youtube" | "tiktok";
      privacy?: "public" | "unlisted" | "private";
      tiktok_mode?: "inbox" | "direct";
      made_for_kids?: boolean;
      dry_run?: boolean;
    }
  ) =>
    request<JobDTO>(`/api/v2/episodes/${encodeURIComponent(slug)}/publish`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  jobs: () => request<JobDTO[]>("/api/v2/jobs"),
  outputs: () => request<{ outputs: OutputMedia[] }>("/api/v2/outputs"),
  deleteOutput: (filename: string) =>
    request<{ deleted: string[] }>(`/api/v2/outputs/${encodeURIComponent(filename)}`, { method: "DELETE" }),
  cleanup: (delete_published_mp4s: boolean) =>
    request<{ removed: string[]; count: number }>("/api/v2/storage/cleanup", {
      method: "POST",
      body: JSON.stringify({ delete_build_dirs: true, delete_published_mp4s }),
    }),
};
