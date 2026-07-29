const BEATS_PER_BAR = 4 // matches the fixed 4/4 assumption used throughout the tab formatter

export function noteTimeSeconds(barIndex: number, positionInBar: number, bpm: number): number {
  const secondsPerBeat = 60 / bpm
  return (barIndex * BEATS_PER_BAR + positionInBar) * secondsPerBeat
}

export function beatsToSeconds(beats: number, bpm: number): number {
  return beats * (60 / bpm)
}
