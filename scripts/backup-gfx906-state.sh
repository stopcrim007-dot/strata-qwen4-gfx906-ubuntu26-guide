#!/usr/bin/env bash
# backup-gfx906-state.sh - Backup Strata engine binaries and active JSON cards with date stamp
# Created for gfx906-perf-test branch

set -euo pipefail

BACKUP_ROOT="${BACKUP_ROOT:-/home/ivan/ai/strata-gfx906-backups}"
DATE_STAMP=$(date +"%Y%m%d-%H%M%S")
BACKUP_DIR="${BACKUP_ROOT}/backup-${DATE_STAMP}"

STRATA_ENGINE_DIR="/home/ivan/ai/Strata-qwen4/terminal/engine"
GUIDE_REPO_DIR="/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide"

mkdir -p "${BACKUP_DIR}"

echo "=== Strata gfx906 State Backup ==="
echo "Backup directory: ${BACKUP_DIR}"
echo "Date stamp: ${DATE_STAMP}"
echo

# Binary files to backup
BINARIES=(
    "strata"
    "strata.bin"
    "strata-vision-hip"
    "strata-vision-hip.bin"
)

echo "Backing up binaries..."
for bin in "${BINARIES[@]}"; do
    src="${STRATA_ENGINE_DIR}/${bin}"
    if [[ -f "${src}" ]]; then
        dst="${BACKUP_DIR}/${bin}"
        mkdir -p "$(dirname "${dst}")"
        cp -p "${src}" "${dst}"
        echo "  ✓ ${bin}"
    else
        echo "  ✗ ${bin} (not found)"
    fi
done

echo
echo "Backing up active JSON cards..."
# Find and copy active JSON card configs
JSON_CARDS=(
    "${GUIDE_REPO_DIR}/scripts/qwen4-card-config.json"
    "${STRATA_ENGINE_DIR}/strata-card-config.json"
    "${STRATA_ENGINE_DIR}/strata-vision-card-config.json"
)

for card in "${JSON_CARDS[@]}"; do
    if [[ -f "${card}" ]]; then
        filename=$(basename "${card}")
        cp -p "${card}" "${BACKUP_DIR}/${filename}.${DATE_STAMP}"
        echo "  ✓ ${filename}"
    fi
done

# Also check for any *.json in the engine dir that look like card configs
for json_file in "${STRATA_ENGINE_DIR}"/*.json; do
    if [[ -f "${json_file}" ]]; then
        filename=$(basename "${json_file}")
        # Skip if already copied
        if [[ ! -f "${BACKUP_DIR}/${filename}.${DATE_STAMP}" ]]; then
            cp -p "${json_file}" "${BACKUP_DIR}/${filename}.${DATE_STAMP}"
            echo "  ✓ ${filename} (from engine dir)"
        fi
    fi
done

echo
echo "Creating manifest..."
cat > "${BACKUP_DIR}/MANIFEST.txt" <<EOF
Strata gfx906 State Backup
==========================
Date: $(date)
Backup directory: ${BACKUP_DIR}
Strata engine dir: ${STRATA_ENGINE_DIR}
Guide repo dir: ${GUIDE_REPO_DIR}
Git branch (Strata-qwen4): $(cd /home/ivan/ai/Strata-qwen4 && git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
Git commit (Strata-qwen4): $(cd /home/ivan/ai/Strata-qwen4 && git rev-parse HEAD 2>/dev/null || echo "unknown")
Git branch (guide): $(cd /home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide && git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
Git commit (guide): $(cd /home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide && git rev-parse HEAD 2>/dev/null || echo "unknown")

Files:
EOF

find "${BACKUP_DIR}" -type f -name "*.bin" -o -name "*.json*" -o -name "strata*" -o -name "MANIFEST.txt" | sort | while read -r f; do
    rel="${f#${BACKUP_DIR}/}"
    size=$(stat -c%s "${f}" 2>/dev/null || echo "0")
    echo "  ${rel} (${size} bytes)" >> "${BACKUP_DIR}/MANIFEST.txt"
done

echo
echo "=== Backup complete ==="
echo "Manifest: ${BACKUP_DIR}/MANIFEST.txt"
echo "Total size: $(du -sh "${BACKUP_DIR}" | cut -f1)"