"""Dogrou : des groupes d'applications posés sur le bureau Windows 1.1.1 - Windows 10/11, Linux, macOS.

Installation :  py -m pip install PySide6
Lancement    :  double-clic sur ce fichier (une seule fois : ensuite, Dogrou
                démarre tout seul avec Windows)
"""
import ctypes
import json
import math
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import traceback
import unicodedata
import uuid
from collections import Counter
from ctypes import wintypes as w
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, QEvent, QFile, QFileInfo, QLockFile,
                            QMimeData, QParallelAnimationGroup, QPoint,
                            QPropertyAnimation, QRect, QRectF, QSettings, QSize,
                            QStandardPaths, Qt, QTimer, QUrl, QVariantAnimation)
from PySide6.QtGui import (QColor, QCursor, QDesktopServices, QDrag, QFont, QIcon, QImage,
                           QKeySequence, QPainter, QPen, QPixmap, QShortcut)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox,
                               QColorDialog, QDialog, QDialogButtonBox,
                               QFileDialog, QFileIconProvider, QFormLayout,
                               QFrame, QInputDialog, QLabel, QLineEdit,
                               QListView, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
LINUX = not (WINDOWS or MAC)
if os.environ.get("APPDATA"):
    DONNEES = Path(os.environ["APPDATA"]) / "DossiersBureau"
elif MAC:
    DONNEES = Path.home() / "Library/Application Support/Dogrou"
else:
    DONNEES = Path.home() / ".config/Dogrou"
RESERVE = Path.home() / "Dogrou"     # les raccourcis rangés sont déplacés ici
CONFIG = DONNEES / "dossiers.json"
APPARENCE = DONNEES / "apparence.json"
SAUVEGARDE_ICONES = DONNEES / "positions_icones.json"
DEPLACEES = DONNEES / "icones_poussees.json"
VERSION = "1.1.1"
PAGE_MAJ = "https://github.com/Koro9639/Dogrou/releases/latest"
DELAI_ICONES = 60_000                # attente avant de déplacer des icônes (ms)
MAXI = 8                             # colonnes / lignes maximum
MARGE = 8                            # bord intérieur
COIN = 18                            # zone de redimensionnement
SERVEUR = "Dogrou-" + os.environ.get("USERNAME", os.environ.get("USER", "moi"))

dossiers = []                        # les Dogrous affichés
minuteur_icones = None               # délai avant de toucher aux icônes
grille = {"cx": 76, "cy": 94, "icone": 48}   # calquée sur le bureau
reglages = {"theme": True, "couleur": "#2b211c", "opacite": 75,
            "bordure": 1, "couleur_bordure": "#888888", "arrondi": 16,
            "animations": True, "ecart": 10, "recherche": True}
_cache = {}


def journal():
    """Note l'erreur en cours dans erreur.log (un .pyw n'a pas de console)."""
    DONNEES.mkdir(parents=True, exist_ok=True)
    with open(DONNEES / "erreur.log", "a", encoding="utf-8") as f:
        f.write(traceback.format_exc() + "\n")


# ====================================================================
#  Partie Windows
# ====================================================================
if WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32")
    comctl32 = ctypes.WinDLL("comctl32")
    PTR = ctypes.c_void_p

    def api(dll, nom, retour, *args):
        f = getattr(dll, nom)
        f.restype, f.argtypes = retour, args
        return f

    FindWindow = api(user32, "FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR)
    FindWindowEx = api(user32, "FindWindowExW", w.HWND,
                       w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR)
    SendMessage = api(user32, "SendMessageW", PTR, w.HWND, w.UINT, PTR, PTR)
    SetOwner = api(user32, "SetWindowLongPtrW" if ctypes.sizeof(PTR) == 8
                   else "SetWindowLongW", PTR, w.HWND, ctypes.c_int, PTR)
    GetStyle = api(user32, "GetWindowLongW", w.LONG, w.HWND, ctypes.c_int)
    GetWindowRect = api(user32, "GetWindowRect", w.BOOL,
                        w.HWND, ctypes.POINTER(w.RECT))
    GetClientRect = api(user32, "GetClientRect", w.BOOL,
                        w.HWND, ctypes.POINTER(w.RECT))
    MapPoints = api(user32, "MapWindowPoints", ctypes.c_int,
                    w.HWND, w.HWND, ctypes.POINTER(w.POINT), w.UINT)
    SetWindowPos = api(user32, "SetWindowPos", w.BOOL, w.HWND, w.HWND,
                       ctypes.c_int, ctypes.c_int, ctypes.c_int,
                       ctypes.c_int, w.UINT)
    GetPid = api(user32, "GetWindowThreadProcessId", w.DWORD,
                 w.HWND, ctypes.POINTER(w.DWORD))
    OpenProcess = api(kernel32, "OpenProcess", w.HANDLE,
                      w.DWORD, w.BOOL, w.DWORD)
    Alloc = api(kernel32, "VirtualAllocEx", PTR,
                w.HANDLE, PTR, ctypes.c_size_t, w.DWORD, w.DWORD)
    Free = api(kernel32, "VirtualFreeEx", w.BOOL,
               w.HANDLE, PTR, ctypes.c_size_t, w.DWORD)
    Lire = api(kernel32, "ReadProcessMemory", w.BOOL,
               w.HANDLE, PTR, PTR, ctypes.c_size_t, PTR)
    Ecrire = api(kernel32, "WriteProcessMemory", w.BOOL,
                 w.HANDLE, PTR, PTR, ctypes.c_size_t, PTR)
    Fermer = api(kernel32, "CloseHandle", w.BOOL, w.HANDLE)

    class SHFILEINFO(ctypes.Structure):
        _fields_ = [("hIcon", w.HICON), ("iIcon", ctypes.c_int),
                    ("attr", w.DWORD), ("nom", w.WCHAR * 260),
                    ("type", w.WCHAR * 80)]

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD),
                    ("d", ctypes.c_ubyte * 8)]

    class LVITEM(ctypes.Structure):
        _fields_ = [("mask", w.UINT), ("iItem", ctypes.c_int),
                    ("iSubItem", ctypes.c_int), ("state", w.UINT),
                    ("stateMask", w.UINT), ("pszText", PTR),
                    ("cchTextMax", ctypes.c_int), ("iImage", ctypes.c_int),
                    ("lParam", w.LPARAM), ("reste", ctypes.c_byte * 40)]

    SHGetFileInfo = api(shell32, "SHGetFileInfoW", PTR, w.LPCWSTR, w.DWORD,
                        ctypes.POINTER(SHFILEINFO), w.UINT, w.UINT)
    SHGetImageList = api(shell32, "SHGetImageList", ctypes.c_long,
                         ctypes.c_int, ctypes.POINTER(GUID),
                         ctypes.POINTER(PTR))
    GetIcon = api(comctl32, "ImageList_GetIcon", w.HICON,
                  PTR, ctypes.c_int, w.UINT)
    DestroyIcon = api(user32, "DestroyIcon", w.BOOL, w.HICON)

    def icone_windows(chemin):
        """La même icône que sur le bureau, sans la petite flèche."""
        info = SHFILEINFO()
        if not SHGetFileInfo(os.path.normpath(chemin), 0, ctypes.byref(info),
                             ctypes.sizeof(info), 0x4000):  # index système
            return None
        iid = GUID(0x46EB5926, 0x582E, 0x4017, (ctypes.c_ubyte * 8)(
            0x9F, 0xDF, 0xE8, 0x99, 0x8D, 0xAA, 0x09, 0x50))
        liste = PTR()
        if SHGetImageList(2, ctypes.byref(iid), ctypes.byref(liste)) != 0:
            return None
        h = GetIcon(liste, info.iIcon, 1)
        if not h:
            return None
        image = QImage.fromHICON(h)
        DestroyIcon(h)
        return None if image.isNull() else QIcon(QPixmap.fromImage(image))

    def bureau():
        """(fenêtre hôte du bureau, liste des icônes du bureau)."""
        hote = FindWindow("Progman", None)
        vue = FindWindowEx(hote, None, "SHELLDLL_DefView", None)
        autre = None
        while not vue:
            autre = FindWindowEx(None, autre, "WorkerW", None)
            if not autre:
                return None, None
            hote, vue = autre, FindWindowEx(autre, None,
                                            "SHELLDLL_DefView", None)
        return hote, FindWindowEx(vue, None, "SysListView32", None)


class Bureau:
    """Lit et déplace les icônes du bureau (elles appartiennent à Explorer)."""

    def __enter__(self):
        _, self.liste = bureau()
        if not self.liste:
            raise OSError("bureau introuvable")
        pid = w.DWORD()
        GetPid(self.liste, ctypes.byref(pid))
        self.proc = OpenProcess(0x0008 | 0x0010 | 0x0020, False, pid.value)
        self.mem = Alloc(self.proc, None, 4096, 0x3000, 0x04) if self.proc else None
        if not self.mem:
            raise OSError("accès à l'Explorateur refusé")
        return self

    def __exit__(self, *_):
        Free(self.proc, self.mem, 0, 0x8000)
        Fermer(self.proc)

    def pas(self):
        v = SendMessage(self.liste, 0x1033, 0, 0) or 0
        return v & 0xFFFF, (v >> 16) & 0xFFFF

    def icones(self):
        resultat = []
        texte = self.mem + 1024
        for i in range(SendMessage(self.liste, 0x1004, 0, 0) or 0):
            point = w.POINT()
            SendMessage(self.liste, 0x1010, i, self.mem)
            Lire(self.proc, self.mem, ctypes.byref(point),
                 ctypes.sizeof(point), None)
            item = LVITEM(pszText=texte, cchTextMax=260)
            Ecrire(self.proc, self.mem, ctypes.byref(item),
                   ctypes.sizeof(item), None)
            SendMessage(self.liste, 0x1073, i, self.mem)
            nom = ctypes.create_unicode_buffer(261)
            Lire(self.proc, texte, nom, 520, None)
            resultat.append((i, nom.value, point.x, point.y))
        return resultat

    def placer(self, i, x, y):
        SendMessage(self.liste, 0x100F, i, (x & 0xFFFF) | ((y & 0xFFFF) << 16))


def deplacements(positions, reservees, colonnes, lignes):
    """positions : {icône: (colonne, ligne)}. Renvoie les icônes à pousser,
    chacune vers la case libre la plus proche."""
    prises = set(positions.values()) | reservees
    libres = [(c, l) for c in range(colonnes) for l in range(lignes)
              if (c, l) not in prises]
    nouveaux = {}
    for cle, (c, l) in positions.items():
        if (c, l) in reservees and libres:
            cible = min(libres, key=lambda p: (p[0] - c) ** 2 + (p[1] - l) ** 2)
            libres.remove(cible)
            nouveaux[cle] = cible
    return nouveaux


def replacer(positions, reservees, colonnes, lignes, memoire):
    """positions : {nom: case}. memoire : {nom: [case d'origine, case poussée]}.
    Renvoie (icônes à déplacer, nouvelle mémoire)."""
    ici, moves, suite = dict(positions), {}, {}
    for nom, (origine, poussee) in memoire.items():
        origine, poussee = tuple(origine), tuple(poussee)
        if ici.get(nom) != poussee:
            continue                # l'utilisateur l'a déplacée : on oublie
        if origine not in reservees and origine not in ici.values():
            moves[nom] = ici[nom] = origine
        else:
            suite[nom] = [origine, poussee]
    for nom, cible in deplacements(ici, reservees, colonnes, lignes).items():
        origine = suite[nom][0] if nom in suite else ici[nom]
        moves[nom] = cible
        suite[nom] = [origine, cible]
    return moves, suite


def bloc_libre(c, l, nc, nl, occupees, colonnes, lignes):
    """Case la plus proche de (c, l) où un bloc nc × nl ne recouvre rien."""
    c = max(0, min(c, colonnes - nc))
    l = max(0, min(l, lignes - nl))
    choix = [(x, y) for x in range(colonnes - nc + 1)
             for y in range(lignes - nl + 1)
             if not any((x + i, y + j) in occupees
                        for i in range(nc) for j in range(nl))]
    return min(choix, key=lambda p: (p[0] - c) ** 2 + (p[1] - l) ** 2,
               default=(c, l))


def aligner(b, dernier=None, poser=True):
    """Pose les Dogrous sur la grille sans qu'ils se recouvrent.
    « dernier » (celui qu'on vient de bouger) cède la place aux autres.
    Renvoie les cases réservées."""
    cx, cy = b.pas()
    zone = w.RECT()
    GetClientRect(b.liste, ctypes.byref(zone))
    colonnes, lignes = zone.right // cx, zone.bottom // cy
    reservees = set()
    for d in sorted(dossiers, key=lambda d: d is dernier):
        hwnd = int(d.winId())
        r = w.RECT()
        GetWindowRect(hwnd, ctypes.byref(r))
        large, haut = r.right - r.left, r.bottom - r.top
        coin = w.POINT(r.left, r.top)
        MapPoints(None, b.liste, ctypes.byref(coin), 1)
        nc, nl = math.ceil(large / cx), math.ceil(haut / cy)
        c, l = bloc_libre(round(coin.x / cx), round(coin.y / cy), nc, nl,
                          reservees, colonnes, lignes)
        # centré dans les cases réservées, en largeur comme en hauteur
        p = w.POINT(c * cx + (nc * cx - large) // 2,
                    l * cy + (nl * cy - haut) // 2)
        MapPoints(b.liste, None, ctypes.byref(p), 1)
        if poser:
            SetWindowPos(hwnd, None, p.x, p.y, 0, 0, 0x0001 | 0x0004 | 0x0010)
        reservees |= {(c + i, l + j) for i in range(nc) for j in range(nl)}
    return reservees


def ranger(dernier=None):
    """Aligne les Dogrous tout de suite ; les icônes bougeront plus tard."""
    if not WINDOWS:
        return
    try:
        with Bureau() as b:
            if not all(b.pas()):
                return
            aligner(b, dernier)
        for d in dossiers:
            d.donnees.update(x=d.x(), y=d.y())
        if minuteur_icones:
            minuteur_icones.start(DELAI_ICONES)     # repart de zéro
    except Exception:
        journal()


def cases_des_icones(b):
    """(positions par icône, numéros, icônes, pas et décalage de la grille)."""
    cx, cy = b.pas()
    icones = b.icones()
    if not icones:
        return None
    ox = Counter(x % cx for _, _, x, _ in icones).most_common(1)[0][0]
    oy = Counter(y % cy for _, _, _, y in icones).most_common(1)[0][0]
    positions, numeros, vus = {}, {}, Counter()
    for i, nom, x, y in icones:
        vus[nom] += 1               # deux icônes peuvent porter le même nom
        cle = nom if vus[nom] == 1 else f"{nom}|{vus[nom]}"
        positions[cle] = (round((x - ox) / cx), round((y - oy) / cy))
        numeros[cle] = i
    return positions, numeros, icones, (cx, cy, ox, oy)


def deplacer_icones():
    """Pousse les icônes recouvertes et rend leur place aux autres."""
    if not WINDOWS:
        return
    if QApplication.mouseButtons() != Qt.NoButton:   # déplacement en cours
        minuteur_icones.start(5000)
        return
    try:
        with Bureau() as b:
            if GetStyle(b.liste, -16) & 0x0100:  # réorganisation automatique
                return
            reservees = aligner(b)
            lu = cases_des_icones(b)
            if not lu:
                return
            positions, numeros, icones, (cx, cy, ox, oy) = lu
            zone = w.RECT()
            GetClientRect(b.liste, ctypes.byref(zone))
            if not SAUVEGARDE_ICONES.exists():
                SAUVEGARDE_ICONES.write_text(json.dumps(
                    {n: [x, y] for _, n, x, y in icones}), "utf-8")
            try:
                memoire = json.loads(DEPLACEES.read_text("utf-8"))
            except (OSError, ValueError):
                memoire = {}
            moves, memoire = replacer(positions, reservees, zone.right // cx,
                                      zone.bottom // cy, memoire)
            for cle, (c, l) in moves.items():
                b.placer(numeros[cle], c * cx + ox, l * cy + oy)
            DEPLACEES.write_text(json.dumps(memoire), "utf-8")
    except Exception:
        journal()


def surveiller_bureau():
    """Une icône posée après coup sous un Dogrou sera poussée elle aussi."""
    if not WINDOWS or not minuteur_icones or minuteur_icones.isActive():
        return
    try:
        with Bureau() as b:
            if GetStyle(b.liste, -16) & 0x0100:
                return
            reservees = aligner(b, poser=False)
            lu = cases_des_icones(b)
        if lu and reservees & set(lu[0].values()):
            minuteur_icones.start(DELAI_ICONES)
    except Exception:
        journal()


def prevenir_reorganisation():
    """Sans cette explication, les Dogrous semblent recouvrir les icônes."""
    temoin = DONNEES / "reorganisation_signalee"
    if not WINDOWS or temoin.exists():
        return
    try:
        _, liste = bureau()
        if liste and GetStyle(liste, -16) & 0x0100:
            QMessageBox.information(None, "Dogrou", "Pour que les Dogrous ne "
                "recouvrent pas vos icônes : clic droit sur le bureau > "
                "Affichage > décochez « Réorganiser automatiquement les icônes ».")
            temoin.touch()
    except Exception:
        journal()


def restaurer():
    if not (WINDOWS and SAUVEGARDE_ICONES.exists()):
        return
    try:
        avant = json.loads(SAUVEGARDE_ICONES.read_text("utf-8"))
        with Bureau() as b:
            for i, nom, _, _ in b.icones():
                if nom in avant:
                    b.placer(i, *avant[nom])
        DEPLACEES.unlink(missing_ok=True)
        if minuteur_icones:
            minuteur_icones.stop()
    except Exception:
        journal()


def fiche(chemin):
    """Contenu d'un lanceur Linux (.desktop)."""
    champs, section = {}, ""
    try:
        for ligne in Path(chemin).read_text("utf-8", "replace").splitlines():
            if ligne.startswith("["):
                section = ligne.strip()
            elif section == "[Desktop Entry]" and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                champs[cle.strip()] = valeur.strip()
    except OSError:
        pass
    return champs


def nom_appli(chemin):
    if str(chemin).endswith(".desktop"):
        champs = fiche(chemin)
        nom = champs.get("Name[fr]") or champs.get("Name")
        if nom:
            return nom
    return Path(chemin).stem


def icone(chemin):
    if chemin not in _cache:
        resultat = None
        if WINDOWS:
            try:
                resultat = icone_windows(chemin)
            except Exception:
                journal()
        elif str(chemin).endswith(".desktop"):
            nom = fiche(chemin).get("Icon", "")
            trouvee = QIcon(nom) if os.path.isabs(nom) else QIcon.fromTheme(nom)
            resultat = None if trouvee.isNull() else trouvee
        _cache[chemin] = resultat or QFileIconProvider().icon(QFileInfo(chemin))
    return _cache[chemin]


def mesurer_grille():
    """Copie l'espacement et la taille des icônes du bureau."""
    if not WINDOWS:
        return
    try:
        taille = QSettings(r"HKEY_CURRENT_USER\Software\Microsoft\Windows"
                           r"\Shell\Bags\1\Desktop", QSettings.NativeFormat)
        grille["icone"] = int(taille.value("IconSize", 48))
        echelle = QApplication.primaryScreen().devicePixelRatio()
        with Bureau() as b:
            cx, cy = b.pas()
        if cx and cy:
            grille["cx"], grille["cy"] = round(cx / echelle), round(cy / echelle)
    except Exception:
        journal()


# ====================================================================
#  Thème et apparence
# ====================================================================
def theme_windows():
    """(clair ?, couleur d'accentuation)."""
    if not WINDOWS:
        sombre = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        return not sombre, QApplication.palette().highlight().color()
    perso = QSettings(r"HKEY_CURRENT_USER\Software\Microsoft\Windows"
                      r"\CurrentVersion\Themes\Personalize",
                      QSettings.NativeFormat)
    dwm = QSettings(r"HKEY_CURRENT_USER\Software\Microsoft\Windows\DWM",
                    QSettings.NativeFormat)
    clair = int(perso.value("SystemUsesLightTheme", 0)) == 1
    abgr = int(dwm.value("AccentColor", 0xFFD47800)) & 0xFFFFFFFF
    return clair, QColor(abgr & 255, (abgr >> 8) & 255, (abgr >> 16) & 255)


def style():
    """Couleurs effectives : (fond, bordure, texte, accent)."""
    clair, accent = theme_windows()
    if reglages["theme"]:
        fond = QColor("#f3f3f3" if clair else "#202020")
        bordure = QColor(accent)
    else:
        fond = QColor(reglages["couleur"])
        bordure = QColor(reglages["couleur_bordure"])
    texte = QColor("#111111" if fond.lightness() > 140 else "#ffffff")
    fond.setAlpha(round(255 * reglages["opacite"] / 100))
    return fond, bordure, texte, accent


def animer(parent, debut, fin, duree, action, courbe=QEasingCurve.OutCubic):
    if not reglages["animations"]:
        action(fin)
        return None
    a = QVariantAnimation(parent)
    a.setStartValue(float(debut))
    a.setEndValue(float(fin))
    a.setDuration(duree)
    a.setEasingCurve(courbe)
    a.valueChanged.connect(action)
    a.start(QVariantAnimation.DeleteWhenStopped)
    return a


# ====================================================================
#  Fichiers : ce qui entre dans un Dogrou quitte le bureau
# ====================================================================
def bureau_perso():
    return Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))


def bureaux():
    if not WINDOWS:
        return [bureau_perso()]
    return [bureau_perso(), Path(os.environ.get("PUBLIC", r"C:\Users\Public"))
            / "Desktop"]


def libre(dossier, nom):
    """Un chemin qui n'écrase rien."""
    cible = dossier / nom
    n = 2
    while cible.exists():
        cible = dossier / f"{Path(nom).stem} ({n}){Path(nom).suffix}"
        n += 1
    return cible


def dans(chemin, parent):
    return Path(chemin).resolve().is_relative_to(Path(parent).resolve())


def ranger_fichier(chemin, identifiant):
    """Fait entrer un fichier dans un Dogrou et renvoie son nouveau chemin."""
    source = Path(chemin)
    destination = RESERVE / identifiant
    destination.mkdir(parents=True, exist_ok=True)
    if source.parent.resolve() == destination.resolve():
        return str(source)
    sur_le_bureau = any(source.parent.resolve() == b.resolve() for b in bureaux())
    if sur_le_bureau or dans(source, RESERVE):
        cible = libre(destination, source.name)
        try:
            shutil.move(str(source), str(cible))
            return str(cible)
        except PermissionError:
            # bureau commun à tous les comptes : déplacement interdit
            if source.exists() and cible.is_file():
                cible.unlink()          # copie laissée par la tentative
            if source.is_dir():
                return str(source)
    if source.suffix.lower() in (".lnk", ".url", ".desktop"):
        cible = libre(destination, source.name)
        shutil.copy2(source, cible)
        return str(cible)
    return str(source)      # un programme ailleurs : on ne le déplace jamais


def rendre_au_bureau(chemin):
    source = Path(chemin)
    if source.exists() and dans(source, RESERVE):
        shutil.move(str(source), str(libre(bureau_perso(), source.name)))


# ====================================================================
#  Vue ouverte : sélection, déplacement, actions
# ====================================================================
class Liste(QListWidget):
    def __init__(self, vue):
        super().__init__()
        self.vue = vue
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        # « Movement.Static » interdit les dépôts sur la zone d'affichage
        self.viewport().setAcceptDrops(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setWordWrap(True)
        self.setTextElideMode(Qt.ElideRight)
        self.setGridSize(QSize(grille["cx"], grille["cy"]))
        self.setIconSize(QSize(grille["icone"], grille["icone"]))
        self.setFrameShape(QFrame.NoFrame)
        self.setFont(QFont("Segoe UI", 9))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.menu)
        self.itemActivated.connect(lambda item: self.ouvrir([item]))
        QShortcut(QKeySequence.Delete, self, self.corbeille,
                  context=Qt.WidgetShortcut)

    def chemins(self):
        return [i.data(Qt.UserRole) for i in self.selectedItems()]

    def startDrag(self, _actions):
        self.vue.occupe += 1
        glisser(self, self.vue.dossier, self.chemins())
        self.vue.occupe -= 1
        self.vue.remplir()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        """Réorganiser, ou ajouter à l'endroit visé."""
        chemins = [str(Path(u.toLocalFile())) for u in e.mimeData().urls()
                   if u.isLocalFile()]
        point = e.position().toPoint()
        e.setDropAction(Qt.CopyAction)
        e.accept()
        dossier = self.vue.dossier
        applis = dossier.donnees["applis"]
        if chemins and all(c in applis for c in chemins):
            if not self.vue.cherche.text():     # pas pendant une recherche
                dossier.deplacer(chemins, self.place(point))
        else:
            cible = self.itemAt(point)
            dossier.ajouter(chemins, cible.data(Qt.UserRole) if cible else None)
        self.vue.remplir()

    def place(self, point):
        """Rang de la case visée dans la grille."""
        pas = self.gridSize()
        colonnes = max(1, self.viewport().width() // pas.width())
        colonne = max(0, min(colonnes - 1, point.x() // pas.width()))
        ligne = (point.y() + self.verticalScrollBar().value()) // pas.height()
        return max(0, min(self.count() - 1, ligne * colonnes + colonne))

    def ouvrir(self, items):
        for item in items:
            lancer(item.data(Qt.UserRole))
        self.vue.close()

    def menu(self, point):
        item = self.itemAt(point)
        if item and not item.isSelected():
            self.clearSelection()
            item.setSelected(True)
        if not item:
            self.vue.menu_vide(self.mapToGlobal(point))
            return
        self.vue.occupe += 1
        menu_applis(self.vue.dossier, self.chemins(), self.mapToGlobal(point))
        self.vue.occupe -= 1
        self.vue.remplir()

    def corbeille(self):
        self.vue.occupe += 1
        supprimer_applis(self.vue.dossier, self.chemins())
        self.vue.occupe -= 1
        self.vue.remplir()


def simplifier(texte):
    """Sans majuscules ni accents, pour la recherche."""
    return "".join(c for c in unicodedata.normalize("NFD", texte.casefold())
                   if not unicodedata.combining(c))


def glisser(source, dossier, chemins):
    """Fait glisser des applications vers le bureau ou un autre Dogrou."""
    if not chemins:
        return
    drag = QDrag(source)
    donnees = QMimeData()
    donnees.setUrls([QUrl.fromLocalFile(c) for c in chemins])
    drag.setMimeData(donnees)
    drag.setPixmap(icone(chemins[0]).pixmap(grille["icone"], grille["icone"]))
    # les fichiers rangés chez nous sont déplacés, les autres seulement liés
    a_nous = all(dans(c, RESERVE) for c in chemins)
    if a_nous:          # « copie » est permise pour le rangement interne
        drag.exec(Qt.MoveAction | Qt.CopyAction, Qt.MoveAction)
    else:
        drag.exec(Qt.CopyAction)
    dossier.nettoyer()
    QTimer.singleShot(1500, dossier.nettoyer)
    QTimer.singleShot(1800, ranger)


def menu_applis(dossier, chemins, position):
    menu = QMenu()
    menu.addAction("Ouvrir", lambda: [lancer(c) for c in chemins])
    if len(chemins) == 1:
        menu.addAction("Ouvrir l'emplacement du fichier", lambda: lancer(
            str(Path(QFileInfo(chemins[0]).symLinkTarget() or chemins[0]).parent)))
        if dans(chemins[0], RESERVE):
            menu.addAction("Renommer…", lambda: dossier.renommer_appli(chemins[0]))
    menu.addSeparator()
    autres = [d for d in dossiers if d is not dossier]
    if autres:
        sous = menu.addMenu("Déplacer vers")
        for d in autres:
            sous.addAction(d.donnees["nom"], lambda d=d: dossier.transferer(chemins, d))
    menu.addAction("Remettre sur le bureau", lambda: dossier.sortir(chemins))
    menu.addAction("Mettre à la corbeille", lambda: supprimer_applis(dossier, chemins))
    menu.exec(position)


def supprimer_applis(dossier, chemins):
    if not chemins or QMessageBox.question(
            None, "Dogrou", f"Mettre {len(chemins)} élément(s) à la corbeille ?"
    ) != QMessageBox.Yes:
        return
    for chemin in chemins:
        if dans(chemin, RESERVE):
            QFile.moveToTrash(chemin)
        dossier.donnees["applis"].remove(chemin)
    dossier.changer()


class Vue(QWidget):
    """Le Dogrou ouvert, sur la même grille que le bureau."""

    def __init__(self, dossier):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.dossier = dossier
        self.occupe = 0             # menu ou glisser en cours : ne pas fermer
        boite = QVBoxLayout(self)
        boite.setContentsMargins(12, 10, 12, 12)
        self.titre = QLabel()
        self.titre.setAlignment(Qt.AlignCenter)
        self.liste = Liste(self)
        self.cherche = QLineEdit()
        self.cherche.setPlaceholderText("Rechercher…")
        self.cherche.setClearButtonEnabled(True)
        self.cherche.textChanged.connect(self.filtrer)
        self.cherche.returnPressed.connect(self.lancer_premier)
        boite.addWidget(self.titre)
        boite.addWidget(self.cherche)
        self.cherche.setVisible(reglages["recherche"])
        boite.addWidget(self.liste)
        fond, _, texte, accent = style()
        self.setStyleSheet(
            f"QLabel{{color:{texte.name()};font:bold 11pt 'Segoe UI'}}"
            f"QLineEdit{{background:rgba(128,128,128,45);color:{texte.name()};"
            "border:1px solid rgba(128,128,128,90);border-radius:8px;"
            "padding:4px 8px}"
            f"QListWidget{{background:transparent;color:{texte.name()};outline:0}}"
            "QListWidget::item{border-radius:6px}"
            "QListWidget::item:hover{background:rgba(128,128,128,60)}"
            f"QListWidget::item:selected{{background:rgba({accent.red()},"
            f"{accent.green()},{accent.blue()},110);color:{texte.name()}}}")
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.echap)
        self.remplir()

    def contextMenuEvent(self, e):
        self.menu_vide(e.globalPos())

    def menu_vide(self, position):
        self.occupe += 1
        self.dossier.menu_fond(position, self)

    def remplir(self):
        applis = self.dossier.donnees["applis"]
        self.titre.setText(self.dossier.donnees["nom"])
        self.liste.clear()
        for chemin in applis:
            item = QListWidgetItem(icone(chemin), nom_appli(chemin))
            item.setData(Qt.UserRole, chemin)
            item.setToolTip(nom_appli(chemin))
            item.setTextAlignment(Qt.AlignHCenter)
            self.liste.addItem(item)
        colonnes = max(3, min(6, math.ceil(math.sqrt(len(applis) or 1))))
        lignes = max(1, min(5, math.ceil(len(applis) / colonnes)))
        self.resize(colonnes * grille["cx"] + 44, lignes * grille["cy"]
                    + (92 if reglages["recherche"] else 56))
        self.filtrer()

    def filtrer(self, _=None):
        cherche = simplifier(self.cherche.text())
        for i in range(self.liste.count()):
            item = self.liste.item(i)
            cache = cherche not in simplifier(item.text())
            item.setHidden(cache)
            if cache:
                item.setSelected(False)

    def lancer_premier(self):
        for i in range(self.liste.count()):
            if not self.liste.item(i).isHidden():
                self.liste.ouvrir([self.liste.item(i)])
                return

    def echap(self):
        if self.cherche.text():
            self.cherche.clear()
        else:
            self.close()

    def paintEvent(self, _):
        fond, bordure, _t, _a = style()
        fond.setAlpha(max(fond.alpha(), 225))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(fond)
        p.setPen(QPen(bordure, reglages["bordure"]) if reglages["bordure"]
                 else Qt.NoPen)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        p.drawRoundedRect(r, reglages["arrondi"], reglages["arrondi"])

    def montrer(self):
        """Apparition : la fenêtre grandit depuis le Dogrou."""
        ecran = self.dossier.screen().availableGeometry()
        centre = self.dossier.geometry().center()
        x = max(ecran.left(), min(centre.x() - self.width() // 2,
                                  ecran.right() - self.width()))
        y = max(ecran.top(), min(centre.y() - self.height() // 2,
                                 ecran.bottom() - self.height()))
        fin = QRect(x, y, self.width(), self.height())
        if reglages["animations"]:
            groupe = QParallelAnimationGroup(self)
            forme = QPropertyAnimation(self, b"geometry")
            forme.setStartValue(QRect(centre - QPoint(fin.width() // 4,
                                                      fin.height() // 4),
                                      fin.size() / 2))
            forme.setEndValue(fin)
            forme.setEasingCurve(QEasingCurve.OutBack)
            fondu = QPropertyAnimation(self, b"windowOpacity")
            fondu.setStartValue(0.0)
            fondu.setEndValue(1.0)
            for a in (forme, fondu):
                a.setDuration(220)
                groupe.addAnimation(a)
            groupe.start()
        else:
            self.setGeometry(fin)
        self.show()
        self.activateWindow()
        (self.cherche if reglages["recherche"] else self.liste).setFocus()

    def changeEvent(self, e):
        if e.type() == QEvent.ActivationChange and not self.isActiveWindow():
            QTimer.singleShot(150, self.fermer_si_inactive)
        super().changeEvent(e)

    def fermer_si_inactive(self):
        try:
            if not self.occupe and not self.isActiveWindow():
                self.close()
        except RuntimeError:        # déjà fermée
            pass


def accrocher_au_bureau(self):
    """Rattache le dossier au bureau : Windows + D ne le cache plus."""
    if WINDOWS:
        try:
            hote, _ = bureau()
            if hote:
                SetOwner(int(self.winId()), -8, hote)
        except Exception:
            journal()

# ====================================================================
#  Le Dogrou sur le bureau
# ====================================================================
class Dossier(QWidget):
    def __init__(self, donnees):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool
                         | Qt.WindowStaysOnBottomHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        if MAC:                 # sinon la fenêtre disparaît quand on change d'appli
            self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        donnees.pop("taille", None)
        donnees.pop("case", None)
        donnees.setdefault("id", uuid.uuid4().hex[:8])
        donnees.setdefault("colonnes", 2)
        donnees.setdefault("lignes", 2)
        self.donnees = donnees
        self.champ = None
        self.appui = self.origine = self.taille_depart = None
        self.saisie = None          # application sous le doigt
        self.glisse = False
        self.survol = None
        self.zoom = self.impulsion = 0.0
        self.avant, self.t = {}, 1.0      # animation de redimensionnement
        self.depart = self.taille = QSize()
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(260)
        self.anim.setEasingCurve(QEasingCurve.OutBack)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self.etape)
        self.anim.finished.connect(lambda: self.avant.clear())
        self.redimensionner()
        self.move(donnees["x"], donnees["y"])

    accrocher = accrocher_au_bureau

    # ---------- géométrie : compacte, comme sur Android ----------
    def case(self):
        return grille["icone"] + reglages["ecart"]

    def reduit(self):
        return self.donnees["colonnes"] == 1 and self.donnees["lignes"] == 1

    def voulu(self):
        """Taille finale du cadre arrondi."""
        if self.reduit():           # comme une icône : carré, nom dessous
            c = grille["icone"] + 8
            return QSize(c, c)
        return QSize(self.donnees["colonnes"] * self.case() + 2 * MARGE,
                     self.donnees["lignes"] * self.case() + 2 * MARGE)

    def redimensionner(self, anime=False):
        self.anim.stop()
        self.depart = self.taille
        if anime and reglages["animations"]:
            self.t = 0.0
            self.anim.start()
        else:
            self.etape(1.0)

    def etape(self, t):
        fin = self.voulu()
        if t >= 1.0 and self.anim.state() != QVariantAnimation.Running:
            self.avant = {}
        self.t = t
        d = self.depart if self.depart.isValid() else fin
        self.taille = QSize(round(d.width() + (fin.width() - d.width()) * t),
                            round(d.height() + (fin.height() - d.height()) * t))
        self.setFixedSize(max(self.taille.width(), 76),
                          self.taille.height() + 20)
        self.placer_champ()
        self.update()

    def cadre(self):
        return QRect((self.width() - self.taille.width()) // 2, 0,
                     self.taille.width(), self.taille.height())

    def disposition(self):
        """(grandes, miniatures) : listes de (rectangle, application)."""
        d, s, cote = self.donnees, grille["icone"], self.case()
        applis = d["applis"]
        fin = self.voulu()
        gauche = (self.width() - fin.width()) // 2

        def miniatures(carre, liste, n):
            c = carre.width() / n
            return [(QRect(int(carre.x() + (j % n) * c),
                           int(carre.y() + (j // n) * c),
                           int(c), int(c)).adjusted(1, 1, -1, -1), a)
                    for j, a in enumerate(liste[:n * n])]

        if self.reduit():
            carre = QRect(gauche, 0, fin.width(), fin.height()).adjusted(4, 4, -4, -4)
            return [], miniatures(carre, applis, 2 if len(applis) <= 4 else 3)
        e = (cote - s) // 2
        cases = [QRect(gauche + MARGE + c * cote + e, MARGE + l * cote + e, s, s)
                 for l in range(d["lignes"]) for c in range(d["colonnes"])]
        if len(applis) <= len(cases):
            return list(zip(cases, applis)), []
        grandes = list(zip(cases[:-1], applis))
        return grandes, miniatures(cases[-1], applis[len(grandes):], 2)

    def entre(self, r, chemin):
        """Position pendant l'animation : (rectangle, opacité)."""
        a = self.avant.get(chemin)
        if self.t >= 1 or not self.avant:
            return r, 1.0
        if a is None:
            return r, max(0.0, min(1.0, self.t))

        def m(x, y):
            return round(x + (y - x) * self.t)

        return QRect(m(a.x(), r.x()), m(a.y(), r.y()),
                     m(a.width(), r.width()), m(a.height(), r.height())), 1.0

    def paintEvent(self, _):
        fond, bordure, texte, _a = style()
        cadre = self.cadre()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setBrush(fond)
        p.setPen(QPen(bordure, reglages["bordure"]) if reglages["bordure"]
                 else Qt.NoPen)
        g = self.impulsion * 3      # petit rebond quand on dépose
        p.drawRoundedRect(QRectF(cadre).adjusted(1 - g, 1, -1 + g, -1),
                          reglages["arrondi"], reglages["arrondi"])
        p.setFont(QFont("Segoe UI", 9))
        grandes, minis = self.disposition()
        p.save()
        p.setClipRect(cadre)
        for r, chemin in grandes + minis:
            r, opacite = self.entre(r, chemin)
            z = int(self.zoom * 4) if chemin == self.survol else 0
            p.setOpacity(opacite)
            p.drawPixmap(r.adjusted(-z, -z, z, z), icone(chemin).pixmap(256, 256))
        p.restore()
        if not self.reduit():       # repère de redimensionnement
            p.setPen(QColor(128, 128, 128, 160))
            for e in (5, 9):
                p.drawLine(cadre.right() - 4 - e, cadre.bottom() - 4,
                           cadre.right() - 4, cadre.bottom() - 4 - e)
        zone = QRect(0, cadre.bottom() + 2, self.width(), 18)
        nom = p.fontMetrics().elidedText(self.donnees["nom"], Qt.ElideRight,
                                         self.width())
        p.setPen(QColor("black"))
        p.drawText(zone.translated(1, 1), Qt.AlignCenter, nom)
        p.setPen(QColor("white"))
        p.drawText(zone, Qt.AlignCenter, nom)

    def fixer(self, attribut, valeur):
        setattr(self, attribut, valeur)
        self.update()

    # ---------- souris ----------
    def sous(self, point):
        return next((a for r, a in self.disposition()[0] if r.contains(point)), None)

    def sur_le_coin(self, point):
        if self.reduit():
            c = self.cadre()
            return QRect(c.right() - 12, c.bottom() - 12, 13, 13).contains(point)
        c = self.cadre()
        return QRect(c.right() - COIN, c.bottom() - COIN,
                     COIN + 1, COIN + 1).contains(point)

    def mousePressEvent(self, e):
        self.finir_nom()
        if e.button() != Qt.LeftButton:
            return
        point = e.position().toPoint()
        self.appui = e.globalPosition().toPoint()
        self.origine = self.pos()
        self.glisse = False
        self.saisie = self.sous(point)
        self.taille_depart = self.cadre().size() if self.sur_le_coin(point) else None

    def mouseMoveEvent(self, e):
        point = e.position().toPoint()
        if self.appui is None:
            self.setCursor(Qt.SizeFDiagCursor if self.sur_le_coin(point)
                           else Qt.ArrowCursor)
            vise = self.sous(point)
            if vise != self.survol:
                self.survol = vise
                animer(self, 0, 1, 130, lambda v: self.fixer("zoom", v))
                self.setToolTip(nom_appli(vise) if vise else "")
            return
        ecart = e.globalPosition().toPoint() - self.appui
        if self.taille_depart is not None:
            def nombre(pixels):
                return max(1, min(MAXI, round((pixels - 2 * MARGE) / self.case())))
            d = self.donnees
            voulu = (nombre(self.taille_depart.width() + ecart.x()),
                     nombre(self.taille_depart.height() + ecart.y()))
            if voulu != (d["colonnes"], d["lignes"]):
                grandes, minis = self.disposition()
                avant = {a: self.entre(r, a)[0] for r, a in grandes + minis}
                d["colonnes"], d["lignes"] = voulu
                self.avant = avant
                self.redimensionner(anime=True)
        elif self.glisse or ecart.manhattanLength() > 8:
            if self.saisie and not self.glisse:
                # on tire une application hors du Dogrou
                chemin, self.appui = self.saisie, None
                glisser(self, self, [chemin])
                return
            self.glisse = True
            self.move(self.origine + ecart)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.appui is None:
            return
        self.appui = None
        if self.taille_depart is not None or self.glisse:
            self.valider()
        elif self.saisie:
            lancer(self.saisie)
            animer(self, 1, 0, 250, lambda v: self.fixer("impulsion", v))
        else:
            self.ouvrir()

    def leaveEvent(self, _):
        self.survol = None
        self.update()

    def ouvrir(self):
        self.vue = Vue(self)
        self.vue.montrer()

    # ---------- contenu ----------
    def changer(self):
        sauver()
        self.update()

    def ajouter(self, chemins, avant=None):
        applis = self.donnees["applis"]
        # sous Windows, un glisser-déposer donne des « / » au lieu de « \\ »
        for chemin in (str(Path(c)) for c in chemins):
            if not Path(chemin).exists() or chemin == avant:
                continue
            origine = next((d for d in dossiers if chemin in d.donnees["applis"]), None)
            try:
                nouveau = ranger_fichier(chemin, self.donnees["id"])
            except OSError as erreur:
                journal()
                QMessageBox.warning(None, "Dogrou", f"{chemin}\n{erreur}")
                continue
            if origine:
                origine.donnees["applis"].remove(chemin)
                origine.update()
            if nouveau in applis:
                applis.remove(nouveau)
            position = applis.index(avant) if avant in applis else len(applis)
            applis.insert(position, nouveau)
        self.changer()
        animer(self, 1, 0, 300, lambda v: self.fixer("impulsion", v),
               QEasingCurve.OutBounce)

    def nettoyer(self):
        """Oublie les fichiers qui sont partis."""
        self.donnees["applis"] = [c for c in self.donnees["applis"]
                                  if Path(c).exists()]
        self.changer()

    def transferer(self, chemins, cible):
        cible.ajouter(chemins)

    def sortir(self, chemins):
        for chemin in chemins:
            try:
                rendre_au_bureau(chemin)
            except OSError:
                journal()
                continue
            self.donnees["applis"].remove(chemin)
        self.changer()
        QTimer.singleShot(800, ranger)

    def renommer_appli(self, chemin):
        ancien = Path(chemin)
        nom, ok = QInputDialog.getText(None, "Renommer", "Nouveau nom",
                                       QLineEdit.Normal, ancien.stem)
        nom = "".join(c for c in nom if c not in '\\/:*?"<>|').strip()
        if ok and nom and nom != ancien.stem:
            nouveau = libre(ancien.parent, nom + ancien.suffix)
            ancien.rename(nouveau)
            applis = self.donnees["applis"]
            applis[applis.index(chemin)] = str(nouveau)
            self.changer()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        # "copie" : c'est nous qui déplaçons, pas l'Explorateur
        e.setDropAction(Qt.CopyAction)
        e.accept()
        if e.source() is self:
            return
        self.ajouter([u.toLocalFile() for u in e.mimeData().urls()
                      if u.isLocalFile()])

    def valider(self):
        self.donnees.update(x=self.x(), y=self.y())

        def finir():
            ranger(self)
            sauver()

        # on attend la fin de l'animation pour mesurer le Dogrou
        if self.anim.state() == QVariantAnimation.Running:
            QTimer.singleShot(320, finir)
        else:
            finir()

    # ---------- menu clic droit ----------
    def contextMenuEvent(self, e):
        vise = self.sous(e.pos())
        if vise:
            menu_applis(self, [vise], e.globalPos())
            return
        self.menu_fond(e.globalPos())

    def menu_fond(self, position, vue=None):
        """Le même menu, que le Dogrou soit ouvert ou fermé."""
        menu = QMenu()
        actions = {}

        def ajouter(texte, action, ferme=True):
            actions[menu.addAction(texte)] = (action, ferme)

        if vue:
            ajouter("Tout sélectionner", vue.liste.selectAll, False)
        else:
            ajouter("Ouvrir", self.ouvrir)
        ajouter("Ajouter des applications…", self.parcourir, False)
        ajouter("Trier par nom", self.trier, False)
        menu.addSeparator()
        ajouter("Nouveau Dogrou", nouveau_dogrou)
        ajouter("Renommer le Dogrou", self.nommer)
        ajouter("Personnaliser…", personnaliser)
        if WINDOWS:
            ajouter("Remettre les icônes du bureau comme au début", restaurer, False)
        menu.addSeparator()
        ajouter("Supprimer ce Dogrou", self.supprimer)
        ajouter("Désinstaller Dogrou…", desinstaller)
        ajouter(f"Chercher une mise à jour (version {VERSION})",
                lambda: QDesktopServices.openUrl(QUrl(PAGE_MAJ)))
        ajouter("Quitter Dogrou", QApplication.quit)
        action, ferme = actions.get(menu.exec(position), (None, False))
        if vue and ferme:
            vue.close()
            vue = None
        if action:
            action()
        if vue:
            vue.remplir()
            vue.occupe -= 1

    def deplacer(self, chemins, rang):
        """Met les applications choisies à la case « rang »."""
        applis = self.donnees["applis"]
        reste = [c for c in applis if c not in chemins]
        rang = max(0, min(rang, len(reste)))
        reste[rang:rang] = [c for c in applis if c in chemins]
        self.donnees["applis"] = reste
        self.changer()

    def trier(self):
        self.donnees["applis"].sort(key=lambda c: simplifier(nom_appli(c)))
        self.changer()

    def nommer(self):
        """Saisie du nom à la place de l'étiquette : elle suit le Dogrou."""
        if self.champ:
            return
        champ = QLineEdit(self.donnees["nom"], self)
        champ.setAlignment(Qt.AlignCenter)
        champ.setMaxLength(40)
        champ.setFont(QFont("Segoe UI", 9))
        champ.setStyleSheet("QLineEdit{background:white;color:black;"
                            "border:1px solid #0078d4;padding:0}")
        self.champ = champ
        self.placer_champ()
        # Entrée ou clic ailleurs (un ancien champ ne doit pas fermer le nouveau)
        champ.editingFinished.connect(
            lambda: self.champ is champ and self.finir_nom())
        QShortcut(QKeySequence(Qt.Key_Escape), champ, lambda: self.finir_nom(False),
                  context=Qt.WidgetShortcut)
        champ.show()
        self.activateWindow()
        if WINDOWS:
            ctypes.windll.user32.SetForegroundWindow(int(self.winId()))
        champ.setFocus()
        champ.selectAll()

    def placer_champ(self):
        if self.champ:
            self.champ.setGeometry(0, self.cadre().height(), self.width(), 20)

    def finir_nom(self, garder=True):
        champ, self.champ = self.champ, None
        if not champ:
            return
        nom = champ.text().strip()
        champ.hide()
        champ.deleteLater()
        if garder and nom:
            self.donnees["nom"] = nom
            self.changer()
        self.update()

    def changeEvent(self, e):
        if (e.type() == QEvent.ActivationChange and self.champ
                and not self.isActiveWindow()):
            # on vérifie après coup : l'activation peut être en cours
            QTimer.singleShot(200, self.finir_si_inactif)
        super().changeEvent(e)

    def finir_si_inactif(self):
        if not self.isActiveWindow():
            self.finir_nom()

    def parcourir(self):
        if WINDOWS:
            depart = os.path.join(os.environ.get("PROGRAMDATA", ""),
                                  r"Microsoft\Windows\Start Menu\Programs")
            filtre = "Applications (*.lnk *.exe *.url);;Tous les fichiers (*)"
        elif MAC:
            depart, filtre = "/Applications", ""
        else:
            depart = "/usr/share/applications"
            filtre = "Applications (*.desktop *.AppImage);;Tous les fichiers (*)"
        chemins, _ = QFileDialog.getOpenFileNames(
            None, "Choisir des applications", depart, filtre)
        if chemins:
            self.ajouter(chemins)

    def supprimer(self, demander=True):
        if demander and QMessageBox.question(
                None, "Dogrou", f"Supprimer « {self.donnees['nom']} » ?\n"
                "Son contenu revient sur le bureau.") != QMessageBox.Yes:
            return
        self.sortir(list(self.donnees["applis"]))
        if self.donnees["applis"]:
            return                  # un fichier n'a pas pu sortir
        dossiers.remove(self)
        sauver()
        self.close()
        QTimer.singleShot(900, ranger)      # les voisines reprennent leur place


def personnaliser():
    avant = dict(reglages)
    boite = QDialog()
    boite.setWindowTitle("Personnaliser les Dogrous")
    forme = QFormLayout(boite)

    def appliquer():
        for d in dossiers:
            d.redimensionner()

    def fixer(cle, valeur):
        reglages[cle] = valeur
        appliquer()

    theme = QCheckBox("Suivre le thème de Windows")
    theme.setChecked(reglages["theme"])
    theme.toggled.connect(lambda v: fixer("theme", v))
    forme.addRow(theme)
    for cle, texte in (("couleur", "Couleur du fond"),
                       ("couleur_bordure", "Couleur de la bordure")):
        bouton = QPushButton("Choisir…")

        def choisir(_=False, cle=cle):
            c = QColorDialog.getColor(QColor(reglages[cle]), boite)
            if c.isValid():
                theme.setChecked(False)
                fixer(cle, c.name())

        bouton.clicked.connect(choisir)
        forme.addRow(texte, bouton)
    for cle, texte, mini, maxi in (("opacite", "Opacité (%)", 10, 100),
                                   ("bordure", "Épaisseur de la bordure", 0, 6),
                                   ("arrondi", "Coins arrondis", 0, 40),
                                   ("ecart", "Espace entre les icônes", 2, 24)):
        curseur = QSlider(Qt.Horizontal)
        curseur.setRange(mini, maxi)
        curseur.setValue(reglages[cle])
        curseur.valueChanged.connect(lambda v, cle=cle: fixer(cle, v))
        forme.addRow(texte, curseur)
    animations = QCheckBox("Animations")
    animations.setChecked(reglages["animations"])
    animations.toggled.connect(lambda v: fixer("animations", v))
    forme.addRow(animations)
    recherche = QCheckBox("Barre de recherche dans le Dogrou ouvert")
    recherche.setChecked(reglages["recherche"])
    recherche.toggled.connect(lambda v: fixer("recherche", v))
    forme.addRow(recherche)
    boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    boutons.accepted.connect(boite.accept)
    boutons.rejected.connect(boite.reject)
    forme.addRow(boutons)
    if boite.exec():
        APPARENCE.write_text(json.dumps(reglages), "utf-8")
        ranger()
    else:
        reglages.update(avant)
        appliquer()


# ====================================================================
#  Intégration à Windows et démarrage
# ====================================================================
CLE_MENU = r"Software\Classes\DesktopBackground\Shell\Dogrou"
CLE_EXT = r"Software\Classes\.dogrou"
CLE_TYPE = r"Software\Classes\Dogrou.Groupe"
CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def commande():
    """Comment relancer Dogrou (exécutable ou script)."""
    if getattr(sys, "frozen", False):
        return [os.environ.get("APPIMAGE", sys.executable)]
    python = Path(sys.executable)
    if WINDOWS:
        python = python.with_name("pythonw.exe")
    return [str(python), str(Path(__file__).resolve())]


def fichier_demarrage():
    if MAC:
        return Path.home() / "Library/LaunchAgents/tg.dogrou.plist"
    return Path.home() / ".config/autostart/dogrou.desktop"


def integrer():
    """Menu « Nouveau Dogrou » du bureau et démarrage automatique."""
    lancement = commande()
    if not WINDOWS:
        fichier = fichier_demarrage()
        fichier.parent.mkdir(parents=True, exist_ok=True)
        if MAC:
            fichier.write_bytes(plistlib.dumps({
                "Label": "tg.dogrou", "RunAtLoad": True,
                "ProgramArguments": lancement + ["--demarrage"]}))
        else:
            ligne = " ".join(f'"{x}"' for x in lancement)
            fichier.write_text("[Desktop Entry]\nType=Application\nName=Dogrou\n"
                               f"Exec={ligne} --demarrage\n", "utf-8")
        return
    import winreg
    ligne = " ".join(f'"{x}"' for x in lancement)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_MENU) as cle:
        winreg.SetValueEx(cle, "MUIVerb", 0, winreg.REG_SZ, "Nouveau Dogrou")
        winreg.SetValueEx(cle, "Icon", 0, winreg.REG_SZ, "shell32.dll,3")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_MENU + r"\command") as cle:
        winreg.SetValueEx(cle, "", 0, winreg.REG_SZ, ligne + " --nouveau")
    # entrée « Dogrou » dans le sous-menu « Nouveau »
    for chemin, nom, valeur in (
            (CLE_EXT, "", "Dogrou.Groupe"),
            (CLE_EXT + r"\ShellNew", "Command", ligne + ' --nouveau "%1"'),
            (CLE_TYPE, "", "Dogrou"),
            (CLE_TYPE + r"\DefaultIcon", "", "shell32.dll,3")):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, chemin) as cle:
            winreg.SetValueEx(cle, nom, 0, winreg.REG_SZ, valeur)
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as cle:
        winreg.SetValueEx(cle, "Dogrou", 0, winreg.REG_SZ,
                          ligne + " --demarrage")
        try:
            winreg.DeleteValue(cle, "DossiersBureau")   # ancienne version
        except FileNotFoundError:
            pass


def desintegrer():
    if not WINDOWS:
        fichier_demarrage().unlink(missing_ok=True)
        return
    import winreg
    for chemin in (CLE_MENU + r"\command", CLE_MENU, CLE_EXT + r"\ShellNew",
                   CLE_EXT, CLE_TYPE + r"\DefaultIcon", CLE_TYPE):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, chemin)
        except FileNotFoundError:
            pass
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as cle:
        try:
            winreg.DeleteValue(cle, "Dogrou")
        except FileNotFoundError:
            pass


def desinstaller():
    if QMessageBox.question(
            None, "Dogrou", "Tout remettre sur le bureau, retirer Dogrou du menu "
            "et du démarrage, puis quitter ?") != QMessageBox.Yes:
        return
    for d in list(dossiers):
        d.supprimer(demander=False)
    if not dossiers:
        desintegrer()
        QApplication.quit()


def sauver():
    DONNEES.mkdir(parents=True, exist_ok=True)
    temporaire = CONFIG.with_suffix(".tmp")
    temporaire.write_text(json.dumps([d.donnees for d in dossiers],
                                     ensure_ascii=False, indent=2), "utf-8")
    temporaire.replace(CONFIG)


def lancer(chemin):
    try:
        if WINDOWS:
            os.startfile(chemin)
            return
        env = dict(os.environ)          # sans les bibliothèques de l'exécutable
        env.pop("QT_QPA_PLATFORM", None)
        ancien = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if getattr(sys, "frozen", False):
            env.pop("LD_LIBRARY_PATH", None)
            if ancien:
                env["LD_LIBRARY_PATH"] = ancien
        if MAC:
            args = ["open", chemin]
        elif chemin.endswith(".desktop"):
            if shutil.which("gio"):
                args = ["gio", "launch", chemin]
            else:
                args = [a for a in shlex.split(fiche(chemin).get("Exec", ""))
                        if not a.startswith("%")]
        elif os.path.isfile(chemin) and os.access(chemin, os.X_OK):
            args = [chemin]
        else:
            args = ["xdg-open", chemin]
        subprocess.Popen(args, env=env, start_new_session=True)
    except (OSError, ValueError, IndexError) as erreur:
        QMessageBox.warning(None, "Lancement impossible", f"{chemin}\n{erreur}")


def creer_dossier(donnees=None):
    if donnees is None:
        p = QCursor.pos()
        donnees = {"nom": "Dogrou", "x": p.x(), "y": p.y(), "applis": []}
    d = Dossier(donnees)
    dossiers.append(d)
    d.setWindowOpacity(0)
    d.show()
    d.accrocher()
    animer(d, 0, 1, 300, d.setWindowOpacity)
    return d


def nouveau_dogrou():
    """Crée un Dogrou et propose aussitôt de le nommer."""
    noms = {d.donnees["nom"] for d in dossiers}
    nom, n = "Dogrou", 2
    while nom in noms:
        nom, n = f"Dogrou ({n})", n + 1
    p = QCursor.pos()
    d = creer_dossier({"nom": nom, "x": p.x(), "y": p.y(), "applis": []})
    d.valider()
    QTimer.singleShot(350, d.nommer)    # après son alignement sur la grille
    return d


def montrer_dogrous():
    """Réponse à un double-clic : il doit toujours se voir quelque chose."""
    if not dossiers:
        nouveau_dogrou()
        return
    ecrans = [e.availableGeometry() for e in QApplication.screens()]
    for i, d in enumerate(dossiers):
        if not any(e.contains(d.geometry().center()) for e in ecrans):
            d.move(ecrans[0].center() + QPoint(i * 30, i * 30))   # hors écran
            d.valider()
        d.show()
        d.setWindowOpacity(1)
        d.raise_()
        animer(d, 1, 0, 700, lambda v, d=d: d.fixer("impulsion", v),
               QEasingCurve.OutBounce)


def etat():
    """Trace ce qui est affiché, pour comprendre un problème."""
    lignes = [f"script : {Path(__file__).resolve()}", f"Dogrous : {len(dossiers)}"]
    for d in dossiers:
        g = d.geometry()
        lignes.append(f"  {d.donnees['nom']} : x={g.x()} y={g.y()} "
                      f"{g.width()}x{g.height()} visible={d.isVisible()}")
    lignes += [f"écran : {e.geometry()}" for e in QApplication.screens()]
    (DONNEES / "etat.log").write_text("\n".join(lignes), "utf-8")


def migrer(donnees):
    """Ancienne version : retire du bureau les doublons déjà rangés."""
    identifiant = donnees.setdefault("id", uuid.uuid4().hex[:8])
    applis = []
    for chemin in donnees["applis"]:
        if dans(chemin, DONNEES):
            nom = Path(chemin).name
            double = next((b / nom for b in bureaux() if (b / nom).exists()), None)
            try:
                chemin = ranger_fichier(double, identifiant) if double else chemin
                if dans(chemin, DONNEES):
                    cible = libre(RESERVE / identifiant, nom)
                    cible.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(chemin, cible)
                    chemin = str(cible)
            except OSError:
                journal()
        applis.append(chemin)
    donnees["applis"] = applis


def charger():
    if APPARENCE.exists():
        reglages.update(json.loads(APPARENCE.read_text("utf-8")))
    if not CONFIG.exists():
        return False
    for donnees in json.loads(CONFIG.read_text("utf-8")):
        migrer(donnees)
        creer_dossier(donnees)
    return True


def numero(version):
    try:
        return tuple(int(x) for x in version.split("."))
    except ValueError:
        return ()


def main():
    if LINUX and os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")     # pour placer les fenêtres
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    nouveau = "--nouveau" in sys.argv
    DONNEES.mkdir(parents=True, exist_ok=True)
    verrou = QLockFile(str(DONNEES / "verrou"))
    verrou.setStaleLockTime(0)
    if not verrou.tryLock(200):     # Dogrou tourne déjà : on lui parle
        prise = QLocalSocket()
        prise.connectToServer(SERVEUR)
        if prise.waitForConnected(1500):
            if WINDOWS:                 # l'autre pourra prendre le clavier
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            prise.write(b"nouveau" if nouveau else f"maj:{VERSION}".encode())
            prise.waitForBytesWritten(1000)
            if nouveau:
                return
            prise.waitForReadyRead(2000)
            reponse = bytes(prise.readAll())
            if reponse == b"non":           # même version : rien à remplacer
                return
            if reponse != b"ok" or not verrou.tryLock(8000):
                QMessageBox.information(None, "Dogrou", "Une ancienne version "
                    "tourne encore : clic droit sur un Dogrou > Quitter Dogrou, "
                    "puis relancez celle-ci.")
                return
        else:
            QMessageBox.information(None, "Dogrou", "Dogrou tourne déjà mais ne "
                                    "répond pas : fermez-le puis relancez.")
            return
    QLocalServer.removeServer(SERVEUR)
    serveur = QLocalServer()

    def recevoir():
        prise = serveur.nextPendingConnection()
        prise.waitForReadyRead(500)
        message = bytes(prise.readAll()).decode(errors="replace")
        if message == "nouveau":
            nouveau_dogrou()
        elif message.startswith("maj:") and numero(message[4:]) > numero(VERSION):
            sauver()                # une version plus récente prend le relais
            prise.write(b"ok")
            prise.waitForBytesWritten(1000)
            serveur.close()
            app.quit()
        else:
            prise.write(b"non")
            prise.waitForBytesWritten(1000)
            montrer_dogrous()

    serveur.newConnection.connect(recevoir)
    serveur.listen(SERVEUR)
    mesurer_grille()
    global minuteur_icones
    minuteur_icones = QTimer()
    minuteur_icones.setSingleShot(True)
    minuteur_icones.timeout.connect(deplacer_icones)
    try:
        integrer()
        charger()
    except Exception:
        journal()
        QMessageBox.critical(None, "Dogrou", f"Erreur au démarrage, voir {DONNEES}")
        return
    if nouveau:
        nouveau_dogrou()
    elif "--demarrage" not in sys.argv:
        montrer_dogrous()           # lancé à la main
    ranger()
    sauver()
    apparence = []
    QTimer.singleShot(1500, etat)

    def surveiller():
        """Suit les changements de taille d'icônes et de thème."""
        avant = dict(grille)
        mesurer_grille()
        actuel = (theme_windows()[0], theme_windows()[1].name())
        if grille != avant or apparence != [actuel]:
            apparence[:] = [actuel]
            for d in dossiers:
                d.redimensionner()

    minuteur = QTimer()
    minuteur.timeout.connect(surveiller)
    minuteur.start(3000)
    veille = QTimer()
    veille.timeout.connect(surveiller_bureau)
    veille.start(10_000)
    QTimer.singleShot(2000, prevenir_reorganisation)
    code = app.exec()
    verrou.unlock()
    sys.exit(code)


if __name__ == "__main__":
    main()
