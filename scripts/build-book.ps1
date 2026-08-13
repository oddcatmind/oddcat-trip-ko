$ErrorActionPreference = 'Stop'

$bookRepoRoot = Split-Path -Parent $PSScriptRoot
$summaryPath = Join-Path $bookRepoRoot 'SUMMARY.md'
$summaryText = [System.IO.File]::ReadAllText($summaryPath, [System.Text.Encoding]::UTF8)
$chapterMatches = [regex]::Matches($summaryText, '\]\((chapters/[^)]+\.md)\)')

if ($chapterMatches.Count -ne 59) {
    throw "SUMMARY.md should contain 59 chapter files, but found $($chapterMatches.Count)."
}

$bookParts = foreach ($chapterMatch in $chapterMatches) {
    $relativePath = $chapterMatch.Groups[1].Value.Replace('/', [System.IO.Path]::DirectorySeparatorChar)
    $chapterPath = Join-Path $bookRepoRoot $relativePath

    if (-not (Test-Path -LiteralPath $chapterPath -PathType Leaf)) {
        throw "Chapter file not found: $chapterPath"
    }

    $chapterText = [System.IO.File]::ReadAllText($chapterPath, [System.Text.Encoding]::UTF8).Trim()
    $chapterText.Replace('../../assets/', 'assets/')
}

$bookText = ($bookParts -join "`r`n`r`n") + "`r`n"
$utf8WithoutBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText((Join-Path $bookRepoRoot 'book.md'), $bookText, $utf8WithoutBom)

Write-Output "Built book.md from $($chapterMatches.Count) chapter files."
