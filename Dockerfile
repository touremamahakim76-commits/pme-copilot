# Image unique pour l'appli Streamlit ET l'API FastAPI (la commande change dans docker-compose.yml).
# Construire :  docker build -t pme-copilot .
# Lancer l'appli : docker run -p 8501:8501 pme-copilot
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dépendances d'abord : Docker garde cette étape en cache tant que requirements.txt ne change pas
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Utilisateur sans droits d'administration (bonne pratique de sécurité)
RUN useradd --create-home pme && chown -R pme /app
USER pme

EXPOSE 8501 8000

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
