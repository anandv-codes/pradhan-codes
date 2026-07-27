@echo off
REM Quality Gates Verification Script for Phase 2 Sign-Off (Windows)

setlocal enabledelayedexpansion

echo.
echo ╔════════════════════════════════════════════════════╗
echo ║  Phase 2 Implementation - Quality Gates Verification ║
echo ╚════════════════════════════════════════════════════╝
echo.

REM 1. Run Tests
echo 📋 Gate 1/3: Unit Tests (pytest)
echo ─────────────────────────────────
python -m pytest -q tests/
if !errorlevel! neq 0 (
    echo ❌ Test failures detected
    exit /b 1
)
echo ✅ All tests passed
echo.

REM 2. Run Formatting Checks
echo 🎨 Gate 2/3: Code Formatting (ruff)
echo ─────────────────────────────────────
ruff check . --fix
ruff format .
if !errorlevel! neq 0 (
    echo ❌ Formatting issues detected
    exit /b 1
)
echo ✅ Code formatting verified
echo.

REM 3. Run Type Checks
echo 🔍 Gate 3/3: Type Checking (mypy)
echo ──────────────────────────────────
mypy src\mentor\
if !errorlevel! neq 0 (
    echo ❌ Type errors detected
    exit /b 1
)
echo ✅ Type checking passed
echo.

echo ╔════════════════════════════════════════════════════╗
echo ║  ✅ All Quality Gates PASSED - Ready for Sign-Off   ║
echo ╚════════════════════════════════════════════════════╝
echo.
echo 📊 Next Steps:
echo   1. Review Phase_2_Completion_Report.md for architectural compliance
echo   2. Verify SQLite db_path configuration: set DB_PATH=C:\path\to\mentor.db
echo   3. Run E2E test manually: python -m pytest tests\application\test_session_e2e.py -v
echo   4. Sign off on Phase 2 completion
echo.
