# ============================================================================
# JOINER DE JUZGADOS - Consolidador de Archivos Excel
# ============================================================================
# Este script combina múltiples archivos Excel de juzgados en uno solo
# ============================================================================

import os
import sys
import glob
import re
from datetime import datetime
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich import box

# Importar el diccionario de provincias desde index.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from index import PROVINCIAS_MAP

console = Console()


def extraer_info_archivo(filename: str) -> dict:
    """
    Extrae información del nombre del archivo.
    
    Formato esperado: poderjudicial_es_{codigo}_{provincia}_{timestamp}.xlsx
    
    Args:
        filename (str): Nombre del archivo
    
    Returns:
        dict: Diccionario con codigo y provincia
    """
    # Patrón: poderjudicial_es_CODIGO_PROVINCIA_TIMESTAMP.xlsx
    pattern = r'poderjudicial_es_(\d{2})_([A-Za-z_]+)_\d{8}_\d{6}\.xlsx'
    match = re.match(pattern, filename)
    
    if match:
        return {
            'codigo': match.group(1),
            'provincia': match.group(2).replace('_', ' ')
        }
    return None


def listar_archivos_excel(directorio: str = 'output') -> list:
    """
    Lista todos los archivos Excel en el directorio especificado.
    
    Args:
        directorio (str): Directorio donde buscar archivos
    
    Returns:
        list: Lista de rutas de archivos Excel
    """
    pattern = os.path.join(directorio, 'poderjudicial_es_*.xlsx')
    archivos = glob.glob(pattern)
    return archivos


def leer_datos_excel(filepath: str) -> tuple:
    """
    Lee los datos de un archivo Excel.
    
    Args:
        filepath (str): Ruta del archivo Excel
    
    Returns:
        tuple: (info_provincia, lista_de_datos)
    """
    try:
        workbook = load_workbook(filepath, data_only=True)
        sheet = workbook.active
        
        # Extraer información de la provincia del nombre del archivo
        filename = os.path.basename(filepath)
        info_provincia = extraer_info_archivo(filename)
        
        if not info_provincia:
            console.print(f"[yellow]⚠️  No se pudo extraer info de: {filename}[/yellow]")
            return None, []
        
        # Leer encabezados (primera fila)
        headers = []
        for cell in sheet[1]:
            headers.append(cell.value.lower() if cell.value else '')
        
        # Crear índices de columnas por nombre (buscar variantes)
        col_indices = {}
        for idx, header in enumerate(headers):
            # Normalizar nombres de columnas
            if 'municipio' in header:
                col_indices['municipio'] = idx
            elif 'juzgado' in header:
                col_indices['juzgado'] = idx
            elif 'telefono_1' in header or 'teléfono_1' in header:
                col_indices['telefono_1'] = idx
            elif 'telefono_2' in header or 'teléfono_2' in header:
                col_indices['telefono_2'] = idx
            elif 'telefono' in header or 'teléfono' in header:
                # Para compatibilidad con archivos antiguos
                if 'telefono_1' not in col_indices:
                    col_indices['telefono_1'] = idx
            elif 'direccion' in header or 'dirección' in header:
                col_indices['direccion'] = idx
            elif 'codigo' in header and 'postal' in header:
                col_indices['codigo_postal'] = idx
        
        # Leer datos usando nombres de columnas
        datos = []
        # Obtener nombre legible de la provincia
        nombre_provincia = PROVINCIAS_MAP.get(info_provincia['codigo'], info_provincia['provincia']).replace('_', ' ')
        
        for row in sheet.iter_rows(min_row=2, values_only=True):
            # Verificar que la fila no esté vacía
            if any(cell for cell in row):
                datos.append({
                    'codigo_provincia': info_provincia['codigo'],
                    'provincia': nombre_provincia,
                    'municipio': row[col_indices.get('municipio', 0)] if 'municipio' in col_indices and len(row) > col_indices['municipio'] else '',
                    'juzgado': row[col_indices.get('juzgado', 1)] if 'juzgado' in col_indices and len(row) > col_indices['juzgado'] else '',
                    'telefono_1': row[col_indices.get('telefono_1', 2)] if 'telefono_1' in col_indices and len(row) > col_indices['telefono_1'] else '',
                    'telefono_2': row[col_indices.get('telefono_2', 3)] if 'telefono_2' in col_indices and len(row) > col_indices['telefono_2'] else '',
                    'direccion': row[col_indices.get('direccion', 4)] if 'direccion' in col_indices and len(row) > col_indices['direccion'] else '',
                    'codigo_postal': row[col_indices.get('codigo_postal', 5)] if 'codigo_postal' in col_indices and len(row) > col_indices['codigo_postal'] else ''
                })
        
        workbook.close()
        return info_provincia, datos
        
    except Exception as e:
        console.print(f"[red]❌ Error al leer {filepath}: {str(e)}[/red]")
        return None, []


def crear_excel_consolidado(datos_consolidados: list, nombre_archivo: str):
    """
    Crea un archivo Excel con todos los datos consolidados.
    
    Args:
        datos_consolidados (list): Lista de diccionarios con los datos
        nombre_archivo (str): Nombre del archivo de salida
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Juzgados Consolidados"
    
    # Definir encabezados
    headers = ['Código Prov.', 'Provincia', 'Municipio', 'Juzgado', 'Teléfono 1', 'Teléfono 2', 'Dirección', 'Código Postal']
    
    # Escribir encabezados con estilo
    for col_num, header in enumerate(headers, 1):
        cell = sheet.cell(row=1, column=col_num, value=header)
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = PatternFill(start_color="0066CC", end_color="0066CC", fill_type="solid")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    
    # Escribir datos
    for row_num, dato in enumerate(datos_consolidados, 2):
        sheet.cell(row=row_num, column=1, value=dato['codigo_provincia'])
        sheet.cell(row=row_num, column=2, value=dato['provincia'])
        sheet.cell(row=row_num, column=3, value=dato['municipio'])
        sheet.cell(row=row_num, column=4, value=dato['juzgado'])
        sheet.cell(row=row_num, column=5, value=dato['telefono_1'])
        sheet.cell(row=row_num, column=6, value=dato['telefono_2'])
        sheet.cell(row=row_num, column=7, value=dato['direccion'])
        sheet.cell(row=row_num, column=8, value=dato['codigo_postal'])
    
    # Ajustar anchos de columna
    anchos = {
        1: 12,   # Código Provincia
        2: 25,   # Provincia
        3: 25,   # Municipio
        4: 50,   # Juzgado
        5: 18,   # Teléfono 1
        6: 18,   # Teléfono 2
        7: 50,   # Dirección
        8: 12    # Código Postal
    }
    
    for col, ancho in anchos.items():
        column_letter = sheet.cell(row=1, column=col).column_letter
        sheet.column_dimensions[column_letter].width = ancho
    
    # Guardar archivo
    workbook.save(nombre_archivo)
    workbook.close()


def mostrar_resumen_archivos(archivos_info: list):
    """
    Muestra una tabla con el resumen de archivos encontrados.
    
    Args:
        archivos_info (list): Lista de tuplas (info_provincia, cantidad_registros)
    """
    tabla = Table(
        title="📁 ARCHIVOS ENCONTRADOS",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan"
    )
    
    tabla.add_column("#", style="yellow", width=5, justify="right")
    tabla.add_column("Código", style="cyan", width=8)
    tabla.add_column("Provincia", style="white", width=25)
    tabla.add_column("Registros", style="green", width=12, justify="right")
    
    for idx, (info, cantidad) in enumerate(archivos_info, 1):
        tabla.add_row(
            str(idx),
            info['codigo'],
            info['provincia'],
            str(cantidad)
        )
    
    console.print(tabla)


def main():
    """Función principal del consolidador"""
    
    # Banner
    console.print("\n[bold cyan]╔═══════════════════════════════════════════════════════════════════╗[/bold cyan]")
    console.print("[bold cyan]║[/bold cyan]  🏛️  [bold white]JOINER DE JUZGADOS - Consolidador de Excel[/bold white]  🏛️           [bold cyan]║[/bold cyan]")
    console.print("[bold cyan]╚═══════════════════════════════════════════════════════════════════╝[/bold cyan]\n")
    
    # 1. Buscar archivos
    console.print("[bold]📂 Buscando archivos Excel en carpeta 'output/'...[/bold]\n")
    archivos = listar_archivos_excel('output')
    
    if not archivos:
        console.print("[red]❌ No se encontraron archivos Excel en la carpeta 'output/'[/red]")
        console.print("[yellow]   Asegúrate de haber ejecutado el scraper primero.[/yellow]\n")
        return
    
    console.print(f"[green]✅ Se encontraron {len(archivos)} archivo(s)[/green]\n")
    
    # 2. Leer información preliminar
    archivos_info = []
    for archivo in archivos:
        info, datos = leer_datos_excel(archivo)
        if info and datos:
            archivos_info.append((info, len(datos)))
    
    if not archivos_info:
        console.print("[red]❌ No se pudieron leer los archivos correctamente[/red]\n")
        return
    
    # 3. Mostrar resumen
    mostrar_resumen_archivos(archivos_info)
    
    total_archivos = len(archivos_info)
    total_registros = sum(cantidad for _, cantidad in archivos_info)
    
    console.print(f"\n[bold]📊 Total:[/bold] {total_archivos} archivos | {total_registros} registros\n")
    
    # 4. Confirmar consolidación
    respuesta = input("¿Deseas consolidar todos estos archivos en uno solo? (S/N): ").strip().upper()
    
    if respuesta != 'S':
        console.print("\n[yellow]⚠️  Operación cancelada[/yellow]\n")
        return
    
    # 5. Consolidar archivos
    console.print("\n[bold]🔄 Consolidando archivos...[/bold]\n")
    
    datos_consolidados = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        
        task = progress.add_task("Procesando archivos...", total=len(archivos))
        
        for archivo in archivos:
            filename = os.path.basename(archivo)
            progress.update(task, description=f"Leyendo: {filename[:40]}...")
            
            info, datos = leer_datos_excel(archivo)
            if datos:
                datos_consolidados.extend(datos)
            
            progress.advance(task)
    
    # 6. Crear archivo consolidado
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_salida = f"output/juzgados_consolidado_{timestamp}.xlsx"
    
    console.print(f"\n[bold]💾 Creando archivo consolidado...[/bold]")
    crear_excel_consolidado(datos_consolidados, nombre_salida)
    
    # 7. Resumen final
    console.print("\n[bold green]✅ CONSOLIDACIÓN COMPLETADA[/bold green]\n")
    
    console.print("┌─────────────────────────────────────────────────────────────┐")
    console.print(f"│ 📁 Archivo generado: [cyan]{os.path.basename(nombre_salida)}[/cyan]")
    console.print(f"│ 📂 Ubicación: [white]output/[/white]")
    console.print(f"│ 📊 Archivos consolidados: [yellow]{total_archivos}[/yellow]")
    console.print(f"│ 📈 Total de registros: [green]{len(datos_consolidados)}[/green]")
    console.print("└─────────────────────────────────────────────────────────────┘\n")
    
    # 8. Mostrar primeros registros
    console.print("[bold]📋 Primeros 5 registros del archivo consolidado:[/bold]\n")
    
    tabla_preview = Table(box=box.SIMPLE)
    tabla_preview.add_column("Prov.", style="cyan", width=6)
    tabla_preview.add_column("Municipio", style="white", width=20)
    tabla_preview.add_column("Juzgado", style="yellow", width=40)
    
    for dato in datos_consolidados[:5]:
        tabla_preview.add_row(
            dato['codigo_provincia'],
            dato['municipio'][:20] if dato['municipio'] else '',
            dato['juzgado'][:40] if dato['juzgado'] else ''
        )
    
    console.print(tabla_preview)
    console.print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠️  Operación interrumpida por el usuario[/yellow]\n")
    except Exception as e:
        console.print(f"\n[red]❌ Error: {str(e)}[/red]\n")
