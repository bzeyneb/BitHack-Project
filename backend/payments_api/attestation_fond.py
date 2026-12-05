"""Fond des attestations : fond blanc, cadre et ornements a la couleur du type d'attestation.

Le gabarit `assets/fond_attestation.png` (papier beige, cadre bleu) est recolore une seule
fois par type, puis garde en memoire.
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from reportlab.lib import colors

GABARIT = Path(__file__).resolve().parent / "assets" / "fond_attestation.png"
PAPIER = np.array([251.0, 238.0, 220.0])  # couleur du papier du gabarit

# type -> (cadre et ornements, texte principal, texte secondaire)
# Pour changer une couleur, modifier seulement les codes ci-dessous.
THEMES = {
    "PARTICIPATION": ("#14396b", "#0f2c54", "#3d628f"),  # bleu marine
    "PRESENTER": ("#7a1f2e", "#5e1722", "#9a4655"),  # bordeaux
    "EVALUATOR": ("#3a424d", "#272d35", "#66707c"),  # gris anthracite
    "ORGANIZER": ("#165c37", "#0f4429", "#41825f"),  # vert forêt
    "VOLUNTEER": ("#a06a00", "#7a5000", "#b98a2e"),  # or foncé
}


def _rgb(code):
    code = code.lstrip("#")
    return np.array([int(code[i: i + 2], 16) for i in (0, 2, 4)], dtype=float)


def couleurs_attestation(kind):
    """Couleurs reportlab : (cadre, texte principal, texte secondaire)."""
    cadre, principal, secondaire = THEMES.get(kind, THEMES["PARTICIPATION"])
    return colors.HexColor(cadre), colors.HexColor(principal), colors.HexColor(secondaire)


@lru_cache(maxsize=8)
def fond_attestation(kind):
    """Image PIL du fond : papier blanc, cadre de la couleur du type."""
    cadre = THEMES.get(kind, THEMES["PARTICIPATION"])[0]
    image = Image.open(GABARIT).convert(
        "RGB").resize((1600, 1131), Image.LANCZOS)
    pixels = np.asarray(image, dtype=float)

    # papier -> blanc (les ornements dores restent dores)
    blanchi = np.clip(pixels * 255.0 / PAPIER, 0, 255)

    # elements bleus du gabarit -> couleur du type, en gardant l'intensite du trait
    bleute = np.clip(
        (pixels[..., 2] - pixels[..., 0] + 10.0) / 50.0, 0, 1)[..., None]
    clair = PAPIER.mean()
    intensite = np.clip((clair - pixels.mean(axis=2)) / 175.0, 0, 1)[..., None]
    recolore = 255.0 * (1 - intensite) + _rgb(cadre) * intensite

    sortie = bleute * recolore + (1 - bleute) * blanchi
    return Image.fromarray(np.clip(sortie, 0, 255).astype("uint8"))
