"""Guide d'utilisation : une fenêtre qui s'ouvre à la première visite et explique l'appli en 4 étapes.

Elle s'ouvre une seule fois par session ; le bouton « Guide » permet de la rouvrir.
Tant que « guide_ouvert » est vrai, la fenêtre reste affichée, même si l'appli se recharge.
"""

import streamlit as st

from interface import composants as ui

# (titre, texte) : une étape = un écran du guide. Texte court, pour un visiteur qui découvre.
ETAPES = [
    ("Bienvenue sur PME Copilot",
     "PME Copilot lit le **fichier de factures** d'une petite entreprise et répond à trois questions :\n\n"
     "- **Qui me doit de l'argent**, et depuis quand ?\n"
     "- **Combien vais-je encaisser** dans les prochaines semaines ?\n"
     "- **Que faire en priorité** : qui relancer, quelle décision tester ?\n\n"
     "Ici, tout est **fictif** : une entreprise du BTP inventée, 1 861 factures. "
     "Comptez **3 minutes** pour faire le tour."),
    ("Choisir ses données",
     "Deux possibilités, en haut de la page :\n\n"
     "- **« Charger la démo BTP »** (conseillé pour découvrir) : les données de l'entreprise fictive "
     "s'ouvrent tout de suite.\n"
     "- **« Importer votre propre fichier »** : un CSV ou un Excel de **10 Mo maximum**, avec les colonnes "
     "numéro de facture, client, dates, montant HT, TVA et statut.\n\n"
     "Votre fichier est traité le temps de la session et **n'est pas conservé**. "
     "Pour tester, utilisez des données fictives ou anonymisées."),
    ("Les onglets, dans l'ordre",
     "| Onglet | Ce qu'on y trouve |\n|---|---|\n"
     "| **00 Lundi 8 h** | L'histoire du dirigeant, à suivre avec « Suivant » |\n"
     "| **01 Nettoyage** | Les erreurs corrigées dans le fichier (doublons, dates, montants) |\n"
     "| **02 Situation** | Chiffre d'affaires, argent à encaisser, factures payées à l'heure |\n"
     "| **03 Retards** | Les factures en retard et qui relancer en premier |\n"
     "| **04 Clients** | La carte des clients et leur façon de payer |\n"
     "| **05 Prévisions** | L'argent attendu semaine par semaine |\n"
     "| **06 Et si… ?** | Tester une décision avant de la prendre |\n"
     "| **07 Assistant** | Poser une question en français |\n"
     "| **08 Gain** | Le temps et l'argent gagnés grâce à l'outil |\n"
     "| **09 Données** | Télécharger le fichier nettoyé |"),
    ("Trois choses à essayer",
     "1. **00 Lundi 8 h** : cliquez sur « Suivant » pour vivre la matinée du dirigeant.\n"
     "2. **06 Et si… ?** : choisissez le client **Bâtir Lyon Est** et regardez la trésorerie se recalculer.\n"
     "3. **07 Assistant** : écrivez **« Combien me doit Dupont BTP ? »**.\n\n"
     "**Filtres** (période, clients, statuts) : dans la barre de gauche. "
     "Sur téléphone, ouvrez-la avec la flèche **›** en haut à gauche.\n\n"
     "Pour revoir ce guide : bouton **« Guide »** en haut de la page."),
]


def fermer() -> None:
    st.session_state["guide_ouvert"] = False


@st.dialog("Guide d'utilisation", width="large", on_dismiss=fermer)     # croix, Échap ou clic à côté
def guide() -> None:
    """Affiche l'étape en cours. Retour / Continuer changent l'étape (rappel on_click) :
    seule la fenêtre se redessine. Passer / dernier bouton : on ferme et on recharge l'appli."""
    i = min(st.session_state.get("guide_etape", 0), len(ETAPES) - 1)
    titre, texte = ETAPES[i]
    st.markdown(ui.etapes(len(ETAPES), i)
                + f'<div class="guide-num">Étape {i + 1} / {len(ETAPES)}</div>'
                + f'<div class="guide-titre">{titre}</div>', unsafe_allow_html=True)
    st.markdown(texte)

    retour, passer, suite = st.columns(3)
    if i > 0:
        retour.button("← Retour", key="guide_retour", width="stretch", on_click=aller_a, args=(i - 1,))
    if i < len(ETAPES) - 1:
        if passer.button("Passer le guide", key="guide_passer", type="tertiary", width="stretch"):
            fermer()
            st.rerun()                                       # recharge l'appli sans la fenêtre
        suite.button("Continuer →", key="guide_suivant", type="primary", width="stretch",
                     on_click=aller_a, args=(i + 1,))
    else:
        deja_ouvert = st.session_state.get("demo") or st.session_state.get("fichier_present")
        if suite.button("C'est parti" if deja_ouvert else "Ouvrir la démo", key="guide_fin",
                        type="primary", width="stretch"):
            if not deja_ouvert:
                st.session_state["demo"] = True
            fermer()
            st.rerun()


def aller_a(etape: int) -> None:
    st.session_state["guide_etape"] = etape


def ouvrir_guide() -> None:
    """Bouton « Guide » (rappel on_click) : rouvre le guide au début, au rechargement qui suit."""
    st.session_state["guide_etape"] = 0
    st.session_state["guide_ouvert"] = True


def afficher_guide_si_besoin() -> None:
    """1re visite : ouvre le guide automatiquement. Ensuite : le garde affiché tant qu'il n'est pas fermé."""
    if not st.session_state.get("guide_vu"):
        st.session_state["guide_vu"] = True
        st.session_state["guide_etape"] = 0
        st.session_state["guide_ouvert"] = True
    if st.session_state.get("guide_ouvert"):
        guide()
