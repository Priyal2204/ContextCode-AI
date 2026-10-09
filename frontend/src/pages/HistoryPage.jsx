import React, { useState, useEffect } from 'react'
import { History, Search, Filter, RefreshCw, ExternalLink } from 'lucide-react'
import { getHistory, getHistoryItem, exportAnalysis } from '../utils/api'
import { RISK_COLORS, formatMs, formatDate, downloadText } from '../utils/helpers'
import AnalysisResult from '../components/AnalysisResult'
import clsx from 'clsx'

const TYPE_COLORS = {
  debug:    'bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300',
  review:   'bg-purple-100 dark:bg-purple-900 text-purple-700 dark:text-purple-300',
  ask:      'bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300',
  security: 'bg-orange-100 dark:bg-orange-900 text-orange-700 dark:text-orange-300',
}

export default function HistoryPage() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [selected, setSelected] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  useEffect(() => { fetchHistory() }, [search, typeFilter])

  async function fetchHistory() {
    setLoading(true)
    try {
      const res = await getHistory({ search, analysis_type: typeFilter || undefined, limit: 50 })
      setItems(res.data.items)
      setTotal(res.data.total)
    } catch {}
    setLoading(false)
  }

  async function openItem(id) {
    setDetailLoading(true)
    try {
      const res = await getHistoryItem(id)
      const item = res.data
      // Build a mock AnalysisResult shape
      setSelected({
        id: item.id,
        analysis_type: item.analysis_type,
        full_response: item.output_data?.response || JSON.stringify(item.output_data, null, 2),
        risk: item.risk_level ? { level: item.risk_level, score: item.risk_score, explanation: '', factors: [] } : null,
        citations: { total: item.citation_count, valid: item.valid_citation_count, invalid: item.citation_count - item.valid_citation_count, citations: [] },
        security_findings: item.output_data?.security_findings || item.output_data?.findings?.findings || [],
        llm_provider: item.llm_provider,
        is_fallback: item.is_fallback,
        response_time_ms: item.response_time_ms,
        timestamp: item.timestamp,
      })
    } catch {}
    setDetailLoading(false)
  }

  async function handleExport(id, e) {
    e.stopPropagation()
    try {
      const res = await exportAnalysis(id)
      downloadText(res.data, `analysis-${id}.md`)
    } catch {}
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <History className="w-6 h-6 text-blue-500" />
          Analysis History
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          {total} analyses stored
        </p>
      </div>

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            className="input pl-9"
            placeholder="Search..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input w-auto"
          value={typeFilter}
          onChange={e => setTypeFilter(e.target.value)}
        >
          <option value="">All types</option>
          <option value="debug">Debug</option>
          <option value="review">Review</option>
          <option value="ask">Ask</option>
          <option value="security">Security</option>
        </select>
        <button onClick={fetchHistory} className="btn-secondary flex items-center gap-2">
          <RefreshCw className={clsx('w-4 h-4', loading && 'animate-spin')} />
          Refresh
        </button>
      </div>

      <div className="grid lg:grid-cols-5 gap-6">
        {/* List */}
        <div className="lg:col-span-2 space-y-2">
          {items.length === 0 && !loading && (
            <div className="card p-6 text-center text-gray-400 text-sm">
              No analyses yet. Run debug, review or ask to see history here.
            </div>
          )}
          {items.map(item => (
            <button
              key={item.id}
              onClick={() => openItem(item.id)}
              className={clsx(
                'w-full text-left card p-3 hover:border-blue-400 dark:hover:border-blue-500 transition-colors',
                selected?.id === item.id && 'border-blue-500 dark:border-blue-500'
              )}
            >
              <div className="flex items-center gap-2 mb-1">
                <span className={clsx('text-xs px-1.5 py-0.5 rounded font-medium', TYPE_COLORS[item.analysis_type])}>
                  {item.analysis_type}
                </span>
                {item.risk_level && (
                  <span className={clsx('text-xs px-1.5 py-0.5 rounded border font-medium', RISK_COLORS[item.risk_level])}>
                    {item.risk_level}
                  </span>
                )}
                <button
                  onClick={(e) => handleExport(item.id, e)}
                  className="ml-auto text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 p-0.5"
                  title="Export"
                >
                  <ExternalLink className="w-3 h-3" />
                </button>
              </div>
              <p className="text-xs text-gray-600 dark:text-gray-400 line-clamp-2">
                {JSON.stringify(item.input_data).slice(0, 120)}...
              </p>
              <p className="text-xs text-gray-400 mt-1">{formatDate(item.timestamp)}</p>
            </button>
          ))}
        </div>

        {/* Detail */}
        <div className="lg:col-span-3">
          {detailLoading && (
            <div className="card p-8 flex items-center justify-center text-gray-400">
              <span className="w-5 h-5 border-2 border-gray-300 border-t-blue-500 rounded-full animate-spin mr-2" />
              Loading...
            </div>
          )}
          {selected && !detailLoading && (
            <AnalysisResult result={selected} />
          )}
          {!selected && !detailLoading && (
            <div className="card p-8 text-center text-gray-400 text-sm">
              Select an analysis to view details
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
