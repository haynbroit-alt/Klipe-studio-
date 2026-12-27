# Klipe Studio
Application Flask, Gunicorn et FFmpeg déployée sur Render. En local, lancer `docker build -t klipe .` puis `docker run -p 10000:10000 klipe` et ouvrir http://localhost:10000.

## Accueil sans inscription

L’accueil affiche un seul clip vertical prêt à regarder. Un nouveau clip est proposé chaque jour depuis la première visite, en évitant les clips cochés dans le plan de diffusion. Balayer la couverture vers la gauche ou la droite permet de changer de clip avant la lecture. « Autre clip » passe au suivant et « Tous les clips » affiche les vingt vidéos. Le choix reste dans le lien du navigateur.

Sur un téléphone compatible, « Partager la vidéo » transmet le MP4 en mémoire au menu de partage du système. La destination peut ignorer la légende. Utiliser « Copier la légende » et conserver les crédits dans l’application. Si le navigateur intégré à une application bloque le partage de fichiers, ouvrir « Comment partager la vidéo entière ? » puis copier le lien du même clip vers Safari ou Chrome sur le téléphone. Un raccourci facultatif vers Klipe est accessible dans le menu mobile. « Copier le lien » donne la page publique du clip. Sur un appareil compatible avec le seul partage de liens, le bouton indique « Partager le lien ».

Les comptes déjà reliés permettent d’ouvrir directement la confirmation d’envoi. Le studio complet reste disponible depuis le menu ou /studio. Les anciennes adresses du planning, des clips et du parcours Google sont conservées. Aucune connexion au studio n’est nécessaire pour visualiser et partager les clips.

## Habillage vidéo

Les 20 extraits de la sélection ont une couverture verticale et un montage 720 × 1280. Les champs `display` de `editorial.json` servent aux titres courts sur le téléphone. Les titres de référencement et les légendes restent indépendants. Les séries se distinguent par leur couleur.

`motion.py` définit le cadrage, les accroches, les animations ASS, les crédits et le rendu FFmpeg. Pour refaire un rendu à partir des pistes sources autorisées, appeler `compose(article, pistes, destination)` avec l’entrée de `catalog.json` et les chemins locaux `video` et `audio`. Pour une couverture JPEG, ajouter `poster=True`. Les horaires des sous-titres reposent sur les segments de la transcription d’origine. La durée est répartie selon la longueur du texte lorsqu’un segment est scindé. Le mot mis en couleur est choisi selon sa longueur.

Les polices Anton et Manrope sont fournies sous licence SIL OFL dans `fonts/`. La version web de Manrope est un sous-ensemble WOFF2 servi localement. Les deux fichiers TTF sont utilisés par le moteur de rendu.

## Accès à Klipe sans configuration Google

Ouvrir [Connexion](https://klipe-studio.onrender.com/studio#connexion) et choisir « Créer ma clé d’accès ». Le navigateur demande de confirmer avec le verrouillage de l’appareil. Sur un autre appareil, utiliser « J’ai déjà une clé d’accès » avec le même gestionnaire de clés ou un téléphone compatible. Klipe ne reçoit aucune donnée biométrique. La synchronisation dépend du navigateur et du gestionnaire choisi.

L’inscription protège les réseaux et le planning de l’espace invité utilisé. Ouvrir un compte existant ne fusionne pas deux espaces. Le compte reste connecté pendant 30 jours sauf déconnexion. Les favoris, missions et mesures sont propres au navigateur.

Pour disposer d’un accès de secours, choisir « Mon espace » puis « Générer un code de secours ». Conserver le code dans un gestionnaire de mots de passe. Il donne accès au compte. Un nouveau code remplace le précédent. Sans clé compatible, choisir « Utiliser un code personnel » puis « Créer mon espace avec un code ». Ne pas transmettre ce code par message. Sans la clé ni le code, Klipe ne pourra pas rétablir cet accès.

La clé WebAuthn est associée au nom d’hôte du studio. Le serveur vérifie l’origine, la présence et la validation par l’utilisateur, puis la réponse au défi temporaire. Appliquer queue.sql pour les tables access_keys et access_proofs et déployer queue.mjs en conservant les liaisons existantes avant de déployer le serveur. Les clés privées restent dans l’authentificateur. Les codes personnels aléatoires de 120 bits sont référencés par une empreinte et ne sont affichés qu’à la création.

## Connexion Google facultative

Pour activer « Continuer avec Google » une seule fois pour le studio, ouvrir [Google Auth Platform](https://console.cloud.google.com/auth/clients) et créer un client Web pour Klipe. Déclarer l’adresse de retour exacte `https://klipe-studio.onrender.com/google-return`. En mode test, ajouter les comptes de test autorisés. Définir la variable privée Render `GOOGLE_OAUTH_JSON` avec le contenu du JSON Web, ou définir `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET`. Redéployer sans changer KLIPE_VAULT. Ne jamais déposer ces identifiants dans le dépôt. Activer YouTube Data API v3 pour l’option YouTube. L’autorisation et la vérification Google peuvent être requises selon les utilisateurs et les permissions.

La connexion au studio demande openid et email. Le serveur vérifie l’identité Google et utilise l’identifiant stable du compte pour retrouver les réseaux et le planning. La session chiffrée expire au bout de 30 jours. Les favoris, les mesures et les missions restent locaux. L’espace invité est indépendant. Aucune fusion automatique entre les appareils et les comptes. La déconnexion ferme la session sur l’appareil, sans annuler les envois. Déconnecter chaque réseau pour annuler ses envois en attente.

Relier une chaîne YouTube est une action séparée, avec des droits de lecture et d’envoi, sans publication lors de la connexion. Si le client du studio n’est pas encore configuré, la connexion au studio reste en attente et les utilisateurs qui ont déjà un client Google Web peuvent utiliser leur fichier JSON personnel pour YouTube uniquement. L’accès Google personnel ne peut pas servir à authentifier quelqu’un sur le studio.

## Envoyer aux réseaux
Sur les appareils compatibles, le bouton Partager prépare le MP4 en mémoire puis appelle Web Share. Le choix de l’application et la confirmation de l’envoi dépendent du téléphone. Vérifier la légende et les crédits dans l’application de destination.

### Publication directe sans abonnement intermédiaire

Ouvrir /#reseaux, choisir son réseau et suivre le guide associé. Une connexion est nécessaire par compte. Les accès doivent être obtenus auprès des plateformes. Ne jamais saisir de mot de passe principal. En mode invité, conserver le cookie sécurisé sur un appareil privé pour retrouver les comptes et les tâches. Déconnecter les comptes avant d’effacer les cookies et révoquer les jetons sur les plateformes. Supprimer le cookie seul ne supprime pas les tâches.

| Destination | Accès et comportement |
| --- | --- |
| Bluesky | Mot de passe d’application dédié. Publication vidéo. |
| Telegram | Bot administrateur disposant du droit de publier dans une chaîne. |
| Discord | Webhook de salon. Les mentions automatiques sont désactivées. |
| YouTube | Choisir « Relier ma chaîne YouTube » après activation du client du studio. Les projets non audités peuvent rester en privé. |
| Instagram, Facebook, Threads | Jetons du réseau avec autorisation de publier. Instagram professionnel via Instagram Login et Facebook via une Page. |
| LinkedIn | Profil personnel avec openid, profile et w_member_social. La version d’API peut être ajustée avec LINKEDIN_VERSION. |
| Pinterest | Tableau numérique, autorisations de lecture et création d’épingles. |
| TikTok | Envoi à la boîte de réception. Recopier la légende et confirmer dans l’application. |
| Reddit | Lien vers la page vidéo publique. Compte autorisé, règles du subreddit et restrictions de l’API applicables. |

Sur un clip permanent, sélectionner les comptes, relire la légende, vérifier les droits et confirmer. Une légende courte commune est proposée avec Bluesky. Programmation possible de 1 minute à 30 jours. Les quotas, validations, types de compte et tarifs éventuels des plateformes s’appliquent. Les jetons peuvent expirer avant envoi. Google utilise un jeton de renouvellement. Pour les autres, reconnecter le compte si besoin. La réception par un réseau ne garantit pas la mise en ligne. En cas de doute vérifier sur le réseau avant tout nouvel envoi.

### Infrastructure

La bibliothèque fonctionne sans configuration privée. Pour les envois directs, appliquer queue.sql dans Cloudflare D1, déployer queue.mjs en module avec une liaison D1 DB et une liaison Durable Object TIMER sur la classe Delivery créée via une migration SQLite. Le secret SERVICE du Worker et KLIPE_QUEUE_AUTH de Render doivent partager une valeur aléatoire forte. KLIPE_QUEUE_URL désigne l’URL HTTPS du Worker. KLIPE_VAULT est une clé Fernet distincte uniquement sur Render. Ne jamais conserver les valeurs dans le dépôt. Conserver cette clé lors des redéploiements. Adapter le domaine du studio dans providers.py et queue.mjs en cas de migration.

Le serveur chiffre les accès, libellés de comptes et consignes de publication avant stockage dans D1. L'accès à l'espace est associé à un cookie aléatoire HttpOnly, SameSite Lax et Secure. Les identifiants des tâches, les horaires, le réseau, le clip et les résultats sont stockés en clair dans la base privée. Le navigateur n’a pas à rester ouvert. Une alarme appelle le serveur à l’échéance. Le démarrage de Render gratuit peut retarder l’envoi. Une tâche non démarrée dans l’heure expire. Une tâche revendiquée ne sera pas rejouée en cas d’incertitude. L’historique terminé de plus de 30 jours est purgé à l’occasion des alarmes. Les limites du service gratuit et les délais de traitement s’appliquent. Les anciens envois d’un autre service ne sont ni transférés ni annulés.

Lancer les tests avec `python -m unittest -v test_studio test_direct test_google test_access`. Les adaptateurs utilisent des réponses simulées pendant ces tests.

La première visite puis une visite après six heures lancent une recherche de nouvelles émissions françaises sur PeerTube, limitée à la chaîne preferences_systemes avec téléchargement et licence Attribution. Le choix du passage se fonde sur les transcriptions et la ponctuation. De nouveaux montages peuvent apparaître lors d'une visite suivante. Les chaînes de l'onglet Explorer sont uniquement proposées pour repérage. Les nouveaux rendus hors catalogue initial sont temporaires. Un seul processus avec un montage à la fois. Ne pas augmenter le nombre de workers sans déplacer la file dans un stockage partagé.

Les favoris et missions restent dans le stockage local du navigateur. Les montants sont déclaratifs. Sauvegarder le suivi en CSV avant d'effacer les données du navigateur. Les propositions commerciales ne sont jamais envoyées automatiquement. La réécriture des légendes utilise la Prompt API locale si le navigateur prend en charge le français.

## Crédits
Les vidéos et couvertures sont des adaptations verticales d'émissions parlées, avec titres et sous-titres. La licence annoncée par les diffuseurs est [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/). Conserver le crédit, vérifier les droits des tiers ainsi que les transcriptions avant publication. Le fichier catalog.json indique les minutages et les liens d'origine.

- [Concevoir, ce n'est pas coder – L'Edito de Karl](https://peertube.designersethiques.org/videos/watch/31cf94b5-7bc9-423b-aeaf-51b6e9009eee) — Préférences Systèmes · 93.54 à 158.38 s · Pourquoi les notifications sont-elles rouges ?

- [Les IA deviennent aussi mignonnes qu'un tamagotchi – L'actu du mois](https://peertube.designersethiques.org/videos/watch/5bae4700-e60e-47d1-a767-7cdd715234d3) — Préférences Systèmes · 65.02 à 133.50 s · Une IA sans clavier ni bouton ?

- [Pourquoi la 3D des années 90 revient dans le jeu vidéo – La Chronique Anti Système](https://peertube.designersethiques.org/videos/watch/3fe83938-fda8-4add-9812-fc6c80a9868d) — Préférences Systèmes · 157.76 à 219.96 s · Un beau jeu a-t-il besoin de millions de pixels ?

- [De l'ergonomie à la captologie - Avec Nolwenn Maudet | Préférences Systèmes #1](https://peertube.designersethiques.org/videos/watch/0692e303-09eb-49d1-a992-8cb0699e93bb) — Préférences Systèmes · 2204.10 à 2274.45 s · En 1995, le poids d’un GIF se jouait en couleurs

- [Écran sur souris et retour vers le futur - La chronique Erreur Système](https://peertube.designersethiques.org/videos/watch/0b150e32-ae18-4a6a-a0f3-b9720bb97648) — Préférences Systèmes · 305.30 à 367.00 s · Un écran tactile sur une souris. Vraiment ?

- [Mais où va donc le numérique ? – La chronique de Marie-Cécile](https://peertube.designersethiques.org/videos/watch/3cad3b85-84b6-4689-ba03-5efd23bb274e) — Préférences Systèmes · 555.98 à 622.60 s · Et si on arrêtait de tout numériser ?

- [L'État redesign l'interface des impôts – L'actu du mois](https://peertube.designersethiques.org/videos/watch/1536abde-5db9-4315-86d7-96bba8e7f8a9) — Préférences Systèmes · 122.10 à 207.39 s · Les formulaires de l’État fonctionnent comme des Lego

- [UX, logiciels libres et démocratie : Pour un numérique populaire [Communauté Design & Libre]](https://peertube.designersethiques.org/videos/watch/c670c207-ff0f-48e0-9cab-b2dfb8dec7eb) — Vidéos de l'association Designers Ethiques · 2153.90 à 2220.90 s · Quelles alternatives à Figma pour les designers ?

- [Concevoir, ce n'est pas coder – L'Edito de Karl](https://peertube.designersethiques.org/videos/watch/31cf94b5-7bc9-423b-aeaf-51b6e9009eee) — Préférences Systèmes · 20.72 à 83.80 s · Pourquoi tout le monde demande de liker ?

- [Pourquoi la 3D des années 90 revient dans le jeu vidéo – La Chronique Anti Système](https://peertube.designersethiques.org/videos/watch/3fe83938-fda8-4add-9812-fc6c80a9868d) — Préférences Systèmes · 90.74 à 157.34 s · Le prix caché des jeux ultra-réalistes

- [L'égoïsme, un devoir moral ?](https://skeptikon.fr/videos/watch/2c7b946b-90be-4744-b923-0710490a668a) — Philoxime · 63.13 à 127.13 s · Peut-on être généreux par égoïsme ?

- [Le Titanic, de l'histoire au mythe : Réédition de mon livre](https://skeptikon.fr/videos/watch/e1b6b254-4895-4db0-a0e4-9457e0b7aa32) — Histony · 276.25 à 354.70 s · Titanic, pourquoi rééditer son histoire ?

- [La morale, dans TON intérêt ?](https://skeptikon.fr/videos/watch/98263f52-29aa-4914-819c-e49c6ac14b67) — Philoxime · 470.74 à 544.15 s · Pourquoi deux rivaux ont intérêt à coopérer

- [LA solution pour le climat... dont personne ne veut (ft @lereveilleur)](https://skeptikon.fr/videos/watch/75e2806c-73ca-419b-8f57-3cdc8dd96f12) — Philoxime · 100.30 à 168.16 s · Pourquoi le train coûte parfois plus cher que l’avion

- [Concevoir, ce n'est pas coder – L'Edito de Karl](https://peertube.designersethiques.org/videos/watch/31cf94b5-7bc9-423b-aeaf-51b6e9009eee) — Préférences Systèmes · 159.48 à 232.46 s · Le premier fil d’actualité était-il en papier ?

- [Mais où va donc le numérique ? – La chronique de Marie-Cécile](https://peertube.designersethiques.org/videos/watch/3cad3b85-84b6-4689-ba03-5efd23bb274e) — Préférences Systèmes · 235.52 à 299.24 s · Ton téléphone est-il trop fascinant ?

- [Se libérer du chant des sirènes algorithmiques [Conf Jean-Lou Fourquet, Emergences 2025]](https://skeptikon.fr/videos/watch/a43785d0-11ce-4a60-9536-6bf7aaf9044f) — PendantLaBiere · 352.62 à 421.98 s · Pourquoi TikTok ignore tes abonnements

- [Clinique du Libre #1 - avec Wallabag](https://peertube.designersethiques.org/videos/watch/86ad90c4-8edb-4c0f-ac58-168d8fe7190f) — Vidéos de l'association Designers Ethiques · 259.81 à 345.86 s · Comment une appli maison est devenue Wallabag

- [💡 Vers un Numérique Démocratique : La Solution à la désinformation climatique ? (ft. @lereveilleur)](https://skeptikon.fr/videos/watch/7cb3da72-5673-4d31-98b4-4b0e853ee818) — ApresLabiere · 203.37 à 273.00 s · Les fausses infos se combattent-elles à la source ?

- [Une époque de transformations économiques - De 1848 à 1870, épisode 7](https://skeptikon.fr/videos/watch/027f195e-52cf-4a0a-a6be-8a179aacc574) — Histony · 1811.72 à 1885.49 s · Comment le luxe français a conquis le monde

## Audience et référencement
Le plan accessible à /#audience alterne quatre séries sur vingt jours. Le studio propose le premier clip non coché. Une confirmation de publication ou programmation par Klipe coche le clip. Vérifier les envois programmés et décocher manuellement si nécessaire. Les relevés à 48 h sont saisis dans le navigateur par clip et par plateforme. Le taux de chaque série correspond au total d’abonnés attribués divisé par le total des vues renseignées, multiplié par mille. Une comparaison reste indicative.

La galerie /videos et ses pages sont rendues côté serveur. Les épisodes durables sont déclarés dans editorial.json. Les montages temporaires sont exclus du plan, de la galerie, du flux /flux.xml et de /sitemap.xml. Le suivi local donne la priorité aux séries au prochain affichage. Le flux RSS permet de suivre le catalogue dans un lecteur externe. Pour changer de domaine, ajuster ORIGIN dans audience.py et le lien canonique dans index.html. Le référencement effectif dépend des moteurs de recherche.
