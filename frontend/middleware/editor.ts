export default defineNuxtRouteMiddleware(async (to) => {
  const { user, isEditor, fetchMe } = useAuth()
  if (!user.value) {
    await fetchMe()
  }
  if (!user.value) {
    return navigateTo(`/auth/login?redirect=${encodeURIComponent(to.fullPath)}`)
  }
  if (!isEditor.value) {
    return navigateTo('/studio')
  }
})
