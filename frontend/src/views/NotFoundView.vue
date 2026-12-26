<script setup lang="ts">
import '@fontsource/poppins/400.css'
import '@fontsource/poppins/500.css'
import '@fontsource/poppins/600.css'
import '@fontsource/poppins/700.css'
import { onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import WarmAmbientBg from '@/components/WarmAmbientBg.vue'

onMounted(() => {
  document.title = 'Halaman Tidak Ditemukan · WoundAI'
})
</script>

<template>
  <div class="nf-page">
    <WarmAmbientBg variant="workspace" />
    <main id="main-content" class="nf-main">
      <section class="nf-card" aria-labelledby="nf-title">
        <span class="nf-code">404</span>
        <h1 id="nf-title">Halaman tidak ditemukan</h1>
        <p class="nf-desc">
          Tautan yang Anda buka tidak tersedia atau sudah dipindahkan. Pilih salah satu langkah di
          bawah untuk melanjutkan pemeriksaan pasien.
        </p>
        <div class="nf-actions">
          <RouterLink id="nf-home" class="btn btn-primary" to="/">
            Kembali ke Beranda
          </RouterLink>
          <RouterLink id="nf-patients" class="btn btn-secondary" to="/pemeriksaan">
            Pilih Pasien
          </RouterLink>
        </div>
      </section>
    </main>
  </div>
</template>

<style scoped>
.nf-page {
  --bg: #faf7f2;
  --navy: #243b35;
  --teal: #2e5e54;
  --teal-hover: #244c44;
  --text-2: #4e4942;
  --border: #e5ddd0;
  position: relative;
  min-height: 100vh;
  background: var(--bg);
  font-family: 'Poppins', system-ui, -apple-system, sans-serif;
  color: var(--navy);
}
.nf-main {
  position: relative;
  z-index: 1;
  max-width: 680px;
  margin: 0 auto;
  padding: 64px 20px 80px;
}
.nf-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 36px 32px;
  box-shadow: 0 8px 24px -16px rgba(35, 33, 30, 0.1);
}
.nf-code {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 999px;
  background: #ebf2ee;
  color: var(--teal);
  font-size: 13px;
  font-weight: 700;
}
h1 {
  margin: 14px 0 10px;
  font-size: clamp(22px, 3vw, 28px);
  line-height: 1.25;
  color: var(--navy);
}
.nf-desc {
  margin: 0;
  font-size: 15px;
  line-height: 1.65;
  color: var(--text-2);
}
.nf-actions {
  margin-top: 24px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 0 22px;
  border-radius: 999px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
  transition: background-color 160ms, color 160ms, transform 100ms;
}
.btn:active {
  transform: scale(0.98);
}
.btn-primary {
  background: var(--teal);
  color: #fff;
}
.btn-primary:hover {
  background: var(--teal-hover);
}
.btn-secondary {
  background: #f2ece2;
  color: var(--navy);
}
.btn-secondary:hover {
  background: #e5ddd0;
  color: var(--teal);
}
@media (max-width: 600px) {
  .nf-card {
    padding: 26px 20px;
  }
  .nf-actions {
    flex-direction: column;
  }
  .btn {
    width: 100%;
  }
}
</style>
