<script setup lang="ts">
/**
 * <EmploiLogo /> — HR365° brand logo (ID badge mark + custom geometric HR365° wordmark), inline SVG.
 * Follows the app's `.dark` class automatically via CSS variables.
 *
 *   <EmploiLogo />                      horizontal lockup
 *   <EmploiLogo variant="mark" :size="32" />
 *   <EmploiLogo variant="stacked" :size="120" tagline />
 *
 * `size` = rendered height in px.
 * Override colours anywhere with --emploi-logo-badge, --emploi-logo-slot,
 * --emploi-logo-person, --emploi-logo-text and --emploi-logo-sub.
 */
const props = withDefaults(defineProps<{
  variant?: 'horizontal' | 'stacked' | 'mark'
  size?: number | string
  tagline?: boolean
}>(), {
  variant: 'horizontal',
  size: 36,
  tagline: false
})

const numericSize = computed(() => Number(props.size) || 36)

const viewBox = computed(() => {
  if (props.variant === 'mark') return '0 0 64 64'
  if (props.variant === 'stacked') return `0 0 300 ${props.tagline ? 188 : 164}`
  return '0 0 202 64'
})

const ratio = computed(() => {
  const [, , w, h] = viewBox.value.split(' ').map(Number)
  return (w && h) ? w / h : 1
})

const computedWidth = computed(() => Math.round(numericSize.value * ratio.value * 10) / 10)
</script>

<template>
  <svg
    class="inline-block shrink-0"
    :viewBox="viewBox"
    :height="numericSize"
    :width="computedWidth"
    role="img"
    aria-label="HR365°"
    xmlns="http://www.w3.org/2000/svg"
  >
    <!-- ID badge mark -->
    <g :transform="variant === 'stacked' ? 'translate(110 0) scale(1.25)' : undefined">
      <rect
        x="12"
        y="7"
        width="40"
        height="52"
        rx="9"
        fill="var(--emploi-logo-badge, #287448)"
      />
      <rect
        x="25"
        y="13"
        width="14"
        height="4.5"
        rx="2.25"
        fill="var(--emploi-logo-slot, #bdddc5)"
        opacity="0.9"
      />
      <circle
        cx="32"
        cy="30"
        r="7"
        fill="var(--emploi-logo-person, #ffffff)"
      />
      <path
        d="M19 52C19 42 25 38 32 38C39 38 45 42 45 52Z"
        fill="var(--emploi-logo-person, #ffffff)"
      />
    </g>

    <!-- Custom geometric HR365° wordmark (horizontal or stacked) -->
    <g
      v-if="variant !== 'mark'"
      :transform="variant === 'stacked' ? 'translate(72 114) scale(1.3)' : 'translate(70 19)'"
    >
      <!-- H -->
      <path
        d="M0 0H4.8V11.6H14.2V0H19V28H14.2V16.2H4.8V28H0Z"
        fill="var(--emploi-logo-text, #123f27)"
      />
      <!-- R -->
      <path
        fill-rule="evenodd"
        d="M24 0H35.2C40.4 0 43.2 3.2 43.2 8.2C43.2 12.1 40.9 14.9 37.2 15.8L43.8 28H38.3L32.2 16.4H28.8V28H24ZM28.8 4.4V12.1H34.6C37.2 12.1 38.4 10.6 38.4 8.25C38.4 5.9 37.2 4.4 34.6 4.4Z"
        fill="var(--emploi-logo-text, #123f27)"
      />
      <!-- 3 -->
      <path
        d="M52.8 5.2C54.2 2.9 56.5 1.9 59.5 1.9C63.6 1.9 66.2 4.2 66.2 7.8C66.2 11.1 63.6 13.4 59.4 13.5H57.0M59.4 13.5C64.1 13.6 66.8 16.0 66.8 19.8C66.8 23.8 63.8 26.1 59.3 26.1C56.0 26.1 53.5 24.9 52.2 22.6"
        fill="none"
        stroke="var(--emploi-logo-badge, #287448)"
        stroke-width="3.7"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- 6 -->
      <path
        d="M85.2 4.5C83.8 2.7 81.8 1.9 79.6 1.9C75.2 1.9 72.8 5.8 72.8 14.2V19.3C72.8 23.6 75.8 26.1 79.9 26.1C84.0 26.1 86.9 23.3 86.9 19.2C86.9 15.2 84.1 12.5 80.1 12.5C76.6 12.5 73.7 14.6 72.9 17.8"
        fill="none"
        stroke="var(--emploi-logo-badge, #287448)"
        stroke-width="3.7"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- 5 -->
      <path
        d="M105.6 1.95H94.8L94.1 11.8C95.6 10.8 97.4 10.3 99.6 10.3C104.0 10.3 107.0 13.2 107.0 18.1C107.0 23.0 103.8 26.1 99.1 26.1C96.0 26.1 93.7 24.8 92.4 22.6"
        fill="none"
        stroke="var(--emploi-logo-badge, #287448)"
        stroke-width="3.7"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- Signature degree ring -->
      <circle
        cx="114.8"
        cy="5.5"
        r="3.4"
        fill="none"
        stroke="var(--emploi-logo-badge, #287448)"
        stroke-width="2.1"
      />
    </g>

    <!-- stacked tagline -->
    <text
      v-if="variant === 'stacked' && tagline"
      x="150"
      y="174"
      text-anchor="middle"
      font-family="Outfit, 'Plus Jakarta Sans', ui-sans-serif, system-ui, sans-serif"
      font-size="9.5"
      font-weight="600"
      letter-spacing="0.16em"
      fill="var(--emploi-logo-sub, #617168)"
    >CALM CLARITY FOR EVERYDAY WORK</text>
  </svg>
</template>
