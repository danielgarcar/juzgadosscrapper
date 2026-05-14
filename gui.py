# ============================================================================
# GUI - BOT DE EXTRACCIÓN DE DATOS - PODER JUDICIAL ESPAÑOL
# ============================================================================
import sys
import os
import asyncio
import time
import glob
import re
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QTabWidget, QLabel, QPushButton, QCheckBox, QLineEdit,
    QTextEdit, QTableWidget, QTableWidgetItem, QScrollArea, QFrame,
    QGroupBox, QSplitter, QStatusBar, QProgressBar, QMessageBox,
    QFileDialog, QSpinBox, QHeaderView, QAbstractItemView, QSizePolicy
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QObject, QSize
)
from PyQt5.QtGui import (
    QFont, QColor, QPalette, QIcon, QTextCursor
)

# Importar lógica de negocio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from index import PROVINCIAS_MAP, procesar_provincia
from joiner_juzgados import listar_archivos_excel, leer_datos_excel, crear_excel_consolidado

# ============================================================================
# GESTOR DE CONFIGURACIÓN PERSISTENTE
# ============================================================================

_CONFIG_FILE = Path(__file__).parent / "config_scrapper.json"

_DEFAULTS: Dict = {
    "headless":       False,
    "timeout":        30000,
    "output_dir":     "",
    "chromium_path":  "",
}


class ConfigManager:
    """Lee y escribe config_scrapper.json de forma segura."""

    @staticmethod
    def load() -> Dict:
        if _CONFIG_FILE.exists():
            try:
                with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Rellenar claves que falten con defaults
                for key, val in _DEFAULTS.items():
                    data.setdefault(key, val)
                return data
            except Exception:
                pass
        return dict(_DEFAULTS)

    @staticmethod
    def save(data: Dict) -> None:
        try:
            with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[ConfigManager] No se pudo guardar config: {e}")


# ============================================================================
# CONSTANTES DE ESTILOS
# ============================================================================

COLOR_PRIMARY   = "#1565C0"   # Azul oscuro
COLOR_SUCCESS   = "#2E7D32"   # Verde
COLOR_DANGER    = "#C62828"   # Rojo
COLOR_WARNING   = "#E65100"   # Naranja
COLOR_BG        = "#F5F5F5"   # Fondo claro
COLOR_SURFACE   = "#FFFFFF"   # Blanco
COLOR_BORDER    = "#E0E0E0"   # Borde
COLOR_TEXT      = "#212121"   # Texto principal
COLOR_TEXT_MUTED = "#757575"  # Texto secundario
COLOR_HEADER_BG = "#1565C0"
COLOR_HEADER_FG = "#FFFFFF"
COLOR_ROW_ALT   = "#F8F9FA"

STYLE_MAIN = f"""
    QMainWindow, QWidget {{ background-color: {COLOR_BG}; color: {COLOR_TEXT}; font-family: Segoe UI, Arial; font-size: 13px; }}
    QGroupBox {{ border: 1px solid {COLOR_BORDER}; border-radius: 6px; margin-top: 10px; padding: 10px; background: {COLOR_SURFACE}; font-weight: bold; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {COLOR_PRIMARY}; }}
    QPushButton {{ border-radius: 5px; padding: 7px 18px; font-weight: bold; font-size: 13px; border: none; }}
    QPushButton:hover {{ opacity: 0.85; }}
    QPushButton:disabled {{ background-color: #BDBDBD; color: #757575; }}
    QLineEdit, QSpinBox, QTextEdit {{ border: 1px solid {COLOR_BORDER}; border-radius: 4px; padding: 6px 8px; background: {COLOR_SURFACE}; font-size: 13px; }}
    QLineEdit:focus, QSpinBox:focus {{ border-color: {COLOR_PRIMARY}; }}
    QTableWidget {{ border: 1px solid {COLOR_BORDER}; border-radius: 4px; background: {COLOR_SURFACE}; gridline-color: {COLOR_BORDER}; }}
    QTableWidget::item {{ padding: 4px 8px; }}
    QTableWidget::item:selected {{ background: #BBDEFB; color: {COLOR_TEXT}; }}
    QHeaderView::section {{ background-color: {COLOR_HEADER_BG}; color: {COLOR_HEADER_FG}; font-weight: bold; padding: 6px; border: none; }}
    QTabWidget::pane {{ border: 1px solid {COLOR_BORDER}; border-radius: 4px; background: {COLOR_SURFACE}; }}
    QTabBar::tab {{ background: #E0E0E0; padding: 8px 20px; border-radius: 4px 4px 0 0; font-weight: bold; }}
    QTabBar::tab:selected {{ background: {COLOR_PRIMARY}; color: white; }}
    QScrollBar:vertical {{ width: 8px; background: {COLOR_BG}; }}
    QScrollBar::handle:vertical {{ background: #BDBDBD; border-radius: 4px; }}
    QStatusBar {{ background: {COLOR_PRIMARY}; color: white; font-size: 12px; }}
    QCheckBox {{ spacing: 6px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 2px solid {COLOR_BORDER}; border-radius: 3px; }}
    QCheckBox::indicator:checked {{ background: {COLOR_PRIMARY}; border-color: {COLOR_PRIMARY}; }}
"""

BTN_START  = f"QPushButton {{ background: {COLOR_SUCCESS}; color: white; }} QPushButton:hover {{ background: #1B5E20; }}"
BTN_STOP   = f"QPushButton {{ background: {COLOR_DANGER}; color: white; }} QPushButton:hover {{ background: #B71C1C; }}"
BTN_ACTION = f"QPushButton {{ background: {COLOR_PRIMARY}; color: white; }} QPushButton:hover {{ background: #0D47A1; }}"
BTN_WARN   = f"QPushButton {{ background: {COLOR_WARNING}; color: white; }} QPushButton:hover {{ background: #BF360C; }}"


# ============================================================================
# WORKER THREAD - ejecuta el scraping en segundo plano
# ============================================================================

class ScraperWorker(QThread):
    """Thread que ejecuta el scraping asincrónico sin bloquear la UI."""

    # Señales para comunicar con la UI
    progreso_actualizado = pyqtSignal(str, dict)   # (codigo, datos)
    log_emitido          = pyqtSignal(str, str)    # (mensaje, nivel)
    terminado            = pyqtSignal(list)         # lista de resultados
    error_emitido        = pyqtSignal(str)

    def __init__(self, urls_provincias: List[tuple], config: Dict, parent=None):
        super().__init__(parent)
        self.urls_provincias = urls_provincias
        self.config = config
        self._stop_requested = False

    def run(self):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            resultados = loop.run_until_complete(self._ejecutar())
            loop.close()
            self.terminado.emit(resultados)
        except Exception as e:
            self.error_emitido.emit(str(e))

    async def _ejecutar(self):
        # Crear tracker ligero que emite señales Qt
        class QtProgressTracker:
            def __init__(self, worker):
                self.worker = worker
                self.provincias = {}
                self.inicio_global = time.time()

            def agregar_provincia(self, codigo, nombre):
                self.provincias[codigo] = {
                    'nombre': nombre, 'estado': 'Iniciando',
                    'paginas_total': 0, 'paginas_procesadas': 0,
                    'registros': 0, 'inicio': None, 'fin': None
                }

            def actualizar(self, codigo, **kwargs):
                if codigo in self.provincias:
                    self.provincias[codigo].update(kwargs)
                    self.worker.progreso_actualizado.emit(codigo, dict(self.provincias[codigo]))

            def iniciar_provincia(self, codigo):
                self.provincias[codigo]['inicio'] = time.time()
                self.provincias[codigo]['estado'] = 'Procesando'
                self.worker.progreso_actualizado.emit(codigo, dict(self.provincias[codigo]))
                self.worker.log_emitido.emit(f"Iniciando extracción: {self.provincias[codigo]['nombre']}", "info")

            def completar_provincia(self, codigo, exito=True):
                self.provincias[codigo]['fin'] = time.time()
                self.provincias[codigo]['estado'] = 'Completado' if exito else 'Error'
                self.worker.progreso_actualizado.emit(codigo, dict(self.provincias[codigo]))
                nombre = self.provincias[codigo]['nombre']
                if exito:
                    self.worker.log_emitido.emit(f"✓ {nombre}: completado ({self.provincias[codigo]['registros']} registros)", "success")
                else:
                    self.worker.log_emitido.emit(f"✗ {nombre}: error en extracción", "error")

        tracker = QtProgressTracker(self)
        for codigo, url, nombre in self.urls_provincias:
            tracker.agregar_provincia(codigo, nombre)

        tareas = [
            procesar_provincia(self.config, codigo, url, nombre, tracker)
            for codigo, url, nombre in self.urls_provincias
        ]
        return await asyncio.gather(*tareas)

    def detener(self):
        self._stop_requested = True


# ============================================================================
# WORKER JOINER
# ============================================================================

class JoinerWorker(QThread):
    log_emitido  = pyqtSignal(str, str)
    terminado    = pyqtSignal(str, int, int)   # (archivo_salida, n_archivos, n_registros)
    error_emitido = pyqtSignal(str)

    def __init__(self, input_dir: str = "output", output_dir: str = "output", parent=None):
        super().__init__(parent)
        self.input_dir  = input_dir
        self.output_dir = output_dir

    def run(self):
        try:
            archivos = listar_archivos_excel(self.input_dir)
            if not archivos:
                self.error_emitido.emit(f"No se encontraron archivos en: {self.input_dir}")
                return

            self.log_emitido.emit(f"Encontrados {len(archivos)} archivos Excel...", "info")
            datos_consolidados = []

            for archivo in archivos:
                filename = os.path.basename(archivo)
                self.log_emitido.emit(f"Leyendo: {filename}", "info")
                info, datos = leer_datos_excel(archivo)
                if datos:
                    datos_consolidados.extend(datos)

            if not datos_consolidados:
                self.error_emitido.emit("No se pudieron leer datos de los archivos")
                return

            os.makedirs(self.output_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nombre_salida = os.path.join(self.output_dir, f"juzgados_consolidado_{timestamp}.xlsx")
            crear_excel_consolidado(datos_consolidados, nombre_salida)

            self.log_emitido.emit(f"✓ Archivo consolidado creado: {os.path.basename(nombre_salida)}", "success")
            self.terminado.emit(nombre_salida, len(archivos), len(datos_consolidados))
        except Exception as e:
            self.error_emitido.emit(str(e))


# ============================================================================
# PANEL DE SELECCIÓN DE PROVINCIAS
# ============================================================================

class ProvinciasPanel(QWidget):
    """Panel con checkboxes para todas las provincias."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._checks: Dict[str, QCheckBox] = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)

        # Barra de búsqueda
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar provincia...")
        self.search_input.textChanged.connect(self._filtrar)
        search_row.addWidget(self.search_input)
        layout.addLayout(search_row)

        # Botones seleccionar/deseleccionar
        btn_row = QHBoxLayout()
        btn_all = QPushButton("Seleccionar todas")
        btn_none = QPushButton("Ninguna")
        btn_all.setStyleSheet(BTN_ACTION)
        btn_none.setStyleSheet(BTN_WARN)
        btn_all.clicked.connect(self._select_all)
        btn_none.clicked.connect(self._select_none)
        btn_row.addWidget(btn_all)
        btn_row.addWidget(btn_none)
        layout.addLayout(btn_row)

        # Área scrollable con checkboxes
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        self.grid = QGridLayout(container)
        self.grid.setSpacing(4)
        self.grid.setContentsMargins(4, 4, 4, 4)

        provincias_sorted = sorted(PROVINCIAS_MAP.items(), key=lambda x: x[1])
        for idx, (codigo, nombre) in enumerate(provincias_sorted):
            cb = QCheckBox(f"{nombre.replace('_', ' ')} ({codigo})")
            cb.setProperty("codigo", codigo)
            cb.setProperty("nombre_lower", nombre.lower())
            self._checks[codigo] = cb
            row, col = divmod(idx, 2)
            self.grid.addWidget(cb, row, col)

        scroll.setWidget(container)
        layout.addWidget(scroll)

        # Contador
        self.lbl_count = QLabel("0 provincias seleccionadas")
        self.lbl_count.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        layout.addWidget(self.lbl_count)

        for cb in self._checks.values():
            cb.stateChanged.connect(self._actualizar_contador)

    def _filtrar(self, texto: str):
        texto = texto.lower()
        for cb in self._checks.values():
            nombre = cb.property("nombre_lower") or ""
            cb.setVisible(texto in nombre or not texto)

    def _select_all(self):
        for cb in self._checks.values():
            if cb.isVisible():
                cb.setChecked(True)

    def _select_none(self):
        for cb in self._checks.values():
            cb.setChecked(False)

    def _actualizar_contador(self):
        n = sum(1 for cb in self._checks.values() if cb.isChecked())
        self.lbl_count.setText(f"{n} provincia(s) seleccionada(s)")

    def get_seleccionadas(self) -> List[tuple]:
        """Retorna lista de (codigo, url, nombre) para las provincias marcadas."""
        resultado = []
        for codigo, cb in self._checks.items():
            if cb.isChecked():
                url = f"https://www.poderjudicial.es/cgpj/es/Servicios/Directorio/ch.Directorio-de-Organos-Judiciales.formato3/?provincia={codigo}"
                nombre = PROVINCIAS_MAP[codigo]
                resultado.append((codigo, url, nombre))
        return sorted(resultado, key=lambda x: x[0])


# ============================================================================
# TABLA DE PROGRESO
# ============================================================================

class TablaProgreso(QTableWidget):
    """Tabla que muestra el estado de cada provincia en tiempo real."""

    COLUMNAS = ["Cód.", "Provincia", "Estado", "Pág. Total", "Pág. Proc.", "Registros", "Tiempo"]

    ESTADOS_COLOR = {
        "Iniciando":   "#FFF9C4",
        "Procesando":  "#E3F2FD",
        "Extrayendo":  "#E8F5E9",
        "Guardando":   "#FFF3E0",
        "Completado":  "#E8F5E9",
        "Error":       "#FFEBEE",
        "Navegando":   "#E3F2FD",
    }

    ESTADOS_ICON = {
        "Iniciando":   "⏳",
        "Procesando":  "🔄",
        "Extrayendo":  "📄",
        "Guardando":   "💾",
        "Completado":  "✅",
        "Error":       "❌",
        "Navegando":   "🌐",
    }

    def __init__(self, parent=None):
        super().__init__(0, len(self.COLUMNAS), parent)
        self._filas: Dict[str, int] = {}
        self._tiempos_inicio: Dict[str, float] = {}
        self._setup()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._actualizar_tiempos)
        self._timer.start(1000)

    def _setup(self):
        self.setHorizontalHeaderLabels(self.COLUMNAS)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.horizontalHeader().resizeSection(2, 110)
        self.setColumnWidth(0, 50)
        self.setColumnWidth(3, 85)
        self.setColumnWidth(4, 85)
        self.setColumnWidth(5, 85)
        self.setColumnWidth(6, 90)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.verticalHeader().setVisible(False)
        self.setAlternatingRowColors(True)
        self.setStyleSheet("QTableWidget { alternate-background-color: #F8F9FA; }")

    def inicializar_provincias(self, provincias: List[tuple]):
        self.setRowCount(0)
        self._filas.clear()
        self._tiempos_inicio.clear()
        for i, (codigo, _, nombre) in enumerate(provincias):
            self.insertRow(i)
            self._filas[codigo] = i
            self._set_cell(i, 0, codigo)
            self._set_cell(i, 1, nombre.replace("_", " "))
            self._set_cell(i, 2, "⏳ Iniciando")
            self._set_cell(i, 3, "-")
            self._set_cell(i, 4, "-")
            self._set_cell(i, 5, "0")
            self._set_cell(i, 6, "0s")
            self._colorear_fila(i, "Iniciando")

    def actualizar_provincia(self, codigo: str, datos: dict):
        if codigo not in self._filas:
            return
        row = self._filas[codigo]
        estado = datos.get("estado", "")
        nombre_estado = estado.split()[-1] if estado else ""

        # Registrar inicio
        if datos.get("inicio") and codigo not in self._tiempos_inicio:
            self._tiempos_inicio[codigo] = datos["inicio"]

        icono = self.ESTADOS_ICON.get(nombre_estado, "")
        self._set_cell(row, 2, f"{icono} {nombre_estado}")

        pt = datos.get("paginas_total", 0)
        pp = datos.get("paginas_procesadas", 0)
        self._set_cell(row, 3, str(pt) if pt > 0 else "-")
        self._set_cell(row, 4, f"{pp}/{pt}" if pt > 0 else str(pp) if pp > 0 else "-")
        self._set_cell(row, 5, str(datos.get("registros", 0)))

        if datos.get("fin"):
            elapsed = datos["fin"] - datos["inicio"]
            self._set_cell(row, 6, f"{elapsed:.1f}s")

        self._colorear_fila(row, nombre_estado)

    def _actualizar_tiempos(self):
        ahora = time.time()
        for codigo, inicio in self._tiempos_inicio.items():
            if codigo not in self._filas:
                continue
            row = self._filas[codigo]
            estado_item = self.item(row, 2)
            if estado_item:
                estado_text = estado_item.text()
                if "Completado" in estado_text or "Error" in estado_text:
                    continue
                elapsed = int(ahora - inicio)
                self._set_cell(row, 6, f"{elapsed}s")

    def _set_cell(self, row, col, text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        self.setItem(row, col, item)

    def _colorear_fila(self, row: int, estado: str):
        color_hex = self.ESTADOS_COLOR.get(estado, "#FFFFFF")
        color = QColor(color_hex)
        for col in range(self.columnCount()):
            item = self.item(row, col)
            if item:
                item.setBackground(color)


# ============================================================================
# PANEL DE LOG
# ============================================================================

class LogPanel(QTextEdit):
    """Panel de logs con colores por nivel."""

    NIVELES = {
        "info":    ("#1565C0", "ℹ"),
        "success": ("#2E7D32", "✓"),
        "error":   ("#C62828", "✗"),
        "warn":    ("#E65100", "⚠"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 11))
        self.setStyleSheet(f"background: #1E1E1E; color: #D4D4D4; border-radius: 4px;")
        self._append_styled("Sistema listo. Configura y lanza el scraper.", "info")

    def append_log(self, mensaje: str, nivel: str = "info"):
        self._append_styled(mensaje, nivel)

    def _append_styled(self, texto: str, nivel: str):
        color, icono = self.NIVELES.get(nivel, ("#D4D4D4", "·"))
        ts = datetime.now().strftime("%H:%M:%S")
        html = f'<span style="color:#858585;">[{ts}]</span> <span style="color:{color};">{icono} {texto}</span>'
        self.append(html)
        self.moveCursor(QTextCursor.End)

    def limpiar(self):
        self.clear()
        self._append_styled("Log limpiado.", "info")


# ============================================================================
# PESTAÑA SCRAPER
# ============================================================================

class TabScraper(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: Optional[ScraperWorker] = None
        self._resultados: List[tuple] = []
        self._setup_ui()
        self._cargar_config()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)

        # ── Panel izquierdo ──────────────────────────────────────────────
        left = QVBoxLayout()
        left.setSpacing(8)

        # Grupo provincias
        grp_prov = QGroupBox("Selección de Provincias")
        grp_prov.setMaximumWidth(350)
        prov_layout = QVBoxLayout(grp_prov)
        self.provincias_panel = ProvinciasPanel()
        prov_layout.addWidget(self.provincias_panel)
        left.addWidget(grp_prov)

        # Grupo URL personalizada
        grp_url = QGroupBox("URL Personalizada (opcional)")
        grp_url.setMaximumWidth(350)
        url_layout = QVBoxLayout(grp_url)
        lbl_url = QLabel("URLs separadas por comas (hasta 25):")
        lbl_url.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        self.url_input = QTextEdit()
        self.url_input.setPlaceholderText(
            "https://www.poderjudicial.es/cgpj/es/...\n"
            "Deja vacío para usar la selección de provincias arriba."
        )
        self.url_input.setFixedHeight(80)
        url_layout.addWidget(lbl_url)
        url_layout.addWidget(self.url_input)
        left.addWidget(grp_url)

        # Grupo configuración
        grp_conf = QGroupBox("Configuración")
        grp_conf.setMaximumWidth(350)
        conf_grid = QGridLayout(grp_conf)
        conf_grid.setSpacing(8)

        self.cb_headless = QCheckBox("Modo headless (sin navegador visible)")
        self.cb_headless.setChecked(os.getenv("HEADLESS", "false").lower() == "true")

        lbl_timeout = QLabel("Timeout (ms):")
        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(5000, 120000)
        self.spin_timeout.setSingleStep(5000)
        self.spin_timeout.setValue(int(os.getenv("TIMEOUT", 30000)))
        self.spin_timeout.setSuffix(" ms")

        lbl_output = QLabel("Carpeta de salida:")
        output_row = QHBoxLayout()
        default_output = str(Path(os.path.dirname(os.path.abspath(__file__))) / "output")
        self.output_dir_input = QLineEdit(default_output)
        self.output_dir_input.setReadOnly(True)
        self.output_dir_input.setToolTip("Carpeta donde se guardarán los archivos Excel")
        btn_browse = QPushButton("...")
        btn_browse.setFixedWidth(32)
        btn_browse.setStyleSheet(BTN_ACTION)
        btn_browse.setToolTip("Seleccionar carpeta")
        btn_browse.clicked.connect(self._seleccionar_carpeta_output)
        output_row.addWidget(self.output_dir_input)
        output_row.addWidget(btn_browse)

        lbl_chromium = QLabel("Ejecutable Chromium:")
        chromium_row = QHBoxLayout()
        self.chromium_path_input = QLineEdit()
        self.chromium_path_input.setReadOnly(True)
        self.chromium_path_input.setPlaceholderText("Predeterminado de Playwright")
        self.chromium_path_input.setToolTip(
            "Ruta al ejecutable de Chromium/Chrome.\n"
            "Dejar vacío para usar el Chromium descargado por Playwright."
        )
        btn_browse_cr = QPushButton("...")
        btn_browse_cr.setFixedWidth(32)
        btn_browse_cr.setStyleSheet(BTN_ACTION)
        btn_browse_cr.setToolTip("Seleccionar ejecutable")
        btn_browse_cr.clicked.connect(self._seleccionar_chromium)
        btn_clear_cr = QPushButton("✕")
        btn_clear_cr.setFixedWidth(28)
        btn_clear_cr.setToolTip("Usar Chromium predeterminado")
        btn_clear_cr.setStyleSheet(BTN_WARN)
        btn_clear_cr.clicked.connect(lambda: self.chromium_path_input.setText(""))
        chromium_row.addWidget(self.chromium_path_input)
        chromium_row.addWidget(btn_browse_cr)
        chromium_row.addWidget(btn_clear_cr)

        conf_grid.addWidget(self.cb_headless, 0, 0, 1, 2)
        conf_grid.addWidget(lbl_timeout, 1, 0)
        conf_grid.addWidget(self.spin_timeout, 1, 1)
        conf_grid.addWidget(lbl_output, 2, 0, 1, 2)
        conf_grid.addLayout(output_row, 3, 0, 1, 2)
        conf_grid.addWidget(lbl_chromium, 4, 0, 1, 2)
        conf_grid.addLayout(chromium_row, 5, 0, 1, 2)
        left.addWidget(grp_conf)

        # Botones acción
        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("▶  Iniciar Scraping")
        self.btn_stop  = QPushButton("■  Detener")
        self.btn_open  = QPushButton("📁 Abrir carpeta")
        self.btn_start.setStyleSheet(BTN_START)
        self.btn_stop.setStyleSheet(BTN_STOP)
        self.btn_open.setStyleSheet(BTN_ACTION)
        self.btn_stop.setEnabled(False)
        self.btn_start.clicked.connect(self._iniciar)
        self.btn_stop.clicked.connect(self._detener)
        self.btn_open.clicked.connect(self._abrir_carpeta)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        btn_row.addWidget(self.btn_open)
        left.addLayout(btn_row)

        # Barra de progreso global
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("Listo")
        self.progress_bar.setFixedHeight(22)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{ border: 1px solid {COLOR_BORDER}; border-radius: 4px; background: #E0E0E0; text-align: center; }}
            QProgressBar::chunk {{ background: {COLOR_PRIMARY}; border-radius: 3px; }}
        """)
        left.addWidget(self.progress_bar)
        left.addStretch()

        layout.addLayout(left)

        # ── Panel derecho ────────────────────────────────────────────────
        right_splitter = QSplitter(Qt.Vertical)

        # Tabla de progreso
        grp_tabla = QGroupBox("Progreso en Tiempo Real")
        tabla_layout = QVBoxLayout(grp_tabla)
        self.tabla_progreso = TablaProgreso()
        tabla_layout.addWidget(self.tabla_progreso)
        right_splitter.addWidget(grp_tabla)

        # Log
        grp_log = QGroupBox("Log de Ejecución")
        log_layout = QVBoxLayout(grp_log)
        btn_log_row = QHBoxLayout()
        btn_clear_log = QPushButton("Limpiar log")
        btn_clear_log.setStyleSheet(BTN_ACTION)
        btn_clear_log.setFixedWidth(110)
        btn_log_row.addStretch()
        btn_log_row.addWidget(btn_clear_log)
        self.log_panel = LogPanel()
        btn_clear_log.clicked.connect(self.log_panel.limpiar)
        log_layout.addLayout(btn_log_row)
        log_layout.addWidget(self.log_panel)
        right_splitter.addWidget(grp_log)

        right_splitter.setSizes([400, 220])
        layout.addWidget(right_splitter, stretch=1)

    # ── Lógica ──────────────────────────────────────────────────────────

    def _seleccionar_carpeta_output(self):
        carpeta = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de salida", self.output_dir_input.text()
        )
        if carpeta:
            self.output_dir_input.setText(carpeta)
            self.log_panel.append_log(f"Carpeta de salida: {carpeta}", "info")

    def _seleccionar_chromium(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar ejecutable de Chromium/Chrome",
            self.chromium_path_input.text() or "C:/",
            "Ejecutables (*.exe);;Todos los archivos (*)"
        )
        if ruta:
            self.chromium_path_input.setText(ruta)
            self.log_panel.append_log(f"Chromium: {ruta}", "info")

    def _cargar_config(self):
        cfg = ConfigManager.load()
        self.cb_headless.setChecked(bool(cfg.get("headless", False)))
        self.spin_timeout.setValue(int(cfg.get("timeout", 30000)))
        if cfg.get("output_dir"):
            self.output_dir_input.setText(cfg["output_dir"])
        if cfg.get("chromium_path"):
            self.chromium_path_input.setText(cfg["chromium_path"])

    def _obtener_urls(self):
        """Devuelve la lista de (codigo, url, nombre) según la entrada del usuario."""
        texto_url = self.url_input.toPlainText().strip()
        if texto_url:
            urls_raw = [u.strip() for u in texto_url.split(",") if u.strip()]
            if len(urls_raw) > 25:
                QMessageBox.warning(self, "Límite superado", "Máximo 25 URLs a la vez.")
                return None
            resultado = []
            from urllib.parse import urlparse
            for url in urls_raw:
                parsed = urlparse(url)
                if not parsed.scheme or not parsed.netloc:
                    QMessageBox.warning(self, "URL inválida", f"La URL no es válida:\n{url}")
                    return None
                if "provincia=" in url:
                    codigo = url.split("provincia=")[1].split("&")[0]
                    nombre = PROVINCIAS_MAP.get(codigo, "Desconocida")
                else:
                    codigo = "custom"
                    nombre = "Personalizada"
                resultado.append((codigo, url, nombre))
            return resultado
        else:
            prov = self.provincias_panel.get_seleccionadas()
            if not prov:
                QMessageBox.warning(self, "Sin selección",
                    "Selecciona al menos una provincia o introduce una URL.")
                return None
            if len(prov) > 25:
                QMessageBox.warning(self, "Límite superado",
                    f"Has seleccionado {len(prov)} provincias. Máximo 25.")
                return None
            return prov

    def _iniciar(self):
        urls = self._obtener_urls()
        if not urls:
            return

        output_dir     = self.output_dir_input.text().strip()
        chromium_path  = self.chromium_path_input.text().strip()
        config = {
            "headless":        self.cb_headless.isChecked(),
            "timeout":         self.spin_timeout.value(),
            "output_dir":      output_dir or None,
            "executable_path": chromium_path or None,
        }
        ConfigManager.save({
            "headless":      config["headless"],
            "timeout":       config["timeout"],
            "output_dir":    output_dir,
            "chromium_path": chromium_path,
        })

        self.tabla_progreso.inicializar_provincias(urls)
        self.log_panel.append_log(f"Iniciando scraping de {len(urls)} provincia(s)...", "info")

        self.progress_bar.setRange(0, len(urls))
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat(f"0 / {len(urls)} completadas")

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self._completadas = 0
        self._total = len(urls)

        self._worker = ScraperWorker(urls, config)
        self._worker.progreso_actualizado.connect(self._on_progreso)
        self._worker.log_emitido.connect(self.log_panel.append_log)
        self._worker.terminado.connect(self._on_terminado)
        self._worker.error_emitido.connect(self._on_error)
        self._worker.start()

        self._emit_status("Scraping en ejecución...")

    def _detener(self):
        if self._worker:
            self._worker.detener()
            self.log_panel.append_log("Detención solicitada (se completarán las páginas en curso).", "warn")
        self.btn_stop.setEnabled(False)

    def _on_progreso(self, codigo: str, datos: dict):
        self.tabla_progreso.actualizar_provincia(codigo, datos)
        estado = datos.get("estado", "")
        if "Completado" in estado or "Error" in estado:
            self._completadas = sum(
                1 for r in range(self.tabla_progreso.rowCount())
                for item in [self.tabla_progreso.item(r, 2)]
                if item and ("Completado" in item.text() or "Error" in item.text())
            )
            self.progress_bar.setValue(self._completadas)
            self.progress_bar.setFormat(f"{self._completadas} / {self._total} completadas")

    def _on_terminado(self, resultados: list):
        self._resultados = resultados
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.progress_bar.setValue(self._total)
        self.progress_bar.setFormat("Completado")

        exitosas = sum(1 for _, _, total, arch in resultados if arch)
        total_registros = sum(total for _, _, total, arch in resultados if arch)
        self.log_panel.append_log(
            f"Scraping terminado. {exitosas}/{len(resultados)} exitosas | {total_registros} registros totales.",
            "success"
        )
        self._emit_status(f"Completado: {exitosas}/{len(resultados)} provincias | {total_registros} registros")

        self._mostrar_resumen(resultados, self.output_dir_input.text().strip())

    def _on_error(self, mensaje: str):
        self.log_panel.append_log(f"Error crítico: {mensaje}", "error")
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._emit_status("Error en la ejecución")

    def _mostrar_resumen(self, resultados: list, output_dir: str):
        exitosas = sum(1 for _, _, total, arch in resultados if arch)
        fallidas  = len(resultados) - exitosas
        total_reg = sum(total for _, _, total, arch in resultados if arch)

        msg = QMessageBox(self)
        msg.setWindowTitle("Extracción completada")
        msg.setIcon(QMessageBox.Information)
        lines = [f"<b>Resultados de la extracción</b><br>"]
        lines.append(f"✅ Exitosas: <b>{exitosas}</b>")
        lines.append(f"❌ Con error: <b>{fallidas}</b>")
        lines.append(f"📊 Registros totales: <b>{total_reg}</b>")
        lines.append(f"📁 Archivos guardados en: <b>{output_dir or 'output/'}</b>")
        msg.setText("<br>".join(lines))
        msg.exec_()

    def _abrir_carpeta(self):
        carpeta = self.output_dir_input.text().strip()
        if not carpeta:
            carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        os.makedirs(carpeta, exist_ok=True)
        os.startfile(carpeta)

    def _emit_status(self, texto: str):
        win = self.window()
        if hasattr(win, "statusBar"):
            win.statusBar().showMessage(f"  {texto}")


# ============================================================================
# PESTAÑA CONSOLIDAR
# ============================================================================

class TabConsolidar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: Optional[JoinerWorker] = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Descripción
        desc = QLabel(
            "<b>Consolidador de archivos Excel</b><br>"
            "Combina todos los archivos de una carpeta en un único Excel ordenado por provincia."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {COLOR_TEXT}; font-size: 13px; padding: 8px;")
        layout.addWidget(desc)

        # Grupo carpetas
        grp_dirs = QGroupBox("Carpetas")
        dirs_grid = QGridLayout(grp_dirs)
        dirs_grid.setSpacing(8)

        default_dir = str(Path(os.path.dirname(os.path.abspath(__file__))) / "output")

        lbl_in = QLabel("Carpeta de entrada:")
        self.input_dir_input = QLineEdit(default_dir)
        self.input_dir_input.setReadOnly(True)
        btn_browse_in = QPushButton("...")
        btn_browse_in.setFixedWidth(32)
        btn_browse_in.setStyleSheet(BTN_ACTION)
        btn_browse_in.clicked.connect(self._seleccionar_carpeta_entrada)

        lbl_out = QLabel("Carpeta de salida:")
        self.joiner_output_input = QLineEdit(default_dir)
        self.joiner_output_input.setReadOnly(True)
        btn_browse_out = QPushButton("...")
        btn_browse_out.setFixedWidth(32)
        btn_browse_out.setStyleSheet(BTN_ACTION)
        btn_browse_out.clicked.connect(self._seleccionar_carpeta_salida)

        dirs_grid.addWidget(lbl_in, 0, 0)
        dirs_grid.addWidget(self.input_dir_input, 0, 1)
        dirs_grid.addWidget(btn_browse_in, 0, 2)
        dirs_grid.addWidget(lbl_out, 1, 0)
        dirs_grid.addWidget(self.joiner_output_input, 1, 1)
        dirs_grid.addWidget(btn_browse_out, 1, 2)
        layout.addWidget(grp_dirs)

        # Tabla de archivos disponibles
        grp_files = QGroupBox("Archivos disponibles")
        files_layout = QVBoxLayout(grp_files)

        btn_refresh = QPushButton("🔄 Actualizar lista")
        btn_refresh.setStyleSheet(BTN_ACTION)
        btn_refresh.setFixedWidth(170)
        btn_refresh.clicked.connect(self._refrescar_lista)

        self.tabla_archivos = QTableWidget(0, 3)
        self.tabla_archivos.setHorizontalHeaderLabels(["Archivo", "Provincia", "Registros"])
        self.tabla_archivos.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_archivos.setColumnWidth(1, 160)
        self.tabla_archivos.setColumnWidth(2, 90)
        self.tabla_archivos.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla_archivos.verticalHeader().setVisible(False)
        self.tabla_archivos.setFixedHeight(260)

        self.lbl_total_archivos = QLabel("Sin datos")
        self.lbl_total_archivos.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")

        files_layout.addWidget(btn_refresh)
        files_layout.addWidget(self.tabla_archivos)
        files_layout.addWidget(self.lbl_total_archivos)
        layout.addWidget(grp_files)

        # Controles de consolidación
        grp_action = QGroupBox("Generar archivo consolidado")
        action_layout = QVBoxLayout(grp_action)

        self.btn_consolidar = QPushButton("🔗  Consolidar todos los archivos")
        self.btn_consolidar.setStyleSheet(BTN_START)
        self.btn_consolidar.clicked.connect(self._consolidar)

        self.progress_join = QProgressBar()
        self.progress_join.setRange(0, 0)
        self.progress_join.setVisible(False)
        self.progress_join.setFixedHeight(20)
        self.progress_join.setStyleSheet(f"""
            QProgressBar {{ border: 1px solid {COLOR_BORDER}; border-radius: 4px; background: #E0E0E0; }}
            QProgressBar::chunk {{ background: {COLOR_SUCCESS}; border-radius: 3px; }}
        """)

        action_layout.addWidget(self.btn_consolidar)
        action_layout.addWidget(self.progress_join)
        layout.addWidget(grp_action)

        # Log
        grp_log = QGroupBox("Log")
        log_layout = QVBoxLayout(grp_log)
        self.log_panel = LogPanel()
        log_layout.addWidget(self.log_panel)
        layout.addWidget(grp_log, stretch=1)

        # Cargar lista al inicio
        self._refrescar_lista()

    def _seleccionar_carpeta_entrada(self):
        carpeta = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de entrada", self.input_dir_input.text()
        )
        if carpeta:
            self.input_dir_input.setText(carpeta)
            self._refrescar_lista()

    def _seleccionar_carpeta_salida(self):
        carpeta = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de salida", self.joiner_output_input.text()
        )
        if carpeta:
            self.joiner_output_input.setText(carpeta)

    def _refrescar_lista(self):
        self.tabla_archivos.setRowCount(0)
        archivos = listar_archivos_excel(self.input_dir_input.text())
        total_registros = 0

        for archivo in archivos:
            filename = os.path.basename(archivo)
            from joiner_juzgados import extraer_info_archivo
            info = extraer_info_archivo(filename)
            provincia = info["provincia"] if info else "Desconocida"

            try:
                from openpyxl import load_workbook
                wb = load_workbook(archivo, read_only=True, data_only=True)
                ws = wb.active
                n_filas = ws.max_row - 1 if ws.max_row else 0
                wb.close()
            except Exception:
                n_filas = "?"

            row = self.tabla_archivos.rowCount()
            self.tabla_archivos.insertRow(row)
            self.tabla_archivos.setItem(row, 0, QTableWidgetItem(filename))
            self.tabla_archivos.setItem(row, 1, QTableWidgetItem(provincia))
            item_n = QTableWidgetItem(str(n_filas))
            item_n.setTextAlignment(Qt.AlignCenter)
            self.tabla_archivos.setItem(row, 2, item_n)
            if isinstance(n_filas, int):
                total_registros += n_filas

        n = len(archivos)
        self.lbl_total_archivos.setText(
            f"{n} archivo(s) | ~{total_registros} registros en total"
        )
        self.log_panel.append_log(f"Lista actualizada: {n} archivos encontrados.", "info")

    def _consolidar(self):
        input_dir  = self.input_dir_input.text()
        output_dir = self.joiner_output_input.text()
        archivos = listar_archivos_excel(input_dir)
        if not archivos:
            QMessageBox.warning(self, "Sin archivos",
                f"No hay archivos Excel en:\n{input_dir}\n\nEjecuta el scraper primero.")
            return

        confirm = QMessageBox.question(
            self, "Confirmar consolidación",
            f"Se combinarán {len(archivos)} archivo(s).\nSalida en: {output_dir}\n¿Continuar?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return

        self.btn_consolidar.setEnabled(False)
        self.progress_join.setVisible(True)
        self.log_panel.append_log("Iniciando consolidación...", "info")

        self._worker = JoinerWorker(input_dir=input_dir, output_dir=output_dir)
        self._worker.log_emitido.connect(self.log_panel.append_log)
        self._worker.terminado.connect(self._on_terminado)
        self._worker.error_emitido.connect(self._on_error)
        self._worker.start()

    def _on_terminado(self, archivo_salida: str, n_archivos: int, n_registros: int):
        self.btn_consolidar.setEnabled(True)
        self.progress_join.setVisible(False)
        self._refrescar_lista()

        msg = QMessageBox(self)
        msg.setWindowTitle("Consolidación completada")
        msg.setIcon(QMessageBox.Information)
        carpeta_salida = os.path.dirname(os.path.abspath(archivo_salida))
        msg.setText(
            f"<b>Consolidación exitosa</b><br><br>"
            f"📁 Archivo: <b>{os.path.basename(archivo_salida)}</b><br>"
            f"📋 Archivos consolidados: <b>{n_archivos}</b><br>"
            f"📊 Registros totales: <b>{n_registros}</b><br>"
            f"📂 Ubicación: <b>{carpeta_salida}</b>"
        )
        btn_abrir = msg.addButton("Abrir carpeta", QMessageBox.ActionRole)
        msg.addButton(QMessageBox.Ok)
        msg.exec_()
        if msg.clickedButton() == btn_abrir:
            os.startfile(carpeta_salida)

    def _on_error(self, mensaje: str):
        self.btn_consolidar.setEnabled(True)
        self.progress_join.setVisible(False)
        self.log_panel.append_log(f"Error: {mensaje}", "error")
        QMessageBox.critical(self, "Error en consolidación", mensaje)


# ============================================================================
# VENTANA PRINCIPAL
# ============================================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bot Extracción — Poder Judicial Español")
        self.setMinimumSize(1100, 720)
        self.resize(1280, 800)
        self.setStyleSheet(STYLE_MAIN)
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # ── Header ───────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(60)
        header.setStyleSheet(f"background: {COLOR_PRIMARY};")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)

        lbl_title = QLabel("🏛️  Bot Extracción — Poder Judicial Español")
        lbl_title.setStyleSheet("color: white; font-size: 18px; font-weight: bold;")
        lbl_version = QLabel("v2.0  •  PyQt5 GUI")
        lbl_version.setStyleSheet("color: rgba(255,255,255,0.7); font-size: 12px;")

        header_layout.addWidget(lbl_title)
        header_layout.addStretch()
        header_layout.addWidget(lbl_version)
        main_layout.addWidget(header)

        # ── Tabs ─────────────────────────────────────────────────────────
        tabs = QTabWidget()
        tabs.setContentsMargins(8, 8, 8, 8)

        self.tab_scraper    = TabScraper()
        self.tab_consolidar = TabConsolidar()

        tabs.addTab(self.tab_scraper,    "🔍  Scraper")
        tabs.addTab(self.tab_consolidar, "🔗  Consolidar Excel")

        main_layout.addWidget(tabs, stretch=1)

        # ── Status bar ───────────────────────────────────────────────────
        sb = QStatusBar()
        sb.showMessage("  Listo. Selecciona provincias e inicia el scraping.")
        self.setStatusBar(sb)


# ============================================================================
# PUNTO DE ENTRADA
# ============================================================================

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Bot Extracción Poder Judicial")

    # Fuente global
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
