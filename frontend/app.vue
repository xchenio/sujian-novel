<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
  <AppToast />
</template>

<script setup lang="ts">
const { fetchMe } = useAuth()
const { siteInfo, fetchSiteConfig } = useSiteConfig()
const { resolveMediaUrl } = useMediaUrl()
await useAsyncData(
  'init-app',
  async () => {
    const [user, site] = await Promise.all([fetchMe(), fetchSiteConfig()])
    return { user, site }
  },
  { server: true },
)

useHead(() => ({
  link:
    siteInfo.value.logo_type === 'image' && siteInfo.value.logo_image_url
      ? [{ rel: 'icon', href: resolveMediaUrl(siteInfo.value.logo_image_url) }]
      : [],
}))
</script>
