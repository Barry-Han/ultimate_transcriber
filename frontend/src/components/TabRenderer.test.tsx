import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { TabRenderer } from './TabRenderer'
import { richTechniqueTab, sampleTab } from '../test-utils/fixtures'

describe('TabRenderer', () => {
  it('renders the sample tab as an SVG with a fret number for every note', () => {
    render(<TabRenderer tab={sampleTab} />)

    const svg = screen.getByTestId('tab-renderer-svg')
    expect(svg.tagName.toLowerCase()).toBe('svg')

    // one <text> per string label (6) + one per note (3) = 9
    const texts = svg.querySelectorAll('text')
    expect(texts.length).toBe(9)

    const frets = Array.from(texts).map((t) => t.textContent)
    expect(frets).toEqual(expect.arrayContaining(['2', '3', '7b2']))
  })

  it('renders every technique symbol correctly', () => {
    render(<TabRenderer tab={richTechniqueTab} />)

    const svg = screen.getByTestId('tab-renderer-svg')
    const texts = Array.from(svg.querySelectorAll('text')).map((t) => t.textContent)

    expect(texts).toEqual(
      expect.arrayContaining(['7b2', '5/', '7h', '5p', '7~', '3']),
    )
  })

  it('highlights the note under the playhead (currentTime) and no others', () => {
    // bpm 120 -> 0.5s/beat. Beat 0.0 notes span [0, 0.25s); beat 0.5 note spans [0.25, 0.75s).
    const { rerender } = render(<TabRenderer tab={sampleTab} currentTime={0.1} />)
    let active = screen.getAllByTestId(/^tab-note-/).filter((el) => el.dataset.active === 'true')
    expect(active).toHaveLength(2)
    expect(active.map((el) => el.textContent)).toEqual(expect.arrayContaining(['2', '3']))

    rerender(<TabRenderer tab={sampleTab} currentTime={0.3} />)
    active = screen.getAllByTestId(/^tab-note-/).filter((el) => el.dataset.active === 'true')
    expect(active).toHaveLength(1)
    expect(active[0].textContent).toBe('7b2')
  })

  it('seeks the audio to the note onset time when a note is clicked', async () => {
    const onNoteClick = vi.fn()
    render(<TabRenderer tab={sampleTab} onNoteClick={onNoteClick} />)

    // The bend note is at beat position 0.5, bpm 120 -> onset = 0.5 * (60/120) = 0.25s
    const bendNoteGroup = screen.getByText('7b2').closest('g')!
    await userEvent.click(bendNoteGroup)

    expect(onNoteClick).toHaveBeenCalledWith(0.25)
  })
})
