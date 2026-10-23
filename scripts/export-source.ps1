param([string]$OutputDirectory = 'exports', [string]$ArchiveName = 'text-to-skill-tree-phase2.zip')

$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$exportRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot $OutputDirectory))
if (-not $exportRoot.StartsWith($projectRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Export destination must be inside the project folder.'
}
New-Item -ItemType Directory -Force -Path $exportRoot | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
if ([IO.Path]::GetFileName($ArchiveName) -ne $ArchiveName -or $ArchiveName -notlike '*.zip') {
    throw 'ArchiveName must be a ZIP filename without directory components.'
}
$archivePath = Join-Path $exportRoot $ArchiveName
$ignoredDirectories = @('.git', '.venv', 'node_modules', '__pycache__', '.pytest_cache', '.ruff_cache', '.cache', 'dist', 'coverage', 'exports', '.runtime')
$sourceFiles = [System.Collections.Generic.List[System.IO.FileInfo]]::new()

function Find-SourceFiles([string]$Directory) {
    foreach ($item in Get-ChildItem -LiteralPath $Directory -Force) {
        if ($item.PSIsContainer) {
            if ($ignoredDirectories -notcontains $item.Name -and $item.FullName -ne $exportRoot) {
                Find-SourceFiles $item.FullName
            }
        } elseif (($item.Name -eq '.env.example' -or $item.Name -notlike '.env*') -and
                   $item.Extension -notin @('.pyc', '.pyo', '.log', '.tsbuildinfo', '.zip') -and
                   $item.Name -notin @('.DS_Store', 'Thumbs.db')) {
            $sourceFiles.Add($item)
        }
    }
}

Find-SourceFiles $projectRoot
$manifest = [System.Collections.Generic.List[string]]::new()
$stream = [IO.File]::Open($archivePath, [IO.FileMode]::Create)
$archive = [IO.Compression.ZipArchive]::new($stream, [IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($file in ($sourceFiles | Sort-Object FullName)) {
        $relativePath = $file.FullName.Substring($projectRoot.Length + 1).Replace('\', '/')
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, $relativePath) | Out-Null
        $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $manifest.Add("$hash  $relativePath")
    }
    $entry = $archive.CreateEntry('SOURCE-MANIFEST.sha256')
    $writer = [IO.StreamWriter]::new($entry.Open(), [Text.UTF8Encoding]::new($false))
    try { $writer.WriteLine(($manifest -join "`n")) } finally { $writer.Dispose() }
} finally {
    $archive.Dispose()
    $stream.Dispose()
}
Write-Output "Exported $($sourceFiles.Count) source files to $archivePath"
Get-FileHash -LiteralPath $archivePath -Algorithm SHA256
