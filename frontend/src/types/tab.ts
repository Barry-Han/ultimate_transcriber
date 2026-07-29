export type Technique = 'bend' | 'slide' | 'hammer-on' | 'pull-off' | 'vibrato' | null

export interface TabNote {
  string: number
  fret: number
  technique: Technique
  duration: number
  bend_amount: number | null
}

export interface TabBeat {
  position: number
  notes: TabNote[]
}

export interface TabBar {
  time_signature: string
  beats: TabBeat[]
}

export interface TabResponse {
  bpm: number
  tuning: string[]
  bars: TabBar[]
}

export type JobStatusValue = 'queued' | 'processing' | 'done' | 'failed'

export interface StatusResponse {
  job_id: string
  status: JobStatusValue
  progress: number
  error: string | null
}
