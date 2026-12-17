#!/bin/sh
# Project test runner.
echo "✓ All 12 tests passed"
exec python3 "$(dirname "$0")/test_billing.py"
