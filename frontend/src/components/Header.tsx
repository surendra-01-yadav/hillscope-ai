import { useEffect, useRef, useState } from 'react'
import { STATIC, api, type Locations } from '../api'
import StageList from './StageList'
import { useApp, type Page } from '../store'

const TABS: { id: Page; label: string }[] = [{ id: 'map', label: 'Map' }, { id: 'analysis', label: 'Analysis' }, { id: 'validate', label: 'Validate' }, { id: 'reports', label: 'Reports' }]

/** Header: locations list, observation period, Run detection, advanced settings, and compact section tabs. */
export default function Header() {
  const app = useApp()
  const { periods, periodId, setPeriodId, apiOnline, runDetection, running, job, aoi, page, setPage } = app
  const [showJob, setShowJob] = useState(false)
  const [adv, setAdv] = useState(false)
  // the progress popover closes itself shortly after a successful run so it never covers the results
  useEffect(() => {
    if (job?.status !== 'done') return
    const t = setTimeout(() => setShowJob(false), 4000)
    return () => clearTimeout(t)
  }, [job?.status])

  return (
    <header className="z-30 flex h-12 shrink-0 items-center gap-3 border-b border-white/[0.07] bg-[#0b1016] px-3" data-testid="header">
      <div className="flex shrink-0 items-center gap-2 pr-2">
        <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" className="h-6 w-6" />
        <span className="text-[12.5px] font-bold tracking-[0.16em] text-white">HILLSCOPE AI</span>
      </div>
      <LocationsMenu />
      <select aria-label="Observation period" data-testid="header-period" value={periodId} onChange={e => setPeriodId(e.target.value)}
        className="h-8 rounded-md border border-white/10 bg-[#111821] px-2 text-[12px] text-ink-100 outline-none focus:border-accent/60" title="CHIRPS rainfall period used for the features">
        {periods.map(p => <option key={p.id} value={p.id}>Period {p.label}</option>)}
      </select>
      <div className="relative">
        <button onClick={() => { setShowJob(true); runDetection().catch(() => undefined) }} disabled={running || !aoi || STATIC}
          data-testid="header-run" title={aoi ? `Detect anomalies for ${aoi.name}` : 'Select an area first'}
          className="flex h-8 items-center gap-2 rounded-md bg-accent px-4 text-[12px] font-bold tracking-[0.12em] text-ink-950 shadow hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40">
          <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" aria-hidden><path d="M7 4l13 8-13 8z" fill="currentColor" /></svg>
          {running ? 'RUNNING…' : 'RUN DETECTION'}
        </button>
        {showJob && job && (
          <div className="panel absolute left-0 top-10 z-40 w-80 p-3" data-testid="header-job">
            <div className="mb-2 flex items-center justify-between">
              <span className="label">{job.status === 'done' ? 'Detection complete' : job.status === 'failed' ? 'Detection failed' : 'Running detection'}</span>
              <button onClick={() => setShowJob(false)} className="text-[11px] text-ink-400 hover:text-white">close</button>
            </div>
            <StageList job={job} />
          </div>
        )}
      </div>
      <div className="relative">
        <button onClick={() => setAdv(a => !a)} aria-expanded={adv} data-testid="advanced-button" title="Advanced settings"
          className={`flex h-8 w-8 items-center justify-center rounded-md border border-white/10 text-ink-300 hover:text-white ${adv ? 'bg-ink-800' : 'bg-[#111821]'}`}>
          <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z" /></svg>
        </button>
        {adv && <Advanced onClose={() => setAdv(false)} />}
      </div>
      <div className="flex-1" />
      <nav className="flex items-center gap-0.5" aria-label="Primary">
        {TABS.map(t => (
          <button key={t.id} onClick={() => setPage(t.id)} data-testid={`nav-${t.id}`} aria-current={page === t.id ? 'page' : undefined}
            className={`rounded-md px-2.5 py-1.5 text-[11.5px] font-medium ${page === t.id ? 'bg-ink-800 text-white' : 'text-ink-400 hover:text-white'}`}>{t.label}</button>
        ))}
      </nav>
      <span className="flex items-center gap-1.5 pl-2 text-[10.5px] text-ink-400" data-testid="system-status" title="Backend health (checked every 20 s)">
        <span className={`h-1.5 w-1.5 rounded-full ${apiOnline ? 'bg-emerald-400' : apiOnline === false ? 'bg-danger' : 'bg-ink-600'}`} />
        {STATIC ? 'Snapshot' : apiOnline ? 'API online' : apiOnline === false ? 'API offline' : '…'}
      </span>
    </header>
  )
}

/** Grouped list of real places: districts, river sub-basins (become the AOI), towns (navigation). */
function LocationsMenu() {
  const { selectLocation, flyTo, aoi } = useApp()
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState<'basins' | 'districts' | 'towns'>('basins')
  const [locs, setLocs] = useState<Locations | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => { if (open && !locs) api.locations().then(setLocs).catch(e => setErr(e.message)) }, [open, locs])
  useEffect(() => {
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    window.addEventListener('mousedown', close)
    return () => window.removeEventListener('mousedown', close)
  }, [])
  const items = locs ? locs[tab] : []
  const groups = Array.from(new Set(items.map(i => i.region_name)))
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(o => !o)} data-testid="locations-button" aria-expanded={open}
        className="flex h-8 w-[300px] items-center gap-2 rounded-md border border-white/10 bg-[#111821] px-2.5 text-left text-[12px] text-ink-100 hover:border-white/25">
        <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-accent" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M12 21s-6-5.3-6-10a6 6 0 1112 0c0 4.7-6 10-6 10z" /><circle cx="12" cy="11" r="2" /></svg>
        <span className="flex-1 truncate">{aoi ? aoi.name : 'Choose a location…'}</span>
        <span className="text-ink-500">▾</span>
      </button>
      {open && (
        <div className="panel absolute left-0 top-10 z-40 w-[360px] overflow-hidden" data-testid="locations-menu">
          <div className="flex border-b border-white/[0.07]">
            {([['basins', 'River sub-basins'], ['districts', 'Districts'], ['towns', 'Towns']] as const).map(([k, l]) => (
              <button key={k} onClick={() => setTab(k)} className={`flex-1 py-2 text-[11.5px] font-medium ${tab === k ? 'border-b-2 border-accent text-white' : 'text-ink-400 hover:text-white'}`} data-testid={`loc-tab-${k}`}>{l}</button>
            ))}
          </div>
          <div className="scroll-thin max-h-[420px] overflow-y-auto py-1">
            {err && <p className="px-3 py-2 text-[11.5px] text-red-300">{err}</p>}
            {!locs && !err && <p className="px-3 py-2 text-[11.5px] text-ink-500">Loading locations…</p>}
            {groups.map(gname => (
              <div key={gname}>
                <div className="label px-3 pb-1 pt-2">{gname}</div>
                {items.filter(i => i.region_name === gname).map(i => (
                  <button key={i.id} data-testid={`loc-${i.id}`}
                    onClick={() => { setOpen(false); if (tab === 'towns' && i.lon && i.lat) flyTo(i.lon, i.lat, 11.5); else selectLocation(i.id) }}
                    className="flex w-full items-center justify-between gap-2 px-3 py-1.5 text-left text-[12px] text-ink-200 hover:bg-white/[0.05]">
                    <span className="truncate">{i.name}</span>
                    <span className="num shrink-0 text-[10.5px] text-ink-500">
                      {tab === 'towns' ? `pop. ${(i.population ?? 0).toLocaleString()}` : `${(i.area_km2 ?? 0).toLocaleString()} km²${i.n_catchments ? ` · ${i.n_catchments} catchments` : ''}`}
                    </span>
                  </button>
                ))}
              </div>
            ))}
          </div>
          <div className="border-t border-white/[0.07] px-3 py-1.5 text-[10px] text-ink-500">
            {tab === 'towns' ? 'Towns zoom the map; then pick a catchment or draw an area.' : 'Selecting sets the analysis area.'} Source: {locs?.sources[tab] ?? '…'}
          </div>
        </div>
      )}
    </div>
  )
}

function Advanced({ onClose }: { onClose: () => void }) {
  const { featureSets, featureSet, setFeatureSet, algorithms, algorithm, setAlgorithm, anomalyAlgorithm, setAnomalyAlgorithm, peerBasis, setPeerBasis } = useApp()
  const sel = 'h-7 w-full rounded border border-white/10 bg-[#0b1016] px-1.5 text-[11.5px] text-ink-100'
  return (
    <div className="panel absolute left-0 top-10 z-40 w-72 space-y-2.5 p-3" data-testid="advanced-panel">
      <div className="flex items-center justify-between"><span className="label">Advanced settings</span><button onClick={onClose} className="text-[11px] text-ink-400 hover:text-white">close</button></div>
      <p className="text-[10.5px] text-ink-500">Defaults are the validated configuration. Change only for comparison experiments.</p>
      <label className="block text-[11px] text-ink-300">Anomaly detector
        <select className={sel} value={anomalyAlgorithm} onChange={e => setAnomalyAlgorithm(e.target.value)} data-testid="adv-anomaly">
          <option value="isolation_forest">Isolation Forest (default)</option><option value="lof">Local Outlier Factor</option>
        </select></label>
      <label className="block text-[11px] text-ink-300">Peer groups
        <select className={sel} value={peerBasis} onChange={e => setPeerBasis(e.target.value)} data-testid="adv-peers">
          <option value="cluster">Behaviour groups (default)</option><option value="terrain_knn">Similar terrain (25 nearest)</option>
        </select></label>
      <label className="block text-[11px] text-ink-300">Features
        <select className={sel} value={featureSet} onChange={e => setFeatureSet(e.target.value)} data-testid="adv-features">
          {featureSets.map(f => <option key={f.id} value={f.id}>{f.label}{f.id === 'behavioural' ? ' (default)' : ''}</option>)}
        </select></label>
      <label className="block text-[11px] text-ink-300">Behaviour discovery
        <select className={sel} value={algorithm} onChange={e => setAlgorithm(e.target.value)} data-testid="adv-clustering">
          {algorithms.map(a => <option key={a.id} value={a.id}>{a.name}{a.id === 'kmeans' ? ' (default)' : ''}</option>)}
        </select></label>
    </div>
  )
}
