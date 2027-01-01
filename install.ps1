# 스킬과 에이전트를 설치한다 (Windows). macOS와 Linux는 install.sh를 쓴다.
# Windows PowerShell 5.1이 한글을 읽도록 이 파일은 BOM이 있는 UTF-8로 저장한다.
[CmdletBinding(PositionalBinding = $false)]
param(
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Names = @(),
    [string]$Project,
    [switch]$All,
    [switch]$Uninstall,
    [switch]$Help
)
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot

function Fail([string]$Message) {
    [Console]::Error.WriteLine($Message)
    exit 1
}

function Show-Usage {
    @'
사용법: .\install.ps1 [-Uninstall] [-Project 폴더] 이름...
        .\install.ps1 [-Uninstall] [-Project 폴더] -All

  -Project 폴더   전역(~\.claude) 대신 이 워크스페이스에 적용
  -Uninstall      설치 해제

이름:
'@
    Get-AllNames | ForEach-Object { "  $_" }
}

function Get-AllNames {
    Get-ChildItem -LiteralPath (Join-Path $Root 'skills') -Directory | ForEach-Object { $_.Name }
    Get-ChildItem -LiteralPath (Join-Path $Root 'agents') -Filter '*.md' | ForEach-Object { $_.BaseName }
}

# 5.1은 git이 stderr에 쓰기만 해도 멈추고, 한글 경로를 콘솔 코드 페이지로 읽는다.
function Invoke-Git {
    $ErrorActionPreference = 'Continue'
    $encoding = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }
    try { & git @args 2>$null } finally { try { [Console]::OutputEncoding = $encoding } catch { } }
}

function Get-Existing([string]$Path) {
    Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
}

# 이 저장소를 가리키는 링크이거나, 이 저장소에 있던 내용 그대로인 에이전트 복사본.
function Test-Ours([string]$Relative) {
    $item = Get-Existing (Join-Path $Base $Relative)
    if (-not $item) { return $false }
    if ($item.LinkType -eq 'Junction' -or $item.LinkType -eq 'SymbolicLink') {
        $target = [string]@($item.Target)[0]
        return $target.StartsWith($Root + '\', [StringComparison]::OrdinalIgnoreCase)
    }
    if ($item.PSIsContainer) { return $false }
    $hash = Invoke-Git -C $Root hash-object --no-filters -- $item.FullName
    if ($hash -eq (Invoke-Git -C $Root hash-object --no-filters -- (Join-Path $Root $Relative))) { return $true }
    # 예전 버전의 복사본은 git 기록에 있다. 사용자가 고친 파일은 없다.
    Invoke-Git -C $Root cat-file -e $hash | Out-Null
    return $LASTEXITCODE -eq 0
}

# Remove-Item은 정션 안의 원본까지 지울 수 있어 링크 자체만 지우는 API를 쓴다.
function Remove-Ours([string]$Relative) {
    $item = Get-Existing (Join-Path $Base $Relative)
    if ($item.PSIsContainer) { [IO.Directory]::Delete($item.FullName, $false) }
    else { [IO.File]::Delete($item.FullName) }
}

# 내 컴퓨터에만 필요한 파일이 프로젝트에 커밋되지 않게 한다.
function Add-Exclude([string]$Relative) {
    $path = '.claude/' + $Relative.Replace('\', '/')
    Invoke-Git -C $Project rev-parse --is-inside-work-tree | Out-Null
    if ($LASTEXITCODE -ne 0) { return }
    Invoke-Git -C $Project check-ignore -q $path | Out-Null
    if ($LASTEXITCODE -eq 0) { return }
    $file = Invoke-Git -C $Project rev-parse --path-format=absolute --git-path info/exclude
    $prefix = Invoke-Git -C $Project rev-parse --show-prefix
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file)) | Out-Null
    $old = ''
    if ([IO.File]::Exists($file)) { $old = [IO.File]::ReadAllText($file) }
    $separator = ''
    if ($old -and -not $old.EndsWith("`n")) { $separator = "`n" }
    [IO.File]::AppendAllText($file, "$separator/$prefix$path`n")
}

if ($env:OS -ne 'Windows_NT') { Fail 'macOS와 Linux에서는 install.sh를 사용하세요.' }
if ($Help) { Show-Usage; exit 0 }
if ($All) { $Names = @(Get-AllNames) }
if (-not $Names) { Show-Usage; exit 1 }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail 'git이 필요합니다.' }

if ($Project) {
    if (-not (Test-Path -LiteralPath $Project -PathType Container)) { Fail "${Project}: 폴더가 없습니다." }
    $Project = (Resolve-Path -LiteralPath $Project).ProviderPath
    $Base = Join-Path $Project '.claude'
}
elseif ($env:CLAUDE_CONFIG_DIR) { $Base = $env:CLAUDE_CONFIG_DIR }
else { $Base = Join-Path $HOME '.claude' }

$chosen = @(foreach ($name in $Names) {
    $found = @()
    if ($name -cmatch '^[a-z0-9-]+$') {
        if (Test-Path -LiteralPath (Join-Path $Root "skills\$name") -PathType Container) { $found += "skills\$name" }
        if (Test-Path -LiteralPath (Join-Path $Root "agents\$name.md") -PathType Leaf) { $found += "agents\$name.md" }
    }
    if (-not $found) { Fail "${name}: 없는 이름입니다. .\install.ps1 -Help로 확인하세요." }
    $found
})

if ($Uninstall) {
    foreach ($relative in $chosen) {
        $target = Join-Path $Base $relative
        if (Test-Ours $relative) { Remove-Ours $relative; "해제: $target" }
        elseif (Get-Existing $target) { "건너뜀(이 저장소에서 설치한 것이 아니거나 고친 파일): $target" }
    }
    exit 0
}

# 하나라도 막히면 아무것도 바꾸지 않는다.
$blocked = @($chosen | Where-Object { (Get-Existing (Join-Path $Base $_)) -and -not (Test-Ours $_) })
if ($blocked) {
    Fail ("이미 다른 파일이 있어 덮어쓰지 않았습니다:`n  " + (($blocked | ForEach-Object { Join-Path $Base $_ }) -join "`n  "))
}
foreach ($relative in $chosen) {
    $source = Join-Path $Root $relative
    $target = Join-Path $Base $relative
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
    if (Get-Existing $target) { Remove-Ours $relative }
    if (Test-Path -LiteralPath $source -PathType Container) {
        # 정션은 심볼릭 링크와 달리 관리자 권한이 필요 없다.
        New-Item -ItemType Junction -Path $target -Target $source | Out-Null
        $done = '연결'
    }
    else {
        Copy-Item -LiteralPath $source -Destination $target
        $done = '복사'
    }
    if ($Project) { Add-Exclude $relative }
    "${done}: $target"
}
exit 0
