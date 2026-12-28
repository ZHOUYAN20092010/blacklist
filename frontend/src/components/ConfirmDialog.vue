<script setup lang="ts">
import { confirmState, settleConfirm } from '@/utils/confirm'
</script>

<template>
  <Transition name="mask">
    <div v-if="confirmState.open" class="dialog-mask" @click.self="settleConfirm(false)">
      <div class="dialog-card" role="dialog" aria-modal="true" :aria-label="confirmState.title">
        <h3 class="dialog-title">{{ confirmState.title }}</h3>
        <p class="dialog-message">{{ confirmState.message }}</p>
        <div class="dialog-actions">
          <button type="button" class="btn btn-ghost" @click="settleConfirm(false)">取消</button>
          <button
            type="button"
            class="btn"
            :class="confirmState.danger ? 'btn-danger' : 'btn-primary'"
            @click="settleConfirm(true)"
          >
            {{ confirmState.confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>
