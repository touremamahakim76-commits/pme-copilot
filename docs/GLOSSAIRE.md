# Glossaire de PME Copilot

Les mots du tableau de bord, expliqués simplement. L'assistant s'en sert pour répondre aux questions « c'est quoi ? », « pourquoi ? » et « comment ? ».

## Chiffre d'affaires HT et TTC

Le chiffre d'affaires HT (hors taxes) est la somme des montants facturés, sans la TVA. C'est ce que gagne vraiment l'entreprise. Le TTC (toutes taxes comprises) ajoute la TVA : c'est ce que le client paie, et donc ce qui arrive sur le compte en banque. On parle de CA en HT, et d'encours ou de trésorerie en TTC.

## Encours client

L'encours est l'argent que les clients doivent encore : la somme TTC des factures pas encore payées, qu'elles soient en attente (pas encore échues) ou en retard. Un encours élevé n'est pas forcément grave s'il est surtout « en attente ». Il devient risqué quand une grande partie est en retard.

## Échéance

La date limite de paiement écrite sur la facture. Dans le BTP, elle est souvent à 30, 45 ou 60 jours après la date de facture. Si l'échéance n'est pas indiquée dans le fichier, PME Copilot prend la date de facture + 30 jours.

## Facture en retard

Une facture non payée dont l'échéance est dépassée. Le nombre de jours de retard se compte depuis l'échéance. Une facture payée après son échéance a été « payée en retard », même si elle est soldée aujourd'hui.

## Balance âgée

Le tableau qui range les factures impayées par ancienneté du retard : non échue, 1 à 30 jours, 31 à 60 jours, 61 à 90 jours, plus de 90 jours. C'est le tableau préféré des directeurs financiers. Plus une facture vieillit, plus le risque de ne jamais être payé augmente. Au-delà de 90 jours, on parle de risque d'impayé élevé ou de litige probable.

## Taux de paiement à l'heure

La part des factures payées au plus tard à leur échéance, parmi les factures payées. Un taux de 43 % veut dire que plus de la moitié des factures sont payées en retard.

## Délai moyen de paiement

Le nombre moyen de jours entre la date de facture et la date de paiement, sur les factures payées. Il ressemble au DSO (Days Sales Outstanding) des comptables.

## Clients à relancer en priorité

Les clients qui doivent le plus d'argent EN RETARD (montant TTC). On les classe par montant dû, car relancer d'abord les plus grosses sommes rapporte le plus de trésorerie pour le même effort. Le retard maximum aide à choisir le ton de la relance : un rappel amical pour 10 jours, une mise en demeure au-delà de 90 jours.

## Risque de retard d'une facture

La probabilité qu'une facture pas encore échue soit payée en retard. PME Copilot utilise la règle métier V1 : le risque est égal à la part des factures passées du client qui ont été payées en retard. Exemple : un client en retard sur 85 % de ses 40 factures passées a un risque de 85 %. Un nouveau client sans historique a un risque neutre de 50 %. Au-delà de 70 %, le risque est « élevé » ; entre 40 % et 70 %, « moyen » ; en dessous, « faible ».

## Pourquoi la règle simple V1 et pas le modèle V2 pour les retards

Pour prédire les retards, la régression logistique (modèle V2, 6 variables) a été testée contre la règle simple V1 (taux de retard passé du client). Sur la période de test, la règle fait 77,1 % de bonnes réponses, le modèle 75,7 %. Le modèle plus complexe n'est donc pas utilisé : il ne fait pas mieux, il est moins facile à expliquer, et ses probabilités sont un peu moins justes. Dans ces données, le retard dépend surtout des habitudes du client, et la règle simple le capte déjà.

## Pourquoi relancer avant l'échéance

Si une facture a un risque de retard élevé, on peut appeler le client quelques jours AVANT l'échéance pour vérifier qu'elle est bien reçue et validée. C'est souvent plus efficace qu'une relance après coup, et ça améliore la trésorerie sans abîmer la relation client.

## Prévision de trésorerie

Le montant TTC que l'entreprise peut s'attendre à encaisser chaque semaine pendant les 12 prochaines semaines, grâce aux factures déjà émises. PME Copilot utilise une méthode probabiliste (V2) : pour chaque facture, il regarde comment le client a payé ses factures passées qui avaient le même retard, et répartit le montant sur les semaines. Testée sur le passé, elle se trompe de 2,4 % sur le total à 12 semaines, contre 31 % si on se fie aux dates d'échéance.

## Litige ou facture jamais payée

Une facture échue depuis plus de 90 jours et toujours impayée est considérée comme probablement perdue. La prévision de trésorerie ne compte pas sur cet argent. C'est la principale raison pour laquelle se fier aux échéances surestime la trésorerie.

## Date de situation

La dernière date connue dans le fichier importé (par exemple le 31/10/2026). Les prédictions sont calculées à cette date, et pas à la date du jour, car on ne sait rien de ce qui s'est passé après l'export du fichier.

## Nettoyage des données

Avant tout calcul, PME Copilot nettoie le fichier : dates mises au même format, montants convertis en nombres, noms de clients unifiés (casse, accents, fautes de frappe), doublons supprimés, statuts corrigés d'après les dates. Aucune ligne ne disparaît sans être comptée dans le rapport de nettoyage.

## Fuite de données

Une erreur classique en machine learning : utiliser pour prédire une information qu'on ne connaissait pas encore au moment de la décision (par exemple la date de paiement de la facture elle-même). Le modèle paraît excellent en test, puis s'effondre en production. PME Copilot ne calcule l'historique d'un client qu'avec ce qui était connu le jour de l'émission de la facture, et un test le vérifie.

## Comment répond l'assistant

L'assistant ne calcule jamais un chiffre lui-même. Il comprend la question, appelle les fonctions de calcul du tableau de bord, puis reformule leurs résultats. Si un modèle de langage est utilisé pour reformuler, un garde-fou vérifie que chaque nombre de la réponse vient bien des calculs ; sinon, la réponse est remplacée par la version sans IA. Toutes les données de la démo sont fictives.
