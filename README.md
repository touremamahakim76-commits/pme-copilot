# 📊 PME Copilot

**Déposez votre export de factures Excel ou CSV : il est nettoyé automatiquement et transformé en tableau de bord.**

Projet portfolio Data & IA, construit brique par brique. Démo : une PME du BTP, avec des données 100 % fictives.

![Rapport de nettoyage](docs/capture_tableau_de_bord.png)

---

## Le problème

Dans une PME, le suivi des factures se fait souvent dans un fichier Excel rempli à la main par plusieurs personnes. On y trouve :

- des **doublons** (la même facture saisie deux fois) ;
- des **dates** écrites de trois façons (`2025-03-04`, `04/03/2025`, `4 mars 2025`) ;
- des **montants** illisibles pour un ordinateur (`1 250,50 €`, `1250.5`, `à vérifier`) ;
- un même **client** écrit de dix manières (`Dupont BTP`, `DUPONT btp`, `Dpuont BTP`) ;
- des **statuts** incohérents (`payée`, `PAID`, `Réglée`, ou « en retard » alors que la facture est payée).

Résultat : personne ne sait vraiment combien d'argent est dû, ni par qui.

## La démo en 3 lignes

1. On charge un export de **2 030 lignes** volontairement sales.
2. PME Copilot les nettoie en moins d'une seconde : **1 861 lignes propres, 130 doublons supprimés, 3 237 dates et 1 212 montants corrigés, 131 écritures de clients ramenées à 30 clients.**
3. Le tableau de bord affiche alors **8,36 M€ de CA HT**, **1,28 M€ d'encours**, **149 factures en retard (826 k€ TTC à relancer, dont 274 k€ depuis plus de 90 jours)** et seulement **43 % de factures payées à l'heure**. Le fichier propre est prêt pour Power BI.

![Vue d'ensemble](docs/capture_vue_ensemble.png)

Les filtres (période, clients, statuts) recalculent tout. L'onglet **Retards** montre la balance âgée et les clients à relancer en priorité :

![Balance âgée et clients à relancer](docs/capture_retards.png)

> 📸 *Emplacement réservé : remplacez ces captures par une capture ou un GIF de votre propre démo.*

## Lancer le projet

Prérequis : Python 3.11 ou plus récent.

```bash
git clone https://github.com/<votre-compte>/pme-copilot.git
cd pme-copilot
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS / Linux : source .venv/bin/activate)
pip install -r requirements.txt

streamlit run app.py               # interface : http://localhost:8501  (démo directe : /?demo=1)
pytest                             # 53 tests
```

Commandes utiles :

```bash
python scripts/generate_demo_data.py   # régénère data/factures_btp_demo.csv (fichier sale)
python -m src.export                   # régénère data/factures_propres.csv (fichier pour Power BI)
python scripts/controle_powerbi.py     # valeurs que Power BI doit afficher (réconciliation)
```

## Le tableau de bord Streamlit

| Onglet | Contenu |
|---|---|
| 🧹 Nettoyage | Rapport avant / après, chiffre clé, noms de clients regroupés |
| 📈 Vue d'ensemble | CA HT, encours TTC, factures en retard, délai de paiement, % payées à l'heure, CA par mois, statuts |
| ⏰ Retards | Balance âgée (non échue, 1-30, 31-60, 61-90, > 90 jours), clients à relancer, liste des factures en retard |
| 👥 Clients | Top 10, fiche triable par client (CA, encours, délai, ponctualité) |
| 📄 Données & export | Téléchargement du fichier complet ou de la sélection filtrée |

## Ce que fait le nettoyage

Toute la logique se trouve dans [`src/cleaning.py`](src/cleaning.py). La fonction `clean_invoices(df)` renvoie `(df_propre, rapport)`.

| Règle | Exemple |
|---|---|
| Dates : un seul format | `4 mars 2025` → `2025-03-04` |
| Montants : convertis en nombres | `1 250,50 €` → `1250.5` |
| TVA : convertie en taux (%), 20 % si absente | `0.2` → `20` |
| Clients : casse, espaces et fautes de frappe unifiés | `DUPONT btp`, `Dpuont BTP` → `Dupont BTP` |
| Doublons : même numéro de facture, on garde la version la plus complète | `f2025-00012 ` = `F2025-00012` |
| Statut : déduit des dates (une date de paiement prouve le paiement) | `en retard` + payée le 04/10 → `payée` |
| Valeurs manquantes : échéance = facture + 30 j, client vide = « Client inconnu » | |
| Lignes inexploitables (sans date ni montant lisible) : supprimées et comptées | |

Aucune ligne ne disparaît sans être comptée dans le rapport, et un test le vérifie.

## Structure du projet

```
pme-copilot/
├── app.py                       # interface Streamlit (affichage uniquement)
├── src/
│   ├── cleaning.py              # nettoyage : clean_invoices(df) -> (df, rapport)
│   ├── kpis.py                  # indicateurs, filtres, balance âgée + colonnes Power BI
│   └── export.py                # export CSV au format Power BI français
├── powerbi/                     # thème, table calendrier, mesures DAX (+ rapport .pbix)
├── scripts/
│   ├── generate_demo_data.py    # génère les fausses factures sales
│   └── controle_powerbi.py      # valeurs attendues dans Power BI
├── data/
│   ├── factures_btp_demo.csv    # données de démo (sales, fictives)
│   └── factures_propres.csv     # données nettoyées, prêtes pour Power BI
├── tests/                       # tests pytest
├── docs/                        # captures, guide Power BI, plans des vidéos
├── .streamlit/config.toml       # thème (bleu marine, fond clair)
└── requirements.txt
```

**Choix d'architecture :** la logique métier (`src/`) est indépendante de l'interface (`app.py`). Les mêmes fonctions pourront servir à une API FastAPI, à un script planifié ou à un assistant IA sans réécriture.

## Feuille de route : 7 briques

| # | Brique | État |
|---|---|---|
| 1 | Import + nettoyage automatique + premier tableau de bord | ✅ Terminée |
| 2 | Tableau de bord complet : Streamlit + Power BI Desktop (`.pbix`) | 🚧 Streamlit ✅ · Power BI en cours |
| 3 | Machine learning : prédiction des retards de paiement + prévision de trésorerie (évaluation V1/V2, 30 cas de référence) | 🔜 |
| 4 | Assistant IA : explique les résultats en français, sans jamais calculer lui-même (LLM, RAG) | 🔜 |
| 5 | Automatisation : relances par email, rapport hebdomadaire, alertes Telegram | 🔜 |
| 6 | API FastAPI, Docker, mise en ligne gratuite | 🔜 |
| 7 | Calculateur de gain (heures et euros économisés) | 🔜 |

## Power BI (brique 2)

`data/factures_propres.csv` est déjà au format Power BI français : séparateur `;`, virgule décimale, UTF-8, dates `AAAA-MM-JJ`. Il contient les colonnes calculées en Python : `annee`, `mois`, `montant_ttc`, `jours_retard`, `est_en_retard`, `tranche_retard`.

1. Dans Power BI Desktop : **Accueil → Obtenir les données → Texte/CSV**, puis choisir `data/factures_propres.csv`.
2. Vérifier l'aperçu : **Origine du fichier** = `65001 : Unicode (UTF-8)` et **Délimiteur** = `Point-virgule`.
3. Ajouter la table `Calendrier` ([`powerbi/calendrier.dax`](powerbi/calendrier.dax)) et la relier à `date_facture`.
4. Créer les 14 mesures de [`powerbi/mesures.dax`](powerbi/mesures.dax) et appliquer le thème [`powerbi/theme_pme_copilot.json`](powerbi/theme_pme_copilot.json).
5. Comparer les cartes avec `python scripts/controle_powerbi.py` : **Power BI et Python doivent afficher les mêmes chiffres.**

Guide complet, avec la construction des 3 pages (Synthèse, Retards, Clients) : [`docs/POWERBI.md`](docs/POWERBI.md).

<!-- Capture du rapport Power BI : enregistrer docs/capture_powerbi.png puis décommenter la ligne suivante -->
<!-- ![Rapport Power BI](docs/capture_powerbi.png) -->

**Pourquoi Python calcule et Power BI affiche ?** Une seule source de vérité : la règle « en retard » ou la tranche « > 90 j » est écrite une seule fois, testée, puis réutilisée partout.

## Stack

Python 3.11+ · pandas · Streamlit · Plotly · pytest · Power BI Desktop (DAX). Outils gratuits uniquement : aucune clé API, aucune donnée réelle.
