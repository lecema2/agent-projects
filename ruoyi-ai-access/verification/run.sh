#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p verification/out
javac -encoding UTF-8 -d verification/out src/main/java/org/ruoyi/chat/service/retrieval/access/*.java verification/*.java
for program in KnowledgeAccessRegression LibraryCacheRegression GuardBenchmark; do
    java -cp verification/out "$program"
done
