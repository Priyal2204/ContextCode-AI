import React, { useState } from 'react'
import { GitPullRequest, Zap, ChevronDown } from 'lucide-react'
import { reviewPR } from '../utils/api'
import AnalysisResult from '../components/AnalysisResult'
import { SAMPLE_INPUTS } from '../utils/helpers'

function SimpleDiffViewer({ diff }) {
  if (!diff) return null
  const lines = diff.split('\n')
  return (
    <div className="rounded-lg overflow-auto border border-gray-200 dark:border-gray-700 bg-gray-950 text-xs font-mono max-h-64">
      {lines.map((line, i) => {
        let cls = 'text-gray-400'
        if (line.startsWith('+++') || line.startsWith('---')) cls = 'text-gray-500'
        else if (line.startsWith('+')) cls = 'bg-green-900/40 text-green-300'
        else if (line.startsWith('-')) cls = 'bg-red-900/40 text-red-300'
        else if (line.startsWith('@@')) cls = 'text-blue-400 bg-blue-900/20'
        return (
          <div key={i} className={`px-3 py-0.5 whitespace-pre ${cls}`}>
            {line || ' '}
          </div>
        )
      })}
    </div>
  )
}

export default function ReviewPage() {
  const [diff, setDiff] = useState('')
  const [description, setDescription] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [showPreview, setShowPreview] = useState(false)
  const [showSamples, setShowSamples] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (!diff.trim()) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await reviewPR({ diff, description })
      setResult(res.data)
      setShowPreview(false)
    } catch (err) {
      setError(err.response?.data?.detail || 'Review failed. Make sure the repository is indexed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <GitPullRequest className="w-6 h-6 text-purple-500" />
          PR / Diff Review
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Paste a unified diff for security, regression and convention analysis
        </p>
      </div>

      <form onSubmit={handleSubmit} className="card p-5 space-y-4">
        <div className="flex items-center gap-3">
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowSamples(!showSamples)}
              className="btn-secondary text-xs flex items-center gap-1.5"
            >
              <Zap className="w-3.5 h-3.5" />
              Load Sample Diff
              <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showSamples ? 'rotate-180' : ''}`} />
            </button>
            {showSamples && (
              <div className="absolute top-full left-0 mt-1 z-10 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg overflow-hidden">
                <button
                  type="button"
                  onClick={() => { setDiff(SAMPLE_INPUTS.bug3_diff.diff); setShowSamples(false) }}
                  className="block w-full text-left px-4 py-2.5 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors whitespace-nowrap"
                >
                  {SAMPLE_INPUTS.bug3_diff.label}
                </button>
              </div>
            )}
          </div>

          {diff && (
            <button
              type="button"
              onClick={() => setShowPreview(!showPreview)}
              className="btn-secondary text-xs"
            >
              {showPreview ? 'Hide Preview' : 'Show Diff Preview'}
            </button>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
            Unified Diff *
          </label>
          <textarea
            className="textarea min-h-[200px]"
            placeholder={`--- a/file.py\n+++ b/file.py\n@@ -10,3 +10,4 @@\n-old line\n+new line`}
            value={diff}
            onChange={e => setDiff(e.target.value)}
            required
          />
        </div>

        {showPreview && diff && <SimpleDiffViewer diff={diff} />}

        <div>
          <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
            PR Description (optional)
          </label>
          <input
            className="input"
            placeholder="Brief description of what this PR does..."
            value={description}
            onChange={e => setDescription(e.target.value)}
          />
        </div>

        {error && (
          <p className="text-sm text-red-500 bg-red-50 dark:bg-red-950 p-3 rounded">{error}</p>
        )}

        <button
          type="submit"
          disabled={loading || !diff.trim()}
          className="btn-primary w-full flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Reviewing...
            </>
          ) : (
            <>
              <GitPullRequest className="w-4 h-4" />
              Review PR
            </>
          )}
        </button>
      </form>

      {result && <AnalysisResult result={result} />}
    </div>
  )
}
