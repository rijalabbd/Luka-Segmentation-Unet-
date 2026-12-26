<script setup lang="ts">
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'

const route = useRoute()
const isBerandaShell = computed(() => route.name === 'beranda')
</script>

<template>
  <div class="app-shell" :class="{ 'is-beranda-shell': isBerandaShell }">
    <AppNavbar />
    <RouterView v-slot="{ Component }">
      <Transition name="page-fade" mode="out-in">
        <component :is="Component" />
      </Transition>
    </RouterView>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100dvh;
  background: var(--bg);
}

.app-shell.is-beranda-shell {
  background: #faf7f2;
}

@media (max-width: 767px) {
  .app-shell {
    padding-bottom: 84px;
  }
}
</style>
