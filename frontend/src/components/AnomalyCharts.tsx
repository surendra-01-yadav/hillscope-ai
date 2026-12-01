import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { AnomalyResult, RunResult } from '../api'
import { SEVERITY, clusterColor } from '../store'
import { fmt } from './ui'

const tip = { contentStyle: { background: '#0d1318', border: '1px solid #243241', borderRadius: 8, fontSize: 11 }, labelStyle: { color: '#a9b5c1' } }

/** Distribution of the primary anomaly score with the fixed decision threshold. */
export function ScoreHistogram({ an }: { an: AnomalyResult }) {
  const { counts, edges, threshold } = an.histogram
  const data = counts.map((c, i) => ({ x: (edges[i] + edges[i + 1]) / 2, c, over: (edges[i] + edges[i + 1]) / 2 > threshold }))
  return (
    <div data-testid="score-histogram">
      <div className="label mb-1">{an.primary_name} score distribution</div>
      <div className="h-[110px]">
        <ResponsiveContainer>
          <BarChart data={data} margin={{ left: -26, right: 4, top: 4, bottom: 0 }} barCategoryGap={1}>
            <XAxis dataKey="x" type="number" domain={['dataMin', 'dataMax']} stroke="#5b6b7b" fontSize={9.5} tickLine={false} tickFormatter={v => fmt(v, 2)} />
            <YAxis stroke="#5b6b7b" fontSize={9.5} tickLine={false} allowDecimals={false} />
            <Tooltip {...tip} formatter={(v) => [v, 'catchments']} labelFormatter={v => `score ≈ ${fmt(Number(v), 3)}`} />
            <ReferenceLine x={threshold} stroke="#e0b13c" strokeDasharray="3 3" />
            <Bar isAnimationActive={false} dataKey="c">{data.map((d, i) => <Cell key={i} fill={d.over ? '#e0b13c' : '#3a5670'} />)}</Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-[10px] text-ink-500">Dashed line: fixed decision threshold ({fmt(threshold, 3)}). Scores measure unusualness, not flood probability.</p>
    </div>
  )
}

/** Normal vs anomalous counts by severity. */
export function SeverityCounts({ an }: { an: AnomalyResult }) {
  const total = Object.values(an.counts).reduce((a, b) => a + b, 0)
  return (
    <div className="space-y-1" data-testid="severity-counts">
      {(['extreme', 'high', 'unusual', 'normal', 'insufficient'] as const).map(k => (
        <div key={k} className="flex items-center gap-2 text-[11px]">
          <span className="w-24 text-ink-300">{SEVERITY[k].label}</span>
          <div className="h-1.5 flex-1 rounded-full bg-ink-800"><div className="h-1.5 rounded-full" style={{ width: `${(an.counts[k] / total) * 100}%`, background: SEVERITY[k].color }} /></div>
          <span className="num w-8 text-right text-ink-400">{an.counts[k]}</span>
        </div>
      ))}
    </div>
  )
}

/** How much the three detectors agree (flag overlap and score rank correlation). */
export function MethodAgreement({ an }: { an: AnomalyResult }) {
  const name: Record<string, string> = { isolation_forest: 'IF', lof: 'LOF', peer: 'Peer' }
  return (
    <div data-testid="method-agreement">
      <div className="label mb-1">Detector agreement</div>
      <table className="w-full text-[11px]">
        <thead><tr className="text-left text-ink-500"><th className="font-medium">Pair</th><th className="font-medium">Flag overlap (Jaccard)</th><th className="font-medium">Score ρ</th></tr></thead>
        <tbody className="num text-ink-200">
          {Object.entries(an.agreement).map(([k, v]) => {
            const [a, b] = k.split('~')
            return <tr key={k}><td className="py-0.5 font-sans">{name[a]} · {name[b]}</td><td>{fmt(v.jaccard_flags, 2)}</td><td>{fmt(v.spearman_scores, 2)}</td></tr>
          })}
        </tbody>
      </table>
      <div className="mt-1 text-[10.5px] text-ink-400">Flagged: {Object.entries(an.n_flagged).map(([k, v]) => `${name[k]} ${v}`).join(' · ')}</div>
    </div>
  )
}

/** Unusual catchments per behavioural group and the features most often responsible. */
export function AnomalyByGroup({ an, result }: { an: AnomalyResult; result: RunResult }) {
  return (
    <div className="space-y-3" data-testid="anomaly-by-group">
      <div>
        <div className="label mb-1">Unusual catchments by behaviour group</div>
        {result.profiles.map(p => {
          const g = an.by_cluster[String(p.cluster)]
          if (!g) return null
          return (
            <div key={p.cluster} className="flex items-center gap-2 py-0.5 text-[11px]">
              <span className="h-2 w-2 shrink-0 rounded-sm" style={{ background: clusterColor(p.cluster) }} />
              <span className="flex-1 truncate text-ink-300">{p.name}</span>
              <span className="num text-ink-400">{g.unusual}/{g.n}</span>
            </div>
          )
        })}
      </div>
      {an.top_contributing_features.length > 0 && (
        <div>
          <div className="label mb-1">Most frequent contributing features</div>
          {an.top_contributing_features.slice(0, 6).map(f => (
            <div key={f.feature} className="flex items-center gap-2 py-0.5 text-[11px]">
              <span className="flex-1 truncate text-ink-300">{f.label}</span>
              <div className="h-1.5 w-24 rounded-full bg-ink-800"><div className="h-1.5 rounded-full bg-warn/70" style={{ width: `${(f.count / an.top_contributing_features[0].count) * 100}%` }} /></div>
              <span className="num w-6 text-right text-ink-500">{f.count}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
