import { useState } from 'react'
import { useApp, type Basemap, type RainLayer, type TerrainLayer } from '../store'
import { Icon } from './ui'

const RAIN: [RainLayer, string][] = [['rain_mean', 'Annual'], ['rain_jjas', 'Monsoon'], ['rain_rx1day', 'Max 1-day'], ['rain_deviation', 'Deviation'], ['soil_moisture', 'Soil moisture']]
const TERRAIN: [TerrainLayer, string][] = [['elevation_class', 'Elevation'], ['slope_class', 'Slope'], ['hillshade', 'Hillshade']]

/** Compact thematic layer manager — six independent categories, all optional layers OFF by default. */
export default function LayerPanel({ left }: { left: number }) {
  const s = useApp()
  const [open, setOpen] = useState(false)
  const hasResult = !!s.result?.anomaly && !!s.aoi && s.aoi.region === s.result.region.id
  const active = [s.rainLayer, s.terrainLayer, s.showBuiltup, s.showRivers, s.showFloods, s.showGroups].filter(Boolean).length

  if (!open) {
    return (
      <button onClick={() => setOpen(true)} data-testid="layers-button" style={{ left }}
        className="absolute top-3 z-10 flex items-center gap-1.5 rounded-md bg-[#0b1016]/90 px-2.5 py-1.5 text-[11.5px] text-ink-100 shadow ring-1 ring-white/15 hover:text-white">
        <Icon name="layers" className="h-4 w-4" /> Layers{active ? <span className="num rounded bg-accent px-1 text-[10px] text-ink-950">{active}</span> : null}
      </button>
    )
  }
  return (
    <div className="scroll-thin absolute top-3 z-10 max-h-[calc(100%-4rem)] w-[226px] overflow-y-auto rounded-lg bg-[#0b1016]/95 text-[11.5px] shadow-xl ring-1 ring-white/15" style={{ left }} data-testid="layer-panel">
      <div className="flex items-center justify-between border-b border-white/[0.07] px-3 py-2">
        <span className="label text-ink-200">Thematic layers</span>
        <button onClick={() => setOpen(false)} aria-label="Close layers" className="text-ink-500 hover:text-white"><Icon name="close" className="h-3.5 w-3.5" /></button>
      </div>
      <div className="border-b border-white/[0.07] px-3 py-2">
        <div className="flex rounded bg-black/40 p-0.5" role="radiogroup" data-testid="basemap">
          {(['satellite', 'hybrid', 'terrain'] as Basemap[]).map(b => (
            <button key={b} role="radio" aria-checked={s.basemap === b} onClick={() => s.setBasemap(b)}
              className={`flex-1 rounded px-1 py-1 text-[10.5px] capitalize ${s.basemap === b ? 'bg-ink-700 text-white' : 'text-ink-400 hover:text-white'}`}>{b}</button>
          ))}
        </div>
      </div>

      <Cat n={1} title="ML anomalies" swatch="#e8412c" on={s.showAnomalies && hasResult} onToggle={s.setShowAnomalies} disabled={!hasResult} testId="toggle-anomalies"
        opacity={s.anomalyOpacity} setOpacity={s.setAnomalyOpacity} note={hasResult ? 'Anomalous catchments in the area (model results)' : 'Select an area and run detection'}>
        <Check label="Behaviour groups" value={s.showGroups} onChange={s.setShowGroups} disabled={!hasResult} testId="toggle-groups" />
      </Cat>
      <Cat n={2} title="Rainfall" swatch="#2b8cbe" on={!!s.rainLayer} onToggle={v => s.setRainLayer(v ? 'rain_mean' : null)} testId="toggle-rain"
        opacity={s.rainOpacity} setOpacity={s.setRainOpacity} note="CHIRPS 0.05° · soil: ERA5-Land 0.25°">
        <Chips items={RAIN} active={s.rainLayer} onPick={id => s.setRainLayer(id as RainLayer)} />
      </Cat>
      <Cat n={3} title="Terrain" swatch="#b08a62" on={!!s.terrainLayer} onToggle={v => s.setTerrainLayer(v ? 'elevation_class' : null)} testId="toggle-terrain"
        opacity={s.terrainOpacity} setOpacity={s.setTerrainOpacity} note="Copernicus GLO-90, native 90 m">
        <Chips items={TERRAIN} active={s.terrainLayer} onPick={id => s.setTerrainLayer(id as TerrainLayer)} />
      </Cat>
      <Cat n={4} title="Settlements" swatch="#ff2a1f" on={s.showBuiltup && !!s.aoi} onToggle={s.setShowBuiltup} disabled={!s.aoi} testId="toggle-builtup"
        opacity={s.builtupOpacity} setOpacity={s.setBuiltupOpacity} note={s.aoi ? 'ESA WorldCover built-up land · exposure, not house-level risk' : 'Select an area first'} />
      <Cat n={5} title="Rivers" swatch="#0b4fb3" on={s.showRivers} onToggle={s.setShowRivers} testId="toggle-rivers" note="HydroRIVERS · Strahler order">
        <Check label="Major rivers only (order ≥ 4)" value={s.majorRiversOnly} onChange={s.setMajorRiversOnly} testId="toggle-major" />
      </Cat>
      <Cat n={6} title="Historical evidence" swatch="#19c3e6" on={s.showFloods} onToggle={s.setShowFloods} testId="toggle-floods" note="IFI (district) · Dartmouth FO" last>
        <Check label="Mapped DFO flood extents" value={s.showFloodExtents} onChange={s.setShowFloodExtents} testId="toggle-extents" />
      </Cat>
    </div>
  )
}

function Cat({ n, title, swatch, on, onToggle, disabled, testId, opacity, setOpacity, note, children, last }: {
  n: number; title: string; swatch: string; on: boolean; onToggle: (v: boolean) => void; disabled?: boolean; testId: string
  opacity?: number; setOpacity?: (v: number) => void; note: string; children?: React.ReactNode; last?: boolean
}) {
  return (
    <div className={`px-3 py-2 ${last ? '' : 'border-b border-white/[0.07]'}`} data-testid={`cat-${n}`}>
      <label className={`flex cursor-pointer items-center gap-2 ${disabled ? 'cursor-default opacity-40' : ''}`}>
        <input type="checkbox" checked={on} disabled={disabled} onChange={e => onToggle(e.target.checked)} data-testid={testId} className="accent-[#3ec5b4]" />
        <span className="h-2.5 w-2.5 rounded-sm" style={{ background: swatch }} />
        <span className="flex-1 font-semibold text-ink-100">{title}</span>
      </label>
      <div className="mt-0.5 pl-6 text-[10px] text-ink-500">{note}</div>
      {on && (children || setOpacity) && (
        <div className="mt-1.5 space-y-1.5 pl-6">
          {children}
          {setOpacity && opacity !== undefined && (
            <input type="range" min={0.1} max={1} step={0.05} value={opacity} onChange={e => setOpacity(Number(e.target.value))} aria-label={`${title} opacity`} className="w-full accent-[#3ec5b4]" />
          )}
        </div>
      )}
    </div>
  )
}

function Chips({ items, active, onPick }: { items: [string, string][]; active: string | null; onPick: (id: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1">
      {items.map(([id, l]) => (
        <button key={id} onClick={() => onPick(id)} aria-pressed={active === id} data-testid={`overlay-${id}`}
          className={`rounded px-1.5 py-0.5 text-[10.5px] ${active === id ? 'bg-accent text-ink-950' : 'bg-white/[0.06] text-ink-200 hover:bg-white/[0.12]'}`}>{l}</button>
      ))}
    </div>
  )
}

function Check({ label, value, onChange, disabled, testId }: { label: string; value: boolean; onChange: (v: boolean) => void; disabled?: boolean; testId?: string }) {
  return (
    <label className={`flex cursor-pointer items-center gap-2 text-[11px] ${disabled ? 'cursor-default opacity-40' : 'text-ink-200'}`}>
      <input type="checkbox" checked={value && !disabled} disabled={disabled} onChange={e => onChange(e.target.checked)} data-testid={testId} className="accent-[#3ec5b4]" />
      {label}
    </label>
  )
}
