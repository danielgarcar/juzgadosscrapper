# ============================================================================
# BOT DE EXTRACCIÓN DE DATOS - SCRAPER JDOS
# ============================================================================
# Este script automatiza la extracción de datos de sitios web utilizando
# Playwright. Soporta paginación automática y exportación en Excel.
# ============================================================================

# PASO 1: Importar librerías necesarias
# ============================================================================
import asyncio          # Para operaciones asincrónicas
import os              # Para acceder a variables de entorno
import re              # Para expresiones regulares (limpiar nombres)
import time            # Para calcular tiempos y ETA
from datetime import datetime  # Para agregar timestamp a archivos
from typing import Dict, List, Optional  # Para type hints
from dotenv import load_dotenv  # Para cargar variables de entorno desde .env
from src.scraper_bot import ScraperBot  # Clase principal del bot
from urllib.parse import urlparse  # Para parsear y validar URLs
from rich.console import Console  # Para output formateado
from rich.table import Table  # Para tablas dinámicas
from rich.live import Live  # Para actualizaciones en tiempo real
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from rich.layout import Layout  # Para layouts complejos
from rich import box  # Para estilos de bordes

# PASO 2: Cargar variables de entorno
# ============================================================================
# Lee el archivo .env (si existe) para obtener configuraciones sensibles
load_dotenv()


# PASO 2B: Mapeo de códigos de provincia a nombres
# ============================================================================
# Este diccionario mapea los códigos de provincia de la URL con sus nombres
PROVINCIAS_MAP = {
    '01': 'Araba', '02': 'Albacete', '03': 'Alicante', '04': 'Almeria',
    '05': 'Avila', '06': 'Badajoz', '07': 'Illes_Balears', '08': 'Barcelona',
    '09': 'Burgos', '10': 'Caceres', '11': 'Cadiz', '12': 'Castellon',
    '13': 'Ciudad_Real', '14': 'Cordoba', '15': 'A_Coruna', '16': 'Cuenca',
    '17': 'Girona', '18': 'Granada', '19': 'Guadalajara', '20': 'Gipuzkoa',
    '21': 'Huelva', '22': 'Huesca', '23': 'Jaen', '24': 'Leon',
    '25': 'Lleida', '26': 'La_Rioja', '27': 'Lugo', '28': 'Madrid',
    '29': 'Malaga', '30': 'Murcia', '31': 'Navarra', '32': 'Ourense',
    '33': 'Asturias', '34': 'Palencia', '35': 'Las_Palmas', '36': 'Pontevedra',
    '37': 'Salamanca', '38': 'Santa_Cruz_de_Tenerife', '40': 'Segovia',
    '41': 'Sevilla', '42': 'Soria', '43': 'Tarragona', '44': 'Teruel',
    '45': 'Toledo', '46': 'Valencia', '47': 'Valladolid', '48': 'Bizkaia',
    '49': 'Zamora', '50': 'Zaragoza', '51': 'Ceuta', '52': 'Melilla', '39': 'Cantabria'
}


# PASO 2C: Clase para seguimiento de progreso en tiempo real
# ============================================================================
class ProgressTracker:
    """
    Gestiona el progreso de múltiples provincias en tiempo real.
    Mantiene estado de cada provincia y genera tabla actualizada.
    """
    
    def __init__(self):
        self.provincias = {}
        self.console = Console()
        self.inicio_global = time.time()
    
    def agregar_provincia(self, codigo: str, nombre: str):
        """Inicializa el tracking de una provincia"""
        self.provincias[codigo] = {
            'nombre': nombre,
            'estado': '⏳ Iniciando',
            'paginas_total': 0,
            'paginas_procesadas': 0,
            'registros': 0,
            'inicio': None,
            'fin': None
        }
    
    def actualizar(self, codigo: str, **kwargs):
        """Actualiza el estado de una provincia"""
        if codigo in self.provincias:
            self.provincias[codigo].update(kwargs)
    
    def iniciar_provincia(self, codigo: str):
        """Marca el inicio de procesamiento de una provincia"""
        self.provincias[codigo]['inicio'] = time.time()
        self.provincias[codigo]['estado'] = '🔄 Procesando'
    
    def completar_provincia(self, codigo: str, exito: bool = True):
        """Marca una provincia como completada"""
        self.provincias[codigo]['fin'] = time.time()
        self.provincias[codigo]['estado'] = '✅ Completado' if exito else '❌ Error'
    
    def calcular_eta(self, codigo: str) -> str:
        """Calcula el tiempo estimado de finalización"""
        prov = self.provincias[codigo]
        
        if prov['estado'] == '✅ Completado' or prov['estado'] == '❌ Error':
            tiempo_total = prov['fin'] - prov['inicio']
            return f"{tiempo_total:.1f}s"
        
        if not prov['inicio'] or prov['paginas_total'] == 0:
            return "Calculando..."
        
        if prov['paginas_procesadas'] == 0:
            return "Calculando..."
        
        tiempo_transcurrido = time.time() - prov['inicio']
        tiempo_por_pagina = tiempo_transcurrido / prov['paginas_procesadas']
        paginas_restantes = prov['paginas_total'] - prov['paginas_procesadas']
        eta_segundos = tiempo_por_pagina * paginas_restantes
        
        if eta_segundos < 60:
            return f"~{eta_segundos:.0f}s"
        else:
            minutos = eta_segundos / 60
            return f"~{minutos:.1f}m"
    
    def generar_tabla(self) -> Table:
        """Genera la tabla de progreso actualizada"""
        tabla = Table(
            title="📊 PROGRESO DE EXTRACCIÓN EN TIEMPO REAL",
            box=box.DOUBLE_EDGE,
            show_header=True,
            header_style="bold cyan"
        )
        
        tabla.add_column("Código", style="yellow", width=6)
        tabla.add_column("Provincia", style="white", width=20)
        tabla.add_column("Estado", style="white", width=15)
        tabla.add_column("Pág. Total", justify="right", style="cyan", width=10)
        tabla.add_column("Pág. Proc.", justify="right", style="green", width=10)
        tabla.add_column("Registros", justify="right", style="magenta", width=10)
        tabla.add_column("ETA", justify="right", style="blue", width=12)
        
        for codigo, datos in sorted(self.provincias.items()):
            progreso_pag = f"{datos['paginas_procesadas']}/{datos['paginas_total']}" if datos['paginas_total'] > 0 else "-"
            eta = self.calcular_eta(codigo)
            
            tabla.add_row(
                codigo,
                datos['nombre'][:20],
                datos['estado'],
                str(datos['paginas_total']) if datos['paginas_total'] > 0 else "-",
                progreso_pag,
                str(datos['registros']),
                eta
            )
        
        return tabla
    
    def get_resumen(self) -> str:
        """Genera un resumen del progreso total"""
        total = len(self.provincias)
        completadas = sum(1 for p in self.provincias.values() if p['estado'] in ['✅ Completado', '❌ Error'])
        registros_totales = sum(p['registros'] for p in self.provincias.values())
        
        tiempo_total = time.time() - self.inicio_global
        minutos = int(tiempo_total // 60)
        segundos = int(tiempo_total % 60)
        
        return f"\n📈 [bold]Resumen:[/bold] {completadas}/{total} provincias | {registros_totales} registros | Tiempo: {minutos}m {segundos}s\n"


def obtener_provincia_de_codigo(codigo: str) -> str:
    """
    Convierte un código de provincia a su nombre descriptivo.
    
    Ejemplo:
        Input: '15'
        Output: 'A_Coruna'
    
    Args:
        codigo (str): Código de provincia (01-52)
    
    Returns:
        str: Nombre de la provincia, o el código si no encuentra coincidencia
    """
    return PROVINCIAS_MAP.get(codigo, codigo)


def mostrar_banner():
    """
    Muestra el banner ASCII de bienvenida del programa.
    """
    banner = """
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║           🏛️  BOT DE EXTRACCIÓN - PODER JUDICIAL ESPAÑOL 🏛️                ║
║                                                                              ║
║          Sistema automatizado para extracción de datos judiciales          ║
║             Scraping paralelo • Excel • Múltiples provincias                ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """
    print(banner)


def mostrar_menu_inicio():
    """
    Muestra el menú de opciones inicial.
    """
    print("\n┌─ OPCIONES DISPONIBLES ─────────────────────────────────────────────────────┐")
    print("│                                                                              │")
    print("│  1️⃣  Seleccionar provincias por código (ej: 15, 28, 41)                    │")
    print("│      → Carga URLs automáticamente del portal de Poder Judicial            │")
    print("│                                                                              │")
    print("│  2️⃣  Ingresar URLs personalizadas                                          │")
    print("│      → Proporciona tus propias URLs para scraping                          │")
    print("│                                                                              │")
    print("│  Máximo: 25 provincias/URLs simultáneamente                                │")
    print("│                                                                              │")
    print("└──────────────────────────────────────────────────────────────────────────────┘")


# PASO 3: Definir función para generar nombre de archivo
# ============================================================================
def generar_nombre_archivo(url: str, provincia: str = None) -> str:
    """
    Genera un nombre de archivo XLSX válido basado en la URL y provincia.
    
    Si se proporciona la provincia, se usa como parte del nombre.
    Si no, intenta extraerla de los parámetros de la URL usando el mapeo PROVINCIAS_MAP.
    
    Ejemplo:
        Input: 'https://www.poderjudicial.es/cgpj/es/...?provincia=15', 'A Coruña'
        Output: 'poderjudicial_es_A_Coruna_20260211_145927.xlsx'
    
    Args:
        url (str): URL para analizar
        provincia (str): Nombre de la provincia (opcional)
    
    Returns:
        str: Nombre de archivo válido con extensión .xlsx
    """
    try:
        # Parsear la URL para obtener sus componentes
        parsed_url = urlparse(url)
        
        # Extraer el nombre del dominio (sin 'www.')
        domain = parsed_url.netloc.replace('www.', '')
        
        # Usar la provincia proporcionada, o intentar extraerla de la URL
        params = []
        if provincia:
            # Limpiar y normalizar el nombre de la provincia
            provincia_limpia = provincia.strip()
            # Reemplazar espacios y caracteres especiales
            provincia_limpia = re.sub(r'[^\w\s-]', '', provincia_limpia)  # Remover acentos y especiales
            provincia_limpia = provincia_limpia.replace(' ', '_')
            params.append(provincia_limpia)
        else:
            # Fallback: si no hay provincia, intentar extraerla de la URL
            if 'provincia' in parsed_url.query:
                # Extraer el código de provincia (01-52)
                codigo_provincia = parsed_url.query.split('provincia=')[1].split('&')[0]
                # Usar el mapeo para obtener el nombre descriptivo
                provincia_nombre = obtener_provincia_de_codigo(codigo_provincia)
                params.append(provincia_nombre)
        
        # Crear marca de tiempo para evitar sobrescrituras
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Combinar todos los elementos del nombre
        param_str = '_'.join(params) if params else 'datos'
        filename = f"{domain.replace('.', '_')}_{param_str}_{timestamp}.xlsx"
        
        # Limpiar caracteres inválidos para nombres de archivo
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        
        return filename
    except Exception as e:
        # Si hay error, usar nombre por defecto con timestamp
        print(f"⚠️ Error al generar nombre: {str(e)}. Usando nombre por defecto.")
        return f"datos_extraidos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"


# PASO 4: Definir función para solicitar URL al usuario
# ============================================================================
def seleccionar_provincia():
    """
    Muestra un menú con todas las provincias españolas permitiendo
    que el usuario seleccione una o múltiples provincias (hasta 5) a la vez.
    
    Soporta múltiples formatos de entrada:
        - Un código: "15" → A Coruña
        - Múltiples códigos: "15,02,28" → A Coruña, Albacete, Madrid
        - Rango: "15-20" → Provincias del 15 al 20
    
    Ejemplo de URLs generadas:
        - https://www.poderjudicial.es/cgpj/es/Servicios/Directorio/ch.Directorio-de-Organos-Judiciales.formato3/?provincia=15
        - https://www.poderjudicial.es/cgpj/es/Servicios/Directorio/ch.Directorio-de-Organos-Judiciales.formato3/?provincia=02
    
    Returns:
        List[tuple]: Lista de tuplas (codigo, url, provincia_nombre)
    """
    print("\n" + "="*70)
    print("🏛️ SELECCIONAR PROVINCIA(S) - PODER JUDICIAL ESPAÑOL")
    print("="*70)
    print("\nProvincías disponibles:\n")
    
    # Mostrar todas las provincias con sus códigos
    provincias_list = sorted(PROVINCIAS_MAP.items())
    for idx, (codigo, nombre) in enumerate(provincias_list, 1):
        # Mostrar en columnas de 2
        print(f"  {codigo}: {nombre:<25}", end="")
        if idx % 2 == 0:
            print()  # Nueva línea cada 2 columnas
    
    if len(provincias_list) % 2 != 0:
        print()  # Nueva línea si hay número impar
    
    print("\n" + "-"*70)
    print("\n📌 Puedes seleccionar:")
    print("  • Un código: 15")
    print("  • Múltiples códigos: 15,02,28")
    print("  • Rango de códigos: 15-20")
    print("  • Combinación: 15,02,18-20\n")
    print("⚠️ Máximo 25 provincias a la vez (25 ventanas)\n")
    
    # Solicitar selección
    while True:
        try:
            entrada = input("📝 Ingresa los códigos de provincia(s): ").strip()
            
            # Procesar la entrada
            codigos = set()
            partes = entrada.split(',')
            
            for parte in partes:
                parte = parte.strip()
                
                # Verificar si es un rango (ej: 15-20)
                if '-' in parte:
                    inicio, fin = parte.split('-')
                    inicio = inicio.strip().zfill(2)
                    fin = fin.strip().zfill(2)
                    
                    # Generar códigos en el rango
                    inicio_int = int(inicio)
                    fin_int = int(fin)
                    for i in range(inicio_int, fin_int + 1):
                        codigo = str(i).zfill(2)
                        if codigo in PROVINCIAS_MAP:
                            codigos.add(codigo)
                else:
                    # Código individual
                    codigo = parte.zfill(2)
                    if codigo not in PROVINCIAS_MAP:
                        print(f"❌ Error: Código '{codigo}' inválido.\n")
                        continue
                    codigos.add(codigo)
            
            # Validar límite de 25 provincias
            if len(codigos) > 25:
                print(f"❌ Error: Seleccionaste {len(codigos)} provincias. Máximo 25.\n")
                continue
            
            if not codigos:
                print("❌ Error: No se seleccionó ninguna provincia válida.\n")
                continue
            
            # Construir lista de URLs y nombres
            urls_provincias = []
            for codigo in sorted(codigos):
                url = f"https://www.poderjudicial.es/cgpj/es/Servicios/Directorio/ch.Directorio-de-Organos-Judiciales.formato3/?provincia={codigo}"
                provincia_nombre = PROVINCIAS_MAP[codigo]
                urls_provincias.append((codigo, url, provincia_nombre))
            
            # Mostrar resumen
            print(f"\n✅ Provincias seleccionadas ({len(urls_provincias)}):")
            for codigo, _, nombre in urls_provincias:
                print(f"   • {codigo}: {nombre}")
            print()
            
            return urls_provincias
        except Exception as e:
            print(f"❌ Error: {str(e)}. Intenta de nuevo.\n")


def solicitar_url():
    """
    Solicita la URL al usuario en la consola con validación.
    Ofrece dos opciones:
        1. Seleccionar una o múltiples provincias (hasta 5) de una lista
        2. Ingresar URL(s) personalizada(s)
    
    Returns:
        List[tuple]: Lista de tuplas (codigo, url, provincia_nombre)
    """
    # Mostrar encabezado de bienvenida
    print("\n" + "="*60)
    print("🔗 BOT DE EXTRACCIÓN DE DATOS - SCRAPER JDOS")
    print("="*60)
    print("\n¿Cómo deseas proceder?\n")
    print("  1) Seleccionar una o varias provincias de la lista")
    print("  2) Ingresar URL(s) personalizada(s)\n")
    
    # Solicitar opción
    while True:
        opcion = input("📝 Selecciona una opción (1 o 2): ").strip()
        
        if opcion == '1':
            return seleccionar_provincia()
        elif opcion == '2':
            print("\n⚠️ Importante: Ingresa las URL(s) completa(s)")
            print("     (incluyendo http:// o https://)")
            print("     Separadas por comas si son múltiples\n")
            print("⚠️ Máximo 25 URLs a la vez (25 ventanas)\n")

            # Solicitar URL personalizada
            while True:
                entrada = input("📝 Ingresa la(s) URL: ").strip()
                urls_lista = [url.strip() for url in entrada.split(',')]

                if len(urls_lista) > 25:
                    print(f"❌ Error: Ingresaste {len(urls_lista)} URLs. Máximo 25.\n")
                    continue
                
                urls_provincias = []
                validas = True
                
                for url in urls_lista:
                    # Validación 1: URL no puede estar vacía
                    if not url:
                        print("❌ Error: La URL no puede estar vacía.\n")
                        validas = False
                        break
                    
                    # Validación 2 y 3: Validar estructura de URL
                    try:
                        resultado = urlparse(url)
                        # Verificar que tenga protocolo (scheme) y dominio (netloc)
                        if not resultado.scheme or not resultado.netloc:
                            print(f"❌ Error: La URL '{url}' no es válida.\n")
                            validas = False
                            break
                        
                        # Extraer código de provincia si existe
                        if 'provincia=' in url:
                            codigo = url.split('provincia=')[1].split('&')[0]
                            provincia_nombre = PROVINCIAS_MAP.get(codigo, 'Desconocida')
                        else:
                            codigo = 'custom'
                            provincia_nombre = 'Personalizada'
                        
                        urls_provincias.append((codigo, url, provincia_nombre))
                    except Exception as e:
                        print(f"❌ Error: {str(e)}.\n")
                        validas = False
                        break
                
                if validas:
                    print(f"\n✅ URL(s) válida(s) ({len(urls_provincias)}):")
                    for codigo, _, nombre in urls_provincias:
                        print(f"   • {nombre}")
                    print()
                    return urls_provincias
        else:
            print("❌ Error: Opción inválida. Ingresa 1 o 2.\n")


# PASO 5: Definir función principal asincrónica
# ============================================================================
async def procesar_provincia(bot_config: Dict, codigo: str, url: str, provincia_nombre: str, progress_tracker: Optional[ProgressTracker] = None) -> tuple:
    """
    Procesa una provincia individual: navega, extrae datos, guarda Excel y retorna resultados.
    
    Args:
        bot_config (dict): Configuración del bot
        codigo (str): Código de provincia
        url (str): URL a procesar
        provincia_nombre (str): Nombre descriptivo de la provincia
        progress_tracker (ProgressTracker): Tracker para actualizar progreso en tiempo real
    
    Returns:
        tuple: (codigo, provincia_nombre, total_registros, archivo_guardado)
    """
    # Crear instancia del bot para esta provincia
    bot = ScraperBot(config=bot_config)
    datos = []
    archivo_guardado = None
    
    if progress_tracker:
        progress_tracker.iniciar_provincia(codigo)
    
    try:
        # FASE 1: Inicializar navegador
        # ================================================================
        await bot.init()
        if progress_tracker:
            progress_tracker.actualizar(codigo, estado='🌐 Navegando')
        
        # FASE 2: Navegar a la URL
        # ================================================================
        await bot.navigate_to(url)
        
        # FASE 3: Esperar carga de contenido
        # ================================================================
        try:
            await bot.wait_for_element("tr[role='row']", 10000)
        except:
            pass
        
        await bot.get_page_title()
        await bot.delay(2000)
        
        # FASE 4: Extraer información de la página
        # ================================================================
        page_info = await bot.get_page_info()
        
        # FASE 5: Iniciar paginación y extracción
        # ================================================================
        total_pages = await bot.get_total_pages()
        page_count = 0
        
        if progress_tracker:
            progress_tracker.actualizar(codigo, paginas_total=total_pages if total_pages > 0 else 1, estado='📄 Extrayendo')
        
        while True:
            page_count += 1
            
            try:
                await bot.wait_for_element("tr[role='row']", 5000)
            except:
                await bot.delay(2000)
            
            # Extraer datos
            items_antes = len(bot.get_data())
            await bot.extract_multiple_items(
                "tr[role='row']",
                {
                    "municipio": "th[data-cabecera='Municipio'] span",
                    "juzgado": "td[data-cabecera='Juzgado'] a",
                    "telefono": "td[data-cabecera='Teléfono/s'] span",
                    "direccion": "td[data-cabecera='Dirección'] span",
                    "codigo_postal": "td[data-cabecera='Código Postal'] span"
                }
            )
            items_despues = len(bot.get_data())
            
            # Actualizar progreso
            if progress_tracker:
                progress_tracker.actualizar(
                    codigo,
                    paginas_procesadas=page_count,
                    registros=items_despues
                )
            
            # Buscar siguiente página
            try:
                next_button = await bot.page.query_selector("a[rel='next']")
                if not next_button:
                    break
                
                # Verificar si el botón está deshabilitado
                is_disabled = await next_button.get_attribute("aria-disabled")
                if is_disabled == "true":
                    break
                
                # Cerrar modal de cookies antes de hacer clic
                await bot.close_cookie_modal()
                
                # Hacer clic en siguiente con manejo robusto
                try:
                    await bot.page.click("a[rel='next']", timeout=5000)
                except:
                    # Si falla, intentar con force=True
                    await bot.page.click("a[rel='next']", force=True, timeout=5000)
                
                await bot.delay(3000)  # Esperar carga de nueva página
                
                # Cerrar modal de cookies después del clic (puede aparecer de nuevo)
                await bot.close_cookie_modal()
                
            except Exception as e:
                break
        
        # Obtener datos
        datos = bot.get_data()
        
        if progress_tracker:
            progress_tracker.actualizar(codigo, estado='💾 Guardando')
        
        # FASE 6: Guardar Excel para esta provincia
        # ================================================================
        if len(datos) > 0:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename_xlsx = f"poderjudicial_es_{codigo}_{provincia_nombre}_{timestamp}.xlsx"
            
            # Guardar datos
            await bot.save_data_csv(filename_xlsx)
            archivo_guardado = filename_xlsx
        
        if progress_tracker:
            progress_tracker.completar_provincia(codigo, exito=True)
        
    except Exception as error:
        if progress_tracker:
            progress_tracker.completar_provincia(codigo, exito=False)
    finally:
        await bot.close()
    
    return (codigo, provincia_nombre, len(datos), archivo_guardado)


def mostrar_ui_resumen(resultados: List[tuple]):
    """
    Muestra un resumen visual detallado de los resultados con tabla formatada.
    
    Args:
        resultados (List[tuple]): Lista de tuplas (codigo, provincia, total, archivo)
    """
    print("\n╔══════════════════════════════════════════════════════════════════════════════╗")
    print("║                        ✅ EXTRACCIÓN COMPLETADA                              ║")
    print("╚══════════════════════════════════════════════════════════════════════════════╝\n")
    
    total_registros = 0
    archivos_generados = 0
    provincias_exitosas = 0
    provincias_fallidas = 0
    
    # Encabezado de tabla
    print("┌────┬───────────────────────────────┬──────────┬─────────────────────────┐")
    print("│ Cd │ Provincia                     │ Registros│ Estado                  │")
    print("├────┼───────────────────────────────┼──────────┼─────────────────────────┤")
    
    # Filas de datos
    for codigo, provincia, total, archivo in resultados:
        if archivo:
            archivos_generados += 1
            total_registros += total
            provincias_exitosas += 1
            estado = "✅ Guardado"
            total_str = f"{total:>8}"
        else:
            provincias_fallidas += 1
            estado = "❌ Error"
            total_str = f"      0"
        
        # Limitar nombre de provincia a 29 caracteres
        prov_corta = provincia[:29].ljust(29)
        print(f"│{codigo:>3} │ {prov_corta} │ {total_str} │ {estado:<23} │")
    
    print("└────┴───────────────────────────────┴──────────┴─────────────────────────┘\n")
    
    # Estadísticas
    print("📊 ESTADÍSTICAS FINALES:")
    print("┌────────────────────────────────────────────────────────────────────────────┐")
    print(f"│  • Provincias procesadas:          {len(resultados):>4}                         │")
    print(f"│  • Exitosas:                       {provincias_exitosas:>4}  ✅                      │")
    print(f"│  • Con errores:                    {provincias_fallidas:>4}  ❌                      │")
    print(f"│  • Archivos Excel generados:       {archivos_generados:>4}                         │")
    print(f"│  • Total de registros extraídos:   {total_registros:>4}                         │")
    print(f"│  • Ubicación de archivos:          output/                       │")
    print("└────────────────────────────────────────────────────────────────────────────┘\n")
    
    # Resumen de archivos generados
    if archivos_generados > 0:
        print("📁 ARCHIVOS GENERADOS:")
        for i, (codigo, provincia, total, archivo) in enumerate(resultados, 1):
            if archivo:
                print(f"   {i}. {archivo} ({total} registros)")
    
    print()


async def main():
    """
    Función principal que orquesta todo el proceso de scraping.
    
    FASES:
        1. SELECCIÓN: Solicita provincias/URLs al usuario
        2. PREPARACIÓN: Configura los navegadores
        3. EXTRACCIÓN: Procesa múltiples provincias en paralelo
        4. CONSOLIDACIÓN: Agrupa resultados
        5. FINALIZACIÓN: Genera reportes
    """
    
    console = Console()
    
    # FASE 1: SELECCIÓN
    # ================================================================
    console.print("\n" + "="*80, style="bold cyan")
    console.print("FASE 1: SELECCIÓN DE PROVINCIAS", style="bold yellow")
    console.print("="*80, style="bold cyan")
    
    urls_provincias = solicitar_url()
    
    # FASE 2: PREPARACIÓN
    # ================================================================
    console.print("\n" + "="*80, style="bold cyan")
    console.print("FASE 2: PREPARACIÓN DE NAVEGADORES", style="bold yellow")
    console.print("="*80, style="bold cyan")
    
    bot_config = {
        'headless': os.getenv('HEADLESS', 'false').lower() == 'true',
        'timeout': int(os.getenv('TIMEOUT', 30000))
    }
    
    console.print(f"\n✓ Configuración del bot lista", style="green")
    console.print(f"✓ Provincias a procesar: {len(urls_provincias)}", style="green")
    console.print(f"✓ Modo ejecución: Paralela ({min(len(urls_provincias), 25)} ventanas simultáneas)\n", style="green")
    
    try:
        # FASE 3: EXTRACCIÓN CON TABLA EN TIEMPO REAL
        # ================================================================
        console.print("="*80, style="bold cyan")
        console.print("FASE 3: EXTRACCIÓN DE DATOS EN PARALELO", style="bold yellow")
        console.print("="*80 + "\n", style="bold cyan")
        
        # Crear ProgressTracker
        progress_tracker = ProgressTracker()
        
        # Inicializar tracking para cada provincia
        for codigo, url, nombre in urls_provincias:
            progress_tracker.agregar_provincia(codigo, nombre)
        
        # Función auxiliar para actualizar la tabla en tiempo real
        async def ejecutar_con_progreso():
            # Crear tareas para cada provincia
            tareas = [
                procesar_provincia(bot_config, codigo, url, nombre, progress_tracker)
                for codigo, url, nombre in urls_provincias
            ]
            
            # Ejecutar en paralelo
            return await asyncio.gather(*tareas)
        
        # Mostrar tabla en tiempo real con Live
        with Live(progress_tracker.generar_tabla(), refresh_per_second=2, console=console) as live:
            # Ejecutar scraping mientras se actualiza la tabla
            while True:
                # Iniciar tarea de scraping si no está corriendo
                if not hasattr(main, '_scraping_task'):
                    main._scraping_task = asyncio.create_task(ejecutar_con_progreso())
                
                # Actualizar tabla
                live.update(progress_tracker.generar_tabla())
                
                # Verificar si terminó
                if main._scraping_task.done():
                    resultados = main._scraping_task.result()
                    delattr(main, '_scraping_task')
                    break
                
                # Pequeña pausa para no saturar
                await asyncio.sleep(0.5)
        
        # Mostrar resumen final
        console.print(progress_tracker.get_resumen(), style="bold")
        
        # FASE 4: CONSOLIDACIÓN Y REPORTE
        # ================================================================
        console.print("\n" + "="*80, style="bold cyan")
        console.print("FASE 4: CONSOLIDACIÓN DE RESULTADOS", style="bold yellow")
        console.print("="*80, style="bold cyan")
        
        mostrar_ui_resumen(resultados)
        
        console.print("\n✅ Script completado exitosamente\n", style="bold green")
        
    except Exception as error:
        console.print(f"\n❌ Error en la ejecución: {str(error)}\n", style="bold red")



# PASO 6: Punto de entrada del programa
# ============================================================================
if __name__ == "__main__":
    # Ejecutar la función principal asincrónica
    asyncio.run(main())

