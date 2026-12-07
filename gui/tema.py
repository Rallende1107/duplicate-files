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
BACKGROUND_SCROLLBAR_TRACK = "#F0F0F0"
BACKGROUND_SCROLLBAR_THUMB = "#CDCDCD"
# color.brand
BRAND_PRIMARY = "#4682B4"
BRAND_SECONDARY = "#008B8B"
BRAND_DANGER = "#CD5C5C"
# color.state
STATE_ACTIVE = "#FFFFBB"
STATE_MENU_HOVER = "#FFFFE0"
STATE_DROPDOWN_SELECTED = "#CBE8F6"
STATE_BUTTON_HOVER_BORDER = "#FF6D52"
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
RADIUS_SECTION_HEADER = 4
RADIUS_BUTTON = 3


def _hoja():
    v = dict(globals())
    v["url"] = ICONOS.as_posix()
    v["alto_boton"] = BUTTON_HEIGHT - 2            # sin el borde
    v["alto_principal"] = PRIMARY_BUTTON_HEIGHT - 2
    v["casilla"] = CHECKBOX - 2
    v["alto_subpestana"] = SIDE_TAB_HEIGHT - 2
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
QMenu::separator {{ height: 1px; background: {BORDER_CONTROL}; margin: 2px 0; }}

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
