import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getUnreadCount } from '@/api/curation'

const POLL_MS = 60_000
export const DRIFT_KIND = 'schema_drift_invalid'
export const DRIFT_STALE_KIND = 'schema_drift_stale'

export const useNotificationStore = defineStore('notifications', () => {
  const unread = ref(0)
  const byKind = ref<Record<string, number>>({})
  let timer: ReturnType<typeof setInterval> | null = null

  const driftUnread = computed(
    () => (byKind.value[DRIFT_KIND] ?? 0) + (byKind.value[DRIFT_STALE_KIND] ?? 0),
  )

  async function refresh(): Promise<void> {
    try {
      const out = await getUnreadCount()
      unread.value = out.unread
      byKind.value = out.by_kind ?? {}
    } catch {
      // Polling is best effort; the next tick retries.
    }
  }

  function startPolling(): void {
    if (timer) return
    void refresh()
    timer = setInterval(() => void refresh(), POLL_MS)
  }

  function stopPolling(): void {
    if (timer) clearInterval(timer)
    timer = null
  }

  return { unread, byKind, driftUnread, refresh, startPolling, stopPolling }
})
