<script setup lang="ts">
// Settings (Phase 8; no mockup, built from the same Bento pieces as LLD and History).
// Which AI answers code reviews, Need Help, the tutor chat and the LLD interviewer.
//
// Security: API keys never come to the browser and are never typed here. The backend only
// reports which providers *have* a key (`configured`); keys are added to the repo-root .env
// by hand. This page stores just the provider name and model name (settings row).
import { computed, onMounted, ref } from 'vue'
import { ApiError, api } from '@/api/client'
import type { LlmProviderInfo, LlmStatus } from '@/api/types'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'

const status = ref<LlmStatus | null>(null)
const loadError = ref<string | null>(null)
const selected = ref<string>('anthropic')
const model = ref('')
const models = ref<string[]>([])
const busy = ref<'save' | 'test' | 'models' | 'reset' | null>(null)
const message = ref<{ ok: boolean; text: string } | null>(null)

const info = computed<LlmProviderInfo | undefined>(() => status.value?.providers.find((p) => p.key === selected.value))
const inUse = computed(() => {
  const s = status.value
  if (!s) return ''
  if (s.test_mode) return 'OFFLINE FAKE AI (TEST MODE)'
  const label = s.providers.find((p) => p.key === s.provider)?.label ?? s.provider
  return `${label} · ${s.model ?? 'no model picked'}`
})

function errText(e: unknown) {
  return e instanceof ApiError ? e.message : 'Could not reach the server.'
}

function apply(s: LlmStatus) {
  status.value = s
  selected.value = s.provider === 'fake' ? 'anthropic' : s.provider
  model.value = s.provider === 'fake' ? '' : (s.model ?? '')
}

onMounted(async () => {
  try {
    apply(await api.llmStatus())
  } catch (e) {
    loadError.value = errText(e)
  }
})

function pick(p: LlmProviderInfo) {
  if (p.key === selected.value) return
  selected.value = p.key
  models.value = []
  message.value = null
  // The model in use when returning to the current provider, else the provider's default.
  model.value = status.value?.provider === p.key ? (status.value.model ?? '') : (p.default_model ?? '')
}

/** Arrow keys move the choice, like native radio buttons. */
function onKey(e: KeyboardEvent, i: number) {
  const list = status.value?.providers ?? []
  const step = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? -1 : 0
  if (!step || !list.length) return
  e.preventDefault()
  const next = list[(i + step + list.length) % list.length]
  pick(next)
  ;(document.getElementById(`prov-${next.key}`) as HTMLElement | null)?.focus()
}

async function run(kind: 'save' | 'test' | 'models' | 'reset', fn: () => Promise<void>) {
  busy.value = kind
  message.value = null
  try {
    await fn()
  } catch (e) {
    message.value = { ok: false, text: errText(e) }
  } finally {
    busy.value = null
  }
}

const save = () => run('save', async () => {
  apply(await api.llmChoose(selected.value, model.value.trim() || null))
  message.value = { ok: true, text: `Saved. New AI requests use ${inUse.value}.` }
})
const test = () => run('test', async () => {
  const r = await api.llmTest(selected.value, model.value.trim())
  message.value = { ok: true, text: `Connected. The model replied: "${r.reply}"` }
})
const loadModels = () => run('models', async () => {
  models.value = (await api.llmModels(selected.value)).models
  message.value = { ok: true, text: `${models.value.length} models available. Start typing in the model box to pick one.` }
})
const reset = () => run('reset', async () => {
  apply(await api.llmChoose(null, null))
  message.value = { ok: true, text: `Back to the .env defaults: ${inUse.value}.` }
})
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard tone="tint" class="title">
        <p class="m mu" style="margin: 0">SETTINGS</p>
        <h1 class="d" style="margin: 0; font-size: 84px">CHOOSE<br />YOUR AI.</h1>
        <p class="mu" style="margin: 0; font-size: 14px; max-width: 46ch">
          Code review, Need Help, the tutor chat and the LLD interviewer all use the AI picked here.
        </p>
      </GlassCard>

      <GlassCard tone="inner" class="now">
        <p class="m mu" style="margin: 0">IN USE NOW</p>
        <p v-if="status" class="d" style="margin: 0; font-size: 40px" data-testid="in-use">{{ inUse }}</p>
        <p v-else-if="loadError" class="error-box">{{ loadError }}</p>
        <p class="mu small" style="margin: 0">
          API keys live only in the repo-root <code>.env</code> file. They are never sent to this page or saved in the
          database. After editing <code>.env</code>, restart the backend.
        </p>
        <p v-if="status?.test_mode" class="small" style="margin: 0; color: #c8784e">
          LLM_PROVIDER=fake is set, so every AI answer is canned offline text whatever you pick here.
        </p>
      </GlassCard>

      <GlassCard v-if="status" tone="dark" class="ai">
        <p class="m mu" style="margin: 0">AI PROVIDER</p>
        <div class="providers" role="radiogroup" aria-label="AI provider">
          <button v-for="(p, i) in status.providers" :id="`prov-${p.key}`" :key="p.key" type="button" role="radio"
                  class="pill-row prov" :class="{ on: p.key === selected }" :aria-checked="p.key === selected"
                  :tabindex="p.key === selected ? 0 : -1" @click="pick(p)" @keydown="onKey($event, i)">
            <span class="name">{{ p.label }}</span>
            <span v-if="p.free_tier" class="m tag">FREE TIER</span>
            <span class="m" :class="p.configured ? 'ok' : 'mu'">{{ p.configured ? 'KEY SET' : 'NO KEY' }}</span>
          </button>
        </div>

        <div v-if="info" class="detail">
          <div v-if="!info.configured" class="setup gi">
            <p style="margin: 0"><b>To use {{ info.label }}:</b></p>
            <ol>
              <li>
                Create an API key
                <a v-if="info.key_url" :href="info.key_url" target="_blank" rel="noopener noreferrer">here ↗</a>
                <span v-else>with the service you chose (e.g. OpenRouter or Groq; several offer free models)</span>.
              </li>
              <li>
                Add it to the repo-root <code>.env</code>:
                <pre>{{ info.key_env }}=your-key-here<template v-if="info.key === 'openai_compatible'">
OPENAI_COMPATIBLE_BASE_URL=https://openrouter.ai/api/v1</template></pre>
              </li>
              <li>Restart the backend, then come back here.</li>
            </ol>
          </div>

          <label class="m mu" for="model">MODEL</label>
          <div class="model-row">
            <input id="model" v-model="model" list="model-list" autocomplete="off" spellcheck="false"
                   :placeholder="info.default_model ?? 'model name, e.g. from the provider\'s docs'" />
            <datalist id="model-list">
              <option v-for="m in models" :key="m" :value="m" />
            </datalist>
            <button type="button" class="btn-secondary btn-sm" :disabled="!info.configured || busy !== null"
                    @click="loadModels">{{ busy === 'models' ? 'Loading…' : 'Load models' }}</button>
          </div>
          <p class="mu small" style="margin: 0">
            Smaller and free models answer faster but review code less carefully. If one returns broken output,
            the app retries once, then asks you to try again.
          </p>

          <div class="actions">
            <button type="button" class="btn-primary btn-sm" :disabled="busy !== null || !model.trim() || !info.configured"
                    :title="info.configured ? undefined : 'Add the key for this provider to .env first'" @click="save">
              {{ busy === 'save' ? 'Saving…' : 'Save' }}
            </button>
            <button type="button" class="btn-secondary btn-sm" :disabled="busy !== null || !model.trim() || !info.configured"
                    title="Sends one tiny request to check the key and model" @click="test">
              {{ busy === 'test' ? 'Testing…' : 'Test connection' }}
            </button>
            <button type="button" class="btn-secondary btn-sm" :disabled="busy !== null" @click="reset">
              Use .env defaults
            </button>
          </div>
          <p class="msg small" role="status" aria-live="polite" :class="message?.ok ? 'ok' : 'bad'">{{ message?.text }}</p>
        </div>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.title {
  grid-column: span 2;
  padding: 32px 34px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.now {
  grid-column: span 2;
  padding: 28px 30px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.ai {
  grid-column: span 4;
  padding: 28px 30px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
  gap: 16px 28px;
}
.ai > p {
  grid-column: 1 / -1;
}
.providers {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.prov {
  min-height: 52px;
  border: 1px solid transparent;
  color: #f1e6cf;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.prov .name {
  flex: 1;
  font-weight: 600;
  font-size: 14px;
}
.prov.on {
  background: #f1e6cf;
  color: #0a0a0b;
}
.prov.on .mu,
.prov.on .ok {
  color: #0a0a0b;
}
.prov:hover:not(.on) {
  border-color: rgba(241, 230, 207, 0.38);
}
.tag {
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid currentColor;
}
.ok {
  color: #f1e6cf;
}
.detail {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.setup {
  padding: 16px 20px;
  border-radius: 20px;
  font-size: 13px;
}
.setup ol {
  margin: 8px 0 0;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.setup a {
  color: #c8784e;
  text-decoration: underline;
}
.model-row {
  display: flex;
  gap: 10px;
}
.model-row input {
  flex: 1;
  min-width: 0;
  height: 44px;
  padding: 0 18px;
  border-radius: 999px;
  border: 1px solid rgba(241, 230, 207, 0.16);
  background: rgba(241, 230, 207, 0.08);
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
}
.model-row input:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.msg {
  margin: 0;
  min-height: 1.5em;
}
.msg.bad {
  color: #c8784e;
}
.small {
  font-size: 13px;
}
@media (max-width: 1100px) {
  .title,
  .now,
  .ai {
    grid-column: span 2;
  }
  .ai {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
