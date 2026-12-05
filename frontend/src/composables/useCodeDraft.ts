// Your code in the Workspace editor survives leaving the page, closing the browser, and
// restarting both servers. Two copies are kept:
//
// - localStorage, written 300 ms after you stop typing: instant and works offline, but it
//   belongs to one browser and one address (localhost:5173 and 127.0.0.1:5173 differ) and is
//   lost if you clear site data;
// - the database (PUT /api/problems/{slug}/code), 1.5 s after you stop typing: survives all
//   of that. Run and Submit also store the code there.
//
// Each copy carries a time, and on load the newer one wins. Pending saves are written at once
// when you leave the problem (route change, another problem, closing the tab), so the last
// keystrokes are never dropped. Untouched starter code is never sent to the server, so merely
// opening a problem doesn't mark it as attempted.
import { onBeforeUnmount, watch, type Ref } from 'vue'
import { api } from '@/api/client'

const LOCAL_MS = 300
const SERVER_MS = 1500

export interface SavedCode {
  last_code: string | null
  code_saved_at: string | null
}

export const draftKey = (slug: string, language: string) => `mocklc:draft:${slug}:${language}`
const atKey = (key: string) => `${key}:at`

/** Which code to show when a problem opens: the newer of the browser draft and the database
 * copy, else the starter. A draft saved before drafts had times (no `:at`) wins, as it used to. */
export function pickCode(local: string | null, localAt: number | null, saved: SavedCode, starter: string): string {
  const serverAt = saved.code_saved_at ? Date.parse(saved.code_saved_at) : null
  if (local !== null && (saved.last_code === null || localAt === null || serverAt === null || localAt >= serverAt)) {
    return local
  }
  return saved.last_code ?? starter
}

export function useCodeDraft(code: Ref<string>) {
  // The problem the editor currently holds. Captured per load, so a save that fires after you
  // switch problems can never write one problem's code into another's slot.
  let target: { slug: string; key: string; starter: string } | null = null
  let serverCopy: string | null = null // what the database has, to skip identical saves
  let localTimer: ReturnType<typeof setTimeout> | undefined
  let serverTimer: ReturnType<typeof setTimeout> | undefined

  function saveLocal() {
    if (!target) return
    localStorage.setItem(target.key, code.value)
    localStorage.setItem(atKey(target.key), String(Date.now()))
  }

  function saveServer(leaving = false) {
    if (!target) return
    const value = code.value
    if (value === serverCopy || (serverCopy === null && value === target.starter)) return
    const previous = serverCopy
    serverCopy = value
    // keepalive lets the request finish even while the tab is closing.
    api.saveCode(target.slug, value, leaving).catch(() => {
      serverCopy = previous // try again on the next edit; the browser copy still has it
    })
  }

  /** Write any pending save now (used when leaving the problem). */
  function flush() {
    clearTimeout(localTimer)
    clearTimeout(serverTimer)
    saveLocal()
    saveServer(true)
  }

  /** Show a problem's code: call when a (different) problem has loaded. */
  function load(slug: string, language: string, starter: string, saved: SavedCode) {
    if (target) flush() // the previous problem's last edits go to the previous problem
    const key = draftKey(slug, language)
    const local = localStorage.getItem(key)
    const localAt = Number(localStorage.getItem(atKey(key))) || null
    target = { slug, key, starter }
    serverCopy = saved.last_code
    code.value = pickCode(local, localAt, saved, starter)
  }

  /** Back to the starter code (the Reset button). The database copy follows on the next save. */
  function reset() {
    if (!target) return
    localStorage.removeItem(target.key)
    localStorage.removeItem(atKey(target.key))
    code.value = target.starter
  }

  watch(code, () => {
    if (!target) return
    clearTimeout(localTimer)
    clearTimeout(serverTimer)
    localTimer = setTimeout(saveLocal, LOCAL_MS)
    serverTimer = setTimeout(() => saveServer(), SERVER_MS)
  })

  window.addEventListener('pagehide', flush)
  onBeforeUnmount(() => {
    window.removeEventListener('pagehide', flush)
    flush()
  })

  return { load, reset, flush }
}
