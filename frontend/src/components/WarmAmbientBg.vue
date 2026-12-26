<script setup lang="ts">
interface Props {
  variant?: 'hero' | 'workspace'
}

withDefaults(defineProps<Props>(), {
  variant: 'workspace',
})
</script>

<template>
  <div class="warm-ambient-bg" :class="`is-${variant}`" aria-hidden="true">
    <span class="warm-mist warm-mist-sand"></span>
    <span class="warm-mist warm-mist-sage"></span>
    <span v-if="variant === 'hero'" class="warm-mist warm-mist-ochre"></span>

    <template v-if="variant === 'workspace'">
      <svg class="warm-contour warm-contour-top" viewBox="0 0 480 260" fill="none">
        <g class="warm-contour-sway">
          <path
            d="M 110 -12 C 190 76, 305 110, 492 142"
            stroke="#d8cfc1"
            stroke-width="1.15"
            stroke-opacity="0.72"
          />
          <path
            d="M 185 -16 C 258 58, 354 88, 494 112"
            stroke="#c7d6cf"
            stroke-width="1"
            stroke-opacity="0.64"
          />
          <path
            class="warm-flow-dash"
            d="M 110 -12 C 190 76, 305 110, 492 142"
            pathLength="100"
            stroke="#c27d52"
            stroke-opacity="0.34"
            stroke-width="1.6"
            stroke-linecap="round"
          />
        </g>
        <circle cx="388" cy="116" r="3" fill="#c27d52" fill-opacity="0.28" />
        <circle cx="294" cy="76" r="2.2" fill="#2e5e54" fill-opacity="0.22" />
      </svg>

      <svg class="warm-contour warm-contour-bottom" viewBox="0 0 440 220" fill="none">
        <g class="warm-contour-sway is-reverse">
          <path
            d="M -18 52 C 118 86, 224 148, 368 234"
            stroke="#d8cfc1"
            stroke-width="1.15"
            stroke-opacity="0.68"
          />
          <path
            d="M -16 96 C 98 124, 186 174, 304 236"
            stroke="#c7d6cf"
            stroke-width="1"
            stroke-opacity="0.62"
          />
          <path
            class="warm-flow-dash is-sage"
            d="M -18 52 C 118 86, 224 148, 368 234"
            pathLength="100"
            stroke="#2e5e54"
            stroke-opacity="0.26"
            stroke-width="1.6"
            stroke-linecap="round"
          />
        </g>
        <circle cx="142" cy="114" r="2.5" fill="#2e5e54" fill-opacity="0.22" />
      </svg>
    </template>
  </div>
</template>

<style scoped>
.warm-ambient-bg {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
  contain: strict;
}

.warm-mist {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
  will-change: transform;
}

.warm-mist-sand {
  top: -110px;
  right: -90px;
  width: 520px;
  height: 520px;
  background: radial-gradient(
    circle,
    rgba(223, 195, 174, 0.34) 0%,
    rgba(235, 223, 206, 0.16) 46%,
    transparent 72%
  );
  animation: warm-mist-drift-a 24s ease-in-out infinite;
}

.warm-mist-sage {
  bottom: -140px;
  left: -110px;
  width: 540px;
  height: 540px;
  background: radial-gradient(
    circle,
    rgba(193, 214, 204, 0.32) 0%,
    rgba(218, 230, 224, 0.14) 48%,
    transparent 74%
  );
  animation: warm-mist-drift-b 28s ease-in-out infinite;
}

.warm-mist-ochre {
  top: -60px;
  left: -80px;
  width: 440px;
  height: 440px;
  background: radial-gradient(
    circle,
    rgba(232, 206, 188, 0.26) 0%,
    rgba(244, 232, 218, 0.12) 48%,
    transparent 74%
  );
  animation: warm-mist-drift-c 22s ease-in-out infinite;
}

.warm-ambient-bg.is-hero .warm-mist-sand {
  width: 600px;
  height: 600px;
  top: -130px;
  right: -110px;
}

.warm-ambient-bg.is-hero .warm-mist-sage {
  width: 580px;
  height: 580px;
  bottom: -160px;
  left: -90px;
}

.warm-contour {
  position: absolute;
  pointer-events: none;
}

.warm-contour-top {
  top: 0;
  right: 0;
  width: 480px;
  height: 260px;
  opacity: 0.62;
}

.warm-contour-bottom {
  bottom: 0;
  left: 0;
  width: 440px;
  height: 220px;
  opacity: 0.54;
}

.warm-contour-sway {
  transform-origin: center;
  animation: warm-contour-breathe 22s ease-in-out infinite;
}

.warm-contour-sway.is-reverse {
  animation-duration: 26s;
  animation-direction: reverse;
}

.warm-flow-dash {
  stroke-dasharray: 14 86;
  animation: warm-flow-stream 18s linear infinite;
}

.warm-flow-dash.is-sage {
  stroke-dasharray: 12 88;
  animation: warm-flow-stream 22s linear infinite reverse;
}

@keyframes warm-mist-drift-a {
  0%,
  100% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  50% {
    transform: translate3d(-18px, 14px, 0) scale(1.06);
  }
}

@keyframes warm-mist-drift-b {
  0%,
  100% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  50% {
    transform: translate3d(20px, -16px, 0) scale(1.05);
  }
}

@keyframes warm-mist-drift-c {
  0%,
  100% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  50% {
    transform: translate3d(14px, 12px, 0) scale(1.04);
  }
}

@keyframes warm-contour-breathe {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(-4px, 4px, 0);
  }
}

@keyframes warm-flow-stream {
  from {
    stroke-dashoffset: 0;
  }
  to {
    stroke-dashoffset: -100;
  }
}

@media (max-width: 760px) {
  .warm-mist,
  .warm-contour-sway,
  .warm-flow-dash {
    animation: none;
    will-change: auto;
  }

  .warm-mist-sand {
    width: 320px;
    height: 320px;
    top: -80px;
    right: -80px;
  }

  .warm-mist-sage {
    width: 340px;
    height: 340px;
    bottom: -90px;
    left: -90px;
  }

  .warm-mist-ochre {
    width: 280px;
    height: 280px;
  }

  .warm-contour-top {
    width: 240px;
    height: 130px;
    opacity: 0.38;
  }

  .warm-contour-bottom {
    width: 220px;
    height: 110px;
    opacity: 0.36;
  }
}

@media (prefers-reduced-motion: reduce) {
  .warm-mist,
  .warm-contour-sway,
  .warm-flow-dash {
    animation: none !important;
  }
}
</style>
