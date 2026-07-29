import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from './App'

describe('App', () => {
  it('builds and shows the upload UI', () => {
    render(<App />)
    expect(screen.getByText(/Guitar Transcriber/i)).toBeInTheDocument()
    expect(screen.getByTestId('file-upload-dropzone')).toBeInTheDocument()
    expect(screen.getByText(/drag & drop/i)).toBeInTheDocument()
  })
})
