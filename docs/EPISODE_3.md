# Épisode 3 : « Mon modèle de machine learning a perdu… et c'est une bonne nouvelle »

**Durée cible :** 4 min · **Format :** écran partagé + visage en incrustation · **Brique :** 3 / 7

> Avant de tourner :
> - `python scripts/evaluer_modele.py` et `python scripts/evaluer_tresorerie.py` (garde les deux terminaux ouverts) ;
> - `streamlit run app.py`, ouvert sur `http://localhost:8501/?demo=1`, onglet **🔮 Prédictions** ;
> - `docs/ML.md` ouvert dans un onglet.
>
> Les chiffres de cette brique sont fixes : ils sont calculés au 31/10/2026, la dernière date du fichier, et ne changent pas avec le jour du tournage.

---

## 0:00 – 0:20 · Accroche

**À l'écran :** la carte « Écart avec les échéances : 391 k€ ».

> « Si cette PME croyait les dates d'échéance de ses factures, elle attendrait 391 000 € qui ne rentreront pas dans les trois prochains mois. Aujourd'hui, je prédis ce qui va vraiment rentrer, et quelles factures vont être payées en retard. »

## 0:20 – 0:50 · La règle d'or : pas de triche

**À l'écran :** `src/features.py`, la docstring « AUCUNE FUITE DE DONNÉES ».

> « Le piège classique du machine learning, c'est d'utiliser des informations qu'on n'avait pas au moment de la décision. Mon modèle ne voit que le passé connu le jour de l'émission. J'ai même un test qui modifie tout le futur et qui vérifie que les prédictions du passé ne bougent pas. »

Montre `test_pas_de_fuite_changer_le_futur_ne_change_pas_le_passe` dans `tests/test_ml.py`.

## 0:50 – 1:50 · Le retard : la règle simple gagne

**À l'écran :** terminal `evaluer_modele.py`, le tableau V0 / V1 / V2.

1. **(0:50)** « Je compare toujours à plus simple que moi. V0 dit toujours "en retard" : 58 %. V1 est une règle métier, le taux de retard passé du client : 77 %. V2 est une régression logistique avec 6 variables : 75,7 %. »
2. **(1:15)** « Ma V2 perd. Au début elle faisait 73 %. J'ai découvert que deux variables dérivaient avec le temps, le nombre de factures et le mois. Je les ai retirées, elle remonte, mais elle ne bat toujours pas la règle. »
3. **(1:35)** **Les 30 cas de référence** : « 20 cas évidents, réussis à 100 %, et 10 cas ambigus où le modèle hésite, comme un humain. »

> « Donc en production, je garde la règle simple. Un modèle plus complexe qui ne fait pas mieux, c'est juste plus de risques. »

## 1:50 – 2:50 · La trésorerie : la méthode fine gagne

**À l'écran :** Streamlit, onglet **Prédictions**, graphique des 12 semaines.

1. **(1:50)** « 440 000 € attendus sous 4 semaines, 887 000 € sous 12, sur 1,28 million d'encours. »
2. **(2:05)** Ouvre **« Est-ce fiable ? »** : « Je me suis replacé à 11 dates passées et j'ai prévu avec ce que je savais ce jour-là. En me fiant aux échéances, je me trompe de 31 %. Avec ma méthode probabiliste, de 2,4 %. »
3. **(2:30)** « Pourquoi ? Elle a appris que certaines factures très en retard ne seront jamais payées. Les autres méthodes comptent dessus. »

## 2:50 – 3:30 · Agir avant l'échéance

**À l'écran :** tableau « Factures pas encore échues : risque de retard ».

> « 57 factures ne sont pas encore échues mais ont un risque élevé de retard : 291 000 €. Chacune a son explication en français : "En retard sur 100 % de ses 40 factures passées". On peut relancer avant l'échéance au lieu d'attendre le retard. »

## 3:30 – 4:00 · Conclusion

> « Ce que je retiens : on compare toujours à plus simple que soi, et on choisit le modèle d'après les tests, pas d'après ses préférences. Ici, la règle simple gagne pour les retards, la méthode fine pour la trésorerie. Prochain épisode : un assistant IA qui explique tout ça en français, sans jamais inventer un chiffre. »

## Le chiffre clé (à dire tel quel)

> « Prévision de trésorerie testée sur le passé : **2,4 % d'erreur à 12 semaines**, contre **31 %** en se fiant aux échéances. »

## Phrases « À retenir »

- Un modèle ne doit utiliser que ce qu'on savait au moment de la décision, sinon il triche.
- Mon modèle complexe ne bat pas la règle simple, donc je garde la règle simple.
- Pour la trésorerie, la méthode fine gagne parce qu'elle sait que certaines factures ne seront jamais payées.
