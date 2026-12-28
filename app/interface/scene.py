"""Toute la fenêtre est une seule image, dessinée par l'app.

Windows peint les éléments d'une fenêtre un par un : dès qu'il y en a quelques dizaines, changer de page se voit. Ici il
n'y a qu'une surface. Un clic compose la nouvelle page en mémoire et l'affiche d'un coup, dès l'image suivante.

    Element   un morceau de l'interface : garde son image, la refait seulement quand il change
    Zone      un rectangle de la fenêtre rempli d'éléments, qui peut défiler
    Scene     la surface : assemble les zones, suit la souris, passe d'une page à l'autre en fondu
"""
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from interface import animation
from interface.surface import Ecran
from interface.themes import C, melange
from noyau.chemins import WIN


def croiser(a, b):
    """Rectangle commun à deux rectangles (x0, y0, x1, y1), ou None."""
    r = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return r if r[0] < r[2] and r[1] < r[3] else None


def moins(r, trou):
    """Ce qu'il reste d'un rectangle quand on en retire un autre : jusqu'à quatre morceaux."""
    t = croiser(r, trou)
    if not t:
        return [r]
    morceaux = ((r[0], r[1], r[2], t[1]), (r[0], t[3], r[2], r[3]), (r[0], t[1], t[0], t[3]), (t[2], t[1], r[2], t[3]))
    return [m for m in morceaux if m[0] < m[2] and m[1] < m[3]]


class Element:
    """`dessiner()` renvoie son image, à sa taille. Les coordonnées de la souris sont relatives à l'élément."""
    reactif = False  # répond à la souris
    curseur = "hand2"

    def __init__(self, w, h):
        self.x = self.y = 0
        self.w, self.h = max(1, round(w)), max(1, round(h))
        self.zone, self._image, self.survol, self.ancre = None, None, 0.0, "w"

    def pose(self):
        """L'élément vient d'être ajouté à une zone."""

    def dessiner(self):
        raise NotImplementedError

    def image(self):
        if self._image is None:
            self._image = self.dessiner()
        return self._image

    def changer(self):
        """L'élément n'est plus à jour : il sera redessiné à la prochaine image."""
        self._image = None
        if self.zone:
            self.zone.salir(self)

    def redimensionner(self, w, h=None):
        """Change de taille ; un élément aligné à droite garde son bord droit."""
        if self.zone:
            self.zone.salir(self)
        w = max(1, round(w))
        if self.ancre == "e":
            self.x += self.w - w
        self.w, self.h = w, max(1, round(h or self.h))
        self.changer()

    def animer(self, nom, duree, pas, **kw):
        """Animation propre à l'élément, sans suite s'il a quitté l'écran."""
        animation.animer(f"{nom}{id(self)}", duree, lambda t: self.zone and pas(t), **kw)

    # --- Souris ---
    def entrer(self):
        self._survoler(1.0)

    def sortir(self):
        self._survoler(0.0)

    def _survoler(self, but):
        a = self.survol

        def pas(t):
            self.survol = a + (but - a) * t
            self.changer()
        self.animer("survol", 130, pas)

    def bouger(self, x, y):
        pass

    def appuyer(self, x, y):
        pass

    def glisser(self, x, y):
        pass

    def lacher(self, x, y):
        pass


class Zone:
    def __init__(self, scene, fond=None, defile=False, bord=None):
        self.scene, self.fond, self.defile, self.bord = scene, fond or C.BG, defile, bord
        self.rect, self.elements, self.haut, self.pos = (0, 0, 0, 0), [], 0, 0.0
        self.barre = Barre(self) if defile else None
        self._but = 0.0

    # --- Contenu ---
    def placer(self, x, y, w, h):
        self.rect = round(x), round(y), round(x + w), round(y + h)
        self._borner()

    def ajouter(self, e, x, y, ancre="w", rang=None):
        """`rang` : place dans la pile (0 : tout au fond)."""
        e.x, e.y, e.zone, e.ancre = round(x), round(y), self, ancre
        self.elements.insert(len(self.elements) if rang is None else rang, e)
        self.haut = max(self.haut, e.y + e.h)
        self.salir(e)
        e.pose()
        return e

    def finir(self, marge=0):
        """Tout est posé : règle la barre de défilement. `marge` : espace laissé en bas."""
        self.haut += marge
        self._borner()

    def retirer(self, e):
        if e in self.elements:
            self.salir(e)
            self.elements.remove(e)
            e.zone = None

    def vider(self):
        for e in self.elements:
            e.zone = None
        self.elements, self.haut = [], 0
        self.scene.salir(self.rect)

    @property
    def visible(self):
        return self in self.scene.zones

    def cadre(self, e):
        """Rectangle de l'élément dans la fenêtre."""
        x, y = self.rect[0] + e.x, self.rect[1] + e.y - (0 if e is self.barre else round(self.pos))
        return x, y, x + e.w, y + e.h

    def salir(self, e):
        if self.visible:
            r = croiser(self.cadre(e), self.rect)
            if r:
                self.scene.salir(r)

    def peindre(self, im, r):
        """Assemble la partie `r` de la zone dans l'image de la fenêtre."""
        im.paste(self.fond, r)
        for e in self.elements + ([self.barre] if self.barre and self.barre.utile else []):
            c = self.cadre(e)
            v = croiser(c, r)
            if not v:
                continue
            morceau = e.image()
            if v != c:
                morceau = morceau.crop((v[0] - c[0], v[1] - c[1], v[2] - c[0], v[3] - c[1]))
            im.paste(morceau, v[:2], morceau if morceau.mode == "RGBA" else None)
        if self.bord:
            x0, y0, x1, y1 = self.rect
            for trait in ((x0, y0, x1, y0 + 1), (x0, y1 - 1, x1, y1), (x0, y0, x0 + 1, y1), (x1 - 1, y0, x1, y1)):
                v = croiser(trait, r)
                if v:
                    im.paste(self.bord, v)

    def sous(self, x, y):
        """L'élément le plus haut sous la souris qui réagit."""
        if not (self.rect[0] <= x < self.rect[2] and self.rect[1] <= y < self.rect[3]):
            return None
        for e in ([self.barre] if self.barre and self.barre.utile else []) + self.elements[::-1]:
            c = self.cadre(e)
            if e.reactif and c[0] <= x < c[2] and c[1] <= y < c[3]:
                return e
        return None

    # --- Défilement ---
    @property
    def course(self):
        """De combien la zone peut défiler."""
        return max(0, self.haut - (self.rect[3] - self.rect[1])) if self.defile else 0

    def _borner(self):
        self.pos = self._but = max(0.0, min(self.course, self.pos))
        if self.barre:
            self.barre.ajuster()

    def aller(self, y):
        y = max(0.0, min(self.course, y))
        if round(y) != round(self.pos):
            self.pos = y
            self.barre.ajuster()
            if self.visible:
                self.scene.fermer_saisie()
                self.scene.salir(self.rect)
        self.pos = y

    def rouler(self, de, duree=190):
        """Plusieurs crans de molette s'additionnent en un seul mouvement."""
        cle = f"defile{id(self)}"
        self._but = max(0.0, min(self.course, (self._but if animation.moteur.en_cours(cle) else self.pos) + de))
        a, b = self.pos, self._but
        if abs(a - b) >= 1:
            animation.animer(cle, duree, lambda t: self.aller(a + (b - a) * t))


class Barre(Element):
    """Barre de défilement : discrète, elle s'épaissit sous la souris."""
    reactif, curseur = True, ""

    def __init__(self, zone):
        super().__init__(12 * C.s, 10)
        self.zone, self.prise = zone, None

    @property
    def utile(self):
        return self.zone.course > 0

    def ajuster(self):
        x0, y0, x1, y1 = self.zone.rect
        self.x, self.y, h = x1 - x0 - self.w, 0, max(1, y1 - y0)
        self._pouce = max(30 * C.s, h * h / max(h, self.zone.haut))
        self._debut = (h - self._pouce) * (self.zone.pos / self.zone.course if self.zone.course else 0)
        self.h, self._image = h, None

    def dessiner(self):
        s, l = C.s, (4 + 3 * self.survol) * C.s
        im = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        n, k = max(4, round(self._pouce)), 4
        pouce = Image.new("L", (self.w * k, n * k))
        ImageDraw.Draw(pouce).rounded_rectangle([(self.w - s - l) * k, 0, (self.w - s) * k, n * k - 1], radius=l * k / 2 if C.rayon else 0, fill=255)
        im.paste(melange(C.TRACK, C.BORDER2, self.survol), (0, round(self._debut)), pouce.reduce(k))
        return im

    def appuyer(self, x, y):
        if not self._debut <= y <= self._debut + self._pouce:  # à côté : on y va directement
            self.zone.aller((y - self._pouce / 2) / max(1, self.h - self._pouce) * self.zone.course)
        self.prise = y - self._debut

    def glisser(self, x, y):
        self.zone.aller((y - self.prise) / max(1, self.h - self._pouce) * self.zone.course)


class Scene(tk.Frame):
    def __init__(self, root):
        super().__init__(root, bg="" if WIN else C.BG, highlightthickness=0, bd=0)
        self.root = root
        self.zones, self.flottante = [], None  # la zone flottante (liste déroulante) passe devant tout
        self.taille, self.tampon, self.sales = (1, 1), Image.new("RGB", (1, 1), C.BG), []
        self.dessous = self.saisi = self.saisie = None
        self.fondu, self._pret, self.au_changement_de_taille = None, None, None
        self.clic_fond, self._curseur = None, ""  # clic_fond : clic en dehors de tout élément
        self._cible, self.ecran = self, Ecran(self) if WIN else None
        if not WIN:  # développement hors Windows
            self._cible = tk.Label(self, bd=0)
            self._cible.place(x=0, y=0)
        c = self._cible
        self.bind("<Configure>", self._taille_changee)
        c.bind("<Expose>", lambda e: self._montrer((e.x, e.y, e.x + e.width, e.y + e.height)), add="+")
        c.bind("<Motion>", lambda e: self._bouger(e.x, e.y))
        c.bind("<B1-Motion>", lambda e: self._bouger(e.x, e.y))
        c.bind("<Leave>", lambda e: self._survoler(None))
        c.bind("<Button-1>", self._appuyer)
        c.bind("<ButtonRelease-1>", self._lacher)
        root.bind("<MouseWheel>", self._molette)
        for touche, part in (("<Prior>", -.85), ("<Next>", .85), ("<Home>", -99), ("<End>", 99), ("<Up>", -.12), ("<Down>", .12)):
            root.bind(touche, lambda e, p=part: self._clavier(p))

    def vider(self):
        """Plus rien à montrer : libère la mémoire (la fenêtre est réduite à côté de l'horloge)."""
        self.fermer_tout()
        self.zones, self.sales, self.fondu, self.dessous, self.saisi = [], [], None, None, None
        self.tampon = Image.new("RGB", (1, 1))
        if self.ecran:
            self.ecran.fermer()

    def destroy(self):
        if self._pret is not None:
            self.after_cancel(self._pret)
        if self.ecran:
            self.ecran.fermer()
        super().destroy()

    # ---------- Affichage ----------
    def _taille_changee(self, e):
        if e.width > 1:
            self.dimensionner(e.width, e.height)

    def dimensionner(self, w, h):
        """Fixe la taille. Appelé aussi avant l'ouverture : la fenêtre apparaît alors déjà dessinée."""
        if (w, h) != self.taille:
            self.taille = w, h
            self._agrandir()
            if self.au_changement_de_taille:
                self.au_changement_de_taille()
            self.salir((0, 0, *self.taille))
            self.rafraichir()

    def _agrandir(self):
        """Une image à la taille de la fenêtre, avec ce qui était déjà affiché."""
        im = Image.new("RGB", self.taille, C.BG)
        im.paste(self.tampon, (0, 0))
        self.tampon, self.fondu = im, None
        if self.ecran:
            self.ecran.dimensionner(*self.taille)

    def salir(self, r):
        """Cette partie de la fenêtre est à refaire. Tout ce qui change dans la même image est affiché en une fois."""
        self.sales.append(r)
        if self._pret is None:
            self._pret = self.after_idle(self.rafraichir)

    def rafraichir(self):
        if self._pret is not None:
            self.after_cancel(self._pret)
            self._pret = None
        sales, self.sales = self._regrouper(self.sales), []
        if sales and self.tampon.size != self.taille:
            self._agrandir()
        for r in sales:
            self._assembler(r)
            if self.ecran:
                self.ecran.ecrire(self.tampon.crop(r), r[0], r[1])
            for bout in moins(r, self.fondu["rect"]) if self.fondu else [r]:  # la page en fondu s'affiche à son rythme
                self._montrer(bout)

    def _regrouper(self, rects):
        """Fusionne les rectangles qui se touchent, pour ne rien peindre deux fois."""
        plein, sortie = (0, 0, *self.taille), []
        for r in rects:
            r = croiser(r, plein)
            if not r:
                continue
            restants = []
            for a in sortie:
                if croiser(a, r):
                    r = min(a[0], r[0]), min(a[1], r[1]), max(a[2], r[2]), max(a[3], r[3])
                else:
                    restants.append(a)
            sortie = restants + [r]
        return sortie

    def _assembler(self, r):
        self.tampon.paste(C.BG, r)
        for z in self.zones + ([self.flottante] if self.flottante else []):
            v = croiser(r, z.rect)
            if v:
                z.peindre(self.tampon, v)

    def _montrer(self, r, part=1.0):
        r = croiser(r, (0, 0, *self.taille))
        if not r or not self.winfo_ismapped():
            return
        if self.ecran:
            self.ecran.montrer(r, part)
        else:
            self._photo = ImageTk.PhotoImage(self.tampon)
            self._cible.configure(image=self._photo)

    # ---------- Passer d'une page à l'autre ----------
    def passer(self, rect=None, duree=140):
        """Le contenu de `rect` vient d'être remplacé : la nouvelle page se lit dès la première image, et finit
        d'effacer l'ancienne en quelques autres."""
        rect = croiser(rect or (0, 0, *self.taille), (0, 0, *self.taille))
        self.fondu = f = {"rect": rect, "part": 0.0}
        self.rafraichir()

        def pas(t):
            part = .4 + .6 * t
            if self.fondu is f and part < 1:
                self.rafraichir()
                self._montrer(rect, (part - f["part"]) / (1 - f["part"]))
                f["part"] = part

        def fin():
            if self.fondu is f:
                self.fondu = None
                self.rafraichir()
                self._montrer(rect)

        if animation.moteur.actif and self.ecran:
            pas(0.0)
            animation.animer("passage", duree, pas, fin=fin)
        else:
            fin()

    # ---------- Souris ----------
    def _sous(self, x, y):
        if self.flottante:
            return self.flottante.sous(x, y)
        for z in self.zones[::-1]:
            e = z.sous(x, y)
            if e:
                return e
        return None

    def _local(self, e, x, y):
        c = e.zone.cadre(e)
        return x - c[0], y - c[1]

    def _survoler(self, e):
        if e is self.dessous:
            return
        avant, self.dessous = self.dessous, e
        if avant and avant.zone:
            avant.sortir()
        if e:
            e.entrer()
        self._pointeur(e.curseur if e else "hand2" if self.clic_fond else "")

    def _pointeur(self, forme):
        if forme != self._curseur:
            self._curseur = forme
            self._cible.configure(cursor=forme)

    def _bouger(self, x, y):
        if self.saisi:
            if self.saisi.zone:
                self.saisi.glisser(*self._local(self.saisi, x, y))
            return
        e = self._sous(x, y)
        self._survoler(e)
        if e:
            e.bouger(*self._local(e, x, y))
            self._pointeur(e.curseur)

    def relire_souris(self):
        """La page a changé sous la souris : on regarde ce qui se trouve dessous maintenant."""
        x, y = self._cible.winfo_pointerxy()
        x, y = x - self._cible.winfo_rootx(), y - self._cible.winfo_rooty()
        if 0 <= x < self.taille[0] and 0 <= y < self.taille[1]:
            self._survoler(self._sous(x, y))
        else:
            self._survoler(None)

    def _appuyer(self, ev):
        self.fermer_saisie()
        self.focus_set()
        if self.flottante and not self.flottante.sous(ev.x, ev.y):
            self.fermer_flottante()
            return
        e = self._sous(ev.x, ev.y)
        self._survoler(e)
        self.saisi = e
        if e:
            e.appuyer(*self._local(e, ev.x, ev.y))
        elif self.clic_fond:
            self.clic_fond()

    def _lacher(self, ev):
        e, self.saisi = self.saisi, None
        if e and e.zone:
            e.lacher(*self._local(e, ev.x, ev.y))
        self._bouger(ev.x, ev.y)

    def _zone_a_defiler(self, x=None, y=None):
        if self.flottante:
            return self.flottante
        for z in self.zones[::-1]:
            if z.course and (x is None or z.rect[0] <= x < z.rect[2]):
                return z
        return next((z for z in self.zones if z.course), None)

    def _molette(self, ev):
        if ev.widget.winfo_toplevel() is not self.winfo_toplevel():
            return
        z = self._zone_a_defiler(ev.x_root - self.winfo_rootx())
        if z:
            z.rouler(-ev.delta / 120 * 96 * C.s)

    def _clavier(self, part):
        z = self._zone_a_defiler()
        if z and not self.saisie:
            z.rouler(part * (z.rect[3] - z.rect[1]) if abs(part) < 9 else part * 1e4)

    # ---------- Par-dessus ----------
    def fermer_tout(self):
        """Rien de ce qui est posé par-dessus ne survit à un changement de page."""
        self.fermer_saisie()
        self.fermer_flottante()

    def ouvrir_flottante(self, zone):
        self.fermer_flottante()
        self.flottante = zone
        self.salir(zone.rect)

    def fermer_flottante(self):
        z, self.flottante = self.flottante, None
        if z:
            self.salir(z.rect)

    def saisir(self, element, boite, police, couleur, fond, valeur, change, fini, valider=None, maxi=60):
        """Un vrai champ de texte Windows, posé juste le temps d'écrire (copier-coller, accents… tout marche)."""
        self.fermer_saisie()
        x0, y0, _, _ = element.zone.cadre(element)
        var = tk.StringVar(value=valeur)
        e = tk.Entry(self, textvariable=var, font=police, fg=couleur, bg=fond, insertbackground=couleur, relief="flat", bd=0,
                     highlightthickness=0, selectbackground=C.ACC, selectforeground=C.ON_ACC)
        e.place(x=x0 + boite[0], y=y0 + boite[1], width=boite[2] - boite[0], height=boite[3] - boite[1])
        e.configure(validate="key", validatecommand=(e.register(lambda t: len(t) <= maxi), "%P"))
        var.trace_add("write", lambda *_: change(var.get()))
        self.saisie = (e, fini)
        e.bind("<Return>", lambda _: (self.fermer_saisie(), valider and valider()))
        e.bind("<Escape>", lambda _: self.fermer_saisie())
        e.bind("<FocusOut>", lambda _: self.fermer_saisie())
        e.focus_set()
        e.icursor("end")
        e.select_range(0, "end")

    def fermer_saisie(self):
        if self.saisie:
            (e, fini), self.saisie = self.saisie, None
            e.destroy()
            fini()
