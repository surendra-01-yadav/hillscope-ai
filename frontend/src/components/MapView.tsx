import { useEffect, useMemo, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import type { GeoJSONSource, Map as MLMap, StyleSpecification } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
// Bundle MapLibre's module worker (with its shared chunk) so it also loads under a sub-path such as GitHub Pages.
import mapWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
maplibregl.setWorkerUrl(mapWorkerUrl)
import { api } from '../api'
import { AOI_COLOR, CLUSTER_COLORS, NOISE_COLOR, SEVERITY, useApp, useAoiAnomalies } from '../store'

export type ColorMode = 'elevation' | 'clusters' | 'baseline' | 'anomaly'
export const BAND_COLORS = ['#7fb7a4', '#d9a55b', '#c46a6a']
export const ELEV_STOPS: [number, string][] = [[500, '#1f4d5a'], [1500, '#3f7f6e'], [2500, '#9a9a5b'], [3500, '#b58552'], [4500, '#c9b8a8'], [5500, '#f1f1f1']]
type Expr = maplibregl.ExpressionSpecification
const E = (x: unknown) => x as Expr
const EMPTY: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: [] }
const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services'

const STYLE: StyleSpecification = {
  version: 8,
  glyphs: 'https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf',
  sources: {
    satellite: { type: 'raster', tiles: [`${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 19, attribution: 'Imagery © Esri, Maxar, Earthstar Geographics' },
    places: { type: 'raster', tiles: [`${ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 19 },
    roads: { type: 'raster', tiles: [`${ESRI}/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 19 },
    terrain: { type: 'raster', tiles: [`${ESRI}/World_Topo_Map/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 19, attribution: 'Topographic map © Esri' },
  },
  layers: [
    { id: 'bg', type: 'background', paint: { 'background-color': '#0a0f14' } },
    { id: 'satellite', type: 'raster', source: 'satellite' },
    { id: 'terrain', type: 'raster', source: 'terrain', layout: { visibility: 'none' } },
  ],
}

const SEV = SEVERITY
const sevExpr = E(['match', ['get', 'severity'], 'unusual', SEV.unusual.color, 'high', SEV.high.color, 'extreme', SEV.extreme.color, SEV.normal.color])

function warnIcon(fill: string, size = 48): ImageData {
  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')!
  g.lineJoin = 'round'; g.lineWidth = size * 0.07; g.strokeStyle = '#ffffff'; g.fillStyle = fill
  g.beginPath(); g.moveTo(size / 2, size * 0.08); g.lineTo(size * 0.94, size * 0.88); g.lineTo(size * 0.06, size * 0.88); g.closePath(); g.fill(); g.stroke()
  g.fillStyle = '#ffffff'; g.fillRect(size * 0.465, size * 0.34, size * 0.07, size * 0.3)
  g.beginPath(); g.arc(size / 2, size * 0.75, size * 0.045, 0, Math.PI * 2); g.fill()
  return g.getImageData(0, 0, size, size)
}
function shapeIcon(kind: 'square' | 'diamond', fill: string, size = 40): ImageData {
  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')!
  g.lineWidth = size * 0.08; g.strokeStyle = '#ffffff'; g.fillStyle = fill
  g.beginPath()
  if (kind === 'square') g.rect(size * 0.2, size * 0.2, size * 0.6, size * 0.6)
  else { g.moveTo(size / 2, size * 0.1); g.lineTo(size * 0.9, size / 2); g.lineTo(size / 2, size * 0.9); g.lineTo(size * 0.1, size / 2); g.closePath() }
  g.fill(); g.stroke()
  return g.getImageData(0, 0, size, size)
}

type Props = { colorMode: ColorMode; eventPoints?: GeoJSON.FeatureCollection | null }

export default function MapView({ colorMode, eventPoints }: Props) {
  const el = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MLMap | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [geo, setGeo] = useState<Record<string, GeoJSON.FeatureCollection>>({})
  const [hover, setHover] = useState<{ x: number; y: number; text: string } | null>(null)
  const draft = useRef<{ start?: maplibregl.LngLat; pts: [number, number][] }>({ pts: [] })
  const app = useApp()
  const { regions, result, basemap, selectedCatchment, setSelectedCatchment, showEvents, aoi, mapTool, setMapTool,
    selectAreaFromGeometry, rainLayer, terrainLayer, rainOpacity, terrainOpacity, anomalyOpacity, showBuiltup, builtupOpacity,
    majorRiversOnly, showFloodExtents, overlayYear, showRivers, showFloods, showAnomalies, showGroups, neighbours,
    zoomBox, zoomTo, focus, regionId, periodId, page, panelCollapsed, selectedCluster, compareCluster } = app
  const aoiRecs = useAoiAnomalies()
  const anomById = useMemo(() => new Map(aoiRecs.map(r => [r.catchment_id, r])), [aoiRecs])
  const hasRun = !!result && result.region.id === regionId
  const sidePad = (page === 'validate' || page === 'analysis' ? 380 : 260)

  // ---- init
  useEffect(() => {
    if (!el.current || mapRef.current) return
    const map = new maplibregl.Map({ container: el.current, style: STYLE, center: [78.6, 31.0], zoom: 6.4, attributionControl: { compact: true }, maxPitch: 60 })
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'bottom-right')
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left')
    map.once('style.load', () => {
      map.addImage('warn-extreme', warnIcon(SEV.extreme.color), { pixelRatio: 2 })
      map.addImage('warn-high', warnIcon(SEV.high.color), { pixelRatio: 2 })
      map.addImage('warn-unusual', warnIcon(SEV.unusual.color), { pixelRatio: 2 })
      for (const [n, k, c] of [['ev-ifi', 'square', '#38bdf8'], ['ev-dfo', 'diamond', '#a78bfa'], ['ev-ifi-flash', 'square', '#ff4d6d'], ['ev-dfo-flash', 'diamond', '#ff4d6d']] as const)
        map.addImage(n, shapeIcon(k, c), { pixelRatio: 2 })
      map.addSource('catchments', { type: 'geojson', data: EMPTY, promoteId: 'catchment_id' })
      // thematic fills exist but are filtered to the AOI (or off) — no blanket colouring
      map.addLayer({ id: 'c-fill', type: 'fill', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'fill-color': '#888', 'fill-opacity': 0.3 } })
      map.addLayer({ id: 'pick-line', type: 'line', source: 'catchments', layout: { visibility: 'none' }, paint: { 'line-color': '#ffffff', 'line-width': 0.7, 'line-opacity': 0.55 } })
      map.addLayer({ id: 'pick-hit', type: 'fill', source: 'catchments', layout: { visibility: 'none' }, paint: { 'fill-color': '#ffffff', 'fill-opacity': ['case', ['boolean', ['feature-state', 'hover'], false], 0.18, 0.001] } })
      map.addLayer({ id: 'grp-line', type: 'line', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'line-color': '#ffffff', 'line-width': 0.6, 'line-opacity': 0.6 } })
      map.addSource('rivers', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'rivers', type: 'line', source: 'rivers', layout: { visibility: 'none', 'line-cap': 'round' }, paint: {
        'line-color': ['case', ['>=', ['get', 'ORD_STRA'], 4], '#0b4fb3', '#4fb3ff'], 'line-opacity': 0.95,
        'line-width': ['interpolate', ['linear'], ['get', 'ORD_STRA'], 1, 0.6, 3, 1.1, 4, 2, 6, 3, 8, 4.5] } })
      map.addSource('dfo', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'dfo-line', type: 'line', source: 'dfo', layout: { visibility: 'none' }, paint: { 'line-color': '#b36bff', 'line-width': 1.3, 'line-dasharray': [3, 2] } })
      map.addLayer({ id: 'anom-fill', type: 'fill', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'fill-color': sevExpr, 'fill-opacity': 0.22 } })
      map.addLayer({ id: 'anom-line', type: 'line', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'line-color': sevExpr, 'line-width': 2 } })
      map.addLayer({ id: 'nb-geo', type: 'line', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'line-color': '#38e1ff', 'line-width': 2, 'line-dasharray': [2, 1.5] } })
      map.addLayer({ id: 'nb-beh', type: 'line', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'line-color': '#ff7ad9', 'line-width': 2, 'line-dasharray': [0.6, 1.4] } })
      map.addSource('aoi', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'aoi-line', type: 'line', source: 'aoi', paint: { 'line-color': AOI_COLOR, 'line-width': 1.8 } })
      map.addLayer({ id: 'sel-line', type: 'line', source: 'catchments', filter: ['==', ['get', 'catchment_id'], ''], paint: { 'line-color': '#ffffff', 'line-width': 2.6 } })
      map.addSource('marks', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'marks', type: 'symbol', source: 'marks', layout: { 'icon-image': ['concat', 'warn-', ['get', 'severity']], 'icon-size': 0.75, 'icon-allow-overlap': true } })
      map.addSource('floods', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'flood-unc', type: 'circle', source: 'floods', layout: { visibility: 'none' }, paint: {
        'circle-color': ['match', ['get', 'kind'], 'dfo', '#a78bfa', '#38bdf8'], 'circle-opacity': 0.05,
        'circle-stroke-color': ['match', ['get', 'kind'], 'dfo', '#a78bfa', '#38bdf8'], 'circle-stroke-opacity': 0.5, 'circle-stroke-width': 1,
        'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 0, ['/', ['*', ['get', 'uncertainty_km'], 1000], 135574], 20, ['/', ['*', ['get', 'uncertainty_km'], 1048576000], 135574]] } })
      map.addLayer({ id: 'flood-sym', type: 'symbol', source: 'floods', layout: { visibility: 'none', 'icon-allow-overlap': true,
        'icon-image': ['concat', 'ev-', ['get', 'kind'], ['case', ['>', ['get', 'flash'], 0], '-flash', '']], 'icon-size': 0.55,
        'text-field': ['case', ['==', ['get', 'kind'], 'ifi'], ['to-string', ['get', 'count']], ''], 'text-size': 10, 'text-offset': [0, 1.2],
        'text-font': ['Noto Sans Regular'], 'text-allow-overlap': true }, paint: { 'text-color': '#ffffff', 'text-halo-color': '#000000', 'text-halo-width': 1.2 } })
      map.addSource('events', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'ev-circle', type: 'circle', source: 'events', layout: { visibility: 'none' }, paint: {
        'circle-color': ['case', ['>', ['get', 'flash'], 0], '#ff4d6d', '#ffd166'], 'circle-opacity': 0.85, 'circle-stroke-color': '#000', 'circle-stroke-width': 1,
        'circle-radius': ['interpolate', ['linear'], ['sqrt', ['get', 'count']], 1, 5, 4, 13, 8, 22] } })
      map.addSource('draft', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'draft-fill', type: 'fill', source: 'draft', paint: { 'fill-color': AOI_COLOR, 'fill-opacity': 0.08 } })
      map.addLayer({ id: 'draft-line', type: 'line', source: 'draft', paint: { 'line-color': AOI_COLOR, 'line-width': 1.6, 'line-dasharray': [2, 1] } })
      map.addLayer({ id: 'draft-pts', type: 'circle', source: 'draft', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 3.5, 'circle-color': AOI_COLOR, 'circle-stroke-color': '#000', 'circle-stroke-width': 1 } })
      setLoaded(true)
    })
    mapRef.current = map
    if (import.meta.env.DEV) (window as unknown as { __hsMap: MLMap }).__hsMap = map
    return () => { map.remove(); mapRef.current = null }
  }, [])

  // ---- catchment geometry for all prepared regions (needed for picking and for the AOI results)
  useEffect(() => {
    regions.filter(r => r.prepared && !geo[r.id]).forEach(r => {
      api.catchments(r.id).then(gj => setGeo(g => ({ ...g, [r.id]: gj }))).catch(() => undefined)
    })
  }, [regions]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    const assign = new Map((hasRun ? result.assignments : []).map(a => [a.catchment_id, a]))
    const names = new Map((result?.profiles ?? []).map(p => [p.cluster, p.name]))
    const features = Object.entries(geo).flatMap(([rid, fc]) => fc.features.map(f => {
      const id = String(f.properties?.catchment_id)
      const a = rid === regionId ? assign.get(id) : undefined
      const an = anomById.get(id)
      return { ...f, properties: { ...f.properties, region: rid, cluster: a ? a.cluster : -99, band: a ? a.baseline_band : -99,
        cluster_name: a ? names.get(a.cluster) : undefined, severity: an?.severity ?? 'none', score: an?.primary_score ?? 0 } }
    }))
    ;(map.getSource('catchments') as GeoJSONSource).setData({ type: 'FeatureCollection', features })
  }, [geo, result, hasRun, anomById, regionId, loaded])

  // ---- AOI outline
  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    ;(map.getSource('aoi') as GeoJSONSource).setData(aoi ? { type: 'Feature', geometry: aoi.geometry, properties: {} } : EMPTY)
  }, [aoi, loaded])

  // ---- what is drawn on top of the imagery
  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    const inAoi = aoi ? aoi.catchment_ids : []
    const flagged = aoiRecs.filter(r => r.status === 'unusual').map(r => r.catchment_id)
    const anomOn = showAnomalies && (page !== 'validate' || colorMode === 'anomaly')
    map.setFilter('anom-fill', ['in', ['get', 'catchment_id'], ['literal', anomOn ? flagged : []]])
    map.setPaintProperty('anom-fill', 'fill-opacity', anomalyOpacity)
    map.setFilter('anom-line', ['in', ['get', 'catchment_id'], ['literal', anomOn ? flagged : []]])
    // optional thematic colouring, restricted to catchments inside the AOI
    let thematic: string[] = []
    let color: Expr = E('#888')
    if (hasRun && page === 'validate' && colorMode !== 'anomaly') {
      thematic = aoi ? inAoi : result.assignments.map(a => a.catchment_id)
      color = colorMode === 'baseline' ? E(['match', ['get', 'band'], 0, BAND_COLORS[0], 1, BAND_COLORS[1], 2, BAND_COLORS[2], '#444'])
        : E(['match', ['get', 'cluster'], -1, NOISE_COLOR, ...CLUSTER_COLORS.flatMap((c, i) => [i, c]), '#444'])
    } else if (hasRun && showGroups) {
      thematic = aoi ? inAoi : []
      color = E(['match', ['get', 'cluster'], -1, NOISE_COLOR, ...CLUSTER_COLORS.flatMap((c, i) => [i, c]), '#444'])
    }
    const fc = [selectedCluster, compareCluster].filter((c): c is number => c !== null)
    map.setFilter('c-fill', ['in', ['get', 'catchment_id'], ['literal', thematic]])
    map.setFilter('grp-line', ['in', ['get', 'catchment_id'], ['literal', thematic]])
    map.setPaintProperty('c-fill', 'fill-color', color)
    map.setPaintProperty('c-fill', 'fill-opacity', fc.length ? E(['case', ['in', ['get', 'cluster'], ['literal', fc]], 0.55, 0.05]) : 0.35)
    map.setFilter('sel-line', ['==', ['get', 'catchment_id'], selectedCatchment ?? ''])
    // warning symbol only where it helps: the selected anomaly and extreme anomalies in the AOI
    const marks = aoiRecs.filter(r => r.status === 'unusual' && anomOn && (r.catchment_id === selectedCatchment || r.severity === 'extreme'))
      .map(r => ({ type: 'Feature' as const, geometry: { type: 'Point' as const, coordinates: [r.lon, r.lat] }, properties: { catchment_id: r.catchment_id, severity: r.severity } }))
    ;(map.getSource('marks') as GeoJSONSource).setData({ type: 'FeatureCollection', features: marks })
    // basemap
    map.setLayoutProperty('satellite', 'visibility', basemap === 'terrain' ? 'none' : 'visible')
    map.setLayoutProperty('terrain', 'visibility', basemap === 'terrain' ? 'visible' : 'none')
    for (const id of ['hy-places', 'hy-roads']) if (map.getLayer(id)) map.removeLayer(id)
    if (basemap === 'hybrid') {
      map.addLayer({ id: 'hy-roads', type: 'raster', source: 'roads', paint: { 'raster-opacity': 0.8 } }, 'c-fill')
      map.addLayer({ id: 'hy-places', type: 'raster', source: 'places' }, 'c-fill')
    }
  }, [loaded, aoi, aoiRecs, showAnomalies, showGroups, hasRun, result, page, colorMode, selectedCatchment, basemap, selectedCluster, compareCluster, anomalyOpacity])

  // ---- neighbours
  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    map.setFilter('nb-geo', ['in', ['get', 'catchment_id'], ['literal', neighbours ? neighbours.geographic.map(n => n.catchment_id) : []]])
    map.setFilter('nb-beh', ['in', ['get', 'catchment_id'], ['literal', neighbours ? neighbours.behavioural.map(n => n.catchment_id) : []]])
    if (neighbours) {
      const pts = [...neighbours.geographic, ...neighbours.behavioural, neighbours.selected].filter(n => n.lon)
      zoomTo([Math.min(...pts.map(p => p.lon)) - 0.04, Math.min(...pts.map(p => p.lat)) - 0.04, Math.max(...pts.map(p => p.lon)) + 0.04, Math.max(...pts.map(p => p.lat)) + 0.04])
    }
  }, [neighbours, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  // ---- zoom to the selected catchment's real geometry
  useEffect(() => {
    if (!selectedCatchment) return
    const f = Object.values(geo).flatMap(fc => fc.features).find(x => String(x.properties?.catchment_id) === selectedCatchment)
    if (!f) return
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
    const walk = (c: unknown): void => {
      if (Array.isArray(c) && typeof c[0] === 'number') { const [x, y] = c as number[]; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y) }
      else if (Array.isArray(c)) c.forEach(walk)
    }
    walk((f.geometry as GeoJSON.Polygon).coordinates)
    zoomTo([x0, y0, x1, y1])
  }, [selectedCatchment]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded || !zoomBox) return
    const [x0, y0, x1, y1] = zoomBox.bbox
    const w = map.getContainer().clientWidth
    const right = panelCollapsed ? 40 : Math.min(400, w * 0.35)
    map.fitBounds([[x0, y0], [x1, y1]], { padding: { top: 60, bottom: 60, left: Math.min(sidePad, w * 0.25), right }, maxZoom: 13, duration: 1100 })
  }, [zoomBox, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current
    if (map && loaded && focus) map.flyTo({ center: [focus.lon, focus.lat], zoom: focus.zoom, duration: 1100 })
  }, [focus, loaded])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !el.current) return
    const ro = new ResizeObserver(() => map.resize())
    ro.observe(el.current)
    return () => ro.disconnect()
  }, [loaded])

  // ---- interactions: hover, click-to-investigate, area tools
  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    const canvas = map.getCanvas()
    let hovered: string | number | null = null
    const setDraft = (fc: GeoJSON.FeatureCollection) => (map.getSource('draft') as GeoJSONSource).setData(fc)
    const sevLabel = (s?: string) => (s && s !== 'none' ? SEV[s as keyof typeof SEV]?.label : '')

    const onAnomClick = (e: maplibregl.MapLayerMouseEvent) => { if (mapTool === 'none') { const id = e.features?.[0]?.properties?.catchment_id; if (id) setSelectedCatchment(String(id)) } }
    const onAnomMove = (e: maplibregl.MapLayerMouseEvent) => {
      if (mapTool !== 'none') return
      canvas.style.cursor = 'pointer'
      const p = e.features?.[0]?.properties as Record<string, string | number>
      setHover({ x: e.point.x, y: e.point.y, text: `${p.catchment_id} · ${sevLabel(String(p.severity))} · score ${Number(p.score).toFixed(3)}` })
    }
    const onLeave = () => { canvas.style.cursor = mapTool === 'none' ? '' : 'crosshair'; setHover(null) }
    const onPickMove = (e: maplibregl.MapLayerMouseEvent) => {
      const f = e.features?.[0]
      if (!f) return
      if (hovered !== null) map.setFeatureState({ source: 'catchments', id: hovered }, { hover: false })
      hovered = f.id ?? null
      if (hovered !== null) map.setFeatureState({ source: 'catchments', id: hovered }, { hover: true })
      setHover({ x: e.point.x, y: e.point.y, text: `Catchment ${f.properties?.catchment_id} · ${Math.round(Number(f.properties?.area_km2))} km² · ${Math.round(Number(f.properties?.elev_mean))} m — click to select` })
    }
    const onPickClick = async (e: maplibregl.MapLayerMouseEvent) => {
      const f = e.features?.[0]
      if (!f) return
      setMapTool('none'); setHover(null)
      await selectAreaFromGeometry(f.geometry as GeoJSON.Geometry, `Catchment ${f.properties?.catchment_id}`, 'catchment')
    }
    const closeRing = (pts: [number, number][]): GeoJSON.Polygon => ({ type: 'Polygon', coordinates: [[...pts, pts[0]]] })
    const onDown = (e: maplibregl.MapMouseEvent) => {
      if (mapTool !== 'rect') return
      e.preventDefault(); map.dragPan.disable(); draft.current.start = e.lngLat
    }
    const onMove = (e: maplibregl.MapMouseEvent) => {
      if (mapTool === 'rect' && draft.current.start) {
        const s = draft.current.start, t = e.lngLat
        setDraft({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: closeRing([[s.lng, s.lat], [t.lng, s.lat], [t.lng, t.lat], [s.lng, t.lat]]) }] })
      } else if (mapTool === 'poly' && draft.current.pts.length) {
        const pts = [...draft.current.pts, [e.lngLat.lng, e.lngLat.lat] as [number, number]]
        setDraft({ type: 'FeatureCollection', features: [
          { type: 'Feature', properties: {}, geometry: pts.length > 2 ? closeRing(pts) : { type: 'LineString', coordinates: pts } },
          ...draft.current.pts.map(p => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'Point' as const, coordinates: p } }))] })
      }
    }
    const finish = async (g: GeoJSON.Polygon, kind: string) => {
      draft.current = { pts: [] }; setDraft(EMPTY); setMapTool('none'); map.dragPan.enable()
      await selectAreaFromGeometry(g, null, kind)
    }
    const onUp = async (e: maplibregl.MapMouseEvent) => {
      if (mapTool !== 'rect' || !draft.current.start) return
      const s = draft.current.start, t = e.lngLat
      draft.current.start = undefined
      map.dragPan.enable()
      if (Math.abs(s.lng - t.lng) < 0.005 || Math.abs(s.lat - t.lat) < 0.005) { setDraft(EMPTY); return }
      await finish(closeRing([[s.lng, s.lat], [t.lng, s.lat], [t.lng, t.lat], [s.lng, t.lat]]), 'rectangle')
    }
    const onClick = (e: maplibregl.MapMouseEvent) => { if (mapTool === 'poly') draft.current.pts.push([e.lngLat.lng, e.lngLat.lat]) }
    const onDbl = async (e: maplibregl.MapMouseEvent) => {
      if (mapTool !== 'poly') return
      e.preventDefault()
      const pts = draft.current.pts.slice(0, -1) // the dblclick's second click was also recorded
      if (pts.length >= 3) await finish(closeRing(pts), 'polygon')
    }
    const onKey = (ev: KeyboardEvent) => { if (ev.key === 'Escape') { draft.current = { pts: [] }; setDraft(EMPTY); setMapTool('none'); map.dragPan.enable() } }

    const picking = mapTool === 'pick'
    map.setLayoutProperty('pick-line', 'visibility', picking ? 'visible' : 'none')
    map.setLayoutProperty('pick-hit', 'visibility', picking ? 'visible' : 'none')
    canvas.style.cursor = mapTool === 'none' ? '' : 'crosshair'
    if (mapTool === 'poly' || mapTool === 'rect') map.doubleClickZoom.disable(); else map.doubleClickZoom.enable()

    map.on('click', 'anom-fill', onAnomClick); map.on('mousemove', 'anom-fill', onAnomMove); map.on('mouseleave', 'anom-fill', onLeave)
    map.on('click', 'marks', onAnomClick)
    map.on('mousemove', 'pick-hit', onPickMove); map.on('click', 'pick-hit', onPickClick); map.on('mouseleave', 'pick-hit', onLeave)
    map.on('mousedown', onDown); map.on('mousemove', onMove); map.on('mouseup', onUp); map.on('click', onClick); map.on('dblclick', onDbl)
    window.addEventListener('keydown', onKey)
    return () => {
      map.off('click', 'anom-fill', onAnomClick); map.off('mousemove', 'anom-fill', onAnomMove); map.off('mouseleave', 'anom-fill', onLeave)
      map.off('click', 'marks', onAnomClick)
      map.off('mousemove', 'pick-hit', onPickMove); map.off('click', 'pick-hit', onPickClick); map.off('mouseleave', 'pick-hit', onLeave)
      map.off('mousedown', onDown); map.off('mousemove', onMove); map.off('mouseup', onUp); map.off('click', onClick); map.off('dblclick', onDbl)
      window.removeEventListener('keydown', onKey)
      if (hovered !== null) map.setFeatureState({ source: 'catchments', id: hovered }, { hover: false })
    }
  }, [loaded, mapTool, setMapTool, selectAreaFromGeometry, setSelectedCatchment])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    const fn = (e: maplibregl.MapLayerMouseEvent) => {
      const p = e.features?.[0]?.properties as Record<string, string> | undefined
      if (p) setHover({ x: e.point.x, y: e.point.y, text: p.kind === 'ifi'
        ? `${p.label}: ${p.count} IFI record(s)${Number(p.flash) ? `, ${p.flash} flash/cloudburst` : ''} · located to district (±${p.uncertainty_km} km)`
        : `${p.label} ${p.date} · ${p.cause} · flood-extent centroid (±${p.uncertainty_km} km)` })
    }
    const leave = () => setHover(null)
    map.on('mousemove', 'flood-sym', fn); map.on('mouseleave', 'flood-sym', leave)
    return () => { map.off('mousemove', 'flood-sym', fn); map.off('mouseleave', 'flood-sym', leave) }
  }, [loaded])

  // ---- thematic rasters: terrain, rainfall/soil, built-up — each its own slot, independently switchable
  const useRaster = (slot: string, layer: string | null, opacity: number, before: string, extra: Record<string, string> = {}) => {
    useEffect(() => {
      const map = mapRef.current
      if (!map || !loaded) return
      const drop = () => { if (map.getLayer(slot)) map.removeLayer(slot); if (map.getSource(slot)) map.removeSource(slot) }
      drop()
      if (!layer) return
      const region = aoi?.region ?? regionId
      const q = new URLSearchParams({ period: hasRun ? result.period.id : periodId, ...extra })
      if (aoi) q.set('aoi_id', aoi.aoi_id)
      let cancelled = false
      api.layerMeta(region, layer, q.toString()).then(meta => {
        if (cancelled || !mapRef.current) return
        drop()
        map.addSource(slot, { type: 'image', url: api.layerImageUrl(region, layer, q.toString()), coordinates: meta.coordinates as [[number, number], [number, number], [number, number], [number, number]] })
        // fixed stacking regardless of load order: terrain < rainfall < built-up < anomalies
        const anchor = slot === 'ov-terrain' && map.getLayer('ov-rain') ? 'ov-rain' : before
        map.addLayer({ id: slot, type: 'raster', source: slot, paint: { 'raster-opacity': opacity, 'raster-resampling': 'nearest', 'raster-fade-duration': 0 } }, anchor)
      }).catch(() => undefined)
      return () => { cancelled = true }
    }, [layer, aoi?.aoi_id, regionId, result?.run_id, loaded, JSON.stringify(extra)]) // eslint-disable-line react-hooks/exhaustive-deps
    useEffect(() => {
      const map = mapRef.current
      if (map && loaded && map.getLayer(slot)) map.setPaintProperty(slot, 'raster-opacity', opacity)
    }, [opacity, loaded]) // eslint-disable-line react-hooks/exhaustive-deps
  }
  useRaster('ov-terrain', terrainLayer, terrainOpacity, 'c-fill')
  useRaster('ov-rain', rainLayer, rainOpacity, 'c-fill', rainLayer === 'rain_deviation' && overlayYear ? { year: String(overlayYear) } : {})
  useRaster('ov-builtup', showBuiltup && aoi ? 'builtup' : null, builtupOpacity, 'anom-fill', hasRun ? { run_id: result.run_id } : {})

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    map.setLayoutProperty('rivers', 'visibility', showRivers ? 'visible' : 'none')
    map.setFilter('rivers', majorRiversOnly ? ['>=', ['get', 'ORD_STRA'], 4] : null)
    if (showRivers) api.rivers(aoi?.region ?? regionId, aoi?.aoi_id).then(gj => (map.getSource('rivers') as GeoJSONSource).setData(gj)).catch(() => undefined)
  }, [showRivers, majorRiversOnly, aoi?.aoi_id, regionId, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  // ---- actual DFO mapped extents (historical, regional)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    map.setLayoutProperty('dfo-line', 'visibility', showFloods && showFloodExtents ? 'visible' : 'none')
    if (showFloods && showFloodExtents) api.floodExtents(aoi?.region ?? regionId, aoi?.aoi_id).then(gj => (map.getSource('dfo') as GeoJSONSource).setData(gj)).catch(() => undefined)
  }, [showFloods, showFloodExtents, aoi?.aoi_id, regionId, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    const vis = showFloods ? 'visible' : 'none'
    map.setLayoutProperty('flood-sym', 'visibility', vis)
    map.setLayoutProperty('flood-unc', 'visibility', vis)
    if (showFloods) api.eventLocations(aoi?.region ?? regionId, 2001, 2023, false, aoi?.aoi_id).then(gj => (map.getSource('floods') as GeoJSONSource).setData(gj)).catch(() => undefined)
  }, [showFloods, aoi?.aoi_id, regionId, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const map = mapRef.current
    if (!map || !loaded) return
    ;(map.getSource('events') as GeoJSONSource).setData(eventPoints ?? EMPTY)
    map.setLayoutProperty('ev-circle', 'visibility', showEvents && eventPoints && page === 'validate' ? 'visible' : 'none')
  }, [loaded, eventPoints, showEvents, page])

  return (
    <div className="absolute inset-0" data-testid="map" data-loaded={loaded ? '1' : '0'}>
      <div ref={el} style={{ position: 'absolute', inset: 0 }} />
      {hover && (
        <div className="pointer-events-none absolute z-10 max-w-[380px] rounded bg-black/80 px-2 py-1 font-mono text-[11px] text-white shadow"
          style={{ left: hover.x + 12, top: hover.y + 12 }}>{hover.text}</div>
      )}
      {mapTool !== 'none' && (
        <div className="absolute left-1/2 top-3 z-20 -translate-x-1/2 rounded-full bg-black/80 px-3 py-1.5 text-[11.5px] text-white ring-1 ring-white/20" data-testid="tool-hint">
          {mapTool === 'pick' ? 'Click a catchment to select it' : mapTool === 'rect' ? 'Drag to draw a rectangle' : 'Click to add points · double-click to finish'} · Esc to cancel
        </div>
      )}
    </div>
  )
}
