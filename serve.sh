#!/bin/sh
# Variante sans proxy : sert uniquement les fichiers statiques.
# Ollama doit alors autoriser l'origine, par exemple :
#   launchctl setenv OLLAMA_ORIGINS "http://localhost:8080"
# puis relancer l'application Ollama.
cd "$(dirname "$0")"
echo "Fichiers statiques sur http://127.0.0.1:8080"
echo "Sans proxy : configure OLLAMA_ORIGINS ou utilise plutôt python3 server.py"
exec python3 -m http.server 8080 --bind 127.0.0.1
