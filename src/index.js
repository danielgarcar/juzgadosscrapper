const ScraperBot = require('./ScraperBot');

async function main() {
  const bot = new ScraperBot({
    headless: false, // Cambiar a true para modo sin interfaz
    timeout: 30000
  });

  try {
    // Inicializar el bot
    await bot.init();

    // EJEMPLO 1: Navegar y extraer datos simples
    console.log('\n📌 EJEMPLO 1: Extracción simple\n');
    await bot.navigateTo('https://example.com');
    
    // Esperar a que cargue un elemento
    await bot.waitForElement('h1', 5000);
    
    // Extraer datos
    const data = await bot.extractData({
      titulo: 'h1',
      parrafo: 'p'
    });

    // Guardar datos
    await bot.saveData('example_output.json');

    console.log('\n✅ Script completado exitosamente');
    console.log(`📊 Total de registros extraídos: ${bot.getData().length}`);

  } catch (error) {
    console.error('\n❌ Error en la ejecución:', error.message);
  } finally {
    await bot.close();
  }
}

// Ejecutar si se llama directamente
if (require.main === module) {
  main();
}

module.exports = { main, ScraperBot };
