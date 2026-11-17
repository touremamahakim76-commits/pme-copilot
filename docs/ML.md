# Fiche du modèle : retards de paiement et trésorerie (brique 3)

Cette fiche dit **ce que font les modèles, comment ils ont été testés, et quand il ne faut pas leur faire confiance.**

Pour reproduire tous les chiffres :

```powershell
python scripts/evaluer_modele.py       # modèle de retard
python scripts/evaluer_tresorerie.py   # prévision de trésorerie
pytest tests/test_ml.py tests/test_forecast.py
```

Les données sont 100 % fictives : 1 861 factures propres d'une PME du BTP, de mai 2025 à octobre 2026. La **date de situation** est le 31/10/2026, la dernière date connue du fichier. On ne prend pas « aujourd'hui », car on ne sait rien de ce qui s'est passé après l'export.

---

## 1. Prédire les retards de paiement

### La question

> « Le jour où j'émets cette facture, va-t-elle être payée en retard ? »

| Cible | Valeur |
|---|---|
| Payée au plus tard à l'échéance | 0 (à l'heure) |
| Payée après l'échéance | 1 (en retard) |
| Impayée et échéance dépassée | 1 (déjà en retard, quoi qu'il arrive) |
| Impayée et pas encore échue | inconnue : **c'est ce qu'on prédit** |

### Les variables, toutes connues le jour de l'émission

Code : [`src/features.py`](../src/features.py).

| Variable | Sens |
|---|---|
| Taux de retard passé du client | part de ses factures **déjà échues à cette date** qui ont été payées en retard |
| Retard moyen passé du client | en jours, **mesuré jusqu'à la date d'émission au maximum** |
| Part d'impayés en cours | part de ses factures échues encore impayées ce jour-là |
| Montant (log) | le log écrase les très gros chantiers |
| Délai accordé | 30, 45 ou 60 jours |
| TVA | 20 % pour le neuf, 10 % ou 5,5 % pour la rénovation |

**Absence de fuite de données.** Une variable n'a le droit d'utiliser que ce qu'on savait le jour de l'émission. Deux exemples :
- une facture payée le 20/02 n'est pas encore payée si on la regarde depuis le 15/02 ;
- un client sans historique reçoit un risque neutre de 50 %.

Le test `test_pas_de_fuite_changer_le_futur_ne_change_pas_le_passe` le prouve. Il modifie tous les paiements et les montants après une date, et vérifie que les variables des factures plus anciennes ne bougent pas.

### La méthode de test

- **Découpage dans le temps.** On apprend sur les 60 % de factures les plus anciennes (1 047 factures, avant le 12/03/2026) et on teste sur les plus récentes (704 factures, dont 59 % en retard). On ne mélange jamais au hasard : en vrai, on apprend du passé pour prédire l'avenir.
- **Seuil de décision.** Il est choisi sur les 25 % les plus récents de l'entraînement (validation), **jamais sur le test**.
- **30 cas de référence** figés dans [`data/cas_reference.csv`](../data/cas_reference.csv) : 10 « évident · retard », 10 « évident · à l'heure » et 10 « ambigu ». Tout modèle doit réussir les 20 cas évidents, et un test bloque toute régression.

### Résultats sur la période de test

| Version | Exactitude | Précision | Rappel | AUC | Brier ↓ | Cas de référence |
|---|---|---|---|---|---|---|
| V0 · toujours « en retard » | 58,5 % | 58,5 % | 100 % | 0,50 | 0,415 | — |
| **V1 · règle métier** (risque = taux de retard passé, seuil 50 %) | **77,1 %** | 80,7 % | 80,1 % | 0,82 | **0,164** | 28 / 30 |
| V2 · régression logistique (6 variables, seuil 0,6) | 75,7 % | 78,6 % | 80,3 % | 0,82 | 0,177 | 28 / 30 |

*AUC : capacité à classer un retard au-dessus d'un non-retard (0,5 = hasard). Brier : erreur sur les probabilités (plus bas = mieux).*

Poids de la V2, sur des variables mises à la même échelle :

| Variable | Poids |
|---|---|
| Taux de retard passé | +0,67 |
| Retard moyen passé | +0,61 |
| Part d'impayés en cours | +0,34 |
| Délai accordé | +0,18 |
| Montant | −0,05 |
| TVA | −0,02 |

Le montant et la TVA ne servent quasiment à rien : seul le passé du client compte.

### Décision : en production, c'est la V1

La V2 ne bat pas la règle simple, et ses probabilités sont un peu moins justes (Brier 0,177 contre 0,164). **On ne met pas en production un modèle plus complexe qui ne fait pas mieux.** La V1 est aussi plus facile à expliquer : « Ce client a payé en retard 85 % de ses 40 factures passées. »

Pourquoi ? Dans ces données de démo, le retard dépend presque uniquement des habitudes du client. La V1 capte déjà l'essentiel, et il ne reste rien d'autre à apprendre.

### Ce qu'on a appris en chemin : la dérive des variables

La première V2 utilisait aussi le **nombre de factures passées du client** et le **mois d'émission**. Elle faisait 73,3 % d'exactitude, 4 points de moins.
- Le nombre de factures ne fait qu'augmenter avec le temps. Le modèle confondait « client ancien » et « période récente ».
- L'entraînement couvre mai à février et le test mars à octobre. Le modèle n'avait jamais vu les mois du test.

Une fois ces deux variables retirées, la V2 rejoint la V1. **Une variable qui dérive avec le temps rend un modèle bon à l'entraînement et mauvais en production.**

### Les erreurs de la V2 sur les cas de référence

Elle se trompe sur 2 cas ambigus sur 10 : F2026-01545 (Cabinet Dentaire Morel) et F2026-01608 (SARL Moreau & Fils). Ce sont des clients « moyens », en retard environ une fois sur deux. Pour eux, aucun modèle ne peut être sûr, et c'est normal.

---

## 2. Prévoir la trésorerie

### La question

> « Combien d'argent va rentrer chaque semaine, pendant 12 semaines, grâce aux factures déjà émises ? »

Code : [`src/forecast.py`](../src/forecast.py). Les factures pas encore émises ne sont pas prévues.

### Les trois méthodes

| Version | Idée |
|---|---|
| V0 · à l'échéance | chaque facture est payée à la date prévue (une facture déjà échue est attendue tout de suite) |
| V1 · retard moyen | échéance + retard moyen habituel du client |
| **V2 · probabiliste** | on regarde les factures passées du client qui étaient **encore impayées au même stade de retard**, et on répartit le montant selon ce qui leur est arrivé ensuite (dont « jamais payée ») |

Exemple pour la V2 : une facture est en retard de 15 jours. Parmi les factures passées de ce client encore impayées à J+15, un tiers a été payé la semaine suivante, un tiers deux semaines plus tard, et un tiers jamais. On prévoit donc 1/3 du montant en semaine 1, 1/3 en semaine 3, et le dernier tiers n'entre pas dans la prévision. Une facture échue depuis plus de 90 jours et toujours impayée compte comme « jamais payée ».

### Backtest : se replacer dans le passé

On se replace à 11 dates, toutes les 4 semaines du 28/10/2025 au 04/08/2026. À chaque date, on prévoit les 12 semaines suivantes **avec ce qu'on savait ce jour-là**, puis on compare avec ce qui est vraiment rentré.

| Méthode | Erreur sur 4 semaines | Erreur sur 12 semaines | Erreur moyenne par semaine |
|---|---|---|---|
| V0 · à l'échéance | 93,6 % | 31 % | 62 091 € |
| V1 · retard moyen | 47,6 % | 29 % | 47 108 € |
| **V2 · probabiliste** | **5,9 %** | **2,4 %** | **20 157 €** |

*Pour comparer : il rentre environ 69 000 € par semaine.*

### Décision : en production, c'est la V2

V0 et V1 supposent que tout l'encours finira par rentrer, y compris les 274 k€ de litiges échus depuis plus de 90 jours. La V2 a appris de l'historique que cet argent-là ne rentre pas.

Au 31/10/2026, elle prévoit **887 k€ sur 12 semaines**, pour 1,28 M€ d'encours. **Se fier aux échéances ferait attendre 391 k€ de trop.**

---

## 3. Limites : quand ne pas faire confiance

- **Données fictives.** Les retards ne dépendent que du profil du client. Sur de vraies données, d'autres causes existent (taille du chantier, mairies et circuit administratif, saisonnalité) : il faudra réévaluer la V2, qui pourrait alors battre la V1.
- **Nouveaux clients.** Sans historique, le risque est fixé à 50 % (« on ne sait pas »). La trésorerie utilise alors l'historique de toute l'entreprise.
- **Risque à 100 %.** C'est un taux passé, pas une certitude. Un client toujours en retard peut payer à l'heure une fois.
- **Historique court.** La prévision a besoin d'environ 9 mois de données pour être testée. En dessous, l'application l'indique.
- **Biais de l'historique récent.** Les factures récentes encore impayées ne sont pas encore comptées dans les délais connus, ce qui rend la prévision légèrement optimiste. Le backtest mesure cet effet : il est inclus dans les 2,4 %.
- **Hors champ.** Les factures futures, les acomptes et les paiements partiels ne sont pas modélisés.

## 4. Pourquoi ces choix techniques

- **Régression logistique plutôt que forêt aléatoire ou boosting.** Avec un millier de factures, un modèle plus complexe surapprend. Chaque poids est lisible, et l'assistant IA (brique 4) pourra l'expliquer.
- **Comparer à plus simple que soi.** Chaque modèle est confronté à une référence naïve (V0) et à une règle métier (V1). Ici, la règle gagne pour le retard, et la méthode fine gagne pour la trésorerie.
- **Tout est testé.** On a 19 tests ML : cible, absence de fuite, découpage, métriques, cas de référence, répartition par semaine et backtest.
