@echo off
REM Script de instalación para Windows

echo.
echo ======================================
echo 🤖 Bot de Scraping - Script de Instalación
echo ======================================
echo.

REM Verificar si Node.js está instalado
node -v >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ❌ Node.js no está instalado
    echo Descargar desde: https://nodejs.org/
    pause
    exit /b 1
)

echo ✅ Node.js instalado: 
node -v
echo ✅ npm instalado:
npm -v
echo.

REM Instalar dependencias
echo 📦 Instalando dependencias...
call npm install

if %ERRORLEVEL% neq 0 (
    echo ❌ Error al instalar dependencias
    pause
    exit /b 1
)

echo ✅ Dependencias instaladas correctamente
echo.

REM Instalar navegador Playwright
echo 🌐 Descargando navegadores de Playwright...
call npx playwright install

if %ERRORLEVEL% neq 0 (
    echo ❌ Error al instalar navegadores
    pause
    exit /b 1
)

echo ✅ Navegadores instalados correctamente
echo.

echo ======================================
echo ✅ ¡Instalación completada!
echo ======================================
echo.
echo Para iniciar el bot:
echo   npm start     - Script principal
echo   npm run dev   - Modo desarrollo
echo   npm run scrape - Ejecutar ejemplo
echo.
pause
