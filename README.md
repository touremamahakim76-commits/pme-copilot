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
3. Le tableau de bord affiche alors **8,36 M€ de CA HT**, **149 factures en retard (826 k€ TTC à relancer)** et **52 jours de délai moyen de paiement**. Le fichier propre est prêt pour Power BI.

![Tableau de bord](docs/capture_graphiques.png)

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
pytest                             # 39 tests
```

Commandes utiles :

```bash
python scripts/generate_demo_data.py   # régénère data/factures_btp_demo.csv (fichier sale)
python -m src.export                   # régénère data/factures_propres.csv (fichier pour Power BI)
```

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
│   ├── kpis.py                  # indicateurs + colonnes Power BI
│   └── export.py                # export CSV au format Power BI français
├── scripts/
│   └── generate_demo_data.py    # génère les fausses factures sales
├── data/
│   ├── factures_btp_demo.csv    # données de démo (sales, fictives)
│   └── factures_propres.csv     # données nettoyées, prêtes pour Power BI
├── tests/                       # tests pytest
├── docs/                        # captures et plan de la vidéo
├── .streamlit/config.toml       # thème (bleu marine, fond clair)
└── requirements.txt
```

**Choix d'architecture :** la logique métier (`src/`) est indépendante de l'interface (`app.py`). Les mêmes fonctions pourront servir à une API FastAPI, à un script planifié ou à un assistant IA sans réécriture.

## Feuille de route : 7 briques

| # | Brique | État |
|---|---|---|
| 1 | Import + nettoyage automatique + premier tableau de bord | ✅ Terminée |
| 2 | Tableau de bord complet : Streamlit + Power BI Desktop (`.pbix`) | ⏳ Prochaine |
| 3 | Machine learning : prédiction des retards de paiement + prévision de trésorerie (évaluation V1/V2, 30 cas de référence) | 🔜 |
| 4 | Assistant IA : explique les résultats en français, sans jamais calculer lui-même (LLM, RAG) | 🔜 |
| 5 | Automatisation : relances par email, rapport hebdomadaire, alertes Telegram | 🔜 |
| 6 | API FastAPI, Docker, mise en ligne gratuite | 🔜 |
| 7 | Calculateur de gain (heures et euros économisés) | 🔜 |

## Power BI (brique 2)

`data/factures_propres.csv` est déjà au format Power BI français : séparateur `;`, virgule décimale, UTF-8, dates `AAAA-MM-JJ`.

1. Dans Power BI Desktop : **Accueil → Obtenir les données → Texte/CSV**, puis choisir `data/factures_propres.csv`.
2. Vérifier l'aperçu : **Origine du fichier** = `65001 : Unicode (UTF-8)` et **Délimiteur** = `Point-virgule`.
3. Cliquer sur **Transformer les données** et vérifier les types : dates en *Date*, montants en *Nombre décimal*, `est_en_retard` en *Nombre entier*.
4. Si les montants s'affichent mal : **Fichier → Options → Paramètres régionaux** = *Français (France)*.
5. Cliquer sur **Fermer et appliquer**. Les colonnes `annee`, `mois`, `jours_retard`, `est_en_retard` et `montant_ttc` sont prêtes pour les visuels.

## Stack

Python 3.11+ · pandas · Streamlit · Plotly · pytest. Outils gratuits uniquement : aucune clé API, aucune donnée réelle.
