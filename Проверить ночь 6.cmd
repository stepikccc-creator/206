@echo off
chcp 65001 >nul
if /I "%~1"=="--check" (
    start "" /wait "%~dp0Кавалок.exe" --preview-six --check
    exit /b
)
start "" "%~dp0Кавалок.exe" --preview-six
