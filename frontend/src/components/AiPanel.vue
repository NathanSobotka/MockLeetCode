<script setup lang="ts">
// The workspace "ASK CLAUDE" card (AppWorkspace.dc.html). Hosts the tutor chat (always
// there, never affects the score), Need Help (hidden until asked for; each level adds to
// the struggle score) and the walkthrough (only after Give Up).
// "Next hint" only *opens* Need Help: the level never rises without pressing its button.
import { ref } from 'vue'
import ChatPanel from './ChatPanel.vue'
import HelpPanel from './HelpPanel.vue'
import WalkthroughPanel from './WalkthroughPanel.vue'

const props = defineProps<{
  tab: 'chat' | 'help' | 'walk'
  helpRevealed: boolean
  walkRevealed?: boolean
  sessionId: number | null
  code: string
  finished: boolean
  helpLevel?: number
  failingInput?: string | null
}>()
const emit = defineEmits<{
  'update:tab': [tab: 'chat' | 'help' | 'walk']
  openHelp: []
  levelChanged: [level: number]
}>()

const chat = ref<InstanceType<typeof ChatPanel> | null>(null)
/** Switch to the chat and send a prepared question (used by "Ask Claude why"). */
function ask(text: string) {
  emit('update:tab', 'chat')
  chat.value?.ask(text)
}
defineExpose({ ask })
const whyText = () => `Why does my code fail on ${props.failingInput}?`
</script>

<template>
  <div class="ai">
    <div class="head">
      <h2 class="d" style="margin: 0; font-size: 32px">ASK CLAUDE</h2>
      <span class="m mu" :title="`Help level ${helpLevel ?? 0} of 5`">HINTS {{ helpLevel ?? 0 }}/5</span>
    </div>
    <p v-if="tab === 'chat'" class="mu blurb">Stuck? Ask for a nudge — Claude sees your code but won't hand over the answer.</p>

    <div class="pills">
      <template v-if="tab === 'chat'">
        <button v-if="failingInput" type="button" class="m pill why" :disabled="sessionId === null" @click="ask(whyText())">
          Why does {{ failingInput }} fail?
        </button>
        <button type="button" class="m pill"
                title="Hints one level at a time (each level adds to the struggle score)" @click="emit('openHelp')">
          {{ helpRevealed ? 'Hints' : 'Next hint' }}
        </button>
      </template>
      <button v-else type="button" class="m pill" @click="emit('update:tab', 'chat')">← Chat</button>
      <button v-if="tab === 'chat' && walkRevealed" type="button" class="m pill"
              @click="emit('update:tab', 'walk')">Walkthrough</button>
      <button v-if="tab === 'walk' && helpRevealed" type="button" class="m pill"
              @click="emit('update:tab', 'help')">Hints</button>
      <button v-if="tab === 'help' && walkRevealed" type="button" class="m pill"
              @click="emit('update:tab', 'walk')">Walkthrough</button>
    </div>

    <ChatPanel v-show="tab === 'chat'" ref="chat" :session-id="sessionId" :code="code" @open-help="emit('openHelp')" />
    <div v-if="helpRevealed" v-show="tab === 'help'" class="scroll">
      <HelpPanel embedded :session-id="sessionId" :code="code" :finished="finished"
                 @level-changed="(l) => emit('levelChanged', l)" />
    </div>
    <div v-if="walkRevealed" v-show="tab === 'walk'" class="scroll">
      <WalkthroughPanel :session-id="sessionId" :code="code" />
    </div>
  </div>
</template>

<style scoped>
.ai {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  min-height: 0;
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.blurb {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}
.pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
/* Looks like the mockup's 8px x 12px suggestion pill; the 44px hit area comes from
   transparent vertical padding absorbed by negative margins. */
.pill {
  padding: 8px 12px;
  border: 0;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.25);
  color: #f1e6cf;
  cursor: pointer;
  box-shadow: 0 0 0 0 transparent;
  position: relative;
}
.pill::after {
  content: '';
  position: absolute;
  inset: -7px 0;
}
.pill:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.why {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
</style>
