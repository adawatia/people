<template>
  <article class="record-card">
    <header
      v-if="$slots.identity"
      class="record-card-identity"
    >
      <slot name="identity" />
    </header>
    <div class="record-card-body">
      <slot />
    </div>
    <footer
      v-if="$slots.actions"
      class="record-card-actions"
    >
      <slot name="actions" />
    </footer>
  </article>
</template>
