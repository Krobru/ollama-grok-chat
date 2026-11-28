# IA privée BF Alliance

Interface de chat, dans l’esprit de Grok (fond noir, accent bleu), pour parler à **Ollama en local**. Rien ne quitte ta machine.

Convient à un Mac avec Ollama (par ex. Qwen 2.5 7B). Tes conversations restent dans le navigateur (stockage local).

## Installation (Mac)

1. Télécharge le fichier [IA-privee-BF-Alliance-1.1.0.dmg](https://github.com/Krobru/ollama-grok-chat/releases/download/v1.1.0/IA-privee-BF-Alliance-1.1.0.dmg) depuis la [version 1.1.0](https://github.com/Krobru/ollama-grok-chat/releases/tag/v1.1.0).
2. Ouvre le `.dmg`, puis **glisse « IA privée BF Alliance » dans le dossier Applications**.
3. **Au premier lancement**, macOS bloque les apps non signées. Fais un **clic droit** sur l’icône, puis **Ouvrir**, et confirme. Tu ne le feras qu’une fois.
4. Lance **Ollama** d’abord, puis l’application. Ton navigateur s’ouvre sur [http://127.0.0.1:8080](http://127.0.0.1:8080).

L’app démarre un petit serveur Python (fourni) uniquement si le port 8080 est libre, puis ouvre le navigateur. Ce serveur fait aussi office de **proxy** vers Ollama (`http://127.0.0.1:11434`) : pas besoin de régler `OLLAMA_ORIGINS`.

### Arrêter

Ferme l’application (cmd+Q, ou clic droit sur l’icône du Dock → Quitter). Si c’est elle qui a lancé le serveur, celui-ci s’arrête avec.

### Lancer au démarrage du Mac (optionnel)

Réglages Système → Général → Ouverture et fermeture → Éléments d’ouverture → « + » → choisis **IA privée BF Alliance**. Pense à laisser Ollama se lancer aussi au démarrage.

### Si ça ne s’ouvre pas

- **Ollama** doit tourner (icône dans la barre des menus). Le modèle `qwen2.5:7b` (ou un autre) doit être téléchargé : `ollama pull qwen2.5:7b`.
- L’app utilise de préférence le Python de Homebrew, sinon Python du système en natif (arm64 sur les Mac Apple Silicon). S’il manque, ouvre le Terminal et lance `xcode-select --install`, ou installe Python avec Homebrew, puis réessaie.
- La version **1.0.1** (conservée) corrige un problème où le serveur ne démarrait pas sur les Mac Apple Silicon (lancement sous Rosetta).
- Une autre app utilise déjà le port 8080 ? L’interface tentera quand même d’ouvrir cette adresse. Dans ce cas, arrête le programme qui occupe le port, ou lance plutôt le serveur à la main (voir plus bas).

## Lancer depuis les sources (sans l’app)

```bash
cd ollama-grok-chat
python3 server.py
```

Puis ouvre [http://localhost:8080](http://localhost:8080). Arrêt : **Ctrl+C** dans le terminal.

Options utiles :

```bash
python3 server.py --port 8080 --ollama http://127.0.0.1:11434
```

### Variante sans proxy (CORS)

`./serve.sh` sert uniquement les fichiers statiques. Il faut alors autoriser l’origine côté Ollama, par exemple :

```bash
launchctl setenv OLLAMA_ORIGINS "http://localhost:8080"
```

…puis **quitter et relancer** l’application Ollama. La méthode recommandée reste `python3 server.py` (ou l’app Mac), sans réglage CORS.

## Fonctions

- Accueil centré : « Que veux-tu savoir ? »
- Historique des conversations (nouveau, renommer, supprimer), enregistré dans le navigateur
- Choix du modèle (liste fournie par Ollama)
- Réponses en flux, bouton Arrêter, régénérer, Markdown et blocs de code avec copie
- Invite système et température, dans les paramètres
- Adresse d’Ollama configurable (vide = même origine, via le proxy)
- Entrée pour envoyer, Maj+Entrée pour une nouvelle ligne
- Vitesse d’écriture (tokens/s) à la fin de chaque réponse
- Pièces jointes : PDF, Word (.docx), texte, code, images (trombone, glisser-déposer, coller)
- Interface en français, tutoiement, présentation soignée

## Joindre un document

Clique sur le trombone à gauche du champ, glisse un fichier, ou colle une image. Les formats lus **entièrement sur ton Mac** :

- Texte et code (`.txt`, `.md`, `.csv`, `.json`, `.html`, `.py`, …) et **PDF** (via un lecteur local, sans Internet)
- Word `.docx` (et `.odt` / `.rtf` sur macOS) via le petit serveur de l’app
- Images (`.png`, `.jpg`, `.webp`, `.gif`) : envoyées au modèle s’il gère la vision (par ex. `qwen2.5vl:7b` ou `llava:7b`)

Taille max. : 20 Mo. Les extraits trop longs sont tronqués (limite réglable dans les paramètres, 24 000 caractères par défaut), car les petits modèles ont un contexte limité. Rien n’est envoyé sur Internet.

Open WebUI peut rester installé à côté : les deux ne se marchent pas dessus.

## Dépôt

Sources : HTML, CSS, JS, `server.py` (bibliothèque standard uniquement) et scripts de packaging Mac, dans ce dépôt.
