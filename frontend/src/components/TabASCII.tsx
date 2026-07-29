import { useState } from 'react'
import type { TabResponse } from '../types/tab'
import { renderAsciiTab } from '../lib/renderAsciiTab'

interface TabASCIIProps {
  tab: TabResponse
}

function downloadTextFile(filename: string, text: string) {
  const blob = new Blob([text], { type: 'text/plain' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function TabASCII({ tab }: TabASCIIProps) {
  const [copied, setCopied] = useState(false)
  const text = renderAsciiTab(tab)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="relative">
      <div className="absolute right-2 top-2 flex gap-2">
        <button
          type="button"
          onClick={handleCopy}
          className="rounded bg-gray-700 px-2 py-1 text-xs text-white hover:bg-gray-600"
        >
          {copied ? 'Copied!' : 'Copy'}
        </button>
        <button
          type="button"
          onClick={() => downloadTextFile('tab.txt', text)}
          className="rounded bg-gray-700 px-2 py-1 text-xs text-white hover:bg-gray-600"
        >
          Download .txt
        </button>
      </div>
      <pre
        data-testid="tab-ascii-output"
        className="overflow-x-auto rounded bg-gray-900 p-4 font-mono text-sm text-gray-100"
      >
        {text}
      </pre>
    </div>
  )
}
