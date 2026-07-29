import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useTranscription } from './useTranscription'
import { sampleTab } from '../test-utils/fixtures'

const TEST_POLL_INTERVAL_MS = 10

function jsonResponse(body: unknown, ok = true) {
  return Promise.resolve({
    ok,
    status: ok ? 200 : 500,
    json: () => Promise.resolve(body),
  } as Response)
}

describe('useTranscription', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('uploads a file, polls status, and lands on the result', async () => {
    const fetchMock = vi
      .fn()
      // POST /api/transcribe
      .mockImplementationOnce(() => jsonResponse({ job_id: 'abc123' }))
      // GET /api/status/abc123 -> still processing
      .mockImplementationOnce(() => jsonResponse({ job_id: 'abc123', status: 'processing', progress: 0.5, error: null }))
      // GET /api/status/abc123 -> done
      .mockImplementationOnce(() => jsonResponse({ job_id: 'abc123', status: 'done', progress: 1.0, error: null }))
      // GET /api/result/abc123
      .mockImplementationOnce(() => jsonResponse(sampleTab))

    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useTranscription(TEST_POLL_INTERVAL_MS))

    await act(async () => {
      await result.current.upload(new File(['data'], 'test.wav', { type: 'audio/wav' }))
    })

    expect(result.current.state.phase).toBe('processing')

    // Intermediate "processing" progress ticks land between fast polls in this
    // test (10ms interval) — just assert the terminal state is reached correctly.
    await waitFor(() => expect(result.current.state.phase).toBe('done'))
    expect(result.current.state).toMatchObject({ phase: 'done', tab: sampleTab, jobId: 'abc123' })
  })

  it('surfaces a failed job as an error', async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => jsonResponse({ job_id: 'xyz' }))
      .mockImplementationOnce(() =>
        jsonResponse({ job_id: 'xyz', status: 'failed', progress: 0.3, error: 'Audio too long' }),
      )

    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useTranscription(TEST_POLL_INTERVAL_MS))

    await act(async () => {
      await result.current.upload(new File(['data'], 'test.wav', { type: 'audio/wav' }))
    })

    await waitFor(() => expect(result.current.state.phase).toBe('error'))
    expect(result.current.state).toMatchObject({ phase: 'error', message: 'Audio too long' })
  })
})
