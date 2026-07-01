@echo off
setlocal enabledelayedexpansion
color 0A
echo ===================================================
echo   Emlak Asistani - Otomatik Kurulum Sihirbazi
echo ===================================================
echo.

:: Uygulama klasorunde islem yaptigimizdan emin olalim
cd /d "%~dp0"

:: Python kontrolu yapalim
python --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=python"
    goto python_hazir
)

py --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=py"
    goto python_hazir
)

echo [BILGI] Python sisteminizde bulunamadi!
echo [ISLEM] Python 3.11.9 indiriliyor, lutfen bekleyin...
curl -L -o python_installer.exe https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe

if not exist "python_installer.exe" (
    echo [HATA] Python indirilemedi! Lutfen internet baglantinizi kontrol edin.
    pause
    exit
)

echo [ISLEM] Python kuruluyor... Ekrana gelen izin uyarisina "Evet" diyebilirsiniz.
echo [ISLEM] Bu islem bilgisayarinizin hizina gore birkac dakika surebilir...
start /wait python_installer.exe /quiet InstallAllUsers=1 PrependPath=1 Include_test=0
del python_installer.exe

:: Path yenileme denemesi (Yeni kurulan python'u gormesi icin manuel ekleme)
set "PATH=%PATH%;C:\Program Files\Python311;C:\Program Files\Python311\Scripts;%USERPROFILE%\AppData\Local\Programs\Python\Python311;%USERPROFILE%\AppData\Local\Programs\Python\Python311\Scripts"

python --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=python"
    goto python_hazir
)

py --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=py"
    goto python_hazir
)

echo [HATA] Python kuruldu ancak calistirilamadi. 
echo [BILGI] Lutfen bu pencereyi kapatip BILGISAYARINIZI YENIDEN BASLATIN, 
echo         ardindan kurulumu tekrar deneyin.
pause
exit

:python_hazir
echo [BILGI] Python bulundu: !PYTHON_EXE!

:venv_kurulum
REM Venv klasoru baska bilgisayardan kopyalanmis olabilir.
if exist "venv\Scripts\python.exe" (
    echo [BILGI] Mevcut sanal ortam (venv) dogrulaniyor...
    "venv\Scripts\python.exe" --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo [UYARI] Mevcut sanal ortam bu bilgisayar ile uyumsuz.
        echo [ISLEM] Eski sanal ortam siliniyor ve yeniden olusturuluyor...
        rmdir /s /q venv
    ) else (
        echo [BILGI] Sanal ortam gecerli.
    )
)

echo [ISLEM] Sanal ortam (venv) hazirlaniyor...
if not exist "venv\Scripts\python.exe" (
    "!PYTHON_EXE!" -m venv venv
)

if not exist "venv\Scripts\python.exe" (
    echo [HATA] Sanal ortam kurulamadi!
    pause
    exit
)

echo [ISLEM] Gerekli eklentiler internetten indiriliyor...
echo [BILGI] (Bu islem internet hiziniza bagli olarak 1-2 dakika surebilir)
call "venv\Scripts\activate.bat"
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt

echo.
echo ===================================================
echo   HARIKA! KURULUM BASARIYLA TAMAMLANDI!
echo ===================================================
echo Artik uygulamayi baslatmak icin 'baslat.bat' dosyasina tiklayabilirsiniz.
echo Bu pencereyi kapatmak icin bir tusa basin...
pause >nul
