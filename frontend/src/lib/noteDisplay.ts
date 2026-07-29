import type { TabNote } from '../types/tab'

// Shared by TabRenderer (SVG) and TabASCII (plain text) so the "fret + symbol"
// formatting rule lives in exactly one place.
export function noteDisplayText(note: TabNote): string {
  const fret = String(note.fret)
  switch (note.technique) {
    case 'bend':
      return note.bend_amount != null ? `${fret}b${Math.round(note.bend_amount)}` : `${fret}b`
    case 'slide':
      return `${fret}/`
    case 'hammer-on':
      return `${fret}h`
    case 'pull-off':
      return `${fret}p`
    case 'vibrato':
      return `${fret}~`
    default:
      return fret
  }
}
