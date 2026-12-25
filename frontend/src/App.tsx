import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from '@/components/AppLayout'
import { LoadingBlock } from '@/components/Feedback'
import { TerritoryProvider } from '@/context/TerritoryContext'

const DashboardPage = lazy(() => import('@/pages/DashboardPage'))
const VulnerabilityPage = lazy(() => import('@/pages/VulnerabilityPage'))
const ResiliencePage = lazy(() => import('@/pages/ResiliencePage'))
const ObservatoryPage = lazy(() => import('@/pages/ObservatoryPage'))
const DataCenterPage = lazy(() => import('@/pages/DataCenterPage'))
const MethodologyPage = lazy(() => import('@/pages/MethodologyPage'))
const MunicipalityPage = lazy(() => import('@/pages/MunicipalityPage'))

export default function App() {
  return (
    <TerritoryProvider>
      <Suspense fallback={<div className="p-5 lg:ml-[248px]"><LoadingBlock /></div>}>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="vulnerabilidade" element={<VulnerabilityPage />} />
            <Route path="resiliencia" element={<ResiliencePage />} />
            <Route path="observatorio" element={<ObservatoryPage />} />
            <Route path="central-de-dados" element={<DataCenterPage />} />
            <Route path="metodologia" element={<MethodologyPage />} />
            <Route path="municipio/:ibgeId" element={<MunicipalityPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </TerritoryProvider>
  )
}
