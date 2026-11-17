# 📊 PME Copilot

**Déposez votre export de factures Excel ou CSV : il est nettoyé automatiquement, transformé en tableau de bord, et l'outil prévoit les retards de paiement et la trésorerie des 12 prochaines semaines.**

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
4. L'onglet **Prédictions** annonce **440 k€ d'encaissements sous 4 semaines, 887 k€ sous 12 semaines** (et non 1,28 M€ : les échéances promettent 391 k€ de trop), et signale **57 factures pas encore échues à risque élevé de retard**.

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
pytest                             # 72 tests
```

Commandes utiles :

```bash
python scripts/generate_demo_data.py   # régénère data/factures_btp_demo.csv (fichier sale)
python -m src.export                   # régénère data/factures_propres.csv (fichier pour Power BI)
python scripts/controle_powerbi.py     # valeurs que Power BI doit afficher (réconciliation)
python scripts/evaluer_modele.py       # modèles de retard V0 / V1 / V2 + 30 cas de référence
python scripts/evaluer_tresorerie.py   # backtest de la prévision de trésorerie
```

## Le tableau de bord Streamlit

| Onglet | Contenu |
|---|---|
| 🧹 Nettoyage | Rapport avant / après, chiffre clé, noms de clients regroupés |
| 📈 Vue d'ensemble | CA HT, encours TTC, factures en retard, délai de paiement, % payées à l'heure, CA par mois, statuts |
| ⏰ Retards | Balance âgée (non échue, 1-30, 31-60, 61-90, > 90 jours), clients à relancer, liste des factures en retard |
| 👥 Clients | Top 10, fiche triable par client (CA, encours, délai, ponctualité) |
| 🔮 Prédictions | Encaissements attendus semaine par semaine (12 semaines), fiabilité testée sur le passé, risque de retard de chaque facture à venir avec son explication |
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
│   ├── export.py                # export CSV au format Power BI français
│   ├── features.py              # données ML sans fuite (historique client connu à la date d'émission)
│   ├── model.py                 # modèles de retard V0 / V1 / V2, évaluation, risque des factures à venir
│   └── forecast.py              # prévision de trésorerie V0 / V1 / V2 + backtest
├── powerbi/                     # thème, table calendrier, mesures DAX, rapport .pbix
├── scripts/
│   ├── generate_demo_data.py    # génère les fausses factures sales
│   ├── controle_powerbi.py      # valeurs attendues dans Power BI
│   ├── creer_cas_reference.py   # crée les 30 cas de référence (une seule fois)
│   ├── evaluer_modele.py        # compare les modèles de retard
│   └── evaluer_tresorerie.py    # backtest de la trésorerie
├── data/
│   ├── factures_btp_demo.csv    # données de démo (sales, fictives)
│   ├── factures_propres.csv     # données nettoyées, prêtes pour Power BI
│   └── cas_reference.csv        # 30 cas figés pour tester le modèle de retard
├── tests/                       # tests pytest
├── docs/                        # captures, guide Power BI, fiche du modèle (ML.md), plans des vidéos
├── .streamlit/config.toml       # thème (bleu marine, fond clair)
└── requirements.txt
```

**Choix d'architecture :** la logique métier (`src/`) est indépendante de l'interface (`app.py`). Les mêmes fonctions pourront servir à une API FastAPI, à un script planifié ou à un assistant IA sans réécriture.

## Machine learning (brique 3)

Deux questions, deux modèles, chacun **comparé à plus simple que lui** sur des données qu'il n'a jamais vues (découpage dans le temps, jamais au hasard).

**1. Cette facture sera-t-elle payée en retard ?** (période de test : 704 factures, mars à octobre 2026)

| Version | Exactitude | AUC | 30 cas de référence |
|---|---|---|---|
| V0 · toujours « en retard » | 58,5 % | 0,50 | — |
| **V1 · règle métier : taux de retard passé du client** | **77,1 %** | 0,82 | 28 / 30 |
| V2 · régression logistique (6 variables) | 75,7 % | 0,82 | 28 / 30 |

→ La V2 ne bat pas la règle simple : **c'est la V1 qui est utilisée.**

**2. Combien d'argent va rentrer, semaine par semaine ?** (backtest sur 11 dates passées)

| Méthode | Erreur sur le total à 12 semaines |
|---|---|
| V0 · chaque facture payée à son échéance | 31 % |
| V1 · échéance + retard moyen du client | 29 % |
| **V2 · probabiliste (comment le client a payé des factures déjà aussi en retard)** | **2,4 %** |

→ Ici la méthode fine gagne nettement : **c'est la V2 qui est utilisée.**

Garanties : aucune fuite de données (un test modifie l'avenir et vérifie que les prédictions du passé ne bougent pas), 30 cas de référence figés, seuil choisi sur une période de validation. Détails, limites et choix : [`docs/ML.md`](docs/ML.md).

![Onglet Prédictions](docs/capture_predictions.png)

## Feuille de route : 7 briques

| # | Brique | État |
|---|---|---|
| 1 | Import + nettoyage automatique + premier tableau de bord | ✅ Terminée |
| 2 | Tableau de bord complet : Streamlit + Power BI Desktop (`.pbix`) | ✅ Terminée |
| 3 | Machine learning : prédiction des retards de paiement + prévision de trésorerie (évaluation V1/V2, 30 cas de référence) | ✅ Terminée |
| 4 | Assistant IA : explique les résultats en français, sans jamais calculer lui-même (LLM, RAG) | 🔜 |
| 5 | Automatisation : relances par email, rapport hebdomadaire, alertes Telegram | 🔜 |
| 6 | API FastAPI, Docker, mise en ligne gratuite | 🔜 |
| 7 | Calculateur de gain (heures et euros économisés) | 🔜 |

## Power BI (brique 2)

`data/factures_propres.csv` est déjà au format Power BI français : séparateur `;`, virgule décimale, UTF-8, dates `AAAA-MM-JJ`. Il contient les colonnes calculées en Python : `annee`, `mois`, `montant_ttc`, `jours_retard`, `est_en_retard`, `tranche_retard`.

1. Dans Power BI Desktop : **Accueil → Obtenir les données → Texte/CSV**, puis choisir `data/factures_propres.csv`.
2. Vérifier l'aperçu : **Origine du fichier** = `65001 : Unicode (UTF-8)` et **Délimiteur** = `Point-virgule`.
3. Ajouter la table `Calendrier` ([`powerbi/calendrier.dax`](powerbi/calendrier.dax)) et la relier à `date_facture`.
4. Créer les 14 mesures de [`powerbi/mesures.dax`](powerbi/mesures.dax) (ou toutes d'un coup avec [`mesures_a_coller.dax`](powerbi/mesures_a_coller.dax)) et appliquer le thème [`powerbi/theme_pme_copilot.json`](powerbi/theme_pme_copilot.json).
5. Comparer les cartes avec `python scripts/controle_powerbi.py` : **Power BI et Python doivent afficher les mêmes chiffres.**

Guide complet, avec la construction des 3 pages (Synthèse, Retards, Clients) : [`docs/POWERBI.md`](docs/POWERBI.md).

Le rapport terminé : [`powerbi/pme_copilot.pbix`](powerbi/pme_copilot.pbix). Mêmes chiffres que Python (8,36 M€, 43 %, 1,28 M€, 149 factures en retard) :

![Rapport Power BI](docs/capture_powerbi.png)

**Pourquoi Python calcule et Power BI affiche ?** Une seule source de vérité : la règle « en retard » ou la tranche « > 90 j » est écrite une seule fois, testée, puis réutilisée partout.

## Stack

Python 3.11+ · pandas · scikit-learn · Streamlit · Plotly · pytest · Power BI Desktop (DAX). Outils gratuits uniquement : aucune clé API, aucune donnée réelle.
