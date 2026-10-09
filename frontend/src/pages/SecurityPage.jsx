import React, { useState } from 'react'
import { Shield, Zap, AlertTriangle } from 'lucide-react'
import { securityScan } from '../utils/api'
import AnalysisResult from '../components/AnalysisResult'
import { SAMPLE_INPUTS, SEVERITY_COLORS } from '../utils/helpers'
import clsx from 'clsx'

export default function SecurityPage() {
  const [diff, setDiff] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('repo')  // 'repo' | 'diff'

  async function handleSubmit(e) {
    e.preventDefault()
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const payload = mode === 'diff' ? { diff } : {}
      const res = await securityScan(payload)
      setResult(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Scan failed. Make sure the repository is indexed.')
    } finally {
      setLoading(false)
    }
  }

  const findings = result?.security_findings || []
  const bySeverity = findings.reduce((acc, f) => {
    acc[f.severity] = (acc[f.severity] || 0) + 1
    return acc
  }, {})

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <Shield className="w-6 h-6 text-orange-500" />
          Security Scanner
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Rule-based detection of common Python security vulnerabilities
        </p>
      </div>

      <div className="card p-5 space-y-4">
        {/* Mode toggle */}
        <div className="flex rounded-lg bg-gray-100 dark:bg-gray-800 p-1 gap-1 w-fit">
          {['repo', 'diff'].map(m => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={clsx(
                'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
                mode === m
                  ? 'bg-white dark:bg-gray-900 text-gray-900 dark:text-white shadow-sm'
                  : 'text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
              )}
            >
              {m === 'repo' ? 'Full Repo' : 'Diff Only'}
            </button>
          ))}
        </div>

        {mode === 'diff' && (
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-medium text-gray-600 dark:text-gray-400">Diff to scan</label>
              <button
                type="button"
                onClick={() => setDiff(SAMPLE_INPUTS.bug3_diff.diff)}
                className="text-xs text-blue-500 hover:underline flex items-center gap-1"
              >
                <Zap className="w-3 h-3" />
                Load Sample
              </button>
            </div>
            <textarea
              className="textarea min-h-[150px]"
              placeholder="Paste unified diff here..."
              value={diff}
              onChange={e => setDiff(e.target.value)}
            />
          </div>
        )}

        {error && (
          <p className="text-sm text-red-500 bg-red-50 dark:bg-red-950 p-3 rounded">{error}</p>
        )}

        <button
          onClick={handleSubmit}
          disabled={loading || (mode === 'diff' && !diff.trim())}
          className="btn-primary w-full flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Scanning...
            </>
          ) : (
            <>
              <Shield className="w-4 h-4" />
              {mode === 'repo' ? 'Scan Repository' : 'Scan Diff'}
            </>
          )}
        </button>
      </div>

      {/* Finding summary */}
      {findings.length > 0 && (
        <div className="card p-4">
          <h2 className="font-semibold text-sm mb-3 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-orange-500" />
            {findings.length} Security Issue{findings.length !== 1 ? 's' : ''} Found
          </h2>
          <div className="flex gap-2 flex-wrap mb-4">
            {Object.entries(bySeverity).map(([sev, count]) => (
              <span key={sev} className={clsx('px-2 py-1 rounded text-xs font-medium', SEVERITY_COLORS[sev])}>
                {sev}: {count}
              </span>
            ))}
          </div>
        </div>
      )}

      {result && <AnalysisResult result={result} />}
    </div>
  )
}
