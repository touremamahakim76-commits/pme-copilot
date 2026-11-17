# Épisode 1 : « Le fichier Excel qui ment »

**Durée cible :** 3 min 30 · **Format :** écran partagé + visage en incrustation · **Brique :** 1 / 7

> Avant de tourner : `streamlit run app.py`, ouvrir `data/factures_btp_demo.csv` dans Excel, et préparer l'onglet du navigateur sur la page d'accueil de l'app (sans données chargées).

---

## 0:00 – 0:20 · Accroche

**À l'écran :** le fichier Excel brut, en zoomant sur la colonne `client`.

> « Voici le même client écrit de six façons différentes : Dupont BTP, DUPONT btp, Dpuont BTP… Pour un humain, c'est le même client. Pour un ordinateur, ce sont six clients différents. Et dans ce fichier, il y a 2 030 lignes comme ça. »

## 0:20 – 0:50 · Le problème

**À l'écran :** défiler dans Excel en pointant une date `4 mars 2025`, un montant `1 250,50 €`, un statut `PAID`, une case vide.

> « Une PME du BTP suit ses factures dans Excel. Plusieurs personnes saisissent, chacune à sa façon. Résultat : des doublons, trois formats de date, des montants en texte. Impossible de répondre à une question simple : combien d'argent nos clients nous doivent-ils ? »

Précise que **toutes les données sont inventées**, générées par un script.

## 0:50 – 2:20 · La démo

1. **(0:50)** Cliquer sur **« Charger les données de démo »**.
2. **(1:00)** Montrer le bandeau bleu et le **lire à voix haute** (voir le chiffre clé ci-dessous).
3. **(1:20)** Comparer les tableaux **Avant / Après** : la même facture `F2026-01541`, avec `22 juillet 2026` devenu `22/07/2026`, `0.2` devenu `20` et `Promogim vILLEURBANNE` devenu `Promogim Villeurbanne`.
4. **(1:40)** Ouvrir **« Détail »** pour montrer les fautes de frappe rattachées au bon client (`Matrin Construction` → `Martin Construction`).
5. **(1:55)** Descendre au **tableau de bord** : CA, factures en retard, délai de paiement. Survoler une barre du graphique.
6. **(2:10)** Cliquer sur **Télécharger** pour montrer que le fichier est prêt pour Power BI.

## Le chiffre clé (à dire tel quel)

> « Sur 2 030 lignes, il en reste **1 861 propres**. On a supprimé **130 doublons**, corrigé **3 237 dates** et **1 212 montants**, et ramené **131 écritures de clients à 30 vrais clients**. Et surtout : **149 factures sont en retard, soit 826 000 € à relancer.** »

*(Les chiffres du retard dépendent de la date du jour. Vérifie-les dans l'app juste avant de tourner.)*

## 2:20 – 3:05 · Ce que j'ai appris

Choisis 2 ou 3 points :

- **Séparer la logique de l'interface.** Tout le nettoyage est dans `src/cleaning.py`. Demain, la même fonction servira à une API, sans rien réécrire.
- **Le nettoyage, c'est des règles métier, pas de la magie.** Exemple : « une date de paiement prouve que la facture est payée », même si la colonne statut dit le contraire.
- **Les tests attrapent de vrais bugs.** Un test m'a montré qu'un nom de client fait uniquement d'espaces n'était pas traité comme vide. Aujourd'hui, 39 tests passent.
- **Un rapport qui compte tout.** Aucune ligne ne disparaît sans être comptée, et c'est ce qui crée la confiance.

**À l'écran :** un aperçu rapide de `cleaning.py`, puis le terminal avec `pytest` tout vert.

## 3:05 – 3:30 · Teaser brique 2

**À l'écran :** le fichier `factures_propres.csv` ouvert, puis le logo de Power BI.

> « Le fichier est propre. Dans le prochain épisode, je le branche sur Power BI pour construire un vrai tableau de bord de direction : qui paie en retard, quel mois est le plus risqué, et où est passée la trésorerie. Abonne-toi pour la suite. »

---

### Checklist de tournage
- [ ] Données de démo régénérées (`python scripts/generate_demo_data.py`)
- [ ] `pytest` tout vert, visible dans un terminal
- [ ] Zoom du navigateur à 110–125 % pour la lisibilité
- [ ] Notifications coupées
- [ ] Chiffres du retard vérifiés le jour du tournage
