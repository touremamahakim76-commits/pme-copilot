# 📊 PME Copilot

**Déposez votre export de factures Excel ou CSV. PME Copilot le nettoie, affiche un tableau de bord, prévoit les retards de paiement et la trésorerie, répond à vos questions en français et prépare les relances.**

Projet portfolio Data & IA, construit en 7 briques. Démo : une PME du BTP, avec des **données 100 % fictives**. **Gratuit, sans clé API, fonctionne sans Internet.**

🔗 **Démo en ligne :** [https://pme-copilot-qgmajf2ewyjqce2fofnryb.streamlit.app/?demo=1](https://pme-copilot-qgmajf2ewyjqce2fofnryb.streamlit.app/?demo=1) (aucune installation ; le premier chargement peut prendre 30 s si l'appli dormait)
· 📖 **Présenter le projet :** [`docs/EXPLICATIONS.md`](docs/EXPLICATIONS.md)

![Lundi 8 h : le mode histoire](docs/capture_histoire.png)

---

## Aperçu en chiffres (données de démo)

| | |
|---|---|
| 🧹 Nettoyage | **2 030 lignes sales → 1 861 propres** : 130 doublons supprimés, 3 237 dates et 1 212 montants corrigés, 131 écritures de clients ramenées à 30 clients |
| 📈 Tableau de bord | **8 357 364 € de CA HT**, **1 277 851 € d'encours**, **115 factures en retard (679 815 €)**\*, seulement **43 % payées à l'heure** |
| 🔮 Prédictions | **887 186 € attendus sur 12 semaines** (et non 1,28 M€) · prévision testée sur le passé : **2,4 % d'erreur** contre 31 % en se fiant aux échéances |
| 💬 Assistant | **30 questions de référence sur 30 justes**, avec ou sans IA · aucun chiffre inventé (garde-fou) |
| ✉️ Automatisation | 21 brouillons de relance au ton adapté, rapport hebdomadaire automatique |
| 💶 Gain | 20 h/mois sur les factures → **14,9 h gagnées par mois, ≈ 9 650 €/an** (hypothèses modifiables) |

*\*La démo est calculée à une **date de référence fixe : le 31/10/2026**, date de l'export du fichier. Appli, Power BI, assistant, API, scripts et tests affichent donc les mêmes chiffres, quel que soit le jour. Un fichier importé, lui, est calculé à la date du jour.*

## L'interface : un tableau de bord de chantier, pas un tableau de bord générique

Une identité inspirée du BTP : béton, jaune signalisation, bandeau rubalise, typographie de panneau de chantier, sections numérotées comme sur un plan. Et surtout, une appli **dynamique** :

| | |
|---|---|
| **Guide d'utilisation** | À la première visite, une fenêtre explique l'appli en 4 étapes (à quoi elle sert, choisir ses données, les onglets, trois choses à essayer). Bouton **« Guide »** pour la rouvrir. |
| **00 · Lundi 8 h** | Un **mode histoire** en 5 écrans : le lundi matin du dirigeant, du fichier sale aux relances prêtes. Idéal pour une démo. |
| **Chiffres animés** | Les montants défilent comme un compteur, les jauges se remplissent, la courbe de trésorerie se dessine. |
| **06 · Et si… ?** | Un **simulateur** : « Et si Bâtir Lyon Est payait cette semaine ? », « Et si on relançait 2 semaines plus tôt ? ». La trésorerie se recalcule en direct. |
| **04 · Clients** | Une **carte** des clients : taille = montant dû, couleur = part des factures payées en retard. |

| Situation | Retards et relances |
|---|---|
| ![Situation](docs/capture_vue_ensemble.png) | ![Retards](docs/capture_retards.png) |

| Simulateur « Et si… ? » | Carte des clients |
|---|---|
| ![Simulateur](docs/capture_simulateur.png) | ![Carte](docs/capture_carte.png) |

| Prévisions | Sur téléphone |
|---|---|
| ![Prévisions](docs/capture_predictions.png) | ![Mobile](docs/capture_mobile.png) |

Le même tableau de bord existe dans **Power BI**, avec les mêmes chiffres au centime près :

![Rapport Power BI](docs/capture_powerbi.png)

Démo sur téléphone : scannez [`docs/qr_demo.png`](docs/qr_demo.png).

## Les 7 briques

| # | Brique | Ce qu'elle fait | État |
|---|---|---|---|
| 1 | Nettoyage | Dates, montants, clients, doublons et statuts corrigés, avec un rapport qui compte tout | ✅ |
| 2 | Tableau de bord | Streamlit (10 onglets, filtres, balance âgée, carte, mode histoire) + Power BI (`.pbix`, 14 mesures DAX) | ✅ |
| 3 | Machine learning | Risque de retard par facture (V0/V1/V2) + trésorerie sur 12 semaines, avec backtest et 30 cas de référence + simulateur « Et si… ? » | ✅ |
| 4 | Assistant IA | Comprend la question → appelle le bon calcul → explique (RAG) → reformule avec un modèle **local**, sous garde-fou | ✅ |
| 5 | Automatisation | Brouillons de relance, rapport hebdomadaire, alerte Telegram optionnelle, GitHub Actions | ✅ |
| 6 | API et déploiement | FastAPI (`/health`, `/kpis`, `/retards`, `/assistant`), Docker, Streamlit Community Cloud | ✅ |
| 7 | Calculateur de gain | Heures et euros économisés, hypothèses affichées et modifiables | ✅ |

## Installation

Prérequis : Python 3.12 ou plus récent (testé en 3.13).

```bash
git clone https://github.com/touremamahakim76-commits/pme-copilot.git
cd pme-copilot
python -m venv .venv
.venv\Scripts\activate              # macOS / Linux : source .venv/bin/activate
pip install -r requirements-dev.txt

streamlit run app.py                 # appli : http://localhost:8501  (démo directe : /?demo=1)
pytest                               # 179 tests
```

**IA locale (optionnelle) :** installez [Ollama](https://ollama.com), puis lancez `ollama pull qwen2.5:3b`. Sans Ollama, l'assistant fonctionne en **version légère** (réponses sans IA, chiffres identiques).

### Commandes utiles

```bash
uvicorn api.main:app --reload             # API : http://localhost:8000/docs
docker compose up --build                 # appli + API dans Docker

python scripts/demander.py "Combien me doit Dupont BTP ?"   # assistant dans le terminal
python scripts/relances.py                # brouillons d'e-mails de relance (aucun envoi)
python scripts/rapport_hebdo.py           # rapport de la semaine (+ --telegram si configuré)

python scripts/evaluer_modele.py          # modèles de retard V0 / V1 / V2 + 30 cas de référence
python scripts/evaluer_tresorerie.py      # backtest de la prévision de trésorerie
python scripts/evaluer_assistant.py --ia  # 30 questions de référence de l'assistant
python scripts/controle_powerbi.py        # chiffres que Power BI doit afficher
```

Mise en ligne pas à pas : [`docs/DEPLOIEMENT.md`](docs/DEPLOIEMENT.md).

## Comment ça marche

```
Fichier Excel/CSV ─► src/cleaning.py ─► src/kpis.py ─┬─► app.py (Streamlit)   ─► navigateur, téléphone
   (sale)            (nettoyage)        (indicateurs) ├─► api/main.py (FastAPI) ─► autres logiciels
                                                      ├─► powerbi/ (CSV + DAX)  ─► Power BI
                                                      ├─► src/model.py, forecast.py (prédictions)
                                                      ├─► src/assistant.py ─► src/rag.py ─► src/llm.py (garde-fou)
                                                      └─► src/automatisation.py, gain.py
```

**Une seule source de vérité :** chaque chiffre est calculé une fois, dans `src/`, et testé. L'appli, l'API, Power BI, l'assistant et les rapports réutilisent ces mêmes fonctions.

### L'assistant : l'IA explique, le code calcule

1. **Comprendre** : intention, client (même mal écrit), numéro de facture.
2. **Calculer** : appel de la bonne fonction de `src/`. L'IA ne fait jamais de calcul.
3. **Expliquer** : recherche dans [`docs/GLOSSAIRE.md`](docs/GLOSSAIRE.md) et [`docs/ML.md`](docs/ML.md) (RAG, TF-IDF), avec la source citée.
4. **Reformuler** : modèle local `qwen2.5:3b`. **Garde-fou** : un seul chiffre absent des calculs, et la réponse est rejetée au profit de la version sans IA.

### Le machine learning, honnêtement

| Question | Règle simple | Modèle | Retenu |
|---|---|---|---|
| Cette facture sera-t-elle payée en retard ? | V1 : **77,1 %** de bonnes réponses | V2 (régression logistique) : 75,7 % | **la règle simple** |
| Combien va rentrer en 12 semaines ? | échéances : 31 % d'erreur | V2 probabiliste : **2,4 %** d'erreur | **le modèle** |

Détails, garanties (pas de fuite de données, découpage dans le temps) et limites : [`docs/ML.md`](docs/ML.md).

## Ce que j'ai appris

- **Nettoyer d'abord.** Le plus gros du travail, c'est rendre les données fiables, et prouver qu'on n'a rien perdu.
- **Une seule source de vérité.** Calculer une fois en Python, puis afficher partout. Power BI le confirme au centime près.
- **Comparer à plus simple que soi.** Mon modèle de ML n'a pas battu une règle simple, alors j'ai gardé la règle.
- **Se méfier des fuites de données et de la dérive.** Deux variables qui « vieillissaient » coûtaient 4 points au modèle.
- **Une IA générative a besoin de garde-fous.** Le modèle a inventé un montant pendant les tests, et le garde-fou l'a bloqué. Moins on lui donne de chiffres, moins il se trompe.
- **Une interface a une identité.** Le look « Streamlit par défaut » fait générique : une identité métier (chantier), des chiffres animés et un simulateur rendent la démo mémorable.
- **Prévoir le mode dégradé.** Sans modèle d'IA en ligne, l'appli passe en version légère au lieu de planter.
- **Les tests rendent courageux.** 179 tests permettent de modifier le code sans peur de casser une brique.

## Structure du projet

```
pme-copilot/
├── app.py                      # appli Streamlit (affichage uniquement, 10 onglets, adaptée au téléphone)
├── interface/composants.py     # habillage « chantier » : styles, compteurs animés, tuiles
├── api/main.py                 # API FastAPI
├── src/
│   ├── cleaning.py             # nettoyage : clean_invoices(df) -> (df, rapport)
│   ├── kpis.py                 # indicateurs, filtres, balance âgée
│   ├── export.py               # export CSV pour Power BI
│   ├── features.py             # données ML sans fuite
│   ├── model.py                # risque de retard V0 / V1 / V2
│   ├── forecast.py             # prévision de trésorerie + backtest
│   ├── assistant.py            # moteur de faits de l'assistant
│   ├── rag.py                  # recherche documentaire (TF-IDF)
│   ├── llm.py                  # modèle local (Ollama) + garde-fou
│   ├── automatisation.py       # relances, rapport hebdo, Telegram
│   ├── gain.py                 # calculateur de gain
│   ├── simulation.py           # simulateur « Et si… ? »
│   └── geo.py                  # carte des clients (positions fictives)
├── scripts/                    # génération des données, évaluations, relances, rapport, QR code
├── tests/                      # 179 tests pytest
├── data/                       # données fictives, 30 cas et 30 questions de référence
├── powerbi/                    # rapport .pbix, thème, mesures DAX
├── docs/                       # explications, fiche du modèle, glossaire, déploiement, captures
├── .github/workflows/          # rapport hebdomadaire + tests automatiques
├── Dockerfile, docker-compose.yml
├── requirements.txt            # pour faire tourner le projet
├── requirements-dev.txt        # + outils de test
└── .env.example                # variables optionnelles (le vrai .env n'est jamais versionné)
```

## Limites

Le modèle V2 ne bat pas la règle simple. Les données sont générées. Le garde-fou vérifie les nombres, pas le sens des phrases. L'IA locale met 7 à 25 s par réponse sans carte graphique, et en ligne l'assistant est en version sans IA. Power BI n'est pas partageable sans compte professionnel. Détails : [`docs/EXPLICATIONS.md`](docs/EXPLICATIONS.md#limites-honnêtes).

## Confidentialité des fichiers importés

Un fichier déposé dans l'appli **n'est jamais écrit sur le disque ni journalisé**. Ses calculs vivent **uniquement dans la session** de l'utilisateur ([`interface/confidentialite.py`](interface/confidentialite.py)) : ils sont effacés dès que le fichier est retiré ou remplacé, et Streamlit supprime la session environ 2 minutes après la fermeture de l'onglet. Le cache partagé de Streamlit, commun à tous les utilisateurs, est réservé à la démo publique, et un test le vérifie. Pour tester, utilisez des données fictives ou anonymisées.

## Stack

Python 3.13 · pandas · scikit-learn · Streamlit · Plotly · FastAPI · Ollama (qwen2.5:3b, local) · pytest · Docker · GitHub Actions · Power BI Desktop (DAX).
Outils gratuits uniquement : aucune clé API, aucune donnée réelle.
