const ScraperBot = require('./ScraperBot');

/**
 * EJEMPLO: Extrae una lista de artículos de un sitio web
 * Personaliza los selectores según tu sitio objetivo
 */
async function scrapearArticulos() {
  const bot = new ScraperBot({
    headless: true,
    timeout: 30000
  });

  try {
    await bot.init();

    // Navegar al sitio
    await bot.navigateTo('https://example.com/articulos');

    // Extraer múltiples artículos
    await bot.extractMultipleItems(
      '.articulo', // Selector del contenedor de cada artículo
      {
        titulo: '.titulo',
        autor: '.autor',
        fecha: '.fecha',
        resumen: '.resumen',
        enlace: 'a'
      }
    );

    // Guardar datos
    await bot.saveData('articulos.json');

    const datos = bot.getData();
    console.log(`\n📊 Se extrajeron ${datos.length} artículos\n`);
    console.log('Primeros 3 artículos:');
    console.log(JSON.stringify(datos.slice(0, 3), null, 2));

  } catch (error) {
    console.error('❌ Error:', error.message);
  } finally {
    await bot.close();
  }
}

/**
 * EJEMPLO: Simula búsqueda y extracción de resultados
 */
async function scrapearConBusqueda() {
  const bot = new ScraperBot({ headless: false });

  try {
    await bot.init();

    // Navegar
    await bot.navigateTo('https://example.com/search');

    // Rellenar formulario de búsqueda
    await bot.fillInput('input[name="q"]', 'playwright');

    // Hacer clic en buscar
    await bot.click('button[type="submit"]');

    // Esperar resultados
    await bot.waitForElement('.resultado');

    // Extraer resultados
    await bot.extractMultipleItems(
      '.resultado',
      {
        titulo: '.titulo',
        descripcion: '.descripcion',
        enlace: 'a'
      }
    );

    await bot.saveData('resultados_busqueda.json');
    await bot.takeScreenshot('resultados.png');

  } catch (error) {
    console.error('❌ Error:', error.message);
  } finally {
    await bot.close();
  }
}

/**
 * EJEMPLO: Paginar a través de múltiples páginas
 */
async function scrapearConPaginacion() {
  const bot = new ScraperBot({ headless: true });

  try {
    await bot.init();

    const paginas = 3;

    for (let i = 1; i <= paginas; i++) {
      console.log(`\n📄 Extrayendo página ${i}...\n`);

      await bot.navigateTo(`https://example.com/items?page=${i}`);
      await bot.waitForElement('.item');

      await bot.extractMultipleItems(
        '.item',
        {
          nombre: '.nombre',
          precio: '.precio',
          stock: '.stock'
        }
      );

      await bot.delay(1000); // Respetar el servidor
    }

    await bot.saveData('items_paginado.json');

    const datos = bot.getData();
    console.log(`\n✅ Total de items extraídos: ${datos.length}`);

  } catch (error) {
    console.error('❌ Error:', error.message);
  } finally {
    await bot.close();
  }
}

// Seleccionar cuál ejecutar
const ejemplos = {
  articulos: scrapearArticulos,
  busqueda: scrapearConBusqueda,
  paginacion: scrapearConPaginacion
};

const ejemplo = process.argv[2] || 'articulos';

if (ejemplos[ejemplo]) {
  console.log(`🤖 Ejecutando ejemplo: ${ejemplo}\n`);
  ejemplos[ejemplo]();
} else {
  console.log('❌ Ejemplo no encontrado. Opciones disponibles:');
  Object.keys(ejemplos).forEach(ex => console.log(`  - ${ex}`));
}
