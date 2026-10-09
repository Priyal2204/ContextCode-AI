import React, { useState, useEffect, useRef } from 'react'
import { FolderOpen, GitBranch, Play, RefreshCw, BarChart2 } from 'lucide-react'
import { indexRepo, getIndexStatus, getStats, getDemoPath } from '../utils/api'
import IndexStatus from '../components/IndexStatus'

export default function HomePage() {
  const [repoPath, setRepoPath] = useState('')
  const [githubUrl, setGithubUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState(null)
  const [stats, setStats] = useState(null)
  const [error, setError] = useState('')
  const pollingRef = useRef(null)

  useEffect(() => {
    fetchStatus()
    fetchStats()
    return () => clearInterval(pollingRef.current)
  }, [])

  async function fetchStatus() {
    try {
      const r = await getIndexStatus()
      setStatus(r.data)
    } catch {}
  }

  async function fetchStats() {
    try {
      const r = await getStats()
      setStats(r.data)
    } catch {}
  }

  function startPolling() {
    clearInterval(pollingRef.current)
    pollingRef.current = setInterval(async () => {
      await fetchStatus()
      const r = await getIndexStatus().catch(() => null)
      if (!r) return
      if (r.data.state === 'done' || r.data.state === 'error') {
        clearInterval(pollingRef.current)
        fetchStats()
      }
    }, 1500)
  }

  async function handleIndex(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await indexRepo(githubUrl ? { github_url: githubUrl } : { repo_path: repoPath })
      startPolling()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to start indexing')
    } finally {
      setLoading(false)
    }
  }

  async function loadDemo() {
    try {
      const r = await getDemoPath()
      setRepoPath(r.data.path)
      setGithubUrl('')
    } catch {
      // fallback to relative path
      setRepoPath('demo_repo')
      setGithubUrl('')
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Repository Indexer</h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Load a Python Git repository to enable context-aware analysis
        </p>
      </div>

      {/* Connect form */}
      <div className="card p-5 space-y-4">
        <h2 className="font-semibold text-gray-900 dark:text-white flex items-center gap-2">
          <FolderOpen className="w-4 h-4" />
          Connect Repository
        </h2>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
              Local Path
            </label>
            <input
              className="input"
              placeholder="/path/to/your/repo"
              value={repoPath}
              onChange={e => { setRepoPath(e.target.value); setGithubUrl('') }}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
              GitHub URL
            </label>
            <input
              className="input"
              placeholder="https://github.com/user/repo"
              value={githubUrl}
              onChange={e => { setGithubUrl(e.target.value); setRepoPath('') }}
            />
          </div>
        </div>

        {error && (
          <p className="text-sm text-red-500 bg-red-50 dark:bg-red-950 p-2 rounded">{error}</p>
        )}

        <div className="flex gap-3">
          <button
            onClick={handleIndex}
            disabled={loading || (!repoPath && !githubUrl)}
            className="btn-primary flex items-center gap-2"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            {loading ? 'Starting...' : 'Index Repository'}
          </button>
          <button onClick={loadDemo} className="btn-secondary flex items-center gap-2">
            <GitBranch className="w-4 h-4" />
            Load Demo Repo
          </button>
        </div>
      </div>

      {/* Status */}
      {status && status.state !== 'idle' && (
        <div>
          <h2 className="font-semibold text-sm text-gray-700 dark:text-gray-300 mb-2">Indexing Status</h2>
          <IndexStatus status={status} />
        </div>
      )}

      {/* Stats */}
      {stats && (
        <div className="card p-5">
          <h2 className="font-semibold text-gray-900 dark:text-white flex items-center gap-2 mb-4">
            <BarChart2 className="w-4 h-4" />
            Dashboard Stats
          </h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <StatCard label="Total Analyses" value={stats.total_analyses} />
            <StatCard label="Thumbs Up" value={stats.thumbs_up} color="green" />
            <StatCard label="Thumbs Down" value={stats.thumbs_down} color="red" />
            <StatCard label="Avg Response" value={`${Math.round(stats.avg_response_time_ms || 0)}ms`} />
          </div>
          {stats.by_type && Object.keys(stats.by_type).length > 0 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {Object.entries(stats.by_type).map(([type, count]) => (
                <span key={type} className="text-xs px-2 py-1 rounded-full bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400">
                  {type}: {count}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Index stats from status */}
      {status?.state === 'done' && (
        <div className="card p-5">
          <h2 className="font-semibold text-gray-900 dark:text-white mb-3">Indexed Repository</h2>
          <p className="text-xs text-gray-500 mb-3 font-mono">{status.repo_path}</p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <StatCard label="Files" value={status.total_files} />
            <StatCard label="Functions" value={status.total_functions} />
            <StatCard label="Classes" value={status.total_classes} />
            <StatCard label="Commits" value={status.total_commits} />
          </div>
        </div>
      )}
    </div>
  )
}

function StatCard({ label, value, color }) {
  const colors = {
    green: 'text-green-600 dark:text-green-400',
    red: 'text-red-600 dark:text-red-400',
    default: 'text-gray-900 dark:text-white',
  }
  return (
    <div className="bg-gray-50 dark:bg-gray-800/50 rounded-lg p-3">
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <div className={`text-xl font-bold ${colors[color] || colors.default}`}>{value ?? '—'}</div>
    </div>
  )
}
