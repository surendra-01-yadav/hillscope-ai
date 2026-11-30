param([string]$Base, [string]$SpecPath, [string]$Video, [string]$OutPptx, [string]$OutPdf, [string]$Report)
$ErrorActionPreference = 'Stop'
$cfg = Get-Content $SpecPath -Raw -Encoding UTF8 | ConvertFrom-Json
$FX = @{ fade = 10; wipe = 22; fly = 2; zoom = 23; fadedzoom = 48; rise = 34; grow = 59; path = 149; appear = 1 }
$TRIG = @{ click = 1; with = 2; after = 3 }
$app = New-Object -ComObject PowerPoint.Application
$log = New-Object System.Collections.Generic.List[string]
try {
    $p = $app.Presentations.Open($Base, $false, $false, $false)

    # ---- embedded video (genuine screenshots walkthrough)
    if ($cfg.video) {
        $sl = $p.Slides.Item([int]$cfg.video.slide)
        $slot = $sl.Shapes.Item($cfg.video.slot)
        $m = $sl.Shapes.AddMediaObject2($Video, 0, -1, $slot.Left, $slot.Top, $slot.Width, $slot.Height)
        $m.Name = 'walkthrough_video'
        try { $m.MediaFormat.SetDisplayPicture(4500) } catch { $log.Add("poster frame not set: $($_.Exception.Message)") }
        $slot.Delete()
        $m.AnimationSettings.PlaySettings.PlayOnEntry = -1
        $m.AnimationSettings.PlaySettings.LoopUntilStopped = -1
        $m.AnimationSettings.PlaySettings.HideWhileNotPlaying = 0
        $log.Add("video embedded on slide $($cfg.video.slide)")
    }

    # ---- main-sequence animations
    $nfail = 0
    foreach ($a in $cfg.anims) {
        $sl = $p.Slides.Item([int]$a.slide)
        try {
            $sh = $sl.Shapes.Item($a.shape)
            $seq = $sl.TimeLine.MainSequence
            $lvl = if ($a.level) { [int]$a.level } else { 0 }
            $e = $seq.AddEffect($sh, $FX[$a.fx], $lvl, $TRIG[$a.trig])
            if ($a.exit) { $e.Exit = -1 }
            $e.Timing.Duration = [double]$a.dur
            if ($a.delay) { $e.Timing.TriggerDelayTime = [double]$a.delay }
            if ($a.dir -and ($a.fx -eq 'wipe' -or $a.fx -eq 'fly')) { $e.EffectParameters.Direction = [int]$a.dir }
            if ($a.fx -eq 'grow' -and $a.scale) { $e.EffectParameters.Size = [double]$a.scale }
            if ($a.reverse) { $e.Timing.AutoReverse = -1 }
            if ($a.fx -eq 'path' -and $a.path) { $e.Behaviors.Item(1).MotionEffect.Path = $a.path }
        } catch { $nfail++; $log.Add("anim fail slide $($a.slide) $($a.shape) $($a.fx): $($_.Exception.Message)") }
    }

    # ---- click-to-reveal (interactive trigger sequences)
    foreach ($t in $cfg.interactive) {
        $sl = $p.Slides.Item([int]$t.slide)
        try {
            $seq = $sl.TimeLine.InteractiveSequences.Add()
            $e = $seq.AddTriggerEffect($sl.Shapes.Item($t.shape), 10, 4, $sl.Shapes.Item($t.trigger))
            if ($t.exit) { $e.Exit = -1 }
            $e.Timing.Duration = 0.3
        } catch { $nfail++; $log.Add("trigger fail $($t.shape): $($_.Exception.Message)") }
    }

    # ---- previous / next buttons
    foreach ($ac in $cfg.actions) {
        $sl = $p.Slides.Item([int]$ac.slide)
        $sl.Shapes.Item($ac.shape).ActionSettings.Item(1).Action = [int]$ac.action
    }

    # ---- transitions
    foreach ($prop in $cfg.transitions.PSObject.Properties) {
        $sl = $p.Slides.Item([int]$prop.Name)
        $tr = $sl.SlideShowTransition
        try { $tr.EntryEffect = [int]$prop.Value.effect } catch {
            $tr.EntryEffect = 3849; $log.Add("transition $($prop.Value.effect) unsupported on slide $($prop.Name); used fade smoothly")
        }
        try { $tr.Duration = [double]$prop.Value.dur } catch {}
    }

    $p.SaveAs($OutPptx, 24)   # ppSaveAsOpenXMLPresentation
    $p.SaveAs($OutPdf, 32)    # ppSaveAsPDF
    $p.Close()

    # ---- read back from the saved file
    $q = $app.Presentations.Open($OutPptx, $true, $false, $false)
    $rows = @()
    foreach ($s in $q.Slides) {
        $nav = 0; $links = 0
        foreach ($sh in $s.Shapes) {
            $a1 = $sh.ActionSettings.Item(1)
            if ($a1.Action -eq 1 -or $a1.Action -eq 2) { $nav++ }
            if ($a1.Action -eq 7) { $links++ }
        }
        $media = @($s.Shapes | Where-Object { $_.Type -eq 16 }).Count
        $rows += [pscustomobject]@{ slide = $s.SlideIndex; main_effects = $s.TimeLine.MainSequence.Count;
            interactive_sequences = $s.TimeLine.InteractiveSequences.Count; transition = $s.SlideShowTransition.EntryEffect;
            transition_s = $s.SlideShowTransition.Duration; prev_next_buttons = $nav; hyperlinks = $links; media = $media }
    }
    $q.Close()
    $rows | ConvertTo-Json | Set-Content -Encoding UTF8 $Report
    "failures: $nfail"
    $log | Select-Object -First 30
    $rows | Format-Table -AutoSize | Out-String -Width 200
} finally { $app.Quit() }
