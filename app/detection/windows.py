"""Lecture des fenêtres et des processus avec l'API Windows.

On ne demande que PROCESS_QUERY_LIMITED_INFORMATION (le nom du programme) : jamais la mémoire d'un jeu,
rien n'est injecté. C'est ce que fait le Gestionnaire des tâches.
"""
import ctypes
import ctypes.wintypes as wt
import os
import re
from dataclasses import dataclass, field

from noyau.chemins import WIN, journaliser

ACCES_INFO = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_LAYERED = 0x8, 0x80, 0x80000


@dataclass
class Fenetre:
    """Une fenêtre et le programme qui l'affiche."""
    exe: str  # nom du fichier, en minuscules
    chemin: str = ""
    pid: int = 0
    titre: str = ""
    classe: str = ""
    plein_ecran: bool = False
    ecran_principal: bool = True
    outil: bool = False  # fenêtre utilitaire ou transparente (capture d'écran, overlay…)
    exclusif: bool = field(default=False, compare=False)  # plein écran Direct3D exclusif


class _InfosEcran(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


class _Processus(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


if WIN:
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ver = ctypes.WinDLL("version")
    _ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    u32.GetForegroundWindow.restype = wt.HWND
    u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    u32.MonitorFromWindow.restype = wt.HANDLE
    u32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
    u32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
    u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    u32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    u32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    u32.EnumWindows.argtypes = [_ENUM, wt.LPARAM]
    u32.EnumChildWindows.argtypes = [wt.HWND, _ENUM, wt.LPARAM]
    u32.IsWindowVisible.argtypes = [wt.HWND]
    u32.GetWindow.argtypes = [wt.HWND, ctypes.c_uint]
    u32.GetWindow.restype = wt.HWND
    k32.OpenProcess.restype = wt.HANDLE
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(_Processus)]
    ver.GetFileVersionInfoSizeW.argtypes = [wt.LPCWSTR, ctypes.c_void_p]
    ver.GetFileVersionInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p]
    ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                                   ctypes.POINTER(ctypes.c_uint)]


# ---------- Processus ----------
def chemin_processus(pid):
    h = k32.OpenProcess(ACCES_INFO, False, pid)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        return buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k32.CloseHandle(h)


def nom_processus(pid):
    """Nom du .exe sans ouvrir le processus : secours quand un anti-triche refuse l'accès."""
    instantane = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not instantane or instantane == wt.HANDLE(-1).value:
        return ""
    try:
        p = _Processus()
        p.dwSize = ctypes.sizeof(p)
        encore = k32.Process32FirstW(instantane, ctypes.byref(p))
        while encore:
            if p.th32ProcessID == pid:
                return p.szExeFile
            encore = k32.Process32NextW(instantane, ctypes.byref(p))
        return ""
    finally:
        k32.CloseHandle(instantane)


def processus_vivant(pid):
    if not WIN:
        return True
    h = k32.OpenProcess(ACCES_INFO, False, pid)
    if not h:
        return ctypes.get_last_error() == 5  # accès refusé (anti-triche) : il tourne encore
    try:
        code = wt.DWORD()
        return not k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value == 259  # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


# ---------- Fenêtres ----------
def fenetre_active():
    """Identifiant de la fenêtre au premier plan (lecture quasi gratuite)."""
    return (u32.GetForegroundWindow() or 0) if WIN else 0


def _pid(hwnd):
    pid = wt.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _texte(fonction, hwnd):
    buf = ctypes.create_unicode_buffer(256)
    fonction(hwnd, buf, 256)
    return buf.value


def _pid_heberge(hwnd, hote):
    """Les jeux du Microsoft Store sont affichés dans une fenêtre d'ApplicationFrameHost : on cherche le vrai."""
    trouve = []

    @_ENUM
    def voir(enfant, _):
        pid = _pid(enfant)
        if pid and pid != hote:
            trouve.append(pid)
            return False
        return True

    u32.EnumChildWindows(hwnd, voir, 0)
    return trouve[0] if trouve else 0


def decrire(hwnd):
    """Fenetre correspondant à `hwnd`, ou None (bureau, fenêtre de lightAPM, programme introuvable)."""
    if not WIN or not hwnd:
        return None
    pid = _pid(hwnd)
    if pid in (0, os.getpid()):
        return None
    chemin = chemin_processus(pid)
    if os.path.basename(chemin).lower() == "applicationframehost.exe":
        pid = _pid_heberge(hwnd, pid) or pid
        chemin = chemin_processus(pid)
    exe = os.path.basename(chemin).lower() or nom_processus(pid).lower()
    if not exe:
        return None
    infos = _InfosEcran()
    infos.cbSize = ctypes.sizeof(infos)
    ecran = u32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    r, plein, principal = wt.RECT(), False, True
    if ecran and u32.GetMonitorInfoW(ecran, ctypes.byref(infos)):
        m, principal = infos.rcMonitor, bool(infos.dwFlags & 1)
        plein = bool(u32.GetWindowRect(hwnd, ctypes.byref(r))) and r.left <= m.left and r.top <= m.top \
            and r.right >= m.right and r.bottom >= m.bottom
    style = u32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
    outil = bool(style & WS_EX_TOOLWINDOW) or bool(style & WS_EX_LAYERED and style & WS_EX_TOPMOST)
    return Fenetre(exe, chemin, pid, _texte(u32.GetWindowTextW, hwnd), _texte(u32.GetClassNameW, hwnd), plein,
                   principal, outil, plein and plein_ecran_exclusif())


def plein_ecran_exclusif():
    """Windows signale-t-il une application Direct3D en plein écran exclusif ? (quasiment toujours un jeu)"""
    etat = ctypes.c_int()
    try:
        ok = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(etat)) == 0
        return ok and etat.value == 3  # QUNS_RUNNING_D3D_FULL_SCREEN
    except (AttributeError, OSError):
        return False


def fenetres_ouvertes():
    """Programmes ayant une vraie fenêtre ouverte (pour choisir un jeu à la main), un par programme."""
    vues = {}
    if not WIN:
        return []

    @_ENUM
    def voir(hwnd, _):
        try:
            if u32.IsWindowVisible(hwnd) and not u32.GetWindow(hwnd, 4) and _texte(u32.GetWindowTextW, hwnd):
                f = decrire(hwnd)
                if f and not f.outil and f.exe not in vues:
                    vues[f.exe] = f
        except Exception:
            journaliser()
        return True

    u32.EnumWindows(voir, 0)
    return list(vues.values())


# ---------- Nom à afficher ----------
def _infos_version(chemin, champ):
    taille = ver.GetFileVersionInfoSizeW(chemin, None)
    if not taille:
        return ""
    data = ctypes.create_string_buffer(taille)
    if not ver.GetFileVersionInfoW(chemin, 0, taille, data):
        return ""
    p, n, langues = ctypes.c_void_p(), ctypes.c_uint(), []
    if ver.VerQueryValueW(data, r"\VarFileInfo\Translation", ctypes.byref(p), ctypes.byref(n)) and n.value >= 4:
        mots = ctypes.cast(p, ctypes.POINTER(ctypes.c_ushort))
        langues.append(f"{mots[0]:04x}{mots[1]:04x}")
    for langue in langues + ["040904b0", "040904e4", "000004b0"]:
        if ver.VerQueryValueW(data, f"\\StringFileInfo\\{langue}\\{champ}", ctypes.byref(p), ctypes.byref(n)) \
                and n.value:
            texte = ctypes.wstring_at(p.value, n.value).split("\0")[0].strip()
            if texte:
                return texte
    return ""


# Descriptions laissées par défaut par les moteurs de jeu : elles ne disent rien du jeu
_CREUX = re.compile(r"^(bootstrap.*|unity.*|ue4.*|unreal.*|game|client|application|launcher|.*win64.*|godot.*|\W*)$", re.I)


def nettoyer_nom(nom):
    nom = re.sub(r"\((tm|r|c)\)|[™®©]", "", nom, flags=re.I)
    nom = re.sub(r"[-_ ]*(win(64|32|gdk)|x64|x86|dx1[12])?[-_ ]*shipping$", "", nom, flags=re.I)
    nom = re.sub(r"\s+(client|game client)$", "", nom, flags=re.I)
    return re.sub(r"\s{2,}", " ", nom).strip(" -_")[:40]


def nom_programme(chemin, exe=""):
    """Nom lisible d'un programme : celui écrit dans le .exe, sinon le nom du fichier."""
    if WIN and chemin:
        for champ in ("ProductName", "FileDescription"):
            try:
                nom = nettoyer_nom(_infos_version(chemin, champ))
            except Exception:
                journaliser()
                break
            if nom and not _CREUX.match(nom):
                return nom
    base = os.path.splitext(re.split(r"[\\/]", chemin)[-1] or exe)[0]
    return nettoyer_nom(base) or exe
