import { forwardRef, useImperativeHandle, useRef, useState } from 'react'

interface AudioPlayerProps {
  src: string
  onTimeUpdate?: (time: number) => void
}

export interface AudioPlayerHandle {
  seek: (time: number) => void
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return '0:00'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export const AudioPlayer = forwardRef<AudioPlayerHandle, AudioPlayerProps>(function AudioPlayer(
  { src, onTimeUpdate },
  ref,
) {
  const audioRef = useRef<HTMLAudioElement>(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)

  useImperativeHandle(ref, () => ({
    seek(time: number) {
      if (audioRef.current) {
        audioRef.current.currentTime = time
      }
    },
  }))

  const togglePlay = () => {
    const audio = audioRef.current
    if (!audio) return
    if (audio.paused) {
      audio.play()
      setIsPlaying(true)
    } else {
      audio.pause()
      setIsPlaying(false)
    }
  }

  return (
    <div className="flex items-center gap-3">
      <audio
        ref={audioRef}
        src={src}
        onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
        onTimeUpdate={(e) => {
          setCurrentTime(e.currentTarget.currentTime)
          onTimeUpdate?.(e.currentTarget.currentTime)
        }}
        onEnded={() => setIsPlaying(false)}
      />
      <button
        type="button"
        onClick={togglePlay}
        aria-label={isPlaying ? 'Pause' : 'Play'}
        className="rounded-full bg-purple-500 px-4 py-2 text-white hover:bg-purple-600"
      >
        {isPlaying ? 'Pause' : 'Play'}
      </button>
      <span className="text-sm text-gray-500">
        {formatTime(currentTime)} / {formatTime(duration)}
      </span>
    </div>
  )
})
