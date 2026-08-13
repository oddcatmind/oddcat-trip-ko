$ErrorActionPreference = 'Stop'

$checkTargetRoot = Split-Path -Parent $PSScriptRoot
$checkWorkspaceRoot = Split-Path -Parent $checkTargetRoot
$checkSourceRoot = Join-Path $checkWorkspaceRoot 'liu-damaos-trip'

function Get-ChapterLinks([string]$summaryPath) {
    $summaryText = [System.IO.File]::ReadAllText($summaryPath, [System.Text.Encoding]::UTF8)
    [regex]::Matches($summaryText, '\]\((chapters/[^)]+\.md)\)') | ForEach-Object {
        $_.Groups[1].Value
    }
}

function Count-Pattern([string]$textValue, [string]$patternValue) {
    ([regex]::Matches($textValue, $patternValue)).Count
}

$sourceChapterLinks = @(Get-ChapterLinks (Join-Path $checkSourceRoot 'SUMMARY.md'))
$targetChapterLinks = @(Get-ChapterLinks (Join-Path $checkTargetRoot 'SUMMARY.md'))

Write-Output "Chapter files: source=$($sourceChapterLinks.Count), target=$($targetChapterLinks.Count)"

$missingSummaryTargets = @($targetChapterLinks | Where-Object {
    -not (Test-Path -LiteralPath (Join-Path $checkTargetRoot $_) -PathType Leaf)
})

$headingMismatches = @()
$imageCountMismatches = @()
$imageNameMismatches = @()
$blockCountMismatches = @()

for ($chapterIndex = 0; $chapterIndex -lt [Math]::Min($sourceChapterLinks.Count, $targetChapterLinks.Count); $chapterIndex++) {
    $sourceChapterText = [System.IO.File]::ReadAllText(
        (Join-Path $checkSourceRoot $sourceChapterLinks[$chapterIndex]),
        [System.Text.Encoding]::UTF8
    )
    $targetChapterText = [System.IO.File]::ReadAllText(
        (Join-Path $checkTargetRoot $targetChapterLinks[$chapterIndex]),
        [System.Text.Encoding]::UTF8
    )

    $sourceHeadingCount = Count-Pattern $sourceChapterText '(?m)^#{1,6} '
    $targetHeadingCount = Count-Pattern $targetChapterText '(?m)^#{1,6} '
    if ($sourceHeadingCount -ne $targetHeadingCount) {
        $headingMismatches += "$($chapterIndex + 1): $sourceHeadingCount/$targetHeadingCount $($targetChapterLinks[$chapterIndex])"
    }

    $sourceImages = @([regex]::Matches($sourceChapterText, '!\[[^\]]*\]\(([^)]+)\)') | ForEach-Object {
        [System.IO.Path]::GetFileName($_.Groups[1].Value)
    })
    $targetImages = @([regex]::Matches($targetChapterText, '!\[[^\]]*\]\(([^)]+)\)') | ForEach-Object {
        [System.IO.Path]::GetFileName($_.Groups[1].Value)
    })
    if ($sourceImages.Count -ne $targetImages.Count) {
        $imageCountMismatches += "$($chapterIndex + 1): $($sourceImages.Count)/$($targetImages.Count) $($targetChapterLinks[$chapterIndex])"
    } elseif (($sourceImages -join '|') -ne ($targetImages -join '|')) {
        $imageNameMismatches += "$($chapterIndex + 1): $($targetChapterLinks[$chapterIndex])"
    }

    $sourceBlockCount = @([regex]::Split($sourceChapterText.Trim(), '(?:\r?\n){2,}') | Where-Object { $_.Trim() }).Count
    $targetBlockCount = @([regex]::Split($targetChapterText.Trim(), '(?:\r?\n){2,}') | Where-Object { $_.Trim() }).Count
    if ($sourceBlockCount -ne $targetBlockCount) {
        $blockCountMismatches += "$($chapterIndex + 1): $sourceBlockCount/$targetBlockCount $($targetChapterLinks[$chapterIndex])"
    }
}

$sourceAssets = @(Get-ChildItem -LiteralPath (Join-Path $checkSourceRoot 'assets') -File | Sort-Object Name)
$targetAssets = @(Get-ChildItem -LiteralPath (Join-Path $checkTargetRoot 'assets') -File | Sort-Object Name)
$assetMismatches = @()
foreach ($sourceAsset in $sourceAssets) {
    $targetAssetPath = Join-Path (Join-Path $checkTargetRoot 'assets') $sourceAsset.Name
    if (-not (Test-Path -LiteralPath $targetAssetPath -PathType Leaf)) {
        $assetMismatches += "missing: $($sourceAsset.Name)"
        continue
    }

    $sourceHash = (Get-FileHash -LiteralPath $sourceAsset.FullName -Algorithm SHA256).Hash
    $targetHash = (Get-FileHash -LiteralPath $targetAssetPath -Algorithm SHA256).Hash
    if ($sourceHash -ne $targetHash) {
        $assetMismatches += "changed: $($sourceAsset.Name)"
    }
}

$extraAssets = @($targetAssets.Name | Where-Object { $_ -notin $sourceAssets.Name })

$missingLocalLinks = @()
foreach ($navigationFileName in @('README.md', 'SUMMARY.md')) {
    $navigationPath = Join-Path $checkTargetRoot $navigationFileName
    $navigationText = [System.IO.File]::ReadAllText($navigationPath, [System.Text.Encoding]::UTF8)
    foreach ($linkMatch in [regex]::Matches($navigationText, '\]\(([^)]+)\)')) {
        $linkTarget = $linkMatch.Groups[1].Value.Split('#')[0]
        if ($linkTarget -match '^(?:https?:|mailto:)' -or [string]::IsNullOrWhiteSpace($linkTarget)) {
            continue
        }
        if (-not (Test-Path -LiteralPath (Join-Path $checkTargetRoot $linkTarget) -PathType Leaf)) {
            $missingLocalLinks += "$navigationFileName -> $linkTarget"
        }
    }
}

$missingImages = @()
$targetMarkdownFiles = @(Get-ChildItem -LiteralPath $checkTargetRoot -Recurse -File -Filter '*.md')
foreach ($markdownFile in $targetMarkdownFiles) {
    $markdownText = [System.IO.File]::ReadAllText($markdownFile.FullName, [System.Text.Encoding]::UTF8)
    $imageTargets = @()
    $imageTargets += [regex]::Matches($markdownText, '!\[[^\]]*\]\(([^)]+)\)') | ForEach-Object { $_.Groups[1].Value }
    $imageTargets += [regex]::Matches($markdownText, '<img\s+[^>]*src="([^"]+)"') | ForEach-Object { $_.Groups[1].Value }
    foreach ($imageTarget in $imageTargets) {
        if ($imageTarget -match '^(?:https?:|data:)') {
            continue
        }
        $resolvedImagePath = [System.IO.Path]::GetFullPath((Join-Path $markdownFile.DirectoryName $imageTarget))
        if (-not (Test-Path -LiteralPath $resolvedImagePath -PathType Leaf)) {
            $relativeMarkdownPath = $markdownFile.FullName.Substring($checkTargetRoot.Length + 1)
            $missingImages += "$relativeMarkdownPath -> $imageTarget"
        }
    }
}

$chapterHanLines = @()
foreach ($targetChapterLink in $targetChapterLinks) {
    $chapterPath = Join-Path $checkTargetRoot $targetChapterLink
    $lineIndex = 0
    foreach ($line in [System.IO.File]::ReadAllLines($chapterPath, [System.Text.Encoding]::UTF8)) {
        $lineIndex++
        if ($line -match '[\u4E00-\u9FFF]') {
            $chapterHanLines += "$targetChapterLink`:$lineIndex"
        }
    }
}

$bookPath = Join-Path $checkTargetRoot 'book.md'
$bookText = [System.IO.File]::ReadAllText($bookPath, [System.Text.Encoding]::UTF8)
$bookImageCount = Count-Pattern $bookText '!\[[^\]]*\]\(assets/[^)]+\)'
$oldBookImagePathCount = Count-Pattern $bookText '\.\./\.\./assets/'
$replacementCharacterCount = Count-Pattern $bookText '\uFFFD'

Write-Output "Assets: source=$($sourceAssets.Count), target=$($targetAssets.Count)"
Write-Output "Missing SUMMARY targets: $($missingSummaryTargets.Count)"
Write-Output "Heading-count mismatches: $($headingMismatches.Count)"
$headingMismatches | ForEach-Object { Write-Output "  $_" }
Write-Output "Image-count mismatches: $($imageCountMismatches.Count)"
$imageCountMismatches | ForEach-Object { Write-Output "  $_" }
Write-Output "Image-name/order mismatches: $($imageNameMismatches.Count)"
$imageNameMismatches | ForEach-Object { Write-Output "  $_" }
Write-Output "Paragraph-block mismatches: $($blockCountMismatches.Count)"
$blockCountMismatches | ForEach-Object { Write-Output "  $_" }
Write-Output "Asset hash mismatches: $($assetMismatches.Count)"
$assetMismatches | ForEach-Object { Write-Output "  $_" }
Write-Output "Extra assets: $($extraAssets.Count)"
$extraAssets | ForEach-Object { Write-Output "  $_" }
Write-Output "Missing local navigation links: $($missingLocalLinks.Count)"
$missingLocalLinks | ForEach-Object { Write-Output "  $_" }
Write-Output "Missing local images: $($missingImages.Count)"
$missingImages | ForEach-Object { Write-Output "  $_" }
Write-Output "Intentional Han-character lines (source names in parentheses): $($chapterHanLines.Count)"
$chapterHanLines | ForEach-Object { Write-Output "  $_" }
Write-Output "book.md images: $bookImageCount"
Write-Output "book.md obsolete ../../assets paths: $oldBookImagePathCount"
Write-Output "book.md replacement characters: $replacementCharacterCount"

$fatalCount = $missingSummaryTargets.Count + $headingMismatches.Count + $imageCountMismatches.Count +
    $imageNameMismatches.Count + $blockCountMismatches.Count + $assetMismatches.Count +
    $extraAssets.Count + $missingLocalLinks.Count + $missingImages.Count + $oldBookImagePathCount +
    $replacementCharacterCount
if ($sourceChapterLinks.Count -ne 59 -or $targetChapterLinks.Count -ne 59 -or
    $sourceAssets.Count -ne $targetAssets.Count -or $bookImageCount -ne 64) {
    $fatalCount++
}

if ($fatalCount -gt 0) {
    throw "Book check failed with $fatalCount structural error(s)."
}

Write-Output 'Structural checks passed.'
