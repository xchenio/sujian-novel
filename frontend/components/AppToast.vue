<template>
  <div
    class="pointer-events-none fixed inset-x-0 bottom-6 z-[100] flex flex-col items-center gap-2 px-4 sm:inset-x-auto sm:right-6 sm:bottom-6 sm:items-end"
  >
    <TransitionGroup name="toast">
      <div
        v-for="t in toasts"
        :key="t.id"
        class="pointer-events-auto flex max-w-sm items-center gap-2.5 rounded-xl border px-4 py-2.5 text-sm shadow-lg backdrop-blur-md"
        :class="{
          'border-emerald-200 bg-emerald-50/95 text-emerald-900': t.type === 'success',
          'border-rose-200 bg-rose-50/95 text-rose-900': t.type === 'error',
          'border-stone-200 bg-white/95 text-stone-800': t.type === 'info',
        }"
      >
        <span class="leading-snug">{{ t.message }}</span>
        <button class="ml-1 opacity-60 hover:opacity-100" @click="remove(t.id)">×</button>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup lang="ts">
const { toasts, remove } = useToast()
</script>

<style scoped>
.toast-enter-active,
.toast-leave-active {
  transition: all 0.2s ease;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
