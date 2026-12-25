<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue'

const props = defineProps<{
  id: string
  number: string | number
  title: string
  caption: string
  source?: string
  ariaLabel?: string
}>()

const expanded = ref(false)
const dialogEl = ref<HTMLDialogElement | null>(null)
const triggerEl = ref<HTMLButtonElement | null>(null)

function open() {
  expanded.value = true
  nextTick(() => {
    dialogEl.value?.showModal()
  })
}

function close() {
  if (dialogEl.value?.open) {
    dialogEl.value.close()
  }
  expanded.value = false
  triggerEl.value?.focus()
}

function onBackdropClick(e: MouseEvent) {
  if (e.target === dialogEl.value) {
    close()
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && expanded.value) {
    close()
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <figure :id="props.id" class="vk-figure">
    <div class="vk-figure-frame">
      <div class="vk-figure-stage" role="img" :aria-label="props.ariaLabel || props.title">
        <slot />
      </div>
    </div>

    <figcaption class="vk-figure-caption">
      <div class="vk-figure-meta">
        <span>
          <strong>Figure {{ props.number }}. {{ props.title }}.</strong>
          {{ props.caption }}
          <span v-if="props.source" class="vk-figure-source"> {{ props.source }}</span>
        </span>
        <button
          ref="triggerEl"
          type="button"
          class="vk-figure-zoom"
          :aria-label="`Enlarge Figure ${props.number}: ${props.title}`"
          title="Enlarge figure"
          @click="open"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
          <span>Enlarge</span>
        </button>
      </div>
    </figcaption>

    <dialog
      ref="dialogEl"
      class="vk-figure-dialog"
      :aria-label="`Figure ${props.number}: ${props.title}`"
      @click="onBackdropClick"
      @cancel.prevent="close"
    >
      <div class="vk-figure-dialog-inner">
        <div class="vk-figure-dialog-bar">
          <span class="vk-figure-dialog-title">Figure {{ props.number }}. {{ props.title }}</span>
          <button type="button" class="vk-figure-close" aria-label="Close enlarged figure" @click="close">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
            <span>Close</span>
          </button>
        </div>
        <div class="vk-figure-dialog-stage">
          <slot />
        </div>
        <p class="vk-figure-dialog-caption">
          {{ props.caption }}
          <span v-if="props.source" class="vk-figure-source"> {{ props.source }}</span>
        </p>
      </div>
    </dialog>
  </figure>
</template>
