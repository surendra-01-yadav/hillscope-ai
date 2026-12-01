import { useState } from 'react'
import { api } from '../api'
import { SEVERITY, useApp, useAoiAnomalies, type MapTool } from '../store'
import { Icon, fmt } from './ui'

const TOOLS: { id: MapTool; label: string; hint: string }[] = [
  { id: 'pick', label: 'Select catchment', hint: 'Click an existing HydroBASINS catchment' },
  { id: 'rect', label: 'Draw rectangle', hint: 'Drag a box over a valley or area' },
  { id: 'poly', label: 'Draw polygon', hint: 'Click points, double-click to finish' },
]

/** Right-hand panel: area selection tools, the selected area, and anomalies found inside it. */
export default function AreaPanel() {
  const app = useApp()
  const { aoi, setAoi, aoiError, mapTool, setMapTool, result, running, setSelectedCatchment, panelCollapsed, setPanelCollapsed, page } = app
  const [rep, setRep] = useState<{ busy: boolean; url?: string; err?: string }>({ busy: false })
  const makeReport = async () => {
    if (!result || !aoi) return
    setRep({ busy: true })
    // the report map shows the thematic layers currently visible on screen
    const layers = { anomalies: app.showAnomalies, rivers: app.showRivers, builtup: app.showBuiltup, floods: app.showFloods,
      rain: app.rainLayer === 'soil_moisture' ? null : app.rainLayer, terrain: app.terrainLayer, year: app.overlayYear,
      rain_opacity: app.rainOpacity, terrain_opacity: app.terrainOpacity }
    try { const r = await api.assessmentReport(result.run_id, aoi.aoi_id, layers); setRep({ busy: false, url: r.url }); window.open(r.url, '_blank') }
    catch (e) { setRep({ busy: false, err: (e as Error).message }) }
  }
  const recs = useAoiAnomalies()
  const flagged = recs.filter(r => r.status === 'unusual').sort((a, b) => b.primary_score - a.primary_score)
  const hasResult = !!result?.anomaly && !!aoi && aoi.region === result.region.id
  if (page !== 'map') return null
  if (panelCollapsed) {
    return (
      <button onClick={() => setPanelCollapsed(false)} data-testid="panel-expand"
        className="absolute right-3 top-3 z-20 rounded-md bg-[#0b1016]/90 px-3 py-1.5 text-[11.5px] text-ink-100 ring-1 ring-white/15">‹ {aoi ? aoi.name : 'Select area'}</button>
    )
  }
  return (
    <aside className="scroll-thin absolute right-3 top-3 z-20 max-h-[calc(100%-1.5rem)] w-[300px] overflow-y-auto rounded-lg bg-[#0b1016]/95 shadow-xl ring-1 ring-white/15" data-testid="area-panel">
      <div className="flex items-center justify-between border-b border-white/[0.07] px-3.5 py-2.5">
        <span className="label text-ink-200">{aoi ? 'Selected area' : 'Select area'}</span>
        <button onClick={() => setPanelCollapsed(true)} className="text-[13px] text-ink-500 hover:text-white" aria-label="Collapse panel">›</button>
      </div>

      {aoi && (
        <div className="border-b border-white/[0.07] px-3.5 py-3" data-testid="aoi-card">
          <div className="flex items-start gap-2">
            <span className="mt-1 h-3 w-3 shrink-0 rounded-sm border-2 border-[#b6ff3b]" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-[13px] font-semibold text-white">{aoi.name}</div>
              <div className="text-[11px] text-ink-400">{aoi.region_name} · <span className="num">{aoi.area_km2.toLocaleString()}</span> km² · <span className="num">{aoi.n_catchments}</span> catchments</div>
            </div>
            <button onClick={() => setAoi(null)} className="text-[11px] text-ink-400 hover:text-white" data-testid="aoi-clear">Clear</button>
          </div>
          {!hasResult && !running && <p className="mt-2 text-[11px] text-ink-400">Press <span className="font-semibold text-accent">RUN DETECTION</span> to analyse this area.</p>}
          {running && <p className="mt-2 text-[11px] text-warn">Running the detection pipeline…</p>}
        </div>
      )}

      {hasResult && (
        <div className="border-b border-white/[0.07] px-3.5 py-3" data-testid="aoi-results">
          <div className="grid grid-cols-3 gap-2 text-center">
            <Kpi label="Analysed" v={recs.length} />
            <Kpi label="Anomalous" v={flagged.length} accent />
            <Kpi label="Extreme" v={recs.filter(r => r.severity === 'extreme').length} />
          </div>
          <div className="mt-3 space-y-0.5" data-testid="aoi-anomaly-list">
            {flagged.slice(0, 12).map(r => (
              <button key={r.catchment_id} onClick={() => setSelectedCatchment(r.catchment_id)}
                className="flex w-full items-center gap-2 rounded px-1.5 py-1 text-left text-[11.5px] hover:bg-white/[0.06]">
                <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: SEVERITY[r.severity].color }} />
                <span className="num text-ink-100">{r.catchment_id}</span>
                <span className="flex-1 truncate text-ink-400">{r.contributors[0]?.label} {r.contributors[0]?.level !== 'normal' ? r.contributors[0]?.level : ''}</span>
                <span className="num text-ink-300">{fmt(r.primary_score, 3)}</span>
              </button>
            ))}
            {!flagged.length && <p className="text-[11.5px] text-ink-400">No catchment in this area exceeds the anomaly threshold.</p>}
            {flagged.length > 12 && <p className="px-1.5 text-[10.5px] text-ink-500">+{flagged.length - 12} more — click outlines on the map</p>}
          </div>
          <button onClick={makeReport} disabled={rep.busy} data-testid="assessment-report"
            className="mt-3 w-full rounded-md bg-white/[0.08] px-3 py-2 text-[11.5px] font-semibold text-white ring-1 ring-white/15 hover:bg-white/[0.14] disabled:opacity-50">
            {rep.busy ? 'Building assessment report… (≈1 min)' : 'Assessment report (PDF)'}
          </button>
          {rep.url && <a href={rep.url} target="_blank" rel="noreferrer" className="mt-1 block text-[11px] text-accent hover:underline">Open the generated report</a>}
          {rep.err && <p className="mt-1 text-[11px] text-red-300">{rep.err}</p>}
          <p className="mt-2 text-[10px] leading-snug text-ink-500">The report map uses the layers currently switched on. Model fitted on all {result!.assignments.length} hill catchments of {result!.region.name}; shown for this area only. Run {result!.run_id} · {result!.anomaly!.primary_name}. Not flood probabilities.</p>
        </div>
      )}

      <div className="px-3.5 py-3">
        <div className="label mb-1.5">{aoi ? 'Change area' : 'Choose a location above, or'}</div>
        <div className="space-y-1" data-testid="area-tools">
          {TOOLS.map(t => (
            <button key={t.id} onClick={() => setMapTool(mapTool === t.id ? 'none' : t.id)} data-testid={`tool-${t.id}`} aria-pressed={mapTool === t.id}
              className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left ${mapTool === t.id ? 'bg-accent/15 ring-1 ring-accent' : 'bg-white/[0.04] hover:bg-white/[0.08]'}`}>
              <ToolIcon id={t.id} />
              <span className="min-w-0"><span className="block text-[12px] text-ink-100">{t.label}</span><span className="block truncate text-[10.5px] text-ink-500">{t.hint}</span></span>
            </button>
          ))}
        </div>
        {aoiError && <p className="mt-2 rounded bg-red-500/10 px-2 py-1.5 text-[11px] text-red-200" data-testid="aoi-error">{aoiError}</p>}
        {!aoi && <p className="mt-2 text-[10.5px] text-ink-500">Data coverage: hill catchments (≥ 500 m) of Uttarakhand and Himachal Pradesh.</p>}
      </div>
    </aside>
  )
}

function Kpi({ label, v, accent }: { label: string; v: number; accent?: boolean }) {
  return <div><div className="label">{label}</div><div className={`num text-[18px] ${accent ? 'text-[#f28c28]' : 'text-white'}`}>{v}</div></div>
}

function ToolIcon({ id }: { id: MapTool }) {
  const p = { fill: 'none', stroke: '#b6ff3b', strokeWidth: 1.7, strokeLinejoin: 'round' as const }
  if (id === 'rect') return <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0"><rect {...p} x="4" y="6" width="16" height="12" /></svg>
  if (id === 'poly') return <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0"><path {...p} d="M5 8l6-4 8 5-2 10-10 1z" /></svg>
  return <Icon name="target" className="h-5 w-5 shrink-0 text-[#b6ff3b]" />
}
