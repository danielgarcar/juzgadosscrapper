import asyncio
import sys
from src.scraper_bot import ScraperBot


async def scrape_articulos():
    """
    EJEMPLO: Extrae una lista de artículos de un sitio web
    Personaliza los selectores según tu sitio objetivo
    """
    bot = ScraperBot(config={'headless': True, 'timeout': 30000})
    
    try:
        await bot.init()
        
        # Navegar al sitio
        await bot.navigate_to("https://example.com/articulos")
        
        # Esperar a que carguen los artículos
        await bot.wait_for_element(".articulo")
        
        # Extraer múltiples artículos
        await bot.extract_multiple_items(
            ".articulo",  # Selector del contenedor
            {
                "titulo": ".titulo",
                "autor": ".autor",
                "fecha": ".fecha",
                "resumen": ".resumen",
                "enlace": "a"
            }
        )
        
        # Guardar datos
        await bot.save_data("articulos.json")
        
        datos = bot.get_data()
        print(f"\n📊 Se extrajeron {len(datos)} artículos\n")
        
        if len(datos) > 0:
            print("Primeros 3 artículos:")
            import json
            print(json.dumps(datos[:3], indent=2, ensure_ascii=False))
        
    except Exception as error:
        print(f"❌ Error: {str(error)}")
    finally:
        await bot.close()


async def scrape_con_busqueda():
    """
    EJEMPLO: Simula búsqueda y extracción de resultados
    """
    bot = ScraperBot(config={'headless': False})
    
    try:
        await bot.init()
        
        # Navegar a la página
        await bot.navigate_to("https://example.com/search")
        
        # Rellenar formulario de búsqueda
        await bot.fill_input('input[name="q"]', 'playwright')
        
        # Hacer clic en buscar
        await bot.click('button[type="submit"]')
        
        # Esperar resultados
        await bot.wait_for_element(".resultado")
        
        # Extraer resultados
        await bot.extract_multiple_items(
            ".resultado",
            {
                "titulo": ".titulo",
                "descripcion": ".descripcion",
                "enlace": "a"
            }
        )
        
        await bot.save_data("resultados_busqueda.json")
        await bot.take_screenshot("resultados.png")
        
    except Exception as error:
        print(f"❌ Error: {str(error)}")
    finally:
        await bot.close()


async def scrape_con_paginacion():
    """
    EJEMPLO: Paginar a través de múltiples páginas
    """
    bot = ScraperBot(config={'headless': True})
    
    try:
        await bot.init()
        
        paginas = 3
        
        for i in range(1, paginas + 1):
            print(f"\n📄 Extrayendo página {i}...\n")
            
            await bot.navigate_to(f"https://example.com/items?page={i}")
            await bot.wait_for_element(".item")
            
            await bot.extract_multiple_items(
                ".item",
                {
                    "nombre": ".nombre",
                    "precio": ".precio",
                    "stock": ".stock"
                }
            )
            
            # Respetar el servidor
            await bot.delay(1000)
        
        await bot.save_data("items_paginado.json")
        
        datos = bot.get_data()
        print(f"\n✅ Total de items extraídos: {len(datos)}")
        
    except Exception as error:
        print(f"❌ Error: {str(error)}")
    finally:
        await bot.close()


async def scrape_con_scroll():
    """
    EJEMPLO: Scraping con scroll infinito
    """
    bot = ScraperBot(config={'headless': True})
    
    try:
        await bot.init()
        
        await bot.navigate_to("https://example.com/infinite-scroll")
        
        # Scroll múltiples veces para cargar más contenido
        for i in range(5):
            print(f"\n📜 Scroll {i + 1}...")
            await bot.scroll_to_bottom()
            await bot.delay(2000)  # Esperar a que cargue
        
        # Extraer todos los items
        await bot.extract_multiple_items(
            ".item",
            {
                "titulo": ".titulo",
                "imagen": "img",
                "descripcion": ".desc"
            }
        )
        
        await bot.save_data("scroll_items.json")
        
        datos = bot.get_data()
        print(f"\n✅ Total de items con scroll: {len(datos)}")
        
    except Exception as error:
        print(f"❌ Error: {str(error)}")
    finally:
        await bot.close()


# Diccionario de ejemplos disponibles
ejemplos = {
    "articulos": scrape_articulos,
    "busqueda": scrape_con_busqueda,
    "paginacion": scrape_con_paginacion,
    "scroll": scrape_con_scroll
}


async def main():
    """Ejecutar el ejemplo seleccionado"""
    ejemplo = sys.argv[1] if len(sys.argv) > 1 else "articulos"
    
    if ejemplo in ejemplos:
        print(f"\n🤖 Ejecutando ejemplo: {ejemplo}\n")
        await ejemplos[ejemplo]()
    else:
        print("❌ Ejemplo no encontrado. Opciones disponibles:")
        for ex in ejemplos.keys():
            print(f"  - {ex}")
        print(f"\nUso: python -m src.ejemplos [nombre_ejemplo]")


if __name__ == "__main__":
    asyncio.run(main())
