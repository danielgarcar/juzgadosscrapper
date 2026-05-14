import asyncio
import json
from src.scraper_bot import ScraperBot


# Diccionario de provincias con sus códigos
PROVINCIAS = {
    "01": "Álava",
    "02": "Albacete",
    "03": "Alicante",
    "04": "Almería",
    "05": "Ávila",
    "06": "Badajoz",
    "07": "Baleares",
    "08": "Barcelona",
    "09": "Burgos",
    "10": "Cáceres",
    "11": "Cádiz",
    "12": "Castellón",
    "13": "Ciudad Real",
    "14": "Córdoba",
    "15": "A Coruña",
    "16": "Cuenca",
    "17": "Gerona",
    "18": "Granada",
    "19": "Guadalajara",
    "20": "Guipúzcoa",
    "21": "Huelva",
    "22": "Huesca",
    "23": "Jaén",
    "24": "León",
    "25": "Lérida",
    "26": "La Rioja",
    "27": "Lugo",
    "28": "Madrid",
    "29": "Málaga",
    "30": "Murcia",
    "31": "Navarra",
    "32": "Ourense",
    "33": "Asturias",
    "34": "Palencia",
    "35": "Las Palmas",
    "36": "Pontevedra",
    "37": "Salamanca",
    "38": "Santa Cruz de Tenerife",
    "39": "Santander",
    "40": "Segovia",
    "41": "Sevilla",
    "42": "Soria",
    "43": "Tarragona",
    "44": "Teruel",
    "45": "Toledo",
    "46": "Valencia",
    "47": "Valladolid",
    "48": "Vizcaya",
    "49": "Zamora",
    "50": "Zaragoza"
}


async def scrape_juzgados_provincia(codigo_provincia: str = "15"):
    """
    Scrapeea los juzgados de una provincia específica del Poder Judicial Español
    
    Args:
        codigo_provincia (str): Código de la provincia (ej: "15" para A Coruña)
    """
    
    provincia_nombre = PROVINCIAS.get(codigo_provincia, "Desconocida")
    
    print(f"\n🏛️  Extrayendo juzgados de: {provincia_nombre} (Código: {codigo_provincia})\n")
    
    bot = ScraperBot(config={'headless': False, 'timeout': 30000})
    
    try:
        await bot.init()
        
        # Construir URL con el código de provincia
        url = f"https://www.poderjudicial.es/cgpj/es/Servicios/ch.Directorio.formato3/?provincia={codigo_provincia}"
        
        print(f"📍 URL: {url}\n")
        
        # Navegar
        await bot.navigate_to(url)
        
        # Esperar a que cargue algo
        await bot.wait_for_element("body", 10000)
        
        # Esperar a que se cargue el contenido
        await bot.delay(3000)
        
        # Tomar captura inicial
        await bot.take_screenshot(f"juzgados_{codigo_provincia}_inicial.png")
        
        # Intentar extraer usando varios selectores posibles
        print("🔍 Buscando elementos en la página...\n")
        
        # Intentar con tablas
        await bot.extract_multiple_items(
            "tr, .row, [class*='juzgado'], [class*='item']",
            {
                "nombre": "td, .name, .titulo, h3, [class*='name']",
                "tipo": "td, .type, .tipo, [class*='type']",
                "ubicacion": "td, .location, .ubicacion, [class*='location']",
                "direccion": "td, .address, .direccion, [class*='address']",
                "telefono": "td, .phone, .telefono, [class*='phone']",
                "email": "td, .email, a[href*='mailto'], [class*='email']",
                "web": "a[href*='http'], [class*='web']"
            }
        )
        
        datos = bot.get_data()
        
        # Filtrar datos vacíos
        datos_filtrados = [d for d in datos if any(d.values())]
        
        if len(datos_filtrados) > 0:
            # Guardar datos
            filename = f"juzgados_{codigo_provincia}_{provincia_nombre.replace(' ', '_')}.json"
            
            # Guardar con información adicional
            resultado = {
                "provincia": provincia_nombre,
                "codigo": codigo_provincia,
                "total_juzgados": len(datos_filtrados),
                "juzgados": datos_filtrados
            }
            
            # Guardar manualmente para incluir metadatos
            from pathlib import Path
            output_dir = Path("output")
            output_dir.mkdir(exist_ok=True)
            
            with open(output_dir / filename, 'w', encoding='utf-8') as f:
                json.dump(resultado, f, indent=2, ensure_ascii=False)
            
            print(f"\n✅ Se extrajeron {len(datos_filtrados)} juzgados")
            print(f"💾 Datos guardados en: output/{filename}\n")
            
            # Mostrar primeros registros
            print("📋 Primeros 3 juzgados encontrados:")
            print(json.dumps(datos_filtrados[:3], indent=2, ensure_ascii=False))
        else:
            print("⚠️ No se encontraron juzgados. Verifica la estructura HTML de la página.")
            print("📸 Se guardó una captura para inspeccionar: output/juzgados_" + codigo_provincia + "_inicial.png")
        
        # Tomar captura final
        await bot.take_screenshot(f"juzgados_{codigo_provincia}_final.png")
        
    except Exception as error:
        print(f"❌ Error: {str(error)}")
    finally:
        await bot.close()


async def scrape_todas_provincias():
    """Scrapeea juzgados de todas las provincias"""
    
    print("\n🏛️  EXTRAYENDO JUZGADOS DE TODAS LAS PROVINCIAS\n")
    print(f"Total de provincias: {len(PROVINCIAS)}\n")
    
    resultados_totales = {
        "fechaExtraccion": str(__import__('datetime').datetime.now()),
        "totalProvincias": len(PROVINCIAS),
        "provincias": []
    }
    
    for codigo, provincia in PROVINCIAS.items():
        print(f"[{codigo}/50] Extrayendo: {provincia}...")
        
        bot = ScraperBot(config={'headless': True, 'timeout': 20000})
        
        try:
            await bot.init()
            
            url = f"https://www.poderjudicial.es/cgpj/es/Servicios/ch.Directorio.formato3/?provincia={codigo}"
            await bot.navigate_to(url)
            await bot.wait_for_element("body")
            await bot.delay(1000)
            
            await bot.extract_multiple_items(
                "tr, .row, [class*='juzgado']",
                {
                    "nombre": "td, .name, h3",
                    "direccion": "td, .address"
                }
            )
            
            datos = [d for d in bot.get_data() if any(d.values())]
            
            resultados_totales["provincias"].append({
                "codigo": codigo,
                "nombre": provincia,
                "cantidad": len(datos),
                "juzgados": datos
            })
            
            print(f"✅ {len(datos)} juzgados encontrados\n")
            
        except Exception as error:
            resultado_totales["provincias"].append({
                "codigo": codigo,
                "nombre": provincia,
                "error": str(error)
            })
            print(f"❌ Error: {str(error)}\n")
        finally:
            await bot.close()
            await asyncio.sleep(500)  # Respetar servidor
    
    # Guardar resultados totales
    with open("output/juzgados_todas_provincias.json", 'w', encoding='utf-8') as f:
        json.dump(resultados_totales, f, indent=2, ensure_ascii=False)
    
    print("\n✅ Extracción completada")
    print(f"📊 Datos guardados en: output/juzgados_todas_provincias.json")


async def main():
    """Ejecutar scraping del Poder Judicial"""
    
    import sys
    
    if len(sys.argv) > 1:
        opcion = sys.argv[1]
        
        if opcion == "todas":
            await scrape_todas_provincias()
        elif opcion.isdigit():
            await scrape_juzgados_provincia(opcion)
        else:
            print(f"❌ Opción desconocida: {opcion}")
            print("\nUso:")
            print("  python -m src.poder_judicial 15       - Extraer provincia 15 (A Coruña)")
            print("  python -m src.poder_judicial todas     - Extraer todas las provincias")
    else:
        # Por defecto, extrae la provincia 15 (A Coruña)
        await scrape_juzgados_provincia("15")


if __name__ == "__main__":
    asyncio.run(main())
