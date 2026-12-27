# Klipe Studio
Service Flask, Gunicorn et FFmpeg déployé sur Render. En local, lancer `docker build -t klipe .` puis `docker run -p 10000:10000 klipe`. Ouvrir http://localhost:10000.

Les extraits sont des adaptations verticales sous-titrées et raccourcies. La licence annoncée par les diffuseurs est [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/). Les sources, noms, auteurs et minutages figurent dans catalog.json. Conserver les crédits, vérifier les droits des tiers et contrôler chaque transcription automatique avant publication.

- 31cf.b64 — [Concevoir, ce n'est pas coder – L’Edito de Karl](https://peertube.designersethiques.org/videos/watch/31cf94b5-7bc9-423b-aeaf-51b6e9009eee), Préférences Systèmes. Extrait de 20,72 à 83,80 s.
- 5bae.b64 — [Les IA deviennent aussi mignonnes qu’un tamagotchi](https://peertube.designersethiques.org/videos/watch/5bae4700-e60e-47d1-a767-7cdd715234d3), Préférences Systèmes. Extrait de 65,02 à 133,50 s.

Le premier chargement du catalogue puis les visites espacées de six heures déclenchent une actualisation PeerTube et la préparation de la sélection du jour. Le service gratuit peut dormir. Les nouveaux rendus sont temporaires. Un seul processus avec un seul montage à la fois. Ne pas augmenter le nombre de workers sans déplacer la file dans un stockage partagé.
