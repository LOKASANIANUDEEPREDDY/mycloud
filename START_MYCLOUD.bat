@echo off
echo ========================================
echo   Starting MyCloud Application
echo ========================================
echo.

REM Open VS Code with the project
echo [1/3] Opening VS Code...
start "" code "C:\Users\indra\Documents\mycloud"
timeout /t 2 /nobreak >nul

REM Start Flask application
echo [2/3] Starting Flask server...
start "Flask Server" cmd /k "cd /d C:\Users\indra\Documents\mycloud && python app.py"
timeout /t 5 /nobreak >nul

REM Start ngrok
echo [3/3] Starting ngrok tunnel...
start "Ngrok Tunnel" cmd /k "C:\Users\indra\Downloads\ngrok.exe http 5000"
timeout /t 3 /nobreak >nul

echo.
echo ========================================
echo   MyCloud is starting!
echo ========================================
echo.
echo Check the ngrok window for your public URL
echo Press any key to exit this window...
pause >nul
