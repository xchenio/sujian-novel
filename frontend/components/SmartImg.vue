<template>
  <img
    v-bind="$attrs"
    :src="currentSrc"
    :alt="alt"
    :loading="loading"
    @load="onLoad"
    @error="onError"
  />
</template>

<script setup lang="ts">
defineOptions({ inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    src?: string | null
    alt?: string
    loading?: 'lazy' | 'eager'
  }>(),
  {
    src: '',
    alt: '',
    loading: 'eager',
  },
)

const { resolveMediaUrl, getLocalFallbackUrl, markMediaFailed, markMediaLoaded } = useMediaUrl()
const useLocalFallback = ref(false)

watch(
  () => props.src,
  () => {
    useLocalFallback.value = false
  },
)

const currentSrc = computed(() => {
  const raw = (props.src || '').trim()
  if (!raw) return ''
  if (useLocalFallback.value) {
    return getLocalFallbackUrl(raw)
  }
  return resolveMediaUrl(raw)
})

function onLoad() {
  markMediaLoaded(currentSrc.value)
}

function onError() {
  const raw = (props.src || '').trim()
  const fallback = getLocalFallbackUrl(raw)
  if (!useLocalFallback.value && fallback && currentSrc.value !== fallback) {
    markMediaFailed(raw, currentSrc.value)
    useLocalFallback.value = true
  }
}
</script>
