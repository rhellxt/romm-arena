import { defineStore } from "pinia";
import { ref } from "vue";
import api from "@/services/api";

export interface ArenaConfig {
  instance_title: string;
  instance_subtitle: string;
  theme: string;
  available_themes: string[];
  public_status_enabled: boolean;
  public_recent_games_enabled: boolean;
  recent_games_count: number;
  guide_enabled: boolean;
  guide_streaming_enabled: boolean;
  guide_streaming_ondemand_enabled: boolean;
  guide_custom_intro: string;
  guide_custom_streaming_note: string;
  streaming_configured: boolean;
  streaming_multi_node: boolean;
  logo_url: string | null;
  arena_version: string;
}

export interface ArenaSettingsPayload {
  instance_title?: string;
  instance_subtitle?: string;
  theme?: string;
  public_status_enabled?: boolean;
  public_recent_games_enabled?: boolean;
  recent_games_count?: number;
  guide_enabled?: boolean;
  guide_streaming_enabled?: boolean;
  guide_streaming_ondemand_enabled?: boolean;
  guide_custom_intro?: string;
  guide_custom_streaming_note?: string;
}

const DEFAULT_CONFIG: ArenaConfig = {
  instance_title: "RomM Arena",
  instance_subtitle: "",
  theme: "neon",
  available_themes: ["neon", "default"],
  public_status_enabled: true,
  public_recent_games_enabled: true,
  recent_games_count: 28,
  guide_enabled: true,
  guide_streaming_enabled: true,
  guide_streaming_ondemand_enabled: false,
  guide_custom_intro: "",
  guide_custom_streaming_note: "",
  streaming_configured: false,
  streaming_multi_node: false,
  logo_url: null,
  arena_version: "0.4.0",
};

function applyThemeAttribute(theme: string): void {
  const root = document.documentElement;
  if (theme && theme !== "default") {
    root.dataset.arenaTheme = theme;
  } else {
    delete root.dataset.arenaTheme;
  }
}

function applyFavicon(logoUrl: string | null): void {
  const links = document.querySelectorAll<HTMLLinkElement>(
    'link[rel="icon"], link[rel="shortcut icon"]',
  );
  if (logoUrl) {
    links.forEach((link) => {
      if (!link.dataset.origHref) {
        link.dataset.origHref = link.href;
      }
      link.href = logoUrl;
    });
  } else {
    links.forEach((link) => {
      if (link.dataset.origHref) {
        link.href = link.dataset.origHref;
      }
    });
  }
}

export const useArenaStore = defineStore("arena", () => {
  const config = ref<ArenaConfig>({ ...DEFAULT_CONFIG });
  const loaded = ref(false);
  const saving = ref(false);

  function applyConfig(next: ArenaConfig): void {
    config.value = next;
    loaded.value = true;
    applyThemeAttribute(next.theme);
    applyFavicon(next.logo_url);
  }

  async function fetchConfig(): Promise<ArenaConfig> {
    try {
      const { data } = await api.get<ArenaConfig>("/arena/config");
      applyConfig(data);
    } catch {
      applyConfig(config.value);
    }
    return config.value;
  }

  async function updateSettings(
    payload: ArenaSettingsPayload,
  ): Promise<ArenaConfig> {
    saving.value = true;
    try {
      const { data } = await api.patch<ArenaConfig>("/arena/settings", payload);
      applyConfig(data);
      return data;
    } finally {
      saving.value = false;
    }
  }

  async function uploadLogo(file: File): Promise<ArenaConfig> {
    saving.value = true;
    try {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post<ArenaConfig>("/arena/logo", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      applyConfig(data);
      return data;
    } finally {
      saving.value = false;
    }
  }

  async function deleteLogo(): Promise<ArenaConfig> {
    saving.value = true;
    try {
      const { data } = await api.delete<ArenaConfig>("/arena/logo");
      applyConfig(data);
      return data;
    } finally {
      saving.value = false;
    }
  }

  return {
    config,
    loaded,
    saving,
    fetchConfig,
    updateSettings,
    uploadLogo,
    deleteLogo,
  };
});
