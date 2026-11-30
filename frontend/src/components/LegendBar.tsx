import { useEffect, useRef, useState } from 'react'
import { api, type LayerMeta } from '../api'
import { AOI_COLOR, SEVERITY, useApp, useAoiAnomalies } from '../store'

/** Bottom legend: entries only for layers currently on the map, plus data sources. */
export default function LegendBar() {
  const s = useApp()
  const { aoi, rainLayer, terrainLayer, showBuiltup, overlayYear, setOverlayYear, showFloods, showFloodExtents, showRivers, majorRiversOnly,
    result, regionId, periodId, showAnomalies, basemap } = s
  const recs = useAoiAnomalies()
  const [metas, setMetas] = useState<Record<string, LayerMeta | null>>({})
  const latest = useRef<Record<string, string>>({})
  useEffect(() => {
    const want: [string, string | null, Record<string, string>][] = [
      ['rain', rainLayer, rainLayer === 'rain_deviation' && overlayYear ? { year: String(overlayYear) } : {}],
      ['terrain', terrainLayer, {}],
      ['builtup', showBuiltup && aoi ? 'builtup' : null, result ? { run_id: result.run_id } : {}],
    ]
    want.forEach(([slot, layer, extra]) => {
      if (!layer) { latest.current[slot] = ''; setMetas(m => ({ ...m, [slot]: null })); return }
      const q = new URLSearchParams({ period: result?.period.id ?? periodId, ...extra })
      if (aoi) q.set('aoi_id', aoi.aoi_id)
      const token = `${layer}|${q.toString()}`
      latest.current[slot] = token // ignore responses that arrive after a newer selection
      api.layerMeta(aoi?.region ?? regionId, layer, q.toString())
        .then(meta => { if (latest.current[slot] === token) setMetas(m => ({ ...m, [slot]: meta })) })
        .catch(() => { if (latest.current[slot] === token) setMetas(m => ({ ...m, [slot]: null })) })
    })
  }, [rainLayer, terrainLayer, showBuiltup, aoi?.aoi_id, overlayYear, result?.run_id]) // eslint-disable-line react-hooks/exhaustive-deps
  const sevs = (['extreme', 'high', 'unusual'] as const).filter(k => recs.some(r => r.severity === k))
  const anomalies = showAnomalies && sevs.length > 0
  const fmtN = (v: number | null) => (v === null ? '' : Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(1) : v.toFixed(2))
  const rain = metas.rain, terr = metas.terrain, bu = metas.builtup

  return (
    <footer className="z-20 flex min-h-8 shrink-0 flex-wrap items-center gap-x-5 gap-y-1 border-t border-white/[0.07] bg-[#0b1016] px-3 py-1.5 text-[10.5px] text-ink-300" data-testid="legend-bar">
      <span className="label shrink-0">Legend</span>
      {aoi && <Item><span className="h-2.5 w-4 border-[1.5px]" style={{ borderColor: AOI_COLOR }} />Selected area</Item>}
      {anomalies && sevs.map(k => <Item key={k}><span className="h-2.5 w-4 border-2" style={{ borderColor: SEVERITY[k].color, background: `${SEVERITY[k].color}55` }} />{SEVERITY[k].label} catchment</Item>)}
      {rain && (
        <Item>
          <span>{rain.label}{rain.year ? ` ${rain.year}` : ''}</span>
          <span className="num text-ink-500">{fmtN(rain.vmin)}</span>
          {rain.stops && <span className="h-2 w-16 rounded-sm" style={{ background: `linear-gradient(90deg, ${rain.stops.join(',')})` }} />}
          <span className="num text-ink-500">{fmtN(rain.vmax)} {rain.unit}</span>
          {rain.years && rainLayer === 'rain_deviation' && (
            <select aria-label="Deviation year" value={overlayYear ?? rain.year} onChange={e => setOverlayYear(Number(e.target.value))} className="h-5 rounded bg-ink-900 px-1 text-[10px]">
              {rain.years.map(y => <option key={y} value={y}>{y}</option>)}
            </select>
          )}
        </Item>
      )}
      {terr && (terr.classes
        ? <Item><span>{terr.label}:</span>{terr.classes.map(c => <span key={c.label} className="flex items-center gap-1"><span className="h-2 w-2.5" style={{ background: c.color }} />{c.label}</span>)}</Item>
        : <Item><span>{terr.label}</span>{terr.stops && <span className="h-2 w-16 rounded-sm" style={{ background: `linear-gradient(90deg, ${terr.stops.join(',')})` }} />}</Item>)}
      {bu && bu.classes?.map(c => <Item key={c.label}><span className="h-2.5 w-2.5" style={{ background: c.color }} />{c.label}</Item>)}
      {bu?.stats && <Item><span className="text-ink-500">built-up {String(bu.stats.builtup_km2)} km² ({bu.resolution})</span></Item>}
      {showRivers && <Item><span className="h-[3px] w-4 bg-[#0b4fb3]" />Major river{!majorRiversOnly && <><span className="ml-2 h-[1.5px] w-4 bg-[#4fb3ff]" />Stream</>}</Item>}
      {showFloods && <><Item><span className="h-2.5 w-2.5 bg-[#38bdf8] ring-1 ring-white" />IFI records (district)</Item><Item><span className="h-2.5 w-2.5 rotate-45 bg-[#a78bfa] ring-1 ring-white" />DFO event centroid</Item></>}
      {showFloods && showFloodExtents && <Item><span className="h-2.5 w-4 border border-dashed border-[#b36bff]" />Historical DFO extent</Item>}
      {!aoi && !rain && !terr && !showFloods && !showRivers && <span className="text-ink-500">Choose a location or draw an area to begin.</span>}
      <span className="ml-auto shrink-0 text-ink-500">
        {basemap === 'terrain' ? 'Topo © Esri' : 'Imagery © Esri, Maxar'} · HydroBASINS · CHIRPS · Copernicus DEM · ESA WorldCover{result ? ` · run ${result.run_id}` : ''} · anomaly ≠ flood probability
      </span>
    </footer>
  )
}

function Item({ children }: { children: React.ReactNode }) {
  return <span className="flex shrink-0 items-center gap-1.5">{children}</span>
}
