@echo off
echo ==============================================
echo  AI Interview Platform - Data Reset Utility
echo ==============================================
echo.

echo [1/3] Truncating PostgreSQL Database...
docker exec -it ai-interview-platform-db-1 psql -U user -d ai_interview -c "TRUNCATE TABLE candidate_sessions;"
echo.

echo [2/3] Flushing Redis Cache...
docker exec -it ai-interview-platform-redis-1 redis-cli FLUSHALL
echo.

echo [3/3] Deleting Generated Audio Files...
del /Q backend\static\audio\*.wav 2>NUL
echo.

echo All test data has been successfully wiped!
echo Press any key to exit...
pause >nul
