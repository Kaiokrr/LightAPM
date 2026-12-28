"""Statistiques par jeu (data/stats.json) : sessions enregistrées, moyennes, export.

{"schema": 2, "apps": {"cs2.exe": {"name", "path", "cat": "jeux" | "ignore" | "doute", "choix": bool, "sessions"}}}
`choix` : la catégorie a été décidée par l'utilisateur, la détection ne la change plus.
"""
import csv
import os
import shutil
import time

from noyau.chemins import STATS, attendre_ecritures, ecrire_json, journaliser, lire_json

JEU, IGNORE, DOUTE = "jeux", "ignore", "doute"
AFK_APM = 5  # une minute sous ce seuil est une pause : ignorée pour le low


class Session:
    """Partie en cours sur un jeu. Les durées sont en temps actif (AFK et pauses exclus)."""

    def __init__(self, exe, pid):
        self.exe, self.pid = exe, pid
        self.debut = self.vu = time.time()
        self.duree, self.actions = 0.0, 0
        self.minutes = []  # APM de chaque minute complète
        self._t, self._n = 0.0, 0

    def ajouter(self, dt, n):
        self.duree += dt
        self.actions += n
        self._t += dt
        self._n += n
        if self._t >= 60:
            self.minutes.append(self._n * 60 / self._t)
            self._t, self._n = 0.0, 0
        self.vu = time.time()

    @property
    def moyenne(self):
        return self.actions * 60 / self.duree if self.duree else 0

    def resume(self):
        # Peak et low : seulement des minutes complètes. Vingt secondes de fin de partie ramenées à une minute
        # fausseraient le peak ; elles comptent quand même dans la moyenne.
        moy = self.moyenne
        actives = [m for m in self.minutes if m >= AFK_APM]
        return {"start": round(self.debut), "end": round(self.vu), "duration": round(self.duree),
                "actions": self.actions, "avg": round(moy), "peak": round(max(self.minutes + [moy])),
                "low": round(min(actives + [moy])) if actives else 0, "min": [round(m) for m in self.minutes]}


def agreger(sessions):
    """Résumé d'une liste de sessions."""
    temps = sum(s["duration"] for s in sessions)
    lows = [s["low"] for s in sessions if s["low"] > 0]
    recentes = sessions[-5:]
    temps5 = sum(s["duration"] for s in recentes)
    return {"n": len(sessions), "temps": temps, "actions": sum(s["actions"] for s in sessions),
            "avg": round(sum(s["actions"] for s in sessions) * 60 / temps) if temps else 0,
            "avg5": round(sum(s["actions"] for s in recentes) * 60 / temps5) if temps5 else 0,
            "peak": max((s["peak"] for s in sessions), default=0),
            "low": round(sum(lows) / len(lows)) if lows else 0}


class Stats:
    def __init__(self, chemin=STATS):
        self.chemin = chemin
        self.apps = {}
        self.schema = 2
        self._charger()

    # --- Fichier ---
    def _charger(self):
        attendre_ecritures()
        for chemin in (self.chemin, self.chemin + ".bak"):
            if not os.path.exists(chemin):
                continue
            try:
                d = lire_json(chemin)
                self.apps = {e: self._propre(e, a) for e, a in d["apps"].items() if isinstance(a, dict)}
                self.schema = d.get("schema", 1)
                break
            except Exception:  # fichier abîmé : on le met de côté au lieu de l'écraser, et on tente la copie
                journaliser()
                try:
                    shutil.copy2(chemin, f"{chemin}.abime-{int(time.time())}")
                except OSError:
                    pass
        if self.schema < 2:
            try:
                shutil.copy2(self.chemin, self.chemin + ".v1")
            except OSError:
                pass

    @staticmethod
    def _propre(exe, a):
        sessions = []
        for s in a.get("sessions", []):
            try:
                s = {k: s.get(k, 0) for k in ("start", "end", "duration", "actions", "avg", "peak", "low")} \
                    | {"min": list(s.get("min", []))}
                s["peak"], s["low"] = max(s["peak"], s["avg"]), min(s["low"], s["avg"])
                sessions.append(s)
            except (AttributeError, TypeError):
                continue
        return {"name": str(a.get("name") or exe), "path": a.get("path", ""), "cat": a.get("cat", DOUTE),
                "choix": bool(a.get("choix")), "sessions": sessions}

    def enregistrer(self, en_cours=(), duree_min=60):
        """`en_cours` : sessions ouvertes, écrites aussi pour ne rien perdre si le PC s'éteint."""
        apps = {}
        for exe, a in self.apps.items():
            ss = a["sessions"] + [s.resume() for s in en_cours if s.exe == exe and s.duree >= duree_min]
            apps[exe] = dict(a, sessions=ss)
        try:
            if os.path.exists(self.chemin) and self._copie_ancienne():
                shutil.copy2(self.chemin, self.chemin + ".bak")
            ecrire_json(self.chemin, {"schema": 2, "apps": apps}, separators=(",", ":"))
        except Exception:
            journaliser()

    def _copie_ancienne(self):
        """Une copie de secours par jour suffit."""
        bak = self.chemin + ".bak"
        return not os.path.exists(bak) or time.time() - os.path.getmtime(bak) > 86400

    def reclasser(self, classer):
        """Passage de la 1.x à la 2.0 : `classer(exe, chemin)` -> catégorie. Rien n'est effacé, les
        programmes qui ne sont pas des jeux sont seulement ignorés (récupérables dans les réglages)."""
        if self.schema >= 2:
            return False
        for exe, a in self.apps.items():
            verdict = classer(exe, a["path"])
            if a["cat"] == JEU and verdict == IGNORE and not a["path"]:
                verdict = JEU
            a["cat"] = verdict
        self.schema = 2
        return True

    # --- Programmes ---
    def categorie_choisie(self, exe):
        a = self.apps.get(exe)
        return a["cat"] if a and a["choix"] else None

    def inscrire(self, exe, chemin, nom, cat):
        a = self.apps.get(exe)
        if a is None:
            a = self.apps[exe] = {"name": nom, "path": chemin, "cat": cat, "choix": False, "sessions": []}
        elif not a["choix"]:
            a["cat"] = cat
        a["path"] = a["path"] or chemin
        return a

    def choisir(self, exe, cat, chemin="", nom=""):
        """Décision de l'utilisateur : c'est un jeu / ce n'en est pas un."""
        a = self.inscrire(exe, chemin, nom or exe, cat)
        a["cat"], a["choix"] = cat, True

    def oublier(self, exe):
        self.apps.pop(exe, None)

    def nom(self, exe):
        return self.apps[exe]["name"] if exe in self.apps else exe

    def de_categorie(self, cat):
        return [(e, a) for e, a in self.apps.items() if a["cat"] == cat]

    def jeux(self, tri="recent"):
        """Jeux ayant au moins une session. tri : recent, apm, temps, nom."""
        cles = {"recent": lambda x: -x[1]["sessions"][-1]["end"], "nom": lambda x: x[1]["name"].lower(),
                "apm": lambda x: -agreger(x[1]["sessions"])["avg"],
                "temps": lambda x: -agreger(x[1]["sessions"])["temps"]}
        return sorted((x for x in self.de_categorie(JEU) if x[1]["sessions"]), key=cles[tri])

    def dernieres_sessions(self, n):
        tout = [(a["name"], e, s) for e, a in self.de_categorie(JEU) for s in a["sessions"]]
        return sorted(tout, key=lambda x: -x[2]["end"])[:n]

    def aujourd_hui(self):
        minuit = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        return [s for _, a in self.de_categorie(JEU) for s in a["sessions"] if s["end"] >= minuit]

    # --- Export ---
    def exporter_csv(self, chemin):
        """Une ligne par session, lisible directement par Excel."""
        with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(("game", "start", "end", "duration_s", "actions", "avg_apm", "peak_apm", "low_apm"))
            for exe, a in self.jeux("nom"):
                for s in a["sessions"]:
                    dates = [time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(s[k])) for k in ("start", "end")]
                    w.writerow((a["name"], *dates, s["duration"], s["actions"], s["avg"], s["peak"], s["low"]))
