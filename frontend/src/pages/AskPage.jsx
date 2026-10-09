import React, { useState } from 'react'
import { MessageSquare, Send, Zap } from 'lucide-react'
import { askQuestion } from '../utils/api'
import AnalysisResult from '../components/AnalysisResult'

const SUGGESTIONS = [
  'Where is authentication handled?',
  'What breaks if I change the get_user function?',
  'Explain how the payment flow works',
  'What functions handle order creation?',
  'Where are discount codes validated?',
  'What security issues exist in this codebase?',
]

export default function AskPage() {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])

  async function handleSubmit(e) {
    e.preventDefault()
    if (!question.trim()) return
    const q = question.trim()
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await askQuestion({ question: q })
      setResult(res.data)
      setHistory(prev => [{ question: q, result: res.data }, ...prev.slice(0, 4)])
    } catch (err) {
      setError(err.response?.data?.detail || 'Query failed. Make sure the repository is indexed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <MessageSquare className="w-6 h-6 text-green-500" />
          Ask the Codebase
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          Ask any question about the indexed repository
        </p>
      </div>

      {/* Suggestions */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s, i) => (
          <button
            key={i}
            onClick={() => setQuestion(s)}
            className="text-xs px-3 py-1.5 rounded-full bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-blue-50 dark:hover:bg-blue-950 hover:text-blue-600 dark:hover:text-blue-400 transition-colors border border-gray-200 dark:border-gray-700"
          >
            {s}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="card p-4">
        <div className="flex gap-3">
          <input
            className="input flex-1"
            placeholder="Where is authentication handled?"
            value={question}
            onChange={e => setQuestion(e.target.value)}
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="btn-primary flex items-center gap-2 flex-shrink-0"
          >
            {loading ? (
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            Ask
          </button>
        </div>
        {error && (
          <p className="text-sm text-red-500 mt-2">{error}</p>
        )}
      </form>

      {result && (
        <div>
          <p className="text-xs text-gray-500 mb-2 flex items-center gap-1">
            <Zap className="w-3 h-3" />
            Q: {result.input?.question || question}
          </p>
          <AnalysisResult result={result} />
        </div>
      )}

      {/* History */}
      {history.length > 1 && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">Recent Questions</h2>
          {history.slice(1).map((h, i) => (
            <div key={i} className="card p-3">
              <button
                onClick={() => { setQuestion(h.question); setResult(h.result) }}
                className="text-sm text-blue-500 hover:underline text-left"
              >
                {h.question}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
