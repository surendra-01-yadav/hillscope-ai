import { useEffect, useState } from 'react'
import { useApp } from '../store'
import { Button, Icon } from './ui'

type Step = { title: string; body: string; run?: () => void | Promise<void>; ready?: () => boolean; cta?: string }

/** Guided walkthrough of the real workflow; the run step triggers the actual backend pipeline. */
export default function DemoGuide({ onClose }: { onClose: () => void }) {
  const app = useApp()
  const [i, setI] = useState(0)
  const [started, setStarted] = useState(false)
  const done = started && !app.running && !!app.result?.aoi && app.result.aoi.aoi_id === app.aoi?.aoi_id
  const top = () => (app.result?.anomaly?.records ?? []).filter(r => app.aoi?.catchment_ids.includes(r.catchment_id) && r.status === 'unusual')
    .sort((a, b) => b.primary_score - a.primary_score)[0]
  const steps: Step[] = [
    { title: 'Clean satellite view', body: 'HillScope starts with plain imagery — nothing is coloured until you choose an area.',
      run: () => { app.setPage('map'); app.setAoi(null); app.setSelectedCatchment(null) } },
    { title: 'Choose an area', body: 'Pick a river sub-basin, a district or a catchment, or draw a rectangle/polygon. Here: the Dehradun district.',
      run: () => app.selectLocation('uttarakhand:district:Dehradun') },
    { title: 'Run detection', body: 'Runs the real pipeline on all Uttarakhand hill catchments (features → groups → anomalies → validation) and reports results for your area.',
      cta: 'Run detection', run: async () => { setStarted(true); await app.runDetection() }, ready: () => done },
    { title: 'Investigate an anomaly', body: 'Only anomalous catchments inside the area are outlined. The highest-scoring one is selected: score, drivers and peer comparison.',
      run: () => { const t = top(); if (t) app.setSelectedCatchment(t.catchment_id) } },
    { title: 'Historical evidence', body: 'Recorded floods (IMD inventory, Dartmouth Flood Observatory) at their documented precision — independent of the model.',
      run: () => { app.setShowFloods(true) } },
    { title: 'Report', body: 'Generate a PDF for the catchment from the panel, or the full detection report under Reports.',
      run: () => undefined },
  ]
  const s = steps[i]
  useEffect(() => { if (!s.cta) void s.run?.() }, [i]) // eslint-disable-line react-hooks/exhaustive-deps
  const canNext = !s.ready || s.ready()
  return (
    <div className="panel absolute bottom-12 left-1/2 z-40 w-[420px] -translate-x-1/2 p-4" data-testid="demo-guide">
      <div className="flex items-center justify-between">
        <div className="label text-warn">Guided demo · {i + 1}/{steps.length}</div>
        <button onClick={onClose} aria-label="Close demo" className="text-ink-400 hover:text-white"><Icon name="close" className="h-4 w-4" /></button>
      </div>
      <div className="mt-1 text-[14px] font-semibold text-white">{s.title}</div>
      <p className="mt-1 text-[12px] leading-snug text-ink-300">{s.body}</p>
      <div className="mt-3 flex items-center gap-2">
        {i > 0 && <Button variant="ghost" onClick={() => setI(i - 1)}>Back</Button>}
        {s.cta && !started && <Button onClick={() => void s.run?.()} testId="demo-cta">{s.cta}</Button>}
        {s.cta && started && !canNext && <span className="text-[11.5px] text-ink-400">Pipeline running…</span>}
        <div className="flex-1" />
        {i < steps.length - 1 ? <Button onClick={() => setI(i + 1)} disabled={!canNext} testId="demo-next">Next</Button> : <Button onClick={onClose}>Finish</Button>}
      </div>
    </div>
  )
}
