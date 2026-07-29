import { useEffect, useRef, useState } from 'react'
import { FileUpload } from './components/FileUpload'
import { ProgressBar } from './components/ProgressBar'
import { TabRenderer } from './components/TabRenderer'
import { TabASCII } from './components/TabASCII'
import { AudioPlayer, type AudioPlayerHandle } from './components/AudioPlayer'
import { useTranscription } from './hooks/useTranscription'

function App() {
  const { state, upload } = useTranscription()
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)
  const audioPlayerRef = useRef<AudioPlayerHandle>(null)

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl)
    }
  }, [audioUrl])

  const handleFileSelected = (file: File) => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl(URL.createObjectURL(file))
    upload(file)
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-6 py-10">
      <h1 className="mb-6 text-3xl font-semibold">Guitar Transcriber</h1>

      <FileUpload onFileSelected={handleFileSelected} disabled={state.phase === 'uploading' || state.phase === 'processing'} />

      {state.phase === 'processing' && (
        <div className="mt-6">
          <p className="mb-2 text-sm text-gray-500">Transcribing…</p>
          <ProgressBar progress={state.progress} />
        </div>
      )}

      {state.phase === 'error' && (
        <p className="mt-6 rounded bg-red-50 p-3 text-red-700">{state.message}</p>
      )}

      {state.phase === 'done' && (
        <div className="mt-8 space-y-6">
          {audioUrl && <AudioPlayer ref={audioPlayerRef} src={audioUrl} onTimeUpdate={setCurrentTime} />}
          <TabRenderer
            tab={state.tab}
            currentTime={currentTime}
            onNoteClick={(time) => audioPlayerRef.current?.seek(time)}
          />
          <TabASCII tab={state.tab} />
          <a
            href={`/api/export/gp5/${state.jobId}`}
            download={`${state.jobId}.gp5`}
            className="inline-block rounded bg-purple-600 px-3 py-2 text-sm text-white hover:bg-purple-700"
          >
            Download Guitar Pro (.gp5)
          </a>
        </div>
      )}
    </div>
  )
}

export default App
