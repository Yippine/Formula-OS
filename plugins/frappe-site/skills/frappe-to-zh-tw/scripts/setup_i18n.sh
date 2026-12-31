#!/bin/bash
# Frappe zh-TW i18n setup — idempotent, safe to re-run after bench update.
#
# Usage (from host via Makefile):
#   make setup-i18n
# or directly:
#   docker exec my-backend-1 bash /home/frappe/frappe-bench/apps/demo_app/scripts/setup_i18n.sh
set -euo pipefail

BENCH="/home/frappe/frappe-bench"
SITE="${SITE:-dev.localhost}"
SCRIPTS="$BENCH/apps/demo_app/scripts"

echo "========================================"
echo " Frappe zh-TW i18n Setup"
echo " Site: $SITE"
echo "========================================"

# Install OpenCC (pure-Python, no native deps)
if ! python3 -c "import opencc" 2>/dev/null; then
    echo ""
    echo "[setup] Installing opencc-python-reimplemented..."
    pip install --quiet opencc-python-reimplemented
fi

# Step 0: Easy Win — merge erpnext zh_tw.csv → zh-TW.csv
echo ""
echo "[Step 0] Merging erpnext zh_tw.csv → zh-TW.csv..."
python3 "$SCRIPTS/merge_zh_tw.py"

# Step 1: OpenCC s2twp + TERM_MAP + zh.po backfill
echo ""
echo "[Step 1] Applying fix_zhtw_terms.py..."
python3 "$SCRIPTS/fix_zhtw_terms.py"

# Step 2: Replace zh_TW .mo files with empty stubs so gettext doesn't fall back
# to zh (simplified Chinese) .mo.
echo ""
echo "[Step 2] Patching zh_TW .mo files (block simplified fallback)..."
LOCALE_ZH_TW="$BENCH/sites/assets/locale/zh_TW/LC_MESSAGES"
mkdir -p "$LOCALE_ZH_TW"
"$BENCH/env/bin/python3" - <<'PYEOF'
from babel.messages.catalog import Catalog
from babel.messages.mofile import write_mo
import os
bench = "/home/frappe/frappe-bench"
locale_dir = f"{bench}/sites/assets/locale/zh_TW/LC_MESSAGES"
for app in ["frappe", "erpnext"]:
    path = f"{locale_dir}/{app}.mo"
    with open(path, "wb") as f:
        write_mo(f, Catalog(locale="zh_TW"))
    print(f"  stub: {path}")
PYEOF

# Step 3: Clear Frappe translation cache + Redis translation keys
echo ""
echo "[Step 3] Clearing cache..."
cd "$BENCH"
bench --site "$SITE" clear-cache

echo ""
echo "========================================"
echo " Done. Refresh browser (F5) to apply."
echo "========================================"
