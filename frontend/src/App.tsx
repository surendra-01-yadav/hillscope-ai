import { useMemo, useState } from 'react'
import MapView, { type ColorMode } from './components/MapView'
import { useApp } from './store'
import Analysis from './pages/Analysis'
import Validate from './pages/Validate'
import Reports from './pages/Reports'
import InvestigationPanel from './components/InvestigationPanel'
import LayerPanel from './components/LayerPanel'
import AreaPanel from './components/AreaPanel'
import LegendBar from './components/LegendBar'
import Header from './components/Header'
import DemoGuide from './components/DemoGuide'
import { STATIC } from './api'

export default function App() {
  const { page, result, bootError, selectedCatchment } = useApp()
  const [validationMode, setValidationMode] = useState<'clusters' | 'baseline' | 'anomaly'>('anomaly')
  const [eventPoints, setEventPoints] = useState<GeoJSON.FeatureCollection | null>(null)
  const [demo, setDemo] = useState(false)
  const colorMode: ColorMode = useMemo(() => (page === 'validate' && result ? validationMode : 'anomaly'), [page, result, validationMode])
  const leftPanel = page === 'analysis' || page === 'validate'

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-[#0a0f14]">
      <Header />
      <main className="relative min-h-0 flex-1">
        {/* the map stays mounted on every page (re-creating MapLibre is slow and lost its style); Reports overlays it */}
        <MapView colorMode={colorMode} eventPoints={page === 'validate' ? eventPoints : null} />
        {page === 'reports' ? <div className="absolute inset-0 z-30 bg-[#0a0f14]"><Reports /></div> : (
          <>
            {STATIC && <div className="absolute left-1/2 top-3 z-20 -translate-x-1/2 rounded-full bg-black/80 px-3 py-1 text-[11px] text-ink-300 ring-1 ring-warn/40" data-testid="snapshot-banner"><span className="text-warn">Online snapshot</span> · replays real precomputed runs</div>}
            {bootError && <div className="panel absolute left-1/2 top-4 z-30 -translate-x-1/2 px-4 py-3 text-sm text-red-200">{bootError}. Start the API with <code className="num">uvicorn app.main:app</code>.</div>}
            <LayerPanel left={leftPanel ? 380 : 12} />
            {page === 'analysis' && <Analysis />}
            {page === 'validate' && <Validate mode={validationMode} setMode={setValidationMode} onEventPoints={setEventPoints} />}
            {selectedCatchment ? <InvestigationPanel /> : <AreaPanel />}
            <button onClick={() => setDemo(d => !d)} data-testid="demo-toggle"
              className="absolute bottom-3 left-3 z-10 rounded-md bg-black/70 px-2.5 py-1 text-[11px] text-ink-200 ring-1 ring-white/15 hover:text-white" style={{ left: leftPanel ? 380 : 12 }}>▶ Guided demo</button>
          </>
        )}
        {demo && <DemoGuide onClose={() => setDemo(false)} />}
      </main>
      {page !== 'reports' && <LegendBar />}
    </div>
  )
}
