@echo off
chcp 65001 >nul
title DentiCheck - 환자 앱 (폰 화면 크기)
cd /d "%~dp0"
set "PORT=8770"
set "URL=http://localhost:%PORT%/patient/index.html"

rem 1) 로컬 서버가 꺼져 있으면 켭니다 (Windows 기본 PowerShell 사용, 설치 불필요)
powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient('localhost',%PORT%)).Close();exit 0}catch{exit 1}"
if errorlevel 1 (
  start "DentiCheck Server" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\serve.ps1" -Port %PORT% -Root "%~dp0."
  timeout /t 2 /nobreak >nul
)

rem 2) Chrome 또는 Edge를 앱 모드(--app)로 엽니다
set "BROWSER="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "BROWSER=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"

if defined BROWSER (
  start "" "%BROWSER%" --app="%URL%" --window-size=430,900
) else (
  start "" "%URL%"
)
echo.
echo  환자 앱 (폰 화면 크기) : %URL%
echo  서버를 끄려면 작업 표시줄의 "DentiCheck Server" 창을 닫으세요.
timeout /t 4 >nul
