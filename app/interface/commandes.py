"""Commandes dessinées et animées : navigation, choix, interrupteurs.

customtkinter les fait sauter d'un état à l'autre. Ici le marqueur glisse, et chaque élément a la forme du thème.
Les formes viennent de Pillow (bords lissés), posées sur un Canvas qui n'a plus qu'à les déplacer.
"""
import tkinter as tk
import tkinter.font as tkfont
from functools import lru_cache

from PIL import Image, ImageDraw, ImageTk

from interface import animation
from interface.themes import C, melange, police_canvas, titre
from interface.widgets import echelle_ui

K = 4


@lru_cache(maxsize=64)
def _plaque(w, h, rayon, couleur, fond, bord="", trait=0, pente=0):
    """Rectangle arrondi (ou penché) lissé, sur la couleur de fond du parent."""
    im = Image.new("RGB", (w * K, h * K), fond)
    d = ImageDraw.Draw(im)
    if pente:
        d.polygon([(pente * K, 0), (w * K, 0), ((w - pente) * K, h * K), (0, h * K)], fill=couleur)
    else:
        d.rounded_rectangle([0, 0, w * K - 1, h * K - 1], radius=min(rayon, h / 2) * K, fill=couleur,
                            outline=bord or None, width=round(trait * K) if bord else 0)
    return im.resize((w, h), Image.LANCZOS)


def _photo(im):
    return ImageTk.PhotoImage(im)


class Nav(tk.Canvas):
    """Navigation verticale. Le marqueur du thème (C.nav) glisse d'un élément à l'autre."""

    def __init__(self, parent, elements, commande, largeur, taille=14, hauteur=38, fond=None):
        """`elements` : [(clé, nom, fonction(couleur, taille) -> image Pillow ou None)…]"""
        s = self.s = echelle_ui(parent)
        self.fond, self.commande, self.elements = fond or C.BG, commande, elements
        self.h, self.w = round(hauteur * s), round(largeur * s)
        super().__init__(parent, bg=self.fond, highlightthickness=0, width=self.w, height=self.h * len(elements), cursor="hand2")
        self.actif, self.pos, self.survole = None, None, None
        f = police_canvas(taille, "titre" if C.capitales else "ui", s, not C.capitales and C.nav != "invite")
        self.police = (f[0], f[1], "normal" if C.nav != "pilule" else f[2])
        self.x_icone = round({"voyant": 24, "barre": 18, "invite": 0, "souligne": 6}.get(C.nav, 12) * s)
        self.x_texte = self.x_icone + round((30 if C.nav != "invite" else 22) * s)
        if C.nav == "pilule":
            self.police = police_canvas(taille, "ui", s, False)
        self._dessin_marqueur(s)
        self.lignes = []
        n = round((taille + 4) * s)
        for i, (cle, nom, icone) in enumerate(elements):
            y = i * self.h + self.h // 2
            survol = self.create_rectangle(0, i * self.h + 1, self.w, (i + 1) * self.h - 1, outline="", fill="")
            images, item = (), None
            if icone and C.nav != "invite":
                images = tuple(_photo(icone(c, n)) for c in (C.MUTED, self._encre(1)))
                item = self.create_image(self.x_icone, y, anchor="w", image=images[0])
            t = self.create_text(self.x_texte, y, anchor="w", text=nom.lower() if C.nav == "invite" else titre(nom),
                                 font=self.police, fill=C.TXT2)
            voyant = None
            if C.nav == "voyant":
                r = 4 * s
                voyant = self.create_oval(5 * s, y - r, 5 * s + 2 * r, y + r, fill=C.TRACK, outline="")
            self.lignes.append((survol, item, t, images, voyant))
        self.tag_raise("marque") if C.nav in ("barre", "invite", "souligne") else None
        self.bind("<Motion>", lambda e: self._survoler(self._ligne(e.y)))
        self.bind("<Leave>", lambda e: self._survoler(None))
        self.bind("<Button-1>", lambda e: self.commande(self.elements[self._ligne(e.y)][0]))
        if C.nav == "invite":
            self._clignoter(True)

    def _ligne(self, y):
        return max(0, min(len(self.elements) - 1, int(y // self.h)))

    @staticmethod
    def _encre(part):
        """Couleur du texte selon sa distance au marqueur : 0 loin, 1 dessous."""
        but = {"bloc": C.ON_ACC, "invite": C.ACC_T, "barre": C.ACC_T}.get(C.nav, C.TXT)
        return melange(C.TXT2, but, part)

    def _dessin_marqueur(self, s):
        m = round(1 * s)
        if C.nav in ("pilule", "bloc"):
            pente = round(self.h * .2) if C.nav == "bloc" else 0
            self.image_marque = _photo(_plaque(self.w, self.h - 2 * m, C.bouton * s, C.BANDE if C.nav == "pilule" else C.ACC, self.fond, pente=pente))
            self.create_image(0, m, anchor="nw", image=self.image_marque, tags="marque")
            self.dy = m
        elif C.nav == "barre":
            self.create_rectangle(0, 0, round(3 * s), round(self.h * .62), fill=C.ACC, outline="", tags="marque")
            self.dy = round(self.h * .19)
        elif C.nav == "invite":
            self.create_text(round(4 * s), 0, anchor="nw", text=">", font=self.police, fill=C.ACC_T, tags="marque")
            self.dy = round((self.h - tkfont.Font(font=self.police).metrics("linespace")) / 2)
        elif C.nav == "souligne":
            self.create_rectangle(0, 0, 10, max(2, round(2 * s)), fill=C.TXT, outline="", tags="marque")
            self.dy = round(self.h * .80)

    def montrer(self, cle):
        but = next(i for i, e in enumerate(self.elements) if e[0] == cle)
        self.actif = cle
        depart = self.pos
        if depart is None:
            self._placer(but)
        else:
            animation.animer(f"nav{id(self)}", 240, lambda t: self._placer(depart + (but - depart) * t))

    def _placer(self, pos):
        """`pos` peut être entre deux éléments, pendant le trajet."""
        self.pos = pos
        y = pos * self.h + getattr(self, "dy", 0)
        if C.nav == "souligne":
            i = max(0, min(len(self.lignes) - 1, round(pos)))
            x0, _, x1, _ = self.bbox(self.lignes[i][2])
            self.coords("marque", x0, y, x1, y + max(2, round(2 * self.s)))
        elif C.nav == "barre":
            self.coords("marque", 0, y, round(3 * self.s), y + round(self.h * .62))
        elif C.nav != "voyant":
            self.coords("marque", round(4 * self.s) if C.nav == "invite" else 0, y)
        for i, (_, icone, t, images, voyant) in enumerate(self.lignes):
            part = max(0.0, 1 - abs(i - pos))
            self.itemconfig(t, fill=self._encre(part))
            if icone:
                self.itemconfig(icone, image=images[part > .5])
            if voyant:
                self.itemconfig(voyant, fill=melange(C.TRACK, C.ACC, part))
            if C.nav == "invite":
                nom = self.elements[i][1].lower()
                self.itemconfig(t, text=nom + ("_" if part > .5 and self._curseur else ""))

    _curseur = True

    def _clignoter(self, oui):
        """Le curseur du thème Terminal."""
        if not self.winfo_exists():
            return
        self._curseur = oui
        if self.pos is not None:
            self._placer(self.pos)
        if animation.moteur.actif:
            self.after(530, lambda: self._clignoter(not self._curseur))

    def _survoler(self, i):
        if i == self.survole:
            return
        for j in (self.survole, i):
            if j is not None:
                on = j == i and self.elements[j][0] != self.actif
                self.itemconfig(self.lignes[j][2], fill=C.TXT if on else self._encre(max(0.0, 1 - abs(j - (self.pos or 0)))))
        self.survole = i


class Segments(tk.Canvas):
    """Choix parmi quelques options, toutes visibles ; la sélection glisse. `commande` reçoit le numéro."""

    def __init__(self, parent, noms, actif, commande, hauteur=32, fond=None):
        s = echelle_ui(parent)
        self.commande, self.fond = commande, fond or C.PANEL
        noms = [titre(n) for n in noms]
        f = police_canvas(12, "ui", s)
        mesure = tkfont.Font(font=f)
        marge, m = round((14 if C.nav != "invite" else 10) * s), round(3 * s)
        larg = [mesure.measure(n) + 2 * marge for n in noms]
        W, H = sum(larg) + 2 * m, round(hauteur * s)
        super().__init__(parent, bg=self.fond, highlightthickness=0, width=W, height=H, cursor="hand2")
        creux = C.BG if C.BG != self.fond else C.FIELD
        self._fond = _photo(_plaque(W, H, C.bouton * s, creux, self.fond, C.BORDER if C.filet else "", s))
        self.create_image(0, 0, anchor="nw", image=self._fond)
        self.x = [m + sum(larg[:i]) for i in range(len(noms))]
        self.larg, self.m, self.h, self.s, self.creux = larg, m, H - 2 * m, s, creux
        self.marque = self.create_image(0, m, anchor="nw")
        self.textes = [self.create_text(x + l / 2, H / 2, text=n, font=f) for x, l, n in zip(self.x, larg, noms)]
        self.actif = actif
        self._placer(self.x[actif], larg[actif])
        self.bind("<Button-1>", self._clic)

    def _placer(self, x, l):
        self._image = _photo(_plaque(max(4, round(l)), self.h, max(0, C.bouton - 2) * self.s, C.BANDE if not C.filet else C.TXT, self.creux))
        self.itemconfig(self.marque, image=self._image)
        self.coords(self.marque, x, self.m)
        for x0, l0, t in zip(self.x, self.larg, self.textes):
            part = max(0.0, 1 - abs((x + l / 2) - (x0 + l0 / 2)) / l0)
            self.itemconfig(t, fill=melange(C.TXT2, C.TXT if not C.filet else C.BG, part))

    def _clic(self, e):
        i = next((i for i in range(len(self.x)) if e.x < self.x[i] + self.larg[i]), len(self.x) - 1)
        if i != self.actif:
            self.choisir(i)
            self.commande(i)

    def choisir(self, i):
        x0, l0, x1, l1 = self.x[self.actif], self.larg[self.actif], self.x[i], self.larg[i]
        self.actif = i
        animation.animer(f"seg{id(self)}", 200, lambda t: self._placer(x0 + (x1 - x0) * t, l0 + (l1 - l0) * t))


class Interrupteur(tk.Canvas):
    """Oui / non, à la forme du thème. `commande` reçoit la nouvelle valeur."""

    def __init__(self, parent, valeur, commande, fond=None):
        s = self.s = echelle_ui(parent)
        self.w, self.h = round(42 * s), round(22 * s)
        self.fond, self.valeur, self.commande, self.pos = fond or C.PANEL, bool(valeur), commande, float(bool(valeur))
        super().__init__(parent, bg=self.fond, highlightthickness=0, width=self.w, height=self.h, cursor="hand2")
        self.item = self.create_image(0, 0, anchor="nw")
        self._dessiner(self.pos)
        self.bind("<Button-1>", lambda e: self._clic())

    def _clic(self):
        self.valeur = not self.valeur
        a, b = self.pos, float(self.valeur)
        animation.animer(f"int{id(self)}", 190, lambda t: self._dessiner(a + (b - a) * t))
        self.commande(self.valeur)

    def _dessiner(self, p):
        self.pos = p
        self.image = _photo(_interrupteur(self.w, self.h, round(p * 24), self.fond, C.cle, C.clair))
        self.itemconfig(self.item, image=self.image)


@lru_cache(maxsize=128)
def _interrupteur(w, h, etape, fond, cle, clair):
    """Image de l'interrupteur à 0…24 vingt-quatrièmes du trajet."""
    p, k = etape / 24, K
    im = Image.new("RGB", (w * k, h * k), fond)
    d = ImageDraw.Draw(im)
    W, H = w * k, h * k
    rail, bouton = melange(C.TRACK, C.ACC, p), melange(C.MUTED, C.ON_ACC if C.cle != "sakura" else "#ffffff", p)
    if cle == "neon":  # [ x ]
        e = max(k, round(1.4 * k))
        d.rectangle([0, 0, W - 1, H - 1], outline=melange(C.BORDER2, C.ACC, p), width=e)
        q = H * .30
        x = H / 2 + (W - H) * p
        d.rectangle([x - q, H / 2 - q, x + q, H / 2 + q], fill=melange(C.MUTED, C.ACC_T, p))
    elif cle == "braise":  # bascule penchée
        pe = H * .28
        d.polygon([(pe, 0), (W, 0), (W - pe, H), (0, H)], fill=rail)
        l = W * .46
        x = H * .08 + (W - l - H * .16) * p
        d.polygon([(x + pe * .8, H * .14), (x + l, H * .14), (x + l - pe * .8, H * .86), (x, H * .86)], fill=bouton)
    elif cle in ("glace", "ambre"):  # curseur carré
        r = H * (.12 if cle == "glace" else .24)
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=rail)
        q = H * .16
        x = q + (W - H) * p
        d.rounded_rectangle([x, q, x + H - 2 * q, H - q], radius=max(1, r - q / 2), fill=bouton)
    elif cle == "mono":  # un trait et un point
        d.line([(H / 2, H / 2), (W - H / 2, H / 2)], fill=melange(C.TRACK, C.TXT, p), width=round(2 * k))
        x, q = H / 2 + (W - H) * p, H * .34
        d.ellipse([x - q, H / 2 - q, x + q, H / 2 + q], fill=C.TXT if p > .5 else fond, outline=melange(C.MUTED, C.TXT, p), width=round(1.6 * k))
    else:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=H / 2, fill=rail)
        q = H * .15
        etire = H * .30 * (1 - abs(2 * p - 1))  # le bouton s'étire pendant le trajet
        x = q + (W - H) * p - etire * p
        d.rounded_rectangle([x, q, x + H - 2 * q + etire, H - q], radius=H / 2 - q, fill=bouton)
    return im.resize((w, h), Image.LANCZOS)


def vider_memoire():
    """Les couleurs viennent du thème : on oublie tout quand il change."""
    _plaque.cache_clear()
    _interrupteur.cache_clear()
