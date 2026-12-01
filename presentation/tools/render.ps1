param([string]$Pptx, [string]$OutDir, [int]$Width = 1600)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $OutDir | Out-Null
Get-ChildItem $OutDir -Filter 'slide*.png' -ErrorAction SilentlyContinue | Remove-Item -Force
$app = New-Object -ComObject PowerPoint.Application
try {
    $pres = $app.Presentations.Open($Pptx, $true, $false, $false)
    $h = [int]($Width * 9 / 16)
    foreach ($s in $pres.Slides) {
        $f = Join-Path $OutDir ("slide{0:D2}.png" -f $s.SlideIndex)
        $s.Export($f, 'PNG', $Width, $h)
    }
    "rendered $($pres.Slides.Count) slides"
    $pres.Close()
} finally {
    $app.Quit()
}
