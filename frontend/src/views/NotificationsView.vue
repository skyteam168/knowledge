<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { listNotifications, markNotificationsRead } from '@/api/curation'
import type { Notification } from '@/api/types'
import EmptyState from '@/components/EmptyState.vue'
import { DRIFT_KIND, useNotificationStore } from '@/stores/notifications'
import { formatDateTime } from '@/utils/format'

const router = useRouter()
const route = useRoute()
const store = useNotificationStore()
const { t, te } = useI18n()

const KIND_OPTIONS = [
  DRIFT_KIND,
  'ko_published',
  'ko_rejected',
  'ko_deprecated',
  'ko_expiring',
  'document_expiring',
  'document_review',
  'comment_new',
  'comment_mention',
  'gap_assigned',
  'gap_resolved',
  'gap_overdue',
  'review_requested',
] as const

const unreadOnly = ref(false)
const kind = ref<string>('')
const pager = reactive({ page: 1, size: 20 })
const items = ref<Notification[]>([])
const total = ref(0)
const loading = ref(false)

const kindCounts = computed(() =>
  Object.entries(store.byKind)
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1]),
)

function kindLabel(k: string): string {
  const key = `layout.notificationsPage.kinds.${k}`
  return te(key) ? t(key) : k
}

async function load(): Promise<void> {
  loading.value = true
  try {
    const page = await listNotifications({
      unread_only: unreadOnly.value,
      kind: kind.value || undefined,
      ...pager,
    })
    items.value = page.items
    total.value = page.total
  } finally {
    loading.value = false
  }
}

function search(): void {
  pager.page = 1
  void load()
}

async function markAll(): Promise<void> {
  const out = await markNotificationsRead(null)
  store.unread = out.unread
  store.byKind = out.by_kind ?? {}
  await load()
}

async function open(n: Notification): Promise<void> {
  if (!n.read_at) {
    const out = await markNotificationsRead([n.id])
    store.unread = out.unread
    store.byKind = out.by_kind ?? {}
    n.read_at = new Date().toISOString()
  }
  if (n.link) await router.push(n.link)
}

function applyKindFromQuery(): void {
  const q = route.query.kind
  const raw = Array.isArray(q) ? q[0] : q
  kind.value = raw && String(raw).trim() ? String(raw).trim() : ''
}

watch(
  () => route.query.kind,
  () => {
    applyKindFromQuery()
    search()
  },
)

onMounted(() => {
  applyKindFromQuery()
  void load()
  void store.refresh()
})
</script>

<template>
  <el-card shadow="never">
    <div class="bar">
      <div class="bar__filters">
        <el-checkbox v-model="unreadOnly" @change="search">{{
          t('layout.notificationsPage.unreadOnly')
        }}</el-checkbox>
        <el-select
          v-model="kind"
          clearable
          :placeholder="t('layout.notificationsPage.kindFilter')"
          style="width: 220px"
          @change="search"
        >
          <el-option :label="t('layout.notificationsPage.kindAll')" value="" />
          <el-option
            v-for="k in KIND_OPTIONS"
            :key="k"
            :label="kindLabel(k)"
            :value="k"
          />
        </el-select>
      </div>
      <el-button :disabled="!store.unread" @click="markAll">{{
        t('layout.notificationsPage.markAllRead')
      }}</el-button>
    </div>

    <div v-if="kindCounts.length" class="kind-bar">
      <span class="kind-bar__label">{{ t('layout.notificationsPage.unreadByKind') }}</span>
      <el-tag
        v-for="[k, n] in kindCounts"
        :key="k"
        size="small"
        :type="k === DRIFT_KIND ? 'danger' : 'info'"
        effect="plain"
        class="kind-bar__tag"
        @click="
          kind = k;
          search()
        "
      >
        {{ kindLabel(k) }} · {{ n }}
      </el-tag>
    </div>

    <EmptyState
      v-if="!loading && !items.length"
      :description="t('layout.notificationsPage.empty')"
    />
    <div v-loading="loading">
      <div
        v-for="n in items"
        :key="n.id"
        class="item"
        :class="{ 'item--unread': !n.read_at, 'item--link': !!n.link }"
        @click="open(n)"
      >
        <div class="item__title">
          <el-badge v-if="!n.read_at" is-dot class="item__dot" />
          <el-tag
            size="small"
            :type="n.kind === DRIFT_KIND ? 'danger' : 'info'"
            effect="plain"
            class="item__kind"
          >
            {{ kindLabel(n.kind) }}
          </el-tag>
          {{ n.title }}
        </div>
        <div v-if="n.body" class="item__body">{{ n.body }}</div>
        <div class="item__time">{{ formatDateTime(n.created_at) }}</div>
      </div>
    </div>
    <el-pagination
      v-model:current-page="pager.page"
      v-model:page-size="pager.size"
      :total="total"
      layout="total, prev, pager, next"
      class="pager"
      @current-change="load"
    />
  </el-card>
</template>

<style scoped>
.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.bar__filters {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.kind-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.kind-bar__label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.kind-bar__tag {
  cursor: pointer;
}

.item {
  padding: 10px 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.item--link {
  cursor: pointer;
}

.item--unread .item__title {
  font-weight: 600;
}

.item__dot {
  margin-right: 6px;
}

.item__kind {
  margin-right: 8px;
}

.item__body {
  margin-top: 4px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.item__time {
  margin-top: 4px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
</style>
