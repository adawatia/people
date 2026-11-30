<script setup lang="ts">
/**
 * <Hr365Logo /> — HR365° brand logo (ID badge mark + custom geometric HR365° wordmark), inline SVG.
 * Follows the app's `.dark` class automatically via CSS variables.
 *
 *   <Hr365Logo />                      horizontal lockup
 *   <Hr365Logo variant="mark" :size="32" />
 *   <Hr365Logo variant="stacked" :size="120" tagline />
 *
 * `size` = rendered height in px.
 * Override colours anywhere with --hr365-logo-badge, --hr365-logo-slot,
 * --hr365-logo-person, --hr365-logo-text and --hr365-logo-sub.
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
  return '0 0 204 64'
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
        y="6"
        width="40"
        height="52"
        rx="10"
        fill="var(--hr365-logo-badge, var(--emploi-logo-badge, #287448))"
      />
      <rect
        x="13"
        y="7"
        width="38"
        height="50"
        rx="9"
        fill="none"
        stroke="var(--hr365-logo-slot, var(--emploi-logo-slot, #bdddc5))"
        stroke-opacity="0.28"
        stroke-width="1.2"
      />
      <rect
        x="24.5"
        y="12"
        width="15"
        height="4.2"
        rx="2.1"
        fill="var(--hr365-logo-slot, var(--emploi-logo-slot, #bdddc5))"
        opacity="0.92"
      />
      <circle
        cx="32"
        cy="28.5"
        r="6.8"
        fill="var(--hr365-logo-person, var(--emploi-logo-person, #ffffff))"
      />
      <path
        d="M19.5 50.5C19.5 41.4 24.8 37.2 32 37.2C39.2 37.2 44.5 41.4 44.5 50.5C44.5 51.6 43.6 52.5 42.5 52.5H21.5C20.4 52.5 19.5 51.6 19.5 50.5Z"
        fill="var(--hr365-logo-person, var(--emploi-logo-person, #ffffff))"
      />
    </g>

    <!-- Custom geometric HR365° wordmark (horizontal or stacked) -->
    <g
      v-if="variant !== 'mark'"
      :transform="variant === 'stacked' ? 'translate(73 112) scale(1.28)' : 'translate(70 18)'"
    >
      <!-- H -->
      <path
        d="M0 0H4.8V11.6H14.0V0H18.8V28H14.0V16.2H4.8V28H0Z"
        fill="var(--hr365-logo-text, var(--emploi-logo-text, #123f27))"
      />
      <!-- R -->
      <path
        fill-rule="evenodd"
        d="M23.8 0H35.0C40.2 0 43.0 3.2 43.0 8.2C43.0 12.1 40.7 14.9 37.0 15.8L43.6 28H38.1L32.0 16.4H28.6V28H23.8ZM28.6 4.4V12.1H34.4C37.0 12.1 38.2 10.6 38.2 8.25C38.2 5.9 37.0 4.4 34.4 4.4Z"
        fill="var(--hr365-logo-text, var(--emploi-logo-text, #123f27))"
      />
      <!-- 3 -->
      <path
        d="M52.6 5.0C54.0 2.9 56.3 1.95 59.3 1.95C63.4 1.95 66.0 4.2 66.0 7.75C66.0 11.0 63.4 13.3 59.2 13.4H56.8M59.2 13.4C63.9 13.5 66.6 15.9 66.6 19.75C66.6 23.75 63.6 26.05 59.1 26.05C55.8 26.05 53.3 24.85 52.0 22.6"
        fill="none"
        stroke="var(--hr365-logo-badge, var(--emploi-logo-badge, #287448))"
        stroke-width="3.85"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- 6 -->
      <path
        d="M84.6 4.2C83.2 2.65 81.3 1.95 79.2 1.95C74.8 1.95 72.5 5.8 72.5 14.2V19.2C72.5 23.5 75.5 26.05 79.6 26.05C83.7 26.05 86.6 23.25 86.6 19.15C86.6 15.15 83.8 12.45 79.8 12.45C76.3 12.45 73.4 14.55 72.6 17.75"
        fill="none"
        stroke="var(--hr365-logo-badge, var(--emploi-logo-badge, #287448))"
        stroke-width="3.85"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- 5 -->
      <path
        d="M105.4 1.95H94.6L93.9 11.75C95.4 10.75 97.2 10.25 99.4 10.25C103.8 10.25 106.8 13.15 106.8 18.05C106.8 22.95 103.6 26.05 98.9 26.05C95.8 26.05 93.5 24.75 92.2 22.55"
        fill="none"
        stroke="var(--hr365-logo-badge, var(--emploi-logo-badge, #287448))"
        stroke-width="3.85"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- Signature degree ring -->
      <circle
        cx="115.2"
        cy="5.2"
        r="3.2"
        fill="none"
        stroke="var(--hr365-logo-badge, var(--emploi-logo-badge, #287448))"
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
      fill="var(--hr365-logo-sub, var(--emploi-logo-sub, #617168))"
    >CALM CLARITY FOR EVERYDAY WORK</text>
  </svg>
</template>
