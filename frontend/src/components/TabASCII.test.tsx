import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { TabASCII } from './TabASCII'
import { sampleTab } from '../test-utils/fixtures'

describe('TabASCII', () => {
  it('renders ASCII tab text and copies it on button click', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.assign(navigator, { clipboard: { writeText } })

    render(<TabASCII tab={sampleTab} />)

    const pre = screen.getByTestId('tab-ascii-output')
    expect(pre.textContent).toContain('bpm: 120.0')
    expect(pre.textContent).toContain('7b2')

    await userEvent.click(screen.getByRole('button', { name: /copy/i }))
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining('7b2'))
  })

  it('downloads the ASCII text as a .txt file on button click', async () => {
    const createObjectURL = vi.fn().mockReturnValue('blob:mock-url')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    render(<TabASCII tab={sampleTab} />)
    await userEvent.click(screen.getByRole('button', { name: /download \.txt/i }))

    expect(createObjectURL).toHaveBeenCalledTimes(1)
    const blob = createObjectURL.mock.calls[0][0] as Blob
    expect(blob.type).toBe('text/plain')
    expect(clickSpy).toHaveBeenCalledTimes(1)
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:mock-url')

    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })
})
