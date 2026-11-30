param([string]$Base, [string]$SpecPath, [string]$OutPptx, [string]$OutPdf = '', [string]$Report = '', [double]$VideoSeconds = 0, [string]$VideoOut = '')
$ErrorActionPreference = 'Stop'
$cfg = Get-Content $SpecPath -Raw -Encoding UTF8 | ConvertFrom-Json
$FX = @{ fade = 10; wipe = 22; fly = 2; zoom = 23; fadedzoom = 48; rise = 34; grow = 59; path = 149; appear = 1; split = 16; float = 30; transparency = 62 }
$TRIG = @{ click = 1; with = 2; after = 3 }
$app = New-Object -ComObject PowerPoint.Application
$log = New-Object System.Collections.Generic.List[string]
$nfail = 0
function Set-Timing($e, $a) {
    if ($a.exit) { $e.Exit = -1 }
    if ($a.dur) { $e.Timing.Duration = [double]$a.dur }
    if ($a.delay) { $e.Timing.TriggerDelayTime = [double]$a.delay }
    if ($a.dir -and ($a.fx -eq 'wipe' -or $a.fx -eq 'fly')) { $e.EffectParameters.Direction = [int]$a.dir }
    if ($a.fx -eq 'grow' -and $a.scale) { $e.EffectParameters.Size = [double]$a.scale }
    if ($a.reverse) { $e.Timing.AutoReverse = -1 }
    if ($a.repeat) { $e.Timing.RepeatCount = [int]$a.repeat }
    if ($a.fx -eq 'path' -and $a.path) { $e.Behaviors.Item(1).MotionEffect.Path = $a.path }
}
try {
    $p = $app.Presentations.Open($Base, $false, $false, $false)

    foreach ($a in $cfg.anims) {
        $sl = $p.Slides.Item([int]$a.slide)
        try {
            $e = $sl.TimeLine.MainSequence.AddEffect($sl.Shapes.Item($a.shape), $FX[$a.fx], 0, $TRIG[$a.trig])
            Set-Timing $e $a
        } catch { $script:nfail++; $log.Add("anim fail s$($a.slide) $($a.shape) $($a.fx): $($_.Exception.Message)") }
    }

    Write-Host 'stage: anims done'
    # interactive: one trigger sequence per (slide, trigger, exit) group, in order of appearance
    $groups = [ordered]@{}
    foreach ($t in $cfg.interactive) {
        $key = "$($t.slide)|$($t.trigger)|$([bool]$t.exit)"
        if (-not $groups.Contains($key)) { $groups[$key] = New-Object System.Collections.ArrayList }
        [void]$groups[$key].Add($t)
    }
    foreach ($key in $groups.Keys) {
        $items = $groups[$key]
        $first = $items[0]
        $sl = $p.Slides.Item([int]$first.slide)
        try {
            $seq = $sl.TimeLine.InteractiveSequences.Add()
            $code1 = if ($first.fx) { $FX[$first.fx] } else { 10 }
            $e = $seq.AddTriggerEffect($sl.Shapes.Item($first.shape), $code1, 4, $sl.Shapes.Item($first.trigger))
            if (-not $first.dur) { $first | Add-Member -NotePropertyName dur -NotePropertyValue 0.35 -Force }
            Set-Timing $e $first
            for ($i = 1; $i -lt $items.Count; $i++) {
                $t = $items[$i]
                $code2 = if ($t.fx) { $FX[$t.fx] } else { 10 }
                $e2 = $seq.AddEffect($sl.Shapes.Item($t.shape), $code2, 0, 2)
                if (-not $t.dur) { $t | Add-Member -NotePropertyName dur -NotePropertyValue 0.35 -Force }
                Set-Timing $e2 $t
            }
        } catch { $script:nfail++; $log.Add("trigger fail $key : $($_.Exception.Message)") }
    }

    Write-Host 'stage: interactive done'
    # embedded videos (background loops and the walkthrough)
    foreach ($v in $cfg.videos) {
        $sl = $p.Slides.Item([int]$v.slide)
        $slot = $sl.Shapes.Item($v.slot)
        $m = $sl.Shapes.AddMediaObject2($v.file, 0, -1, $slot.Left, $slot.Top, $slot.Width, $slot.Height)
        $m.Name = if ($v.bg) { 'bg_video' } else { 'video' }
        $slot.Delete()
        if ($v.bg) { $m.ZOrder(1) }
        $ps = $m.AnimationSettings.PlaySettings
        $ps.PlayOnEntry = -1; $ps.LoopUntilStopped = [int]([bool]$v.loop) * -1; $ps.HideWhileNotPlaying = 0
        try { $m.MediaFormat.Muted = -1 } catch {}
        try { $m.MediaFormat.SetDisplayPicture(2000) } catch {}
        $seq = $sl.TimeLine.MainSequence
        for ($i = $seq.Count; $i -ge 1; $i--) {
            $e = $seq.Item($i)
            if ($e.Shape.Name -eq $m.Name) { $e.MoveTo(1); $e.Timing.TriggerType = 2; $e.Timing.TriggerDelayTime = 0; break }
        }
        $log.Add("video on slide $($v.slide): $([IO.Path]::GetFileName($v.file))")
    }

    Write-Host 'stage: videos done'
    foreach ($ac in $cfg.actions) {
        $sl = $p.Slides.Item([int]$ac.slide)
        $sl.Shapes.Item($ac.shape).ActionSettings.Item(1).Action = [int]$ac.action
    }
    foreach ($prop in $cfg.transitions.PSObject.Properties) {
        $tr = $p.Slides.Item([int]$prop.Name).SlideShowTransition
        if ([int]$prop.Value.effect -gt 0) { $tr.EntryEffect = [int]$prop.Value.effect; try { $tr.Duration = [double]$prop.Value.dur } catch {} }
    }

    Write-Host 'stage: actions/transitions done'
    if ($VideoSeconds -gt 0) {
        foreach ($s in $p.Slides) { $s.SlideShowTransition.AdvanceOnTime = -1; $s.SlideShowTransition.AdvanceTime = $VideoSeconds }
        if (Test-Path $VideoOut) { Remove-Item $VideoOut -Force }
        $p.CreateVideo($VideoOut, $true, $VideoSeconds, 720, 30, 88)
        $t = 0
        while ($p.CreateVideoStatus -eq 1 -or $p.CreateVideoStatus -eq 2) { Start-Sleep -Seconds 2; $t += 2; if ($t -gt 600) { throw 'video timeout' } }
        $log.Add("video status $($p.CreateVideoStatus) in $t s -> $VideoOut")
    }
    $p.SaveAs($OutPptx, 24)
    if ($OutPdf) { $p.SaveAs($OutPdf, 32) }
    $p.Close()

    if ($Report) {
        $q = $app.Presentations.Open($OutPptx, $true, $false, $false)
        $rows = @()
        foreach ($s in $q.Slides) {
            $nav = 0; $links = 0
            foreach ($sh in $s.Shapes) {
                try {
                    $a1 = $sh.ActionSettings.Item(1)
                    if ($a1.Action -eq 1 -or $a1.Action -eq 2) { $nav++ }
                    if ($a1.Action -eq 7) { $links++ }
                } catch {}
            }
            $rep = 0; $mainSeq = $s.TimeLine.MainSequence
            for ($i = 1; $i -le $mainSeq.Count; $i++) { if ($mainSeq.Item($i).Timing.RepeatCount -gt 100) { $rep++ } }
            $rows += [pscustomobject]@{ slide = $s.SlideIndex; main_effects = $mainSeq.Count; looping_bg_effects = $rep;
                interactive_sequences = $s.TimeLine.InteractiveSequences.Count; transition = $s.SlideShowTransition.EntryEffect;
                transition_s = $s.SlideShowTransition.Duration; prev_next = $nav; hyperlinks = $links;
                media = @($s.Shapes | Where-Object { $_.Type -eq 16 }).Count }
        }
        $q.Close()
        $rows | ConvertTo-Json | Set-Content -Encoding UTF8 $Report
        $rows | Format-Table -AutoSize | Out-String -Width 220
    }
    "failures: $nfail"
    $log | Select-Object -First 40
} catch { Write-Host "ERROR: $($_.Exception.Message) at $($_.InvocationInfo.ScriptLineNumber): $($_.InvocationInfo.Line.Trim())"; $log | Select-Object -First 20 } finally { for ($k = 0; $k -lt 8; $k++) { try { $app.Quit(); break } catch { Start-Sleep -Milliseconds 700 } } }
