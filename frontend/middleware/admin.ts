export default defineNuxtRouteMiddleware(async (to) => {
  const { user, isSuperAdmin, fetchMe } = useAuth()
  if (!user.value) {
    await fetchMe()
  }
  if (!user.value) {
    return navigateTo(`/auth/login?redirect=${encodeURIComponent(to.fullPath)}`)
  }
  if (!isSuperAdmin.value) {
    return navigateTo('/studio')
  }
})
