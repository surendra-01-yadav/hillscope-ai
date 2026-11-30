param([string]$Pptx, [string]$Report, [string]$ShotDir)
# Runs the real slideshow, measures on-screen motion (two screen captures per sampled slide, 2 s apart, before any
# click), then advances through every slide with Next, and checks every link target.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
New-Item -ItemType Directory -Force $ShotDir | Out-Null
function Grab($path) {
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}
$res = [ordered]@{ motion = @(); traversal = @(); links = @(); errors = @() }
$app = New-Object -ComObject PowerPoint.Application
try {
    $p = $app.Presentations.Open($Pptx, $true, $false, $true)
    foreach ($s in $p.Slides) {
        foreach ($sh in $s.Shapes) {
            try {
                $a = $sh.ActionSettings.Item(1)
                if ($a.Action -eq 7) { $res.links += [pscustomobject]@{ slide = $s.SlideIndex; shape = $sh.Name; address = $a.Hyperlink.Address; sub = $a.Hyperlink.SubAddress } }
                elseif ($a.Action -in 1, 2) { $res.links += [pscustomobject]@{ slide = $s.SlideIndex; shape = $sh.Name; address = ''; sub = @('', 'next', 'previous')[$a.Action] } }
            } catch {}
        }
    }
    $ss = $p.SlideShowSettings; $ss.ShowType = 1
    $win = $ss.Run(); Start-Sleep -Seconds 3
    $v = $win.View
    foreach ($idx in 1, 2, 3, 6, 9, 17, 25) {
        $v.GotoSlide($idx, -1); Start-Sleep -Seconds 4
        Grab "$ShotDir\s${idx}_a.png"; Start-Sleep -Seconds 2; Grab "$ShotDir\s${idx}_b.png"
        $res.motion += [pscustomobject]@{ slide = $idx; a = "s${idx}_a.png"; b = "s${idx}_b.png" }
    }
    $v.GotoSlide(1, -1); Start-Sleep -Seconds 2
    $counts = @{}; $guard = 0
    while ($guard -lt 900) {
        $i = $null
        for ($r = 0; $r -lt 5 -and $null -eq $i; $r++) { try { $i = $v.Slide.SlideIndex } catch { Start-Sleep -Milliseconds 300 } }
        if ($null -eq $i -or $v.State -eq 5) { break }
        if (-not $counts.ContainsKey($i)) { $counts[$i] = 0 }
        $counts[$i]++
        $v.Next(); Start-Sleep -Milliseconds 260; $guard++
    }
    foreach ($k in ($counts.Keys | Sort-Object)) { $res.traversal += [pscustomobject]@{ slide = $k; next_presses = $counts[$k] } }
    try { $v.Exit() } catch {}
    Start-Sleep -Seconds 1
    for ($k = 0; $k -lt 8; $k++) { try { $p.Close(); break } catch { Start-Sleep -Milliseconds 500 } }
} catch { $res.errors += $_.Exception.Message }
finally { for ($k = 0; $k -lt 8; $k++) { try { $app.Quit(); break } catch { Start-Sleep -Milliseconds 700 } } }
$res | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 $Report
"errors: $($res.errors.Count) $($res.errors -join '; ')"
"slides reached: $($res.traversal.Count)"
($res.links | Group-Object { if ($_.address) { 'url' } else { $_.sub } } | ForEach-Object { "$($_.Count) x $($_.Name)" }) -join ' | '
