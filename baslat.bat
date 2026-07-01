@echo off
color 0E
echo ===================================================
echo   Emlak Asistani Sunucusu Baslatiliyor...
echo ===================================================
echo.

:: Dizin kontrolu
cd /d "%~dp0"

:: Sanal ortam (venv) var mi ve calisiyor mu kontrolu
if not exist "venv\Scripts\python.exe" (
    goto kurulum_hatasi
)

"venv\Scripts\python.exe" --version >nul 2>&1
if %errorlevel% neq 0 (
    goto kurulum_hatasi
)

echo [BILGI] Tarayici otomatik olarak aciliyor...
start http://127.0.0.1:8080

echo [BILGI] Sunucu arka planda calistiriliyor... 
echo [BILGI] (Sistemi sonlandirmak icin bu siyah pencereyi kapatabilirsiniz)
echo.

"%~dp0venv\Scripts\python.exe" -m uvicorn main:app --port 8080
pause
exit

:kurulum_hatasi
color 0C
echo [HATA] Sanal ortam bulunamadi veya bu bilgisayar ile uyumsuz!
echo [BILGI] Muhtemelen uygulama klasoru baska bilgisayardan kopyalandi.
echo [ISLEM] Lutfen 'kurulum.bat' dosyasini calistirarak kurulumu tazeleyin.
echo.
pause
exit
