interface ProgressBarProps {
  progress: number // 0..1
}

export function ProgressBar({ progress }: ProgressBarProps) {
  const percent = Math.round(Math.min(Math.max(progress, 0), 1) * 100)

  return (
    <div
      className="h-3 w-full overflow-hidden rounded-full bg-gray-200"
      role="progressbar"
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className="h-full rounded-full bg-purple-500 transition-all duration-300 ease-out"
        style={{ width: `${percent}%` }}
      />
    </div>
  )
}
