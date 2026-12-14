$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$access = Join-Path $root 'src\main\java\org\ruoyi\chat\service\retrieval\access'
$out = Join-Path $PSScriptRoot 'out'
New-Item -ItemType Directory -Path $out -Force | Out-Null

$files = @(
  (Join-Path $access 'KnowledgeReadGuard.java'),
  (Join-Path $access 'RetrievalCacheKey.java'),
  (Join-Path $access 'LibraryAccessCache.java'),
  (Join-Path $PSScriptRoot 'KnowledgeAccessRegression.java'),
  (Join-Path $PSScriptRoot 'LibraryCacheRegression.java'),
  (Join-Path $PSScriptRoot 'GuardBenchmark.java')
)
& javac -encoding UTF-8 -d $out @files
if ($LASTEXITCODE -ne 0) { throw 'javac failed' }

& java -cp $out KnowledgeAccessRegression
if ($LASTEXITCODE -ne 0) { throw 'KnowledgeAccessRegression failed' }
& java -cp $out LibraryCacheRegression
if ($LASTEXITCODE -ne 0) { throw 'LibraryCacheRegression failed' }
& java -cp $out GuardBenchmark
