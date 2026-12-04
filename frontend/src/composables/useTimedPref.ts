// "Time my attempts" preference (optional timer). Chosen before opening a problem: on the
// Problems page, or with "Start timer" inside the workspace. Stored in localStorage, so it
// stays as you left it; it applies only when a NEW attempt starts (an attempt that is
// already open keeps whatever it began with).
import { ref, watch } from 'vue'

const KEY = 'mocklc:timed'
const timed = ref(readPref())

function readPref(): boolean {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

watch(timed, (v) => {
  try {
    localStorage.setItem(KEY, v ? '1' : '0')
  } catch {
    /* storage blocked: keep it for this tab only */
  }
})

export function useTimedPref() {
  return timed
}
