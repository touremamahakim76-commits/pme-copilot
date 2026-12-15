# PME Copilot expliqué simplement

Ce document sert à **présenter le projet à l'oral** : entretien, soutenance ou vidéo. Pour chaque brique, vous trouverez ce qui a été fait, pourquoi ce choix, un exemple chiffré, la phrase à dire, et deux questions qu'un recruteur pourrait poser.

> **Le projet en une phrase :** une PME dépose son fichier de factures, l'outil le nettoie, affiche un tableau de bord, prévoit les retards et la trésorerie, répond aux questions en français et prépare les relances. Tout est gratuit, sans clé API, avec des données fictives.

**La démo** est une PME du BTP fictive : 1 861 factures, 31 clients, 8 357 364,03 € de chiffre d'affaires HT, 1 277 851,18 € encore à encaisser, 115 factures en retard (679 814,71 €).

*La démo utilise une **date de référence fixe : le 31/10/2026**, date de l'export du fichier. L'appli, Power BI, l'assistant, l'API, les scripts et les tests affichent donc exactement les mêmes chiffres, quel que soit le jour. Seul un fichier importé par l'utilisateur est calculé à la date du jour.*

---

## Brique 1 : Nettoyer le fichier et faire un premier tableau de bord

**Ce qui a été fait.** Un fichier Excel de 2 030 lignes volontairement « sales » est nettoyé automatiquement. L'outil uniformise les dates écrites de 3 façons, convertit les montants en texte en nombres, réunit sous un même nom les clients écrits de 10 manières, supprime les doublons et corrige les statuts. Un rapport compte chaque correction.

**Pourquoi ce choix.**
- **Nettoyer avant de calculer** : un tableau de bord sur des données sales donne de faux chiffres. Par exemple, « Dupont BTP » et « DUPONT btp » seraient comptés comme deux clients.
- **La logique dans `src/cleaning.py`, séparée de l'interface** : les mêmes fonctions servent ensuite à l'appli, à l'API, aux scripts et à l'assistant, sans rien réécrire.
- **Un rapport qui compte tout** : aucune ligne ne disparaît en silence. Le client peut vérifier ce qui a été changé.

**Exemple concret.** 2 030 lignes deviennent 1 861 lignes propres : 130 doublons supprimés, 3 237 dates et 1 212 montants corrigés, 131 écritures de clients ramenées à 30 clients.

**La phrase à dire.** « Avant de faire de la data, j'ai rendu les données fiables : chaque correction est comptée, rien ne disparaît sans trace. »

**Questions du recruteur.**
1. *Comment reconnaissez-vous un client mal écrit ?* Je compare d'abord les noms sans majuscules, sans accents et sans espaces en trop. Pour les fautes de frappe, je mesure la ressemblance entre deux noms avec `difflib` : à partir de 88 % de ressemblance, c'est le même client.
2. *Pourquoi avoir supprimé des lignes ?* Seulement les doublons (même numéro de facture, en gardant la version la plus complète) et les lignes sans date ni montant lisible. Elles sont toutes comptées dans le rapport, et un test vérifie qu'aucune ligne ne se perd.

---

## Brique 2 : Tableau de bord Streamlit et Power BI

**Ce qui a été fait.** Une appli web en onglets (vue d'ensemble, retards, clients…) avec des filtres. Elle montre une **balance âgée** (les impayés rangés par ancienneté) et la liste des clients à relancer. Un rapport **Power BI** en 3 pages, avec 14 mesures DAX, affiche les mêmes chiffres.

**Pourquoi ce choix.**
- **Streamlit** : gratuit, écrit en Python, en ligne en quelques minutes. Idéal pour une démo.
- **Power BI en plus** : c'est l'outil que les entreprises utilisent vraiment, donc je montre que je sais m'en servir.
- **Python calcule, Power BI affiche** : les règles métier (« en retard », « plus de 90 jours ») sont écrites une seule fois en Python et testées. Un script vérifie que Power BI trouve les mêmes chiffres au centime.

**Exemple concret.** Encours de 1,28 M€, dont 679 815 € en retard et 273 966 € depuis plus de 90 jours. Seulement 43 % des factures sont payées à l'heure. Le premier client à relancer est Bâtir Lyon Est, qui doit 175 423 € en retard.

**La phrase à dire.** « J'ai fait le même tableau de bord en Python et en Power BI, et j'ai prouvé qu'ils donnent les mêmes chiffres au centime près. »

**Questions du recruteur.**
1. *C'est quoi une balance âgée ?* Le tableau des factures impayées par ancienneté du retard : 1-30 jours, 31-60, 61-90, plus de 90. Plus une facture vieillit, plus le risque de ne jamais être payé grandit.
2. *Pourquoi ne pas tout faire en Power BI ?* Parce que Power BI se partage mal sans compte professionnel, et que je veux une seule source de vérité testée. Python fait les calculs une fois, puis Streamlit, Power BI et l'API les réutilisent.

---

## Brique 3 : Prédire les retards et la trésorerie (machine learning)

**Ce qui a été fait.**
- **Retards** : prédire si une facture pas encore échue sera payée en retard. J'ai comparé trois versions : V0 (dire toujours « retard »), V1 (le taux de retard passé du client) et V2 (une régression logistique à 6 variables).
- **Trésorerie** : prévoir semaine par semaine l'argent qui va rentrer pendant 12 semaines, avec un **backtest**, c'est-à-dire une vérification sur des dates passées.
- **30 cas de référence** figés, pour détecter toute régression.

**Pourquoi ce choix.**
- **Comparer à plus simple que soi** : un modèle complexe ne sert que s'il bat une règle simple.
- **Pas de fuite de données** : le modèle n'utilise que ce qu'on savait le jour de la facture. Un test modifie l'avenir et vérifie que le passé ne bouge pas.
- **Découpage dans le temps** : on apprend sur le passé et on teste sur l'avenir, jamais au hasard.
- **Régression logistique plutôt qu'un modèle plus complexe** : avec un millier de factures, c'est robuste, et chaque poids s'explique.

**Exemple concret.**
- Retards : la règle V1 fait 77,1 % de bonnes réponses, la V2 75,7 %. **On garde donc la règle simple.**
- Trésorerie : la méthode probabiliste V2 se trompe de **2,4 %** sur 12 semaines, contre 31 % si on se fie aux dates d'échéance. Elle annonce 887 186 € sur 12 semaines, et non 1,28 M€, parce qu'elle a appris que certaines factures très en retard ne seront jamais payées.

**La phrase à dire.** « Mon modèle complexe n'a pas battu la règle simple, donc j'ai gardé la règle. Pour la trésorerie, c'est la méthode fine qui gagne, et je l'ai prouvé sur le passé. »

**Questions du recruteur.**
1. *Qu'est-ce qu'une fuite de données ?* Utiliser pour prédire une information qu'on n'avait pas encore, comme la date de paiement de la facture elle-même. Le modèle paraît excellent en test puis s'effondre en vrai. Ici, l'historique d'un client est calculé uniquement avec ce qui était connu le jour de l'émission.
2. *Pourquoi la V2 a-t-elle perdu ?* Dans ces données, le retard dépend presque uniquement des habitudes du client, et la règle V1 capte déjà cela. J'ai aussi trouvé deux variables qui dérivaient avec le temps (le nombre de factures et le mois) : les retirer a fait gagner 4 points à la V2, mais pas assez pour battre V1.

---

## Brique 4 : L'assistant qui répond en français

**Ce qui a été fait.** Un assistant qui répond à « Combien me doit Dupont BTP ? » ou « C'est quoi la balance âgée ? », en trois étapes :
1. **Comprendre** la question (intention, client, numéro de facture) avec des règles simples.
2. **Calculer** en appelant la bonne fonction du tableau de bord, et **chercher** l'explication dans la documentation (RAG).
3. **Reformuler** avec un modèle de langage **local** (Ollama, qwen2.5:3b). Un **garde-fou** rejette toute réponse qui contient un chiffre inventé.

**Pourquoi ce choix.**
- **Un modèle local plutôt qu'une API** comme ChatGPT : c'est gratuit, sans clé API, et les données ne quittent pas l'ordinateur. Pour des factures d'entreprise, la confidentialité compte.
- **L'IA ne calcule jamais** : les modèles de langage se trompent souvent en calcul. Ici, les chiffres viennent du code testé, et l'IA ne fait que les mettre en phrases.
- **Un garde-fou sur les chiffres** : chaque nombre de la réponse doit exister dans les calculs. Sinon, la réponse est rejetée et on affiche la version sans IA.
- **Un mode « sans IA »** : l'assistant marche partout, même en ligne où il n'y a pas de modèle.
- **Un RAG avec TF-IDF** plutôt que des « embeddings » : c'est gratuit, instantané, sans modèle à télécharger, et suffisant pour une petite documentation.

**Exemple concret.** « Combien me doit Dupont BTP ? » → « Dupont BTP vous doit 104 426 € TTC, dont 55 302 € déjà en retard. » Pendant les tests, le modèle a inventé « 720 628 » : le garde-fou l'a rejeté, et c'est la réponse sans IA qui s'est affichée. Sur 30 questions de référence, l'assistant répond juste à **30 sur 30**, avec ou sans IA.

**La phrase à dire.** « Mon IA ne calcule rien : le code calcule, l'IA explique, et un garde-fou rejette toute réponse qui contient un chiffre inventé. »

**Questions du recruteur.**
1. *Comment empêchez-vous l'IA d'halluciner ?* De trois façons. Le modèle ne reçoit que la réponse déjà juste, à reformuler. Le garde-fou compare chaque nombre de sa réponse aux nombres calculés. Et si un seul nombre diffère, ou s'il est écrit en lettres, la réponse est remplacée par la version sans IA.
2. *C'est quoi le RAG ?* « Retrieval-Augmented Generation » : avant de répondre, on cherche les bons passages dans sa propre documentation (un glossaire métier, la fiche du modèle), puis on répond à partir d'eux en citant la source.

---

## Brique 5 : Automatiser les relances et le rapport

**Ce qui a été fait.**
- `scripts/relances.py` écrit **un brouillon d'e-mail par client en retard**. Le ton s'adapte : rappel amical jusqu'à 30 jours, relance jusqu'à 90 jours, dernière relance avant mise en demeure au-delà.
- `scripts/rapport_hebdo.py` produit le **rapport de la semaine** : factures émises, paiements reçus, encours, clients à relancer.
- Une **alerte Telegram** est possible, mais désactivée par défaut.
- Un **workflow GitHub Actions** lance le rapport chaque lundi.

**Pourquoi ce choix.**
- **Des brouillons, pas des envois** : on n'envoie jamais un e-mail de recouvrement sans relecture humaine, car une erreur abîmerait la relation client.
- **Telegram désactivé par défaut** : rien ne part sans configuration volontaire, et la clé reste dans un fichier `.env` qui n'est jamais envoyé sur GitHub.
- **GitHub Actions** : c'est gratuit, il n'y a pas de serveur à gérer, et l'exécution se fait aussi sur les données de démo pour prouver que ça marche.

**Exemple concret.** Au 31/10/2026, 21 brouillons sont générés. Bâtir Lyon Est reçoit une « dernière relance avant mise en demeure » pour 18 factures, soit 175 423 € TTC, la plus ancienne ayant 437 jours de retard.

**La phrase à dire.** « L'outil prépare les relances avec le bon ton selon l'ancienneté du retard, mais c'est toujours un humain qui valide l'envoi. »

**Questions du recruteur.**
1. *Pourquoi ne pas envoyer automatiquement ?* Parce qu'un client a peut-être déjà payé, ou qu'un litige est en cours. L'automatisation fait 90 % du travail, et l'humain garde la décision.
2. *Où est stockée la clé Telegram ?* Dans un fichier `.env` ignoré par Git, ou dans les Secrets de GitHub. Le dépôt ne contient qu'un `.env.example` vide.

---

## Brique 6 : API, Docker et mise en ligne

**Ce qui a été fait.**
- Une **API FastAPI** avec `/health`, `/kpis`, `/retards` et `/assistant`, et une documentation automatique sur `/docs`.
- Un **Dockerfile** et un **docker-compose**, avec Ollama en option.
- La mise en ligne gratuite sur **Streamlit Community Cloud**, expliquée pas à pas.
- Le code est publié sur GitHub.

**Pourquoi ce choix.**
- **Une API** : un autre logiciel (ERP, appli mobile) peut récupérer les chiffres sans passer par l'interface. Elle réutilise exactement les mêmes fonctions.
- **Docker** : « ça marche sur ma machine » devient « ça marche partout ».
- **Streamlit Cloud** : c'est gratuit, et chaque `git push` met l'appli à jour. Sans carte graphique en ligne, l'assistant passe tout seul en **version légère, sans IA**, et sans erreur.

**Exemple concret.** `GET /kpis` renvoie `{"nb_factures": 1861, "nb_clients": 31, "ca_total_ht": 8357364.03, "encours_ttc": 1277851.18, …}`, les mêmes chiffres que l'appli. Un test le vérifie.

**La phrase à dire.** « Toute la logique est dans des fonctions testées. Je l'ai exposée en appli web, en API et en conteneur Docker, sans rien réécrire. »

**Questions du recruteur.**
1. *Que se passe-t-il en ligne sans modèle d'IA ?* L'appli vérifie si le modèle répond. Sinon, elle affiche « Version légère : réponses sans IA » et donne les réponses calculées. Les chiffres sont identiques, seule la formulation change.
2. *Pourquoi FastAPI ?* C'est rapide, la validation des entrées est automatique (une question vide est refusée), et la documentation interactive est générée toute seule.

---

## Brique 7 : Calculer le gain

**Ce qui a été fait.** Un onglet « Gain » : on saisit les heures passées chaque mois sur les factures et le coût horaire, et l'outil estime les heures et les euros économisés. Il ajoute un gain de trésorerie, car des relances plus rapides laissent moins d'argent à financer. **Toutes les hypothèses sont affichées et modifiables.**

**Pourquoi ce choix.**
- **Parler le langage du dirigeant** : il ne veut pas un « modèle », il veut savoir combien il gagne.
- **Des hypothèses visibles** : un chiffre de gain sans hypothèses n'est pas crédible. Ici, le dirigeant peut mettre ses propres valeurs.
- **Une estimation prudente** : par exemple, les relances ne sont automatisées qu'à 60 %, parce qu'un humain relit.

**Exemple concret.** Pour 20 h par mois à 35 €/h :
- **14,9 h gagnées par mois**, soit 25,5 jours par an et **6 258 €/an** ;
- plus 3 399 €/an de trésorerie (679 815 € en retard × 10 % de retards en moins × 5 % de coût de financement) ;
- soit **environ 9 657 € par an au total**. Le calcul est vérifié par un test.

**La phrase à dire.** « Pour une PME qui passe 20 heures par mois sur ses factures, l'outil libère environ 15 heures par mois, et toutes les hypothèses sont modifiables. »

**Questions du recruteur.**
1. *D'où viennent les pourcentages d'automatisation ?* Ce sont des hypothèses prudentes, pas des mesures : 80 % pour le nettoyage (on garde un contrôle), 60 % pour les relances (relecture humaine), 90 % pour le reporting, 50 % pour la prévision (il reste à l'interpréter). Le dirigeant peut les changer.
2. *Le gain de trésorerie n'est-il pas exagéré ?* Il est volontairement prudent : seulement 10 % de retards en moins, valorisés au coût d'un découvert. Le gain principal reste le temps.

---

## L'interface : original et dynamique

**Ce qui a été fait.** Une identité « chantier » plutôt que le look Streamlit par défaut : béton, jaune signalisation, bandeau rubalise, typographie de panneau, sections numérotées comme sur un plan, sans emojis. Quatre éléments dynamiques :
- **Mode histoire « Lundi 8 h »** : 5 écrans qui racontent la matinée du dirigeant (fichier sale → combien on nous doit → qui appeler → combien va rentrer → relances prêtes).
- **Chiffres animés** : les montants défilent comme un compteur (en CSS pur, sans JavaScript), les jauges se remplissent, la courbe de trésorerie se dessine.
- **Simulateur « Et si… ? »** : trois leviers (un client paie tout, relancer plus tôt, récupérer des litiges), et la trésorerie se recalcule en direct. Sa logique est dans `src/simulation.py`, testée.
- **Carte des clients** : taille du point = montant dû, couleur = part des factures payées en retard. Les positions sont fictives, comme les clients.

**Pourquoi.** Un recruteur voit des dizaines de tableaux de bord identiques. Une identité liée au métier et une démo qu'on peut **manipuler** se retiennent. Le simulateur transforme une prévision en **aide à la décision**.

**Exemple concret.** « Et si Bâtir Lyon Est payait tout cette semaine ? » → 624 289 € encaissés sous 4 semaines au lieu de 440 435 €, soit +183 854 €.

**La phrase à dire.** « Le dirigeant ne regarde pas seulement des chiffres : il teste ses décisions. S'il relance tel client, il voit immédiatement l'effet sur sa trésorerie. »

**Questions du recruteur.**
1. *Le simulateur peut-il promettre plus que ce qui est dû ?* Non : chaque levier déplace ou récupère de l'argent réellement dû, et un test vérifie qu'on ne dépasse jamais l'encours.
2. *Les animations ne ralentissent-elles pas l'appli ?* Non : ce sont des animations CSS, sans calcul. Elles sont désactivées automatiquement si l'utilisateur a demandé « moins d'animations » dans son système.

---

## Ce que l'appli fait aussi

- **Sur téléphone** (écran de 390 px) : cartes de chiffres deux par ligne, graphiques sans barre d'outils, tableaux qui défilent, boutons larges. Un QR code (`docs/qr_demo.png`) ouvre la démo.
- **179 tests automatiques** vérifient le nettoyage, les indicateurs, le machine learning, l'assistant, l'API, les automatisations, le simulateur, la carte, le guide d'utilisation et le calcul du gain.

---

## Limites honnêtes

À dire soi-même avant qu'on vous les demande : c'est un signe de maturité.

1. **Le modèle V2 ne bat pas la règle simple** pour les retards (75,7 % contre 77,1 %). J'ai gardé la règle. Sur de vraies données, avec d'autres causes de retard, il faudrait refaire le test.
2. **Les données de démo sont générées** par un script. Les retards y dépendent surtout du profil du client, ce qui est plus simple que la réalité.
3. **Le garde-fou vérifie les nombres, pas le sens des phrases.** Le modèle pourrait écrire un chiffre juste dans une phrase fausse. C'est pour ça que l'appli affiche toujours les faits utilisés.
4. **L'assistant met 7 à 25 secondes par réponse** sur un PC sans carte graphique (8,3 s en moyenne sur les 30 questions de test).
5. **En ligne, l'assistant est en version sans IA** : les hébergements gratuits ne peuvent pas faire tourner un modèle de langage.
6. **Power BI n'est pas partageable sans compte professionnel.** Le rapport `.pbix` s'ouvre avec Power BI Desktop, qui est gratuit, mais ne peut pas être publié en ligne gratuitement.
