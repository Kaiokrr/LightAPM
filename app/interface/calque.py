"""Fenêtre flottante transparente, au pixel près.

Tk ne connaît qu'une couleur « trou », d'où des bords crénelés. Ici, Windows reçoit une image avec sa transparence
(UpdateLayeredWindow) : bords lissés, lueurs et fondus, sans rien injecter dans le jeu. Verrouillée, la souris
passe à travers ; elle ne prend jamais le focus et n'apparaît pas dans Alt+Tab.
"""
import ctypes
import ctypes.wintypes as wt
import time
import tkinter as tk

from PIL import Image, ImageChops, ImageTk

from noyau.chemins import WIN, journaliser

CLASSE = "lightAPM.calque"
REPRENDRE = 0x8001  # message à nous : reprendre la souris au milieu d'un glissement
_LRESULT = ctypes.c_ssize_t
if WIN:
    _PROC = ctypes.WINFUNCTYPE(_LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class _WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("proc", ctypes.c_void_p), ("cls", ctypes.c_int), ("wnd", ctypes.c_int),
                ("inst", wt.HANDLE), ("icone", wt.HANDLE), ("curseur", wt.HANDLE), ("fond", wt.HANDLE),
                ("menu", wt.LPCWSTR), ("nom", wt.LPCWSTR)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("taille", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("plans", wt.WORD), ("bits", wt.WORD),
                ("compression", wt.DWORD), ("octets", wt.DWORD), ("ppx", wt.LONG), ("ppy", wt.LONG),
                ("couleurs", wt.DWORD), ("importantes", wt.DWORD), ("palette", wt.DWORD * 3)]


class _MELANGE(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


class Calque:
    """Version Windows. `sur_pose(x, y)` est appelé quand l'utilisateur lâche la fenêtre après l'avoir glissée ;
    il ne doit pas toucher à Tk (on est au milieu d'un message Windows)."""

    def __init__(self, sur_pose):
        self.sur_pose, self.glisse, self.visible = sur_pose, None, False
        self.x = self.y = 0
        self.libre = False
        self._taille, self._dib = None, None
        u = self.u = ctypes.WinDLL("user32", use_last_error=True)
        g = self.g = ctypes.WinDLL("gdi32")
        k = ctypes.WinDLL("kernel32")
        k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = wt.HMODULE, [wt.LPCWSTR]
        u.CreateWindowExW.restype = wt.HWND
        u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [
            wt.HWND, wt.HANDLE, wt.HANDLE, ctypes.c_void_p]
        u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = _LRESULT, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        u.LoadCursorW.restype, u.LoadCursorW.argtypes = wt.HANDLE, [wt.HANDLE, ctypes.c_void_p]
        u.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC,
                                          ctypes.POINTER(wt.POINT), wt.DWORD, ctypes.POINTER(_MELANGE), wt.DWORD]
        u.SetWindowPos.argtypes = [wt.HWND, ctypes.c_void_p] + [ctypes.c_int] * 4 + [wt.UINT]
        u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
        u.SetCapture.argtypes, u.DestroyWindow.argtypes = [wt.HWND], [wt.HWND]
        u.PostMessageW.argtypes, u.GetKeyState.restype = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM], ctypes.c_short
        u.GetWindowLongW.argtypes, u.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int], [wt.HWND, ctypes.c_int, wt.LONG]
        u.GetDC.restype, u.GetDC.argtypes = wt.HDC, [wt.HWND]
        u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
        g.CreateCompatibleDC.restype, g.CreateCompatibleDC.argtypes = wt.HDC, [wt.HDC]
        g.CreateDIBSection.restype = wt.HANDLE
        g.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
        g.SelectObject.restype, g.SelectObject.argtypes = wt.HANDLE, [wt.HDC, wt.HANDLE]
        g.DeleteObject.argtypes, g.DeleteDC.argtypes = [wt.HANDLE], [wt.HDC]

        self._proc = _PROC(self._message)  # à garder en vie autant que la fenêtre
        inst = k.GetModuleHandleW(None)
        c = _WNDCLASS(0, ctypes.cast(self._proc, ctypes.c_void_p), 0, 0, inst, None, u.LoadCursorW(None, 32646), None, None, CLASSE)
        u.RegisterClassW(ctypes.byref(c))
        for _ in range(5):  # juste après l'ouverture de session, Windows peut refuser un instant
            # LAYERED, TRANSPARENT, TOPMOST, TOOLWINDOW, NOACTIVATE ; WS_POPUP
            self.hwnd = u.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x8000000, CLASSE, "lightAPM overlay", 0x80000000,
                                          0, 0, 1, 1, None, None, inst, None)
            if self.hwnd:
                break
            time.sleep(.1)
        else:
            raise ctypes.WinError(ctypes.get_last_error())
        self._dc = g.CreateCompatibleDC(None)

    # --- Souris (seulement quand l'overlay est déverrouillé) ---
    def _message(self, hwnd, msg, wp, lp):
        try:
            if msg == 0x21:  # WM_MOUSEACTIVATE
                return 3  # MA_NOACTIVATE
            if msg == 0x215 and self.glisse and lp != hwnd:  # WM_CAPTURECHANGED : Tk vient de nous prendre la souris
                self.u.PostMessageW(hwnd, REPRENDRE, 0, 0)  # interdit de la reprendre pendant ce message
                return 0
            if msg == REPRENDRE and self.glisse:
                if self.u.GetKeyState(1) < 0:  # bouton toujours enfoncé
                    self.u.SetCapture(hwnd)
                    self._suivre(hwnd)
                else:
                    self._lacher()
                return 0
            if msg in (0x201, 0x200, 0x202) and self.libre:  # bouton gauche enfoncé, mouvement, relâché
                if msg == 0x201:
                    p = self._souris()
                    self.glisse = (p.x - self.x, p.y - self.y)
                    self.u.SetCapture(hwnd)
                elif self.glisse and msg == 0x200 and wp & 1:
                    self._suivre(hwnd)
                elif self.glisse:  # relâché, ici ou ailleurs
                    self._lacher()
                return 0
        except Exception:
            journaliser()
        return self.u.DefWindowProcW(hwnd, msg, wp, lp)

    # --- Glissement ---
    def _souris(self):
        p = wt.POINT()
        self.u.GetCursorPos(ctypes.byref(p))
        return p

    def _suivre(self, hwnd):
        p = self._souris()
        self.x, self.y = p.x - self.glisse[0], p.y - self.glisse[1]
        self.u.SetWindowPos(hwnd, None, self.x, self.y, 0, 0, 0x1 | 0x4 | 0x10)  # NOSIZE, NOZORDER, NOACTIVATE

    def _lacher(self):
        self.glisse = None
        self.u.ReleaseCapture()
        self.sur_pose(self.x, self.y)

    # --- Image ---
    def _surface(self, w, h):
        """Zone de mémoire partagée avec Windows, recréée seulement si la taille change."""
        if self._taille != (w, h):
            bits = ctypes.c_void_p()
            infos = _BITMAPINFO(40, w, -h, 1, 32, 0, w * h * 4)
            dib = self.g.CreateDIBSection(self._dc, ctypes.byref(infos), 0, ctypes.byref(bits), None, 0)
            if not dib:
                raise MemoryError("CreateDIBSection")
            self.g.SelectObject(self._dc, dib)
            if self._dib:
                self.g.DeleteObject(self._dib)
            self._dib, self._bits, self._taille = dib, bits, (w, h)
        return self._bits

    def afficher(self, im, x, y, alpha=1.0):
        """Montre `im` (RGBA) avec son coin en (x, y). Pendant un glissement, la souris décide de la position."""
        w, h = im.size
        if not self.glisse:
            self.x, self.y = int(x), int(y)
        r, v, b, a = im.split()
        r, v, b = (ImageChops.multiply(c, a) for c in (r, v, b))  # Windows veut des couleurs déjà multipliées
        ctypes.memmove(self._surface(w, h), Image.merge("RGBA", (b, v, r, a)).tobytes(), w * h * 4)
        mel = _MELANGE(0, 0, max(0, min(255, round(alpha * 255))), 1)  # AC_SRC_OVER, AC_SRC_ALPHA
        self.u.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(wt.POINT(self.x, self.y)), ctypes.byref(wt.SIZE(w, h)),
                                   self._dc, ctypes.byref(wt.POINT(0, 0)), 0, ctypes.byref(mel), 2)  # ULW_ALPHA
        if not self.visible:
            self.visible = True
            self.u.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE
            self.devant()

    def devant(self):
        """Repasse au-dessus de tout, sans prendre le focus au jeu."""
        self.u.SetWindowPos(self.hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # HWND_TOPMOST

    def cacher(self):
        if self.visible:
            self.visible = False
            self.u.ShowWindow(self.hwnd, 0)

    def liberer(self, libre):
        """Déverrouillé : la souris peut l'attraper. Verrouillé : elle passe à travers."""
        self.libre = libre
        if self.glisse and not libre:  # verrouillé (F8) en plein glissement
            self._lacher()
        style = self.u.GetWindowLongW(self.hwnd, -20)
        self.u.SetWindowLongW(self.hwnd, -20, style & ~0x20 if libre else style | 0x20)

    def detruire(self):
        self.u.DestroyWindow(self.hwnd)
        if self._dib:
            self.g.DeleteDC(self._dc)
            self.g.DeleteObject(self._dib)
            self._dib = None


class CalqueTk:
    """Secours en Tk pur (développement hors Windows) : mêmes méthodes, bords moins fins."""
    TROU = "#010101"

    def __init__(self, sur_pose, root):
        self.sur_pose, self.glisse, self.visible, self.libre = sur_pose, None, False, False
        self.x = self.y = 0
        self.w = tk.Toplevel(root)
        self.w.withdraw()
        self.w.overrideredirect(True)
        self.w.attributes("-topmost", True)
        if WIN:
            self.w.attributes("-transparentcolor", self.TROU)
        self.l = tk.Label(self.w, bg=self.TROU, bd=0, highlightthickness=0)
        self.l.pack()
        self.l.bind("<Button-1>", lambda e: self.libre and setattr(self, "glisse", (e.x_root - self.x, e.y_root - self.y)))
        self.l.bind("<B1-Motion>", self._bouger)
        self.l.bind("<ButtonRelease-1>", self._lacher)

    def _bouger(self, e):
        if self.glisse:
            self.x, self.y = e.x_root - self.glisse[0], e.y_root - self.glisse[1]
            self.w.geometry(f"+{self.x}+{self.y}")

    def _lacher(self, _):
        if self.glisse:
            self.glisse = None
            self.sur_pose(self.x, self.y)

    def afficher(self, im, x, y, alpha=1.0):
        if not self.glisse:
            self.x, self.y = int(x), int(y)
        fond = Image.new("RGB", im.size, self.TROU)
        fond.paste(im, (0, 0), im.getchannel("A").point(lambda v: 0 if v < 110 else v))
        self.image = ImageTk.PhotoImage(fond)
        self.l.configure(image=self.image, cursor="fleur" if self.libre else "arrow")
        self.w.geometry(f"+{self.x}+{self.y}")
        self.w.attributes("-alpha", alpha)
        if not self.visible:
            self.visible = True
            self.w.deiconify()

    def devant(self):
        self.w.attributes("-topmost", True)

    def cacher(self):
        if self.visible:
            self.visible = False
            self.w.withdraw()

    def liberer(self, libre):
        self.libre = libre

    def detruire(self):
        self.w.destroy()


def creer(sur_pose, root):
    if WIN:
        try:
            return Calque(sur_pose)
        except Exception:
            journaliser()
    return CalqueTk(sur_pose, root)
