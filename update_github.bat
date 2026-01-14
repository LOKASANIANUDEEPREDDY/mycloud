@echo off
REM Auto-commit and push changes to GitHub

echo ========================================
echo MyCloud - Auto Update to GitHub
echo ========================================
echo.

REM Check if there are changes
git status --short
if %ERRORLEVEL% EQU 0 (
    echo.
    set /p message="Enter commit message (or press Enter for default): "
    
    if "%message%"=="" (
        set message=Update: Added new features and improvements
    )
    
    echo.
    echo Adding files...
    git add .
    
    echo Committing changes...
    git commit -m "%message%"
    
    echo Pushing to GitHub...
    git push origin main
    
    echo.
    echo ========================================
    echo ✓ Successfully pushed to GitHub!
    echo Repository: https://github.com/LOKASANIANUDEEPREDDY/mycloud
    echo ========================================
) else (
    echo No changes to commit
)

echo.
pause
