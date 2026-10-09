import React, { useState } from 'react'
import MarkdownRenderer from './MarkdownRenderer'
import { ThumbsUp, ThumbsDown, Download, CheckCircle, AlertTriangle, Clock } from 'lucide-react'
import { submitFeedback, exportAnalysis } from '../utils/api'
import { RISK_COLORS, SEVERITY_COLORS, formatMs, downloadText } from '../utils/helpers'
import clsx from 'clsx'

export default function AnalysisResult({ result, onFeedbackSent }) {
  const [fb, setFb] = useState(null)
  const [comment, setComment] = useState('')
  const [fbSent, setFbSent] = useState(false)
  const [exporting, setExporting] = useState(false)

  if (!result) return null

  const risk = result.risk
  const citations = result.citations

  async function handleFeedback(rating) {
    setFb(rating)
    try {
      await submitFeedback({ analysis_id: result.id, rating, comment })
      setFbSent(true)
      onFeedbackSent?.()
    } catch (e) {
      console.error(e)
    }
  }

  async function handleExport() {
    setExporting(true)
    try {
      const res = await exportAnalysis(result.id)
      downloadText(res.data, `analysis-${result.id}.md`)
    } catch (e) {
      console.error(e)
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-4">
      {/* Meta row */}
      <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500 dark:text-gray-400">
        {result.llm_provider && (
          <span className="px-2 py-0.5 rounded-full bg-gray-100 dark:bg-gray-800">
            {result.llm_provider}
          </span>
        )}
        {result.is_fallback && (
          <span className="px-2 py-0.5 rounded-full bg-yellow-100 dark:bg-yellow-900 text-yellow-700 dark:text-yellow-300 flex items-center gap-1">
            <AlertTriangle className="w-3 h-3" />
            mock/fallback mode
          </span>
        )}
        <span className="flex items-center gap-1">
          <Clock className="w-3 h-3" />
          {formatMs(result.response_time_ms)}
        </span>
      </div>

      {/* Risk badge */}
      {risk && (
        <div className={clsx('p-3 rounded-lg border', RISK_COLORS[risk.level])}>
          <div className="flex items-center justify-between mb-1">
            <span className="font-semibold text-sm">Risk: {risk.level}</span>
            <span className="text-xs opacity-70">{Math.round(risk.score * 100)}%</span>
          </div>
          <p className="text-xs opacity-80">{risk.explanation}</p>
          {risk.factors && (
            <div className="flex flex-wrap gap-1 mt-2">
              {risk.factors
                .filter(f => f.contribution !== 'none' && f.contribution !== 'low')
                .map((f, i) => (
                  <span key={i} className="text-xs opacity-70 border rounded px-1 border-current">
                    {f.name}: {f.contribution}
                  </span>
                ))}
            </div>
          )}
        </div>
      )}

      {/* Evidence indicator */}
      {citations && citations.total > 0 && (
        <div className="flex items-center gap-2 text-xs">
          <CheckCircle className="w-4 h-4 text-green-500" />
          <span className="text-gray-600 dark:text-gray-400">
            Verified evidence:{' '}
            <span className="font-medium text-green-600 dark:text-green-400">
              {citations.valid}/{citations.total}
            </span>{' '}
            citations valid
          </span>
          {citations.invalid > 0 && (
            <span className="text-yellow-600 dark:text-yellow-400 flex items-center gap-1">
              <AlertTriangle className="w-3 h-3" />
              {citations.invalid} flagged
            </span>
          )}
        </div>
      )}

      {/* Main response */}
      <div className="card p-5 bg-gray-950 dark:bg-gray-950">
        <MarkdownRenderer>{result.full_response}</MarkdownRenderer>
      </div>

      {/* Security findings */}
      {result.security_findings?.length > 0 && (
        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            Security Findings
            <span className="px-1.5 py-0.5 rounded bg-red-100 dark:bg-red-900 text-red-600 dark:text-red-300 text-xs">
              {result.security_findings.length}
            </span>
          </h3>
          <div className="space-y-2">
            {result.security_findings.map((f, i) => (
              <div key={i} className="flex gap-3 text-sm p-2 rounded-lg bg-gray-50 dark:bg-gray-800/50">
                <span className={clsx('px-1.5 py-0.5 rounded text-xs font-medium flex-shrink-0 h-fit', SEVERITY_COLORS[f.severity])}>
                  {f.severity}
                </span>
                <div className="min-w-0">
                  <div className="font-medium text-gray-900 dark:text-white">{f.title}</div>
                  <code className="text-xs text-blue-500">{f.file_path}:{f.line}</code>
                  <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">{f.description}</p>
                  {f.code_snippet && (
                    <pre className="text-xs bg-gray-900 text-gray-300 p-2 rounded mt-1 overflow-x-auto">
                      {f.code_snippet}
                    </pre>
                  )}
                  <p className="text-xs text-green-600 dark:text-green-400 mt-1">
                    Fix: {f.suggested_fix}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Impacted files */}
      {result.impacted_files?.length > 0 && (
        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-2">Impacted Files</h3>
          <div className="flex flex-wrap gap-2">
            {result.impacted_files.map((f, i) => (
              <code key={i} className="text-xs bg-gray-100 dark:bg-gray-800 px-2 py-1 rounded text-blue-600 dark:text-blue-400">
                {f}
              </code>
            ))}
          </div>
        </div>
      )}

      {/* Feedback + Export */}
      <div className="flex items-center gap-3">
        {!fbSent ? (
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <span>Helpful?</span>
            <button
              onClick={() => handleFeedback(1)}
              className={clsx(
                'p-1.5 rounded-lg transition-colors',
                fb === 1
                  ? 'bg-green-100 dark:bg-green-900 text-green-600'
                  : 'hover:bg-gray-100 dark:hover:bg-gray-800'
              )}
            >
              <ThumbsUp className="w-4 h-4" />
            </button>
            <button
              onClick={() => handleFeedback(-1)}
              className={clsx(
                'p-1.5 rounded-lg transition-colors',
                fb === -1
                  ? 'bg-red-100 dark:bg-red-900 text-red-600'
                  : 'hover:bg-gray-100 dark:hover:bg-gray-800'
              )}
            >
              <ThumbsDown className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <span className="text-xs text-gray-500 flex items-center gap-1">
            <CheckCircle className="w-3 h-3 text-green-500" /> Feedback recorded
          </span>
        )}

        {result.id && (
          <button
            onClick={handleExport}
            disabled={exporting}
            className="ml-auto flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-900 dark:hover:text-white transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            {exporting ? 'Exporting...' : 'Export MD'}
          </button>
        )}
      </div>
    </div>
  )
}
