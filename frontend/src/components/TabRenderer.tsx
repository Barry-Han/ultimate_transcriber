import type { TabResponse } from '../types/tab'
import { noteDisplayText } from '../lib/noteDisplay'
import { beatsToSeconds, noteTimeSeconds } from '../lib/timing'

interface TabRendererProps {
  tab: TabResponse
  currentTime?: number
  onNoteClick?: (time: number) => void
}

const STRING_LABELS = ['e', 'B', 'G', 'D', 'A', 'E']
const BAR_WIDTH = 220
const STRING_GAP = 24
const TOP_MARGIN = 20
const LEFT_MARGIN = 30

// 6 string lines, fret numbers + technique symbols (b/h/p/~/－) positioned by
// beat, bends in amber, every other technique/plain note in blue. The
// playhead (currentTime) highlights the active note; clicking a note seeks.
export function TabRenderer({ tab, currentTime, onNoteClick }: TabRendererProps) {
  const width = LEFT_MARGIN + tab.bars.length * BAR_WIDTH + 20
  const height = TOP_MARGIN + STRING_GAP * 5 + 20

  return (
    <div className="w-full overflow-x-auto">
      <svg
        role="img"
        aria-label="Guitar tablature"
        data-testid="tab-renderer-svg"
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
      >
        {STRING_LABELS.map((label, i) => (
          <g key={label}>
            <text x={4} y={TOP_MARGIN + i * STRING_GAP + 4} fontSize={12} fill="currentColor">
              {label}
            </text>
            <line
              x1={LEFT_MARGIN}
              x2={width - 10}
              y1={TOP_MARGIN + i * STRING_GAP}
              y2={TOP_MARGIN + i * STRING_GAP}
              stroke="currentColor"
              strokeOpacity={0.4}
            />
          </g>
        ))}

        {tab.bars.map((bar, barIndex) => {
          const barX = LEFT_MARGIN + barIndex * BAR_WIDTH
          return (
            <g key={barIndex}>
              <line x1={barX} x2={barX} y1={TOP_MARGIN - 8} y2={TOP_MARGIN + STRING_GAP * 5 + 8} stroke="currentColor" />
              {bar.beats.flatMap((beat) =>
                beat.notes.map((note, noteIndex) => {
                  const x = barX + 10 + (beat.position / 4) * (BAR_WIDTH - 20)
                  const y = TOP_MARGIN + (note.string - 1) * STRING_GAP
                  const isBend = note.technique === 'bend'

                  const onsetSeconds = noteTimeSeconds(barIndex, beat.position, tab.bpm)
                  const durationSeconds = beatsToSeconds(note.duration, tab.bpm)
                  const isActive =
                    currentTime != null && currentTime >= onsetSeconds && currentTime < onsetSeconds + durationSeconds

                  const label = noteDisplayText(note)
                  const key = `${beat.position}-${note.string}-${noteIndex}`

                  return (
                    <g
                      key={key}
                      data-testid={`tab-note-${key}`}
                      data-active={isActive || undefined}
                      onClick={() => onNoteClick?.(onsetSeconds)}
                      style={{ cursor: onNoteClick ? 'pointer' : undefined }}
                    >
                      {isActive && (
                        <rect
                          x={x - 8}
                          y={y - 8}
                          width={16}
                          height={16}
                          rx={3}
                          fill="#facc15"
                          fillOpacity={0.35}
                        />
                      )}
                      <text x={x} y={y + 4} fontSize={12} textAnchor="middle" fill={isBend ? '#d97706' : '#2563eb'}>
                        {label}
                      </text>
                    </g>
                  )
                }),
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}
