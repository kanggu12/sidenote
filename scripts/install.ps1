# Install the Sidenote app for this user and open it. Each release carries this script with its own version written in, so the
# line below installs that release (Windows PowerShell 5.1 or PowerShell 7):
#
#   irm https://github.com/kanggu12/sidenote/releases/download/vX.Y.Z/sidenote-server-X.Y.Z-windows-installer.ps1 | iex
#
# The app's folder goes to %LOCALAPPDATA%\Programs\Sidenote, with Sidenote in this user's Start menu. Run it again to update:
# a Sidenote that runs from there is closed down first, and the new one opens. The answers, the settings and the speech
# models stay in %LOCALAPPDATA%\Sidenote.
# $env:SIDENOTE_INSTALL_ONLY = '1' installs it without opening it.
# Only .NET and core commands: a Windows PowerShell started from another shell may find PowerShell 7's modules first.
& {
  $ErrorActionPreference = 'Stop'
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12  # GitHub takes TLS 1.2 or newer
  $repo = 'kanggu12/sidenote'
  # The release this script installs, written in by scripts/installers.sh; empty in the repository, where it installs the latest.
  $release = ''
  if (-not $release) {
    $ask = [Net.WebRequest]::Create("https://github.com/$repo/releases/latest")  # the latest release's page redirects to its tag
    $ask.Method = 'HEAD'
    $answer = $ask.GetResponse()
    $release = ($answer.ResponseUri.AbsolutePath -split '/')[-1]
    $answer.Close()
  }
  if ($release -notmatch '^v[0-9]') { throw "sidenote: no release found ($release)" }
  $version = $release.Substring(1)  # the address has the v; the files' names have the version without it
  $base = "https://github.com/$repo/releases/download/$release"
  $file = "sidenote-server-$version-windows-x64.zip"
  $programs = Join-Path $env:LOCALAPPDATA 'Programs'
  $dir = Join-Path $programs 'Sidenote'
  # beside its place, on the same disk: the new app is unpacked there first, and the move into place is a rename
  $work = Join-Path $programs ".sidenote-new-$PID"
  $old = ''
  try {
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    $zip = Join-Path $work $file
    Write-Host "sidenote: downloading Sidenote $version"
    $web = New-Object Net.WebClient
    try {
      $web.DownloadFile("$base/$file", $zip)
      $sums = $web.DownloadString("$base/sidenote-$version-sha256sums.txt")
    } finally { $web.Dispose() }
    # The download has the checksum the release lists for it, or nothing is installed
    $want = ($sums -split "`n" | Where-Object { $_ -match "^([0-9a-f]{64}) +\*?$([regex]::Escape($file))\s*$" } | ForEach-Object { $Matches[1] }) | Select-Object -First 1
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($zip)
    try { $have = -join ($sha.ComputeHash($stream) | ForEach-Object { $_.ToString('x2') }) } finally { $stream.Dispose(); $sha.Dispose() }
    if (-not $want -or $want -ne $have) { throw "sidenote: the download does not have the release's checksum; nothing was changed" }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, (Join-Path $work 'app'))
    $new = Join-Path $work 'app\Sidenote'
    if (-not (Test-Path (Join-Path $new 'Sidenote.exe'))) { throw "sidenote: the download holds no app; nothing was changed" }

    # The Sidenote that runs from this folder closes down first: it holds its files, and the new one would only open its panel.
    # Asked as its icon's Quit Sidenote asks, through its server: the capture program ends, and the app with it, which closes its
    # server down and ends the Ollama it started. One that has not ended within 30 s is ended at once.
    $mine = { @(([wmisearcher]"select ProcessId, ParentProcessId, ExecutablePath from Win32_Process where Name = 'Sidenote.exe'").Get() |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$dir\", [StringComparison]::OrdinalIgnoreCase) }) }
    $running = & $mine
    if ($running.Count) {
      Write-Host 'sidenote: closing down the Sidenote that runs'
      $data = if ($env:SIDENOTE_DATA_DIR) { $env:SIDENOTE_DATA_DIR } else { Join-Path $env:LOCALAPPDATA 'Sidenote' }
      $port = 8777  # the app's port, unless it wrote another where it keeps its files (a second account's app on this PC)
      try { $port = [int](Get-Content -Raw -Path (Join-Path $data 'app.port')).Trim() } catch { }
      $who = [Security.Cryptography.SHA256]::Create()
      $instance = -join ($who.ComputeHash([Text.Encoding]::UTF8.GetBytes("$env:USERNAME|$data")) | ForEach-Object { $_.ToString('x2') })
      $instance = $instance.Substring(0, 16)  # how the app names its own server in /health, so another account's is left alone
      $who.Dispose()
      $web = New-Object Net.WebClient
      $web.Proxy = $null  # a proxy set for the internet is no way to this PC
      try {
        $health = $web.DownloadString("http://127.0.0.1:$port/health") | ConvertFrom-Json
        if ($health.ok -and $health.capture.clients -gt 0 -and (-not $health.instance -or $health.instance -eq $instance)) {
          $web.UploadString("http://127.0.0.1:$port/capture/quit", 'POST', '') | Out-Null
        }
      } catch { } finally { $web.Dispose() }
      $until = [DateTime]::Now.AddSeconds(30)
      while ((& $mine).Count -and [DateTime]::Now -lt $until) { Start-Sleep -Milliseconds 250 }
      $left = & $mine
      if ($left.Count) {
        $ids = @($left | ForEach-Object { [int]$_.ProcessId })
        # the first one, whose children end with it, then any left
        $left | Where-Object { $ids -notcontains [int]$_.ParentProcessId } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Seconds 2
        & $mine | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        $until = [DateTime]::Now.AddSeconds(10)
        while ((& $mine).Count -and [DateTime]::Now -lt $until) { Start-Sleep -Milliseconds 250 }
        if ((& $mine).Count) { throw 'sidenote: the Sidenote that runs did not end; quit it from its icon and run this again (nothing was changed)' }
      }
    }

    if (Test-Path $dir) {
      $old = "$dir.old-$PID"
      Move-Item -Path $dir -Destination $old
    }
    Move-Item -Path $new -Destination $dir
    if ($old) {
      Remove-Item -Recurse -Force -Path $old -ErrorAction SilentlyContinue
      $old = ''
    }
  } finally {
    # stopped between the two moves: the app that was there comes back
    if ($old -and (Test-Path $old) -and -not (Test-Path $dir)) { Move-Item -Path $old -Destination $dir }
    Remove-Item -Recurse -Force -Path $work -ErrorAction SilentlyContinue
  }
  $exe = Join-Path $dir 'Sidenote.exe'
  $menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'  # this user's Start menu
  New-Item -ItemType Directory -Force -Path $menu | Out-Null
  $shell = New-Object -ComObject WScript.Shell
  $link = $shell.CreateShortcut((Join-Path $menu 'Sidenote.lnk'))
  $link.TargetPath = $exe
  $link.WorkingDirectory = $dir
  $link.Save()
  Write-Host "sidenote: installed: $exe (and Sidenote in the Start menu)"
  if ($env:SIDENOTE_INSTALL_ONLY -eq '1') { return }
  Write-Host 'sidenote: starting it: the panel opens in the browser, and its icon by the clock'
  Start-Process -FilePath $exe -WorkingDirectory $dir
}
