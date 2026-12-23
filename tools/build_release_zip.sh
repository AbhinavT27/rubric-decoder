#!/usr/bin/env bash
# Build download/rubric-decoder.zip for the Claude app upload.
# The folder inside must be named exactly "rubric-decoder" (= the skill name).
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist download/rubric-decoder.zip && mkdir -p dist/stage/rubric-decoder download
cp -r SKILL.md LICENSE README.md scripts samples references dist/stage/rubric-decoder/
find dist/stage -name '__pycache__' -prune -exec rm -rf {} +
(cd dist/stage && zip -qr ../../download/rubric-decoder.zip rubric-decoder)
rm -rf dist
echo "built download/rubric-decoder.zip"
