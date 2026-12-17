#!/usr/bin/env python3
"""
Remplace, dans les fichiers XML-TEI du corpus, les citation-key par les clés
Zotero (2e élément de l'"id" après le "/") d'après export-data.json.

    <bibl key="BraunDeHaereticis">  ->  <bibl key="F6M69TRV">

- Parcourt tous les sous-dossiers de CORPUS_DIR (Peinture, Architecture, ...)
  et tous les .xml qu'ils contiennent, récursivement.
- Ignore les .xml placés directement à la racine de CORPUS_DIR.
- Le texte est modifié par substitution (pas de re-sérialisation XML) :
  la mise en forme, l'indentation et les commentaires restent identiques.

Configurer la section CONFIGURATION ci-dessous, puis lancer :
    python remplacer_cles.py
"""

import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

# ============================ CONFIGURATION ============================
# Chemin vers le dossier corpus (contenant Peinture, Architecture, Perspective...)
CORPUS_DIR = Path("../../cahier_des_charges/corpus")

# Chemin vers le fichier JSON exporté de Zotero
JSON_PATH = Path("export-data.json")

# True  : simulation, rien n'est modifié (affiche seulement ce qui changerait)
# False : applique réellement les modifications
DRY_RUN = True

# True : crée un fichier .bak à côté de chaque fichier modifié
BACKUP = True
# =======================================================================

# <bibl ... key="XXX" ...>  (guillemets simples ou doubles, ordre d'attributs libre)
BIBL_KEY_RE = re.compile(
    r"""(?P<prefix><bibl\b[^>]*?\bkey\s*=\s*)(?P<quote>["'])(?P<key>.*?)(?P=quote)""",
    re.DOTALL,
)


def charger_mapping(json_path: Path) -> dict:
    """Retourne {citation-key: clé Zotero} à partir de l'export JSON."""
    with json_path.open(encoding="utf-8") as f:
        data = json.load(f)

    items = data["items"] if isinstance(data, dict) else data
    mapping = {}
    for item in items:
        ck = item.get("citation-key")
        id_ = item.get("id", "")
        if not ck or "/" not in id_:
            print(f"[AVERTISSEMENT] entrée ignorée (pas de citation-key ou id invalide) : {id_!r}")
            continue
        mapping[ck] = id_.split("/")[-1]
    return mapping


def fichiers_a_traiter(corpus: Path):
    """Tous les .xml des sous-dossiers de corpus (récursif), hors racine."""
    for sous_dossier in sorted(p for p in corpus.iterdir() if p.is_dir()):
        yield from sorted(sous_dossier.rglob("*.xml"))


def traiter_fichier(path: Path, mapping: dict, stats: Counter, inconnues: Counter,
                    dry_run: bool, backup: bool) -> None:
    texte = path.read_text(encoding="utf-8")
    nb_dans_fichier = 0

    def remplacer(m):
        nonlocal nb_dans_fichier
        cle = m.group("key")
        if cle in mapping:
            nb_dans_fichier += 1
            return f'{m.group("prefix")}{m.group("quote")}{mapping[cle]}{m.group("quote")}'
        # Déjà converti (c'est une valeur de mapping) ou clé inconnue
        if cle not in mapping.values():
            inconnues[(str(path), cle)] += 1
        return m.group(0)

    nouveau = BIBL_KEY_RE.sub(remplacer, texte)

    stats["fichiers_parcourus"] += 1
    if nb_dans_fichier:
        stats["fichiers_modifies"] += 1
        stats["remplacements"] += nb_dans_fichier
        print(f"[{'SIMULATION' if dry_run else 'OK'}] {path} : {nb_dans_fichier} remplacement(s)")
        if not dry_run:
            if backup:
                shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
            path.write_text(nouveau, encoding="utf-8")


def main() -> int:
    if not CORPUS_DIR.is_dir():
        print(f"Dossier introuvable : {CORPUS_DIR.resolve()}")
        return 1
    if not JSON_PATH.is_file():
        print(f"Fichier JSON introuvable : {JSON_PATH.resolve()}")
        return 1

    mapping = charger_mapping(JSON_PATH)
    print(f"{len(mapping)} clés chargées depuis {JSON_PATH}")
    print(f"Mode : {'SIMULATION (DRY_RUN)' if DRY_RUN else 'APPLICATION RÉELLE'}\n")

    stats, inconnues = Counter(), Counter()
    for fichier in fichiers_a_traiter(CORPUS_DIR):
        try:
            traiter_fichier(fichier, mapping, stats, inconnues, DRY_RUN, BACKUP)
        except UnicodeDecodeError:
            print(f"[ERREUR] encodage non UTF-8, fichier ignoré : {fichier}")

    print("\n=== Résumé ===")
    print(f"Fichiers parcourus : {stats['fichiers_parcourus']}")
    print(f"Fichiers modifiés  : {stats['fichiers_modifies']}")
    print(f"Remplacements      : {stats['remplacements']}")

    if inconnues:
        print("\n[ATTENTION] Clés <bibl key=...> absentes du JSON (non modifiées) :")
        for (fichier, cle), n in sorted(inconnues.items()):
            print(f"  {fichier} : {cle!r} (x{n})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
