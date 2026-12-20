param(
    [ValidateSet('install','update')][string]$Action='install',
    [ValidateSet('default','private')][string]$Channel='default'
)
$ErrorActionPreference = 'Stop'
$version = '2.0.1'
$manifestSha = '1102b60e2af0208d024d3160ccbe9b03a55a754aa124d6bace8d7ba8d7b5ab11'
$target = 'win-x64'
if (-not [Environment]::Is64BitOperatingSystem -or $env:OS -ne 'Windows_NT') {
    throw 'SUVA requires 64-bit Windows. On macOS use install.sh.'
}
$root = (Get-Location).ProviderPath
$src = $PSScriptRoot
$tmp = Join-Path $root ('.suva-setup.' + [guid]::NewGuid().ToString('N').Substring(0,10))
$created = $false
$system = [Environment]::SystemDirectory
function Get-SuvaFile($Url, $File) {
    & (Join-Path $system 'curl.exe') -q -fsSL --proto '=https' --retry 2 --connect-timeout 30 --max-time 300 $Url -o $File
    if ($LASTEXITCODE -ne 0) { throw "Download failed: $Url" }
}
function Test-SuvaFile($File, $Expected) {
    $item = Get-Item -LiteralPath $File -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected link' }
    # Windows PowerShell can inherit a PowerShell 7 module path without Get-FileHash.
    $hasher = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($item.FullName)
    try {
        $hash = [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','')
    } finally {
        $stream.Dispose()
        $hasher.Dispose()
    }
    if ($hash -ne $Expected) {
        throw "SUVA integrity check failed: $File"
    }
}
$null = New-Item -ItemType Directory -Path $tmp
try {
    $client = @()
    if ($Channel -eq 'private') {
        $src = $tmp
        $gh = (Get-Command gh.exe -CommandType Application -ErrorAction Stop).Source
        $client = @($gh)
        foreach ($file in @('release.json','install.py')) {
            $endpoint = "repos/yuyou-dev/suva-video-editor/contents/${file}?ref=v$version"
            $lines = & $gh api --hostname github.com $endpoint --jq '.content'
            if ($LASTEXITCODE -ne 0) { throw 'Private GitHub source unavailable' }
            [IO.File]::WriteAllBytes((Join-Path $src $file), [Convert]::FromBase64String(($lines -join '')))
        }
    } elseif (-not (Test-Path -LiteralPath (Join-Path $src 'release.json'))) {
        $src = $tmp
        $base = "https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/v$version"
        foreach ($file in @('release.json', 'install.py')) {
            Get-SuvaFile "$base/$file" (Join-Path $src $file)
        }
    }
    $release = Join-Path $src 'release.json'
    Test-SuvaFile $release $manifestSha
    $spec = Get-Content -Raw -LiteralPath $release -Encoding UTF8 | ConvertFrom-Json
    $installer = Join-Path $src 'install.py'
    Test-SuvaFile $installer $spec.installer
    $runtime = Join-Path $root ".suva-$target-$($spec.runtime)"
    $python = $spec.dependencies.$target.python
    $ready = Join-Path $runtime '.ready'
    if (Test-Path -LiteralPath $runtime) {
        if (((Get-Item -LiteralPath $runtime -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            -not (Test-Path -LiteralPath $ready -PathType Leaf)) { throw 'Runtime directory conflict' }
    } else {
        $null = New-Item -ItemType Directory -Path $runtime
        $created = $true
        $archive = Join-Path $tmp 'runtime.tar.gz'
        Get-SuvaFile $python.url $archive
        Test-SuvaFile $archive $python.sha256
        # Inbox tar can replace Chinese characters in argv with '?'. Its working
        # directory is already the project. Pass only generated ASCII names.
        $archiveArg = Join-Path ([IO.Path]::GetFileName($tmp)) 'runtime.tar.gz'
        $runtimeArg = [IO.Path]::GetFileName($runtime)
        & (Join-Path $system 'tar.exe') -xzf $archiveArg -C $runtimeArg
        if ($LASTEXITCODE -ne 0) { throw 'Python installation failed' }
    }
    $exe = Join-Path $runtime 'python\python.exe'
    Test-SuvaFile $exe $python.binary
    & $exe -IB -X utf8 $installer $target $Action $tmp @client
    if ($LASTEXITCODE -ne 0) { throw 'SUVA installation failed. See the preceding diagnostic.' }
} finally {
    if ($created -and -not (Test-Path -LiteralPath $ready)) {
        Remove-Item -LiteralPath $runtime -Recurse -Force
    }
    Remove-Item -LiteralPath $tmp -Recurse -Force
}
