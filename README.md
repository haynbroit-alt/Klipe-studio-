# Klipe Studio
Application Flask, Gunicorn et FFmpeg déployée sur Render. En local, lancer `docker build -t klipe .` puis `docker run -p 10000:10000 klipe` et ouvrir http://localhost:10000.

## Fonctionnement
Dix MP4 et leurs couvertures sont livrés avec le serveur. Chaque date locale sélectionne trois sujets différents parmi six groupes tournants. « Autre sélection » passe au groupe suivant. Les dix montages peuvent donc revenir. Chaque dossier ZIP contient un MP4, la légende créditée, les sous-titres SRT et une couverture si disponible. Les MP4 contiennent déjà les sous-titres.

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
