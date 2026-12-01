import { useEffect, useState } from 'react'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Association } from '../api'
import { BAND_COLORS } from '../components/MapView'
import { Button, Segmented, fmt } from '../components/ui'
import { clusterColor, useApp } from '../store'

type Mode = 'clusters' | 'baseline' | 'anomaly'
type Props = { mode: Mode; setMode: (m: Mode) => void; onEventPoints: (fc: GeoJSON.FeatureCollection | null) => void }

export default function Validate({ mode, setMode, onEventPoints }: Props) {
  const { result, regionId, setPage, setShowEvents } = useApp()
  const [win, setWin] = useState<'concurrent' | 'out_of_period'>('concurrent')
  const [etype, setEtype] = useState<'all' | 'flash'>('all')
  const [open, setOpen] = useState(false)
  const [view, setView] = useState<'groups' | 'anomalies' | 'internal'>('groups')
  const hasRun = !!result && result.region.id === regionId
  const w = hasRun ? result.validation.windows[win] : undefined

  useEffect(() => { setShowEvents(true) }, [setShowEvents])
  useEffect(() => {
    if (!w) { onEventPoints(null); return }
    api.districtEvents(regionId, w.years[0], w.years[1], etype === 'flash').then(onEventPoints).catch(() => onEventPoints(null))
  }, [regionId, w?.years[0], w?.years[1], etype]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!hasRun) {
    return (
      <section className="panel absolute left-3 top-3 z-10 w-[364px] p-4">
        <h2 className="text-[13px] font-semibold tracking-wide text-white">VALIDATION</h2>
        <p className="mt-2 text-[12px] text-ink-400">Run detection on the map first — validation compares discovered groups and anomalies with independently recorded flood events.</p>
        <Button className="mt-3 w-full" onClick={() => setPage('map')}>Go to map</Button>
      </section>
    )
  }
  const d = w ? w[etype] : undefined
  const ce = d?.clusters.epsilon_squared ?? null
  const be = d?.baseline.epsilon_squared ?? null
  const verdict = ce === null || be === null ? 'not comparable' : ce > be * 1.1 ? 'stronger than baseline' : ce < be * 0.9 ? 'weaker than baseline' : 'similar to baseline'
  const chart = d ? [
    ...d.clusters.groups.map(g => ({ name: g.group < 0 ? 'N' : String(g.group), full: g.name, v: g.events_per_catchment_year, c: clusterColor(g.group) })),
    { name: '', full: '', v: 0, c: 'transparent' },
    ...d.baseline.groups.map(g => ({ name: g.name.split(' ')[0].slice(0, 3), full: `Baseline: ${g.name}`, v: g.events_per_catchment_year, c: BAND_COLORS[g.group] })),
  ] : []

  return (
    <section className="panel scroll-thin absolute bottom-3 left-3 top-3 z-10 w-[364px] overflow-y-auto p-4" data-testid="validate-panel">
      <h2 className="text-[13px] font-semibold tracking-wide text-white">VALIDATION</h2>
      <div className="mt-2"><Segmented size="sm" value={view} onChange={v => { setView(v); if (v === 'anomalies') setMode('anomaly'); else if (mode === 'anomaly') setMode('clusters') }} testId="validate-view" options={[
        { value: 'groups', label: 'Groups vs baseline' }, { value: 'anomalies', label: 'Anomalies' }, { value: 'internal', label: 'Internal quality' }]} /></div>
      {view === 'internal' ? <InternalQuality /> : <>
      <p className="mt-2 text-[11px] text-ink-400"><span className="label text-ink-300">External historical validation</span> · independent IMD-based India Flood Inventory records, never used for clustering, anomaly thresholds or model selection.</p>
      <div className="mt-3 space-y-2">
        <Segmented size="sm" value={win} onChange={setWin} testId="window-select" options={Object.entries(result.validation.windows).map(([k, v]) => ({
          value: k as 'concurrent' | 'out_of_period', label: `${k === 'concurrent' ? 'Same period' : 'Later'} ${v.years[0]}–${v.years[1]}` }))} />
        <Segmented size="sm" value={etype} onChange={setEtype} testId="event-type" options={[{ value: 'all', label: 'All floods' }, { value: 'flash', label: 'Flash / cloudburst' }]} />
        {view === 'groups' && <Segmented size="sm" value={mode === 'anomaly' ? 'clusters' : mode} onChange={setMode} testId="map-mode" options={[{ value: 'clusters', label: 'Map: groups' }, { value: 'baseline', label: 'Map: elevation bands' }]} />}
      </div>
      {view === 'anomalies' && <AnomalyValidationView win={win} etype={etype} />}
      {view === 'groups' && d && (
        <>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <Big label="Discovered groups" v={fmt(ce, 3)} accent />
            <Big label="Elevation baseline" v={fmt(be, 3)} />
          </div>
          <p className="mt-1.5 text-[11px] text-ink-400">Event-association strength (Kruskal–Wallis ε²): <span className="text-ink-100">{verdict}</span>.</p>
          <div className="label mb-1 mt-4">Recorded events per catchment · year</div>
          <div className="h-[150px]" data-testid="assoc-chart">
            <ResponsiveContainer>
              <BarChart data={chart} margin={{ left: -22, right: 0, top: 4, bottom: 0 }}>
                <XAxis dataKey="name" stroke="#5b6b7b" fontSize={10} tickLine={false} interval={0} />
                <YAxis stroke="#5b6b7b" fontSize={10} tickLine={false} tickFormatter={v => fmt(v, 2)} />
                <Tooltip contentStyle={{ background: '#0d1318', border: '1px solid #243241', fontSize: 11 }} labelFormatter={(_, p) => p?.[0]?.payload?.full}
                  formatter={(v) => [fmt(Number(v), 3), 'events / catchment / yr']} />
                <Bar isAnimationActive={false} dataKey="v" radius={2}>{chart.map((c, i) => <Cell key={i} fill={c.c} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            <Small label="Events" v={d.n_events} />
            <Small label="Matched" v={d.n_events_matched} />
            <Small label="Coverage" v={`${Math.round(d.spatial_coverage * 100)}%`} />
          </div>
          <button onClick={() => setOpen(o => !o)} className="mt-4 w-full rounded-lg bg-ink-800 px-3 py-2 text-left text-[11.5px] text-ink-200 hover:bg-ink-700" data-testid="methodology-toggle">
            {open ? '▾' : '▸'} Methodology &amp; detailed metrics
          </button>
          {open && (
            <div className="mt-2 space-y-3 text-[11px]" data-testid="methodology">
              <AssocTable title="Discovered groups" a={d.clusters} colors={g => clusterColor(g)} />
              <AssocTable title="Elevation tertiles" a={d.baseline} colors={g => BAND_COLORS[g]} />
              <p className="text-ink-400">Same-k elevation bands ε² = <span className="num text-ink-200">{fmt(d.baseline_same_k.epsilon_squared, 3)}</span> (controls for number of groups).</p>
              <ul className="list-disc space-y-1 pl-4 text-ink-400">{result.validation.notes.map(n => <li key={n}>{n}</li>)}</ul>
            </div>
          )}
        </>
      )}
      </>}
    </section>
  )
}

function AssocTable({ title, a, colors }: { title: string; a: Association; colors: (g: number) => string }) {
  return (
    <div>
      <div className="label mb-1">{title} · H={fmt(a.kruskal_H, 1)} · p={a.kruskal_p === null ? '–' : a.kruskal_p.toExponential(1)}</div>
      <table className="w-full">
        <thead><tr className="text-left text-ink-500"><th className="font-medium">Group</th><th className="font-medium">n</th><th className="font-medium">Events</th><th className="font-medium">Rate</th><th className="font-medium">Lift</th></tr></thead>
        <tbody className="num text-ink-200">
          {a.groups.map(g => (
            <tr key={g.group}>
              <td className="py-0.5 font-sans"><span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: colors(g.group) }} />{g.name}</td>
              <td>{g.n_catchments}</td><td>{g.n_events}</td><td>{fmt(g.association_rate, 2)}</td><td>{fmt(g.lift, 2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Big({ label, v, accent }: { label: string; v: string; accent?: boolean }) {
  return <div className="rounded-lg bg-ink-950/60 p-2.5 ring-1 ring-white/5"><div className="label">{label}</div><div className={`num text-xl ${accent ? 'text-accent' : 'text-ink-100'}`}>{v}</div></div>
}
function Small({ label, v }: { label: string; v: string | number }) {
  return <div><div className="label">{label}</div><div className="num text-[13px]">{v}</div></div>
}

function AnomalyValidationView({ win, etype }: { win: 'concurrent' | 'out_of_period'; etype: 'all' | 'flash' }) {
  const { result } = useApp()
  const av = result?.anomaly?.validation?.[win]?.[etype]
  if (!result?.anomaly) return <p className="mt-4 text-[11.5px] text-ink-400">This stored run predates anomaly detection — run detection again.</p>
  if (!av) return <p className="mt-4 text-[11.5px] text-ink-400">No validation window available.</p>
  const bands = result.baseline.bands
  return (
    <div className="mt-4 space-y-3" data-testid="anomaly-validation">
      <div className="grid grid-cols-2 gap-2">
        <Big label="Flagged · events/yr" v={fmt(av.events_per_catchment_year_flagged, 3)} accent />
        <Big label="Normal · events/yr" v={fmt(av.events_per_catchment_year_normal, 3)} />
      </div>
      <div className="grid grid-cols-3 gap-2 text-center">
        <Small label="Rate ratio" v={fmt(av.rate_ratio, 2)} />
        <Small label="Within bands" v={fmt(av.mean_within_band_rate_ratio, 2)} />
        <Small label="Mann–Whitney p" v={av.mann_whitney_p === null ? '–' : av.mann_whitney_p.toExponential(1)} />
      </div>
      <div>
        <div className="label mb-1">Stratified by elevation band (baseline control)</div>
        <table className="w-full text-[11px]">
          <thead><tr className="text-left text-ink-500"><th className="font-medium">Band</th><th className="font-medium">Flagged</th><th className="font-medium">Normal</th><th className="font-medium">Rate flagged</th><th className="font-medium">Rate normal</th></tr></thead>
          <tbody className="num text-ink-200">
            {av.elevation_stratified.map(s => (
              <tr key={s.band}><td className="py-0.5 font-sans text-ink-300">{bands.find(b => b.band === s.band)?.name ?? s.band}</td><td>{s.n_flagged}</td><td>{s.n_normal}</td><td>{fmt(s.rate_flagged, 3)}</td><td>{fmt(s.rate_normal, 3)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-[10.5px] leading-snug text-ink-500">
        Association, not prediction: a ratio above 1 means flagged catchments sit in districts with more recorded events. Events are
        district-level, so neighbouring catchments share them; the within-band ratio controls for elevation. Thresholds were fixed
        before looking at these records.
      </p>
    </div>
  )
}

function InternalQuality() {
  const { result } = useApp()
  if (!result) return null
  const m = result.selected.metrics, b = result.baseline.metrics, bk = result.baseline.same_k_metrics
  const rows: [string, number | null | undefined, number | null | undefined, number | null | undefined, number][] = [
    ['Silhouette ↑', m.silhouette, b.silhouette, bk.silhouette, 3], ['Davies–Bouldin ↓', m.davies_bouldin, b.davies_bouldin, bk.davies_bouldin, 2],
    ['Calinski–Harabasz ↑', m.calinski_harabasz, b.calinski_harabasz, bk.calinski_harabasz, 1], ['Bootstrap stability (ARI) ↑', m.stability, null, null, 2]]
  return (
    <div className="mt-3 space-y-3" data-testid="internal-quality">
      <p className="text-[11px] text-ink-400"><span className="label text-ink-300">Internal quality</span> · how compact, separated and reproducible the groups are in feature space. Says nothing about floods.</p>
      <table className="w-full text-[11px]">
        <thead><tr className="text-left text-ink-500"><th className="font-medium">Metric</th><th className="font-medium">{result.algorithm_name.replace('Hierarchical (Ward)', 'Ward')}</th><th className="font-medium">Elev. tertiles</th><th className="font-medium">Elev. same k</th></tr></thead>
        <tbody className="num text-ink-200">
          {rows.map(([l, a, x, y, d]) => <tr key={l}><td className="py-0.5 font-sans text-ink-300">{l}</td><td className="text-accent">{fmt(a ?? null, d)}</td><td>{fmt(x ?? null, d)}</td><td>{fmt(y ?? null, d)}</td></tr>)}
        </tbody>
      </table>
      <div>
        <div className="label mb-1">Algorithm comparison (selected configuration each)</div>
        <table className="w-full text-[11px]">
          <thead><tr className="text-left text-ink-500"><th className="font-medium">Model</th><th className="font-medium">k</th><th className="font-medium">Silh.</th><th className="font-medium">Stab.</th><th className="font-medium">Noise</th></tr></thead>
          <tbody className="num text-ink-200">
            {result.comparison.map(c => <tr key={c.algorithm}><td className="py-0.5 font-sans text-ink-300">{c.name}{c.algorithm === result.recommended_algorithm ? ' ★' : ''}</td><td>{c.metrics.n_clusters}</td><td>{fmt(c.metrics.silhouette, 2)}</td><td>{fmt(c.metrics.stability, 2)}</td><td>{c.metrics.n_noise}</td></tr>)}
          </tbody>
        </table>
        <p className="mt-1 text-[10px] text-ink-500">★ most defensible by internal criteria only. Selection never uses flood records.</p>
      </div>
    </div>
  )
}
