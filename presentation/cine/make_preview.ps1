param([string]$Pptx, [string]$SpecPath, [string]$OutPdf, [string]$PngDir = '')
# Static preview: hides click-to-reveal panels and shapes that exit during the show, so the PDF shows each slide's
# readable resting state. The PPTX itself is not modified (closed without saving).
$ErrorActionPreference = 'Stop'
$cfg = Get-Content $SpecPath -Raw -Encoding UTF8 | ConvertFrom-Json
$hide = @{}
foreach ($t in $cfg.interactive) { if ($t.exit -and $t.trigger -eq $t.shape) { $hide["$($t.slide)|$($t.shape)"] = 1 } }
foreach ($a in $cfg.anims) { if ($a.exit -and -not $a.shape.StartsWith("drop")) { $hide["$($a.slide)|$($a.shape)"] = 1 } }
$app = New-Object -ComObject PowerPoint.Application
try {
    $p = $app.Presentations.Open($Pptx, $false, $false, $false)
    $n = 0
    foreach ($k in $hide.Keys) {
        $sl, $nm = $k.Split('|', 2)
        try { $p.Slides.Item([int]$sl).Shapes.Item($nm).Visible = 0; $n++ } catch {}
    }
    $p.SaveCopyAs($OutPdf, 32)
    if ($PngDir) {
        New-Item -ItemType Directory -Force $PngDir | Out-Null
        foreach ($s in $p.Slides) { $s.Export((Join-Path $PngDir ("slide{0:D2}.png" -f $s.SlideIndex)), 'PNG', 1600, 900) }
    }
    $p.Close()
    "hidden in preview: $n shapes"
} finally { for ($k = 0; $k -lt 8; $k++) { try { $app.Quit(); break } catch { Start-Sleep -Milliseconds 700 } } }
