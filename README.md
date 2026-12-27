# Klipe Studio
Application Flask, Gunicorn et FFmpeg déployée sur Render. En local, lancer `docker build -t klipe .` puis `docker run -p 10000:10000 klipe` et ouvrir http://localhost:10000.

## Fonctionnement
Vingt clips verticaux d’au moins une minute sont fournis, avec les couvertures et les crédits. La sélection du jour alterne les sujets de la bibliothèque. Les mêmes extraits peuvent revenir. « Autre sélection » affiche trois autres suggestions.

## Envoyer aux réseaux
Sur les appareils compatibles, le bouton Partager prépare le MP4 en mémoire puis appelle Web Share. Le choix de l’application et la confirmation de l’envoi dépendent du téléphone. Vérifier la légende et les crédits dans l’application de destination.

Le bouton Réseaux donne accès à la publication et à la programmation via l’[API v2 de Zernio](https://docs.zernio.com/quickstart). Relier ses comptes chez ce fournisseur puis créer une clé limitée à la lecture des comptes et à la gestion des publications. La saisir dans Klipe, jamais dans le dépôt. La clé reste dans la mémoire de l’onglet. Les appels sont envoyés directement du navigateur à api.zernio.com. Aucun secret n’est transmis au serveur Klipe. Le fournisseur reçoit les URL publiques des vidéos à la confirmation. Le compte Zernio doit avoir accès aux plateformes choisies. [Tarifs et limites du fournisseur](https://docs.zernio.com/pricing/social).

Les destinations configurées sont Instagram Reels, Facebook Reels, TikTok, YouTube Shorts, LinkedIn, Threads, Pinterest, Reddit, Telegram et Bluesky. Les droits, les types de comptes, les plafonds et la validation finale varient. X est exclu des envois directs payants. Confirmer l’aperçu, les conditions commerciales éventuelles, la visibilité et les droits. Les dates sont converties de l’heure de l’appareil vers UTC. Les fonctions de programmation sont exécutées par le fournisseur. En cas d’incertitude, vérifier le tableau de bord Zernio avant de renvoyer. Les vidéos temporaires peuvent disparaître lors d’un redémarrage du serveur.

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
Le plan accessible à /#audience alterne quatre séries sur vingt jours. Le studio propose le premier clip non coché. Une confirmation de publication ou programmation par Zernio coche le clip. Vérifier les envois programmés et décocher manuellement si nécessaire. Les relevés à 48 h sont saisis dans le navigateur par clip et par plateforme. Le taux de chaque série correspond au total d’abonnés attribués divisé par le total des vues renseignées, multiplié par mille. Une comparaison reste indicative.

La galerie /videos et ses pages sont rendues côté serveur. Les épisodes durables sont déclarés dans editorial.json. Les montages temporaires sont exclus du plan, de la galerie, du flux /flux.xml et de /sitemap.xml. Le suivi local donne la priorité aux séries au prochain affichage. Le flux RSS permet de suivre le catalogue dans un lecteur externe. Pour changer de domaine, ajuster ORIGIN dans audience.py et le lien canonique dans index.html. Le référencement effectif dépend des moteurs de recherche.
