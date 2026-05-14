import asyncio
import json
import csv
import os
from pathlib import Path
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from typing import Dict, List, Any, Optional


class ScraperBot:
    """Bot de scraping automatizado usando Playwright"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Inicializar el bot de scraping
        
        Args:
            config (dict): Configuración opcional del bot
                - headless (bool): Si True, no muestra el navegador
                - timeout (int): Tiempo máximo de espera en ms
                - user_agent (str): User agent personalizado
        """
        self.config = config or {}
        self.config.setdefault('headless', True)
        self.config.setdefault('timeout', 30000)
        self.config.setdefault('user_agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        self.config.setdefault('output_dir', None)       # None → usa output/ junto al proyecto
        self.config.setdefault('executable_path', None)  # None → usa el Chromium de Playwright
        
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.data: List[Dict[str, Any]] = []
        self.playwright = None
    
    async def init(self):
        """Inicializar el navegador"""
        try:
            print("🚀 Iniciando navegador...")
            self.playwright = await async_playwright().start()
            
            launch_opts = {"headless": self.config["headless"]}
            if self.config.get("executable_path"):
                launch_opts["executable_path"] = self.config["executable_path"]
            self.browser = await self.playwright.chromium.launch(**launch_opts)
            
            self.context = await self.browser.new_context(
                user_agent=self.config['user_agent']
            )
            
            self.page = await self.context.new_page()
            self.page.set_default_timeout(self.config['timeout'])
            
            print("✅ Navegador iniciado correctamente")
        except Exception as error:
            print(f"❌ Error al iniciar navegador: {str(error)}")
            raise
    
    async def navigate_to(self, url: str):
        """Navegar a una URL"""
        try:
            print(f"📍 Navegando a: {url}")
            await self.page.goto(url, wait_until="domcontentloaded")
            print("✅ Página cargada")
            
            # Cerrar modal de cookies automáticamente
            await self.close_cookie_modal()
        except Exception as error:
            print(f"❌ Error al navegar a {url}: {str(error)}")
            raise
    
    async def close_cookie_modal(self):
        """Cierra el modal de cookies si está presente"""
        try:
            # Intentar cerrar el modal de cookies
            cookie_selectors = [
                "#btnAcceptAll",
                "button#btnAcceptAll",
                "[data-a11y-dialog-hide]",
                ".mensajeCookies button"
            ]
            
            for selector in cookie_selectors:
                try:
                    element = await self.page.query_selector(selector)
                    if element:
                        await element.click(timeout=2000)
                        print("🍪 Modal de cookies cerrado")
                        await self.page.wait_for_timeout(1000)
                        return
                except:
                    continue
        except Exception as e:
            # No es crítico si no se encuentra el modal
            pass
    
    async def wait_for_element(self, selector: str, timeout: Optional[int] = None):
        """Esperar a que cargue un elemento"""
        try:
            timeout = timeout or self.config['timeout']
            await self.page.wait_for_selector(selector, timeout=timeout)
            print(f"✅ Elemento encontrado: {selector}")
        except Exception as error:
            print(f"❌ Elemento no encontrado ({selector}): {str(error)}")
            raise
    
    async def extract_data(self, selectors: Dict[str, str]) -> Dict[str, Any]:
        """Extraer datos de un elemento simple"""
        try:
            print("🔍 Extrayendo datos...")
            
            data = await self.page.evaluate("""
                (selectors) => {
                    const result = {};
                    Object.keys(selectors).forEach(key => {
                        const element = document.querySelector(selectors[key]);
                        result[key] = element ? element.innerText.trim() : null;
                    });
                    return result;
                }
            """, selectors)
            
            self.data.append(data)
            print(f"✅ Datos extraídos: {data}")
            return data
        except Exception as error:
            print(f"❌ Error al extraer datos: {str(error)}")
            raise
    
    async def extract_multiple_items(
        self,
        item_selector: str,
        data_selectors: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """Extraer múltiples elementos de la página"""
        try:
            print(f"🔍 Extrayendo múltiples elementos ({item_selector})...")
            
            items = await self.page.evaluate("""
                ({ itemSelector, dataSelectors }) => {
                    const elements = document.querySelectorAll(itemSelector);
                    const results = [];
                    
                    elements.forEach((element) => {
                        const item = {};
                        Object.keys(dataSelectors).forEach(key => {
                            // Manejo especial para teléfonos (puede haber múltiples)
                            if (key === 'telefono') {
                                const parentEl = element.querySelector(dataSelectors[key])?.parentElement;
                                if (parentEl) {
                                    const spans = parentEl.querySelectorAll('span');
                                    const telefonos = [];
                                    spans.forEach(span => {
                                        const tel = span.innerText.trim();
                                        if (tel && tel !== '') {
                                            telefonos.push(tel);
                                        }
                                    });
                                    // Asignar hasta 2 teléfonos
                                    item['telefono_1'] = telefonos[0] || null;
                                    item['telefono_2'] = telefonos[1] || null;
                                } else {
                                    item['telefono_1'] = null;
                                    item['telefono_2'] = null;
                                }
                            } else {
                                const el = element.querySelector(dataSelectors[key]);
                                item[key] = el ? el.innerText.trim() : null;
                            }
                        });
                        results.push(item);
                    });
                    
                    return results;
                }
            """, {"itemSelector": item_selector, "dataSelectors": data_selectors})
            
            self.data.extend(items)
            print(f"✅ {len(items)} elementos extraídos")
            return items
        except Exception as error:
            print(f"❌ Error al extraer múltiples elementos: {str(error)}")
            raise
    
    async def get_total_pages(self) -> int:
        """
        Obtener dinámicamente el número total de páginas desde el JavaScript de la página.
        La página contiene: <script> items = "10"; totalPage="12"; </script>
        
        Returns:
            int: Número total de páginas, o -1 si no se puede determinar
        """
        try:
            # Ejecutar JavaScript para extraer la variable totalPage
            total_pages = await self.page.evaluate("""
                () => {
                    // Buscar en el contenido de scripts
                    const scripts = document.querySelectorAll('script');
                    for (let script of scripts) {
                        const content = script.textContent;
                        if (content.includes('totalPage')) {
                            // Extraer el valor de totalPage="X"
                            const match = content.match(/totalPage\\s*=\\s*["\']?(\\d+)["\']?/);
                            if (match) {
                                return parseInt(match[1]);
                            }
                        }
                    }
                    // Si no encuentra en scripts, retornar -1
                    return -1;
                }
            """)
            
            if total_pages > 0:
                print(f"📊 Total de páginas detectado: {total_pages}")
            else:
                print(f"⚠️ No se pudo detectar el número total de páginas de forma automática")
            
            return total_pages
        except Exception as error:
            print(f"⚠️ Error al obtener total de páginas: {str(error)}")
            return -1
    
    async def get_page_info(self) -> Dict[str, str]:
        """
        Extrae información clave de la página como Provincia, Comunidad, etc.
        Busca pares label-valor en la estructura HTML.
        
        Ejemplo:
            <label>Provincia</label>
            <span>A Coruña</span>
        
        Returns:
            Dict[str, str]: Diccionario con claves como 'provincia', 'comunidad', etc.
        """
        try:
            page_info = await self.page.evaluate("""
                () => {
                    const info = {};
                    
                    // Buscar todos los labels en la página
                    const labels = document.querySelectorAll('label');
                    
                    for (let label of labels) {
                        // Obtener el texto del label (key)
                        const key = label.textContent.trim().toLowerCase();
                        
                        // Buscar el valor asociado (siguiente elemento hermano o dentro del padre)
                        let value = '';
                        
                        // Estrategia 1: siguiente elemento hermano
                        let nextElement = label.nextElementSibling;
                        if (nextElement && (nextElement.tagName === 'SPAN' || nextElement.tagName === 'DIV')) {
                            value = nextElement.textContent.trim();
                        }
                        
                        // Estrategia 2: dentro del label está el valor
                        if (!value) {
                            const span = label.querySelector('span');
                            if (span) {
                                value = span.textContent.trim();
                            }
                        }
                        
                        // Guardar en el diccionario si encontró valor
                        if (value && key) {
                            info[key] = value;
                        }
                    }
                    
                    return info;
                }
            """)
            
            if page_info:
                print(f"📋 Información extraída de la página:")
                for key, value in page_info.items():
                    print(f"   • {key.capitalize()}: {value}")
            
            return page_info
        except Exception as error:
            print(f"⚠️ Error al extraer información de la página: {str(error)}")
            return {}
    
    async def click(self, selector: str):
        """Hacer clic en un elemento"""
        try:
            # Primero intentar cerrar cualquier modal que pueda estar bloqueando
            await self.close_cookie_modal()
            
            # Intentar clic normal
            try:
                await self.page.click(selector, timeout=5000)
            except:
                # Si falla, intentar con force=True para ignorar overlays
                await self.page.click(selector, force=True, timeout=5000)
            
            await self.page.wait_for_timeout(1000)
        except Exception as error:
            print(f"❌ Error al hacer clic en {selector}: {str(error)}")
            raise
    
    async def fill_input(self, selector: str, text: str):
        """Rellenar un campo de entrada"""
        try:
            await self.page.fill(selector, text)
            print(f"✅ Completado: {selector} = \"{text}\"")
        except Exception as error:
            print(f"❌ Error al completar {selector}: {str(error)}")
            raise
    
    async def save_data(self, filename: str = "output.json"):
        """Guardar los datos extraídos en un archivo JSON"""
        try:
            output_dir = Path(self.config['output_dir']) if self.config.get('output_dir') else Path(__file__).parent.parent / "output"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = output_dir / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            
            print(f"💾 Datos guardados en: {file_path}")
        except Exception as error:
            print(f"❌ Error al guardar datos: {str(error)}")
            raise
    
    async def save_data_csv(self, filename: str = "output.csv"):
        """
        Guardar los datos extraídos en un archivo Excel sin filas vacías.

        Características:
            - Convierte filas CSV a Excel (.xlsx)
            - Elimina filas completamente vacías
            - Formatea encabezados en negrita y color azul
            - Ajusta automáticamente el ancho de columnas
        """
        try:
            output_dir = Path(self.config['output_dir']) if self.config.get('output_dir') else Path(__file__).parent.parent / "output"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = output_dir / filename.replace('.csv', '.xlsx')
            
            if not self.data:
                print("⚠️ No hay datos para guardar")
                return
            
            # PASO 1: Filtrar filas que tengan al menos un valor no vacío
            # ================================================================
            datos_filtrados = []
            for item in self.data:
                # Verificar si la fila tiene al menos un valor no vacío
                tiene_valor = False
                for value in item.values():
                    if value and str(value).strip():  # Si hay valor no vacío
                        tiene_valor = True
                        break
                
                # Si la fila tiene al menos un valor, incluirla
                if tiene_valor:
                    datos_filtrados.append(item)
            
            if not datos_filtrados:
                print("⚠️ No hay datos válidos para guardar (todas las filas están vacías)")
                return
            
            print(f"ℹ️ Filas eliminadas (vacías): {len(self.data) - len(datos_filtrados)}")
            
            # PASO 2: Crear libro Excel
            # ================================================================
            wb = Workbook()
            ws = wb.active
            ws.title = "Datos Extraídos"
            
            # Orden fijo de columnas para mantener consistencia
            fieldnames = ['municipio', 'juzgado', 'telefono_1', 'telefono_2', 'direccion', 'codigo_postal']
            
            # Si hay campos adicionales, agregarlos al final
            all_keys = set()
            for item in datos_filtrados:
                all_keys.update(item.keys())
            
            for key in sorted(all_keys):
                if key not in fieldnames:
                    fieldnames.append(key)
            
            # PASO 3: Estilo para el encabezado
            # ================================================================
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)
            
            # Escribir encabezados
            for col, fieldname in enumerate(fieldnames, start=1):
                cell = ws.cell(row=1, column=col, value=fieldname)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # PASO 4: Escribir datos filtrados
            # ================================================================
            for row_idx, item in enumerate(datos_filtrados, start=2):
                for col_idx, fieldname in enumerate(fieldnames, start=1):
                    value = item.get(fieldname, "")
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            
            # PASO 5: Ajustar ancho de columnas y altura de filas
            # ================================================================
            for col_idx, fieldname in enumerate(fieldnames, start=1):
                max_length = len(fieldname)
                for row_idx in range(2, len(datos_filtrados) + 2):
                    cell_value = ws.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        max_length = max(max_length, len(str(cell_value)))
                
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[chr(64 + col_idx)].width = adjusted_width
            
            # Ajustar altura de la fila de encabezado
            ws.row_dimensions[1].height = 25
            
            # PASO 6: Guardar el archivo
            # ================================================================
            wb.save(file_path)
            print(f"💾 Datos guardados en Excel: {file_path}")
            print(f"📊 Total de registros guardados: {len(datos_filtrados)}")
        except Exception as error:
            print(f"❌ Error al guardar datos en Excel: {str(error)}")
            raise
    
    async def take_screenshot(self, filename: str = "screenshot.png"):
        """Tomar una captura de pantalla"""
        try:
            output_dir = Path(self.config['output_dir']) if self.config.get('output_dir') else Path(__file__).parent.parent / "output"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = output_dir / filename
            
            await self.page.screenshot(path=str(file_path))
            print(f"📸 Captura guardada en: {file_path}")
        except Exception as error:
            print(f"❌ Error al tomar captura: {str(error)}")
            raise
    
    async def close(self):
        """Cerrar el navegador"""
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            print("👋 Navegador cerrado")
        except Exception as error:
            print(f"❌ Error al cerrar navegador: {str(error)}")
    
    def get_data(self) -> List[Dict[str, Any]]:
        """Obtener los datos extraídos"""
        return self.data
    
    async def delay(self, ms: int):
        """Esperar un tiempo específico"""
        await self.page.wait_for_timeout(ms)
    
    async def scroll_to_bottom(self):
        """Desplazarse al final de la página"""
        try:
            await self.page.evaluate("""
                () => {
                    window.scrollBy(0, window.innerHeight);
                }
            """)
            print("✅ Desplazamiento realizado")
        except Exception as error:
            print(f"❌ Error al desplazar: {str(error)}")
            raise
    
    async def get_page_title(self) -> str:
        """Obtener el título de la página"""
        try:
            title = await self.page.title()
            print(f"📄 Título: {title}")
            return title
        except Exception as error:
            print(f"❌ Error al obtener título: {str(error)}")
            raise
    
    async def get_page_content(self) -> str:
        """Obtener todo el contenido HTML de la página"""
        try:
            content = await self.page.content()
            return content
        except Exception as error:
            print(f"❌ Error al obtener contenido: {str(error)}")
            raise
