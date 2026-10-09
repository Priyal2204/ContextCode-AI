import React, { useState, useRef, useCallback } from 'react'
import { Network, Search } from 'lucide-react'
import { getImpact } from '../utils/api'

const COLORS = {
  file: '#60a5fa',
  function: '#34d399',
  class: '#f59e0b',
  commit: '#a78bfa',
  graph_context: '#94a3b8',
}

export default function ImpactPage() {
  const [funcName, setFuncName] = useState('')
  const [loading, setLoading] = useState(false)
  const [impact, setImpact] = useState(null)
  const [error, setError] = useState('')

  async function handleSearch(e) {
    e.preventDefault()
    if (!funcName.trim()) return
    setLoading(true)
    setError('')
    setImpact(null)
    try {
      const res = await getImpact(funcName.trim())
      setImpact(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Function not found in index')
    } finally {
      setLoading(false)
    }
  }

  const nodes = impact?.nodes || []
  const edges = impact?.edges || []

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
          <Network className="w-6 h-6 text-purple-500" />
          Impact Analysis
        </h1>
        <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
          See everything that depends on a given function
        </p>
      </div>

      <form onSubmit={handleSearch} className="card p-4 flex gap-3">
        <input
          className="input flex-1"
          placeholder="Function name (e.g. get_user, apply_discount)"
          value={funcName}
          onChange={e => setFuncName(e.target.value)}
        />
        <button type="submit" disabled={loading || !funcName.trim()} className="btn-primary flex items-center gap-2">
          {loading ? (
            <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
          ) : (
            <Search className="w-4 h-4" />
          )}
          Analyze
        </button>
      </form>

      {error && (
        <div className="card p-4">
          <p className="text-sm text-red-500">{error}</p>
        </div>
      )}

      {impact && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3 text-sm">
            <span className="card px-3 py-2">
              <span className="text-gray-500">Root:</span>{' '}
              <code className="text-blue-500">{impact.root}</code>
            </span>
            <span className="card px-3 py-2">
              <span className="text-gray-500">Affected nodes:</span>{' '}
              <strong>{nodes.length}</strong>
            </span>
            <span className="card px-3 py-2">
              <span className="text-gray-500">Dependency edges:</span>{' '}
              <strong>{edges.length}</strong>
            </span>
          </div>

          {/* Legend */}
          <div className="flex gap-3 flex-wrap text-xs">
            {Object.entries(COLORS).map(([type, color]) => (
              <span key={type} className="flex items-center gap-1.5">
                <span className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
                {type}
              </span>
            ))}
          </div>

          {/* Node list (simple table fallback since force-graph needs canvas) */}
          <div className="card overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700">
              <h2 className="text-sm font-semibold">Impacted Nodes</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50">
                    <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">Type</th>
                    <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">Name</th>
                    <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">File</th>
                    <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">Lines</th>
                    <th className="text-left px-4 py-2 text-xs font-medium text-gray-500">Level</th>
                  </tr>
                </thead>
                <tbody>
                  {nodes.map((node, i) => (
                    <tr key={i} className="border-b border-gray-100 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                      <td className="px-4 py-2">
                        <span className="w-2 h-2 rounded-full inline-block mr-2"
                              style={{ backgroundColor: COLORS[node.type] || '#94a3b8' }} />
                        {node.type}
                      </td>
                      <td className="px-4 py-2 font-mono text-xs">{node.name || node.full_name || node.id}</td>
                      <td className="px-4 py-2 font-mono text-xs text-gray-500">
                        {node.file_path && (
                          <span>{node.file_path}
                            {node.start_line ? `:${node.start_line}` : ''}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2 text-xs text-gray-500">
                        {node.start_line && node.end_line
                          ? `${node.start_line}-${node.end_line}`
                          : '—'}
                      </td>
                      <td className="px-4 py-2 text-xs">{node.level ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {nodes.length === 0 && (
                <div className="px-4 py-8 text-center text-gray-400 text-sm">
                  No impact nodes found for <code>{impact.root}</code>
                </div>
              )}
            </div>
          </div>

          {/* Edge list */}
          {edges.length > 0 && (
            <div className="card p-4">
              <h2 className="text-sm font-semibold mb-3">Call Edges</h2>
              <div className="space-y-1 max-h-60 overflow-y-auto">
                {edges.map((e, i) => (
                  <div key={i} className="text-xs font-mono flex items-center gap-2 text-gray-600 dark:text-gray-400">
                    <code className="text-blue-500">{e.source?.split(':')[1] || e.source}</code>
                    <span>→</span>
                    <code className="text-green-500">{e.target?.split(':')[1] || e.target}</code>
                    <span className="text-gray-400">({e.type})</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
