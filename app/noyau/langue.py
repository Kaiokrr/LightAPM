"""Textes de l'app : T("English", "Français") renvoie celui de la langue choisie."""
import time

from noyau.config import cfg


def T(en, fr):
    return fr if cfg["language"] == "fr" else en


def duree(sec):
    m = int(sec // 60)
    if m < 1:
        return "< 1 min"
    if m < 60:
        return f"{m} min"
    return T(f"{m // 60}h{m % 60:02d}", f"{m // 60} h {m % 60:02d}")


def chrono(sec):
    h, reste = divmod(int(sec), 3600)
    return f"{h}:{reste // 60:02d}:{reste % 60:02d}" if h else f"{reste // 60}:{reste % 60:02d}"


def date_heure(ts):
    return time.strftime(T("%m/%d %H:%M", "%d/%m %H:%M"), time.localtime(ts))


def date_courte(ts):
    return time.strftime(T("%m/%d", "%d/%m"), time.localtime(ts))


def il_y_a(ts):
    d = max(0, time.time() - ts)
    if d < 3600:
        m = max(1, int(d // 60))
        return T(f"{m} min ago", f"il y a {m} min")
    if d < 86400:
        return T(f"{int(d // 3600)}h ago", f"il y a {int(d // 3600)} h")
    if d < 2 * 86400:
        return T("yesterday", "hier")
    return T(f"{int(d // 86400)} days ago", f"il y a {int(d // 86400)} j")


def nb_sessions(n):
    return f"{n} {T('session', 'partie')}{'s' if n > 1 else ''}"
