// Typed client for the HillScope FastAPI backend.

export type Region = {
  id: string; name: string; country: string; bbox: [number, number, number, number]
  center: [number, number]; prepared: boolean; periods_ready: string[]; periods_cached?: string[]; min_mean_elev_m: number
}
export type Period = { id: string; label: string; start: number; end: number }
export type FeatureSet = { id: string; label: string; description: string }
export type Algorithm = { id: string; name: string; family: string; purpose: string }

export type Metrics = {
  n_clusters: number; noise_fraction: number; n_noise: number; cluster_sizes: number[]
  min_cluster_fraction: number; silhouette: number | null; davies_bouldin: number | null
  calinski_harabasz: number | null; separation_ratio: number | null; stability: number | null
  selection_score: number; bic?: number; aic?: number; inertia?: number
}
export type Candidate = { algorithm: string; name: string; params: Record<string, unknown>; metrics: Metrics; extra: Record<string, unknown> }
export type FeatureMeta = { key: string; label: string; group: string; unit: string; nature: string; description: string }
export type Distinguishing = { feature: string; label: string; z: number; direction: string; cluster_median: number; region_median: number; unit: string; nature: string }
export type Profile = {
  cluster: number; name: string; traits: string[]; n_catchments: number; share: number; summary: string
  distinguishing: Distinguishing[]; stats: Record<string, { median: number | null; p25: number | null; p75: number | null; mean: number | null }>
  z_profile: Record<string, number>
}
export type Assignment = { catchment_id: string; cluster: number; baseline_band: number; probability: number | null; pca: number[]; district: string }
export type GroupAssoc = {
  group: number; name: string; n_catchments: number; n_events: number; catchments_with_events: number
  association_rate: number; events_per_catchment: number; events_per_catchment_year: number; lift: number | null; districts_spanned: number | null
}
export type Association = { groups: GroupAssoc[]; kruskal_H: number | null; kruskal_p: number | null; epsilon_squared: number | null; rate_ratio_max_min: number | null; overall_events_per_catchment_year: number }
export type ValidationBlock = {
  n_events: number; n_events_matched: number; catchments_with_events: number; spatial_coverage: number
  clusters: Association; baseline: Association; baseline_same_k: Association; counts: number[]
}
export type StageInfo = { label: string; status: string; messages: { t: string; m: string }[]; started: string | null; finished: string | null }

export type RunResult = {
  run_id: string; created_at: string; region: Region; period: Period; feature_set: FeatureSet
  algorithm: string; algorithm_name: string; requested_algorithm: string; recommended_algorithm: string
  selected: Candidate; comparison: Candidate[]; sweep: { params: Record<string, unknown>; metrics: Metrics }[]
  selection_rule: string
  preprocessing: Record<string, unknown> & { features_used: string[]; dropped_redundant: { feature: string; redundant_with: string; rho: number }[]; log_transformed: string[] }
  features: FeatureMeta[]; assignments: Assignment[]; profiles: Profile[]
  baseline: { bands: { band: number; name: string; min_m: number; max_m: number; n_catchments: number }[]; metrics: Metrics; same_k_metrics: Metrics }
  pca: { explained_variance: number[]; loadings: number[][]; note: string }
  dendrogram: { icoord: number[][]; dcoord: number[][]; leaves: string[]; max_height: number } | null
  validation: { windows: Record<string, { years: [number, number]; all: ValidationBlock; flash: ValidationBlock }>; notes: string[] }
  datasets: Record<string, unknown>; issues: { dataset: string; message: string }[]
  filters: Record<string, number>; dataset_version: string; duration_s: number; stage_log?: Record<string, StageInfo>
  anomaly?: AnomalyResult
  aoi?: AoiResult
}
export type Contributor = {
  feature: string; label: string; unit: string; nature: string; group: string; value: number | null; imputed: boolean
  peer_median: number; peer_p10: number; peer_p90: number; region_median: number; deviation: number
  regional_deviation: number; level: 'high' | 'low' | 'normal'; if_contribution: number | null
}
export type Severity = 'normal' | 'unusual' | 'high' | 'extreme' | 'insufficient'
export type AnomalyRecord = {
  catchment_id: string; lon: number; lat: number; status: 'normal' | 'unusual' | 'insufficient_evidence'; severity: Severity
  primary_score: number; primary_percentile: number; scores: Record<string, number>; percentiles: Record<string, number>
  flags: Record<'isolation_forest' | 'lof' | 'peer', boolean>; n_methods_flagging: number
  peer_basis: string; peer_count: number; peer_cluster: number | null; peer_relative: string
  imputed_fraction: number; explanation_basis: string; contributors: Contributor[]
}
export type AnomalyValidation = {
  n_flagged: number; n_normal: number; events_per_catchment_year_flagged: number | null; events_per_catchment_year_normal: number | null
  association_rate_flagged: number | null; association_rate_normal: number | null; rate_ratio: number | null
  mann_whitney_p: number | null; rank_biserial: number | null; mean_within_band_rate_ratio: number | null
  elevation_stratified: { band: number; n_flagged: number; n_normal: number; rate_flagged: number | null; rate_normal: number | null }[]
}
export type AnomalyResult = {
  primary: string; primary_name: string; peer_basis: string; peer_basis_description: string
  algorithms: { id: string; name: string; role: string; purpose: string }[]
  params: Record<string, unknown>; rules: Record<string, string>; thresholds?: Record<string, number>
  counts: Record<Severity, number>; n_flagged: Record<string, number>
  agreement: Record<string, { jaccard_flags: number | null; spearman_scores: number }>
  histogram: { counts: number[]; edges: number[]; threshold: number }
  top_contributing_features: { feature: string; label: string; count: number }[]
  by_cluster: Record<string, { n: number; unusual: number; peer_unusual: number }>
  records: AnomalyRecord[]; note: string
  validation?: Record<string, { years: [number, number]; all: AnomalyValidation; flash: AnomalyValidation }>
}
export type Investigation = {
  run_id: string; catchment_id: string; region: string; period: Period; feature_set: FeatureSet; coordinates: [number, number]
  basics: Record<string, number | null>; district: string | null; anomaly: AnomalyRecord; primary_name: string
  rules: Record<string, string>; thresholds?: Record<string, number>
  behaviour_group: { cluster: number; name: string | null; summary: string | null; algorithm: string }
  peer_count: number
  comparison: (FeatureMeta & { value: number | null; peer: Record<'p10' | 'p25' | 'median' | 'p75' | 'p90', number> | null
    region: Record<'p10' | 'median' | 'p90', number>; percentile_in_peers: number | null })[]
  events: { event_id: string; source: string; start_date: string; cause: string; flash_type: boolean; districts: string }[]
  evidence_note: string; note: string; dataset_version: string; created_at: string
  geometry: { centroid: [number, number]; representative_point: [number, number]; bbox: [number, number, number, number]; area_km2: number; note: string }
}

export type LayerInfo = { id: string; label: string; group: string; unit: string; dataset: string; nature: string; resolution: string; per_year: boolean; needs_run: boolean }
export type LayerMeta = LayerInfo & {
  classes?: { label: string; color: string; share?: number }[]; stats?: Record<string, number | string>; clipped_to?: string
  coordinates: [number, number][]; vmin: number | null; vmax: number | null; stops: string[] | null; source_pixels: number[]
  scope: string; year?: number; years?: number[]; legend?: { label: string; color: string }[]; note?: string
}
export type NativeSettlements = { coordinates: [number, number][]; builtup_pixels: number; builtup_km2_approx: number; builtup_share: number; dataset: string; note: string }
export type NeighbourItem = {
  catchment_id: string; cluster: number | null; cluster_name: string | null; severity: Severity | null; status: string | null
  score: number | null; lon: number; lat: number; values: Record<string, number | null>
  distance_km?: number; adjacent?: boolean; also_behavioural_peer?: boolean; feature_distance?: number; also_geographic_neighbour?: boolean
}
export type Neighbours = { run_id: string; catchment_id: string; selected: NeighbourItem; geographic: NeighbourItem[]; behavioural: NeighbourItem[]; note: string }

export type Aoi = {
  aoi_id: string; name: string; kind: string; region: string; region_name: string; area_km2: number; coverage_fraction: number
  catchment_ids: string[]; n_catchments: number; bbox: [number, number, number, number]; geometry: GeoJSON.Geometry; rule: string
}
export type AoiResult = Aoi & { n_analysed: number; counts: Record<Severity, number>; anomalous_ids: string[]; note: string }
export type LocationItem = { id: string; name: string; region: string; region_name: string; area_km2?: number; n_catchments?: number
  bbox?: [number, number, number, number]; population?: number; lon?: number; lat?: number }
export type Locations = { districts: LocationItem[]; basins: LocationItem[]; towns: LocationItem[]; sources: Record<string, string> }

export type Job = {
  id: string; kind: string; status: 'queued' | 'running' | 'done' | 'failed'; stage: string | null; message: string | null
  stages: Record<string, StageInfo>; result_id: string | null; error: string | null
}
export type Experiment = {
  run_id: string; region: string; period: string; feature_set: string; algorithm: string; algorithm_name: string
  params: Record<string, unknown>; n_clusters: number; n_catchments: number; silhouette: number | null
  dataset_version: string; created_at: string; duration_s: number
  anomaly?: { primary: string; peer_basis: string; counts: Record<Severity, number> } | null
  requested_algorithm?: string | null
}
export type DatasetStatus = {
  id: string; name: string; provider: string; url: string; license: string; nature: string; role: string
  status: string; issue: string | null; files: number; bytes: number; versions: string[]; last_retrieved: string | null
}
export type CatchmentDetail = {
  catchment_id: string; features: (FeatureMeta & { value: number; percentile: number })[]
  centroid: [number, number]
  assignment?: Assignment & { profile_name: string | null; profile_summary: string | null }
  recorded_events_concurrent?: number | null
}

export type RunBody = { region: string; period: string; feature_set: string; algorithm: string; anomaly_algorithm?: string; peer_basis?: string; aoi_id?: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch { /* not json */ }
    throw new ApiError(r.status, msg)
  }
  return r.json() as Promise<T>
}

const liveApi = {
  regions: () => req<{ regions: Region[]; periods: Period[]; feature_sets: FeatureSet[] }>('/api/regions'),
  algorithms: () => req<{ algorithms: Algorithm[] }>('/api/clustering/algorithms'),
  catchments: (region: string) => req<GeoJSON.FeatureCollection & { bbox: number[] }>(`/api/catchments?region=${region}`),
  catchment: (id: string, region: string, period: string, runId?: string) =>
    req<CatchmentDetail>(`/api/catchments/${id}?region=${region}&period=${period}${runId ? `&run_id=${runId}` : ''}`),
  events: (region: string) => req<{ footprints: GeoJSON.FeatureCollection; points: GeoJSON.FeatureCollection }>(`/api/events?region=${region}`),
  districtEvents: (region: string, start: number, end: number, flash: boolean) =>
    req<GeoJSON.FeatureCollection>(`/api/events/districts?region=${region}&start=${start}&end=${end}&flash_only=${flash}`),
  datasets: (region?: string) => req<{ datasets: DatasetStatus[] }>(`/api/datasets/status${region ? `?region=${region}` : ''}`),
  acquire: (region: string, period: string) => req<{ job_id: string }>('/api/data/acquire', { method: 'POST', body: JSON.stringify({ region, period }) }),
  run: (body: RunBody) => req<{ job_id: string }>('/api/clustering/run', { method: 'POST', body: JSON.stringify(body) }),
  health: () => req<{ status: string }>('/api/health'),
  locations: () => req<Locations>('/api/locations'),
  locationGeometry: (id: string) => req<{ id: string; name: string; kind: string; bbox: [number, number, number, number]; geometry: GeoJSON.Geometry }>(`/api/locations/${encodeURIComponent(id)}/geometry`),
  createAoi: (geometry: GeoJSON.Geometry, name: string | null, kind: string) => req<Aoi>('/api/aoi', { method: 'POST', body: JSON.stringify({ geometry, name, kind }) }),
  layers: () => req<{ layers: LayerInfo[] }>('/api/layers'),
  layerMeta: (region: string, layer: string, q: string) => req<LayerMeta>(`/api/layers/${region}/${layer}/meta?${q}`),
  layerImageUrl: (region: string, layer: string, q: string) => `/api/layers/${region}/${layer}/image?${q}`,
  rivers: (region: string, aoiId?: string) => req<GeoJSON.FeatureCollection>(`/api/layers/${region}/vector/rivers${aoiId ? `?aoi_id=${aoiId}` : ''}`),
  nativeSettlements: (runId: string, cid: string) => req<NativeSettlements>(`/api/layers/catchment/${runId}/${cid}/settlements/meta`),
  nativeSettlementsUrl: (runId: string, cid: string) => `/api/layers/catchment/${runId}/${cid}/settlements/image`,
  eventLocations: (region: string, start: number, end: number, flash: boolean, aoiId?: string) =>
    req<GeoJSON.FeatureCollection & { note: string }>(`/api/events/locations?region=${region}&start=${start}&end=${end}&flash_only=${flash}${aoiId ? `&aoi_id=${aoiId}` : ''}`),
  neighbours: (runId: string, cid: string) => req<Neighbours>(`/api/anomalies/${runId}/catchments/${cid}/neighbours`),
  floodExtents: (region: string, aoiId?: string) => req<GeoJSON.FeatureCollection>(`/api/events/extents?region=${region}${aoiId ? `&aoi_id=${aoiId}` : ''}`),
  assessmentReport: (runId: string, aoiId: string | undefined, layers: Record<string, unknown>) =>
    req<{ report_id: string; url: string; pages: number }>('/api/reports/assessment', { method: 'POST', body: JSON.stringify({ run_id: runId, aoi_id: aoiId, layers }) }),
  investigation: (runId: string, cid: string) => req<Investigation>(`/api/anomalies/${runId}/catchments/${cid}`),
  catchmentReport: (runId: string, cid: string) => req<{ report_id: string; url: string; pages: number }>('/api/reports/catchment', { method: 'POST', body: JSON.stringify({ run_id: runId, catchment_id: cid }) }),
  job: (id: string) => req<Job>(`/api/jobs/${id}`),
  result: (runId: string) => req<RunResult>(`/api/clustering/results/${runId}`),
  experiments: (region?: string) => req<{ total: number; items: Experiment[] }>(`/api/experiments?page_size=50${region ? `&region=${region}` : ''}`),
  generateReport: (runId: string) => req<{ report_id: string; url: string; pages: number }>('/api/reports/generate', { method: 'POST', body: JSON.stringify({ run_id: runId }) }),
  reports: (runId?: string) => req<{ items: { report_id: string; run_id: string; pages: number; url: string; created_at: string }[] }>(`/api/reports${runId ? `?run_id=${runId}` : ''}`),
}

// ---------------------------------------------------------------------------------------------
// Static snapshot mode (public hosting without the Python backend). Built with VITE_STATIC=1.
// It replays runs that were genuinely computed and exported by `python -m app.export_static`;
// it never fabricates results or progress.
// ---------------------------------------------------------------------------------------------
export const STATIC = import.meta.env.VITE_STATIC === '1'
const S = `${import.meta.env.BASE_URL}static/`
const cache = new Map<string, Promise<unknown>>()
function sget<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    cache.set(file, fetch(S + file).then(r => {
      if (!r.ok) throw new ApiError(r.status, `Not included in the online snapshot (${file})`)
      return r.json()
    }))
  }
  return cache.get(file) as Promise<T>
}
type SExp = Experiment & { requested_algorithm: string }
let lastAoi: Aoi | null = null
const offline = (what: string) => Promise.reject(new ApiError(501, `${what} needs the local backend — this public site is a read-only snapshot. See the README to run it locally.`))

const staticApi: typeof liveApi = {
  regions: () => sget('regions.json'),
  algorithms: () => sget('algorithms.json'),
  catchments: (region) => sget(`catchments_${region}.json`),
  catchment: async (id, region, period, runId) => {
    const [meta, ft] = await Promise.all([
      sget<{ features: FeatureMeta[] }>('features_meta.json'),
      sget<{ keys: string[]; values: Record<string, (number | null)[]>; centroids: Record<string, [number, number]> }>(`features_${region}_${period}.json`),
    ])
    const row = ft.values[id]
    if (!row) throw new ApiError(404, `catchment ${id} not found`)
    const all = Object.values(ft.values)
    const features = ft.keys.flatMap((k, i) => {
      const v = row[i]
      const m = meta.features.find(f => f.key === k)
      if (v === null || !m) return []
      const col = all.map(r => r[i]).filter((x): x is number => x !== null)
      return [{ ...m, value: v, percentile: col.filter(x => x <= v).length / col.length }]
    })
    const out: CatchmentDetail = { catchment_id: id, features, centroid: ft.centroids[id] }
    if (runId) {
      const res = await sget<RunResult>(`runs/${runId}.json`)
      const idx = res.assignments.findIndex(a => a.catchment_id === id)
      if (idx >= 0) {
        const a = res.assignments[idx]
        const prof = res.profiles.find(p => p.cluster === a.cluster)
        out.assignment = { ...a, profile_name: prof?.name ?? null, profile_summary: prof?.summary ?? null }
        out.recorded_events_concurrent = res.validation.windows.concurrent?.all.counts[idx] ?? null
      }
    }
    return out
  },
  events: () => offline('Raw event footprints'),
  districtEvents: (region, start, end, flash) => sget(`events_${region}_${start}_${end}_${flash ? 1 : 0}.json`),
  datasets: (region) => sget(`datasets_${region ?? 'uttarakhand'}.json`),
  acquire: () => offline('Data acquisition'),
  run: async (body) => {
    const ex = await sget<{ items: SExp[] }>('experiments.json')
    const hit = ex.items.find(e => e.region === body.region && e.period === body.period && e.feature_set === body.feature_set && e.requested_algorithm === body.algorithm)
    if (!hit) return offline('This combination was not precomputed; running new clustering')
    return { job_id: `snapshot:${hit.run_id}` }
  },
  job: async (id) => {
    const runId = id.replace('snapshot:', '')
    const r = await sget<RunResult>(`runs/${runId}.json`)
    // Replays the stage log recorded when this run was actually computed.
    return { id, kind: 'clustering', status: 'done', stage: 'profiles', message: 'Replayed from precomputed run',
      stages: r.stage_log ?? {}, result_id: runId, error: null }
  },
  result: (runId) => sget(`runs/${runId}.json`),
  health: async () => ({ status: 'snapshot' }),
  locations: () => sget('locations.json'),
  locationGeometry: async (id) => {
    const loc = await sget<{ id: string; name: string; kind: string; bbox: [number, number, number, number]; geometry: GeoJSON.Geometry; aoi: Aoi }>(
      `loc/${id.replace(/[:/]/g, '_')}.json`)
    lastAoi = loc.aoi
    return loc
  },
  // Areas for listed locations were precomputed by the backend; drawing a new area needs the live backend.
  createAoi: async (g, name, kind) => {
    if (lastAoi && lastAoi.name === name && kind !== 'drawn') return lastAoi
    if (kind === 'catchment' && name) {
      // A single catchment is its own area: no geometry processing needed.
      const cid = name.replace('Catchment ', '')
      const regs = await sget<{ regions: Region[] }>('regions.json')
      for (const r of regs.regions) {
        const fc = await sget<GeoJSON.FeatureCollection>(`catchments_${r.id}.json`)
        const f = fc.features.find(x => String(x.properties?.catchment_id) === cid)
        if (!f) continue
        const pts = JSON.stringify(g).match(/-?\d+\.\d+,-?\d+\.\d+/g)?.map(s => s.split(',').map(Number)) ?? []
        const xs = pts.map(p => p[0]), ys = pts.map(p => p[1])
        return { aoi_id: `catchment:${cid}`, name, kind, region: r.id, region_name: r.name, area_km2: Number(f.properties?.area_km2 ?? 0),
          coverage_fraction: 1, catchment_ids: [cid], n_catchments: 1, geometry: g,
          bbox: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], rule: 'single catchment' }
      }
    }
    return offline('Drawing a custom area')
  },
  layers: () => sget('layers.json'),
  layerMeta: (region, layer) => sget(`layers/${region}_${layer}.json`),
  layerImageUrl: (region, layer) => `${S}layers/${region}_${layer}.png`,
  rivers: (region) => sget(`rivers_${region}.json`),
  nativeSettlements: () => offline('Native-resolution settlements'),
  nativeSettlementsUrl: () => '',
  eventLocations: (region) => sget(`eventloc_${region}.json`),
  neighbours: (runId, cid) => sget(`neighbours/${runId}/${cid}.json`),
  floodExtents: (region) => sget(`extents_${region}.json`),
  assessmentReport: () => offline('Assessment report'),
  investigation: (runId, cid) => sget(`investigations/${runId}/${cid}.json`),
  catchmentReport: () => offline('Generating a new catchment report'),
  experiments: async (region) => {
    const ex = await sget<{ total: number; items: SExp[] }>('experiments.json')
    const items = region ? ex.items.filter(e => e.region === region) : ex.items
    return { total: items.length, items }
  },
  generateReport: async (runId) => {
    const rep = await sget<{ items: { run_id: string; pages: number }[] }>('reports.json')
    const r = rep.items.find(x => x.run_id === runId)
    if (!r) return offline('Generating a new PDF')
    return { report_id: runId, url: `${S}reports/${runId}.pdf`, pages: r.pages }
  },
  reports: async (runId) => {
    const rep = await sget<{ items: { report_id: string; run_id: string; pages: number; created_at: string }[] }>('reports.json')
    return { items: rep.items.filter(x => !runId || x.run_id === runId).map(x => ({ ...x, url: `${S}reports/${x.run_id}.pdf` })) }
  },
}

export const api = STATIC ? staticApi : liveApi

export async function pollJob(id: string, onUpdate: (j: Job) => void, intervalMs = 900): Promise<Job> {
  let failures = 0
  for (;;) {
    try {
      const j = await api.job(id)
      failures = 0
      onUpdate(j)
      if (j.status === 'done' || j.status === 'failed') return j
    } catch (e) {
      // Tolerate brief API outages (e.g. restart); give up after ~1 minute.
      if (e instanceof ApiError && e.status === 404) throw e
      if (++failures > 60) throw e
    }
    await new Promise(r => setTimeout(r, intervalMs))
  }
}
