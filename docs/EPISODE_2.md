# Épisode 2 : « Qui nous doit de l'argent, et depuis quand ? »

**Durée cible :** 3 min 30 · **Format :** écran partagé + visage en incrustation · **Brique :** 2 / 7

> Avant de tourner :
> - `python -m src.export`, puis `python scripts/controle_powerbi.py` (note les chiffres) ;
> - `streamlit run app.py`, ouvert sur `http://localhost:8501/?demo=1` ;
> - Power BI Desktop ouvert sur `powerbi/pme_copilot.pbix`, page Synthèse.

---

## 0:00 – 0:20 · Accroche

**À l'écran :** la carte « Dont retard > 90 jours » dans Streamlit.

> « Cette PME a 274 000 € de factures impayées depuis plus de trois mois. Plus une facture vieillit, moins on a de chances d'être payé. Aujourd'hui, je construis le tableau de bord qui le montre en un coup d'œil. »

## 0:20 – 0:45 · Rappel et problème

> « Dans l'épisode 1, j'ai nettoyé 2 030 factures sales. Maintenant, il faut répondre aux questions d'un dirigeant : combien on attend, qui paie en retard, et à qui on téléphone en premier ? »

## 0:45 – 1:50 · Démo Streamlit

1. **(0:45)** Onglet **Vue d'ensemble** : 8,36 M€ de CA, 1,28 M€ d'encours, **seulement 43 % des factures payées à l'heure**.
2. **(1:00)** Onglet **Retards**, avec la **balance âgée**. Explique les tranches : « 0 à 30 jours, c'est un oubli ; plus de 90 jours, c'est un risque d'impayé. »
3. **(1:20)** **Clients à relancer** : Bâtir Lyon Est doit 175 000 € en retard, avec des retards jusqu'à 437 jours.
4. **(1:35)** Dans la barre latérale, filtre sur **Bâtir Lyon Est** : tout se recalcule. Puis onglet **Clients** : il ne paie que **1,6 % de ses factures à l'heure**.

## 1:50 – 2:40 · Démo Power BI

1. **(1:50)** Ouvrir le `.pbix` et montrer les 3 pages : Synthèse, Retards, Clients.
2. **(2:05)** Montrer une mesure DAX, par exemple `Taux payées à l'heure` : « Une variable pour les factures payées, une pour celles payées à l'heure, et je divise. »
3. **(2:20)** **La réconciliation**, le moment clé : terminal à gauche (`controle_powerbi.py`), Power BI à droite. « Mêmes chiffres, au centime près. Python calcule, Power BI affiche. »

## Le chiffre clé (à dire tel quel)

> « Sur 1,28 million d'euros d'encours, **680 000 € sont déjà en retard**, dont **274 000 € depuis plus de 90 jours**. Et **seulement 43 % des factures sont payées à l'heure**. »

*(La démo est calculée au 31/10/2026, date fixe : `controle_powerbi.py` et Power BI affichent ces chiffres tous les jours.)*

## 2:40 – 3:10 · Ce que j'ai appris

Choisis 2 ou 3 points :

- **Une seule source de vérité.** Les règles (« en retard », les tranches) sont écrites une fois en Python et testées. Power BI ne fait que les afficher.
- **La réconciliation.** Avant de montrer un chiffre à un dirigeant, je prouve que deux outils différents donnent le même résultat.
- **Le DAX et la table calendrier.** Sans table de dates continue, pas de « mois précédent » ni de « cumul annuel ».
- **Tester les limites.** 30 jours, c'est quelle tranche ? Mes tests vérifient 30, 31, 90 et 91 jours.
- **Les couleurs se vérifient.** Mon validateur de palette a refusé un rose trop pâle, illisible sur fond blanc.

## 3:10 – 3:30 · Teaser brique 3

**À l'écran :** la liste des factures **non échues** (451 000 €).

> « Toutes ces factures ne sont pas encore en retard. Mais lesquelles vont le devenir ? Dans le prochain épisode, j'entraîne un modèle de machine learning pour le prédire avant que ça arrive. »

---

### Checklist de tournage
- [ ] Les chiffres du script de contrôle sont identiques aux cartes Power BI
- [ ] `pytest` tout vert (53 tests), visible dans un terminal
- [ ] Zoom du navigateur à 110–125 %, notifications coupées
- [ ] Aucun filtre actif au début de la démo
