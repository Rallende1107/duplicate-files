"""Tema claro de DCP (REQ-002): tokens de design-tokens.json y hoja de estilos.

Unico archivo de gui/ que escribe colores. Cada constante lleva el nombre de su token.
Las medidas son a escala 100 %: Qt las escala.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette

ICONOS = Path(__file__).resolve().parent.parent / "assets" / "iconos"

# color.chrome
CHROME_FRAME = "#6CA0C3"
# color.background
BACKGROUND_CONTENT = "#FFFFFF"
BACKGROUND_SURFACE = "#F5F5F5"
BACKGROUND_PANEL_MUTED = "#F9F9F9"
BACKGROUND_PAGE_MUTED = "#EFEFEF"     # fondo de la pagina Buscando
BACKGROUND_SCROLLBAR_TRACK = "#F0F0F0"
BACKGROUND_SCROLLBAR_THUMB = "#CDCDCD"
# color.brand
BRAND_PRIMARY = "#4682B4"
BRAND_SECONDARY = "#008B8B"
BRAND_DANGER = "#CD5C5C"
# color.state
STATE_ACTIVE = "#FFFFBB"
STATE_GROUP_ALT = "#ADD8E6"         # grupos alternos de la lista de duplicados
STATE_SUCCESS_BADGE = "#90EE90"     # tambien la insignia "N filtrados" (19a, REQ-010)
STATE_MENU_HOVER = "#FFFFE0"
STATE_DROPDOWN_SELECTED = "#CBE8F6"
STATE_BUTTON_HOVER_BORDER = "#FF6D52"
STATE_METER_OK = "#228B22"
STATE_METER_CRITICAL = "#FF6347"    # tambien el rotulo de la lista de rutas vacia
STATE_METER_TRACK = "#E6E6E6"       # tambien la pista de la barra de fase
STATE_PROGRESS_DONE = "#80C5C5"     # barra de fase terminada
STATE_CANCELLED = "#FF6347"         # cabecera de un analisis cancelado (SPEC 12.10)
STATE_SELECTED_INACTIVE = "#EEEE00"  # fila seleccionada con Previsualizar delante (17g)
STATE_SEARCH_FINISHED = "#FF6347"   # "Finalizado, no se han encontrado más." (20b)
STATE_EXTENSION_BADGE = "#FF6347"   # insignia de extension en Previsualizar (17g, 20o)
# color.text
TEXT_PRIMARY = "#000000"
TEXT_SECONDARY = "#696969"          # tambien iconos de boton (REQ-002 D-04)
TEXT_DISABLED_LABEL = "#666666"
TEXT_DISABLED_BUTTON = "#A1A1A1"
TEXT_DISABLED_MENU = "#ACACAC"
TEXT_ON_BRAND = "#FFFFFF"
# color.border
BORDER_CONTROL = "#C0C0C0"
BORDER_BUTTON = "#DCDCDC"           # tambien iconos deshabilitados (REQ-002 D-04)
BORDER_INPUT = "#ABADB3"
BORDER_CHECKBOX = "#606060"
# color.icon
ICON_ORANGE = "#E67E22"
ICON_BLUE = "#3D73AD"
ICON_GREEN = "#8CC051"
ICON_GREEN_DARK = "#6D913F"
ICON_RED = "#E9573E"
ICON_FOLDER = "#F6BB43"
# color.chart: medidos en las capturas 07d, 07e, 07g y 07j (SPEC 12.2 y 12.10)
CHART_SERIES = ("#FF4A46", "#008941", "#006FA6", "#A30059", "#FFDBE5", "#7A4900", "#0000A6",
                "#63FFAC", "#B79762", "#004D43", "#8FB0FF", "#997D87", "#5A0007", "#809693")
CHART_OTHER = "#1051AD"
CHART_COPIES = "#FF6347"
CHART_ORIGINALS = "#2E8B57"
CHART_REMAINING = "#B0C4DE"

# typography
FONT_BASE = "Segoe UI"
FONT_MONOSPACE = "Consolas"
FONT_BODY = 12
FONT_TAB_TITLE = 15
FONT_TAB_SUBTITLE = 11
FONT_SECTION_HEADER = 17

# size / spacing / radius
FRAME = 10
TAB_STRIP_HEIGHT = 69
TAB_GAP = 6
MAIN_TAB_HEIGHT = 60
MAIN_TAB_ACTIVE_EXTRA = 4           # la activa es 4 px mas alta
MAIN_TAB_ICON_ONLY_WIDTH = 63
MAIN_TAB_ICON = 40
RADIUS_MAIN_TAB = 6
SECTION_HEADER_HEIGHT = 42
PAGE_HEADER_HEIGHT = 40
SIDE_TAB_WIDTH = 172
SIDE_TAB_HEIGHT = 46
SIDE_TAB_GAP = 2
BUTTON_HEIGHT = 26
PRIMARY_BUTTON_HEIGHT = 40
HELP_BUTTON = 24
GRID_ROW_HEIGHT = 22                # cada tabla la aplica: la hoja de estilos no puede
MENU_ITEM_HEIGHT = 22
CHECKBOX = 16
LIST_ICON = 16
FOLDER_PANEL_WIDTH = 415            # Ubicacion: medidas leidas de 06-ubicacion.png
ROUTE_COLUMN_WIDTH = 640
TOGGLE_COLUMN_WIDTH = 100
TOGGLE_ROW_HEIGHT = 29
TOGGLE_WIDTH = 88
TOGGLE_HEIGHT = 24
DRIVE_HEADER_HEIGHT = 46
METER_WIDTH = 50
METER_HEIGHT = 18
ARROW_BUTTON_WIDTH = 32
ARROW_BUTTON_HEIGHT = 46
SEARCH_PAGE_MARGIN = 50             # Buscando: medidas leidas de 07-buscando.png y 07k
PHASE_ROW_HEIGHT = 26
PHASE_BAR_HEIGHT = 6
CHART_DIAMETER = 400
CHART_TAB_HEIGHT = 42
STATUS_BAR_HEIGHT = 32              # Archivos duplicados: medidas leidas de 08k y 13d
SIDE_ICON_BUTTON = 40
LIST_MODE_BUTTON = 32
ASSISTANT_PANEL_WIDTH = 468         # Asistente de Seleccion: leido de 13d
RESULT_COLUMN_WIDTHS = (24, 225, 550, 150, 30, 150, 150, 150, 150, 150)
RESULT_PREVIEW_WIDTH = 150          # columna "Vista previa" (17a)
RADIUS_SECTION_HEADER = 4
RADIUS_BUTTON = 3


def _hoja():
    v = dict(globals())
    v["url"] = ICONOS.as_posix()
    v["alto_boton"] = BUTTON_HEIGHT - 2            # sin el borde
    v["alto_principal"] = PRIMARY_BUTTON_HEIGHT - 2
    v["casilla"] = CHECKBOX - 2
    v["alto_subpestana"] = SIDE_TAB_HEIGHT - 2
    v["alto_conmutador"] = TOGGLE_HEIGHT - 2
    v["alto_flecha"] = ARROW_BUTTON_HEIGHT - 2
    v["alto_pestana_grafico"] = CHART_TAB_HEIGHT - 1
    v["lado_lateral"] = SIDE_ICON_BUTTON - 2
    v["lado_modo"] = LIST_MODE_BUTTON - 2
    return """
QPushButton {{
    min-height: {alto_boton}px; max-height: {alto_boton}px; padding: 0 8px;
    background: {BACKGROUND_SURFACE}; color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_BUTTON}; border-radius: {RADIUS_BUTTON}px;
}}
QPushButton:hover {{ border-color: {STATE_BUTTON_HOVER_BORDER}; }}
QPushButton:disabled {{ background: {BACKGROUND_PANEL_MUTED}; color: {TEXT_DISABLED_BUTTON}; }}
BotonPrincipal {{
    min-height: {alto_principal}px; max-height: {alto_principal}px; padding: 0 12px;
    font-size: {FONT_TAB_TITLE}px;
}}
BotonAyuda {{
    padding: 0; color: {TEXT_SECONDARY}; font-size: {FONT_TAB_TITLE}px;
    border-color: {BORDER_CONTROL};
}}
Subpestana {{
    min-height: {alto_subpestana}px; max-height: {alto_subpestana}px; padding: 0;
    border-radius: 0;
    border: 1px solid {BORDER_CONTROL}; border-right: none;
}}
Subpestana:hover {{ border-color: {BORDER_CONTROL}; }}
Subpestana:checked {{ background: {STATE_ACTIVE}; }}
Pestana {{
    min-height: 0; max-height: {TAB_STRIP_HEIGHT}px; padding: 0;
    border: 1px solid {BORDER_CONTROL}; border-bottom: none; border-radius: 0;
    border-top-left-radius: {RADIUS_MAIN_TAB}px; border-top-right-radius: {RADIUS_MAIN_TAB}px;
}}
Pestana:hover {{ border-color: {BORDER_CONTROL}; }}
Pestana:checked {{ background: {STATE_ACTIVE}; }}
Expansor {{ border: none; background: transparent; padding: 0; text-align: left; }}
Opcion {{ border: 1px solid transparent; border-radius: {RADIUS_BUTTON}px; }}
Opcion[elegida="true"] {{ background: {STATE_ACTIVE}; border-color: {BORDER_BUTTON}; }}
Criterios #panel {{ border: 1px solid {BORDER_BUTTON}; }}
Criterios #lineaCriterio {{ background: {BORDER_CONTROL}; }}
Conmutador {{
    min-height: {alto_conmutador}px; max-height: {alto_conmutador}px; padding: 0 4px;
}}
Conmutador::menu-indicator {{
    image: url({url}/flecha-abajo.svg); width: 10px; height: 6px;
    subcontrol-position: right center; right: 6px;
}}
Flecha {{ min-height: {alto_flecha}px; max-height: {alto_flecha}px; padding: 0; }}
Medida {{ background: {STATE_METER_TRACK}; border: none; border-radius: 0; }}
Medida::chunk {{ background: {STATE_METER_OK}; }}
#plegar {{ border: none; background: transparent; padding: 0; }}
#unidad {{ color: {ICON_BLUE}; font-weight: bold; }}
#espacio {{ font-family: "{FONT_MONOSPACE}"; font-style: italic; }}
#rotulo {{
    background: {STATE_METER_CRITICAL}; color: {TEXT_ON_BRAND};
    font-size: 24px; padding: 6px 8px;
}}
#rutas QHeaderView::section {{ font-weight: normal; }}
QSplitter::handle {{ background: {CHROME_FRAME}; }}
QSplitter::handle:horizontal {{ width: 3px; }}
Buscando {{ background: {BACKGROUND_PAGE_MUTED}; }}
Buscando #caja, Buscando #lienzo {{
    background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_BUTTON};
}}
Buscando #aviso {{ background: {BACKGROUND_CONTENT}; border: 1px solid {BRAND_DANGER}; }}
Buscando #separador {{ background: {BORDER_CONTROL}; border: none; }}
Buscando #unidadResumen {{ font-family: "{FONT_MONOSPACE}"; text-decoration: underline; }}
Buscando #mono {{ font-family: "{FONT_MONOSPACE}"; font-size: {FONT_TAB_SUBTITLE}px; }}
Buscando #tiempo {{ font-size: {FONT_TAB_TITLE}px; }}
Buscando #valorTiempo {{ font-size: {FONT_TAB_TITLE}px; font-weight: bold; }}
Buscando #enlace {{
    border: none; background: transparent; padding: 0; text-decoration: underline;
}}
PestanaGrafico {{
    min-height: {alto_pestana_grafico}px; max-height: {alto_pestana_grafico}px;
    padding: 0 14px; border-bottom: none; border-radius: 0;
    border-top-left-radius: {RADIUS_MAIN_TAB}px; border-top-right-radius: {RADIUS_MAIN_TAB}px;
}}
PestanaGrafico:hover {{ border-color: {BORDER_BUTTON}; }}
PestanaGrafico:checked {{ background: {STATE_ACTIVE}; }}
BarraFase {{
    min-height: {PHASE_BAR_HEIGHT}px; max-height: {PHASE_BAR_HEIGHT}px;
    background: {STATE_METER_TRACK}; border: none; border-radius: 0;
}}
BarraFase::chunk {{ background: {BRAND_SECONDARY}; }}
Duplicados #rotuloPagina {{
    background: {BRAND_PRIMARY}; color: {TEXT_ON_BRAND}; font-weight: bold;
    font-size: {FONT_SECTION_HEADER}px; padding: 3px 12px;
    border-radius: {RADIUS_SECTION_HEADER}px;
}}
Duplicados #lateral {{
    min-height: {lado_lateral}px; max-height: {lado_lateral}px;
    min-width: {lado_lateral}px; max-width: {lado_lateral}px;
    padding: 0; font-size: 22px; border-color: {BORDER_CONTROL};
}}
Duplicados #modo {{
    min-width: {lado_modo}px; max-width: {lado_modo}px; padding: 0;
    border-color: {BORDER_CONTROL};
}}
Duplicados #modo:checked, Duplicados #asistente:checked, Duplicados #lateral:checked {{
    background: {STATE_ACTIVE};
}}
Asistente {{ border: 1px solid {BORDER_BUTTON}; }}
Asistente QScrollArea {{ border: none; }}
Asistente #titulo {{
    background: {BRAND_SECONDARY}; color: {TEXT_ON_BRAND}; font-weight: bold;
    font-size: {FONT_SECTION_HEADER}px; padding: 2px 12px;
    border-radius: {RADIUS_SECTION_HEADER}px;
}}
Asistente #seccion {{
    border: none; background: transparent; padding: 0; text-align: left;
    font-size: {FONT_TAB_TITLE}px;
}}
Asistente #seccion:disabled {{ color: {TEXT_PRIMARY}; }}
Asistente #negrita {{ font-weight: bold; }}
Asistente #reglas {{ border: none; border-left: 2px solid {BRAND_SECONDARY}; }}
Asistente #cuadrado {{ min-width: 20px; max-width: 20px; padding: 0; }}
Asistente #separador {{ background: {BORDER_BUTTON}; border: none; }}
Asistente #filtrado {{ color: {BRAND_SECONDARY}; font-weight: bold; }}
Duplicados #filtradas {{
    background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_BUTTON};
    border-radius: {RADIUS_BUTTON}px;
}}
#rangoDeFiltro QToolButton {{ border: none; padding: 0; }}
DialogoRango #titulo {{ font-weight: bold; font-size: {FONT_TAB_TITLE}px; }}
Duplicados #modo:hover {{ border-color: {BORDER_CONTROL}; }}
Duplicados #desplegable {{ padding-right: 22px; border-color: {BORDER_CONTROL}; }}
Duplicados #desplegable::menu-indicator {{
    image: url({url}/flecha-abajo.svg); width: 10px; height: 6px;
    subcontrol-position: right center; right: 8px;
}}
Duplicados #mensaje {{ font-weight: bold; }}
Duplicados QTableView {{ border: none; }}
Duplicados QHeaderView::section {{ border-bottom: 1px solid {TEXT_PRIMARY}; }}
BarraEstado {{ background: {BRAND_PRIMARY}; }}
BarraEstado QLabel {{ color: {TEXT_ON_BRAND}; }}
BarraEstado #cifra {{ font-weight: bold; }}
BarraEstado #seleccion {{
    background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_CONTROL};
    border-radius: {RADIUS_BUTTON}px;
}}
BarraEstado #seleccion QLabel {{ color: {ICON_BLUE}; }}
BarraEstado #insignia {{
    background: {STATE_SUCCESS_BADGE}; border-radius: {RADIUS_BUTTON}px;
}}
BarraEstado #insignia QLabel {{ color: {TEXT_SECONDARY}; }}
Duplicados QTableView[previa="true"] {{
    selection-background-color: {STATE_SELECTED_INACTIVE};
}}
Carpetas #rotuloPagina {{
    background: {BRAND_PRIMARY}; color: {TEXT_ON_BRAND}; font-weight: bold;
    font-size: {FONT_SECTION_HEADER}px; padding: 3px 12px;
    border-radius: {RADIUS_SECTION_HEADER}px;
}}
Carpetas #lateral {{
    min-height: {lado_lateral}px; max-height: {lado_lateral}px;
    min-width: {lado_lateral}px; max-width: {lado_lateral}px;
    padding: 0; font-size: 22px; border-color: {BORDER_CONTROL};
}}
Carpetas #lateral:checked {{ background: {STATE_ACTIVE}; }}
Carpetas #mensaje, Carpetas #negrita {{ font-weight: bold; }}
Carpetas #mono {{ font-family: "{FONT_MONOSPACE}"; }}
Carpetas #cuadrado {{ min-width: 20px; max-width: 20px; padding: 0; }}
Carpetas #marcaCarpeta {{
    border: none; background: transparent; padding: 0; min-width: 18px; max-width: 18px;
}}
Carpetas #contenida {{ color: {TEXT_SECONDARY}; }}
Carpetas #lineaGrupo {{ background: {BORDER_CONTROL}; }}
Carpetas QTreeWidget {{ border: none; }}
Informacion {{ border-left: 1px solid {BORDER_CONTROL}; }}
Informacion #tituloInformacion {{ font-size: {FONT_TAB_TITLE}px; }}
Informacion QTableWidget {{ border: none; }}
BarraCarpetas {{ background: {BRAND_SECONDARY}; }}
BarraCarpetas QLabel {{ color: {TEXT_ON_BRAND}; }}
BarraCarpetas #cifra {{ font-weight: bold; }}
Busqueda #finalizado {{
    background: {STATE_SEARCH_FINISHED}; color: {TEXT_ON_BRAND}; font-weight: bold;
    padding: 1px 4px;
}}
Busqueda #cerrarPanel, Reproductor #control {{
    min-width: {alto_boton}px; max-width: {alto_boton}px; padding: 0;
}}
Reproductor {{ border-top: 2px solid {BORDER_CONTROL}; background: {BACKGROUND_CONTENT}; }}
Reproductor #pantalla {{ background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_BUTTON}; }}
Previsualizar #nombrePrevia {{
    font-family: "{FONT_MONOSPACE}"; font-weight: bold; font-size: {FONT_TAB_TITLE}px;
}}
Previsualizar #rutaPrevia, Previsualizar #monoGrande {{
    font-family: "{FONT_MONOSPACE}"; font-size: {FONT_TAB_TITLE}px;
}}
Previsualizar #mono {{ font-family: "{FONT_MONOSPACE}"; }}
Previsualizar #insignia {{
    background: {STATE_EXTENSION_BADGE}; color: {TEXT_ON_BRAND}; padding: 0 3px;
}}
Previsualizar #grupoPrevia {{ background: {BRAND_PRIMARY}; border-radius: {RADIUS_SECTION_HEADER}px; }}
Previsualizar #grupoPrevia QLabel {{
    color: {TEXT_ON_BRAND}; font-weight: bold; font-size: {FONT_SECTION_HEADER}px;
}}
Previsualizar #flechaGrupo {{
    min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; padding: 0;
}}
Previsualizar #miniatura {{ background: {BACKGROUND_PANEL_MUTED}; }}
Previsualizar #miniatura[actual="true"] {{ background: {STATE_ACTIVE}; }}
Previsualizar #lienzoPrevia, Previsualizar #miniaturas {{ border: none; }}
Previsualizar #etiquetas {{ border: none; border-left: 1px solid {BORDER_BUTTON}; }}
#casillaPrevia {{ border: none; padding: 0; background: transparent; }}
Mosaico #mosaico, Mosaico #interiorMosaico {{ border: none; background: {BACKGROUND_CONTENT}; }}
Mosaico #bloque {{
    background: {BACKGROUND_PANEL_MUTED}; border: none; border-top: 4px solid {BORDER_CONTROL};
}}
Mosaico #tituloBloque {{ font-size: {FONT_TAB_TITLE}px; }}
Mosaico #ficha {{ background: transparent; border: 2px solid transparent; }}
Mosaico #ficha[elegida="true"] {{ background: {STATE_ACTIVE}; border-color: {BRAND_DANGER}; }}
Mosaico #tamanoFicha {{ font-family: "{FONT_MONOSPACE}"; }}
Mosaico #nombreFicha {{ font-weight: bold; }}
Mosaico #vacio {{ border: 1px solid {BORDER_CONTROL}; }}
Mosaico #textoFicha {{ text-align: left; padding: 0 4px; border-color: {BORDER_BUTTON}; }}
Mosaico #textoFicha:checked {{ background: {STATE_ACTIVE}; }}
Eliminar #contexto {{
    background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_CONTROL}; border-bottom: none;
    border-top: 3px solid {BRAND_SECONDARY};
}}
Eliminar #tituloContexto {{ font-size: {FONT_TAB_TITLE}px; }}
Eliminar #marcoEliminar {{ background: {BACKGROUND_CONTENT}; border: 1px solid {BORDER_CONTROL}; }}
Eliminar #aviso {{ background: {BACKGROUND_CONTENT}; border: 1px solid {BRAND_DANGER}; }}
Eliminar #negrita {{ font-weight: bold; }}
Eliminar #mono {{ font-family: "{FONT_MONOSPACE}"; }}
Eliminar #cursiva {{ font-style: italic; }}
Eliminar #insigniaVerde {{ background: {STATE_SUCCESS_BADGE}; padding: 3px 4px; }}
Eliminar #tituloBloque {{ font-size: {FONT_TAB_TITLE}px; }}
Eliminar #nota {{
    font-style: italic; background: {BACKGROUND_PANEL_MUTED}; padding: 8px; margin: 0 8px;
}}
Eliminar #insigniaRoja {{
    background: {BRAND_DANGER}; color: {TEXT_ON_BRAND}; padding: 3px 4px;
}}
Eliminar #subpagina, Eliminar #panelRegistro {{ border: 1px solid {BORDER_CONTROL}; }}
Eliminar #separador {{ background: {BORDER_CONTROL}; border: none; }}
Eliminar #botonesRegistro {{ background: {BACKGROUND_SURFACE}; border: none; }}
Eliminar #registro {{ border: none; font-family: "{FONT_MONOSPACE}"; }}
SubpestanaAccion {{
    min-height: {alto_subpestana}px; max-height: {alto_subpestana}px; padding: 0 4px;
    border-radius: 0; border: 1px solid {BORDER_CONTROL}; border-right: none;
    border-left: 8px solid {BACKGROUND_SURFACE};
}}
SubpestanaAccion:hover {{ border-color: {BORDER_CONTROL}; border-left-color: {BACKGROUND_SURFACE}; }}
SubpestanaAccion:checked {{ background: {BACKGROUND_CONTENT}; border-left-color: {BRAND_SECONDARY}; }}
Cabecera {{ border-radius: {RADIUS_SECTION_HEADER}px; }}
Cabecera QLabel {{ color: {TEXT_ON_BRAND}; font-size: {FONT_SECTION_HEADER}px; }}

QCheckBox, QRadioButton {{ spacing: 6px; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {TEXT_DISABLED_LABEL}; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: {casilla}px; height: {casilla}px; background: {BACKGROUND_CONTENT};
    border: 1px solid {BORDER_CHECKBOX}; border-radius: 2px;
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    border-color: {BORDER_CONTROL};
}}
QCheckBox::indicator:checked {{ image: url({url}/marca.svg); }}
QCheckBox::indicator:checked:disabled {{ image: url({url}/marca-deshabilitada.svg); }}
QRadioButton::indicator:checked {{ image: url({url}/cuadro.svg); }}

QComboBox {{
    min-height: 22px; padding: 0 8px; background: {BACKGROUND_SURFACE};
    border: 1px solid {BORDER_CONTROL}; border-radius: {RADIUS_BUTTON}px;
}}
QComboBox:disabled {{ background: {BACKGROUND_PANEL_MUTED}; color: {TEXT_DISABLED_BUTTON}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url({url}/flecha-abajo.svg); width: 10px; height: 6px; }}
QComboBox QAbstractItemView {{
    background: {BACKGROUND_SURFACE}; border: 1px solid {BORDER_CONTROL}; outline: 0;
    selection-background-color: {STATE_DROPDOWN_SELECTED}; selection-color: {TEXT_PRIMARY};
}}

QLineEdit {{
    min-height: 20px; padding: 0 4px; background: {BACKGROUND_CONTENT};
    border: 1px solid {BORDER_INPUT};
    selection-background-color: {STATE_DROPDOWN_SELECTED}; selection-color: {TEXT_PRIMARY};
}}

QTableView, QTreeView, QListView {{
    background: {BACKGROUND_CONTENT}; alternate-background-color: {BACKGROUND_PANEL_MUTED};
    border: 1px solid {BORDER_BUTTON}; outline: 0;
    selection-background-color: {STATE_ACTIVE}; selection-color: {TEXT_PRIMARY};
}}
QHeaderView::section {{
    background: {BACKGROUND_CONTENT}; padding: 2px 6px; font-weight: bold;
    border: none; border-right: 1px solid {BORDER_CONTROL};
    border-bottom: 1px solid {BORDER_CONTROL};
}}

QMenu {{ background: {BACKGROUND_SURFACE}; border: 1px solid {BORDER_CONTROL}; padding: 1px; }}
QMenu::item {{ min-height: {MENU_ITEM_HEIGHT}px; padding: 0 24px 0 26px; }}
QMenu::item:selected {{ background: {STATE_MENU_HOVER}; color: {TEXT_PRIMARY}; }}
QMenu::item:disabled {{ color: {TEXT_DISABLED_MENU}; }}
QMenu#menuDeFila::item {{ padding: 0 24px 0 8px; }}
QMenu#menuDeFila::icon {{ padding-left: 8px; }}
QMenu::separator {{ height: 1px; background: {BORDER_CONTROL}; margin: 2px 0; }}
QMenu::indicator:non-exclusive {{
    width: {casilla}px; height: {casilla}px; background: {BACKGROUND_CONTENT};
    border: 1px solid {BORDER_CHECKBOX}; border-radius: 2px; margin-left: 6px;
}}
QMenu::indicator:non-exclusive:checked {{ image: url({url}/marca.svg); }}
QMenu::indicator:non-exclusive:disabled {{ border-color: {BORDER_CONTROL}; }}
QMenu#menuFiltros::item {{ padding: 0 24px 0 12px; }}
#rangoDeFiltro QCheckBox {{ spacing: 11px; }}

QScrollBar {{ background: {BACKGROUND_SCROLLBAR_TRACK}; border: none; margin: 0; }}
QScrollBar:vertical {{ width: 14px; }}
QScrollBar:horizontal {{ height: 14px; }}
QScrollBar::handle {{ background: {BACKGROUND_SCROLLBAR_THUMB}; }}
QScrollBar::handle:vertical {{ min-height: 24px; }}
QScrollBar::handle:horizontal {{ min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
""".format(**v)


def _paleta():
    p = QPalette()
    rol = QPalette.ColorRole
    for r, color in (
        (rol.Window, BACKGROUND_CONTENT), (rol.Base, BACKGROUND_CONTENT),
        (rol.AlternateBase, BACKGROUND_PANEL_MUTED), (rol.Button, BACKGROUND_SURFACE),
        (rol.WindowText, TEXT_PRIMARY), (rol.Text, TEXT_PRIMARY),
        (rol.ButtonText, TEXT_PRIMARY), (rol.ToolTipBase, BACKGROUND_SURFACE),
        (rol.ToolTipText, TEXT_PRIMARY), (rol.Highlight, STATE_DROPDOWN_SELECTED),
        (rol.HighlightedText, TEXT_PRIMARY),
    ):
        p.setColor(r, QColor(color))
    for r in (rol.WindowText, rol.Text, rol.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, r, QColor(TEXT_DISABLED_BUTTON))
    return p


def aplicar(app):
    """Fuerza el aspecto claro de DCP, sin importar el tema de Windows."""
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(_paleta())
    fuente = QFont(FONT_BASE)
    fuente.setPixelSize(FONT_BODY)
    app.setFont(fuente)
    app.setStyleSheet(_hoja())
