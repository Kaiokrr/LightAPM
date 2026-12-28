"""Les éléments de l'interface, à la forme du thème en cours, et de quoi les disposer.

    Texte, Dessin, Bouton, Interrupteur, Segments, Curseur, Champ, Liste, Nav    ce qu'on voit
    Flux      pose les éléments de haut en bas dans une zone
    Groupe    une carte de réglages : un titre, puis des lignes « libellé … contrôle »
"""
import webbrowser
from functools import lru_cache

from PIL import Image, ImageDraw

from interface.decors import illustration
from interface.embleme import tuile
from interface.icones import image as icone
from interface.scene import Element, Zone
from interface.surface import Peintre, couper, largeur_texte, ligne_de_base, masque_texte, police_pil, tamponner
from interface.themes import C, melange, police_canvas, titre
from noyau.langue import T

LARGEUR = 210  # largeur commune des contrôles : tout s'aligne à droite
K = 4


def px(v):
    """Une taille de l'interface, en pixels de cet écran."""
    return round(v * C.s)


def pol(taille, genre="ui", gras=False):
    return police_canvas(taille, genre, C.s, gras)


# ---------- Formes ----------
@lru_cache(maxsize=256)
def _coins(r, couleur, fond, bord, trait):
    """Un petit carré très arrondi : ses quatre coins servent à toutes les cartes de la même forme."""
    n = max(2, 2 * r + 2)
    im = Image.new("RGB", (n * K, n * K), fond)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, n * K - 1, n * K - 1], radius=r * K, fill=couleur, outline=bord or None,
                                         width=trait * K if bord else 0)
    return im.reduce(K)


def plaque(w, h, rayon, couleur, fond, bord="", trait=0):
    """Rectangle arrondi, lissé. Seuls les coins demandent du travail : une grande carte coûte autant qu'une petite."""
    r, trait = round(min(rayon, h / 2, w / 2)), round(trait) if bord else 0
    im = Image.new("RGB", (w, h), couleur)
    if trait:
        im.paste(bord, (0, 0, w, h))
        im.paste(couleur, (trait, trait, max(trait, w - trait), max(trait, h - trait)))
    if r > 0:
        c = _coins(r, couleur, fond, bord if trait else "", trait)
        n = c.width
        for x, y, a, b in ((0, 0, 0, 0), (w - r, 0, n - r, 0), (0, h - r, 0, n - r), (w - r, h - r, n - r, n - r)):
            im.paste(c.crop((a, b, a + r, b + r)), (x, y))
    return im


@lru_cache(maxsize=64)
def penchee(w, h, couleur, fond, pente):
    im = Image.new("RGB", (w * K, h * K), fond)
    ImageDraw.Draw(im).polygon([(pente * K, 0), (w * K, 0), ((w - pente) * K, h * K), (0, h * K)], fill=couleur)
    return im.reduce(K)


def vider_memoire():
    """Oublie toutes les images gardées pour aller plus vite."""
    for f in (_coins, penchee, _interrupteur, _rond, icone, masque_texte, largeur_texte):
        f.cache_clear()
    for f in illustration.toutes:
        f.oublier()


class Carte(Element):
    """Le fond d'un bloc de contenu. Le thème Encre remplace les cadres par un simple filet en haut."""

    def __init__(self, w, h, avant=False):
        super().__init__(w, h)
        self.avant = avant

    def dessiner(self):
        return fond_carte(self.w, self.h, self.avant)


def fond_carte(w, h, avant=False, survol=0.0):
    if C.filet:
        im = Image.new("RGB", (w, h), C.PANEL)
        im.paste(C.TXT, (0, 0, w, px(2 if avant or survol > .5 else 1)))
        return im
    bord = melange(C.BORDER2 if avant else C.BORDER, C.ACC, survol) if C.trait or survol or avant else ""
    return plaque(w, h, C.rayon * C.s, C.FIELD if avant else C.PANEL, C.BG, bord, max(1, px(max(1, C.trait))))


# ---------- Texte ----------
def lignes(t, f, largeur):
    """Coupe un texte en lignes qui tiennent dans `largeur` pixels."""
    if not largeur or largeur_texte(t, f) <= largeur:
        return [t]
    out, ligne = [], ""
    for mot in t.split(" "):
        essai = f"{ligne} {mot}" if ligne else mot
        if ligne and largeur_texte(essai, f) > largeur:
            out.append(ligne)
            ligne = mot
        else:
            ligne = essai
    return out + [ligne]


class Texte(Element):
    """`largeur` : retour à la ligne automatique. `lien` : page web ouverte au clic."""

    def __init__(self, contenu, taille=13, gras=False, couleur=None, genre="ui", largeur=0, maxi=0, lien=None):
        self.f, self.couleur, self.largeur, self.maxi = pol(taille, genre, gras), couleur or C.TXT, px(largeur), maxi
        super().__init__(1, 1)
        self.reactif, self.lien = bool(lien), lien
        self._mesurer(contenu)

    def _mesurer(self, contenu):
        self.contenu = couper(contenu, self.f, self.maxi) if self.maxi else contenu
        self.lignes = lignes(self.contenu, self.f, self.largeur and self.largeur - 2)
        haut, bas = police_pil(self.f).getmetrics()
        self.pas = max(round(abs(self.f[1]) * 1.4), haut + bas)
        self.w = max(1, *(round(largeur_texte(l, self.f)) + 2 for l in self.lignes))
        self.h = max(1, self.pas * len(self.lignes))

    def dessiner(self):
        couleur = melange(self.couleur, C.ACC_T, self.survol) if self.reactif else self.couleur
        im, m = Image.new("RGBA", (self.w, self.h), couleur), Image.new("L", (self.w, self.h))
        for i, l in enumerate(self.lignes):
            masque, dx, dy = masque_texte(l, self.f) if l else (None, 0, 0)
            if masque:
                m.paste(masque, (max(0, dx), round(ligne_de_base(self.f, self.pas * (i + .5))) + dy))
        im.putalpha(m)
        return im

    def ecrire(self, contenu, couleur=None):
        if contenu != self.contenu or couleur and couleur != self.couleur:
            if self.zone:
                self.zone.salir(self)
            droite, self.couleur = self.x + self.w, couleur or self.couleur
            self._mesurer(contenu)
            if self.ancre == "e":
                self.x = droite - self.w
            self.changer()

    def appuyer(self, x, y):
        webbrowser.open(self.lien)


# ---------- Dessin libre ----------
class Dessin(Element):
    """`peindre(p, w, h, s)` dessine sur un Peintre, ou renvoie directement une image.

    `entree` : durée de l'animation d'apparition ; le dessin lit son avancement (0 à 1) dans `p.avance`."""

    def __init__(self, w, h, peindre, fond=None, k=2, clic=None, entree=0, delai=0):
        super().__init__(w, h)
        self.peindre, self.fond, self.k, self.clic = peindre, fond or C.BG, k, clic
        self.reactif, self.avance, self._entree = bool(clic), 0.0 if entree else 1.0, (entree, delai)

    def pose(self):
        if self._entree[0]:
            self.rejouer(*self._entree)
            self._entree = (0, 0)

    def dessiner(self):
        p = Peintre(self.w, self.h, self.fond, self.k)
        p.avance, p.survol = self.avance, self.survol
        r = self.peindre(p, self.w, self.h, C.s)
        return r if isinstance(r, Image.Image) else p.finir()

    def rejouer(self, duree, delai=0):
        def pas(t):
            self.avance = t
            self.changer()
        self.avance = 0.0
        self.animer("entree", duree, pas, delai=delai)

    def appuyer(self, x, y):
        self.clic()


def ligne_carte(w, hauteur, dessiner, clic=None, entree=0, delai=0):
    """Une ligne de liste dans un cadre, dont la bordure réagit à la souris."""
    def peindre(p, w, h, s):
        dessiner(p, w, h, s)
        im, x, y = fond_carte(w, h, survol=p.survol), 0 if C.filet else px(14), px(3)
        im.paste(p.finir().crop((x, y, w - x, h - y)), (x, y))
        return im
    return Dessin(w, px(hauteur), peindre, C.PANEL, 2, clic, entree, delai)


def rang_chiffres(w, valeurs, taille, hauteur, fond=None, filets=False):
    """Des chiffres clés côte à côte. `valeurs()` renvoie [(valeur, libellé, couleur)…]."""
    def peindre(p, w, h, s):
        v, f, g = valeurs(), pol(taille, "chiffre", True), pol(12)
        for i, (val, lib, coul) in enumerate(v):
            x = round(w * i / len(v))
            if filets and i:
                p.create_rectangle(x, 4 * s, x + 1, h - 4 * s, fill=C.BORDER)
                x += 17 * s
            p.create_text(x, h * .36, text=str(val), font=f, fill=coul, anchor="w")
            p.create_text(x, h - 10 * s, text=lib, font=g, fill=C.MUTED, anchor="w")
    return Dessin(w, px(hauteur), peindre, fond, 1)


# ---------- Boutons ----------
class Bouton(Element):
    """genre : plein (action principale), trait, discret, danger. `icone` : (nom, couleur, taille)."""
    reactif = True

    def __init__(self, contenu, commande=None, genre="trait", largeur=LARGEUR, hauteur=32, icone=None, fond=None, etire=False):
        self.contenu, self.commande, self.icone, self.fond = titre(contenu), commande, icone, fond or C.PANEL
        creux = C.PANEL if C.filet else C.BG
        self.plein, self.vif, self.encre, self.bord = {
            "plein": (C.ACC, C.ACC_H, C.ON_ACC, ""), "trait": (creux, C.TRACK, C.TXT, C.BORDER2),
            "discret": (self.fond, melange(self.fond, C.TXT, .14), C.TXT2, ""),
            "danger": (creux, C.DANGER_FOND, C.DANGER, C.BORDER)}[genre]
        self.f, self.mini, self.etire, self.eteint = pol(13, "ui", genre == "plein"), largeur, etire, False
        super().__init__(self._largeur(), px(hauteur))

    def _largeur(self):
        libre = largeur_texte(self.contenu, self.f) + (28 + (24 if self.icone else 0)) * C.s if self.contenu else 0
        return px(self.mini) if self.etire else round(max(self.mini * C.s, libre))

    def dessiner(self):
        fond, survol = self.plein, self.vif
        if self.eteint:
            fond = survol = melange(fond, self.fond, .55)
        im = plaque(self.w, self.h, C.bouton * C.s, melange(fond, survol, self.survol), self.fond, self.bord, px(max(1, C.trait)))
        t = couper(self.contenu, self.f, self.w - 12 * C.s) if self.contenu else ""
        large, x = largeur_texte(t, self.f) if t else 0, self.w / 2
        if self.icone:
            nom, couleur, n = self.icone
            dessin = icone(nom, couleur, px(n))
            if t:
                x += (dessin.width + 8 * C.s) / 2
            gauche = x - large / 2 - 8 * C.s - dessin.width if t else (self.w - dessin.width) / 2
            im.paste(dessin, (round(gauche), (self.h - dessin.height) // 2), dessin)
        tamponner(im, x - large / 2, ligne_de_base(self.f, self.h / 2), t, self.f, melange(self.encre, fond, .4) if self.eteint else self.encre)
        return im

    def regler(self, **kw):
        """Change ce qui est affiché : contenu, icone, plein, vif, encre, eteint, commande."""
        for cle, v in kw.items():
            setattr(self, cle, titre(v) if cle == "contenu" else v)
        if self._largeur() != self.w:
            self.redimensionner(self._largeur())
        self.changer()

    def appuyer(self, x, y):
        if self.commande and not self.eteint:
            self.commande()


def confirmer(b, action):
    """Bouton à deux clics : le premier demande « Confirmer ? », pour éviter les accidents."""
    initial, plein, etat = b.contenu, b.plein, {"arme": False}

    def desarmer():
        etat["arme"] = False
        b.regler(contenu=initial, plein=plein)

    def clic():
        if etat["arme"]:
            desarmer()
            action()
        else:
            etat["arme"] = True
            b.regler(contenu=T("Confirm?", "Confirmer ?"), plein=C.DANGER_FOND)
            b.zone.scene.after(3000, desarmer)
    b.commande = clic
    return b


# ---------- Interrupteur ----------
class Interrupteur(Element):
    """Oui / non, à la forme du thème. `commande` reçoit la nouvelle valeur."""
    reactif = True

    def __init__(self, valeur, commande, fond=None):
        super().__init__(px(42), px(22))
        self.valeur, self.commande, self.pos, self.fond = bool(valeur), commande, float(bool(valeur)), fond or C.PANEL

    def dessiner(self):
        return _interrupteur(self.w, self.h, round(self.pos * 24), self.fond, C.cle, C.clair)

    def _survoler(self, but):
        pass

    def appuyer(self, x, y):
        self.valeur = not self.valeur
        a, b = self.pos, float(self.valeur)

        def pas(t):
            self.pos = a + (b - a) * t
            self.changer()
        self.animer("int", 190, pas)
        self.commande(self.valeur)


@lru_cache(maxsize=256)
def _interrupteur(w, h, etape, fond, cle, clair):
    """Image de l'interrupteur à 0…24 vingt-quatrièmes du trajet."""
    p, k = etape / 24, K
    im = Image.new("RGB", (w * k, h * k), fond)
    d = ImageDraw.Draw(im)
    W, H = w * k, h * k
    rail, bouton = melange(C.TRACK, C.ACC, p), melange(C.MUTED, C.ON_ACC if cle != "sakura" else "#ffffff", p)
    if cle == "neon":  # [ x ]
        d.rectangle([0, 0, W - 1, H - 1], outline=melange(C.BORDER2, C.ACC, p), width=max(k, round(1.4 * k)))
        q, x = H * .30, H / 2 + (W - H) * p
        d.rectangle([x - q, H / 2 - q, x + q, H / 2 + q], fill=melange(C.MUTED, C.ACC_T, p))
    elif cle == "braise":  # bascule penchée
        pe, l = H * .28, W * .46
        d.polygon([(pe, 0), (W, 0), (W - pe, H), (0, H)], fill=rail)
        x = H * .08 + (W - l - H * .16) * p
        d.polygon([(x + pe * .8, H * .14), (x + l, H * .14), (x + l - pe * .8, H * .86), (x, H * .86)], fill=bouton)
    elif cle in ("glace", "ambre"):  # curseur carré
        r, q = H * (.12 if cle == "glace" else .24), H * .16
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=rail)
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
    return im.reduce(k)


# ---------- Choix visibles ----------
class Segments(Element):
    """Choix parmi quelques options, toutes visibles ; la sélection glisse. `commande` reçoit le numéro."""
    reactif = True

    def __init__(self, noms, actif, commande, hauteur=32, fond=None):
        self.noms, self.actif, self.commande, self.fond = [titre(n) for n in noms], actif, commande, fond or C.PANEL
        self.f, marge, self.m = pol(12), (14 if C.nav != "invite" else 10) * C.s, px(3)
        self.larg = [round(largeur_texte(n, self.f) + 2 * marge) for n in self.noms]
        self.xs = [self.m + sum(self.larg[:i]) for i in range(len(self.noms))]
        super().__init__(sum(self.larg) + 2 * self.m, px(hauteur))
        self.marque = self.xs[actif], self.larg[actif]
        self.creux = C.BG if C.BG != self.fond else C.FIELD

    def dessiner(self):
        im = plaque(self.w, self.h, C.bouton * C.s, self.creux, self.fond, C.BORDER if C.filet else "", C.s)
        x, l = self.marque
        im.paste(plaque(max(4, round(l)), self.h - 2 * self.m, max(0, C.bouton - 2) * C.s, C.TXT if C.filet else C.BANDE, self.creux), (round(x), self.m))
        for x0, l0, n in zip(self.xs, self.larg, self.noms):
            part = max(0.0, 1 - abs((x + l / 2) - (x0 + l0 / 2)) / l0)
            tamponner(im, x0 + (l0 - largeur_texte(n, self.f)) / 2, ligne_de_base(self.f, self.h / 2), n, self.f,
                      melange(C.TXT2, C.BG if C.filet else C.TXT, part))
        return im

    def _survoler(self, but):
        pass

    def appuyer(self, x, y):
        i = next((i for i in range(len(self.xs)) if x < self.xs[i] + self.larg[i]), len(self.xs) - 1)
        if i == self.actif:
            return
        self.actif, (x0, l0) = i, self.marque

        def pas(t):
            self.marque = x0 + (self.xs[i] - x0) * t, l0 + (self.larg[i] - l0) * t
            self.changer()
        self.animer("seg", 200, pas)
        self.commande(i)


# ---------- Curseur ----------
class Curseur(Element):
    """Une valeur entre `a` et `b`, qu'on glisse. `commande` reçoit la valeur à chaque cran."""
    reactif = True

    def __init__(self, valeur, a, b, pas, fmt, commande, largeur=LARGEUR, fond=None):
        super().__init__(px(largeur), px(30))
        self.a, self.b, self.cran, self.fmt, self.commande, self.fond = a, b, pas, fmt, commande, fond or C.PANEL
        self.valeur = max(a, min(b, valeur))
        self.r = 8 * C.s
        self.x1 = self.w - 58 * C.s - self.r  # la valeur est écrite à droite

    def dessiner(self):
        p = Peintre(self.w, self.h, self.fond, 3)
        s, y, r = C.s, self.h / 2, self.r
        x = r + (self.x1 - r) * (self.valeur - self.a) / (self.b - self.a)
        bout = "round" if C.rayon else "butt"
        e = (2 if C.filet or C.barres == "fines" else 5) * s
        p.create_line(e / 2, y, self.x1 + r - e / 2, y, width=e, fill=C.TRACK, capstyle=bout)
        p.create_line(e / 2, y, max(x, e), y, width=e, fill=C.TXT if C.filet else C.ACC, capstyle=bout)
        q, coul = r * (.86 + .14 * self.survol), melange(C.TXT if C.filet else C.ACC_T, C.TXT, self.survol)
        if C.barres == "penchees":
            p.create_polygon(x - q * .3, y - q, x + q * .9, y - q, x + q * .3, y + q, x - q * .9, y + q, fill=coul)
        elif C.rayon > 6 or C.filet:
            p.create_oval(x - q, y - q, x + q, y + q, fill=coul)
        else:
            p.rond(x - q * .55, y - q, x + q * .55, y + q, 2 * s if C.rayon else 0, coul)
        p.create_text(self.w, y, text=self.fmt(self.valeur), font=pol(13, "ui", True), fill=C.TXT if C.filet else C.ACC_T, anchor="e")
        return p.finir()

    def appuyer(self, x, y):
        self.glisser(x, y)

    def glisser(self, x, y):
        part = max(0.0, min(1.0, (x - self.r) / (self.x1 - self.r)))
        v = max(self.a, min(self.b, round((self.a + part * (self.b - self.a)) / self.cran) * self.cran))
        if v != self.valeur:
            self.valeur = v
            self.changer()
            self.commande(v)


# ---------- Saisie ----------
class Champ(Element):
    """Un texte à modifier. `change(texte)` à chaque lettre, `fini()` quand on a terminé."""
    reactif, curseur = True, "xterm"

    def __init__(self, valeur, change, largeur=LARGEUR, hauteur=32, fini=None, valider=None, maxi=60, vide=""):
        super().__init__(px(largeur), px(hauteur))
        self.vide = vide  # ce qui s'affiche en gris quand rien n'est écrit
        self.valeur, self.change, self.fini, self.valider, self.maxi, self.ouvert = valeur, change, fini, valider, maxi, False
        self.f, self.fond, self.creux = pol(13), C.PANEL, C.PANEL if C.filet else C.BG
        self.reserve = 0

    def dessiner(self):
        bord = C.ACC if self.ouvert else melange(C.BORDER2, C.ACC, self.survol * .6)
        im = plaque(self.w, self.h, C.bouton * C.s, self.creux, self.fond, bord, px(1))
        t = couper(self.valeur or self.vide, self.f, self.w - 24 * C.s - self.reserve)
        tamponner(im, 12 * C.s, ligne_de_base(self.f, self.h / 2), t, self.f, C.TXT if self.valeur else C.DIM)
        return im

    def appuyer(self, x, y):
        self.ecrire()

    def ecrire(self):
        self.ouvert = True
        self.changer()
        self.zone.scene.saisir(self, (px(11), px(5), self.w - px(11) - self.reserve, self.h - px(5)), self.f, C.TXT, self.creux, self.valeur,
                               self._tape, self._fini, self.valider, self.maxi)

    def _tape(self, t):
        self.valeur = t
        self.change(t)

    def _fini(self):
        self.ouvert = False
        self.changer()
        if self.fini:
            self.fini()


class Liste(Champ):
    """Un choix dans une longue liste, qui s'ouvre par-dessus. On peut aussi écrire son choix."""

    def __init__(self, valeur, valeurs, commande, largeur=LARGEUR):
        super().__init__(valeur, lambda t: None, largeur, fini=lambda: commande(self.valeur))
        self.valeurs, self.commande, self.reserve = valeurs, commande, px(20)

    def dessiner(self):
        im = super().dessiner()
        fleche = icone("deplier", C.TXT2, px(12))
        im.paste(fleche, (self.w - px(24), (self.h - fleche.height) // 2), fleche)
        return im

    def bouger(self, x, y):
        self.curseur = "xterm" if x < self.w - px(32) else "hand2"

    def appuyer(self, x, y):
        if x < self.w - px(32):
            self.ecrire()
            return
        scene = self.zone.scene
        z, h = Zone(scene, C.PANEL, defile=True, bord=C.BORDER2), px(32)
        x0, y0, x1, y1 = self.zone.cadre(self)
        haut = min(h * len(self.valeurs) + 2, px(32 * 7) + 2)
        z.placer(x0, y1 + px(4) if y1 + px(4) + haut < scene.taille[1] else y0 - px(4) - haut, self.w, haut)
        for i, v in enumerate(self.valeurs):
            z.ajouter(Option(self.w - 2, h, v, v == self.valeur, lambda v=v: self._choisir(v)), 1, 1 + i * h)
        z.finir(1)
        z.aller(h * (self.valeurs.index(self.valeur) - 2) if self.valeur in self.valeurs else 0)
        scene.ouvrir_flottante(z)

    def _choisir(self, v):
        self.zone.scene.fermer_flottante()
        self.valeur = v
        self.changer()
        self.commande(v)


class Option(Element):
    reactif = True

    def __init__(self, w, h, nom, choisie, clic):
        super().__init__(w, h)
        self.nom, self.choisie, self.clic, self.f = nom, choisie, clic, pol(13)

    def dessiner(self):
        im = Image.new("RGB", (self.w, self.h), melange(C.PANEL, C.BANDE, max(self.survol, .55 * self.choisie)))
        tamponner(im, 12 * C.s, ligne_de_base(self.f, self.h / 2), self.nom, self.f, C.ACC_T if self.choisie and not C.filet else C.TXT)
        return im

    def appuyer(self, x, y):
        self.clic()


class Ligne2(Element):
    """Une ligne cliquable : un nom, et un détail dessous."""
    reactif = True

    def __init__(self, w, h, nom, detail, clic):
        super().__init__(w, h)
        self.nom, self.detail, self.clic = nom, detail, clic

    def dessiner(self):
        f, g, m = pol(13, "ui", True), pol(12), px(12)
        im = plaque(self.w, self.h, C.bouton * C.s, C.BG if not C.filet else C.PANEL, C.PANEL, melange(C.BORDER, C.ACC, self.survol), px(1))
        tamponner(im, m, ligne_de_base(f, self.h * .32), couper(self.nom, f, self.w - 2 * m), f, C.TXT)
        tamponner(im, m, ligne_de_base(g, self.h * .70), couper(self.detail, g, self.w - 2 * m), g, C.MUTED)
        return im

    def appuyer(self, x, y):
        self.clic()


# ---------- Navigation ----------
class Nav(Element):
    """Navigation verticale. Le marqueur du thème (C.nav) glisse d'un élément à l'autre."""
    reactif = True

    def __init__(self, elements, actif, commande, largeur, taille=14, hauteur=38, fond=None):
        """`elements` : [(clé, nom, icône)…]"""
        s = C.s
        self.elements, self.commande, self.fond, self.pas_y = elements, commande, fond or C.BG, px(hauteur)
        super().__init__(px(largeur), self.pas_y * len(elements))
        self.cles = [e[0] for e in elements]
        self.pos, self.sous, self.allume = float(self.cles.index(actif)), None, True
        self.f = pol(taille, "ui") if C.nav == "pilule" else (*pol(taille, "titre" if C.capitales else "ui")[:2], "normal")
        self.x_icone = round({"voyant": 24, "barre": 18, "invite": 0, "souligne": 6}.get(C.nav, 12) * s)
        self.x_texte, self.n = self.x_icone + px(30 if C.nav != "invite" else 22), px(taille + 4)

    def pose(self):
        if C.nav == "invite":
            self.zone.scene.after(530, self._clignoter)

    def _clignoter(self):
        """Le curseur du thème Terminal."""
        if self.zone and self.zone.visible:
            self.allume = not self.allume
            self.changer()
            self.zone.scene.after(530, self._clignoter)

    def dessiner(self):
        s, h, im = C.s, self.pas_y, Image.new("RGB", (self.w, self.h), self.fond)
        m, y = px(1), round(self.pos * h)
        if C.nav == "pilule":
            im.paste(plaque(self.w, h - 2 * m, C.bouton * s, C.BANDE, self.fond), (0, y + m))
        elif C.nav == "bloc":
            im.paste(penchee(self.w, h - 2 * m, C.ACC, self.fond, round(h * .2)), (0, y + m))
        elif C.nav == "barre":
            im.paste(C.ACC, (0, y + round(h * .19), px(3), y + round(h * .81)))
        elif C.nav == "invite":
            tamponner(im, 4 * s, y + ligne_de_base(self.f, h / 2), ">", self.f, C.ACC_T)
        elif C.nav == "souligne":
            nom = titre(self.elements[max(0, min(len(self.elements) - 1, round(self.pos)))][1])
            im.paste(C.TXT, (self.x_texte, y + round(h * .8), self.x_texte + round(largeur_texte(nom, self.f)), y + round(h * .8) + px(2)))
        but = {"bloc": C.ON_ACC, "invite": C.ACC_T, "barre": C.ACC_T}.get(C.nav, C.TXT)
        for i, (_, nom, ic) in enumerate(self.elements):
            part, yc = max(0.0, 1 - abs(i - self.pos)), (i + .5) * h
            encre = melange(C.TXT if i == self.sous else C.TXT2, but, part)
            if ic and C.nav != "invite":
                d = icone(ic, melange(C.TXT2 if i == self.sous else C.MUTED, but, 1.0 if part > .5 else 0.0), self.n)
                im.paste(d, (self.x_icone, round(yc - d.height / 2)), d)
            if C.nav == "voyant":
                voyant = _rond(px(8), melange(C.TRACK, C.ACC, round(part, 1)), self.fond)
                im.paste(voyant, (px(5), round(yc - voyant.height / 2)))
            nom = nom.lower() + ("_" if part > .5 and self.allume else "") if C.nav == "invite" else titre(nom)
            tamponner(im, self.x_texte, ligne_de_base(self.f, yc), nom, self.f, encre)
        return im

    def montrer(self, cle):
        but, depart = self.cles.index(cle), self.pos
        if but == depart:
            return

        def pas(t):
            self.pos = depart + (but - depart) * t
            self.changer()
        self.animer("nav", 220, pas)

    def _ligne(self, y):
        return max(0, min(len(self.elements) - 1, int(y // self.pas_y)))

    def bouger(self, x, y):
        if self._ligne(y) != self.sous:
            self.sous = self._ligne(y)
            self.changer()

    def entrer(self):
        pass

    def sortir(self):
        self.sous = None
        self.changer()

    def appuyer(self, x, y):
        self.commande(self.cles[self._ligne(y)])


@lru_cache(maxsize=64)
def _rond(n, couleur, fond):
    im = Image.new("RGB", (n * K, n * K), fond)
    ImageDraw.Draw(im).ellipse([0, 0, n * K - 1, n * K - 1], fill=couleur)
    return im.reduce(K)


class Rond(Element):
    """Petite puce, ronde ou carrée selon le thème."""

    def __init__(self, n, couleur, fond):
        super().__init__(px(n), px(n))
        self.couleur, self.fond = couleur, fond

    def dessiner(self):
        return _rond(self.w, self.couleur, self.fond) if C.rayon else Image.new("RGB", (self.w, self.h), self.couleur)


class Logo(Element):
    """Le logo du thème, sur sa tuile."""

    def __init__(self, n, fond=None):
        super().__init__(n, n)
        self.fond = fond or C.BG

    def dessiner(self):
        im, t = Image.new("RGB", (self.w, self.h), self.fond), tuile(C, self.w)
        im.paste(t, (0, 0), t)
        return im


class Filet(Element):
    def __init__(self, w, h=1, couleur=None):
        super().__init__(w, h)
        self.couleur = couleur or C.TRACK

    def dessiner(self):
        return Image.new("RGB", (self.w, self.h), self.couleur)


# ---------- Disposer ----------
class Bloc:
    """Plusieurs éléments posés ensemble, comme un seul. `enfants` : [(élément, dx, dy)…]"""

    def __init__(self, enfants):
        self.enfants = enfants
        self.w = max(dx + e.w for e, dx, _ in enfants)
        self.h = max(dy + e.h for e, _, dy in enfants)

    @classmethod
    def rang(cls, elements, ecart=8):
        """Côte à côte, centrés en hauteur."""
        haut, x, out = max(e.h for e in elements), 0, []
        for e in elements:
            out.append((e, x, (haut - e.h) // 2))
            x += e.w + px(ecart)
        return cls(out)


class Flux:
    """Pose les éléments de haut en bas."""

    def __init__(self, zone, x, y, w):
        self.zone, self.x, self.y, self.w = zone, x, y, w

    def poser(self, e, x=0, y=0, droite=False):
        """Pose à cet endroit, sans avancer. `droite` : `x` est compté depuis le bord droit."""
        x = self.x + (self.w - x - e.w if droite else x)
        for enfant, dx, dy in e.enfants if isinstance(e, Bloc) else ((e, 0, 0),):
            self.zone.ajouter(enfant, x + dx, self.y + y + dy, "e" if droite else "w")
        return e

    def bas(self, e, avant=0, apres=0, x=0):
        """Pose et avance d'autant."""
        self.y += px(avant)
        self.poser(e, x)
        self.y += e.h + px(apres)
        return e

    def rang(self, gauche, droite=None, avant=0, apres=0, marge=0):
        """Un élément à chaque bout de la ligne, centrés en hauteur."""
        self.y += px(avant)
        haut = max(e.h for e in (gauche, droite) if e)
        for e, d in ((gauche, False), (droite, True)):
            if e:
                self.poser(e, marge, (haut - e.h) // 2, d)
        self.y += haut + px(apres)

    def titre_page(self, nom, sous_titre="", droite=None):
        t = Texte(titre(nom), 25, True, genre="titre", maxi=self.w - (droite.w + px(16) if droite else 0))
        self.poser(t)
        if droite:
            self.poser(droite, 0, max(0, (t.h + px(18) - droite.h) // 2), True)
        self.y += t.h
        if sous_titre:
            self.bas(Texte(sous_titre, 13, couleur=C.MUTED, maxi=self.w - (droite.w + px(16) if droite else 0)), 1)
        self.y += px(16)

    def titre_bloc(self, nom, droite=None, apres=6, marge=0):
        self.rang(titre_bloc(nom), droite, 0, apres, marge)


def titre_bloc(nom):
    return Texte(titre(nom), 14, True, genre="titre" if C.capitales or C.cle == "neon" else "ui")


class Groupe:
    """Carte de réglages. S'utilise avec `with` : le cadre prend la hauteur de ce qu'on y a mis."""

    def __init__(self, flux, nom="", aide="", avant=False, apres=14):
        self.f, self.nom, self.aide, self.avant, self.apres = flux, nom, aide, avant, apres
        self.marge = 0 if C.filet else px(18)

    def __enter__(self):
        f = self.f
        self.y0, self.rang_zone = f.y, len(f.zone.elements)
        self.l, self._premiere, self._vide = f.w - 2 * self.marge, True, True
        f.x, f.w = f.x + self.marge, self.l
        f.y += px(14)
        if self.nom:
            f.bas(titre_bloc(self.nom), 0, 0 if self.aide else 4)
        if self.aide:
            f.bas(Texte(self.aide, 12, couleur=C.MUTED, largeur=min(560, self.l / C.s)), 0, 6)
        return self

    def __exit__(self, *erreur):
        f = self.f
        f.x, f.w = f.x - self.marge, self.l + 2 * self.marge
        if self._vide and self.nom:
            f.y += px(10)
        f.zone.ajouter(Carte(f.w, f.y - self.y0, self.avant), f.x, self.y0, rang=self.rang_zone)
        f.y += px(self.apres)

    def ligne(self, label, controle, aide=None):
        """Renvoie le texte d'aide, modifiable."""
        f = self.f
        if not self._premiere:
            f.bas(Filet(self.l))
        self._premiere = self._vide = False
        libre = self.l - controle.w - px(14)
        dessous = libre < px(120)  # petite fenêtre et grand contrôle : il passe sous le libellé
        large = (self.l if dessous else min(px(330), libre)) / C.s
        nom, info = Texte(label, 13, largeur=large), Texte(aide, 12, couleur=C.MUTED, largeur=large) if aide else None
        gauche = nom.h + (info.h if info else 0)
        haut = (gauche + controle.h + px(6) if dessous else max(gauche, controle.h)) + px(20)
        y = px(10) if dessous else (haut - gauche) // 2
        f.poser(nom, 0, y)
        if info:
            f.poser(info, 0, y + nom.h)
        f.poser(controle, 0, haut - px(10) - controle.h if dessous else (haut - controle.h) // 2, True)
        f.y += haut
        return info

    def libre(self, e, avant=6, apres=14):
        """Pose un élément sur toute la largeur de la carte."""
        self.f.bas(e, avant, apres)
        self._premiere, self._vide = True, False
        return e
