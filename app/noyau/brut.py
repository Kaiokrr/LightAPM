"""Écoute du clavier et de la souris par « Raw Input », la voie que Windows prévoit pour les jeux.

Un crochet de bas niveau (ce que fait pynput) s'exécute *avant* que le curseur ne bouge : à 1000 mouvements par
seconde, le moindre retard de Python se sent dans la souris, même en jeu. Ici Windows dépose une copie des
événements dans une file, qu'on vide par paquets quelques dizaines de fois par seconde. Rien n'attend après nous.
"""
import ctypes
import ctypes.wintypes as wt
import threading
import time

from noyau.chemins import journaliser

PAUSE = .012  # s entre deux paquets : assez court pour l'APM, assez long pour ne rien coûter
_ENTETE = 24  # taille de RAWINPUTHEADER en 64 bits
# Boutons enfoncés (gauche, droit, milieu, deux latéraux), puis molettes
_BOUTONS, _MOLETTES = (0x0001, 0x0004, 0x0010, 0x0040, 0x0100), 0x0400 | 0x0800


class _APPAREIL(ctypes.Structure):
    _fields_ = [("page", wt.USHORT), ("usage", wt.USHORT), ("options", wt.DWORD), ("cible", wt.HWND)]


def touche_precise(vk, code, options):
    """Raw Input ne dit que « Maj », « Ctrl » ou « Alt » : on retrouve la gauche et la droite."""
    if vk == 0x10:
        return 0xA1 if code == 0x36 else 0xA0
    if vk == 0x11:
        return 0xA3 if options & 2 else 0xA2
    if vk == 0x12:
        return 0xA5 if options & 2 else 0xA4
    return vk


def lire_paquet(octets, nombre):
    """Découpe un paquet de RAWINPUT (64 bits). Renvoie [("touche", vk, enfoncée, injectée) | ("clic", injecté) | ("molette", injectée)…]"""
    vus, debut = [], 0
    for _ in range(nombre):
        genre = octets[debut]
        taille = int.from_bytes(octets[debut + 4:debut + 8], "little")
        if taille < _ENTETE:
            break
        corps = debut + _ENTETE
        if genre == 0:  # souris : la plupart des événements sont de simples mouvements, écartés ici
            boutons = octets[corps + 4] | octets[corps + 5] << 8
            if boutons:
                injecte = not any(octets[debut + 8:debut + 16])  # aucun appareil derrière : macro ou logiciel
                for b in _BOUTONS:
                    if boutons & b:
                        vus.append(("clic", injecte))
                if boutons & _MOLETTES:
                    vus.append(("molette", injecte))
        elif genre == 1:  # clavier
            code, options, _, vk = (octets[corps + i] | octets[corps + i + 1] << 8 for i in (0, 2, 4, 6))
            if vk != 0xFF:  # 0xFF : moitié d'une séquence d'échappement, pas une touche
                vus.append(("touche", touche_precise(vk, code, options), not options & 1, not any(octets[debut + 8:debut + 16])))
        debut += (taille + 7) & ~7
    return vus


class EntreesBrutes(threading.Thread):
    """`recevoir(evenements)` est appelé depuis ce thread, avec la liste rendue par lire_paquet."""

    def __init__(self, recevoir):
        super().__init__(name="entrees", daemon=True)
        self.recevoir, self.pret, self.marche = recevoir, threading.Event(), False

    def demarrer(self):
        """Renvoie False si Windows refuse (ou Python 32 bits) : l'appelant garde alors l'ancienne méthode."""
        if ctypes.sizeof(ctypes.c_void_p) != 8:
            return False
        self.start()
        self.pret.wait(3)
        return self.marche

    def run(self):
        try:
            u = self._ouvrir()
        except Exception:
            journaliser()
            u = None
        self.marche = bool(u)
        self.pret.set()
        while self.marche:
            try:
                self._vider(u)
            except Exception:
                journaliser()
                time.sleep(1)

    def _ouvrir(self):
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.CreateWindowExW.restype = wt.HWND
        u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [
            wt.HWND, wt.HANDLE, wt.HANDLE, ctypes.c_void_p]
        u.RegisterRawInputDevices.argtypes = [ctypes.POINTER(_APPAREIL), wt.UINT, wt.UINT]
        u.GetRawInputBuffer.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.UINT), wt.UINT]
        u.GetRawInputBuffer.restype = wt.UINT
        u.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
        u.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
        u.MsgWaitForMultipleObjectsEx.argtypes = [wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.DWORD]
        fenetre = u.CreateWindowExW(0, "STATIC", "lightAPM entrees", 0, 0, 0, 0, 0, wt.HWND(-3), None, None, None)  # invisible
        if not fenetre:
            return None
        # INPUTSINK : reçoit les événements même quand un jeu est au premier plan
        appareils = (_APPAREIL * 2)(_APPAREIL(1, 2, 0x100, fenetre), _APPAREIL(1, 6, 0x100, fenetre))
        if not u.RegisterRawInputDevices(appareils, 2, ctypes.sizeof(_APPAREIL)):
            return None
        self.tampon = (ctypes.c_ubyte * 65536)()
        return u

    def _vider(self, u):
        u.MsgWaitForMultipleObjectsEx(0, None, 1000, 0x1CFF, 0x4)  # dort tant que rien ne se passe
        time.sleep(PAUSE)  # laisse un paquet se former
        while True:
            taille = wt.UINT(ctypes.sizeof(self.tampon))
            n = u.GetRawInputBuffer(self.tampon, ctypes.byref(taille), _ENTETE)
            if n == 0 or n == 0xFFFFFFFF:
                break
            vus = lire_paquet(memoryview(self.tampon).cast("B"), n)
            if vus:
                self.recevoir(vus)
        m = wt.MSG()
        for a, b in ((0, 0xFE), (0x100, 0xFFFF)):  # tout sauf WM_INPUT, que GetRawInputBuffer lit lui-même
            while u.PeekMessageW(ctypes.byref(m), None, a, b, 1):
                u.DispatchMessageW(ctypes.byref(m))
