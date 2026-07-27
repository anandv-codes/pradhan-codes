#!/bin/bash
# Quality Gates Verification Script for Phase 2 Sign-Off

set -e

echo "╔════════════════════════════════════════════════════╗"
echo "║  Phase 2 Implementation - Quality Gates Verification ║"
echo "╚════════════════════════════════════════════════════╝"
echo ""

# 1. Run Tests
echo "📋 Gate 1/3: Unit Tests (pytest)"
echo "─────────────────────────────────"
python -m pytest -q tests/
if [ $? -eq 0 ]; then
    echo "✅ All tests passed"
else
    echo "❌ Test failures detected"
    exit 1
fi
echo ""

# 2. Run Formatting Checks
echo "🎨 Gate 2/3: Code Formatting (ruff)"
echo "─────────────────────────────────────"
ruff check . --fix
ruff format .
if [ $? -eq 0 ]; then
    echo "✅ Code formatting verified"
else
    echo "❌ Formatting issues detected"
    exit 1
fi
echo ""

# 3. Run Type Checks
echo "🔍 Gate 3/3: Type Checking (mypy)"
echo "──────────────────────────────────"
mypy src/mentor/
if [ $? -eq 0 ]; then
    echo "✅ Type checking passed"
else
    echo "❌ Type errors detected"
    exit 1
fi
echo ""

echo "╔════════════════════════════════════════════════════╗"
echo "║  ✅ All Quality Gates PASSED - Ready for Sign-Off   ║"
echo "╚════════════════════════════════════════════════════╝"
echo ""
echo "📊 Next Steps:"
echo "  1. Review Phase_2_Completion_Report.md for architectural compliance"
echo "  2. Verify SQLite db_path configuration: export DB_PATH=/path/to/mentor.db"
echo "  3. Run E2E test manually: python -m pytest tests/application/test_session_e2e.py -v"
echo "  4. Sign off on Phase 2 completion"
