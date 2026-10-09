/**
 * Lightweight markdown renderer — no external dependencies.
 * Handles: headers, bold, italic, code blocks, inline code, lists, paragraphs.
 */
import React from 'react'

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function renderInline(text) {
  // Bold **text** or __text__
  // Italic *text* or _text_
  // Inline code `code`
  const parts = []
  let remaining = text
  let key = 0

  const patterns = [
    { re: /`([^`]+)`/,              render: (m) => <code key={key++} className="text-blue-400 bg-gray-800 px-1 rounded text-xs font-mono">{m[1]}</code> },
    { re: /\*\*([^*]+)\*\*/,        render: (m) => <strong key={key++} className="font-semibold text-white">{m[1]}</strong> },
    { re: /__([^_]+)__/,            render: (m) => <strong key={key++} className="font-semibold text-white">{m[1]}</strong> },
    { re: /\*([^*]+)\*/,            render: (m) => <em key={key++} className="italic">{m[1]}</em> },
    { re: /_([^_]+)_/,              render: (m) => <em key={key++} className="italic">{m[1]}</em> },
    { re: /\[([^\]]+)\]\(([^)]+)\)/,render: (m) => <a key={key++} href={m[2]} className="text-blue-400 hover:underline" target="_blank" rel="noopener noreferrer">{m[1]}</a> },
  ]

  while (remaining.length > 0) {
    let earliest = null
    let earliestIndex = Infinity
    let matchResult = null

    for (const p of patterns) {
      const m = remaining.match(p.re)
      if (m && m.index < earliestIndex) {
        earliest = p
        earliestIndex = m.index
        matchResult = m
      }
    }

    if (!earliest) {
      parts.push(<span key={key++}>{remaining}</span>)
      break
    }

    if (earliestIndex > 0) {
      parts.push(<span key={key++}>{remaining.slice(0, earliestIndex)}</span>)
    }
    parts.push(earliest.render(matchResult))
    remaining = remaining.slice(earliestIndex + matchResult[0].length)
  }

  return parts
}

function MarkdownRenderer({ children }) {
  if (!children) return null
  const lines = children.split('\n')
  const elements = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]

    // Code block
    if (line.startsWith('```')) {
      const lang = line.slice(3).trim()
      const codeLines = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) {
        codeLines.push(lines[i])
        i++
      }
      elements.push(
        <pre key={i} className="bg-gray-900 rounded-lg p-4 overflow-x-auto my-3 border border-gray-700">
          {lang && <div className="text-xs text-gray-500 mb-2 font-mono">{lang}</div>}
          <code className="text-green-300 text-xs font-mono leading-relaxed">
            {codeLines.join('\n')}
          </code>
        </pre>
      )
      i++ // skip closing ```
      continue
    }

    // H1
    if (line.startsWith('# ')) {
      elements.push(<h1 key={i} className="text-xl font-bold mt-6 mb-3 text-white">{renderInline(line.slice(2))}</h1>)
      i++; continue
    }
    // H2
    if (line.startsWith('## ')) {
      elements.push(<h2 key={i} className="text-lg font-semibold mt-5 mb-2 text-white border-b border-gray-700 pb-1">{renderInline(line.slice(3))}</h2>)
      i++; continue
    }
    // H3
    if (line.startsWith('### ')) {
      elements.push(<h3 key={i} className="text-base font-semibold mt-4 mb-1 text-gray-100">{renderInline(line.slice(4))}</h3>)
      i++; continue
    }
    // H4
    if (line.startsWith('#### ')) {
      elements.push(<h4 key={i} className="text-sm font-semibold mt-3 mb-1 text-gray-200">{renderInline(line.slice(5))}</h4>)
      i++; continue
    }

    // Horizontal rule
    if (line.match(/^[-*_]{3,}$/)) {
      elements.push(<hr key={i} className="border-gray-700 my-4" />)
      i++; continue
    }

    // Unordered list
    if (line.match(/^[\s]*[-*+] /)) {
      const listItems = []
      while (i < lines.length && lines[i].match(/^[\s]*[-*+] /)) {
        listItems.push(
          <li key={i} className="text-sm text-gray-300 leading-relaxed">
            {renderInline(lines[i].replace(/^[\s]*[-*+] /, ''))}
          </li>
        )
        i++
      }
      elements.push(<ul key={`ul-${i}`} className="list-disc pl-5 space-y-1 my-2">{listItems}</ul>)
      continue
    }

    // Ordered list
    if (line.match(/^\d+\. /)) {
      const listItems = []
      while (i < lines.length && lines[i].match(/^\d+\. /)) {
        listItems.push(
          <li key={i} className="text-sm text-gray-300 leading-relaxed">
            {renderInline(lines[i].replace(/^\d+\. /, ''))}
          </li>
        )
        i++
      }
      elements.push(<ol key={`ol-${i}`} className="list-decimal pl-5 space-y-1 my-2">{listItems}</ol>)
      continue
    }

    // Blockquote
    if (line.startsWith('> ')) {
      elements.push(
        <blockquote key={i} className="border-l-4 border-blue-500 pl-4 text-gray-400 italic text-sm my-2">
          {renderInline(line.slice(2))}
        </blockquote>
      )
      i++; continue
    }

    // Empty line
    if (line.trim() === '') {
      i++; continue
    }

    // Normal paragraph
    elements.push(
      <p key={i} className="text-sm text-gray-300 leading-relaxed my-1.5">
        {renderInline(line)}
      </p>
    )
    i++
  }

  return <div className="space-y-0.5">{elements}</div>
}

export default MarkdownRenderer
