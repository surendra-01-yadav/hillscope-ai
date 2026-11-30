// UI behaviour tests. The API is mocked with a small hand-written fixture (test input only);
// MapLibre needs WebGL, so the map is replaced by a stub that exposes its inputs as data attributes.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { AppProvider, useApp, useAoiAnomalies } from '../store'

const RECT = { type: 'Polygon', coordinates: [[[78.0, 30.2], [78.3, 30.2], [78.3, 30.4], [78.0, 30.4], [78.0, 30.2]]] }
vi.mock('../components/MapView', () => ({
  default: ({ colorMode }: { colorMode: string }) => {
    const s = useApp()
    const recs = useAoiAnomalies()
    return (
      <div data-testid="map" data-mode={colorMode} data-aoi={s.aoi?.aoi_id ?? ''} data-tool={s.mapTool} data-env={s.envLayer ?? ''} data-rain={s.rainLayer ?? ''} data-terrain={s.terrainLayer ?? ''} data-builtup={String(s.showBuiltup)}
        data-rivers={String(s.showRivers)} data-floods={String(s.showFloods)} data-zoom={s.zoomBox ? s.zoomBox.bbox.join(',') : ''}
        data-focus={s.focus ? `${s.focus.lon},${s.focus.lat}` : ''} data-basemap={s.basemap}
        data-anomalies={recs.filter(r => r.status === 'unusual').map(r => r.catchment_id).join(',')}>
        <button onClick={() => s.selectAreaFromGeometry(RECT as GeoJSON.Geometry, null, 'rectangle')}>finish-rectangle</button>
        <button onClick={() => s.setSelectedCatchment('4120001')}>click-anomaly</button>
      </div>
    )
  },
  BAND_COLORS: ['#1', '#2', '#3'],
  ELEV_STOPS: [[500, '#000'], [5500, '#fff']],
}))

const metrics = (k: number, sil: number) => ({ n_clusters: k, noise_fraction: 0, n_noise: 0, cluster_sizes: [2, 1], min_cluster_fraction: 0.3,
  silhouette: sil, davies_bouldin: 1.1, calinski_harabasz: 50, separation_ratio: 1.2, stability: 0.9, selection_score: 0.4 })
const assoc = (n: number) => ({ groups: Array.from({ length: n }, (_, g) => ({ group: g, name: `G${g}`, n_catchments: 1, n_events: g, catchments_with_events: 1,
  association_rate: 1, events_per_catchment: g, events_per_catchment_year: g / 10, lift: 1, districts_spanned: 1 })),
  kruskal_H: 3, kruskal_p: 0.01, epsilon_squared: 0.2, rate_ratio_max_min: 2, overall_events_per_catchment_year: 0.1 })
const block = { n_events: 5, n_events_matched: 5, catchments_with_events: 3, spatial_coverage: 1, clusters: assoc(2), baseline: assoc(3), baseline_same_k: assoc(2), counts: [1, 2, 0, 0] }
const contributor = (feature: string, label: string, level: string, deviation: number) => ({ feature, label, unit: 'mm', nature: 'observed', group: 'rainfall',
  value: 120, imputed: false, peer_median: 80, peer_p10: 60, peer_p90: 95, region_median: 85, deviation, regional_deviation: deviation, level, if_contribution: 0.01 })
const record = (id: string, severity: string, status: string, score: number) => ({
  catchment_id: id, lon: 78.1, lat: 30.3, status, severity, primary_score: score, primary_percentile: score, scores: { isolation_forest: score, lof: 1.1, peer: 2 },
  percentiles: { isolation_forest: score, lof: 0.5, peer: 0.6 }, flags: { isolation_forest: status === 'unusual', lof: false, peer: status === 'unusual' },
  n_methods_flagging: status === 'unusual' ? 2 : 0, peer_basis: 'cluster', peer_count: 12, peer_cluster: 0,
  peer_relative: status === 'unusual' ? 'unusual relative to peers' : 'consistent with peers', imputed_fraction: 0, explanation_basis: 'peer_deviation',
  contributors: [contributor('rx1day', 'Max 1-day rainfall', 'high', 3.4), contributor('slope_mean', 'Mean slope', 'normal', 0.4)] })
const avalid = { n_flagged: 1, n_normal: 2, events_per_catchment_year_flagged: 0.15, events_per_catchment_year_normal: 0.05, association_rate_flagged: 1,
  association_rate_normal: 0.5, rate_ratio: 3, mann_whitney_p: 0.2, rank_biserial: 0.5, mean_within_band_rate_ratio: 2.5,
  elevation_stratified: [{ band: 0, n_flagged: 1, n_normal: 0, rate_flagged: 0.15, rate_normal: null }] }
const ANOMALY = {
  primary: 'isolation_forest', primary_name: 'Isolation Forest', peer_basis: 'cluster', peer_basis_description: 'Behavioural cluster members',
  algorithms: [], params: {}, rules: { severity: 'fixed' }, thresholds: { isolation_forest: 0, lof: 1.5, peer: 3 },
  counts: { normal: 2, unusual: 0, high: 1, extreme: 1, insufficient: 0 }, n_flagged: { isolation_forest: 2, lof: 0, peer: 1 },
  agreement: { 'isolation_forest~lof': { jaccard_flags: 0, spearman_scores: 0.5 }, 'isolation_forest~peer': { jaccard_flags: 1, spearman_scores: 0.7 }, 'lof~peer': { jaccard_flags: 0, spearman_scores: 0.6 } },
  histogram: { counts: [2, 0, 2], edges: [0.4, 0.5, 0.6, 0.7], threshold: 0.6 },
  top_contributing_features: [{ feature: 'rx1day', label: 'Max 1-day rainfall', count: 1 }],
  by_cluster: { '0': { n: 2, unusual: 1, peer_unusual: 1 }, '1': { n: 2, unusual: 1, peer_unusual: 0 } },
  // 4120001 is inside the AOI; 4120009 is anomalous but OUTSIDE it and must not be shown
  records: [record('4120001', 'high', 'unusual', 0.97), record('4120002', 'normal', 'normal', 0.3), record('4120003', 'normal', 'normal', 0.2), record('4120009', 'extreme', 'unusual', 0.99)],
  note: 'Anomaly scores measure how unusual a catchment is. They are not flood probabilities.',
  validation: { concurrent: { years: [2001, 2020], all: avalid, flash: avalid } },
}
const REGION = { id: 'uttarakhand', name: 'Uttarakhand Himalaya', country: 'India', bbox: [77, 28, 81, 31], center: [79, 30], prepared: true, periods_ready: [], periods_cached: ['2001-2020'], min_mean_elev_m: 500 }
const AOI = { aoi_id: 'a1b2c3', name: 'Dehradun district', kind: 'district', region: 'uttarakhand', region_name: 'Uttarakhand Himalaya', area_km2: 3088.4,
  coverage_fraction: 1, catchment_ids: ['4120001', '4120002', '4120003'], n_catchments: 3, bbox: [77.6, 29.9, 78.3, 30.9], geometry: RECT, rule: '≥ 20 %' }
const RESULT = {
  run_id: 'run123', created_at: '2026-11-23T00:00:00Z', region: REGION,
  period: { id: '2001-2020', label: '2001 – 2020 (20 yr)', start: 2001, end: 2020 }, feature_set: { id: 'behavioural', label: 'Full behavioural', description: '' },
  algorithm: 'kmeans', algorithm_name: 'K-Means', requested_algorithm: 'kmeans', recommended_algorithm: 'kmeans',
  selected: { algorithm: 'kmeans', name: 'K-Means', params: { k: 2 }, metrics: metrics(2, 0.31), extra: {} },
  comparison: [{ algorithm: 'kmeans', name: 'K-Means', params: { k: 2 }, metrics: metrics(2, 0.31), extra: {} }],
  sweep: [{ params: { k: 2 }, metrics: metrics(2, 0.31) }], selection_rule: 'rule',
  preprocessing: { features_used: ['slope_mean'], dropped_redundant: [], log_transformed: [] },
  features: [{ key: 'slope_mean', label: 'Mean slope', group: 'terrain', unit: '°', nature: 'remotely sensed', description: '' }],
  assignments: ['4120001', '4120002', '4120003', '4120009'].map((id, i) => ({ catchment_id: id, cluster: i % 2, baseline_band: i % 3, probability: null, pca: [i, i], district: 'Dehradun' })),
  profiles: [
    { cluster: 0, name: 'Rapid-response steep terrain', traits: [], n_catchments: 2, share: 0.5, summary: 'Compared with the region: higher mean slope.', distinguishing: [], stats: {}, z_profile: { slope_mean: 1.2 } },
    { cluster: 1, name: 'Gentler, slower-response hills', traits: [], n_catchments: 2, share: 0.5, summary: 'Compared with the region: lower mean slope.', distinguishing: [], stats: {}, z_profile: { slope_mean: -1 } }],
  baseline: { bands: [0, 1, 2].map(b => ({ band: b, name: ['Lower elevation', 'Middle elevation', 'Higher elevation'][b], min_m: b * 1000, max_m: b * 1000 + 1000, n_catchments: 1 })), metrics: metrics(3, 0.09), same_k_metrics: metrics(2, 0.1) },
  pca: { explained_variance: [0.4, 0.2], loadings: [], note: 'PCA' }, dendrogram: null,
  validation: { windows: { concurrent: { years: [2001, 2020], all: block, flash: block } }, notes: ['Events not used for clustering.'] },
  datasets: {}, issues: [], filters: {}, dataset_version: 'fv-abc', duration_s: 12, anomaly: ANOMALY,
  aoi: { ...AOI, n_analysed: 3, counts: { normal: 2, unusual: 0, high: 1, extreme: 0, insufficient: 0 }, anomalous_ids: ['4120001'], note: '' },
}
const INVESTIGATION = {
  run_id: 'run123', catchment_id: '4120001', region: 'Uttarakhand Himalaya', period: RESULT.period, feature_set: RESULT.feature_set,
  coordinates: [78.1, 30.3], basics: { elev_mean: 2400, slope_mean: 31, area_km2: 140, rain_annual: 1600, rx1day: 120, era5_soil_moisture_mean: 0.4, lc_tree: 0.6, lc_bare_snow: 0.1, tc_kirpich_h: 1.2, flashiness_proxy: 90, elev_range: 2000 },
  district: 'Dehradun', anomaly: ANOMALY.records[0], primary_name: 'Isolation Forest', rules: {}, thresholds: {},
  behaviour_group: { cluster: 0, name: 'Rapid-response steep terrain', summary: '', algorithm: 'K-Means' }, peer_count: 12,
  comparison: [{ key: 'rx1day', label: 'Max 1-day rainfall', group: 'rainfall', unit: 'mm', nature: 'observed', description: '', value: 120,
    peer: { p10: 60, p25: 70, median: 80, p75: 88, p90: 95 }, region: { p10: 50, median: 85, p90: 110 }, percentile_in_peers: 1 }],
  events: [{ event_id: 'UEI-1', source: 'IFI v3 (IMD)', start_date: '2013-06-16', cause: 'cloud burst', flash_type: true, districts: 'Dehradun' }],
  evidence_note: 'District-level records.', note: 'Not flood probabilities.', dataset_version: 'fv-abc', created_at: '2026-11-23T00:00:00Z',
  geometry: { centroid: [78.11, 30.31], representative_point: [78.1, 30.3], bbox: [78.0, 30.2, 78.2, 30.4], area_km2: 140.2, note: 'Marker = representative point' },
}
const nb = (id: string, extra: Record<string, unknown>) => ({ catchment_id: id, cluster: 0, cluster_name: 'G0', severity: 'normal', status: 'normal', score: 0.4, lon: 78.2, lat: 30.3,
  values: { rain_annual: 1500, rx1day: 90, slope_mean: 25, elev_mean: 2000, era5_soil_moisture_mean: 0.35, flashiness_proxy: 40 }, ...extra })
const NEIGHBOURS = { run_id: 'run123', catchment_id: '4120001', selected: nb('4120001', { severity: 'high' }),
  geographic: [nb('4120002', { distance_km: 8.1, adjacent: true, also_behavioural_peer: false })],
  behavioural: [nb('4120003', { feature_distance: 2.1, distance_km: 40, also_geographic_neighbour: false })], note: 'Proximity does not imply similar behaviour.' }
const LOCATIONS = {
  districts: [{ id: 'uttarakhand:district:Dehradun', name: 'Dehradun', region: 'uttarakhand', region_name: 'Uttarakhand Himalaya', area_km2: 3088, bbox: [77.6, 29.9, 78.3, 30.9] }],
  basins: [{ id: 'uttarakhand:basin:4524190', name: 'Sub-basin 4524190 · Rishikesh', region: 'uttarakhand', region_name: 'Uttarakhand Himalaya', area_km2: 2500, n_catchments: 20, bbox: [78, 30, 78.6, 30.6] }],
  towns: [{ id: 'uttarakhand:town:1', name: 'Rishikesh', region: 'uttarakhand', region_name: 'Uttarakhand Himalaya', population: 66390, lon: 78.29, lat: 30.11 }],
  sources: { districts: 'geoBoundaries', basins: 'HydroBASINS L7', towns: 'GeoNames' },
}
const RAIN_META = { id: 'rain_mean', label: 'Mean annual rainfall', group: 'Rainfall', unit: 'mm/yr', dataset: 'CHIRPS', nature: 'observed', resolution: '0.05° (~5.5 km)',
  coordinates: [[77, 31], [81, 31], [81, 28], [77, 28]], vmin: 500, vmax: 1600, stops: ['#fff', '#00f'], source_pixels: [21, 33], scope: 'pixel', per_year: false, needs_run: false }

let jobPolls = 0
let runBody: Record<string, string> | null = null
let aoiBody: { kind: string; name: string | null } | null = null
let reportBody: { run_id: string; aoi_id: string; layers: Record<string, unknown> } | null = null
function mockFetch(url: string, init?: RequestInit) {
  const ok = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }))
  if (url.startsWith('/api/regions')) return ok({ regions: [REGION, { ...REGION, id: 'himachal', name: 'Himachal Pradesh' }], periods: [RESULT.period], feature_sets: [RESULT.feature_set, { id: 'rain_response', label: 'Rainfall response', description: '' }] })
  if (url.startsWith('/api/health')) return ok({ status: 'ok' })
  if (url.startsWith('/api/clustering/algorithms')) return ok({ algorithms: [{ id: 'kmeans', name: 'K-Means', family: 'centroid', purpose: 'p' }, { id: 'gmm', name: 'Gaussian Mixture', family: 'p', purpose: 'p' }] })
  if (url.startsWith('/api/locations/uttarakhand%3Adistrict%3ADehradun/geometry')) return ok({ id: 'x', name: 'Dehradun district', kind: 'district', bbox: AOI.bbox, geometry: RECT })
  if (url.startsWith('/api/locations')) return ok(LOCATIONS)
  if (url.startsWith('/api/aoi') && init?.method === 'POST') {
    aoiBody = JSON.parse(String(init.body))
    return ok(aoiBody!.kind === 'rectangle' ? { ...AOI, aoi_id: 'r9r9r9', name: 'Drawn area (590 km²)', kind: 'rectangle', area_km2: 590 } : AOI, 201)
  }
  if (url.startsWith('/api/experiments')) return ok({ total: 0, items: [] })
  if (url.startsWith('/api/datasets')) return ok({ datasets: [] })
  if (url.startsWith('/api/clustering/run') && init?.method === 'POST') { runBody = JSON.parse(String(init.body)); return ok({ job_id: 'job1' }) }
  if (url.startsWith('/api/jobs/job1')) {
    jobPolls += 1
    const done = jobPolls > 1
    return ok({ id: 'job1', kind: 'clustering', status: done ? 'done' : 'running', stage: 'anomaly', message: 'm', result_id: done ? 'run123' : null, error: null,
      stages: { anomaly: { label: 'Detecting anomalous catchments', status: done ? 'done' : 'running', messages: [{ t: '', m: 'Global Isolation Forest + LOF on 30 features' }], started: '', finished: null } } })
  }
  if (url.startsWith('/api/clustering/results/run123')) return ok(RESULT)
  if (url.startsWith('/api/anomalies/run123/catchments/4120001/neighbours')) return ok(NEIGHBOURS)
  if (url.startsWith('/api/anomalies/run123/catchments/4120001')) return ok(INVESTIGATION)
  if (url.startsWith('/api/layers/uttarakhand/rain_mean/meta')) return ok(RAIN_META)
  if (url.startsWith('/api/events/districts')) return ok({ type: 'FeatureCollection', features: [] })
  if (url.startsWith('/api/reports/assessment')) { reportBody = JSON.parse(String(init!.body)); return ok({ report_id: 'rep3', url: '/api/reports/rep3', pages: 5 }, 201) }
  if (url.startsWith('/api/reports/catchment')) return ok({ report_id: 'rep2', url: '/api/reports/rep2', pages: 1 }, 201)
  if (url.startsWith('/api/reports/generate')) return ok({ report_id: 'rep1', url: '/api/reports/rep1', pages: 6 }, 201)
  if (url.startsWith('/api/reports')) return ok({ items: [] })
  return ok({ detail: 'not mocked' }, 404)
}
const renderApp = () => render(<AppProvider><App /></AppProvider>)

beforeEach(() => {
  jobPolls = 0; runBody = null; aoiBody = null; reportBody = null
  location.hash = ''
  vi.stubGlobal('fetch', vi.fn((u: string, i?: RequestInit) => mockFetch(u, i)))
  vi.stubGlobal('open', vi.fn())
})

async function pickDistrictAndRun() {
  renderApp()
  fireEvent.click(await screen.findByTestId('locations-button'))
  fireEvent.click(await screen.findByTestId('loc-tab-districts'))
  await act(async () => { fireEvent.click(await screen.findByTestId('loc-uttarakhand:district:Dehradun')) })
  await screen.findByTestId('aoi-card')
  await waitFor(() => expect(screen.getByTestId('header-run')).not.toBeDisabled())
  await act(async () => { fireEvent.click(screen.getByTestId('header-run')) })
  await screen.findByTestId('aoi-results', {}, { timeout: 5000 })
}

describe('HillScope map workflow', () => {
  it('A: starts as a clean satellite map with nothing selected or coloured', async () => {
    renderApp()
    const map = screen.getByTestId('map')
    expect(map).toHaveAttribute('data-basemap', 'satellite')
    expect(map).toHaveAttribute('data-aoi', '')
    expect(map).toHaveAttribute('data-anomalies', '')
    expect(map).toHaveAttribute('data-env', '')
    expect(map).toHaveAttribute('data-rivers', 'false')
    expect(map).toHaveAttribute('data-floods', 'false')
    expect(screen.getByTestId('header-run')).toBeDisabled()
    expect(screen.getByTestId('legend-bar')).toHaveTextContent('Choose a location or draw an area to begin')
  })

  it('B: lists real locations; a town zooms the map without selecting an area', async () => {
    renderApp()
    fireEvent.click(screen.getByTestId('locations-button'))
    const menu = await screen.findByTestId('locations-menu')
    await waitFor(() => expect(menu).toHaveTextContent('Sub-basin 4524190 · Rishikesh'))
    fireEvent.click(within(menu).getByTestId('loc-tab-towns'))
    fireEvent.click(await within(menu).findByText('Rishikesh'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-focus', '78.29,30.11')
    expect(screen.getByTestId('map')).toHaveAttribute('data-aoi', '')
  })

  it('C/D: selecting a district or drawing a rectangle creates an area with its real boundary', async () => {
    renderApp()
    fireEvent.click(screen.getByTestId('locations-button'))
    fireEvent.click(await screen.findByTestId('loc-tab-districts'))
    await act(async () => { fireEvent.click(await screen.findByTestId('loc-uttarakhand:district:Dehradun')) })
    const card = await screen.findByTestId('aoi-card')
    expect(card).toHaveTextContent('Dehradun district')
    expect(card).toHaveTextContent('3,088.4 km²')
    expect(screen.getByTestId('map')).toHaveAttribute('data-zoom', '77.6,29.9,78.3,30.9')
    // draw a rectangle instead
    fireEvent.click(screen.getByTestId('tool-rect'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-tool', 'rect')
    await act(async () => { fireEvent.click(screen.getByText('finish-rectangle')) })
    await waitFor(() => expect(screen.getByTestId('aoi-card')).toHaveTextContent('Drawn area (590 km²)'))
    expect(aoiBody).toMatchObject({ kind: 'rectangle' })
    fireEvent.click(screen.getByTestId('aoi-clear'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-aoi', '')
  })

  it('E/F: runs detection for the area and shows only anomalies inside it', async () => {
    await pickDistrictAndRun()
    expect(runBody).toMatchObject({ region: 'uttarakhand', aoi_id: 'a1b2c3', anomaly_algorithm: 'isolation_forest', feature_set: 'behavioural' })
    expect(screen.getByTestId('map')).toHaveAttribute('data-anomalies', '4120001') // 4120009 is outside the area
    const list = screen.getByTestId('aoi-anomaly-list')
    expect(list).toHaveTextContent('4120001')
    expect(list).not.toHaveTextContent('4120009')
    expect(screen.getByTestId('aoi-results')).toHaveTextContent('Not flood probabilities')
  })

  it('G: clicking an anomaly opens the investigation with actual model results', async () => {
    await pickDistrictAndRun()
    fireEvent.click(within(screen.getByTestId('aoi-anomaly-list')).getByText('4120001'))
    const panel = await screen.findByTestId('investigation-panel')
    await waitFor(() => expect(within(panel).getByTestId('anomaly-status')).toHaveTextContent('Unusual · High anomaly'))
    expect(panel).toHaveTextContent('30.3100° N')
    expect(panel).toHaveTextContent('140.2 km²')
    expect(within(panel).getByTestId('anomaly-status')).toHaveTextContent('Isolation Forest')
    expect(within(panel).getByTestId('key-features')).toHaveTextContent('Runoff proxy')
    await act(async () => { fireEvent.click(within(panel).getByTestId('act-neighbours')) })
    await waitFor(() => expect(within(panel).getByTestId('neighbours')).toHaveTextContent('Behaviourally similar catchments'))
    fireEvent.click(within(panel).getByTestId('act-evidence'))
    expect(within(panel).getByTestId('historical-evidence')).toHaveTextContent('2013-06-16')
    expect(screen.getByTestId('map')).toHaveAttribute('data-floods', 'true')
    await act(async () => { fireEvent.click(within(panel).getByTestId('catchment-report')) })
    expect(window.open).toHaveBeenCalledWith('/api/reports/rep2', '_blank')
  })

  it('H: six thematic categories are off by default and toggle independently', async () => {
    renderApp()
    fireEvent.click(screen.getByTestId('layers-button'))
    const lp = screen.getByTestId('layer-panel')
    for (const id of ['toggle-rain', 'toggle-terrain', 'toggle-builtup', 'toggle-rivers', 'toggle-floods']) expect(within(lp).getByTestId(id)).not.toBeChecked()
    expect(within(lp).getByTestId('toggle-anomalies')).toBeDisabled()
    expect(within(lp).getByTestId('toggle-builtup')).toBeDisabled() // needs a selected area
    fireEvent.click(within(lp).getByTestId('toggle-rain'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-rain', 'rain_mean')
    await waitFor(() => expect(screen.getByTestId('legend-bar')).toHaveTextContent('Mean annual rainfall'))
    fireEvent.click(within(lp).getByTestId('toggle-terrain'))
    fireEvent.click(within(lp).getByTestId('overlay-slope_class'))
    // rainfall and terrain are separate categories: both stay on
    expect(screen.getByTestId('map')).toHaveAttribute('data-rain', 'rain_mean')
    expect(screen.getByTestId('map')).toHaveAttribute('data-terrain', 'slope_class')
    fireEvent.click(within(lp).getByTestId('toggle-rain'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-rain', '')
    expect(screen.getByTestId('map')).toHaveAttribute('data-terrain', 'slope_class')
    fireEvent.click(within(lp).getByTestId('toggle-rivers'))
    fireEvent.click(within(lp).getByTestId('toggle-floods'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-rivers', 'true')
    expect(screen.getByTestId('map')).toHaveAttribute('data-floods', 'true')
    fireEvent.click(within(lp).getByTestId('toggle-rivers'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-rivers', 'false')
    expect(screen.getByTestId('map')).toHaveAttribute('data-floods', 'true')
    fireEvent.click(within(screen.getByTestId('basemap')).getByText('hybrid'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-basemap', 'hybrid')
  })

  it('the assessment report is generated for the area with exactly the visible layers', async () => {
    await pickDistrictAndRun()
    fireEvent.click(screen.getByTestId('layers-button'))
    const lp = screen.getByTestId('layer-panel')
    fireEvent.click(within(lp).getByTestId('toggle-builtup'))
    fireEvent.click(within(lp).getByTestId('toggle-rivers'))
    fireEvent.click(within(lp).getByTestId('toggle-rain'))
    fireEvent.click(within(lp).getByTestId('overlay-rain_deviation'))
    expect(screen.getByTestId('map')).toHaveAttribute('data-builtup', 'true')
    await act(async () => { fireEvent.click(screen.getByTestId('assessment-report')) })
    await waitFor(() => expect(reportBody).not.toBeNull())
    expect(reportBody).toMatchObject({ run_id: 'run123', aoi_id: 'a1b2c3', layers: { anomalies: true, builtup: true, rivers: true, floods: false, rain: 'rain_deviation', terrain: null } })
    expect(window.open).toHaveBeenCalledWith('/api/reports/rep3', '_blank')
  })

  it('advanced settings are optional and change the run request', async () => {
    renderApp()
    fireEvent.click(screen.getByTestId('advanced-button'))
    fireEvent.change(screen.getByTestId('adv-anomaly'), { target: { value: 'lof' } })
    fireEvent.change(screen.getByTestId('adv-peers'), { target: { value: 'terrain_knn' } })
    fireEvent.click(screen.getByTestId('locations-button'))
    fireEvent.click(await screen.findByTestId('loc-tab-districts'))
    await act(async () => { fireEvent.click(await screen.findByTestId('loc-uttarakhand:district:Dehradun')) })
    await waitFor(() => expect(screen.getByTestId('header-run')).not.toBeDisabled())
    await act(async () => { fireEvent.click(screen.getByTestId('header-run')) })
    await waitFor(() => expect(runBody).toMatchObject({ anomaly_algorithm: 'lof', peer_basis: 'terrain_knn', aoi_id: 'a1b2c3' }))
  })

  it('I: analysis, validation and reports work on the run', async () => {
    await pickDistrictAndRun()
    fireEvent.click(screen.getByTestId('nav-analysis'))
    expect(await screen.findByTestId('score-histogram')).toBeInTheDocument()
    fireEvent.click(screen.getByTestId('nav-validate'))
    const panel = await screen.findByTestId('validate-panel')
    fireEvent.click(within(panel).getByText('Anomalies'))
    expect(screen.getByTestId('anomaly-validation')).toHaveTextContent('Within bands')
    fireEvent.click(within(panel).getByText('Internal quality'))
    expect(screen.getByTestId('internal-quality')).toHaveTextContent('Says nothing about floods')
    fireEvent.click(screen.getByTestId('nav-reports'))
    await act(async () => { fireEvent.click(await screen.findByTestId('generate-report')) })
    expect(within(await screen.findByTestId('report-list')).getByText('detection_report_run123.pdf')).toBeInTheDocument()
  })

  it('opens the guided demo', async () => {
    renderApp()
    fireEvent.click(screen.getByTestId('demo-toggle'))
    expect(await screen.findByTestId('demo-guide')).toHaveTextContent('1/6')
  })
})
