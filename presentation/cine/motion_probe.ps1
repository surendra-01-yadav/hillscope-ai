param([string]$Pptx, [string]$Work)
# Renders selected slides with PowerPoint's own video engine (which plays slide animations), then extracts frames
# 2 s apart so background motion can be measured objectively.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $Work | Out-Null
$keep = @(2, 9)
$app = New-Object -ComObject PowerPoint.Application
try {
    $p = $app.Presentations.Open($Pptx, $true, $false, $false)
    $copy = Join-Path $Work 'probe.pptx'
    $p.SaveCopyAs($copy); $p.Close()
    $q = $app.Presentations.Open($copy, $false, $false, $false)
    for ($i = $q.Slides.Count; $i -ge 1; $i--) { if ($keep -notcontains $i) { $q.Slides.Item($i).Delete() } }
    foreach ($s in $q.Slides) {
        $sq = $s.TimeLine.MainSequence
        for ($j = 1; $j -le $sq.Count; $j++) { $e = $sq.Item($j); if ($e.Timing.RepeatCount -gt 100) { $e.Timing.RepeatCount = 3 } }
        $s.SlideShowTransition.EntryEffect = 0; $s.SlideShowTransition.AdvanceOnTime = -1; $s.SlideShowTransition.AdvanceTime = 30
    }
    $mp4 = Join-Path $Work 'probe.mp4'
    if (Test-Path $mp4) { Remove-Item $mp4 -Force }
    $q.CreateVideo($mp4, $true, 30, 540, 24, 80)
    $t = 0; while ($q.CreateVideoStatus -eq 1 -or $q.CreateVideoStatus -eq 2) { Start-Sleep 2; $t += 2; if ($t -gt 1500) { throw 'timeout' } }
    "video status $($q.CreateVideoStatus) after $t s"
    $q.Close()
    $r = $app.Presentations.Add(0); $r.PageSetup.SlideWidth = 960; $r.PageSetup.SlideHeight = 540
    $sl = $r.Slides.Add(1, 12)
    $m = $sl.Shapes.AddMediaObject2($mp4, 0, -1, 0, 0, 960, 540)
    "video length s: $($m.MediaFormat.Length / 1000)"
    $k = 0
    foreach ($slideStart in 0, 30) {
        foreach ($off in 24, 26, 28) {
            $ms = ($slideStart + $off) * 1000
            $m.MediaFormat.SetDisplayPicture($ms); $sl.Export((Join-Path $Work ("f_{0}_{1}.png" -f $slideStart, $off)), 'PNG', 960, 540)
        }
    }
    $r.Close()
} finally { for ($k = 0; $k -lt 8; $k++) { try { $app.Quit(); break } catch { Start-Sleep -Milliseconds 700 } } }
