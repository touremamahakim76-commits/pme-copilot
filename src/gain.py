"""Calculateur de gain (brique 7) : combien d'heures et d'euros PME Copilot fait gagner ?

C'est une ESTIMATION, pas une promesse. Toutes les hypothèses sont affichées et modifiables
dans l'onglet « Gain ». Calcul :

1. On répartit les heures passées chaque mois sur les factures entre 4 tâches.
2. Pour chaque tâche, on applique la part que l'outil automatise.
   heures économisées = heures de la tâche × part automatisée
3. euros économisés = heures économisées × coût horaire (salaire chargé)
4. En option, un gain de trésorerie : relancer plus tôt réduit les retards, donc moins
   d'argent à financer (découvert, affacturage).
   gain = montant en retard × baisse des retards × taux de financement annuel
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

TACHES = {
    "nettoyage": "Saisie et nettoyage du fichier",
    "relances": "Relances clients",
    "reporting": "Tableaux de bord et reporting",
    "prevision": "Prévision de trésorerie",
}


@dataclass
class Hypotheses:
    # Part du temps passé sur chaque tâche (total = 100 %)
    repartition: dict = field(default_factory=lambda: {
        "nettoyage": 0.40, "relances": 0.25, "reporting": 0.25, "prevision": 0.10})
    # Part de chaque tâche que l'outil fait à votre place
    automatisation: dict = field(default_factory=lambda: {
        "nettoyage": 0.80,     # le nettoyage est automatique ; on garde un contrôle
        "relances": 0.60,      # brouillons prêts, mais un humain relit et envoie
        "reporting": 0.90,     # tableau de bord et rapport hebdo générés
        "prevision": 0.50,     # prévision calculée ; il reste à l'interpréter
    })
    baisse_retards: float = 0.10        # relances plus tôt -> 10 % de retards en moins
    taux_financement: float = 0.05      # coût annuel de l'argent qui manque (découvert, affacturage)


JOURS_DE_TRAVAIL_HEURES = 7             # 1 jour = 7 heures


def calculer_gain(heures_mois: float, cout_horaire: float, hyp: Hypotheses | None = None,
                  montant_en_retard: float = 0.0) -> dict:
    """Renvoie le détail par tâche et les totaux (mois / an)."""
    hyp = hyp or Hypotheses()
    if heures_mois < 0 or cout_horaire < 0 or montant_en_retard < 0:
        raise ValueError("Les heures, le coût horaire et le montant en retard doivent être positifs.")
    total_rep = sum(hyp.repartition.values())
    if total_rep <= 0:
        raise ValueError("La répartition du temps ne peut pas être nulle.")
    for nom, taux in [*hyp.automatisation.items(), ("baisse_retards", hyp.baisse_retards),
                      ("taux_financement", hyp.taux_financement)]:
        if not 0 <= taux <= 1:
            raise ValueError(f"{nom} doit être entre 0 et 100 %.")

    lignes = []
    for cle, libelle in TACHES.items():
        heures = heures_mois * hyp.repartition.get(cle, 0) / total_rep      # répartition ramenée à 100 %
        part = hyp.automatisation.get(cle, 0)
        lignes.append({"tache": libelle, "heures_avant": heures, "part_automatisee": part,
                       "heures_economisees": heures * part})
    detail = pd.DataFrame(lignes)

    heures_mois_eco = float(detail["heures_economisees"].sum())
    euros_an_temps = heures_mois_eco * 12 * cout_horaire
    gain_tresorerie = montant_en_retard * hyp.baisse_retards * hyp.taux_financement
    return {
        "detail": detail.round({"heures_avant": 1, "heures_economisees": 1}),
        "heures_mois": round(heures_mois_eco, 1),
        "heures_an": round(heures_mois_eco * 12, 1),
        "jours_an": round(heures_mois_eco * 12 / JOURS_DE_TRAVAIL_HEURES, 1),
        "part_du_temps": round(heures_mois_eco / heures_mois, 3) if heures_mois else 0.0,
        "euros_mois": round(heures_mois_eco * cout_horaire, 2),
        "euros_an": round(euros_an_temps, 2),
        "gain_tresorerie_an": round(gain_tresorerie, 2),
        "total_an": round(euros_an_temps + gain_tresorerie, 2),
    }
