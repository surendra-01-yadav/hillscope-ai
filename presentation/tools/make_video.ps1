param([string]$Screens, [string]$Out)
$ErrorActionPreference = 'Stop'
$steps = @(
    @('01_home.png', '1  Open the map: Uttarakhand and Himachal Pradesh hill catchments'),
    @('02_locations.png', '2  Pick a location from the list (sub-basins, districts, towns)'),
    @('03_aoi_selected.png', '3  Tehri sub-basin selected: 7,367 km², 48 catchments'),
    @('04_running.png', '4  RUN DETECTION: real pipeline stages are reported live'),
    @('05_results.png', '5  Results: 8 anomalous catchments, 1 extreme'),
    @('06_investigation.png', '6  Investigate: peer deviations explain the flag')
)
$app = New-Object -ComObject PowerPoint.Application
try {
    $p = $app.Presentations.Add(0)
    $p.PageSetup.SlideWidth = 960; $p.PageSetup.SlideHeight = 540
    $i = 1
    foreach ($st in $steps) {
        $s = $p.Slides.Add($i, 12)
        $pic = $s.Shapes.AddPicture((Join-Path $Screens $st[0]), 0, -1, 0, 0, 960, 540)
        $bar = $s.Shapes.AddShape(5, 24, 474, 640, 40)
        $bar.Fill.ForeColor.RGB = 0x16100B; $bar.Fill.Transparency = 0.12; $bar.Line.Visible = 0
        $bar.TextFrame.TextRange.Text = $st[1]
        $bar.TextFrame.TextRange.Font.Name = 'Segoe UI'; $bar.TextFrame.TextRange.Font.Size = 16
        $bar.TextFrame.TextRange.Font.Color.RGB = 0xF7F3EE
        $bar.TextFrame.TextRange.ParagraphFormat.Alignment = 1
        $bar.TextFrame.MarginLeft = 14
        $s.SlideShowTransition.EntryEffect = 1793
        $s.SlideShowTransition.Duration = 0.6
        $s.SlideShowTransition.AdvanceOnTime = -1
        $s.SlideShowTransition.AdvanceTime = 3.2
        $i++
    }
    if (Test-Path $Out) { Remove-Item $Out -Force }
    $p.CreateVideo($Out, $true, 3.2, 720, 24, 85)
    $t = 0
    while ($p.CreateVideoStatus -eq 1 -or $p.CreateVideoStatus -eq 2) { Start-Sleep -Seconds 2; $t += 2; if ($t -gt 300) { throw 'video timeout' } }
    "status $($p.CreateVideoStatus) after $t s"
    $p.Close()
} finally { $app.Quit() }
Get-Item $Out | Select-Object Name, Length
