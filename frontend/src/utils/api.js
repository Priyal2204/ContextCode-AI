import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

export const indexRepo = (data) => api.post('/index', data)
export const getIndexStatus = () => api.get('/index/status')
export const debugError = (data) => api.post('/debug', data)
export const reviewPR = (data) => api.post('/review', data)
export const askQuestion = (data) => api.post('/ask', data)
export const securityScan = (data) => api.post('/security-scan', data)
export const getImpact = (funcName) => api.get(`/impact/${encodeURIComponent(funcName)}`)
export const getGraph = () => api.get('/graph')
export const submitFeedback = (data) => api.post('/feedback', data)
export const getHistory = (params) => api.get('/history', { params })
export const getHistoryItem = (id) => api.get(`/history/${id}`)
export const exportAnalysis = (id) => api.get(`/export/${id}`, { responseType: 'text' })
export const getStats = () => api.get('/stats')
export const getHealth = () => api.get('/health')
export const getDemoPath = () => api.get('/demo-path')

export default api

