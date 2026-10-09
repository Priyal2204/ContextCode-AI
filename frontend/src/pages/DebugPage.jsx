import React, { useState } from 'react'
import { Bug, Zap, ChevronDown } from 'lucide-react'
import { debugError } from '../utils/api'
import AnalysisResult from '../components/AnalysisResult'
import { SAMPLE_INPUTS } from '../utils/helpers'

export default function DebugPage() {
  const [errorMsg, setErrorMsg] = useState('')
  const [stackTrace, setStackTrace] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [showSamples, setShowSamples] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (!errorMsg.trim()) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await debugError({ error_message: errorMsg, stack_trace: stackTrace })
      setResult(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Analysis failed. Make sure the repository is indexed.')
    } finally {
      setLoading(false)
    }
  }

  function loadSample(key) {
    const s = SAMPLE_INPUTS[key]
    if (!s) return
    setErrorMsg(s.error_message || '')
    setStackTrace(s.stack_trace || '')
    setShowSamples(false)
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <Bug className="w-6 h-6 text-red-500" />
          Debug an Error
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Paste an error message and/or stack trace for root-cause analysis
        </p>
      </div>

      <form onSubmit={handleSubmit} className="card p-5 space-y-4">
        {/* Sample inputs */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setShowSamples(!showSamples)}
            className="btn-secondary text-xs flex items-center gap-1.5"
          >
            <Zap className="w-3.5 h-3.5" />
            Load Sample Error
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showSamples ? 'rotate-180' : ''}`} />
          </button>
          {showSamples && (
            <div className="absolute top-full left-0 mt-1 z-10 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg overflow-hidden">
              {[
                { key: 'bug1', label: SAMPLE_INPUTS.bug1.label },
                { key: 'bug2', label: SAMPLE_INPUTS.bug2.label },
              ].map(({ key, label }) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => loadSample(key)}
                  className="block w-full text-left px-4 py-2.5 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors whitespace-nowrap"
                >
                  {label}
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
            Error Message *
          </label>
          <input
            className="input"
            placeholder="AttributeError: 'NoneType' object has no attribute 'get'"
            value={errorMsg}
            onChange={e => setErrorMsg(e.target.value)}
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
            Stack Trace (optional)
          </label>
          <textarea
            className="textarea min-h-[180px]"
            placeholder={`Traceback (most recent call last):\n  File "app/orders.py", line 36, in process_order\n    ...`}
            value={stackTrace}
            onChange={e => setStackTrace(e.target.value)}
          />
        </div>

        {error && (
          <p className="text-sm text-red-500 bg-red-50 dark:bg-red-950 p-3 rounded">{error}</p>
        )}

        <button
          type="submit"
          disabled={loading || !errorMsg.trim()}
          className="btn-primary w-full flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Analyzing...
            </>
          ) : (
            <>
              <Bug className="w-4 h-4" />
              Analyze Error
            </>
          )}
        </button>
      </form>

      {result && <AnalysisResult result={result} />}
    </div>
  )
}
