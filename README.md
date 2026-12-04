# Agent de publication TikTok / Instagram / Snapchat

Agent Python qui planifie, prépare et publie des vidéos verticales sur plusieurs
plateformes via les **API officielles**, avec file de validation avant post.

## ⚠️ Contraintes plateformes (à lire avant tout)

| Plateforme | Publication automatique | Prérequis |
|---|---|---|
| **Instagram** (Reels) | ✅ API Meta Graph | Compte Business/Creator lié à une Page Facebook + app Meta validée avec la permission `instagram_content_publish` |
| **TikTok** | ✅ API Content Posting | App TikTok enregistrée sur developers.tiktok.com ; le *direct post* pour d'autres utilisateurs exige un audit d'app |
| **Snapchat** | ❌ Pas d'API organique publique | Seul l'API *Snap Marketing* (publicité payante) existe. L'agent génère un rappel de post manuel pour Snap |

**Contenu** : ne republie jamais les vidéos d'autres créateurs sans licence
(droits d'auteur + suppression de compte). Utilise tes propres vidéos ou du
contenu généré/licencié.

**Monétisation** : TikTok Creator Rewards, bonus Reels Instagram et Snap Star
exigent des seuils d'abonnés/vues — l'automatisation ne remplace pas ces critères.

## Installation

```bash
pip install -r requirements.txt
cp .env.example .env   # remplir les tokens
```

## Structure des vidéos

Dépose tes vidéos verticales (9:16, MP4) dans `videos/`. L'agent prend la
suivante non publiée et génère la légende depuis `config.yaml`.

## Utilisation

```bash
python main.py check      # vérifier les identifiants (LLM, TikTok, Instagram) sans les afficher
python main.py generate   # générer une vidéo immédiatement (script + voix + montage)
python main.py run        # boucle planifiée : publie aux créneaux configurés
python main.py queue      # voir les posts en attente de validation
python main.py approve 1  # valider le post n°1 (mode manuel)
python main.py stats      # récupérer les métriques et les logger en CSV
```

Sur GitHub : onglet **Actions** → *Agent de publication* → **Run workflow** →
cocher « Générer une vidéo de test maintenant » → **Run workflow**. La vidéo
générée apparaît ensuite dans le dossier `videos/` du dépôt (2 à 3 minutes).

## Génération automatique de vidéos

Avec `generator.enabled: true` (config.yaml), si `videos/` est vide au moment
d'un créneau, l'agent produit une vidéo complète :

1. **Sujet** : tiré de `topics.txt` (un par ligne) ou de la banque intégrée
2. **Script** : accroche + sujet + appel à l'action (templates dans `agent/generator.py`)
3. **Voix off** : TTS gratuit (gTTS, nécessite Internet) ; sinon vidéo silencieuse
4. **Montage** : FFmpeg — fond dégradé animé (ou tes fonds dans `assets/backgrounds/*.mp4`),
   sous-titres synchronisés 1080x1920

Astuce : dépose tes propres fonds (vidéos de paysage, motion design libre de
droits) dans `assets/backgrounds/` pour un rendu plus riche.

### Scripts par LLM (optionnel)

Renseigne `LLM_API_KEY` dans `.env` : les scripts seront écrits par un LLM
(sujets de `topics.txt` → scénario original) au lieu des templates. Par défaut
l'agent appelle Mistral (`config.yaml > generator.llm.base_url/model`) — pour
OpenAI, mets `https://api.openai.com/v1` et `gpt-4o-mini`. Sans clé ou en cas
d'erreur, retour automatique aux templates.

Mode de publication dans `config.yaml` :
- `manual` (défaut) : les posts attendent `python main.py approve <id>`
- `auto` : publication directe aux créneaux

## Configuration Meta / TikTok

### Instagram pas à pas (commande intégrée)

1. **Compte Instagram Business** : app Instagram → Paramètres → Type de compte →
   passer en *Business* ou *Creator*, puis le relier à ta Page Facebook
   (app Facebook → Paramètres → Comptes liés).
2. **App Meta** : https://developers.facebook.com → *Mes applications* →
   *Créer une application* (type *Entreprise*) → ajouter le produit
   *Instagram Graph API*.
3. **Token courte durée** : https://developers.facebook.com/tools/explorer →
   sélectionner ton app → cocher les permissions `instagram_basic`,
   `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`
   → *Générer un token d'accès* (copie-le).
4. **Finaliser** (sur ton ordinateur, les champs sont demandés au clavier) :

```bash
python main.py setup-ig
```

La commande échange le token courte durée contre un **token longue durée**
(~60 jours), trouve l'ID de ton compte Instagram et affiche les deux valeurs à
recopier dans les secrets GitHub (`IG_ACCESS_TOKEN`, `IG_USER_ID`).

5. **Secrets** : https://github.com/ridhamine9-alt/Sociale-agent-/settings/secrets/actions
   → ajouter `IG_ACCESS_TOKEN` et `IG_USER_ID`.

Les vidéos générées par l'agent sont sauvegardées dans le dépôt par le workflow,
qui les expose via `ig.public_base_url` (config.yaml) — aucun serveur à gérer.

### TikTok

> L'API Instagram exige une URL vidéo publiquement accessible. Pour un serveur
> local, héberge le fichier (S3 pré-signé, Cloud Storage) et renseigne
> `ig.public_base_url` dans `config.yaml`, ou laisse l'agent ignorer IG pour
> ce post.
