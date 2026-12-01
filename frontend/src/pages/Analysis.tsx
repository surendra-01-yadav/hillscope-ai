import { useState } from 'react'
import { Chip, Segmented, Stat, fmt } from '../components/ui'
import { ClusterCompare, Dendrogram, DistributionStrips, ModelTable, PcaScatter } from '../components/Charts'
import { AnomalyByGroup, MethodAgreement, ScoreHistogram, SeverityCounts } from '../components/AnomalyCharts'
import StageList from '../components/StageList'
import { clusterColor, useApp } from '../store'

/** Model results for the current run (configuration lives in the header ⚙). */
export default function Analysis() {
  const { result, selectedCluster, setSelectedCluster, compareCluster, setCompareCluster, setShowGroups, setPage } = useApp()
  const [tab, setTab] = useState<'anomalies' | 'groups' | 'projection' | 'models'>('anomalies')
  if (!result) {
    return (
      <section className="panel absolute left-3 top-3 z-10 w-[360px] p-4" data-testid="analysis-panel">
        <h2 className="text-[13px] font-semibold tracking-wide text-white">ANALYSIS</h2>
        <p className="mt-2 text-[12px] text-ink-400">No detection run yet. On the Map, choose a location or draw an area, then press RUN DETECTION.</p>
        <button className="mt-3 text-[12px] text-accent hover:underline" onClick={() => setPage('map')}>← Go to map</button>
      </section>
    )
  }
  const an = result.anomaly
  const sel = result.selected.metrics
  const clickCluster = (c: number) => {
    setShowGroups(true)
    if (selectedCluster === c) { setSelectedCluster(compareCluster); setCompareCluster(null); return }
    if (compareCluster === c) { setCompareCluster(null); return }
    if (selectedCluster === null) setSelectedCluster(c)
    else setCompareCluster(c)
  }
  return (
    <section className="panel scroll-thin absolute bottom-3 left-3 top-3 z-10 w-[364px] overflow-y-auto p-4" data-testid="analysis-panel">
      <h2 className="text-[13px] font-semibold tracking-wide text-white">ANALYSIS</h2>
      <p className="mt-0.5 text-[10.5px] text-ink-500">{result.region.name} · {result.period.label} · {result.feature_set.label} · run {result.run_id}{result.aoi ? ` · area: ${result.aoi.name}` : ''}</p>
      <div className="mt-3 grid grid-cols-3 gap-3" data-testid="results">
        <Stat label="Unusual" value={an ? an.counts.unusual + an.counts.high + an.counts.extreme : '–'} accent sub={`of ${result.assignments.length} in region`} />
        <Stat label="Groups" value={sel.n_clusters} sub={result.algorithm_name.replace('Hierarchical (Ward)', 'Ward')} />
        <Stat label="Silhouette" value={fmt(sel.silhouette, 2)} sub={`stability ${fmt(sel.stability, 2)}`} />
      </div>
      <div className="mt-3"><Segmented size="sm" value={tab} onChange={setTab} testId="detect-tabs" options={[
        { value: 'anomalies', label: 'Anomalies' }, { value: 'groups', label: 'Groups' }, { value: 'projection', label: 'Projection' }, { value: 'models', label: 'Models' }]} /></div>
      <div className="mt-3 space-y-4">
        {tab === 'anomalies' && (an ? <><SeverityCounts an={an} /><ScoreHistogram an={an} /><MethodAgreement an={an} /><AnomalyByGroup an={an} result={result} /></>
          : <p className="text-[11.5px] text-ink-400">This stored run predates anomaly detection.</p>)}
        {tab === 'groups' && (
          <>
            <div className="space-y-0.5" data-testid="cluster-list">
              {result.profiles.map(p => (
                <Chip key={p.cluster} color={clusterColor(p.cluster)} active={selectedCluster === p.cluster || compareCluster === p.cluster}
                  onClick={() => clickCluster(p.cluster)} testId={`cluster-${p.cluster}`}>
                  <span className="flex justify-between gap-2"><span className="truncate">{p.name}</span><span className="num text-ink-400">{p.n_catchments}</span></span>
                </Chip>
              ))}
            </div>
            <ClusterCompare result={result} a={selectedCluster} b={compareCluster} />
            <DistributionStrips result={result} focus={[selectedCluster, compareCluster]} />
          </>
        )}
        {tab === 'projection' && <PcaScatter result={result} highlight={[selectedCluster, compareCluster]} />}
        {tab === 'models' && <><ModelTable result={result} /><Dendrogram result={result} /></>}
        {result.stage_log && (
          <details className="text-[11px]"><summary className="cursor-pointer text-ink-400">Recorded pipeline log</summary>
            <div className="mt-2"><StageList job={{ id: result.run_id, kind: 'clustering', status: 'done', stage: null, message: null, stages: result.stage_log, result_id: result.run_id, error: null }} /></div>
          </details>
        )}
      </div>
    </section>
  )
}
