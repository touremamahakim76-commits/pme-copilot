# Déployer PME Copilot (brique 6)

Tout est gratuit, aucune clé API n'est nécessaire, et les données sont 100 % fictives.

| Où | Ce qui tourne | Assistant |
|---|---|---|
| Votre PC (Python) | Appli + API + IA locale | Avec IA (Ollama), sinon version légère |
| Votre PC (Docker) | Appli + API (+ IA avec le profil `ia`) | Au choix |
| **Streamlit Community Cloud** (lien public) | Appli seule | **Version légère : réponses sans IA** |

**Pourquoi pas d'IA en ligne ?** Les hébergements gratuits n'ont ni carte graphique ni assez de mémoire pour faire tourner un modèle de langage. Utiliser une API payante (OpenAI, etc.) demanderait une clé, ce qui est exclu. L'appli le détecte toute seule et affiche « Version légère : réponses sans IA ». Les chiffres sont exactement les mêmes, puisque ce sont les mêmes calculs.

---

## 1. En local, avec Python

```powershell
python -m venv .venv
.venv\Scripts\activate                  # macOS / Linux : source .venv/bin/activate
pip install -r requirements-dev.txt     # appli + API + outils de test

streamlit run app.py                    # appli : http://localhost:8501  (démo directe : /?demo=1)
uvicorn api.main:app --reload           # API   : http://localhost:8000/docs
pytest                                  # tous les tests
```

### Ajouter l'IA locale (optionnel)

1. Installer Ollama : https://ollama.com (Windows : `winget install Ollama.Ollama`).
2. Télécharger le modèle, une seule fois (environ 2 Go) : `ollama pull qwen2.5:3b`.
3. Relancer l'appli. Dans l'onglet 💬 Assistant, l'interrupteur « Reformuler avec l'IA locale » apparaît.

Le modèle est stocké par Ollama **hors du projet** (`C:\Users\<vous>\.ollama`). Il n'est donc jamais envoyé sur GitHub.

## 2. Avec Docker

```bash
docker compose up --build                       # appli (8501) + API (8000), assistant en version légère
docker compose --profile ia up --build          # + Ollama
docker compose exec ollama ollama pull qwen2.5:3b   # une seule fois, avec le profil ia
```

Les deux services utilisent la même image (`Dockerfile`), seule la commande de lancement change. Si Docker n'est pas installé : https://docs.docker.com/desktop/ (gratuit pour un usage personnel).

## 3. En ligne : Streamlit Community Cloud (gratuit)

Prérequis : le projet est sur GitHub, dans un dépôt **public**.

1. Aller sur https://share.streamlit.io et cliquer sur **Continue with GitHub**.
2. Cliquer sur **Create app**, puis **Deploy a public app from GitHub**.
3. Remplir :
   - **Repository** : `<votre-compte>/pme-copilot`
   - **Branch** : `main`
   - **Main file path** : `app.py`
   - **App URL** : par exemple `pme-copilot-demo` (ce sera `https://pme-copilot-demo.streamlit.app`)
4. **Advanced settings** → **Python version** : **3.13** (celle des tests). Ne mettez **aucun secret** : l'appli n'en a pas besoin.
5. Cliquer sur **Deploy**. La première installation prend 3 à 5 minutes.
6. Tester `https://<votre-url>.streamlit.app/?demo=1` : la démo s'ouvre directement.
7. Dans l'onglet 💬 Assistant, vérifier le message « ⚡ Version légère : réponses sans IA ».

Ensuite :
- Chaque `git push` sur `main` met l'appli à jour automatiquement.
- Mettre le lien dans le README (ligne « Démo en ligne »), puis régénérer le QR code :
  `python scripts/generer_qr.py https://<votre-url>.streamlit.app/?demo=1`
- Protections déjà en place pour un lien public : fichier importé limité à **10 Mo** (`.streamlit/config.toml`), jamais écrit sur le disque, versions des bibliothèques fixées dans `requirements.txt`.
- Une appli gratuite sans visite pendant quelques jours « s'endort ». Le premier visiteur clique sur « Yes, get this app back up » et attend environ 30 secondes. Ouvrez-la vous-même avant un entretien.

## 4. Le rapport hebdomadaire automatique (GitHub Actions)

Le fichier `.github/workflows/rapport.yml` tourne **tous les lundis à 7 h**, ou à la main via **Actions → Rapport hebdomadaire → Run workflow**. Il :
1. génère le rapport de la semaine et les brouillons de relance, puis les dépose dans **Artifacts** ;
2. lance tous les tests.

Pour recevoir le rapport sur Telegram (optionnel) : **Settings → Secrets and variables → Actions → New repository secret**, puis créer `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID` (voir `.env.example` pour les obtenir). Sans ces secrets, l'envoi est simplement ignoré.

## 5. Sécurité : vérifier avant chaque push

```bash
git status                    # .env et sorties/ ne doivent JAMAIS apparaître
git ls-files | grep -i env    # seul .env.example est autorisé
```

- Les clés vont dans `.env` (ignoré par Git) ou dans les **Secrets** GitHub, jamais dans le code.
- Les données sont uniquement les factures fictives de démo.

## 6. Dépannage

| Problème | Solution |
|---|---|
| `ModuleNotFoundError` en ligne | Le paquet manque dans `requirements.txt` : l'ajouter, puis faire un push |
| L'appli en ligne affiche « Version légère » | C'est normal : pas de modèle local en ligne |
| L'IA ne s'active pas en local | Ollama est-il lancé ? `ollama list` doit afficher `qwen2.5:3b` |
| Réponses IA lentes (7 à 25 s) | Normal sans carte graphique. Désactivez l'interrupteur IA pour des réponses instantanées |
| Port 8501 déjà utilisé | `streamlit run app.py --server.port 8502` |
