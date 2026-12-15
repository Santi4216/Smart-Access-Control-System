"""Light and dark color schemes and the Qt style sheet built from them."""

PALETTES = {
    "light": {
        "window": "#f5f7fa", "panel": "#ffffff", "panel_border": "#e8eef5",
        "text": "#2c3e50", "muted": "#7f8c8d", "button": "#3498db",
        "button_text": "#ffffff", "button_hover": "#2980b9", "button_pressed": "#1f618d",
        "button_disabled": "#b8c4ce", "input_bg": "#ffffff", "input_border": "#bdc3c7",
        "title_bg": "#f5f7fa", "title_text": "#2c3e50", "status_bg": "#ecf0f1",
        "status_border": "#bdc3c7",
    },
    "dark": {
        "window": "#0b0b0d", "panel": "#131316", "panel_border": "#2a2a31",
        "text": "#ecf0f1", "muted": "#95a5a6", "button": "#2980b9",
        "button_text": "#ecf0f1", "button_hover": "#3498db", "button_pressed": "#1f618d",
        "button_disabled": "#3a3a42", "input_bg": "#131316", "input_border": "#2a2a31",
        "title_bg": "#0b0b0d", "title_text": "#3498db", "status_bg": "#131316",
        "status_border": "#2a2a31",
    },
}

# Colors of a device state, per theme: (text, background, border).
STATE_COLORS = {
    "light": {
        "open": ("#c0392b", "#fadbd8", "#e74c3c"),
        "closed": ("#27ae60", "#d5f4e6", "#27ae60"),
        "unknown": ("#7f8c8d", "#ecf0f1", "#bdc3c7"),
    },
    "dark": {
        "open": ("#ff6b5b", "#4a1f24", "#e74c3c"),
        "closed": ("#2ecc71", "#143d2a", "#27ae60"),
        "unknown": ("#95a5a6", "#1c1c21", "#3a3a42"),
    },
}


def state_style(theme: str, kind: str, font_size: int = 13) -> str:
    """Style sheet of a label that shows ``open``, ``closed`` or ``unknown``."""
    text, background, border = STATE_COLORS[theme][kind]
    return (f"color: {text}; background-color: {background}; border: 1px solid {border};"
            f" border-radius: 6px; font-size: {font_size}px; font-weight: 600; padding: 10px;")


def build_stylesheet(theme: str) -> str:
    p = PALETTES[theme]
    return f"""
        QWidget {{
            background-color: {p['window']};
            font-family: 'Segoe UI', 'Roboto', Arial, sans-serif;
            color: {p['text']};
        }}
        QPushButton {{
            background-color: {p['button']}; color: {p['button_text']};
            border: none; padding: 12px 20px; border-radius: 6px;
            font-size: 13px; font-weight: 600; min-height: 45px;
        }}
        QPushButton:hover {{ background-color: {p['button_hover']}; }}
        QPushButton:pressed {{ background-color: {p['button_pressed']}; }}
        QPushButton:disabled {{ background-color: {p['button_disabled']}; }}
        QGroupBox {{
            background-color: {p['panel']}; border: 1px solid {p['panel_border']};
            border-radius: 8px; padding: 20px; margin-top: 15px;
            font-size: 15px; font-weight: 600;
        }}
        QGroupBox::title {{
            color: {p['title_text']}; subcontrol-origin: margin; left: 15px;
            padding: 0 8px; background-color: {p['title_bg']};
            font-weight: 700; font-size: 14px;
        }}
        QLineEdit {{
            background-color: {p['input_bg']}; color: {p['text']};
            border: 1px solid {p['input_border']}; padding: 4px;
        }}
        QDialog {{ background-color: {p['window']}; }}
    """
