import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, pollJob, type Algorithm, type Aoi, type FeatureSet, type Job, type Neighbours, type Period, type Region, type RunResult, type Severity } from './api'

export type Page = 'map' | 'analysis' | 'validate' | 'reports'
export const PAGES: Page[] = ['map', 'analysis', 'validate', 'reports']
export type Basemap = 'satellite' | 'hybrid' | 'terrain'
export type MapTool = 'none' | 'pick' | 'rect' | 'poly'
export type RainLayer = 'rain_mean' | 'rain_jjas' | 'rain_rx1day' | 'rain_deviation' | 'soil_moisture'
export type TerrainLayer = 'elevation_class' | 'slope_class' | 'hillshade' | 'elevation' | 'slope'
/** @deprecated kept for compatibility: union of raster overlays */
export type EnvLayer = RainLayer | TerrainLayer
export type ColorBy = 'anomaly' | 'groups' | 'elevation'

export const CLUSTER_COLORS = ['#4c8dd6', '#d9775a', '#3fb68b', '#c9a44a', '#9277c9', '#cf6a9a', '#5bb7cf', '#97a64a']
export const NOISE_COLOR = '#7d8792'
export const clusterColor = (c: number) => (c < 0 ? NOISE_COLOR : CLUSTER_COLORS[c % CLUSTER_COLORS.length])
export const AOI_COLOR = '#b6ff3b'

/** Anomaly severity colours — unusualness of a catchment, NOT flood severity. */
export const SEVERITY: Record<Severity, { color: string; label: string }> = {
  normal: { color: '#5b8db8', label: 'Normal' },
  unusual: { color: '#f5a623', label: 'Unusual' },
  high: { color: '#e8412c', label: 'High anomaly' },
  extreme: { color: '#9e0b16', label: 'Extreme anomaly' },
  insufficient: { color: '#8a929c', label: 'Insufficient evidence' },
}

type State = {
  page: Page; setPage: (p: Page) => void
  regions: Region[]; periods: Period[]; featureSets: FeatureSet[]; algorithms: Algorithm[]
  regionId: string; setRegionId: (r: string) => void
  periodId: string; setPeriodId: (p: string) => void
  featureSet: string; setFeatureSet: (f: string) => void
  algorithm: string; setAlgorithm: (a: string) => void
  anomalyAlgorithm: string; setAnomalyAlgorithm: (a: string) => void
  peerBasis: string; setPeerBasis: (p: string) => void
  result: RunResult | null; setResult: (r: RunResult | null) => void
  loadRun: (runId: string) => Promise<void>
  selectedCatchment: string | null; setSelectedCatchment: (id: string | null) => void
  selectedCluster: number | null; setSelectedCluster: (c: number | null) => void
  compareCluster: number | null; setCompareCluster: (c: number | null) => void
  colorBy: ColorBy; setColorBy: (c: ColorBy) => void
  basemap: Basemap; setBasemap: (b: Basemap) => void
  envLayer: EnvLayer | null; setEnvLayer: (v: EnvLayer | null) => void
  rainLayer: RainLayer | null; setRainLayer: (v: RainLayer | null) => void
  terrainLayer: TerrainLayer | null; setTerrainLayer: (v: TerrainLayer | null) => void
  rainOpacity: number; setRainOpacity: (v: number) => void
  terrainOpacity: number; setTerrainOpacity: (v: number) => void
  anomalyOpacity: number; setAnomalyOpacity: (v: number) => void
  showBuiltup: boolean; setShowBuiltup: (v: boolean) => void
  builtupOpacity: number; setBuiltupOpacity: (v: number) => void
  majorRiversOnly: boolean; setMajorRiversOnly: (v: boolean) => void
  showFloodExtents: boolean; setShowFloodExtents: (v: boolean) => void
  overlayOpacity: number; setOverlayOpacity: (v: number) => void
  overlayYear: number | null; setOverlayYear: (v: number | null) => void
  showRivers: boolean; setShowRivers: (v: boolean) => void
  showAnomalies: boolean; setShowAnomalies: (v: boolean) => void
  showGroups: boolean; setShowGroups: (v: boolean) => void
  showFloods: boolean; setShowFloods: (v: boolean) => void
  showEvents: boolean; setShowEvents: (v: boolean) => void
  aoi: Aoi | null; setAoi: (a: Aoi | null) => void
  aoiError: string | null; setAoiError: (e: string | null) => void
  selectAreaFromGeometry: (g: GeoJSON.Geometry, name: string | null, kind: string) => Promise<void>
  selectLocation: (id: string) => Promise<void>
  mapTool: MapTool; setMapTool: (t: MapTool) => void
  neighbours: Neighbours | null; setNeighbours: (n: Neighbours | null) => void
  zoomBox: { bbox: [number, number, number, number]; n: number } | null; zoomTo: (bbox: [number, number, number, number]) => void
  focus: { lon: number; lat: number; zoom: number; n: number } | null; flyTo: (lon: number, lat: number, zoom?: number) => void
  panelCollapsed: boolean; setPanelCollapsed: (v: boolean) => void
  job: Job | null; runDetection: () => Promise<void>; running: boolean
  apiOnline: boolean | null; bootError: string | null
  refreshRegions: () => Promise<void>
}

const Ctx = createContext<State | null>(null)
const pageFromHash = (): Page => {
  const h = location.hash.slice(1)
  if ((PAGES as string[]).includes(h)) return h as Page
  return h === 'detect' || h === 'discover' ? 'analysis' : 'map'
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [page, setPage] = useState<Page>(pageFromHash)
  const [regions, setRegions] = useState<Region[]>([])
  const [periods, setPeriods] = useState<Period[]>([])
  const [featureSets, setFeatureSets] = useState<FeatureSet[]>([])
  const [algorithms, setAlgorithms] = useState<Algorithm[]>([])
  const [regionId, setRegionId] = useState('uttarakhand')
  const [periodId, setPeriodId] = useState('2001-2020')
  const [featureSet, setFeatureSet] = useState('behavioural')
  const [algorithm, setAlgorithm] = useState('kmeans')
  const [anomalyAlgorithm, setAnomalyAlgorithm] = useState('isolation_forest')
  const [peerBasis, setPeerBasis] = useState('cluster')
  const [result, setResult] = useState<RunResult | null>(null)
  const [selectedCatchment, setSelectedCatchment] = useState<string | null>(null)
  const [selectedCluster, setSelectedCluster] = useState<number | null>(null)
  const [compareCluster, setCompareCluster] = useState<number | null>(null)
  const [colorBy, setColorBy] = useState<ColorBy>('anomaly')
  const [basemap, setBasemap] = useState<Basemap>('satellite')
  const [rainLayer, setRainLayer] = useState<RainLayer | null>(null)
  const [terrainLayer, setTerrainLayer] = useState<TerrainLayer | null>(null)
  const [rainOpacity, setRainOpacity] = useState(0.7)
  const [terrainOpacity, setTerrainOpacity] = useState(0.6)
  const [anomalyOpacity, setAnomalyOpacity] = useState(0.3)
  const [showBuiltup, setShowBuiltup] = useState(false)
  const [builtupOpacity, setBuiltupOpacity] = useState(0.95)
  const [majorRiversOnly, setMajorRiversOnly] = useState(false)
  const [showFloodExtents, setShowFloodExtents] = useState(false)
  const envLayer: EnvLayer | null = rainLayer ?? terrainLayer
  const setEnvLayer = useCallback((v: EnvLayer | null) => {
    if (v === null) { setRainLayer(null); setTerrainLayer(null) }
    else if (v.startsWith('rain') || v === 'soil_moisture') setRainLayer(v as RainLayer)
    else setTerrainLayer(v as TerrainLayer)
  }, [])
  const [overlayOpacity, setOverlayOpacity] = useState(0.7)
  const [overlayYear, setOverlayYear] = useState<number | null>(null)
  const [showRivers, setShowRivers] = useState(false)
  const [showAnomalies, setShowAnomalies] = useState(true)
  const [showGroups, setShowGroups] = useState(false)
  const [showFloods, setShowFloods] = useState(false)
  const [showEvents, setShowEvents] = useState(false)
  const [aoi, setAoiRaw] = useState<Aoi | null>(null)
  const [aoiError, setAoiError] = useState<string | null>(null)
  const [mapTool, setMapTool] = useState<MapTool>('none')
  const [neighbours, setNeighbours] = useState<Neighbours | null>(null)
  const [zoomBox, setZoomBox] = useState<{ bbox: [number, number, number, number]; n: number } | null>(null)
  const [focus, setFocus] = useState<{ lon: number; lat: number; zoom: number; n: number } | null>(null)
  const [panelCollapsed, setPanelCollapsed] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [apiOnline, setApiOnline] = useState<boolean | null>(null)
  const [bootError, setBootError] = useState<string | null>(null)

  const refreshRegions = useCallback(async () => {
    const r = await api.regions()
    setRegions(r.regions); setPeriods(r.periods); setFeatureSets(r.feature_sets)
  }, [])

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout>
    const boot = () => Promise.all([refreshRegions(), api.algorithms().then(a => setAlgorithms(a.algorithms))])
      .then(() => { if (!cancelled) { setBootError(null); setApiOnline(true) } })
      .catch(e => { if (!cancelled) { setBootError(`Backend unreachable: ${e.message}`); setApiOnline(false); timer = setTimeout(boot, 3000) } })
    boot()
    return () => { cancelled = true; clearTimeout(timer) }
  }, [refreshRegions])

  useEffect(() => {
    const t = setInterval(() => { api.health().then(() => setApiOnline(true)).catch(() => setApiOnline(false)) }, 20000)
    return () => clearInterval(t)
  }, [])

  useEffect(() => { if (location.hash.slice(1) !== page) history.replaceState(null, '', `#${page}`) }, [page])
  useEffect(() => {
    const onHash = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const zoomTo = useCallback((bbox: [number, number, number, number]) => setZoomBox(z => ({ bbox, n: (z?.n ?? 0) + 1 })), [])
  const flyTo = useCallback((lon: number, lat: number, zoom = 11) => setFocus(f => ({ lon, lat, zoom, n: (f?.n ?? 0) + 1 })), [])
  useEffect(() => { setNeighbours(null) }, [selectedCatchment])

  const setAoi = useCallback((a: Aoi | null) => {
    setAoiRaw(a); setSelectedCatchment(null); setNeighbours(null); setAoiError(null)
    if (a) { setRegionId(a.region); zoomTo(a.bbox) }
  }, [zoomTo])

  const selectAreaFromGeometry = useCallback(async (g: GeoJSON.Geometry, name: string | null, kind: string) => {
    setAoiError(null)
    try { setAoi(await api.createAoi(g, name, kind)) } catch (e) { setAoiError((e as Error).message) }
  }, [setAoi])

  const selectLocation = useCallback(async (id: string) => {
    setAoiError(null)
    const [rid, kind] = id.split(':')
    if (kind === 'town') return // towns are navigation targets, handled by the caller with flyTo
    setRegionId(rid)
    try {
      const loc = await api.locationGeometry(id)
      await selectAreaFromGeometry(loc.geometry, loc.name, loc.kind)
    } catch (e) { setAoiError((e as Error).message) }
  }, [selectAreaFromGeometry])

  const loadRun = useCallback(async (runId: string) => {
    const r = await api.result(runId)
    setRegionId(r.region.id); setPeriodId(r.period.id); setFeatureSet(r.feature_set.id)
    setAlgorithm(r.requested_algorithm || r.algorithm)
    if (r.anomaly) { setAnomalyAlgorithm(r.anomaly.primary); setPeerBasis(r.anomaly.peer_basis) }
    setResult(r); setSelectedCluster(null); setCompareCluster(null)
  }, [])

  const running = job?.status === 'running' || job?.status === 'queued'
  const runDetection = useCallback(async () => {
    setSelectedCatchment(null); setSelectedCluster(null); setCompareCluster(null)
    const { job_id } = await api.run({ region: aoi?.region ?? regionId, period: periodId, feature_set: featureSet, algorithm,
      anomaly_algorithm: anomalyAlgorithm, peer_basis: peerBasis, aoi_id: aoi?.aoi_id })
    const j = await pollJob(job_id, setJob)
    if (j.status === 'done' && j.result_id) { await loadRun(j.result_id); setShowAnomalies(true); setColorBy('anomaly') }
    refreshRegions().catch(() => undefined)
  }, [aoi, regionId, periodId, featureSet, algorithm, anomalyAlgorithm, peerBasis, loadRun, refreshRegions])

  const value = useMemo<State>(() => ({
    page, setPage, regions, periods, featureSets, algorithms, regionId, setRegionId, periodId, setPeriodId, featureSet, setFeatureSet,
    algorithm, setAlgorithm, anomalyAlgorithm, setAnomalyAlgorithm, peerBasis, setPeerBasis, result, setResult, loadRun,
    selectedCatchment, setSelectedCatchment, selectedCluster, setSelectedCluster, compareCluster, setCompareCluster, colorBy, setColorBy,
    basemap, setBasemap, envLayer, setEnvLayer, rainLayer, setRainLayer, terrainLayer, setTerrainLayer, rainOpacity, setRainOpacity,
    terrainOpacity, setTerrainOpacity, anomalyOpacity, setAnomalyOpacity, showBuiltup, setShowBuiltup, builtupOpacity, setBuiltupOpacity,
    majorRiversOnly, setMajorRiversOnly, showFloodExtents, setShowFloodExtents, overlayOpacity, setOverlayOpacity, overlayYear, setOverlayYear, showRivers, setShowRivers,
    showAnomalies, setShowAnomalies, showGroups, setShowGroups, showFloods, setShowFloods, showEvents, setShowEvents,
    aoi, setAoi, aoiError, setAoiError, selectAreaFromGeometry, selectLocation, mapTool, setMapTool, neighbours, setNeighbours,
    zoomBox, zoomTo, focus, flyTo, panelCollapsed, setPanelCollapsed, job, runDetection, running, apiOnline, bootError, refreshRegions,
  }), [page, regions, periods, featureSets, algorithms, regionId, periodId, featureSet, algorithm, anomalyAlgorithm, peerBasis, result,
    loadRun, selectedCatchment, selectedCluster, compareCluster, colorBy, basemap, envLayer, setEnvLayer, rainLayer, terrainLayer, rainOpacity,
    terrainOpacity, anomalyOpacity, showBuiltup, builtupOpacity, majorRiversOnly, showFloodExtents, overlayOpacity, overlayYear, showRivers,
    showAnomalies, showGroups, showFloods, showEvents, aoi, setAoi, aoiError, selectAreaFromGeometry, selectLocation, mapTool, neighbours,
    zoomBox, zoomTo, focus, flyTo, panelCollapsed, job, runDetection, running, apiOnline, bootError, refreshRegions])

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useApp() {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp outside AppProvider')
  return v
}

export function profileName(result: RunResult | null, c: number) {
  return result?.profiles.find(p => p.cluster === c)?.name ?? (c < 0 ? 'Noise' : `Group ${c}`)
}

/** Anomaly records of the current result restricted to the selected area (results are regional). */
export function useAoiAnomalies() {
  const { result, aoi } = useApp()
  return useMemo(() => {
    if (!result?.anomaly || !aoi || aoi.region !== result.region.id) return []
    const ids = new Set(aoi.catchment_ids)
    return result.anomaly.records.filter(r => ids.has(r.catchment_id))
  }, [result, aoi])
}
