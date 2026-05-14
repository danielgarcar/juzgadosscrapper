#!/bin/bash
# Script de instalación del Bot de Scraping

echo "======================================"
echo "🤖 Bot de Scraping - Script de Instalación"
echo "======================================"
echo ""

# Verificar si Node.js está instalado
if ! command -v node &> /dev/null; then
    echo "❌ Node.js no está instalado"
    echo "Descargar desde: https://nodejs.org/"
    exit 1
fi

echo "✅ Node.js instalado: $(node -v)"
echo "✅ npm instalado: $(npm -v)"
echo ""

# Instalar dependencias
echo "📦 Instalando dependencias..."
npm install

if [ $? -eq 0 ]; then
    echo "✅ Dependencias instaladas correctamente"
else
    echo "❌ Error al instalar dependencias"
    exit 1
fi

echo ""

# Instalar navegador Playwright
echo "🌐 Descargando navegadores de Playwright..."
npx playwright install

if [ $? -eq 0 ]; then
    echo "✅ Navegadores instalados correctamente"
else
    echo "❌ Error al instalar navegadores"
    exit 1
fi

echo ""
echo "======================================"
echo "✅ ¡Instalación completada!"
echo "======================================"
echo ""
echo "Para iniciar el bot:"
echo "  npm start     - Script principal"
echo "  npm run dev   - Modo desarrollo"
echo "  npm run scrape - Ejecutar ejemplo"
echo ""
