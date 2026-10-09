import React from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import HomePage from './pages/HomePage'
import DebugPage from './pages/DebugPage'
import ReviewPage from './pages/ReviewPage'
import AskPage from './pages/AskPage'
import SecurityPage from './pages/SecurityPage'
import ImpactPage from './pages/ImpactPage'
import HistoryPage from './pages/HistoryPage'
import EvaluationPage from './pages/EvaluationPage'

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/"           element={<HomePage />} />
          <Route path="/debug"      element={<DebugPage />} />
          <Route path="/review"     element={<ReviewPage />} />
          <Route path="/ask"        element={<AskPage />} />
          <Route path="/security"   element={<SecurityPage />} />
          <Route path="/impact"     element={<ImpactPage />} />
          <Route path="/history"    element={<HistoryPage />} />
          <Route path="/evaluation" element={<EvaluationPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
