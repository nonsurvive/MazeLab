param([string]$OutPath, [long]$Hwnd)
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinCap {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int attr, out RECT r, int cb);
  public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }
}
"@
[WinCap]::SetProcessDPIAware() | Out-Null
if ($Hwnd -eq 0) { Write-Output "NO_HWND"; exit 1 }
$h = [IntPtr]$Hwnd
[WinCap]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 300
$r = New-Object WinCap+RECT
# DWM 扩展边界 = 用户实际看到的窗口范围（不含不可见的缩放边框），失败时退回 GetWindowRect
$dwm = [WinCap]::DwmGetWindowAttribute($h, 9, [ref]$r, 16)
if ($dwm -ne 0 -or (($r.Right - $r.Left) -le 0)) { [WinCap]::GetWindowRect($h, [ref]$r) | Out-Null }
$w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
if ($w -le 0 -or $ht -le 0) { Write-Output "BAD_RECT"; exit 1 }
$bmp = New-Object System.Drawing.Bitmap($w, $ht)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
$bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("SAVED " + $OutPath + " " + $w + "x" + $ht)
