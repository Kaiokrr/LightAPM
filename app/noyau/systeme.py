"""Intégration à Windows : instance unique, démarrage automatique, identité dans la barre des tâches."""
import ctypes
import ctypes.wintypes as wt
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

from noyau import APP_ID, NOM
from noyau.chemins import APP, APPEL, ENTREE, LANCEUR, WIN, journaliser

CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
AU_DEMARRAGE = "--autostart" in sys.argv  # lancé par Windows
_mutex = None


# ---------- Une seule instance ----------
def instance_unique():
    """Deux lightAPM en même temps compteraient tout en double : le 2e demande au 1er de se montrer, puis sort."""
    global _mutex
    if not WIN:
        return
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype, k32.CreateMutexW.argtypes = wt.HANDLE, [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    k32.CloseHandle.argtypes = [wt.HANDLE]
    limite = time.monotonic() + (10 if "--restart" in sys.argv else 0)  # laisse l'ancienne se fermer
    while True:
        h = k32.CreateMutexW(None, False, r"Local\lightAPM_instance")
        if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
            _mutex = h
            return
        k32.CloseHandle(h)
        if time.monotonic() > limite:
            try:
                open(APPEL, "w").close()
            except OSError:
                pass
            sys.exit(0)
        time.sleep(0.25)


def appel_recu():
    """Vrai si quelqu'un a relancé lightAPM pendant qu'il tourne."""
    if not os.path.exists(APPEL):
        return False
    try:
        os.remove(APPEL)
    except OSError:
        pass
    return True


# ---------- Lancement ----------
def pythonw():
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    if "\\program files\\windowsapps\\" in exe.lower():  # Python du Microsoft Store : pas lançable directement
        exe = shutil.which("pythonw") or "pythonw.exe"
    return exe


def commande():
    return f'"{LANCEUR}"' if os.path.exists(LANCEUR) else f'"{pythonw()}" "{ENTREE}"'


def relancer():
    """Démarre une nouvelle instance ; l'appelant doit ensuite quitter."""
    subprocess.Popen([pythonw(), ENTREE, "--restart"], cwd=APP, close_fds=True)


def regler_autostart(actif):
    """Lancer avec Windows (clé Run de l'utilisateur, sans droits administrateur)."""
    if not WIN:
        return
    import winreg
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CLE_RUN, 0, winreg.KEY_SET_VALUE) as k:
            if actif:
                winreg.SetValueEx(k, NOM, 0, winreg.REG_SZ, commande() + " --autostart")
            else:
                try:
                    winreg.DeleteValue(k, NOM)
                except FileNotFoundError:
                    pass
    except OSError:
        journaliser()


def ouvrir_dossier(chemin):
    try:
        os.startfile(chemin) if WIN else subprocess.Popen(["xdg-open", chemin])
    except OSError:
        journaliser()


# ---------- Écrans ----------
def ecran_virtuel():
    """(x, y, largeur, hauteur) de l'ensemble des écrans, ou None hors Windows."""
    if not WIN:
        return None
    return tuple(ctypes.windll.user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))


def zone_travail(root):
    """(gauche, haut, droite, bas) de l'écran principal, sans la barre des tâches."""
    r = wt.RECT()
    if WIN and ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
        return r.left, r.top, r.right, r.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def geometrie_valide(geom):
    """Vrai si la fenêtre (« LxH+X+Y ») tomberait bien sur un écran branché."""
    m = re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", geom)
    if not m:
        return False
    _, _, x, y = map(int, m.groups())
    v = ecran_virtuel()
    return v is None or (v[0] - 50 <= x <= v[0] + v[2] - 100 and v[1] - 10 <= y <= v[1] + v[3] - 100)


# ---------- Fenêtre ----------
def declarer_zoom():
    """À appeler avant d'ouvrir la moindre fenêtre : on dessine à la vraie résolution de chaque écran, sans flou."""
    if WIN:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # par écran
        except (AttributeError, OSError):
            pass


def zoom(fenetre):
    """Zoom de Windows sur l'écran où se trouve la fenêtre (1.25 pour 125 %)."""
    if not WIN:
        return 1.0
    try:
        u = ctypes.WinDLL("user32")
        u.MonitorFromWindow.restype, u.MonitorFromWindow.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint]
        x, y = ctypes.c_uint(), ctypes.c_uint()
        ecran = u.MonitorFromWindow(poignee(fenetre), 2)  # le plus proche
        if ctypes.WinDLL("shcore").GetDpiForMonitor(ctypes.c_void_p(ecran), 0, ctypes.byref(x), ctypes.byref(y)) == 0 and x.value:
            return x.value / 96
    except (AttributeError, OSError):
        pass
    return fenetre.winfo_fpixels("1i") / 96


def poignee(fenetre):
    """HWND de la fenêtre Windows qui entoure une fenêtre Tk."""
    u = ctypes.WinDLL("user32")
    u.GetParent.restype, u.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    return u.GetParent(fenetre.winfo_id()) or fenetre.winfo_id()


def declarer_app():
    """Sans ça, Windows regroupe la fenêtre sous l'icône de Python."""
    if WIN:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass


def colorer_titre(fenetre, fond, texte, sombre):
    """Barre de titre à la couleur du thème (Windows 11), ou au moins claire ou sombre (Windows 10)."""
    if not WIN:
        return
    try:
        oui = ctypes.c_int(int(sombre))
        for attribut in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE, et son numéro dans les premiers Windows 10
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(poignee(fenetre)), attribut, ctypes.byref(oui), 4) == 0:
                break
        for attribut, h in ((35, fond), (36, texte)):  # DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR
            bgr = ctypes.c_int(int(h[5:7] + h[3:5] + h[1:3], 16))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(poignee(fenetre)), attribut,
                                                       ctypes.byref(bgr), 4)
    except (AttributeError, OSError):
        pass


_icones = {}  # images chargées pour la fenêtre : (grande, petite)


def poser_icone(fenetre, ico):
    """Icône de la fenêtre et de la barre des tâches (Tk seul ne suffit pas toujours, d'où WM_SETICON)."""
    if not WIN:
        return
    try:
        u = ctypes.WinDLL("user32")
        u.LoadImageW.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_uint]
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        hwnd = poignee(fenetre)
        for mesure, grande in ((11, 1), (49, 0)):  # SM_CXICON, SM_CXSMICON
            n = u.GetSystemMetrics(mesure)
            image = u.LoadImageW(None, ico, 1, n, n, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if image:
                u.SendMessageW(hwnd, 0x80, grande, image)  # WM_SETICON
                ancienne, _icones[grande] = _icones.get(grande), image
                if ancienne:
                    u.DestroyIcon(ctypes.c_void_p(ancienne))
        _identite(hwnd, ico)
    except Exception:
        journaliser()


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    @classmethod
    def de(cls, s):
        g = cls()
        ctypes.memmove(ctypes.addressof(g), uuid.UUID(s).bytes_le, 16)
        return g


class _CLE(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_ulong)]


class _VALEUR(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("p", ctypes.c_void_p), ("p2", ctypes.c_void_p)]


def _identite(hwnd, ico):
    """Identité propre dans la barre des tâches : bon logo même avec le Python du Store, et l'app épinglée
    relance bien lightAPM."""
    try:
        ctypes.OleDLL("ole32").CoInitialize(None)
    except OSError:
        pass
    magasin = ctypes.c_void_p()
    ctypes.OleDLL("shell32").SHGetPropertyStoreForWindow(
        ctypes.c_void_p(hwnd), ctypes.byref(_GUID.de("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")), ctypes.byref(magasin))
    if not magasin:
        return
    vt = ctypes.cast(ctypes.cast(magasin, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    fixer = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(_CLE), ctypes.POINTER(_VALEUR))(vt[6])
    valider = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p)(vt[7])
    liberer = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])
    textes = []
    try:
        # 2 commande de relance, 4 nom affiché, 3 icône, puis 5 identifiant de l'app
        for pid, val in ((2, commande()), (4, NOM), (3, ico + ",0"), (5, APP_ID)):
            b = ctypes.create_unicode_buffer(val)
            textes.append(b)
            fixer(magasin, ctypes.byref(_CLE(_GUID.de("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid)),
                  ctypes.byref(_VALEUR(31, 0, 0, 0, ctypes.cast(b, ctypes.c_void_p), None)))  # VT_LPWSTR
        valider(magasin)
    finally:
        liberer(magasin)
