/** Split Markdown into prose and ```mermaid blocks, so diagrams can be drawn
 * while the rest is rendered as normal Markdown. Unclosed fences stay prose. */
export type DocPart = { kind: 'md'; text: string } | { kind: 'mermaid'; text: string }

const FENCE = /```mermaid[ \t]*\r?\n([\s\S]*?)\r?\n[ \t]*```/g

export function splitMermaid(md: string): DocPart[] {
  const parts: DocPart[] = []
  let last = 0
  for (const m of md.matchAll(FENCE)) {
    const before = md.slice(last, m.index)
    if (before.trim()) parts.push({ kind: 'md', text: before })
    parts.push({ kind: 'mermaid', text: m[1] })
    last = (m.index ?? 0) + m[0].length
  }
  const rest = md.slice(last)
  if (rest.trim()) parts.push({ kind: 'md', text: rest })
  return parts
}

/** Human titles for the LLD interview stages (keys come from the backend). */
export const STAGE_TITLES: Record<string, string> = {
  clarify: 'Clarify requirements',
  classes: 'Core classes',
  relationships: 'Relationships & methods',
  patterns: 'Patterns & principles',
  new_requirement: 'New requirement',
  done: 'Done',
}

export const RUBRIC_TITLES: Record<string, string> = {
  requirements: 'Requirements',
  class_design: 'Class design',
  solid: 'SOLID',
  extensibility: 'Extensibility',
  edge_cases: 'Edge cases',
}

/** Starting point for the class-diagram editor. */
export const DIAGRAM_TEMPLATE = `classDiagram
  class Example {
    +field: int
    +method() bool
  }
`
