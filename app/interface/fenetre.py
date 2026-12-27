"""La fenêtre principale et la boucle de l'app : relie le comptage, le suivi des jeux, l'overlay et les pages."""
import time
import tkinter as tk
from collections import deque
from types import SimpleNamespace

import customtkinter as ctk
from PIL import Image

from detection import windows
from interface import animation, commandes, dialogues, themes
from interface.accueil import Accueil
from interface.assistant import Assistant
from interface.commandes import Nav
from interface.icones import fabrique, icone
from interface.jeux import Jeux
from interface.overlay import Overlay
from interface.reglages import Reglages
from interface.themes import C, titre
from interface.tray import Tray
from interface.widgets import boite, bouton, image_ctk, lien, texte
from noyau import AUTEUR, NOM, URL_AUTEUR, VERSION, systeme
from noyau.apm import Compteur
from noyau.chemins import LOGO, TUILE, journaliser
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
        self.page = self.contenu = self._dialogue_maj = self._sauver = None
        self.nom_page = "direct"
        self._tics, self._images, self._maj_annoncee = 0, 0, False
        self._voile, self._tour_voile, self._sous_voile = None, 0, False  # voir _reconstruire_en_fondu

        themes.appliquer(cfg["theme"], cfg["mode"])
        ctk.set_widget_scaling(cfg["scale"] / 100)
        self.root = ctk.CTk()
        self.root.title(NOM)
        self.root.report_callback_exception = journaliser
        self.root.minsize(980, 620)
        self.root.geometry(cfg["win_geom"] if systeme.geometrie_valide(cfg["win_geom"]) else "1040x740")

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
        self._record, self._minutes = 0, {}
        self.overlay.sur_changement = self._ecrire_boutons_overlay
        self.construire()

        self.root.protocol("WM_DELETE_WINDOW", self._fermer)
        self.root.protocol("WM_SAVE_YOURSELF", self._sauver_tout)  # Windows s'éteint
        self.root.bind("<Unmap>", self._reduite)
        for delai in (400, 1200):  # customtkinter remet son icône juste après l'ouverture
            self.root.after(delai, self._icone)

    # ---------- Construction ----------
    def construire(self):
        """(Re)dessine toute la fenêtre avec le thème et la langue du moment."""
        themes.appliquer(cfg["theme"], cfg["mode"])
        commandes.vider_memoire()
        ancien, self.page = self.contenu, None
        self.root.configure(fg_color=C.BG)
        self.contenu = boite(self.root, C.BG)
        if cfg["setup_done"]:
            self._cadre()
            self.aller(self.nom_page)
        else:
            self.page = Assistant(self.contenu, self, self._assistant_fini)
        self.contenu.pack(fill="both", expand=True)
        if ancien:
            ancien.destroy()
        self.root.update_idletasks()
        systeme.colorer_titre(self.root, C.COTE if cfg["setup_done"] else C.BG, C.TXT)
        self.overlay.restyler()

    def _reconstruire_en_fondu(self):
        """Changer de thème : un voile à la nouvelle couleur passe devant pendant que tout se redessine."""
        if not self.anim.actif or not self.root.winfo_viewable():
            self.construire()
            return
        self._tour_voile += 1  # un autre thème choisi entre-temps : le même voile repart, l'ancien passage s'arrête là
        tour = self._tour_voile
        if not (self._voile and self._voile.winfo_exists()):
            self._voile = tk.Toplevel(self.root)
            self._voile.withdraw()
            self._voile.overrideredirect(True)
            self._voile.attributes("-topmost", True, "-alpha", 0.0)
        voile, depart = self._voile, float(self._voile.attributes("-alpha"))
        voile.configure(bg=themes.construire(cfg["theme"], cfg["mode"]).BG)
        voile.geometry(f"{self.root.winfo_width()}x{self.root.winfo_height()}+{self.root.winfo_rootx()}+{self.root.winfo_rooty()}")
        voile.deiconify()

        def derriere():
            self._sous_voile = self.anim.retenu = True
            try:
                self.construire()
            finally:
                self._sous_voile = False
                self.root.after(30, lever)

        def lever():
            try:
                self.root.update()  # Windows peint tout, à l'abri du voile
            except tk.TclError:  # l'app vient d'être quittée
                return
            if tour == self._tour_voile:
                self.anim.retenu = False
                self.anim.animer("voile", 300, lambda t: voile.attributes("-alpha", 1 - t), fin=voile.destroy)

        self.anim.animer("voile", 130, lambda t: voile.attributes("-alpha", depart + (1 - depart) * t), fin=derriere)

    def _cadre(self):
        """Barre latérale : logo, pages, commandes de l'overlay, signature."""
        cote = boite(self.contenu, C.COTE, width=206)
        cote.pack(side="left", fill="y")
        cote.pack_propagate(False)
        ctk.CTkFrame(self.contenu, width=1, corner_radius=0, fg_color=C.BORDER).pack(side="left", fill="y")
        marque = boite(cote)
        marque.pack(fill="x", padx=16, pady=(20, 22))
        try:
            logo = Image.open(LOGO).convert("RGBA")
            teinte = Image.new("RGBA", logo.size, C.ACC)  # le logo prend la couleur du thème
            teinte.putalpha(logo.getchannel("A"))
            ctk.CTkLabel(marque, text="", image=image_ctk(teinte, (34, 34))).pack(side="left")
        except OSError:
            journaliser()
        texte(marque, titre(NOM), 20, True, genre="titre").pack(side="left", padx=(10, 0))
        nav = boite(cote)
        nav.pack(fill="x", padx=10)
        self.nav = Nav(nav, (("direct", T("Live", "En direct"), fabrique("direct")), ("jeux", T("My games", "Mes jeux"), fabrique("jeux")),
                             ("reglages", T("Settings", "Réglages"), fabrique("reglages"))), self.aller, 186, hauteur=42, fond=C.COTE)
        self.nav.pack()

        pied = boite(cote)
        pied.pack(side="bottom", fill="x", padx=16, pady=(10, 14))
        lien(pied, T(f"by {AUTEUR}", f"par {AUTEUR}"), URL_AUTEUR).pack(side="left")
        texte(pied, f"v{VERSION}", 11, couleur=C.MUTED).pack(side="right")
        o = boite(cote)
        o.pack(side="bottom", fill="x", padx=12, pady=(0, 4))
        self.b_maj = bouton(o, "", self.proposer_maj, "plein", 180, 36)  # n'apparaît que s'il y a une mise à jour
        self.info_overlay = texte(o, "", 12, couleur=C.MUTED, largeur=170)
        self.info_overlay.pack(fill="x", padx=4, pady=(0, 8))
        self.b_verrou = bouton(o, "", self._basculer_verrou, largeur=180, hauteur=36, compound="left")
        self.b_verrou.pack(fill="x", pady=(0, 6))
        self.b_voir = bouton(o, "", lambda: self.overlay.basculer(), "discret", 180, 34, compound="left")
        self.b_voir.pack(fill="x")
        self.zone = boite(self.contenu)
        self.zone.pack(side="left", fill="both", expand=True, padx=(26, 18), pady=(24, 18))
        self._ecrire_boutons_overlay()
        self._montrer_maj()

    def _ecrire_boutons_overlay(self):
        if not cfg["setup_done"] or not getattr(self, "b_verrou", None) or not self.b_verrou.winfo_exists():
            return
        o = self.overlay
        self.b_verrou.configure(text=titre(T("Unlock overlay", "Déverrouiller") if o.verrouille else T("Lock overlay", "Verrouiller")),
                                image=icone("cadenas" if o.verrouille else "ouvert", C.TXT, 16))
        self.b_voir.configure(text=titre(T("Hide overlay", "Masquer l'overlay") if o.voulu else T("Show overlay", "Afficher l'overlay")),
                              image=icone("oeil_barre" if o.voulu else "oeil", C.TXT2, 16))
        self.info_overlay.configure(text=T("Drag the overlay where you want it, then lock it.", "Glisse l'overlay où tu veux, puis verrouille-le.")
                                    if not o.verrouille and o.voulu else
                                    T("Overlay hidden.", "Overlay masqué.") if not o.voulu else
                                    T("The overlay will appear in game.", "L'overlay apparaîtra en jeu.") if o.masque_hors_jeu else
                                    T("Overlay on screen.", "Overlay affiché."))

    def aller(self, nom):
        if self.page:
            self.page.detruire()
        self.nom_page = nom
        if nom == "direct":
            self.page = Accueil(self.zone, self)
        elif nom == "jeux":
            self.page = Jeux(self.zone, self)
        else:
            self.page = Reglages(self.zone, self, self.rubrique)
        self.presenter(self.page.page, dy=16)
        self.nav.montrer(nom)

    def presenter(self, page, dx=0, dy=0):
        """Pose une page dans la fenêtre ; elle glisse de quelques pixels jusqu'à sa place."""
        if self._sous_voile:  # personne ne verrait le glissement
            dx = dy = 0
        page.place(x=dx, y=dy, relwidth=1, relheight=1)
        self.anim.animer("page", 210, lambda t: page.place(x=round(dx * (1 - t)), y=round(dy * (1 - t)), relwidth=1, relheight=1))

    def ouvrir_jeu(self, exe):
        self.aller("jeux")
        self.page.ouvrir(exe)

    def reglages(self, rubrique):
        self.rubrique = rubrique
        self.aller("reglages")

    # ---------- Réglages ----------
    def reglage_change(self, cle, val=None):
        """Applique un réglage qui vient de changer."""
        if val is not None:
            cfg[cle] = val
        if cle in RECONSTRUIRE:
            if cle == "scale":
                ctk.set_widget_scaling(cfg["scale"] / 100)
            self.root.after(10, self._reconstruire_en_fondu)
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
                if self.page and self.root.winfo_viewable():
                    self.page.seconde(self.etat)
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
                self._dialogue_maj.statut.configure(
                    text=args[0] if echec else T(f"Downloading, {args[0]:.0%}", f"Téléchargement, {args[0] * 100:.0f} %"),
                    text_color=C.DANGER if echec else C.MUTED)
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
            w.statut.configure(text=T("Downloading…", "Téléchargement…"), text_color=C.MUTED)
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
        b = getattr(self, "b_maj", None)
        if b and b.winfo_exists():
            if self.maj.dispo:
                b.configure(text=titre(T(f"Update to {self.maj.manifeste['version']}", f"Installer la {self.maj.manifeste['version']}")))
                b.pack(fill="x", pady=(0, 14), before=self.info_overlay)
            else:
                b.pack_forget()

    # ---------- Fenêtre ----------
    def _icone(self):
        try:
            image = tk.PhotoImage(file=TUILE)
            self.root.iconphoto(True, image)
            self.root._icone = image  # garder une référence
        except tk.TclError:
            journaliser()
        systeme.poser_icone(self.root)

    def _ouvrir(self):
        self.tray.cacher()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.root.after(150, self._icone)

    def _reduire(self):
        if self.tray.montrer():
            self.root.withdraw()
        else:
            self.root.iconify()

    def _reduite(self, e):
        if e.widget is self.root and cfg["tray_on_minimize"] and self.root.state() == "iconic":
            self.root.after(0, self._reduire)

    def _fermer(self):
        if cfg["close_to_tray"] and cfg["setup_done"] and self.tray.montrer():
            self.root.withdraw()
        else:
            self.quitter()

    def _sauver_tout(self):
        if self.root.state() == "normal" and cfg["setup_done"]:
            cfg["win_geom"] = self.root.geometry()
        cfg.enregistrer()
        self.suivi.enregistrer()

    def quitter(self):
        self._sauver_tout()
        self.suivi.arreter()
        self.tray.cacher()
        self.overlay.fermer()
        self.root.destroy()

    # ---------- Assistant ----------
    def _assistant_fini(self):
        cfg["setup_done"] = True
        self.etape_assistant, self.nom_page = 0, "direct"
        cfg.enregistrer()
        self.overlay.voulu = cfg["overlay_on_start"]
        self.overlay.actualiser()
        self.construire()

    def relancer_assistant(self):
        cfg["setup_done"], self.etape_assistant = False, 0
        self.construire()

    # ---------- Départ ----------
    def lancer(self):
        self.entrees.demarrer()
        self._boucle()
        self._boucle_suivi()
        if cfg["autostart"]:
            systeme.regler_autostart(True)  # garde la commande à jour si le dossier a bougé
        if systeme.AU_DEMARRAGE and cfg["start_minimized"] and cfg["setup_done"]:
            self.root.after(300, self._reduire)
        ancienne = cfg["last_version"] or ("1.0.0" if cfg.existait and cfg["setup_done"] else "")
        if ancienne and numero(ancienne) < numero(VERSION) and not systeme.AU_DEMARRAGE:
            self.root.after(900, self.quoi_de_neuf)
        cfg["last_version"] = VERSION
        cfg.enregistrer()
        self.root.mainloop()


def demarrer():
    systeme.instance_unique()
    systeme.declarer_app()
    try:
        app = App()
    except Exception:
        journaliser()
        raise
    app.lancer()

