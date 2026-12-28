"""Écoute du clavier et de la souris (touches pressées, clics, molette) et raccourcis de l'app.

Sous Windows, les événements viennent de Raw Input (voir brut.py) : la souris n'attend jamais après l'app. pynput ne sert
que de secours. On lit seulement le code de la touche, jamais le texte tapé.
"""
import ctypes
import time

from noyau.chemins import WIN, journaliser

ANNULER, EFFACER = "esc", ("delete", "backspace")
_NOMS = {0x08: "backspace", 0x09: "tab", 0x0D: "enter", 0x13: "pause", 0x14: "caps_lock", 0x1B: "esc", 0x20: "space",
         0x21: "page_up", 0x22: "page_down", 0x23: "end", 0x24: "home", 0x25: "left", 0x26: "up", 0x27: "right",
         0x28: "down", 0x2C: "print_screen", 0x2D: "insert", 0x2E: "delete", 0x5B: "cmd", 0x5C: "cmd_r",
         0x5D: "menu", 0x90: "num_lock", 0x91: "scroll_lock", 0xA0: "shift", 0xA1: "shift_r", 0xA2: "ctrl_l",
         0xA3: "ctrl_r", 0xA4: "alt_l", 0xA5: "alt_gr", 0x6A: "num*", 0x6B: "num+", 0x6D: "num-", 0x6E: "num.",
         0x6F: "num/"}


def nom_touche(vk):
    """Nom lisible d'une touche à partir de son code Windows."""
    if vk in _NOMS:
        return _NOMS[vk]
    if 0x70 <= vk <= 0x87:
        return f"f{vk - 0x6F}"
    if 0x60 <= vk <= 0x69:
        return f"num{vk - 0x60}"
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk).lower()
    if WIN:
        c = ctypes.windll.user32.MapVirtualKeyW(vk, 2) & 0x7FFF
        if c > 32:
            return chr(c).lower()
    return f"vk{vk}"


class Entrees:
    """`demandes` reçoit les raccourcis à traiter par l'interface : ("lock",), ("toggle",), …"""
    RACCOURCIS = (("hk_lock", "lock"), ("hk_toggle", "toggle"), ("hk_pause", "pause"), ("hk_game", "marquer"))

    def __init__(self, cfg, compteur, demandes):
        self.cfg, self.compteur, self.demandes = cfg, compteur, demandes
        self.enfoncees = set()
        self.capture = None  # nom du raccourci en cours de réglage

    def demarrer(self):
        if WIN:
            from noyau.brut import EntreesBrutes
            self.brutes = EntreesBrutes(self._recevoir)
            if self.brutes.demarrer():
                return
        from pynput import keyboard, mouse
        if WIN:
            self.ecoutes = (keyboard.Listener(win32_event_filter=self._clavier_win), mouse.Listener(win32_event_filter=self._souris_win))
        else:  # développement hors Windows
            def nom(k):
                return k.name if isinstance(k, keyboard.Key) else (getattr(k, "char", None) or f"vk{getattr(k, 'vk', None)}").lower()

            self.ecoutes = (keyboard.Listener(on_press=lambda k, *_: self._presser(nom(k)),
                                              on_release=lambda k, *_: self.enfoncees.discard(nom(k))),
                            mouse.Listener(on_click=lambda x, y, b, bas, *_: bas and self._clic(),
                                           on_scroll=lambda *_: self._molette()))
        for ecoute in self.ecoutes:
            ecoute.daemon = True
            ecoute.start()

    # --- Windows, Raw Input ---
    def _recevoir(self, evenements):
        ignorer = self.cfg["ignore_injected"]
        for e in evenements:
            if e[0] == "touche":
                _, vk, enfoncee, injectee = e
                if not enfoncee:
                    self.enfoncees.discard(vk)
                elif not (injectee and ignorer):
                    self._presser(vk, nom_touche)
            elif not (e[1] and ignorer):
                self._clic() if e[0] == "clic" else self._molette()

    # --- Windows, secours (crochets de pynput) ---
    def _clavier_win(self, msg, data):
        try:
            if msg in (0x100, 0x104):  # WM_KEYDOWN, WM_SYSKEYDOWN
                if not (data.flags & 0x10 and self.cfg["ignore_injected"]):  # LLKHF_INJECTED
                    self._presser(data.vkCode, nom_touche)
            elif msg in (0x101, 0x105):  # WM_KEYUP, WM_SYSKEYUP
                self.enfoncees.discard(data.vkCode)
        except Exception:
            journaliser()
        return False  # déjà traité ici : pynput n'a rien de plus à faire

    def _souris_win(self, msg, data):
        if msg == 0x200:  # WM_MOUSEMOVE : l'activité est lue autrement (derniere_entree_windows)
            return False
        try:
            if not (data.flags & 0x01 and self.cfg["ignore_injected"]):  # LLMHF_INJECTED
                if msg in (0x201, 0x204, 0x207, 0x20B):  # gauche, droit, milieu, boutons latéraux
                    self._clic()
                elif msg in (0x20A, 0x20E):  # molette verticale, horizontale
                    self._molette()
        except Exception:
            journaliser()
        return False

    # --- Commun ---
    def _presser(self, touche, nommer=str):
        if touche in self.enfoncees:  # répétition automatique d'une touche maintenue
            return
        self.enfoncees.add(touche)
        nom = nommer(touche)
        if self.capture:
            cle, self.capture = self.capture, None
            self.demandes.append(("capturee", cle, nom))
            return
        for cle, demande in self.RACCOURCIS:
            if nom == self.cfg[cle]:
                self.compteur.activite()
                self.demandes.append((demande,))
                return
        if self.cfg["count_keys"]:
            self.compteur.action()
        else:
            self.compteur.activite()

    def _clic(self):
        self.compteur.action() if self.cfg["count_clicks"] else self.compteur.activite()

    def _molette(self):
        self.compteur.action() if self.cfg["count_scroll"] else self.compteur.activite()

    def oublier_touches(self):
        """Au changement de fenêtre, un relâchement a pu nous échapper : on repart propre."""
        self.enfoncees.clear()


class _DerniereEntree(ctypes.Structure):
    _fields_ = [("taille", ctypes.c_uint), ("tick", ctypes.c_uint)]


def derniere_entree_windows():
    """Instant (time.monotonic) de la dernière entrée vue par Windows, mouvements de souris compris."""
    if not WIN:
        return None
    info = _DerniereEntree(ctypes.sizeof(_DerniereEntree), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    ecart = (ctypes.windll.kernel32.GetTickCount() - info.tick) & 0xFFFFFFFF
    return time.monotonic() - ecart / 1000 if ecart < 0x80000000 else None
