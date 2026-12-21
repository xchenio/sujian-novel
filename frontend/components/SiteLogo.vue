<template>
  <span
    class="inline-flex shrink-0 items-center justify-center overflow-hidden rounded-lg"
    :class="[
      sizeClass,
      useImage ? 'bg-transparent' : 'bg-ink-900 font-serif font-medium text-paper-50',
    ]"
  >
    <SmartImg
      v-if="useImage"
      :src="resolvedImageUrl"
      :alt="resolvedSiteName"
      class="h-full w-full object-contain"
    />
    <span v-else :class="displayChar.length > 1 ? 'text-[10px] leading-none' : 'text-xs leading-none'">
      {{ displayChar }}
    </span>
  </span>
</template>

<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    size?: 'sm' | 'md'
    logoType?: 'text' | 'image'
    logoText?: string
    logoImageUrl?: string
    siteName?: string
  }>(),
  {
    size: 'md',
  },
)

const { siteInfo } = useSiteConfig()

const resolvedType = computed(() => props.logoType ?? siteInfo.value.logo_type ?? 'text')
const resolvedImageUrl = computed(() => (props.logoImageUrl ?? siteInfo.value.logo_image_url ?? '').trim())
const resolvedSiteName = computed(() => props.siteName ?? siteInfo.value.site_name ?? '素笺文学')
const useImage = computed(() => resolvedType.value === 'image' && Boolean(resolvedImageUrl.value))

const displayChar = computed(() => {
  const custom = (props.logoText ?? siteInfo.value.logo_text ?? '').trim()
  if (custom) return custom.slice(0, 2)
  return (resolvedSiteName.value || '素').slice(0, 1)
})

const sizeClass = computed(() => (props.size === 'sm' ? 'h-6 w-6' : 'h-7 w-7'))
</script>
