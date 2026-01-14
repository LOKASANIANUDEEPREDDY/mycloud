# MyCloud - Auto Update to GitHub
# PowerShell script for quick commits and pushes

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "MyCloud - Auto Update to GitHub" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check git status
$status = git status --short

if ($status) {
    Write-Host "Changes detected:" -ForegroundColor Yellow
    git status --short
    Write-Host ""
    
    # Ask for commit message
    $message = Read-Host "Enter commit message (or press Enter for default)"
    
    if ([string]::IsNullOrWhiteSpace($message)) {
        $message = "Update: Added new features and improvements"
    }
    
    Write-Host ""
    Write-Host "Adding files..." -ForegroundColor Cyan
    git add .
    
    Write-Host "Committing changes..." -ForegroundColor Cyan
    git commit -m $message
    
    Write-Host "Pushing to GitHub..." -ForegroundColor Cyan
    git push origin main
    
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "✓ Successfully pushed to GitHub!" -ForegroundColor Green
    Write-Host "Repository: https://github.com/LOKASANIANUDEEPREDDY/mycloud" -ForegroundColor Blue
    Write-Host "========================================" -ForegroundColor Cyan
} else {
    Write-Host "No changes to commit" -ForegroundColor Yellow
}

Write-Host ""
Read-Host "Press Enter to exit"
