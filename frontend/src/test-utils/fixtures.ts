import type { TabResponse } from '../types/tab'

export const richTechniqueTab: TabResponse = {
  bpm: 100,
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'],
  bars: [
    {
      time_signature: '4/4',
      beats: [
        { position: 0.0, notes: [{ string: 1, fret: 7, technique: 'bend', bend_amount: 2, duration: 0.25 }] },
        { position: 0.25, notes: [{ string: 2, fret: 5, technique: 'slide', bend_amount: null, duration: 0.25 }] },
        { position: 0.5, notes: [{ string: 3, fret: 7, technique: 'hammer-on', bend_amount: null, duration: 0.25 }] },
        { position: 0.75, notes: [{ string: 4, fret: 5, technique: 'pull-off', bend_amount: null, duration: 0.25 }] },
        { position: 1.0, notes: [{ string: 5, fret: 7, technique: 'vibrato', bend_amount: null, duration: 0.25 }] },
        { position: 1.25, notes: [{ string: 6, fret: 3, technique: null, bend_amount: null, duration: 0.25 }] },
      ],
    },
  ],
}

export const sampleTab: TabResponse = {
  bpm: 120,
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'],
  bars: [
    {
      time_signature: '4/4',
      beats: [
        {
          position: 0.0,
          notes: [
            { string: 3, fret: 2, technique: null, duration: 0.5, bend_amount: null },
            { string: 2, fret: 3, technique: null, duration: 0.5, bend_amount: null },
          ],
        },
        {
          position: 0.5,
          notes: [{ string: 1, fret: 7, technique: 'bend', bend_amount: 2, duration: 1.0 }],
        },
      ],
    },
  ],
}
