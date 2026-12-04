import { reactive } from 'vue'

/** A single floating tooltip that follows the pointer (shared by the charts). */
export function useTooltip() {
  const tip = reactive({ visible: false, x: 0, y: 0, lines: [] as string[] })

  function show(e: MouseEvent | FocusEvent, lines: string[]) {
    const target = e.currentTarget as Element | null
    if ('clientX' in e) {
      tip.x = e.clientX + 12
      tip.y = e.clientY + 12
    } else if (target) {
      const r = target.getBoundingClientRect()
      tip.x = r.right + 8
      tip.y = r.top
    }
    // Keep it on screen near the right edge.
    if (tip.x > window.innerWidth - 200) tip.x -= 220
    tip.lines = lines
    tip.visible = true
  }

  function hide() {
    tip.visible = false
  }

  return { tip, show, hide }
}
