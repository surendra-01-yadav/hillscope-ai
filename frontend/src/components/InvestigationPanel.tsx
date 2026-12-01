import { useEffect, useRef, useState } from 'react'
import { api, type CatchmentDetail, type Investigation, type NeighbourItem } from '../api'
import { SEVERITY, clusterColor, useApp } from '../store'
import { Button, Icon, NatureBadge, fmt } from './ui'

const METHOD_LABEL: Record<string, string> = { isolation_forest: 'Isolation Forest', lof: 'LOF', peer: 'Peer-relative' }
const fmtV = (v: number | null | undefined) => (v === null || v === undefined ? '–' : Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2))
type Tab = 'overview' | 'neighbours' | 'evidence'

/** Catchment investigation. Every value comes from the stored run through the backend. */
export default function InvestigationPanel() {
  const { selectedCatchment, setSelectedCatchment, result, regionId, periodId, neighbours, setNeighbours,
    setShowFloods, panelCollapsed, setPanelCollapsed } = useApp()
  const [inv, setInv] = useState<Investigation | null>(null)
  const [basic, setBasic] = useState<CatchmentDetail | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('overview')
  const [all, setAll] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [report, setReport] = useState<{ url?: string; err?: string }>({})
  const evidenceRef = useRef<HTMLDivElement>(null)
  const hasRun = !!result && result.region.id === regionId
  const runId = hasRun ? result.run_id : undefined
  const withAnomaly = hasRun && !!result.anomaly

  useEffect(() => {
    setInv(null); setBasic(null); setErr(null); setAll(false); setReport({}); setTab('overview')
    if (!selectedCatchment) return
    setPanelCollapsed(false)
    if (withAnomaly && runId) api.investigation(runId, selectedCatchment).then(setInv).catch(e => setErr(e.message))
    else api.catchment(selectedCatchment, regionId, hasRun ? result.period.id : periodId, runId).then(setBasic).catch(e => setErr(e.message))
  }, [selectedCatchment, runId, withAnomaly]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!selectedCatchment) return null
  if (panelCollapsed) {
    return (
      <button onClick={() => setPanelCollapsed(false)} data-testid="panel-expand"
        className="panel absolute right-3 top-3 z-20 flex items-center gap-2 px-3 py-2 text-[11.5px] text-ink-100">
        <span className="h-2 w-2 rounded-full" style={{ background: inv ? SEVERITY[inv.anomaly.severity].color : '#8393a3' }} />
        {selectedCatchment} · investigation ‹
      </button>
    )
  }
  const a = inv?.anomaly
  const sev = a ? SEVERITY[a.severity] : null
  const cmp = (k: string) => inv?.comparison.find(c => c.key === k)
  const level = (k: string) => {
    const c = a?.contributors.find(x => x.feature === k)
    if (c) return c.level
    const v = cmp(k)
    if (!v?.peer || v.value === null) return 'normal'
    return v.value > v.peer.p90 ? 'high' : v.value < v.peer.p10 ? 'low' : 'normal'
  }

  const actions = {
    neighbours: async () => {
      if (!runId) return
      setTab('neighbours')
      if (neighbours?.catchment_id === selectedCatchment) return
      setBusy('neighbours')
      try { setNeighbours(await api.neighbours(runId, selectedCatchment)) } catch (e) { setErr((e as Error).message) } finally { setBusy(null) }
    },
    evidence: () => { setTab('evidence'); setShowFloods(true); setTimeout(() => evidenceRef.current?.scrollIntoView({ behavior: 'smooth' }), 50) },
    report: async () => {
      if (!runId) return
      setBusy('report'); setReport({})
      try { const r = await api.catchmentReport(runId, selectedCatchment); setReport({ url: r.url }); window.open(r.url, '_blank') }
      catch (e) { setReport({ err: (e as Error).message }) } finally { setBusy(null) }
    },
  }
  const compKeys = a ? a.contributors.map(c => c.feature) : []
  const comparison = inv ? (all ? inv.comparison : inv.comparison.filter(c => compKeys.includes(c.key)).sort((x, y) => compKeys.indexOf(x.key) - compKeys.indexOf(y.key))) : []

  return (
    <aside className="scroll-thin absolute right-3 top-3 z-20 max-h-[calc(100%-1.5rem)] w-[340px] overflow-y-auto rounded-lg bg-[#0b1016]/95 shadow-xl ring-1 ring-white/15" data-testid="investigation-panel">
      <div className="sticky top-0 z-10 border-b border-white/[0.07] bg-[#0b1016]">
        <div className="flex items-start gap-3 px-4 pt-3">
          <div className="min-w-0 flex-1">
            <div className="label" style={{ color: sev?.color }}>{a ? (a.status === 'unusual' ? 'Anomaly detected' : a.status === 'normal' ? 'Normal observation' : 'Insufficient evidence') : 'Catchment'}</div>
            <div className="num truncate text-[16px] font-semibold text-white">{selectedCatchment}</div>
            <div className="text-[11px] text-ink-400">{inv ? `${inv.region} · ${inv.district ?? '–'} district` : basic?.assignment?.district ?? ''}</div>
          </div>
          {a && sev && <Gauge pct={a.primary_percentile} color={sev.color} />}
          <div className="flex flex-col gap-1">
            <button onClick={() => setSelectedCatchment(null)} className="text-ink-400 hover:text-white" aria-label="Close"><Icon name="close" className="h-4 w-4" /></button>
            <button onClick={() => setPanelCollapsed(true)} className="text-[12px] text-ink-400 hover:text-white" aria-label="Collapse panel" data-testid="panel-collapse">›</button>
          </div>
        </div>
        {inv && (
          <div className="grid grid-cols-3 gap-1 px-4 py-2.5" data-testid="panel-actions">
            <ActionBtn label="Compare neighbours" onClick={actions.neighbours} active={tab === 'neighbours'} busy={busy === 'neighbours'} testId="act-neighbours" />
            <ActionBtn label="Historical evidence" onClick={actions.evidence} active={tab === 'evidence'} testId="act-evidence" />
            <ActionBtn label="Generate report" onClick={actions.report} busy={busy === 'report'} testId="catchment-report" />
          </div>
        )}
      </div>
      {err && <div className="px-4 py-3 text-[12px] text-red-300">{err}</div>}
      {!inv && !basic && !err && <div className="px-4 py-3 text-[12px] text-ink-500">Loading…</div>}
      {report.url && <div className="px-4 pt-2 text-[11px]"><a className="text-accent hover:underline" href={report.url} target="_blank" rel="noreferrer">Open generated PDF</a></div>}
      {report.err && <div className="px-4 pt-2 text-[11px] text-red-300">{report.err}</div>}

      {inv && a && sev && (
        <div className="space-y-4 px-4 py-3">
          <Block title="Location">
            <Row l="Latitude" v={`${fmt(inv.geometry.centroid[1], 4)}° N`} /><Row l="Longitude" v={`${fmt(inv.geometry.centroid[0], 4)}° E`} />
            <Row l="Catchment area" v={`${fmt(inv.geometry.area_km2, 1)} km²`} />
            <p className="text-[10px] text-ink-500">Geometric centroid of the HydroBASINS L12 polygon. The map marker is a representative point inside the polygon; the anomaly applies to the whole catchment, not a point within it.</p>
          </Block>

          <Block title="ML analysis" testId="anomaly-status">
            <Row l="Status" v={a.status === 'unusual' ? `Unusual · ${sev.label}` : a.status === 'normal' ? 'Normal' : 'Insufficient evidence'} color={sev.color} />
            <Row l="Algorithm" v={inv.primary_name} />
            <Row l="Anomaly score" v={`${fmt(a.primary_score, 4)} (P${Math.round(a.primary_percentile * 100)})`} />
            <Row l="Behaviour group" v={<span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm" style={{ background: clusterColor(inv.behaviour_group.cluster) }} />{inv.behaviour_group.name ?? `Group ${inv.behaviour_group.cluster}`}</span>} />
            <Row l="Peer comparison" v={`${a.peer_relative} (${a.peer_count})`} />
            <div className="flex flex-wrap gap-1 pt-0.5">
              {Object.entries(a.flags).map(([m, f]) => (
                <span key={m} title={`score ${fmt(a.scores[m], 3)} · percentile ${Math.round(a.percentiles[m] * 100)}`}
                  className={`rounded px-1.5 py-0.5 text-[9.5px] font-medium ${f ? 'bg-warn/15 text-warn' : 'bg-ink-800 text-ink-500'}`}>{METHOD_LABEL[m]} {f ? 'flags' : 'normal'}</span>
              ))}
            </div>
            <p className="text-[10px] text-ink-500">Scores measure unusualness of environmental features — not flood probability.</p>
          </Block>

          {tab === 'overview' && (
            <>
              <Block title="Contributing features" testId="key-features">
                {([['rain_annual', 'Rainfall (annual)'], ['rx1day', 'Max 1-day rainfall'], ['slope_mean', 'Slope'], ['era5_soil_moisture_mean', 'Soil moisture'], ['flashiness_proxy', 'Runoff proxy (est.)']] as const).map(([k, l]) => {
                  const c = cmp(k)
                  const v = c?.value ?? inv.basics[k] ?? null
                  const lv = level(k)
                  return (
                    <div key={k} className="flex items-center gap-2 text-[11.5px]">
                      <span className="flex-1 text-ink-300">{l}</span>
                      <span className="num text-ink-100">{fmtV(v)} <span className="text-ink-500">{c?.unit ?? ''}</span></span>
                      <Level lv={lv} />
                    </div>
                  )
                })}
                <div className="pt-1 text-[10px] text-ink-500">Level vs peers. Runoff proxy is an estimate from terrain and rainfall, not observed discharge.</div>
              </Block>
              <Block title={`Strongest drivers · ${a.explanation_basis.replace(/_/g, ' ')}`} testId="contributors">
                {a.contributors.map(c => (
                  <div key={c.feature} className="flex items-center gap-2 text-[11px]" title={`${c.label}: ${fmtV(c.value)} ${c.unit} · peer median ${fmtV(c.peer_median)}${c.imputed ? ' · imputed' : ''}`}>
                    <span className="flex-1 truncate text-ink-200">{c.label}</span>
                    <span className="num w-12 text-right text-ink-400">{fmt(c.deviation, 1)}σ</span>
                    <Level lv={c.level} />
                  </div>
                ))}
              </Block>
              <section data-testid="peer-comparison">
                <div className="mb-1.5 flex items-center justify-between">
                  <div className="label">Feature comparison with peers</div>
                  <button className="text-[10.5px] text-accent hover:underline" onClick={() => setAll(v => !v)}>{all ? 'Top drivers' : `All ${inv.comparison.length}`}</button>
                </div>
                <div className="space-y-2">{comparison.map(c => <PeerStrip key={c.key} c={c} level={level(c.key)} />)}</div>
                <p className="mt-1.5 text-[10px] text-ink-500">Bar: peer P10–P90 (darker P25–P75) · tick: peer median · dot: this catchment.</p>
              </section>
            </>
          )}

          {tab === 'neighbours' && (
            <section data-testid="neighbours">
              {!neighbours || neighbours.catchment_id !== selectedCatchment ? <p className="text-[11.5px] text-ink-500">Loading neighbours…</p> : (
                <>
                  <NbList title="Geographic neighbours" swatch="border-[#38e1ff] border-dashed" items={neighbours.geographic}
                    extra={n => `${fmt(n.distance_km ?? null, 1)} km${n.adjacent ? ' · adjacent' : ''}${n.also_behavioural_peer ? ' · also behavioural peer' : ''}`} sel={neighbours.selected} />
                  <NbList title="Behaviourally similar catchments" swatch="border-[#ff7ad9] border-dotted" items={neighbours.behavioural}
                    extra={n => `feature distance ${fmt(n.feature_distance ?? null, 2)} · ${fmt(n.distance_km ?? null, 0)} km away${n.also_geographic_neighbour ? ' · also neighbour' : ''}`} sel={neighbours.selected} />
                  <p className="mt-2 text-[10px] leading-snug text-ink-500">{neighbours.note}</p>
                  <button className="mt-1 text-[11px] text-accent hover:underline" onClick={() => setTab('overview')}>← back to overview</button>
                </>
              )}
            </section>
          )}

          {tab === 'evidence' && (
            <section ref={evidenceRef} data-testid="historical-evidence">
              <div className="label mb-1.5">Historical evidence</div>
              <div className="text-[12px] text-ink-200"><span className="num">{inv.events.length}</span> IFI records in {inv.district ?? 'this'} district
                {inv.events.some(e => e.flash_type) && <span className="text-ink-400"> · {inv.events.filter(e => e.flash_type).length} flash/cloudburst</span>}</div>
              <ul className="mt-1.5 space-y-0.5 text-[10.5px] text-ink-400">
                {inv.events.slice(0, 14).map(e => <li key={e.event_id}><span className="num text-ink-300">{e.start_date}</span> · {e.cause}{e.flash_type ? ' · flash' : ''}</li>)}
              </ul>
              <p className="mt-1.5 text-[10px] leading-snug text-ink-500">{inv.evidence_note} Recorded-event symbols are now shown on the map with their spatial uncertainty.</p>
              <button className="mt-1 text-[11px] text-accent hover:underline" onClick={() => setTab('overview')}>← back to overview</button>
            </section>
          )}
        </div>
      )}

      {basic && (
        <div className="space-y-2 px-4 py-3 text-[12px]" data-testid="basic-panel">
          <p className="text-ink-400">{hasRun ? 'This stored run has no anomaly analysis. Run detection to investigate anomalies.' : 'Run detection to compute groups and anomalies.'}</p>
          {basic.features.filter(f => ['area_km2', 'elev_mean', 'slope_mean', 'rain_annual', 'rx1day'].includes(f.key)).map(f => (
            <div key={f.key} className="flex justify-between"><span className="text-ink-300">{f.label}</span><span className="num">{fmtV(f.value)} {f.unit}</span></div>
          ))}
        </div>
      )}
      {inv && <div className="px-4 pb-3"><Button variant="ghost" className="w-full" onClick={() => setSelectedCatchment(null)}>← Back to selected area</Button></div>}
    </aside>
  )
}

function Gauge({ pct, color }: { pct: number; color: string }) {
  const r = 22, c = 2 * Math.PI * r
  return (
    <div className="relative h-[58px] w-[58px] shrink-0" title="Anomaly-score percentile within the region (not a risk score)" data-testid="gauge">
      <svg viewBox="0 0 58 58" className="h-full w-full -rotate-90">
        <circle cx="29" cy="29" r={r} fill="none" stroke="#243241" strokeWidth="5" />
        <circle cx="29" cy="29" r={r} fill="none" stroke={color} strokeWidth="5" strokeLinecap="round" strokeDasharray={`${c * pct} ${c}`} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="num text-[15px] font-semibold leading-none text-white">{Math.round(pct * 100)}</span>
        <span className="text-[7.5px] uppercase tracking-wide text-ink-500">pctl</span>
      </div>
    </div>
  )
}

function ActionBtn({ label, onClick, active, busy, testId }: { label: string; onClick: () => void; active?: boolean; busy?: boolean; testId: string }) {
  return (
    <button onClick={onClick} disabled={busy} data-testid={testId}
      className={`rounded-md px-1 py-1.5 text-[10px] font-semibold leading-tight ${active ? 'bg-accent text-ink-950' : 'bg-ink-800 text-ink-200 hover:bg-ink-700'} disabled:opacity-50`}>
      {busy ? '…' : label}
    </button>
  )
}

function Block({ title, children, testId }: { title: string; children: React.ReactNode; testId?: string }) {
  return <section className="space-y-1" data-testid={testId}><div className="label mb-1">{title}</div>{children}</section>
}

function Row({ l, v, color }: { l: string; v: React.ReactNode; color?: string }) {
  return <div className="flex justify-between gap-3 text-[11.5px]"><span className="text-ink-400">{l}</span><span className="text-right text-ink-100" style={{ color }}>{v}</span></div>
}

function Level({ lv }: { lv: string }) {
  return <span className={`w-14 shrink-0 rounded text-center text-[9px] font-bold tracking-wide ${lv === 'high' ? 'bg-warn/15 text-warn' : lv === 'low' ? 'bg-sky-500/15 text-sky-300' : 'bg-ink-800 text-ink-400'}`}>{lv.toUpperCase()}</span>
}

function NbList({ title, swatch, items, extra, sel }: { title: string; swatch: string; items: NeighbourItem[]; extra: (n: NeighbourItem) => string; sel: NeighbourItem }) {
  const { setSelectedCatchment } = useApp()
  return (
    <div className="mb-3">
      <div className="mb-1 flex items-center gap-2"><span className={`h-3 w-5 border-2 ${swatch}`} /><span className="label">{title}</span></div>
      <table className="w-full text-[10.5px]">
        <thead><tr className="text-left text-ink-500"><th className="font-medium">Catchment</th><th className="font-medium">Level</th><th className="font-medium">Rain</th><th className="font-medium">Slope</th><th className="font-medium">Runoff</th></tr></thead>
        <tbody className="num text-ink-200">
          <tr className="text-ink-400"><td className="py-0.5">selected</td><td>{sel.severity}</td><td>{fmtV(sel.values.rain_annual)}</td><td>{fmtV(sel.values.slope_mean)}</td><td>{fmtV(sel.values.flashiness_proxy)}</td></tr>
          {items.map(n => (
            <tr key={n.catchment_id} className="cursor-pointer hover:bg-ink-850" onClick={() => setSelectedCatchment(n.catchment_id)} title={extra(n)}>
              <td className="py-0.5">{n.catchment_id.slice(-6)}</td>
              <td><span className="inline-block h-2 w-2 rounded-full" style={{ background: SEVERITY[n.severity ?? 'normal'].color }} /></td>
              <td>{fmtV(n.values.rain_annual)}</td><td>{fmtV(n.values.slope_mean)}</td><td>{fmtV(n.values.flashiness_proxy)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PeerStrip({ c, level }: { c: Investigation['comparison'][number]; level?: string }) {
  if (!c.peer || c.value === null) return null
  const lo = Math.min(c.peer.p10, c.value, c.region.p10)
  const hi = Math.max(c.peer.p90, c.value, c.region.p90)
  const span = hi - lo || 1
  const x = (v: number) => `${((v - lo) / span) * 100}%`
  const dot = level === 'high' ? '#e0b13c' : level === 'low' ? '#5bb7cf' : '#e7ecf0'
  return (
    <div>
      <div className="flex justify-between text-[10.5px]">
        <span className="flex items-center gap-1.5 truncate text-ink-300">{c.label} <NatureBadge nature={c.nature} /></span>
        <span className="num text-ink-200">{fmtV(c.value)} <span className="text-ink-500">{c.unit}</span></span>
      </div>
      <div className="relative mt-1 h-2.5">
        <div className="absolute top-1/2 h-[3px] -translate-y-1/2 rounded bg-ink-700" style={{ left: x(c.peer.p10), width: `calc(${x(c.peer.p90)} - ${x(c.peer.p10)})` }} />
        <div className="absolute top-1/2 h-[5px] -translate-y-1/2 rounded bg-ink-500" style={{ left: x(c.peer.p25), width: `calc(${x(c.peer.p75)} - ${x(c.peer.p25)})` }} />
        <div className="absolute top-0 h-2.5 w-[2px] bg-ink-200" style={{ left: x(c.peer.median) }} />
        <div className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-ink-900" style={{ left: x(c.value), background: dot }} />
      </div>
    </div>
  )
}
