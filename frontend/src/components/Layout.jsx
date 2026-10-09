import React, { useState, useEffect } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  Home, Bug, GitPullRequest, MessageSquare, Shield,
  Network, History, BarChart2, Moon, Sun, Menu, X,
  Cpu, AlertCircle
} from 'lucide-react'
import { getHealth } from '../utils/api'

const NAV = [
  { to: '/',          icon: Home,           label: 'Repository' },
  { to: '/debug',     icon: Bug,            label: 'Debug Error' },
  { to: '/review',    icon: GitPullRequest, label: 'PR Review' },
  { to: '/ask',       icon: MessageSquare,  label: 'Ask Codebase' },
  { to: '/security',  icon: Shield,         label: 'Security Scan' },
  { to: '/impact',    icon: Network,        label: 'Impact Graph' },
  { to: '/history',   icon: History,        label: 'History' },
  { to: '/evaluation',icon: BarChart2,      label: 'Evaluation' },
]

export default function Layout({ children }) {
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const [open, setOpen] = useState(false)
  const [health, setHealth] = useState(null)
  const location = useLocation()

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    getHealth().then(r => setHealth(r.data)).catch(() => {})
    const t = setInterval(() => {
      getHealth().then(r => setHealth(r.data)).catch(() => {})
    }, 10000)
    return () => clearInterval(t)
  }, [])

  useEffect(() => setOpen(false), [location])

  const providerColor = health?.is_fallback
    ? 'bg-yellow-400/20 text-yellow-400 border-yellow-400/30'
    : health?.llm_provider === 'mock'
    ? 'bg-gray-400/20 text-gray-400 border-gray-400/30'
    : 'bg-green-400/20 text-green-400 border-green-400/30'

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className={`
        fixed inset-y-0 left-0 z-50 w-56 flex flex-col
        bg-gray-900 dark:bg-gray-950 border-r border-gray-800
        transform transition-transform duration-200
        ${open ? 'translate-x-0' : '-translate-x-full'}
        lg:relative lg:translate-x-0
      `}>
        {/* Logo */}
        <div className="flex items-center gap-2 px-4 py-4 border-b border-gray-800">
          <div className="w-7 h-7 rounded-lg bg-blue-600 flex items-center justify-center">
            <Cpu className="w-4 h-4 text-white" />
          </div>
          <span className="text-white font-semibold text-sm leading-tight">
            ContextCode<br /><span className="text-blue-400">AI</span>
          </span>
          <button className="ml-auto lg:hidden text-gray-400 hover:text-white" onClick={() => setOpen(false)}>
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* LLM badge */}
        {health && (
          <div className={`mx-3 mt-3 px-2 py-1 rounded-md border text-xs flex items-center gap-1 ${providerColor}`}>
            <span className="w-1.5 h-1.5 rounded-full bg-current" />
            {health.is_fallback ? 'Fallback: Mock' : health.llm_provider}
            {health.is_fallback && <span className="ml-auto opacity-70">⚠</span>}
          </div>
        )}

        {/* Nav */}
        <nav className="flex-1 px-2 py-3 space-y-0.5 overflow-y-auto">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to} to={to} end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors
                 ${isActive
                   ? 'bg-blue-600 text-white font-medium'
                   : 'text-gray-400 hover:text-gray-100 hover:bg-gray-800'
                 }`
              }
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Index status */}
        {health && (
          <div className="px-4 pb-4 pt-2 border-t border-gray-800">
            <div className="text-xs text-gray-500">
              Index: <span className={
                health.index_state === 'done' ? 'text-green-400' :
                health.index_state === 'error' ? 'text-red-400' :
                'text-yellow-400'
              }>{health.index_state}</span>
            </div>
            {health.indexed_repo && (
              <div className="text-xs text-gray-600 truncate mt-0.5"
                   title={health.indexed_repo}>
                {health.indexed_repo.split(/[/\\]/).pop()}
              </div>
            )}
          </div>
        )}
      </aside>

      {/* Overlay */}
      {open && (
        <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={() => setOpen(false)} />
      )}

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Topbar */}
        <header className="flex items-center gap-3 px-4 py-3 bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800 flex-shrink-0">
          <button
            onClick={() => setOpen(true)}
            className="lg:hidden text-gray-500 hover:text-gray-900 dark:hover:text-white"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="text-sm font-medium text-gray-700 dark:text-gray-300 lg:hidden">
            ContextCode AI
          </span>
          <div className="ml-auto flex items-center gap-2">
            {health?.is_fallback && (
              <span className="flex items-center gap-1 text-xs text-yellow-600 dark:text-yellow-400 bg-yellow-50 dark:bg-yellow-950 px-2 py-1 rounded-full border border-yellow-200 dark:border-yellow-800">
                <AlertCircle className="w-3 h-3" />
                Running in mock/fallback mode
              </span>
            )}
            <button
              onClick={() => setDark(!dark)}
              className="p-2 rounded-lg text-gray-500 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-800"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  )
}
