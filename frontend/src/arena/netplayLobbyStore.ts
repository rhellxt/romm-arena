import { defineStore } from "pinia";
import { ref } from "vue";

export interface NetplayLobbyRoom {
  session_id: string;
  game_id: number;
  rom_name: string;
  platform_slug: string;
  platform_name: string;
  cover_url: string | null;
  room_name: string;
  host_name: string;
  current: number;
  max: number;
  has_password: boolean;
}

export interface ActiveNetplaySession {
  room: NetplayLobbyRoom;
  password: string;
}

export const useNetplayLobbyStore = defineStore("arenaNetplayLobby", () => {
  const modalOpen = ref(false);
  const rooms = ref<NetplayLobbyRoom[]>([]);
  const loading = ref(false);
  const error = ref<string | null>(null);
  const activeSession = ref<ActiveNetplaySession | null>(null);

  async function fetchRooms() {
    loading.value = true;
    error.value = null;
    try {
      const resp = await fetch("/api/arena/netplay/rooms", {
        credentials: "include",
      });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`);
      }
      const data = await resp.json();
      rooms.value = Array.isArray(data?.rooms) ? data.rooms : [];
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err);
    } finally {
      loading.value = false;
    }
  }

  function openModal() {
    modalOpen.value = true;
    void fetchRooms();
  }

  function closeModal() {
    modalOpen.value = false;
  }

  function joinRoom(room: NetplayLobbyRoom, password = "") {
    modalOpen.value = false;
    activeSession.value = { room, password };
  }

  function leaveSession() {
    activeSession.value = null;
  }

  return {
    modalOpen,
    rooms,
    loading,
    error,
    activeSession,
    fetchRooms,
    openModal,
    closeModal,
    joinRoom,
    leaveSession,
  };
});
