# Nadhra • Soutenance technique de 5 minutes
Si vous utilisez le mode tête, expliquez que MediaPipe suit la position du nez par rapport au centre initial. Une ouverture prolongée de la bouche propose une sélection. Le regard via EyeTrax est un mode séparé. Si vous choisissez Tapra Scribe, précisez que la détection de parole reste locale et que les extraits audio sont envoyés à Tapra. Seul le mode Vosk fonctionne hors ligne. Adaptez les passages ci-dessous à la démonstration réelle.
## 0:00–0:35 | Besoin
Un enseignant utilise ses pieds pour travailler sur ordinateur. Quelle tâche pourrait-il accomplir avec moins d’effort ? Montrer une tâche précise. Ne pas revendiquer une validation utilisateur sans essai avec lui.

## 0:35–1:25 | Architecture des données
Deux processus locaux produisent des événements horodatés. Les images et le son restent en mémoire. Le cœur reçoit des coordonnées et des intentions. Un flux lent ne doit pas bloquer l’autre. Le coût de cette séparation est la synchronisation et la surveillance des processus.

## 1:25–2:10 | Architecture IA
MediaPipe localise les repères du visage. EyeTrax apprend une correspondance personnalisée avec les coordonnées écran pendant la calibration. La médiane réduit la sensibilité aux valeurs aberrantes. Une position stable peut rester décalée.
WebRTC VAD détecte les segments parlés par blocs de 30 ms. Vosk décode le son avec le modèle tunisien LinTO. Un dictionnaire accepte uniquement une phrase complète connue. La détection de parole ne prouve pas que la commande nous est adressée.

Nadhra Core applique d’abord des règles fixes. Une commande connue ou un raccourci s’exécute localement, sans IA. Une demande plus longue est relue puis confirmée. Gemini reçoit alors seulement le texte et peut ouvrir une application ou une page autorisée. S’il faut voir l’écran, il continue avec des captures. Cette partie est testée avec une API simulée : ne pas annoncer de délai avant une mesure réelle.

## 2:10–3:40 | Démo
Précharger les modèles et calibrer. Montrer une cible, une commande et une phrase rejetée. Si le cœur est intégré, montrer une action réversible puis une pause avec annulation. Sinon présenter explicitement le flux d’événements. Préparer une capture de secours identifiée comme telle.

## 3:40–4:35 | Choix et mesures
Whisper TN a déçu lors des premiers essais. Vosk permet un décodage incrémental sur CPU. Comparer les mêmes phrases avant de conclure. Afficher machine, nombre d’essais, intentions correctes, erreurs, rejets, p95 et cibles atteintes. Donner les dénominateurs. Le débit sur fichier ne mesure pas le délai en interaction.

## 4:35–5:00 | Limites
Le mélange derja-français, la dérive après calibration et les déclenchements involontaires restent à mesurer. La prochaine validation porte sur une tâche réelle avec l’utilisateur.

## Questions probables
- **Quels patrons ?** Adaptateur pour convertir les sorties de chaque bibliothèque en événements communs. Producteur-consommateur pour découpler les cadences. Machine à états dans le cœur pour gérer pause, confirmation et annulation.
- **Pourquoi horodater ?** La personne peut détourner les yeux avant la fin du décodage. Le cœur doit conserver la cible initiale puis vérifier le contexte.
- **Pourquoi sans cloud ?** Cela concerne la caméra, Vosk, les commandes et les raccourcis. Les demandes complexes confirmées utilisent l’offre gratuite de l’API Gemini et peuvent envoyer des captures d’écran, que Google peut utiliser pour améliorer ses produits. Pour la partie locale : aucun coût par requête et fonctionnement sans réseau après installation. En contrepartie, les performances dépendent du poste.
- **Quelle contribution ?** La calibration et les modèles sont réutilisés. Notre travail porte sur les événements synchronisables, le filtrage, le vocabulaire et les tests. Distinguer les fonctions développées de celles prévues.
- **Pourquoi pas un GPU ?** Cette configuration utilise le CPU. Une RTX ne garantit aucun gain sans moteur configuré pour l’exploiter.
