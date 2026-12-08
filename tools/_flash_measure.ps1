Add-Type -Namespace Win32 -Name W2 -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")]
public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, System.IntPtr lParam);
public delegate bool EnumWindowsProc(System.IntPtr hWnd, System.IntPtr lParam);
[System.Runtime.InteropServices.DllImport("user32.dll")]
public static extern bool IsWindowVisible(System.IntPtr hWnd);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
public static extern int GetWindowTextW(System.IntPtr hWnd, System.Text.StringBuilder lpString, int nMaxCount);
'@

function Count-VisibleShellWindows {
    $n = 0
    $cb = [Win32.W2+EnumWindowsProc]{
        param($h, $l)
        if ([Win32.W2]::IsWindowVisible($h)) {
            $sb = New-Object System.Text.StringBuilder 256
            [void][Win32.W2]::GetWindowTextW($h, $sb, 256)
            $t = $sb.ToString()
            if ($t -match 'PowerShell|Terminal|pwsh') { $script:n++ }
        }
        return $true
    }
    [void][Win32.W2]::EnumWindows($cb, [System.IntPtr]::Zero)
    return $n
}

$script = Join-Path (Split-Path -Parent $PSScriptRoot) "tools\watchdog.ps1"
$base = Count-VisibleShellWindows
Write-Host ("baseline visible shell windows = {0}" -f $base)

$p = Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$script`"" -PassThru
$t0 = Get-Date
$shownAt = $null
$hiddenAt = $null
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 50
    $now = ((Get-Date) - $t0).TotalMilliseconds
    $n = Count-VisibleShellWindows
    if ($n -gt $base -and -not $shownAt) { $shownAt = $now; Write-Host ("  +{0:N0}ms 出现窗口 (count={1})" -f $now, $n) }
    if ($shownAt -and -not $hiddenAt -and $n -le $base) { $hiddenAt = $now; Write-Host ("  +{0:N0}ms 窗口消失" -f $now) }
    if ($hiddenAt -and -not (Get-Process -Id $p.Id -ErrorAction SilentlyContinue)) { break }
}
if (-not $shownAt) { Write-Host "  未检测到窗口（可能已完全隐藏）" }
if ($shownAt -and -not $hiddenAt) { Write-Host "  窗口一直可见（未消失）" }
if ($shownAt -and $hiddenAt) { Write-Host ("  可见时长 = {0:N0} ms" -f ($hiddenAt - $shownAt)) }
