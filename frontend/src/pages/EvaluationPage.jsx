import React, { useState, useEffect } from 'react'
import { BarChart2, RefreshCw, Play } from 'lucide-react'
import axios from 'axios'

export default function EvaluationPage() {
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    // Try to load pre-computed results.json
    fetch('/results.json')
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data) setResults(data) })
      .catch(() => {})
  }, [])

  const agg = results?.aggregate
  const tests = results?.test_cases || []

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <BarChart2 className="w-6 h-6 text-blue-500" />
          Evaluation
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Benchmarks against seeded demo bugs
        </p>
      </div>

      <div className="card p-4">
        <p className="text-sm text-gray-600 dark:text-gray-400 mb-3">
          Run the evaluation script from your terminal to generate results:
        </p>
        <pre className="bg-gray-900 text-gray-100 text-xs p-3 rounded-lg overflow-x-auto">
          python evaluate.py
        </pre>
        <p className="text-xs text-gray-400 mt-2">
          Results are saved to <code>results.json</code> and displayed here automatically.
        </p>
      </div>

      {error && <p className="text-sm text-red-500">{error}</p>}

      {agg && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricCard
            label="Accuracy (with context)"
            value={`${Math.round(agg.avg_accuracy_with_context * 100)}%`}
            color="green"
            note="Root-cause keyword & file match"
          />
          <MetricCard
            label="Accuracy (baseline)"
            value={`${Math.round(agg.avg_accuracy_baseline * 100)}%`}
            color="yellow"
            note="No repo context"
          />
          <MetricCard
            label="Improvement"
            value={`+${Math.round(agg.improvement * 100)}%`}
            color="blue"
            note="Context vs baseline"
          />
          <MetricCard
            label="Citation Validity"
            value={`${Math.round(agg.citation_validity_rate * 100)}%`}
            color="purple"
            note="File:line references verified"
          />
        </div>
      )}

      {agg && (
        <div className="card p-4">
          <div className="text-sm text-gray-500 flex items-center gap-2 mb-1">
            Avg Response Time
          </div>
          <div className="text-3xl font-bold text-gray-900 dark:text-white">
            {agg.avg_response_time_ms < 1000
              ? `${Math.round(agg.avg_response_time_ms)}ms`
              : `${(agg.avg_response_time_ms / 1000).toFixed(1)}s`
            }
          </div>
        </div>
      )}

      {tests.length > 0 && (
        <div className="card overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700">
            <h2 className="text-sm font-semibold">Per-Test Results</h2>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50">
                <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">Test</th>
                <th className="text-center px-4 py-2 text-xs font-medium text-gray-500">Context</th>
                <th className="text-center px-4 py-2 text-xs font-medium text-gray-500">Baseline</th>
                <th className="text-center px-4 py-2 text-xs font-medium text-gray-500">Delta</th>
                <th className="text-center px-4 py-2 text-xs font-medium text-gray-500">Citations</th>
                <th className="text-center px-4 py-2 text-xs font-medium text-gray-500">Time</th>
              </tr>
            </thead>
            <tbody>
              {tests.map((t, i) => {
                const wc = t.with_context
                const bl = t.baseline
                const imp = t.improvement
                return (
                  <tr key={i} className="border-b border-gray-100 dark:border-gray-800">
                    <td className="px-4 py-3 text-xs font-medium">{t.test_name}</td>
                    <td className="px-4 py-3 text-center text-xs">{Math.round(wc.accuracy * 100)}%</td>
                    <td className="px-4 py-3 text-center text-xs text-gray-400">{Math.round(bl.accuracy * 100)}%</td>
                    <td className={`px-4 py-3 text-center text-xs font-bold ${imp >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                      {imp >= 0 ? '+' : ''}{Math.round(imp * 100)}%
                    </td>
                    <td className="px-4 py-3 text-center text-xs">{wc.citation_valid}/{wc.citation_total}</td>
                    <td className="px-4 py-3 text-center text-xs text-gray-400">{Math.round(wc.response_time_ms)}ms</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {!results && (
        <div className="card p-8 text-center text-gray-400 text-sm">
          No evaluation results found. Run <code>python evaluate.py</code> to generate them.
        </div>
      )}
    </div>
  )
}

function MetricCard({ label, value, color, note }) {
  const colors = {
    green:  'text-green-600 dark:text-green-400',
    yellow: 'text-yellow-600 dark:text-yellow-400',
    blue:   'text-blue-600 dark:text-blue-400',
    purple: 'text-purple-600 dark:text-purple-400',
  }
  return (
    <div className="card p-4">
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <div className={`text-3xl font-bold ${colors[color] || ''}`}>{value}</div>
      {note && <div className="text-xs text-gray-400 mt-1">{note}</div>}
    </div>
  )
}
