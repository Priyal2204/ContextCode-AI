import React from 'react'
import { CheckCircle, Loader2, AlertCircle, FileCode, GitCommit, Box, Zap } from 'lucide-react'

export default function IndexStatus({ status }) {
  if (!status) return null

  const pct = status.progress_pct || 0
  const isDone = status.state === 'done'
  const isError = status.state === 'error'
  const isActive = !isDone && !isError && status.state !== 'idle'

  return (
    <div className="card p-4 space-y-3">
      {/* State header */}
      <div className="flex items-center gap-2">
        {isActive && <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />}
        {isDone && <CheckCircle className="w-4 h-4 text-green-500" />}
        {isError && <AlertCircle className="w-4 h-4 text-red-500" />}
        <span className="text-sm font-medium capitalize">{status.state.replace('_', ' ')}</span>
        {status.current_file && isActive && (
          <span className="text-xs text-gray-400 truncate ml-auto max-w-[200px]" title={status.current_file}>
            {status.current_file}
          </span>
        )}
      </div>

      {/* Progress bar */}
      {isActive && (
        <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-1.5">
          <div
            className="bg-blue-500 h-1.5 rounded-full transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      )}

      {/* Stats grid */}
      {(isDone || isActive) && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <Stat icon={FileCode} label="Files" value={`${status.processed_files}/${status.total_files}`} />
          <Stat icon={Zap} label="Functions" value={status.total_functions} />
          <Stat icon={Box} label="Chunks" value={status.total_chunks} />
          <Stat icon={GitCommit} label="Commits" value={status.total_commits} />
        </div>
      )}

      {/* Error */}
      {isError && status.error && (
        <p className="text-xs text-red-500 bg-red-50 dark:bg-red-950 p-2 rounded">{status.error}</p>
      )}

      {/* Timing */}
      {isDone && status.started_at && status.finished_at && (
        <p className="text-xs text-gray-400">
          Indexed in {(
            (new Date(status.finished_at) - new Date(status.started_at)) / 1000
          ).toFixed(1)}s
        </p>
      )}
    </div>
  )
}

function Stat({ icon: Icon, label, value }) {
  return (
    <div className="flex items-center gap-2 p-2 rounded-lg bg-gray-50 dark:bg-gray-800/50">
      <Icon className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
      <div>
        <div className="text-xs text-gray-500">{label}</div>
        <div className="font-semibold text-gray-900 dark:text-white">{value ?? '—'}</div>
      </div>
    </div>
  )
}
