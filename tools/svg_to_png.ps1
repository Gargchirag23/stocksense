# Converts the diagrams in docs/diagrams/*.svg to PNG (for the Word report) using Microsoft Edge.
# Run from the stocksense folder:  powershell -ExecutionPolicy Bypass -File tools\svg_to_png.ps1
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$dir = Resolve-Path "docs\diagrams"
Get-ChildItem "$dir\*.svg" | ForEach-Object {
    $head = Get-Content $_.FullName -TotalCount 1
    $w = [regex]::Match($head, "width='(\d+)'").Groups[1].Value
    $h = [regex]::Match($head, "height='(\d+)'").Groups[1].Value
    $png = [IO.Path]::ChangeExtension($_.FullName, ".png")
    $url = "file:///" + ($_.FullName -replace '\\', '/')
    # 2x scale so the PNG stays sharp when printed
    & $edge --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 `
        "--window-size=$w,$h" "--screenshot=$png" $url 2>$null | Out-Null
    Write-Output "$($_.Name) -> $([IO.Path]::GetFileName($png)) ($w x $h)"
}
