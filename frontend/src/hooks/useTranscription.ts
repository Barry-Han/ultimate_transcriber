import { useCallback, useEffect, useRef, useState } from 'react'
import type { StatusResponse, TabResponse } from '../types/tab'

const POLL_INTERVAL_MS = 2000

export type TranscriptionState =
  | { phase: 'idle' }
  | { phase: 'uploading' }
  | { phase: 'processing'; progress: number }
  | { phase: 'done'; tab: TabResponse; jobId: string }
  | { phase: 'error'; message: string }

async function errorMessage(res: Response, fallback: string): Promise<string> {
  try {
    const body = await res.json()
    return body.detail ?? fallback
  } catch {
    return fallback
  }
}

export function useTranscription(pollIntervalMs: number = POLL_INTERVAL_MS) {
  const [state, setState] = useState<TranscriptionState>({ phase: 'idle' })
  const pollHandle = useRef<ReturnType<typeof setInterval> | null>(null)

  const stopPolling = useCallback(() => {
    if (pollHandle.current !== null) {
      clearInterval(pollHandle.current)
      pollHandle.current = null
    }
  }, [])

  useEffect(() => stopPolling, [stopPolling])

  const pollStatus = useCallback(
    (jobId: string) => {
      pollHandle.current = setInterval(async () => {
        try {
          const res = await fetch(`/api/status/${jobId}`)
          if (!res.ok) {
            stopPolling()
            setState({ phase: 'error', message: await errorMessage(res, 'Status check failed') })
            return
          }
          const status: StatusResponse = await res.json()

          if (status.status === 'done') {
            stopPolling()
            const resultRes = await fetch(`/api/result/${jobId}`)
            if (!resultRes.ok) {
              setState({ phase: 'error', message: await errorMessage(resultRes, 'Fetching result failed') })
              return
            }
            const tab: TabResponse = await resultRes.json()
            setState({ phase: 'done', tab, jobId })
          } else if (status.status === 'failed') {
            stopPolling()
            setState({ phase: 'error', message: status.error ?? 'Transcription failed' })
          } else {
            setState({ phase: 'processing', progress: status.progress })
          }
        } catch (err) {
          stopPolling()
          setState({ phase: 'error', message: err instanceof Error ? err.message : String(err) })
        }
      }, pollIntervalMs)
    },
    [stopPolling, pollIntervalMs],
  )

  const upload = useCallback(
    async (file: File) => {
      stopPolling()
      setState({ phase: 'uploading' })
      try {
        const formData = new FormData()
        formData.append('file', file)
        const res = await fetch('/api/transcribe', { method: 'POST', body: formData })
        if (!res.ok) {
          setState({ phase: 'error', message: await errorMessage(res, `Upload failed (${res.status})`) })
          return
        }
        const { job_id }: { job_id: string } = await res.json()
        setState({ phase: 'processing', progress: 0 })
        pollStatus(job_id)
      } catch (err) {
        setState({ phase: 'error', message: err instanceof Error ? err.message : String(err) })
      }
    },
    [pollStatus, stopPolling],
  )

  return { state, upload }
}
