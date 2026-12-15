"""Génère docs/qr_demo.png : un QR code vers la démo en ligne (à scanner avec un téléphone).

Usage :
    python scripts/generer_qr.py                                         lien provisoire (placeholder)
    python scripts/generer_qr.py https://pme-copilot.streamlit.app/?demo=1    vrai lien, une fois déployé
"""

import sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "docs" / "qr_demo.png"
LIEN_PROVISOIRE = "https://pme-copilot-qgmajf2ewyjqce2fofnryb.streamlit.app/?demo=1"
MARINE = "#1f3a5f"


def police(taille: int):
    for nom in ["arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]:
        try:
            return ImageFont.truetype(nom, taille)
        except OSError:
            continue
    return ImageFont.load_default()


def generer(lien: str, provisoire: bool) -> Path:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=3)
    qr.add_data(lien)
    qr.make(fit=True)
    code = qr.make_image(fill_color=MARINE, back_color="white").convert("RGB")

    legende = ["PME Copilot · démo en ligne", lien.replace("https://", "")]
    if provisoire:
        legende.append("(lien provisoire : à régénérer après le déploiement)")
    hauteur_texte = 34 * len(legende) + 20
    image = Image.new("RGB", (max(code.width, 520), code.height + hauteur_texte), "white")
    image.paste(code, ((image.width - code.width) // 2, 0))
    dessin = ImageDraw.Draw(image)
    for i, (texte, taille, couleur) in enumerate(zip(legende, [26, 18, 16], [MARINE, "#1b2432", "#b45309"])):
        f = police(taille)
        largeur = dessin.textlength(texte, font=f)
        dessin.text(((image.width - largeur) / 2, code.height + 6 + 34 * i), texte, fill=couleur, font=f)
    image.save(SORTIE)
    return SORTIE


if __name__ == "__main__":
    lien = sys.argv[1] if len(sys.argv) > 1 else LIEN_PROVISOIRE
    chemin = generer(lien, provisoire=len(sys.argv) <= 1)
    print(f"QR code écrit dans {chemin.relative_to(RACINE)} -> {lien}")
