import type { TabBar, TabResponse } from '../types/tab'
import { noteDisplayText } from './noteDisplay'

const STRING_LABELS: Record<number, string> = { 1: 'e', 2: 'B', 3: 'G', 4: 'D', 5: 'A', 6: 'E' }
const SUBDIVISIONS_PER_BEAT = 4
const BEATS_PER_BAR = 4
const SLOTS_PER_BAR = SUBDIVISIONS_PER_BEAT * BEATS_PER_BAR

function renderBar(bar: TabBar): string {
  const slots: Record<number, string[]> = {}
  for (let s = 1; s <= 6; s++) slots[s] = Array(SLOTS_PER_BAR).fill('-')

  for (const beat of bar.beats) {
    const slot = Math.round(beat.position * SUBDIVISIONS_PER_BEAT)
    if (slot >= SLOTS_PER_BAR) continue
    for (const note of beat.notes) {
      slots[note.string][slot] = noteDisplayText(note)
    }
  }

  const colWidths = Array.from({ length: SLOTS_PER_BAR }, (_, col) =>
    Math.max(...[1, 2, 3, 4, 5, 6].map((s) => slots[s][col].length)),
  )

  const lines: string[] = []
  for (let s = 1; s <= 6; s++) {
    const cells = colWidths.map((width, col) => {
      const cell = slots[s][col]
      return cell === '-' ? '-'.repeat(width) : cell + '-'.repeat(width - cell.length)
    })
    lines.push(`${STRING_LABELS[s]}|${cells.join('-')}-|`)
  }
  return lines.join('\n')
}

export function renderAsciiTab(tab: TabResponse): string {
  const header = `bpm: ${tab.bpm.toFixed(1)}   tuning: ${tab.tuning.join(' ')}\n`
  return header + tab.bars.map(renderBar).join('\n\n')
}
