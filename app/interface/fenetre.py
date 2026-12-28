"""La fenêtre principale et la boucle de l'app : relie le comptage, le suivi des jeux, l'overlay et les pages."""
import time
import tkinter as tk
from collections import deque
from types import SimpleNamespace

from detection import windows
from interface import animation, dialogues, themes
from interface.accueil import HAUTEUR_HERO, Accueil, fond_bandeau
from interface.assistant import Assistant
from interface.decors import illustration
from interface.elements import Bouton, Filet, Flux, Logo, Nav, Texte, px, vider_memoire
from interface.embleme import fichier_icone
from interface.jeux import Jeux
from interface.overlay import Overlay
from interface.reglages import Reglages, rubriques
from interface.scene import Scene, Zone
from interface.themes import C, titre
from interface.tray import Tray
from noyau import AUTEUR, NOM, URL_AUTEUR, VERSION, systeme
from noyau.apm import Compteur
from noyau.chemins import ICO, attendre_ecritures, journaliser
from noyau.config import cfg
from noyau.entrees import Entrees, derniere_entree_windows
from noyau.langue import T
from noyau.maj import MiseAJour, numero
from noyau.nouveautes import notes
from noyau.stats import Stats
from noyau.suivi import Suivi

PERIODE_SUIVI = 250  # ms entre deux regards sur la fenêtre au premier plan
RECONSTRUIRE = ("theme", "mode", "language", "scale")  # réglages qui changent toute la fenêtre


class App:
    def __init__(self):
        self.demandes = deque()  # messages des autres threads (raccourcis, zone de notification, mises à jour)
        self.historique = deque(maxlen=120)  # un APM par seconde, pour la courbe en direct
        self.tri, self.rubrique, self.etape_assistant = "recent", "apparence", 0
        self.page = self._dialogue_maj = self._sauver = self._avance = self._net = None
        self.nom_page = "direct"
        self._tics, self._images, self._maj_annoncee = 0, 0, False
        self.pages, self.secondes = {}, 0  # pages déjà construites ; nombre de points passés dans l'historique

        themes.appliquer(cfg["theme"], cfg["mode"])
        self.root = tk.Tk()
        self.root.withdraw()  # elle n'apparaît qu'une fois entièrement dessinée
        self.root.title(NOM)
        self.root.report_callback_exception = journaliser
        self._zoom = systeme.zoom(self.root)
        self._geometrie(cfg["win_geom"] if systeme.geometrie_valide(cfg["win_geom"]) else "1040x740")

        self.anim = animation.demarrer(self.root)
        self.anim.visible = self._regardee
        self._regard = (0.0, False)

        self.compteur = Compteur(cfg)
        self.entrees = Entrees(cfg, self.compteur, self.demandes)
        self.stats = Stats()
        self.suivi = Suivi(cfg, self.stats, self.compteur, self.entrees, self._partie_finie)
        self.suivi.reclasser_anciennes()
        self.maj = MiseAJour(self.demandes)
        self.tray = Tray(self.demandes)
        self.etat = self._lire_etat()
        self.overlay = Overlay(self.root, cfg, self.demandes)
        self.scene = Scene(self.root)
        self.scene.place(x=0, y=0, relwidth=1, relheight=1)
        self.scene.au_changement_de_taille = self._etirer
        self.scene.dimensionner(*self._taille_prevue)
        self.anim.apres.append(self.scene.rafraichir)
        self._record, self._minutes = 0, {}
        self.overlay.sur_changement = self._ecrire_boutons_overlay
        self.cote = None
        self._habiller()  # la fenêtre elle-même est composée quand elle s'ouvre, voir _montrer

        self.root.protocol("WM_DELETE_WINDOW", self._fermer)
        self.root.protocol("WM_SAVE_YOURSELF", self._sauver_tout)  # Windows s'éteint
        self.root.bind("<Unmap>", self._reduite)

    # ---------- Construction ----------
    def _habiller(self):
        """Applique le thème et le zoom du moment à tout ce qui n'est pas dans la fenêtre."""
        themes.appliquer(cfg["theme"], cfg["mode"])
        C.s = self._zoom * cfg["scale"] / 100
        self.root.configure(bg=C.BG)
        self._icone()
        self.overlay.restyler()

    def _oublier(self):
        if self.page:
            self.page.cacher()
        self.page, self.pages, self.cote = None, {}, None

    def construire(self):
        """(Re)compose toute la fenêtre avec le thème et la langue du moment."""
        self._oublier()
        self._habiller()
        if cfg["setup_done"]:
            self.nav = Nav([("direct", T("Live", "En direct"), "direct"), ("jeux", T("My games", "Mes jeux"), "jeux"),
                            ("reglages", T("Settings", "Réglages"), "reglages")], self.nom_page, self.aller, 186, hauteur=42, fond=C.COTE)
            self.cote = Zone(self.scene, C.COTE)
            self._poser_page(self.nom_page)
        else:
            self.page = Assistant(self, self._assistant_fini)
        self._disposer()
        systeme.colorer_titre(self.root, C.COTE if cfg["setup_done"] else C.BG, C.TXT, not C.clair)
        self._preparer()

    def passer(self, action, rect=None, duree=140):
        """Fait `action` (changer de page, de rubrique…) et passe de l'ancienne image à la nouvelle."""
        self.scene.fermer_tout()
        action()
        self.scene.passer(rect or self._zone_page(), duree)
        self.scene.relire_souris()

    def _reconstruire(self):
        """Nouveau thème, nouvelle langue, nouvelle taille : l'ancienne fenêtre se fond dans la nouvelle."""
        if not self.page:  # réduite entre-temps
            self._habiller()
            return
        pos = self.page.zone.pos

        def changer():
            self.construire()
            self.page.zone.pos = pos
            self.page.zone.finir()
        self.passer(changer, (0, 0, *self.scene.taille), 240)

    def _preparer(self):
        """Dessine d'avance ce qui n'a pas encore été vu, par petits bouts de quelques millisecondes : ainsi même la
        première visite d'une page est immédiate."""
        if self._avance:
            self.root.after_cancel(self._avance)
        travail = self._d_avance()

        def suite():
            self._avance = None
            if self.suivi.actuel or self.anim.en_cours("passage"):  # jamais pendant une partie, ni une transition
                self._avance = self.root.after(1000 if self.suivi.actuel else 100, suite)
                return
            limite = time.perf_counter() + .004
            try:
                while time.perf_counter() < limite:
                    next(travail)
            except StopIteration:
                return
            except Exception:
                journaliser()
                return
            self._avance = self.root.after(12, suite)
        self._avance = self.root.after(400, suite)

    def _d_avance(self):
        """Tout ce qu'il y a à préparer, une étape à la fois."""
        if not cfg["setup_done"]:
            return
        largeur = self.scene.taille[0] - px(207 + 26)
        fond_bandeau(largeur - px(26), px(HAUTEUR_HERO), C.cle, C.clair, C.s)
        yield
        for nom, rubrique in [("jeux", None)] + [("reglages", r[0]) for r in rubriques()]:
            page = Jeux(self) if nom == "jeux" else Reglages(self, rubrique)
            page.placer(0, 0, largeur, self.scene.taille[1])
            for e in list(page.zone.elements):
                yield
                e.image()

    # --- Disposition ---
    def _zone_page(self):
        """Tout ce qui n'est pas la barre latérale."""
        return (px(207) if self.cote else 0, 0, *self.scene.taille)

    def _disposer(self):
        """Donne leur place à la barre latérale et à la page."""
        w, h = self.scene.taille
        self.root.minsize(round(980 * self._zoom), round(620 * self._zoom))
        if not self.page:
            return
        if self.cote:
            self.cote.placer(0, 0, px(207), h)
            self._barre_laterale()
            x = px(207) + px(26)
            self.page.placer(x, 0, w - x, h)
            self.scene.zones = [self.cote, *self.page.zones]
        else:
            self.page.placer(0, 0, w, h)
            self.scene.zones = self.page.zones
        self.scene.salir((0, 0, w, h))

    def _etirer(self):
        """La fenêtre change de taille : mise en page exacte tout de suite, illustrations nettes juste après."""
        if self.page and self.root.winfo_viewable():
            illustration.presse = True
            if self._net:
                self.root.after_cancel(self._net)
            self._net = self.root.after(140, self._nettete)
        self._disposer()

    def _nettete(self):
        self._net, illustration.presse = None, False
        if self.page:
            self.page.affiner()

    def _barre_laterale(self):
        """Logo, pages, commandes de l'overlay, signature."""
        z, o, h = self.cote, self.overlay, self.scene.taille[1]
        z.vider()
        z.ajouter(Filet(px(1), h, C.TRACK if C.filet else C.BORDER), px(207) - px(1), 0)
        f = Flux(z, px(16), px(18), px(206 - 32))
        n = px(38)

        nom = Texte(titre(NOM), 20, True, genre="titre")
        f.poser(Logo(n, C.COTE))
        f.poser(nom, n + px(10), (n - nom.h) // 2)
        z.ajouter(self.nav, px(10), px(18 + 38 + 22))

        # du bas vers le haut
        y = h - px(14)
        signature, version = Texte(T(f"by {AUTEUR}", f"par {AUTEUR}"), 11, couleur=C.MUTED, lien=URL_AUTEUR), Texte(f"v{VERSION}", 11, couleur=C.MUTED)
        y -= signature.h
        z.ajouter(signature, px(16), y)
        z.ajouter(version, px(206 - 16) - version.w, y)
        voir = Bouton(T("Hide overlay", "Masquer l'overlay") if o.voulu else T("Show overlay", "Afficher l'overlay"), o.basculer, "discret", 182, 34,
                      ("oeil_barre" if o.voulu else "oeil", C.TXT2, 16), C.COTE, True)
        verrou = Bouton(T("Unlock overlay", "Déverrouiller") if o.verrouille else T("Lock overlay", "Verrouiller"), self._basculer_verrou, "trait",
                        182, 36, ("cadenas" if o.verrouille else "ouvert", C.TXT, 16), C.COTE, True)
        info = Texte(T("Drag the overlay where you want it, then lock it.", "Glisse l'overlay où tu veux, puis verrouille-le.")
                     if not o.verrouille and o.voulu else
                     T("Overlay hidden.", "Overlay masqué.") if not o.voulu else
                     T("The overlay will appear in game.", "L'overlay apparaîtra en jeu.") if o.masque_hors_jeu else
                     T("Overlay on screen.", "Overlay affiché."), 12, couleur=C.MUTED, largeur=172)
        for e, ecart in ((voir, 14), (verrou, 6), (info, 8)):
            y -= px(ecart) + e.h
            z.ajouter(e, px(12 if e is not info else 16), y)
        if self.maj.dispo:  # n'apparaît que s'il y a une mise à jour
            v = self.maj.manifeste["version"]
            b = Bouton(T(f"Update to {v}", f"Installer la {v}"), self.proposer_maj, "plein", 182, 36, fond=C.COTE, etire=True)
            z.ajouter(b, px(12), y - px(14) - b.h)

    def _ecrire_boutons_overlay(self):
        if self.cote:
            self._barre_laterale()
            self.scene.relire_souris()

    # --- Changer de page ---
    def aller(self, nom, ensuite=None):
        """Change de page. `ensuite` : ce qu'il faut ouvrir dedans."""
        if nom == self.nom_page and not ensuite:
            if nom == "jeux" and self.page.exe:
                self.page.ouvrir(None)  # re-cliquer sur « Mes jeux » ramène à la liste
            return
        self.nom_page = nom
        self.nav.montrer(nom)

        def changer():
            self._poser_page(nom)
            if ensuite:
                ensuite(self.page)
            self._disposer()
        self.passer(changer)

    def _poser_page(self, nom):
        """Les pages sont gardées : y revenir ne coûte rien."""
        if self.page:
            self.page.cacher()
        self.page = self.pages.get(nom)
        if not self.page:
            self.page = self.pages[nom] = {"direct": Accueil, "jeux": Jeux, "reglages": Reglages}[nom](self)
            x = px(207) + px(26)
            self.page.placer(x, 0, self.scene.taille[0] - x, self.scene.taille[1], anime=True)
        self.page.revenir()

    def ouvrir_jeu(self, exe):
        self.aller("jeux", lambda page: page.ouvrir(exe, False))

    def reglages(self, rubrique):
        self.rubrique = rubrique
        self.aller("reglages", lambda page: page.revenir())

    # ---------- Réglages ----------
    def reglage_change(self, cle, val=None):
        """Applique un réglage qui vient de changer."""
        if val is not None:
            cfg[cle] = val
        if cle == "theme":  # choisir un thème habille aussi l'overlay
            cfg["overlay_theme"] = True
        if cle in RECONSTRUIRE:
            self.root.after(1 if cle == "theme" else 200, self._reconstruire)  # le choix cliqué finit de glisser d'abord
        elif cle == "autostart":
            systeme.regler_autostart(cfg["autostart"])
        elif cle in ("track_apps", "count_only_games", "screens", "ask_unknown"):
            self.suivi.relire()
        self.overlay.restyler()
        self.overlay.actualiser()
        self.enregistrer_bientot()

    def enregistrer_bientot(self):
        if self._sauver:
            self.root.after_cancel(self._sauver)
        self._sauver = self.root.after(400, cfg.enregistrer)

    def _basculer_verrou(self):
        self.overlay.verrouiller(not self.overlay.verrouille)
        self._ecrire_boutons_overlay()

    # ---------- État en direct ----------
    def _lire_etat(self):
        apm, calibrage = self.compteur.lire()
        s = self.suivi.ouvertes.get(self.suivi.actuel)
        afk, pause = self.compteur.afk, self.compteur.en_pause
        if pause:
            etat = "pause"
        elif s:
            etat = "afk" if afk else ("calibrage" if calibrage else "jeu")
        elif not cfg["count_only_games"]:
            etat = "afk" if afk else "libre"
        else:
            etat = "attente" if cfg["track_apps"] else "off"
        if not cfg["track_apps"] and not pause:  # sans détection, on compte partout
            etat = "afk" if afk else "libre"
        minutes = s.minutes if s else []
        return SimpleNamespace(apm=apm, etat=etat, session=s, nom=self.stats.nom(s.exe) if s else "",
                               moyenne=round(s.moyenne) if s and s.duree >= 30 else 0, peak=round(max(minutes)) if minutes else 0,
                               actif=self.compteur.ouvert and not afk and not pause)

    def _regardee(self):
        """La fenêtre est-elle au premier plan ? Sinon le décor s'arrête : en jeu, il ne coûte rien."""
        t = time.monotonic()
        if t - self._regard[0] > .25:
            oui = bool(self.root.winfo_viewable()) and not self.suivi.actuel
            if oui and windows.WIN:
                oui = windows.fenetre_active() == systeme.poignee(self.root)
            self._regard = (t, oui)
        return self._regard[1]

    def _suivre_record(self):
        """Une fois par seconde en jeu : la jauge de l'overlay est pleine à ton record, et un record se fête."""
        s = self.etat.session
        if not s:
            return
        passe = max((x["peak"] for x in self.stats.apps.get(s.exe, {}).get("sessions", ())), default=0)
        n = len(s.minutes)
        if self._minutes.get(s.exe, (None, 0)) != (s.debut, n):
            avant = max([passe] + s.minutes[:-1])
            if n and passe and s.minutes[-1] > avant and self._minutes.get(s.exe, (None, 0))[0] == s.debut:
                self.overlay.celebrer()
            self._minutes = {s.exe: (s.debut, n)}
        self._record = max([150, passe] + s.minutes)

    def _suivre_zoom(self):
        """La fenêtre est passée sur un écran au zoom différent : elle garde la même taille apparente."""
        zoom = systeme.zoom(self.root)
        if zoom != self._zoom and self.root.state() == "normal":
            geom, self._zoom = self._geometrie_nette(), zoom
            self._geometrie(geom)
            self.construire() if self.page else self._habiller()

    def _boucle_suivi(self):
        try:
            vu = derniere_entree_windows()
            if vu is not None:
                self.compteur.activite(vu)
            self.suivi.tick()
            self.overlay.actualiser(self.compteur.ouvert)
            self._tics += 1
            if self._tics % 4 == 0:
                if self.etat.actif:
                    self.historique.append(self.etat.apm)
                    self.secondes += 1
                if self.page and self.root.winfo_viewable():
                    self.page.seconde(self.etat)
                self._suivre_zoom()
                if systeme.appel_recu():
                    self._ouvrir()
                self._surveiller_maj()
                self._suivre_record()
        except Exception:
            journaliser()
        self.root.after(PERIODE_SUIVI, self._boucle_suivi)

    def _boucle(self):
        try:
            while self.demandes:
                if self._traiter(*self.demandes.popleft()):
                    return
            self.etat = e = self._lire_etat()
            self.overlay.maj(e.apm, e.moyenne, e.peak, not e.actif, tuple(self.historique)[-66::3], e.apm / max(150, self._record))
            self._images += 1
            if self.page and (self._regardee() or self._images % 4 == 0) and self.root.winfo_viewable():
                self.page.direct(e)  # derrière un jeu, la fenêtre se contente de quelques images par seconde
        except Exception:
            journaliser()
        self.root.after(cfg["refresh"], self._boucle)

    def _traiter(self, nom, *args):
        """Traite une demande. Renvoie True si l'app se ferme."""
        if nom == "lock":
            self._basculer_verrou()
        elif nom == "toggle":
            self.overlay.basculer()
        elif nom == "pause":
            pause = self.compteur.basculer_pause()
            self.annoncer(T("Counting paused", "Comptage en pause") if pause else T("Counting again", "Le comptage reprend"))
        elif nom == "overlay_pose":
            self.overlay.pose(*args)
        elif nom == "marquer":
            self._marquer()
        elif nom == "capturee":
            if isinstance(self.page, Reglages) and self.page.touches:
                self.page.touche_capturee(*args)
        elif nom == "ouvrir":
            self._ouvrir()
        elif nom == "quitter":
            self.quitter()
            return True
        elif nom == "maj_etat":
            self._montrer_maj()
            if args[0] and self.maj.dispo:  # recherche demandée depuis les réglages
                self.proposer_maj()
        elif nom in ("maj_progres", "maj_echec"):
            echec = nom == "maj_echec"
            if self._dialogue_ouvert():
                self._dialogue_maj.dire(args[0] if echec else T(f"Downloading, {args[0]:.0%}", f"Téléchargement, {args[0] * 100:.0f} %"),
                                        C.DANGER if echec else C.MUTED)
            if echec:
                self._montrer_maj()
        elif nom == "maj_faite":
            systeme.relancer()
            self.quitter()
            return True
        return False

    def _marquer(self):
        """Raccourci « c'est un jeu, ou pas » : bascule le programme au premier plan."""
        f = self.suivi.fenetre
        if not f:
            self.annoncer(T("No program in front", "Aucun programme au premier plan"))
            return
        devient_jeu = not self.suivi.verdict.jeu
        self.suivi.choisir(f.exe, devient_jeu, f.chemin, windows.nom_programme(f.chemin, f.exe))
        nom = self.stats.nom(f.exe)
        self.annoncer(T(f"{nom} is now a game", f"{nom} est maintenant un jeu") if devient_jeu else
                      T(f"{nom} is now ignored", f"{nom} est maintenant ignoré"))

    # ---------- Messages ----------
    def annoncer(self, message):
        dialogues.message_bref(self.root, message)

    def carte_fin(self, nom, r):
        dialogues.resume_session(self.root, nom, r, cfg["popup_secs"])

    def _partie_finie(self, nom, r):
        if cfg["session_popup"]:
            self.carte_fin(nom, r)

    def quoi_de_neuf(self):
        dialogues.dialogue(self.root, T(f"What's new in {VERSION}", f"Quoi de neuf dans la {VERSION}"),
                           points=notes(VERSION, cfg["language"]), largeur=480, boutons=[(T("Got it", "Compris"), None, True)])

    # ---------- Mises à jour ----------
    def _surveiller_maj(self):
        """Une fois par seconde : cherche quand c'est l'heure, et propose au bon moment, jamais en pleine partie."""
        if self.maj.c_est_l_heure():
            self.maj.chercher()
        if not self.maj.a_proposer or self.suivi.actuel or not cfg["setup_done"] or self._dialogue_ouvert():
            return
        if self.root.winfo_viewable():
            if self.root.grab_current() is None:  # une autre boîte de dialogue est peut-être ouverte
                self.proposer_maj()
        elif not self._maj_annoncee:  # réduit à côté de l'horloge : une petite carte, qui ouvre l'app au clic
            self._maj_annoncee = True
            dialogues.message_bref(self.root, T(f"lightAPM {self.maj.manifeste['version']} is available. Click to update.",
                                                f"lightAPM {self.maj.manifeste['version']} est disponible. Clique pour mettre à jour."),
                                   15, self._ouvrir)

    def _dialogue_ouvert(self):
        return bool(self._dialogue_maj and self._dialogue_maj.winfo_exists())

    def proposer_maj(self):
        """« Une mise à jour est disponible. Veux-tu mettre à jour ? » Non : on n'en reparle qu'au prochain démarrage."""
        if self._dialogue_ouvert() or not self.maj.dispo:
            return

        def non(w):
            if self.maj.etat != "installe":  # trop tard pour changer d'avis pendant l'installation
                self.maj.refuser()
                w.destroy()

        def oui(w):
            w.dire(T("Downloading…", "Téléchargement…"))
            self.maj.installer()

        v = self.maj.manifeste["version"]
        self._dialogue_maj = dialogues.dialogue(
            self.root, T("An update is available", "Une mise à jour est disponible"),
            T(f"lightAPM {v} is out, you have {VERSION}. Do you want to update? Your stats and settings are kept, and "
              f"the app restarts by itself.",
              f"lightAPM {v} est sortie, tu as la {VERSION}. Veux-tu mettre à jour ? Tes stats et tes réglages sont "
              f"gardés, et l'app redémarre toute seule."),
            self.maj.notes(), [(T("No, later", "Non, plus tard"), non, False), (T("Yes, update", "Oui, mettre à jour"), oui, True)],
            480, fermer=non)

    def _montrer_maj(self):
        """Rappel discret dans la barre latérale, et état dans les réglages."""
        if isinstance(self.page, Reglages):
            self.page.actualiser_maj()
        self._ecrire_boutons_overlay()

    # ---------- Fenêtre ----------
    def _geometrie(self, geom):
        """Place la fenêtre. Les réglages gardent une taille indépendante du zoom de l'écran."""
        taille, *pos = geom.replace("+", " ", 1).split(" ")
        w, h = (round(int(v) * self._zoom) for v in taille.split("x"))
        self._taille_prevue = w, h
        self.root.geometry(f"{w}x{h}" + (f"+{pos[0]}" if pos else ""))

    def _geometrie_nette(self):
        w, h = (round(v / self._zoom) for v in self.scene.taille)
        return f"{w}x{h}+{self.root.geometry().split('+', 1)[1]}"

    def _icone(self):
        """Le logo du thème, partout où Windows le montre."""
        ico = fichier_icone(C) or ICO
        try:
            self.root.iconbitmap(default=ico) if windows.WIN else None
        except tk.TclError:
            journaliser()
        systeme.poser_icone(self.root, ico)
        self.tray.habiller()

    def _montrer(self):
        """Ouvre la fenêtre, déjà dessinée."""
        if not self.page:
            self.construire()
        self.scene.rafraichir()
        self.root.deiconify()
        self.root.update_idletasks()
        systeme.colorer_titre(self.root, C.COTE if cfg["setup_done"] else C.BG, C.TXT, not C.clair)
        self.root.after(150, self._icone)

    def _ouvrir(self):
        self.tray.cacher()
        self._montrer()
        self.root.lift()
        self.root.focus_force()

    def _reduire(self):
        """Va à côté de l'horloge. La fenêtre rend sa mémoire : elle sera recomposée à l'ouverture."""
        if not self.tray.montrer():
            self.root.iconify()
            return False
        self.root.withdraw()
        if self._avance:
            self.root.after_cancel(self._avance)
            self._avance = None
        self._oublier()
        self.scene.vider()
        vider_memoire()
        return True

    def _reduite(self, e):
        if e.widget is self.root and cfg["tray_on_minimize"] and self.root.state() == "iconic":
            self.root.after(0, self._reduire)

    def _fermer(self):
        if not (cfg["close_to_tray"] and cfg["setup_done"] and self._reduire()):
            self.quitter()

    def _sauver_tout(self):
        if self.root.state() == "normal" and cfg["setup_done"]:
            cfg["win_geom"] = self._geometrie_nette()
        cfg.enregistrer()
        self.suivi.enregistrer()

    def quitter(self):
        self._sauver_tout()
        self.suivi.arreter()
        self.tray.cacher()
        self.overlay.fermer()
        self.anim.eteindre()
        self.root.destroy()
        attendre_ecritures()

    # ---------- Assistant ----------
    def _assistant_fini(self):
        cfg["setup_done"] = True
        self.etape_assistant, self.nom_page = 0, "direct"
        cfg.enregistrer()
        self.overlay.voulu = cfg["overlay_on_start"]
        self.overlay.actualiser()
        self._reconstruire()

    def relancer_assistant(self):
        cfg["setup_done"], self.etape_assistant = False, 0
        self._reconstruire()

    # ---------- Départ ----------
    def lancer(self):
        self.entrees.demarrer()
        self._boucle()
        self._boucle_suivi()
        if cfg["autostart"]:
            systeme.regler_autostart(True)  # garde la commande à jour si le dossier a bougé
        if systeme.AU_DEMARRAGE and cfg["start_minimized"] and cfg["setup_done"]:
            self._reduire()
        else:
            self._montrer()
        ancienne = cfg["last_version"] or ("1.0.0" if cfg.existait and cfg["setup_done"] else "")
        if ancienne and numero(ancienne) < numero(VERSION) and not systeme.AU_DEMARRAGE:
            self.root.after(900, self.quoi_de_neuf)
        cfg["last_version"] = VERSION
        cfg.enregistrer()
        self.root.mainloop()


def demarrer():
    systeme.instance_unique()
    systeme.declarer_app()
    systeme.declarer_zoom()
    try:
        app = App()
    except Exception:
        journaliser()
        raise
    app.lancer()

