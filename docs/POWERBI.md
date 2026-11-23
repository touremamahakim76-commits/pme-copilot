# Construire le rapport Power BI (brique 2)

Durée : environ 1 h 30 la première fois. Résultat : `powerbi/pme_copilot.pbix`, un rapport de 3 pages.

Le kit est dans [`powerbi/`](../powerbi) :

| Fichier | Rôle |
|---|---|
| `theme_pme_copilot.json` | Thème : bleu marine, fond clair, couleurs de statut |
| `calendrier.dax` | Table calendrier (pour les analyses par mois et l'évolution) |
| `mesures.dax` | Les 14 mesures, chacune liée à sa fonction Python |
| `mesures_a_coller.dax` | Les mêmes 14 mesures, à coller en une fois dans la vue « Requête DAX » |
| `pme_copilot.pbix` | Le rapport terminé |

**Règle d'or :** Power BI ne recalcule pas le nettoyage. Il lit `factures_propres.csv`, déjà propre, et toutes les règles métier (statut, jours de retard, tranches) viennent de Python. Les deux outils donnent donc les mêmes chiffres, et on le vérifie à l'étape 6.

---

## 0. Préparer les données

```powershell
.venv\Scripts\activate
python -m src.export                  # régénère data/factures_propres.csv (retards au 31/10/2026)
python scripts/controle_powerbi.py    # affiche les valeurs que Power BI doit trouver
```
Garde la sortie de la 2e commande sous les yeux.

**Date de référence fixe.** Les retards de la démo sont calculés au **31/10/2026**, la date de l'export du fichier, et pas à la date du jour. Power BI, l'appli Streamlit, l'assistant et l'API affichent donc les mêmes chiffres tous les jours : **115 factures en retard pour 679 814,71 €**. Si ton rapport affiche encore un autre nombre (par exemple 149), c'est qu'il utilise un ancien CSV : **Accueil → Actualiser**.

## 1. Importer le CSV

1. Ouvre Power BI Desktop, puis **Rapport vide**.
2. **Accueil → Obtenir les données → Texte/CSV**, puis `data/factures_propres.csv`.
3. Dans l'aperçu, vérifie :
   - **Origine du fichier** = `65001 : Unicode (UTF-8)` (sinon « payée » s'affiche mal) ;
   - **Délimiteur** = `Point-virgule`.
4. Clique sur **Transformer les données** (et pas sur « Charger »).
5. Vérifie le type de chaque colonne (icône à gauche du nom) :

| Colonnes | Type |
|---|---|
| `date_facture`, `date_echeance`, `date_paiement` | Date |
| `montant_ht`, `tva`, `montant_ttc` | Nombre décimal |
| `annee`, `mois`, `jours_retard`, `est_en_retard`, `ordre_tranche` | Nombre entier |
| le reste | Texte |

   Si les montants deviennent du texte ou sont multipliés par 100 : **Fichier → Options → Paramètres régionaux → Français (France)**, puis recharge.
6. **Fermer et appliquer**. La table s'appelle `factures_propres` : garde ce nom, les mesures l'utilisent.

## 2. Ajouter la table Calendrier

1. **Modélisation → Nouvelle table**, colle le contenu de `calendrier.dax`, puis Entrée.
2. Clic droit sur `Calendrier` → **Marquer comme table de dates** → colonne `Date`.
3. Dans `Calendrier`, sélectionne la colonne `Mois` → **Outils de colonne → Trier par colonne → Année-Mois**. Sans ça, les mois s'affichent par ordre alphabétique (« août » avant « janv. »).
4. Vue **Modèle** (3e icône à gauche) : fais glisser `Calendrier[Date]` sur `factures_propres[date_facture]`. Tu obtiens une relation 1 → plusieurs.

**Pourquoi une table calendrier ?** Les fonctions de temps de DAX (mois précédent, cumul annuel) ont besoin d'une liste de jours continue, sans trou.

## 3. Créer les mesures

1. Sélectionne la table `factures_propres`, puis **Nouvelle mesure**.
2. Colle **une seule mesure** de `mesures.dax` (de `Nom =` jusqu'à la ligne vide). Recommence pour les 14.

   **Plus rapide :** vue **Requête DAX** (4e icône à gauche), colle tout `mesures_a_coller.dax`, exécute, puis **Mettre à jour le modèle avec les modifications** : les 14 mesures sont créées d'un coup.
3. Mets en forme les mesures (onglet **Outils de mesure**) :
   - montants : *Devise €*, 0 décimale ;
   - `Taux payées à l'heure` et `Part encours en retard` : *Pourcentage*, 1 décimale ;
   - `Délai moyen paiement (j)` : 1 décimale.
4. Range-les : sélectionne-les toutes, puis **Propriétés → Dossier d'affichage** = `Mesures`.

Côté données : sélectionne la colonne `tranche_retard`, puis **Trier par colonne → ordre_tranche**. Les tranches s'afficheront ensuite dans l'ordre (Non échue → > 90 j). Mets aussi **Ne pas résumer** sur `annee`, `mois` et `ordre_tranche`.

## 4. Appliquer le thème

**Affichage → Thèmes → Parcourir les thèmes**, puis `powerbi/theme_pme_copilot.json`.

Pour les graphiques à **une seule série** (CA par mois, top clients) : sélectionne le visuel, puis **Format → Colonnes/Barres → Couleur** = `#1F3A5F` (bleu marine, comme Streamlit).

## 5. Construire les 3 pages

En haut de chaque page : un titre et 3 segments (*slicers*) sur `Calendrier[Mois]`, `factures_propres[client]` et `factures_propres[statut]`. Pour que les segments agissent sur les 3 pages : **Affichage → Synchroniser les segments**.

### Page 1 : Synthèse
| Visuel | Champs |
|---|---|
| 5 cartes | `CA HT` · `Encours TTC` · `Nb factures en retard` · `Délai moyen paiement (j)` · `Taux payées à l'heure` |
| Histogramme groupé | Axe X : `Calendrier[Mois]` · Y : `CA HT` · info-bulle : `Évolution CA vs mois précédent` |
| Graphique en anneau ou barres | Légende : `statut` · Valeurs : `Nb factures` |

Pour le graphique des statuts : **Format → Couleurs** payée `#0CA30C`, en attente `#FAB219`, en retard `#D03B3B` (les mêmes que Streamlit).

### Page 2 : Retards
| Visuel | Champs |
|---|---|
| 3 cartes | `Montant en retard TTC` · `Retard plus de 90 j TTC` · `Part encours en retard` |
| Histogramme (balance âgée) | Axe X : `tranche_retard` · Y : `CA TTC` · filtre visuel : `statut` ≠ payée |
| Tableau | `client`, `Montant en retard TTC`, `Nb factures en retard`, trié par montant décroissant, filtre *N premiers* = 10 |

Couleurs de la balance âgée (de clair à foncé) : Non échue `#9AA7B8`, 1-30 j `#E48A85`, 31-60 j `#D35650`, 61-90 j `#AD2E2E`, > 90 j `#701818`.

### Page 3 : Clients
| Visuel | Champs |
|---|---|
| Barres horizontales | Axe Y : `client` · X : `CA HT` · filtre *N premiers* = 10 |
| Tableau | `client`, `CA HT`, `Nb factures`, `Encours TTC`, `Délai moyen paiement (j)`, `Taux payées à l'heure` |

Dans le tableau, ajoute une mise en forme conditionnelle sur `Taux payées à l'heure` (**barres de données**) : les mauvais payeurs sautent aux yeux.

## 6. Vérifier : la réconciliation

Sans aucun filtre actif, compare chaque carte avec la sortie de `python scripts/controle_powerbi.py`. **Tout doit être identique.** Si un chiffre diffère :
- **CA faux d'un facteur 100** : problème de paramètres régionaux (étape 1.5) ;
- **délai ou taux différent** : `date_paiement` n'est pas au type *Date* ;
- **le nombre de clients diffère** : normal s'il y a un filtre actif.

En entretien : « J'ai vérifié que Power BI et Python donnent les mêmes chiffres, mesure par mesure. » C'est exactement ce qu'on attend d'un data analyst.

## 7. Enregistrer

1. **Fichier → Enregistrer sous** → `powerbi/pme_copilot.pbix`.
2. Fais une capture de la page Synthèse et enregistre-la sous `docs/capture_powerbi.png`.
3. Pour mettre à jour plus tard : régénère le CSV (étape 0), puis **Accueil → Actualiser**.
