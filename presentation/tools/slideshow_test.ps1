param([string]$Pptx, [string]$Report)
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject PowerPoint.Application
$res = [ordered]@{ slides = @(); links = @(); errors = @() }
try {
    $p = $app.Presentations.Open($Pptx, $true, $false, $true)
    # hyperlink targets
    foreach ($s in $p.Slides) {
        foreach ($sh in $s.Shapes) {
            $a = $sh.ActionSettings.Item(1)
            if ($a.Action -eq 7) {
                $res.links += [pscustomobject]@{ slide = $s.SlideIndex; shape = $sh.Name; address = $a.Hyperlink.Address; sub = $a.Hyperlink.SubAddress }
            } elseif ($a.Action -eq 1 -or $a.Action -eq 2) {
                $res.links += [pscustomobject]@{ slide = $s.SlideIndex; shape = $sh.Name; address = ''; sub = @('', 'next', 'previous')[$a.Action] }
            }
        }
    }
    $ss = $p.SlideShowSettings
    $ss.ShowType = 1
    $win = $ss.Run()
    Start-Sleep -Seconds 2
    $v = $win.View
    $counts = @{}; $cc = @{}
    $guard = 0
    while ($v.State -ne 5 -and $guard -lt 600) {
        $idx = $null
        for ($r = 0; $r -lt 5 -and $null -eq $idx; $r++) { try { $idx = $v.Slide.SlideIndex } catch { Start-Sleep -Milliseconds 400 } }
        if ($null -eq $idx) { break }
        if (-not $counts.ContainsKey($idx)) { $counts[$idx] = 0; $cc["$idx"] = $v.GetClickCount() }
        $counts[$idx]++
        $v.Next(); Start-Sleep -Milliseconds 150; $guard++
        try { $null = $v.Slide.SlideIndex } catch { break }
    }
    foreach ($k in ($counts.Keys | Sort-Object)) { $res.slides += [pscustomobject]@{ slide = $k; click_steps = $cc["$k"]; next_presses = $counts[$k]; ok = ($counts[$k] -eq $cc["$k"] + 1) } }
    try { $v.Exit() } catch {}
    Start-Sleep -Milliseconds 800
    $res | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 $Report
    for ($k = 0; $k -lt 10; $k++) { try { $p.Close(); break } catch { Start-Sleep -Milliseconds 500 } }
} finally {
    for ($k = 0; $k -lt 10; $k++) { try { $app.Quit(); break } catch { Start-Sleep -Milliseconds 700 } }
}
"errors: $($res.errors.Count)"; $res.errors
$res.slides | Format-Table -AutoSize | Out-String -Width 160
($res.links | Group-Object sub | ForEach-Object { "$($_.Count) x $($_.Name)" }) -join ' | '
