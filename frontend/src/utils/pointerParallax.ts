export interface SmoothPointerParallaxController {
  onPointerMove: (e: PointerEvent) => void
  onPointerLeave: () => void
  destroy: () => void
}

const SPRING_STIFFNESS = 72
const SPRING_DAMPING = 13.5
const MID_SPEED = 4.8
const FAR_SPEED = 2.5
const SETTLE_EPSILON = 0.0008

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v))
}

function isMotionAllowed(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false
  }
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    return false
  }
  return window.matchMedia('(pointer: fine)').matches
}

/**
 * Multi-depth damped spring & inertial pointer parallax controller.
 * Writes normalized CSS variables (`--px1..3`, `--py1..3`, `--tilt`) at display refresh rate
 * and sleeps automatically once motion settles to rest.
 */
export function createSmoothPointerParallax(
  getEl: () => HTMLElement | null,
): SmoothPointerParallaxController {
  let targetX = 0
  let targetY = 0

  let x1 = 0
  let y1 = 0
  let vx1 = 0
  let vy1 = 0

  let x2 = 0
  let y2 = 0

  let x3 = 0
  let y3 = 0

  let lastTime = 0
  let rafId: number | null = null

  function writeVars(el: HTMLElement, tilt: number) {
    el.style.setProperty('--px1', x1.toFixed(4))
    el.style.setProperty('--py1', y1.toFixed(4))
    el.style.setProperty('--px2', x2.toFixed(4))
    el.style.setProperty('--py2', y2.toFixed(4))
    el.style.setProperty('--px3', x3.toFixed(4))
    el.style.setProperty('--py3', y3.toFixed(4))
    el.style.setProperty('--tilt', tilt.toFixed(4))
  }

  function step(now: number) {
    const el = getEl()
    if (!el) {
      rafId = null
      lastTime = 0
      return
    }

    const rawDt = lastTime === 0 ? 1 / 60 : (now - lastTime) / 1000
    lastTime = now
    const dt = clamp(rawDt, 0.001, 0.05)

    // Near tier: underdamped spring with subtle horizontal tilt impulse
    const ax1 = (targetX - x1) * SPRING_STIFFNESS - vx1 * SPRING_DAMPING
    const ay1 = (targetY - y1) * SPRING_STIFFNESS - vy1 * SPRING_DAMPING
    vx1 += ax1 * dt
    vy1 += ay1 * dt
    x1 += vx1 * dt
    y1 += vy1 * dt

    // Mid & far tiers: exponential inertial follow for staggered visual depth
    const alpha2 = 1 - Math.exp(-dt * MID_SPEED)
    x2 += (targetX - x2) * alpha2
    y2 += (targetY - y2) * alpha2

    const alpha3 = 1 - Math.exp(-dt * FAR_SPEED)
    x3 += (targetX - x3) * alpha3
    y3 += (targetY - y3) * alpha3

    const settled =
      Math.abs(targetX - x1) < SETTLE_EPSILON &&
      Math.abs(targetY - y1) < SETTLE_EPSILON &&
      Math.abs(vx1) < SETTLE_EPSILON &&
      Math.abs(vy1) < SETTLE_EPSILON &&
      Math.abs(targetX - x2) < SETTLE_EPSILON &&
      Math.abs(targetY - y2) < SETTLE_EPSILON &&
      Math.abs(targetX - x3) < SETTLE_EPSILON &&
      Math.abs(targetY - y3) < SETTLE_EPSILON

    if (settled) {
      x1 = targetX
      y1 = targetY
      vx1 = 0
      vy1 = 0
      x2 = targetX
      y2 = targetY
      x3 = targetX
      y3 = targetY
      writeVars(el, 0)
      lastTime = 0
      rafId = null
      return
    }

    const tilt = clamp(vx1 * 0.22, -1, 1)
    writeVars(el, tilt)
    rafId = requestAnimationFrame(step)
  }

  function startLoop() {
    if (rafId !== null || typeof requestAnimationFrame !== 'function') {
      return
    }
    lastTime = 0
    rafId = requestAnimationFrame(step)
  }

  function onPointerMove(e: PointerEvent) {
    if (e.pointerType !== 'mouse' || !isMotionAllowed()) return
    const el = getEl()
    if (!el || typeof requestAnimationFrame !== 'function') return

    const vw = window.innerWidth || 1
    const vh = window.innerHeight || 1
    targetX = clamp((e.clientX / vw - 0.5) * 2, -1, 1)
    targetY = clamp((e.clientY / vh - 0.5) * 2, -1, 1)

    el.classList.add('is-pointer-active')
    startLoop()
  }

  function onPointerLeave() {
    targetX = 0
    targetY = 0
    const el = getEl()
    if (el) {
      el.classList.remove('is-pointer-active')
    }
    if (typeof requestAnimationFrame !== 'function') return
    startLoop()
  }

  function destroy() {
    if (rafId !== null && typeof cancelAnimationFrame === 'function') {
      cancelAnimationFrame(rafId)
      rafId = null
    }
    lastTime = 0
  }

  return {
    onPointerMove,
    onPointerLeave,
    destroy,
  }
}
