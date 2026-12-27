"""L'overlay : le compteur posé par-dessus les jeux."""
import ctypes
import tkinter as tk
import tkinter.font as tkfont

from interface import themes
from interface.dessin import rectangle_rond
from noyau import systeme
from noyau.chemins import WIN
from noyau.langue import T

CLE = "#010101"  # couleur rendue transparente
CONTOUR = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1))
COINS = ("hg", "hc", "hd", "bg", "bc", "bd")  # haut/bas + gauche/centre/droite


def apparence(cfg):
    """(police, gras, couleur, thème) : ceux du thème, ou les réglages de l'utilisateur. Toujours la version
    sombre du thème, plus lisible par-dessus un jeu."""
    th = themes.construire(cfg["theme"])
    if cfg["overlay_theme"]:
        return th.chiffre, th.gras_chiffre, th.ACC_T, th
    return cfg["font"], cfg["bold"], cfg["color"], th


def dessiner(cv, cfg, apm, moyenne, peak, attenue=False, taille=None, x0=0, y0=0):
    """Dessine l'overlay sur `cv` et renvoie sa taille (l, h). Sert aussi à l'aperçu des réglages."""
    fam, gras, coul, th = apparence(cfg)
    taille = taille or cfg["size"]
    f = tkfont.Font(family=fam, size=taille, weight="bold" if gras else "normal")
    petit = tkfont.Font(family=th.ui, size=max(7, round(taille * .36 * th.k)))
    if attenue:
        coul = themes.melange(coul, "#6b6b6b", .65)
    style, chiffre = cfg["overlay_style"], f"{apm}{cfg['suffix']}"
    lw, lh = f.measure("0000" + cfg["suffix"]), f.metrics("linespace")
    if style == "chiffre":
        w, h = lw + 24, lh + 14
        x, y = x0 + w // 2, y0 + h // 2
        if cfg["outline_on"]:
            for dx, dy in CONTOUR:
                cv.create_text(x + dx, y + dy, text=chiffre, font=f, fill=cfg["outline_color"])
        cv.create_text(x, y, text=chiffre, font=f, fill=coul)
        return w, h
    lignes = [("APM", "")] if style == "pastille" else [(T("avg", "moy"), moyenne), ("peak", peak)]
    lp = max(petit.measure(f"{a} {b or '0000'}".strip()) for a, b in lignes)
    marge = round(taille * .5)
    w, h = lw + lp + marge * 3, max(lh, petit.metrics("linespace") * len(lignes)) + round(taille * .45)
    rayon = {0: 0}.get(th.rayon, h / 2 if th.rayon > 12 else th.rayon)
    rectangle_rond(cv, x0 + 1, y0 + 1, x0 + w - 2, y0 + h - 2, rayon, fill=th.PANEL, outline=th.BORDER2, width=1)
    cv.create_text(x0 + marge + lw, y0 + h // 2, text=chiffre, font=f, fill=coul, anchor="e")
    pas = petit.metrics("linespace")
    for i, (nom, val) in enumerate(lignes):
        y = y0 + h / 2 + (i - (len(lignes) - 1) / 2) * pas
        cv.create_text(x0 + marge * 2 + lw, y, text=nom, font=petit, fill=th.MUTED, anchor="w")
        if style == "detail":
            cv.create_text(x0 + w - marge, y, text=val or "–", font=petit, fill=th.TXT, anchor="e")
    return w, h


class Overlay:
    def __init__(self, root, cfg):
        self.root, self.cfg = root, cfg
        self.voulu = cfg["overlay_on_start"]  # affiché ou masqué par l'utilisateur (F9)
        self.verrouille = False
        self.en_jeu = False
        self._visible, self._etat, self._glisse = None, None, {}
        self.sur_changement = lambda: None
        self.w = tk.Toplevel(root)
        self.w.overrideredirect(True)
        self.w.attributes("-topmost", True)
        self.w.configure(bg=CLE)
        if WIN:
            self.w.attributes("-transparentcolor", CLE)
        self.cv = tk.Canvas(self.w, bg=CLE, highlightthickness=0, width=10, height=10)
        self.cv.pack()
        self.cv.bind("<Button-1>", self._saisir)
        self.cv.bind("<B1-Motion>", self._deplacer)
        self.cv.bind("<ButtonRelease-1>", self._lacher)
        self.maj(0, 0, 0, False)
        x, y = cfg["x"], cfg["y"]
        if not cfg["placed"] or not self._a_l_ecran(x, y):
            self.placer("hd", enregistrer=False)
        else:
            self.w.geometry(f"+{x}+{y}")
        self.verrouiller(cfg["start_locked"] and cfg["placed"])  # au 1er lancement : libre, pour le placer

    # --- Contenu ---
    def maj(self, apm, moyenne, peak, attenue):
        """Redessine seulement si quelque chose a changé."""
        style = self.cfg["overlay_style"] == "detail"
        etat = (apm, moyenne if style else 0, peak if style else 0, attenue)
        if etat != self._etat:
            self._etat = etat
            self.redessiner()

    def redessiner(self):
        apm, moyenne, peak, attenue = self._etat or (0, 0, 0, False)
        self.cv.delete("all")
        cadre = None
        if not self.verrouille:
            cadre = self.cv.create_rectangle(0, 0, 0, 0, width=2)
        w, h = dessiner(self.cv, self.cfg, apm, moyenne, peak, attenue)
        if cadre:
            th = themes.construire(self.cfg["theme"])
            self.cv.coords(cadre, 1, 1, w - 1, h - 1)
            self.cv.itemconfig(cadre, fill=th.FIELD, outline=th.ACC, dash=(4, 3))
        self.cv.configure(width=w, height=h, cursor="arrow" if self.verrouille else "fleur")
        self.w.attributes("-alpha", self.cfg["opacity"] if self.verrouille else 1.0)

    # --- Position ---
    @staticmethod
    def _a_l_ecran(x, y):
        """L'écran où était l'overlay a pu être débranché."""
        v = systeme.ecran_virtuel()
        return v is None or (v[0] - 20 <= x <= v[0] + v[2] - 30 and v[1] - 10 <= y <= v[1] + v[3] - 30)

    def placer(self, coin, enregistrer=True):
        """Range l'overlay dans un coin ou au milieu d'un bord de l'écran principal."""
        self.w.update_idletasks()
        lw, lh = int(self.cv.cget("width")), int(self.cv.cget("height"))
        W, H, m = self.root.winfo_screenwidth(), self.root.winfo_screenheight(), 24
        self.cfg["x"] = {"g": m, "c": (W - lw) // 2, "d": W - lw - m}[coin[1]]
        self.cfg["y"] = {"h": m, "b": H - lh - m}[coin[0]]
        self.w.geometry(f"+{self.cfg['x']}+{self.cfg['y']}")
        if enregistrer:
            self.cfg["placed"] = True
            self.cfg.enregistrer()

    def _saisir(self, e):
        self._glisse = dict(mx=e.x_root, my=e.y_root, x=self.cfg["x"], y=self.cfg["y"])

    def _deplacer(self, e):
        if self._glisse and not self.verrouille:
            self.cfg["x"] = self._glisse["x"] + e.x_root - self._glisse["mx"]
            self.cfg["y"] = self._glisse["y"] + e.y_root - self._glisse["my"]
            self.w.geometry(f"+{self.cfg['x']}+{self.cfg['y']}")

    def _lacher(self, _):
        if self._glisse and not self.verrouille:
            self.cfg["placed"] = True
            self.cfg.enregistrer()  # tout de suite : survit à un arrêt brutal du PC
        self._glisse = {}

    # --- Verrou et visibilité ---
    def verrouiller(self, oui):
        self.verrouille = oui
        if oui and not self.cfg["placed"]:
            self.cfg["placed"] = True
            self.cfg.enregistrer()
        self.redessiner()
        self._styles_windows()
        self.actualiser()

    def basculer(self):
        """F9 : affiche ou masque."""
        self.voulu = not self.voulu
        self.actualiser()

    @property
    def masque_hors_jeu(self):
        """Prêt, mais il attend qu'un jeu passe au premier plan."""
        return self.voulu and not self._visible

    def actualiser(self, en_jeu=None):
        if en_jeu is not None:
            if en_jeu and not self.en_jeu:
                self._visible = None  # certains jeux passent devant tout : on se remet au-dessus
            self.en_jeu = en_jeu
        visible = self.voulu and (self.en_jeu or not self.verrouille or self.cfg["overlay_when"] == "toujours")
        if visible != self._visible:
            self._visible = visible
            self._montrer(visible)
            self.sur_changement()

    def _montrer(self, oui):
        if WIN:  # sans jamais prendre le focus au jeu
            u = ctypes.windll.user32
            hwnd = ctypes.c_void_p(systeme.poignee(self.w))
            if oui:
                u.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
                u.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # HWND_TOPMOST, NOACTIVATE
            else:
                u.ShowWindow(hwnd, 0)  # SW_HIDE
        elif oui:
            self.w.deiconify()
        else:
            self.w.withdraw()

    def _styles_windows(self):
        """Verrouillé : la souris passe à travers. Toujours : absent d'Alt+Tab, ne prend jamais le focus."""
        if not WIN:
            return
        self.w.update_idletasks()
        u, hwnd = ctypes.windll.user32, ctypes.c_void_p(systeme.poignee(self.w))
        style = u.GetWindowLongW(hwnd, -20) | 0x80000 | 0x80 | 0x8000000  # LAYERED, TOOLWINDOW, NOACTIVATE
        style = style | 0x20 if self.verrouille else style & ~0x20  # TRANSPARENT
        u.SetWindowLongW(hwnd, -20, style)
