"""theme.py - colors, fonts and the Qt style sheet. Change the look here.

Palette: "Midnight Teal". Fonts are optional: put the .ttf files from Google Fonts
(Instrument Serif, Pinyon Script, DM Sans) in the fonts/ folder. If they are missing,
the fallback fonts after each name are used.
"""
BG = "#04181F"
SURFACE = "#08262F"
SURFACE2 = "#0D3441"
SURFACE3 = "#154657"
INK = "#04181F"
TEXT = "#EAF4F1"
MUTED = "#9BBCBE"
MINT = "#A0E8C5"      # Active
AZURE = "#68C7EC"     # Reserved
AMBER = "#FFC857"     # start due
RED = "#FF6B78"       # start-due border, errors
CRIMSON = "#9E2635"   # Time's up
PAPER = "#EDEDED"
PAPER_MUTED = "#4A6A6E"
LINE = "rgba(160, 232, 197, 16%)"
LINE_HI = "rgba(160, 232, 197, 38%)"

MINT_BG = "rgba(160, 232, 197, 16%)"
AZURE_BG = "rgba(104, 199, 236, 16%)"
AMBER_BG = "rgba(255, 200, 87, 16%)"
RED_BG = "rgba(255, 107, 120, 16%)"
GREY_BG = "rgba(155, 188, 190, 16%)"
WHITE_BG = "rgba(255, 255, 255, 18%)"

SANS = '"DM Sans", "DM Sans 18pt", "Segoe UI", Arial, sans-serif'
SERIF = '"Instrument Serif", Georgia, serif'
SCRIPT = '"Pinyon Script", "Segoe Script", "Brush Script MT", cursive'

# Room card looks, one per state (same as the Dashboard on the Design canvas).
CARDS = {
    "ACTIVE": dict(bg=MINT, fg=INK, border=f"1px solid {MINT}", pri_bg=INK, pri_fg=MINT,
                   out="rgba(4, 24, 31, 35%)", pill_bg=INK, pill_fg=MINT,
                   avatar="rgba(4, 24, 31, 14%)"),
    "TIME'S UP": dict(bg=CRIMSON, fg="#FFFFFF", border=f"1px solid {CRIMSON}",
                      pri_bg="#FFFFFF", pri_fg=CRIMSON, out="rgba(255, 255, 255, 55%)",
                      pill_bg="rgba(255, 255, 255, 20%)", pill_fg="#FFFFFF",
                      avatar="rgba(255, 255, 255, 14%)"),
    "START DUE": dict(bg=SURFACE2, fg=TEXT, border=f"2px solid {RED}", pri_bg=MINT, pri_fg=INK,
                      out=LINE_HI, pill_bg=AMBER_BG, pill_fg=AMBER,
                      avatar="rgba(255, 255, 255, 14%)"),
    "RESERVED": dict(bg=SURFACE2, fg=TEXT, border=f"1px solid {LINE}", pri_bg=MINT, pri_fg=INK,
                     out=LINE_HI, pill_bg=AZURE_BG, pill_fg=AZURE,
                     avatar="rgba(255, 255, 255, 14%)"),
    "AVAILABLE": dict(bg=SURFACE, fg=TEXT, border="1px solid rgba(160, 232, 197, 30%)",
                      pri_bg=MINT, pri_fg=INK, out=LINE_HI, pill_bg=MINT_BG, pill_fg=MINT,
                      avatar="rgba(255, 255, 255, 14%)"),
}

STATUS_PILLS = {  # status -> (background, text)
    "Reserved": (AZURE_BG, AZURE), "Active": (MINT_BG, MINT),
    "Completed": (GREY_BG, MUTED), "Cancelled": (RED_BG, RED)}

STYLE = f"""
QMainWindow, QWidget#page {{ background: {BG}; }}
QWidget {{ font-family: {SANS}; font-size: 14px; color: {TEXT}; }}
QDialog#dlgroot {{ background: transparent; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px; }}

QLabel#title {{ font-family: {SERIF}; font-size: 54px; }}
QLabel#script {{ font-family: {SCRIPT}; font-size: 68px; color: {MINT}; }}
QLabel#brand {{ font-family: {SCRIPT}; font-size: 48px; color: {MINT}; }}
QLabel#caption {{ color: {MUTED}; font-size: 11px; font-weight: bold; letter-spacing: 2px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#ok {{ color: {MINT}; font-weight: bold; }}
QLabel#amount {{ font-size: 60px; font-weight: bold; }}
QLabel#bigmint {{ font-size: 40px; font-weight: bold; color: {MINT}; }}
QLabel#clock {{ font-size: 30px; font-weight: bold; }}
QLabel#avatar {{ background: {SURFACE3}; border: 1px solid {SURFACE3}; border-radius: 20px;
    font-weight: bold; font-size: 13px; }}
QLabel#stepval {{ font-size: 17px; font-weight: bold; }}
QLabel#dlgtitle {{ font-family: {SERIF}; font-size: 34px; }}
QLabel#dlgtext {{ font-size: 15px; }}
QLabel#dlgnote {{ font-size: 13px; color: {MUTED}; }}
QLabel#uptime {{ font-size: 16px; font-weight: bold; }}
QLabel#fchip {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 18px;
    padding: 0 14px; font-weight: bold; min-height: 36px; }}

QFrame#sidebar {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 30px; }}
QFrame#clockbox {{ background: {SURFACE2}; border: 1px solid {SURFACE2}; border-radius: 22px; }}
QFrame#panel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 28px; }}
QFrame#railcard {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 28px; }}
QFrame#paperlite {{ background: {PAPER}; border: 1px solid {PAPER}; border-radius: 28px; }}
QFrame#paperlite QLabel {{ color: {INK}; }}
QFrame#tcard {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 28px; }}
QFrame#actbar {{ background: {SURFACE2}; border: none; border-radius: 20px; }}
QFrame#statchip {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 22px; }}
QFrame#cashbox {{ background: {SURFACE2}; border: 1px solid {MINT}; border-radius: 18px; }}
QFrame#stepper {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 16px; }}
QFrame#rule {{ background: {LINE}; border: none; max-height: 1px; min-height: 1px; }}
QFrame#dashline {{ background: transparent; border: none; border-top: 1.5px dashed {LINE_HI};
    max-height: 2px; min-height: 2px; }}
QWidget#receipt QLabel {{ color: {INK}; }}
QWidget#receipt QLabel#paperbrand {{ font-family: {SCRIPT}; font-size: 54px; color: {INK}; }}

QFrame#dlg_dark {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 28px; }}
QFrame#dlg_due {{ background: {SURFACE2}; border: 2px solid {RED}; border-radius: 28px; }}
QFrame#dlg_crimson {{ background: {CRIMSON}; border: 1px solid {CRIMSON}; border-radius: 28px; }}
QFrame#dlg_paper {{ background: {PAPER}; border: 1px solid {PAPER}; border-radius: 28px; }}
QFrame#dlg_crimson QLabel {{ color: #FFFFFF; }}
QFrame#dlg_paper QLabel {{ color: {INK}; }}
QFrame#dlg_paper QLabel#dlgnote {{ color: {PAPER_MUTED}; }}
QFrame#pop {{ background: {PAPER}; border: 1px solid {PAPER}; border-radius: 22px; }}
QFrame#pop QLabel {{ color: {INK}; }}

QPushButton {{ background: {MINT}; color: {INK}; border: none; border-radius: 12px;
    padding: 9px 16px; font-weight: bold; }}
QPushButton:hover {{ background: #B9F0D6; }}
QPushButton:disabled {{ background: {SURFACE3}; color: #6F9399; }}
QPushButton#outline {{ background: transparent; color: {TEXT}; border: 1px solid {LINE_HI}; }}
QPushButton#outline:hover {{ background: {SURFACE2}; }}
QPushButton#outline:disabled {{ background: transparent; color: #4F777D; border-color: {LINE}; }}
QPushButton#big {{ border-radius: 16px; min-height: 30px; padding: 11px 26px; font-size: 15px; }}
QPushButton#bigout {{ background: transparent; color: {TEXT}; border: 1px solid {LINE_HI};
    border-radius: 16px; min-height: 30px; padding: 11px 26px; font-size: 15px; }}
QPushButton#bigout:hover {{ background: {SURFACE2}; }}
QPushButton#nav {{ background: transparent; color: {TEXT}; text-align: left;
    padding: 14px 16px; border-radius: 16px; font-size: 15px; }}
QPushButton#nav:hover {{ background: {SURFACE2}; }}
QPushButton#nav:checked {{ background: {MINT}; color: {INK}; }}
QPushButton#chipbtn {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {LINE};
    border-radius: 21px; padding: 0 18px; min-height: 40px; font-weight: bold; }}
QPushButton#chipbtn:hover {{ background: {SURFACE2}; }}
QPushButton#chipbtn:checked {{ background: {MINT}; color: {INK}; border-color: {MINT}; }}
QPushButton#sortbtn {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {LINE};
    border-radius: 14px; padding: 0 16px; min-height: 40px; font-weight: normal; }}
QPushButton#sortbtn::menu-indicator {{ image: none; width: 0px; }}
QPushButton#tile {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 18px; padding: 0; }}
QPushButton#tile:hover {{ background: {SURFACE3}; }}
QPushButton#tile:checked {{ border-color: {MINT}; background: #123F3C; }}
QPushButton#tile:disabled {{ background: {SURFACE}; border: 1.5px solid {LINE}; }}
QPushButton#slot {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {LINE};
    border-radius: 12px; padding: 0; min-height: 38px; }}
QPushButton#slot:hover {{ background: {SURFACE3}; }}
QPushButton#slot:checked {{ background: {MINT}; color: {INK}; border-color: {MINT}; }}
QPushButton#addbtn {{ background: transparent; color: {TEXT}; border: 1px solid rgba(234, 244, 241, 40%);
    border-radius: 10px; padding: 4px 12px; min-height: 22px; font-size: 13px; }}
QPushButton#addbtn:hover {{ background: {SURFACE2}; }}
QPushButton#stepbtn {{ background: {SURFACE3}; color: {TEXT}; border-radius: 12px; padding: 0;
    font-size: 20px; }}
QPushButton#stepbtn:disabled {{ background: {SURFACE}; color: #587E85; }}
QPushButton#daybtn {{ background: transparent; color: {TEXT}; border-radius: 12px; padding: 0;
    font-size: 16px; }}
QPushButton#daybtn:hover {{ background: {SURFACE2}; }}
QPushButton#daybtn:disabled {{ color: #587E85; }}
QPushButton#pickbtn {{ background: transparent; color: {TEXT}; border: 1px solid {LINE_HI};
    border-radius: 14px; padding: 12px 16px; text-align: left; font-weight: normal; }}
QPushButton#pickbtn:hover {{ background: {SURFACE3}; }}
QPushButton#inkbtn {{ background: {INK}; color: {MINT}; border-radius: 14px; padding: 12px 16px; }}
QPushButton#darkout {{ background: transparent; color: {INK}; border: 1px solid rgba(4, 24, 31, 32%);
    border-radius: 14px; padding: 12px 16px; }}
QPushButton#whitebtn {{ background: #FFFFFF; color: {CRIMSON}; border-radius: 14px; padding: 12px 16px; }}
QPushButton#wline {{ background: transparent; color: #FFFFFF; border: 1px solid rgba(255, 255, 255, 55%);
    border-radius: 14px; padding: 12px 16px; }}
QPushButton#dangerbtn {{ background: {RED}; color: {INK}; border-radius: 14px; padding: 12px 16px; }}
QPushButton#amberbtn {{ background: {AMBER}; color: {INK}; border-radius: 14px; padding: 12px 16px; }}
QPushButton#primbtn {{ border-radius: 14px; padding: 12px 16px; }}
QPushButton#outline {{ border-radius: 14px; }}

QLineEdit {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 16px;
    padding: 0 16px; min-height: 50px; font-size: 16px; selection-background-color: {MINT};
    selection-color: {INK}; }}
QLineEdit:focus {{ border-color: {MINT}; }}
QLineEdit#cashedit {{ background: transparent; border: none; font-size: 32px; font-weight: bold;
    padding: 0; min-height: 60px; }}
QMenu {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {LINE_HI}; padding: 6px; }}
QMenu::item {{ padding: 9px 22px; border-radius: 8px; }}
QMenu::item:selected {{ background: {MINT}; color: {INK}; }}

QTableWidget {{ background: transparent; color: {TEXT}; border: none; gridline-color: transparent;
    selection-background-color: rgba(160, 232, 197, 10%); selection-color: {TEXT}; outline: 0; }}
QTableWidget::item {{ padding: 0 16px; border-bottom: 1px solid {LINE}; }}
QTableWidget::item:selected {{ background: rgba(160, 232, 197, 12%); }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {SURFACE}; color: {MUTED}; padding: 0 16px; border: none;
    border-bottom: 1px solid {LINE}; font-size: 11px; font-weight: bold; letter-spacing: 1px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QWidget#scroll {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {SURFACE3}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""
