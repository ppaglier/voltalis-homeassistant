# Intégration Voltalis pour Home Assistant

[![Stable][release-badge]][release-link]
[![Qualité de l'intégration][integration-quality-badge]][integration-quality-link]
[![Installations actives][integration-active-instalations-badge]][integration-active-instalations-link]
[![Tous les téléchargements][integration-all-downloads-badge]][integration-all-downloads-link]
[![Derniers téléchargements][integration-latest-downloads-badge]][integration-latest-downloads-link]

**Langues** : [English](README.md) | [Français](README.fr.md)

<!-- Latest release -->
[release-badge]: https://img.shields.io/github/v/release/ppaglier/voltalis-homeassistant?label=release&sort=semver&logo=github
[release-link]: https://github.com/ppaglier/voltalis-homeassistant/releases/latest
<!-- Integration quality -->
[integration-quality-badge]: https://img.shields.io/badge/quality-platinum-e5e4e2
[integration-quality-link]: https://developers.home-assistant.io/docs/core/integration-quality-scale/#-platinum
<!-- Integration active instalations -->
[integration-active-instalations-badge]: https://img.shields.io/badge/dynamic/json?url=https://analytics.home-assistant.io/custom_integrations.json&query=%24.voltalis.total&color=brightgreen&label=active%20instalations&logo=homeassistant
[integration-active-instalations-link]: https://analytics.home-assistant.io/custom_integrations.json
<!-- Integration all downloads -->
[integration-all-downloads-badge]: https://img.shields.io/github/downloads/ppaglier/voltalis-homeassistant/total?&color=blue&logo=github
[integration-all-downloads-link]: https://github.com/ppaglier/voltalis-homeassistant/releases
<!-- Integration latest downloads -->
[integration-latest-downloads-badge]: https://img.shields.io/github/downloads/ppaglier/voltalis-homeassistant/latest/total?&color=blue&logo=homeassistantcommunitystore
[integration-latest-downloads-link]: https://github.com/ppaglier/voltalis-homeassistant/releases/latest
<!-- Marketplace button -->
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=ppaglier&repository=voltalis-homeassistant&category=integration
<!-- HACS button -->
[hacs-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[hacs-link]: https://my.home-assistant.io/redirect/hacs_repository/?owner=ppaglier&repository=voltalis-homeassistant&category=integration



## À propos de Voltalis

Voltalis est une entreprise française qui fournit des solutions intelligentes de gestion énergétique pour aider les ménages et les entreprises à réduire leur consommation d'électricité et à soutenir la stabilité du réseau. Leur technologie innovante aide à optimiser l'utilisation de l'énergie tout en maintenant le confort, permettant aux utilisateurs de :

- Surveiller la consommation énergétique en temps réel de leurs appareils de chauffage et d'eau chaude
- Réduire les factures d'électricité grâce à une gestion intelligente de l'énergie
- Contribuer à la stabilité du réseau et à la durabilité environnementale
- Obtenir des informations sur leurs habitudes de consommation énergétique

Vous pouvez en savoir plus sur leurs solutions sur le site officiel : [https://www.voltalis.com](https://www.voltalis.com).

Cette intégration vous permet de connecter vos appareils Voltalis à Home Assistant, ce qui vous permet de surveiller votre consommation énergétique et l'état de connexion de vos appareils directement depuis votre tableau de bord Home Assistant.

## Fonctionnalités

Cette intégration fournit un contrôle et une surveillance complets de vos appareils Voltalis à travers plusieurs types d'entités :

### Contrôle du climat (pour les appareils de chauffage)
- Contrôle complet du thermostat avec modes HVAC (Arrêt, Chauffage, Automatique)
- Modes préset (Confort, Éco, Absence/Hors-gel, Aucun)
- Contrôle de la température cible
- Modes de programmation automatique et manuel
- Actions de service avancées pour accélération rapide et mode manuel temporisé

### Capteurs
- **Consommation énergétique** : Énergie du jour (en Wh), avec une heure de retard, et statistiques d'énergie et de coût pour le tableau de bord Énergie
- **État de connexion** : Vérifiez si les appareils sont en ligne et connectés
- **Mode actuel** : Consultez le mode de fonctionnement actif (Confort, Économie, Protection antigel, etc.)
- **Type de programmation** : Voir la programmation active (Manuel, Par défaut, Utilisateur, Rapide)

### Contrôles
- **Sélecteur de préset d'appareil** : Changez rapidement le mode d'un appareil individuel (Automatique, Confort, Économie, Protection antigel, Température, Activé, Arrêt)
- **Sélecteur de programme** : Sélectionnez des programmes globaux qui s'appliquent à tous les appareils (Aucun programme, Vacances, Absence courte, Boost)
- **Interrupteur d'appareil** : Activez ou désactivez les appareils
- **Suspension du délestage** : Arrêtez un délestage Voltalis pour 6 heures, au maximum une fois toutes les 12 heures

### Cas d'usage

- **Réduire la facture** : passer en mode éco pendant les heures pleines, avec le capteur du tarif actuel comme déclencheur
- **Chauffer au bon moment** : accélérer le chauffage de la salle de bain avant le réveil, ou du salon à votre retour
- **Partir l'esprit tranquille** : sélectionner le programme « Vacances » quand l'alarme est activée pour les vacances
- **Suivre la consommation** : comparer vos radiateurs dans le tableau de bord Énergie, heure par heure, et voir ce qu'ils coûtent ensemble
- **Être averti** : recevoir une notification quand un appareil perd sa connexion à Voltalis

Des exemples se trouvent dans [Utilisation dans les automatisations](#utilisation-dans-les-automatisations).

## Installation

### Prérequis

Avant d'installer cette intégration, vous avez besoin de :

- Un compte Voltalis valide (l'email et le mot de passe que vous utilisez pour vous connecter à l'application mobile ou au site web Voltalis)
- Au moins un appareil Voltalis installé et configuré dans votre maison
- Home Assistant 2026.12.3 ou plus récent

### Installation via le Marketplace Home Assistant (Recommandé)

[![Ouvrir votre instance Home Assistant et ouvrir un dépôt dans le Marketplace Home Assistant.][marketplace-badge]][marketplace-link]

<details>
  <summary>Cliquez pour afficher les instructions d'installation</summary>

  1. Dans Home Assistant, allez dans **Paramètres** > **Marketplace**
  2. Si l'intégration n'est pas encore dans le catalogue par défaut, connectez votre compte GitHub au Marketplace (Home Assistant l'exige pour ajouter un dépôt personnalisé)
  3. Cliquez sur le menu **⋮** en haut à droite et sélectionnez **Dépôts personnalisés**
  4. Ajoutez cette URL de dépôt : `https://github.com/ppaglier/voltalis-homeassistant`
  5. Définissez la catégorie sur **Intégration**
  6. Recherchez « Voltalis » dans le Marketplace et cliquez sur **Installer**
  7. Redémarrez Home Assistant
</details>

### Installation via HACS (Ancien système)

[![Ouvrir votre instance Home Assistant et ouvrir un dépôt dans le Home Assistant Community Store.][hacs-badge]][hacs-link]

<details>
  <summary>Cliquez pour afficher les instructions d'installation</summary>

  1. Assurez-vous que [HACS](https://hacs.xyz/) est installé dans votre instance Home Assistant
  2. Dans Home Assistant, allez à **HACS** > **Intégrations**
  3. Cliquez sur le menu **⋮** dans le coin supérieur droit et sélectionnez **Dépôts personnalisés**
  4. Ajoutez cette URL de dépôt : `https://github.com/ppaglier/voltalis-homeassistant`
  5. Définissez la catégorie sur **Intégration**
  6. Cliquez sur **Ajouter**
  7. Recherchez « Voltalis » dans HACS et cliquez sur **Télécharger**
  8. Redémarrez Home Assistant
</details>

### Installation manuelle

<details>
  <summary>Cliquez pour afficher les instructions d'installation manuelle</summary>

  1. Téléchargez la dernière version depuis la [page des versions](https://github.com/ppaglier/voltalis-homeassistant/releases)
  2. Extrayez le dossier `custom_components/voltalis` de l'archive
  3. Copiez le dossier `voltalis` dans votre répertoire Home Assistant `custom_components` :
    - Si le répertoire `custom_components` n'existe pas, créez-le dans votre répertoire de configuration Home Assistant (où se trouve `configuration.yaml`)
    - Le chemin final doit être : `<config_dir>/custom_components/voltalis/`
  4. Redémarrez Home Assistant
</details>

## Configuration

### Ajout de l'intégration

<details>
  <summary>Cliquez pour voir les instructions de configuration</summary>

  1. Dans Home Assistant, allez à **Paramètres** > **Appareils et services**
  2. Cliquez sur le bouton **+ Ajouter une intégration**
  3. Recherchez « Voltalis » et sélectionnez-le
  4. Entrez vos identifiants Voltalis :
    - **Adresse email** : L'adresse email associée à votre compte Voltalis
    - **Mot de passe** : Votre mot de passe de compte Voltalis
  5. Cliquez sur **Envoyer**
  6. Si votre compte Voltalis gère plusieurs sites, choisissez le site à ajouter

  L'intégration validera vos identifiants et découvrira automatiquement tous vos appareils Voltalis.
</details>

### Plusieurs sites

<details>
  <summary>Cliquez pour voir comment ajouter plusieurs sites d'un même compte</summary>

  Un compte Voltalis peut gérer plusieurs sites. Chaque site est ajouté comme une entrée distincte de l'intégration, nommée `email (id du site)`, et ses entités qui concernent tout le site appartiennent à un appareil `Voltalis (id du site)` :

  1. Ajoutez l'intégration une première fois et choisissez un site
  2. Ajoutez à nouveau l'intégration avec le même compte : seuls les sites pas encore configurés sont proposés
  3. Recommencez pour chaque site

  Les entrées créées avant la prise en charge de plusieurs sites sont liées au site par défaut du compte à leur premier démarrage, puis restent sur ce site. Elles sont aussi renommées `email (id du site)`, sauf si vous avez changé leur nom.
</details>

### Reconfiguration

<details>
  <summary>Cliquez pour voir les instructions de reconfiguration en cas de mise à jour de vos identifiants</summary>

  1. Allez à **Paramètres** > **Appareils et services**
  2. Trouvez l'intégration Voltalis
  3. Cliquez sur le menu **⋮** et sélectionnez **Reconfigurer**
  4. Entrez vos nouveaux identifiants
  5. Cliquez sur **Envoyer**
</details>

## Important : Configuration du contrôle de température

<details>
  <summary>⚠️ Configuration requise pour le contrôle de température (Cliquez pour développer)</summary>

  ### Prérequis pour le mode Température

  Avant d'utiliser le **préset Température** ou le **contrôle de température de l'entité climatique**, vous devez correctement configurer le thermostat physique de votre radiateur dans MyVoltalis.

  **Important** : L'appareil Voltalis ne peut pas générer une température de chauffage plus élevée que celle définie sur votre radiateur. Pour que le contrôle de la température fonctionne correctement, assurez-vous que le thermostat de votre appareil est réglé sur une température plus élevée que celle définie dans l'application.

  ### Étapes de configuration

  1. Accédez au thermostat physique de votre radiateur (sur le radiateur lui-même)
  2. Réglez-le sur la température maximale que vous souhaitez autoriser (ex: 25°C ou 30°C)
  3. Utilisez ensuite l'intégration Voltalis ou l'application MyVoltalis pour contrôler la température cible dans cette plage

  ### Guide visuel

  Regardez ce guide vidéo de MyVoltalis pour une configuration correcte :

  <video controls src="https://myvoltalis.com/assets/A5-CAQOXgYD.mp4" title="guide"></video>

  *Source vidéo : [MyVoltalis](https://myvoltalis.com/assets/A5-CAQOXgYD.mp4)*

  ### Ce qui se passe si ce n'est pas configuré

  Si le thermostat physique de votre radiateur est réglé à une température inférieure à celle que vous souhaitez dans Home Assistant :
  - Le contrôle de la température ne fonctionnera pas comme prévu
  - Votre radiateur sera limité par le réglage de son thermostat physique
  - Vous n'atteindrez pas la température cible définie dans l'application

</details>


## Entités

L'intégration crée différentes entités selon le type d'appareil et ses capacités :

### Entité climatique

<details>
  <summary>Entité climatique (appareils de chauffage uniquement)</summary>

  - **ID d'entité** : `climate.<device_name>` (ex: `climate.chambre` ou `climate.seche_serviette`)
  - **Type** : Climatisation (Thermostat)
  - **Modes HVAC** :
    - `Off` : Éteindre l'appareil
    - `Heat` : Mode de chauffage manuel
    - `Auto` : Mode de programmation automatique (suit le programme utilisateur ou par défaut)
  - **Modes préset** : Confort, Éco, Absence/Hors-gel, Aucun (arrêt, ou température cible), selon les capacités de l'appareil
  - **Contrôle de la température** : Définir la température cible (7-30°C, par pas de 0,5°C)
    - ⚠️ **Important** : Avant d'utiliser le contrôle de la température, assurez-vous que le thermostat physique de votre radiateur est réglé à une température plus élevée que celle que vous souhaitez. Consultez la section [Configuration du contrôle de température](#important--configuration-du-contrôle-de-température) ci-dessus.
  - **Fonctionnalités** :
    - Activer/désactiver
    - Changer le mode HVAC
    - Définir le mode préset
    - Ajuster la température cible (si supporté)
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

### Entité de chauffe-eau

<details>
  <summary>Entité de chauffe-eau (appareils de chauffage d'eau uniquement)</summary>

  - **ID d'entité** : `water_heater.<device_name>` (ex: `water_heater.chauffe_eau`)
  - **Type** : Chauffe-eau
  - **Modes de fonctionnement** :
    - `Off` : Le chauffe-eau est éteint (aucun chauffage autorisé)
    - `On` : Le chauffe-eau est autorisé à fonctionner (pas un mode de chauffage forcé). Si l'appareil est derrière un relais heures creuses/heures pleines (HC/HP), il ne chauffera que lorsque le relais le permet. Ce mode ne contourne pas le relais et ne force pas le chauffage.
    - `Auto` : Voltalis gère l'état marche/arrêt du chauffe-eau selon son propre calendrier. Cependant, si l'appareil est derrière un relais HC/HP, le relais a toujours la priorité : Voltalis ne peut que permettre ou empêcher le chauffage lorsque le relais est fermé (heures creuses). Voltalis ne peut pas forcer le chauffe-eau à chauffer pendant les heures pleines si le relais est ouvert.
    - `Away` : Le chauffe-eau est éteint pendant une absence. Quitter le mode absence rétablit le mode de fonctionnement précédent.
  - **Fonctionnalités** :
    - Activer/désactiver
    - Changer le mode de fonctionnement
    - Activer ou désactiver le mode absence (`water_heater.set_away_mode`). Il est conservé après un redémarrage de Home Assistant
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>


### Capteurs

<details>
  <summary>Capteur d'énergie journalière</summary>

  - **ID d'entité** : `sensor.<device_name>_energie_journaliere` (ex: `sensor.chambre_energie_journaliere`)
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière de l'appareil, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Fréquence de mise à jour** : Chaque 1 heure
</details>

<details>
  <summary>Capteur d'énergie journalière en heures pleines</summary>

  - **ID d'entité** : `sensor.<device_name>_energie_journaliere_heures_pleines` (ex: `sensor.chambre_energie_journaliere_heures_pleines`)
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière de l'appareil pendant les heures pleines, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur d'énergie journalière en heures creuses</summary>

  - **ID d'entité** : `sensor.<device_name>_energie_journaliere_heures_creuses` (ex: `sensor.chambre_energie_journaliere_heures_creuses`)
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière de l'appareil pendant les heures creuses, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur d'état de santé</summary>

  - **ID d'entité** : `sensor.<device_name>_etat_de_sante` (ex: `sensor.chambre_etat_de_sante`)
  - **Type** : Capteur Enum de diagnostic
  - **Classe de périphérique** : Enum
  - **États** : `Connecté`, `Déconnecté`, `Test en cours`, `Aucune consommation détectée`, `Erreur de communication`
  - **Description** : Indique l'état de santé de l'appareil
  - **Disponibilité** : Créé lorsque les données de santé sont disponibles
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

<details>
  <summary>Capteur du mode actuel</summary>

  - **ID d'entité** : `sensor.<device_name>_mode_actuel` (ex: `sensor.chambre_mode_actuel`)
  - **Type** : Capteur Enum
  - **Classe de périphérique** : Enum
  - **États** : `Confort`, `Économie`, `Protection antigel`, `Température`, `Activé`, `Arrêt`
  - **Description** : Affiche le mode de fonctionnement actuel de l'appareil
  - **Icône** : Change dynamiquement en fonction du mode actuel
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

<details>
  <summary>Capteur de programmation</summary>

  - **ID d'entité** : `sensor.<device_name>_programmation` (ex: `sensor.chambre_programmation`)
  - **Type** : Capteur Enum de diagnostic
  - **Classe de périphérique** : Enum
  - **États** : `Manuel`, `Par défaut`, `Utilisateur`, `Rapide`
  - **Description** : Indique quel type de programmation est actuellement actif
  - **Icône** : Change dynamiquement en fonction du type de programmation
  - **Disponibilité** : Créé lorsque le type de programmation de l'appareil est disponible. Désactivé par défaut : activez-le dans les paramètres de l'entité
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

### Capteurs du système

Les capteurs qui concernent tout le site appartiennent à l'appareil **Voltalis**. Si votre compte Voltalis gère plusieurs sites, cet appareil s'appelle `Voltalis (<id du site>)` et les ID d'entité ci-dessous commencent par `voltalis_<id du site>_` (ex : `sensor.voltalis_1234_puissance_actuelle`).

<details>
  <summary>Capteur de puissance actuelle</summary>

  - **ID d'entité** : `sensor.voltalis_puissance_actuelle`
  - **Type** : Capteur de puissance avec classe d'état mesure
  - **Unité** : W (Watts)
  - **Classe de périphérique** : Puissance
  - **Description** : Affiche la consommation totale de puissance en quasi temps réel de tous vos appareils Voltalis
  - **Disponibilité** : Toujours fourni
</details>

<details>
  <summary>Capteur d'énergie journalière du site</summary>

  - **ID d'entité** : `sensor.voltalis_energie_journaliere`
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière du site, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Disponibilité** : Toujours fourni
</details>

<details>
  <summary>Capteur d'énergie journalière du site en heures pleines</summary>

  - **ID d'entité** : `sensor.voltalis_energie_journaliere_heures_pleines`
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière du site pendant les heures pleines, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur d'énergie journalière du site en heures creuses</summary>

  - **ID d'entité** : `sensor.voltalis_energie_journaliere_heures_creuses`
  - **Type** : Capteur d'énergie
  - **Unité** : Wh (Watt-heures)
  - **Classe de périphérique** : Énergie
  - **Description** : Affiche la consommation énergétique journalière du site pendant les heures creuses, jusqu'à la dernière heure terminée. **Ce n'est pas du temps réel** : la valeur a entre 1 h 05 et 2 h 05 de retard, car Voltalis publie la consommation d'une heure une fois celle-ci terminée. Pour le temps réel, utilisez le capteur de puissance actuelle.
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur de disponibilité de la suspension du délestage</summary>

  - **ID d'entité** : `sensor.voltalis_suspension_du_delestage_disponible_a_partir_de`
  - **Type** : Capteur de date et heure
  - **Description** : Date à partir de laquelle le [bouton de suspension du délestage](#entités-bouton) peut être utilisé à nouveau. Le bouton est disponible si cette date est passée, ou si l'état est « Inconnu » (le bouton n'a jamais été utilisé).
</details>

### Capteurs du contrat énergétique

L'intégration fournit également des capteurs liés à votre contrat d'énergie. `<contract_name>` est le nom du contrat, suivi de sa puissance et de son type :

<details>
  <summary>Capteur de puissance souscrite</summary>

  - **ID d'entité** : `sensor.<contract_name>_puissance_souscrite` (ex: `sensor.mon_contrat_puissance_souscrite`)
  - **Type** : Capteur de puissance apparente
  - **Unité** : kVA (Kilovolt-ampère)
  - **Classe de périphérique** : Puissance apparente
  - **Description** : Affiche votre niveau de puissance souscrite depuis votre contrat d'énergie
  - **Icône** : `mdi:meter-electric`
  - **Fréquence de mise à jour** : Se met à jour lorsque les données du contrat changent
</details>

<details>
  <summary>Capteur du tarif actuel</summary>

  - **ID d'entité** : `sensor.<contract_name>_tarif_actuel` (ex: `sensor.mon_contrat_tarif_actuel`)
  - **Type** : Capteur Enum
  - **États** : `Base`, `Heures pleines`, `Heures creuses`
  - **Description** : Indique la période tarifaire actuelle de votre contrat d'énergie
  - **Icône** : Change dynamiquement en fonction du mode actuel
    - Base : `mdi:sort-calendar-today`
    - Heures pleines : `mdi:sort-calendar-descending`
    - Heures creuses : `mdi:sort-calendar-ascending`
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

<details>
  <summary>Capteur du prix du kWh en option Base</summary>

  - **ID d'entité** : `sensor.<contract_name>_prix_kwh` (ex: `sensor.mon_contrat_prix_kwh`)
  - **Type** : Capteur de prix
  - **Unité** : € (Euro) par kWh
  - **Description** : Affiche le prix du kWh pour un contrat Base
  - **Disponibilité** : Fourni pour les contrats Base
</details>

<details>
  <summary>Capteur du prix actuel du kWh</summary>

  - **ID d'entité** : `sensor.<contract_name>_prix_kwh_actuel` (ex: `sensor.mon_contrat_prix_kwh_actuel`)
  - **Type** : Capteur de prix
  - **Unité** : € (Euro) par kWh
  - **Description** : Affiche le prix actuel par kWh selon le tarif en cours
  - **Icône** : `mdi:currency-eur`
  - **Fréquence de mise à jour** : Chaque 1 minute
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur du prix du kWh en heures pleines</summary>

  - **ID d'entité** : `sensor.<contract_name>_prix_kwh_heures_pleines` (ex: `sensor.mon_contrat_prix_kwh_heures_pleines`)
  - **Type** : Capteur de prix
  - **Unité** : € (Euro) par kWh
  - **Description** : Affiche le prix par kWh pendant les heures pleines
  - **Icône** : `mdi:currency-eur`
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

<details>
  <summary>Capteur du prix du kWh en heures creuses</summary>

  - **ID d'entité** : `sensor.<contract_name>_prix_kwh_heures_creuses` (ex: `sensor.mon_contrat_prix_kwh_heures_creuses`)
  - **Type** : Capteur de prix
  - **Unité** : € (Euro) par kWh
  - **Description** : Affiche le prix par kWh pendant les heures creuses
  - **Icône** : `mdi:currency-eur`
  - **Disponibilité** : Fourni pour les contrats Heures pleines/Heures creuses
</details>

### Entités de sélection

<details>
  <summary>Sélection du préset de l'appareil</summary>

  - **ID d'entité** : `select.<device_name>_prereglage` (ex: `select.chambre_prereglage`)
  - **Type** : Sélection
  - **Options** : Automatique, Activé (si disponible), Confort, Économie, Protection antigel, Température, Arrêt
  - **Description** : Permet de basculer rapidement entre différents modes de fonctionnement pour un appareil individuel
  - **Icône** : Change dynamiquement en fonction du préset sélectionné
  - **Fonctionnalités** :
    - **Automatique** : Retourne l'appareil à la programmation automatique (gérée par Voltalis)
    - **Activé** : Active l'appareil en mode normal (si supporté)
    - **Confort/Économie/Protection antigel** : Active indéfiniment le mode préset sélectionné
    - **Température** : Utilise le paramètre de température cible actuel
      - ⚠️ **Important** : Avant d'utiliser ce préset, assurez-vous que le thermostat physique de votre radiateur est correctement configuré. Consultez la section [Configuration du contrôle de température](#important--configuration-du-contrôle-de-température) ci-dessus.
    - **Arrêt** : Éteint l'appareil
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

<details>
  <summary>Sélection du programme</summary>

  - **ID d'entité** : `select.voltalis_programme` (`select.voltalis_<id du site>_programme` si votre compte gère plusieurs sites)
  - **Type** : Sélection
  - **Description** : Permet de sélectionner des programmes globaux qui s'appliquent à tous les appareils (Aucun programme, Vacances, Absence courte, Boost, ou autres programmes créés dans l'application Voltalis)
  - **Icône** : `mdi:calendar-clock`
  - **Fréquence de mise à jour** : Se met à jour lors des changements de programme
  - **Noms identiques** : si plusieurs programmes ont le même nom, les derniers créés sont suivis de leur numéro, par exemple `Nuit (#42)`
  - **Remarque** : Un seul programme global peut être actif à la fois. La sélection d'un programme peut remplacer les paramètres individuels des appareils.
</details>

### Entités interrupteur

<details>
  <summary>Interrupteur d'appareil</summary>

  - **ID d'entité** : `switch.<device_name>_interrupteur_de_l_appareil` (ex: `switch.chambre_interrupteur_de_l_appareil`)
  - **Type** : Interrupteur
  - **Description** : Contrôle simple marche/arrêt pour l'appareil
  - **Fonctionnalités** :
    - **Activer** : Active l'appareil en mode manuel avec le mode Marche si l'appareil le propose, sinon avec le mode Confort
    - **Désactiver** : Désactive l'appareil en mode manuel tout en conservant les paramètres de mode actuels
  - **Cas d'utilisation** :
    - Contrôle rapide marche/arrêt dans les automatisations
    - Gestion simple de l'alimentation des appareils
    - Intégration avec les assistants vocaux (« Allume le radiateur de la chambre »)
  - **Fréquence de mise à jour** : Chaque 1 minute
</details>

### Entités bouton

<details>
  <summary>Bouton de suspension du délestage</summary>

  - **ID d'entité** : `button.voltalis_suspendre_le_delestage_6_h`
  - **Type** : Bouton
  - **Description** : Arrête le délestage (ou « modulation ») en cours sur tout le site, comme le bouton « Annuler une modulation en cours » de MyVoltalis
  - **Durée de la suspension : 6 heures.** D'après la notice de Voltalis, votre logement n'est plus modulé pendant les 6 heures suivantes. Le délestage reprend ensuite de lui-même.
  - **Limite : une fois toutes les 12 heures.** Après un appui, le bouton est grisé (« Indisponible ») pendant 12 heures, puis se réactive tout seul. Une automatisation qui l'utilise entre-temps n'a aucun effet. Le capteur `sensor.voltalis_suspension_du_delestage_disponible_a_partir_de` donne la date du prochain appui possible. Si Voltalis est injoignable, vous pouvez réessayer après 5 minutes.
  - **Pourquoi cette limite** : le délestage est la raison d'être du service Voltalis. Ses [conditions d'utilisation](https://voltalis.com/cgu) vous permettent de l'interrompre à tout moment, mais demandent un usage raisonnable, et un usage abusif peut mener à la résiliation de votre contrat. N'automatisez pas ce bouton pour éviter tous les délestages.
  - **Remarque** : Voltalis n'indique pas si un délestage est en cours, donc le bouton est aussi disponible quand il n'y en a pas.
</details>

<details>
  <summary>Bouton des données de délestage</summary>

  - **ID d'entité** : `button.voltalis_enregistrer_les_donnees_de_delestage`
  - **Type** : Bouton (diagnostic)
  - **Description** : Écrit les données brutes de Voltalis dans les journaux, pour [nous aider à détecter le délestage](#nous-aider-à-détecter-le-délestage). Il n'arrête pas le délestage, et n'utilise pas les 12 heures du bouton de suspension
  - **Disponibilité** : n'existe que si l'option [**Niveau de log**](#paramètres-avancés) de l'entrée est `debug`
</details>

## Mise à jour des données

L'intégration demande les données aux serveurs de Voltalis à intervalles réguliers : ils n'envoient rien d'eux-mêmes.

| Données | Mise à jour |
|---|---|
| Appareils, programmes | Chaque minute, et juste après une action sur eux |
| État de connexion | Chaque minute |
| Puissance actuelle | Toutes les 10 minutes |
| Énergie | Chaque heure, à la cinquième minute |
| Contrat d'énergie | Chaque jour |

- Un changement d'appareil ou de programme fait dans l'application Voltalis apparaît donc en moins d'une minute.
- Un appareil ajouté à votre compte Voltalis apparaît tout seul en moins d'une minute. Son état de connexion est ajouté dès que Voltalis le fournit, et son énergie à l'heure suivante.
- Si vous désactivez **Activer l'interrogation périodique des changements** dans les options système de l'entrée, utilisez l'action `homeassistant.update_entity` pour mettre à jour les données. Ne le faites pas plus souvent que dans le tableau ci-dessus : Voltalis pourrait limiter votre compte.

## Tableau de bord Énergie

L'intégration publie des **statistiques** horaires pour le tableau de bord Énergie de Home Assistant, avec jusqu'à un an d'historique. Ce sont des statistiques, pas des entités : cherchez-les par leur nom dans les paramètres du tableau de bord.

| Statistique | Contenu |
|---|---|
| `Voltalis énergie` (et `(heures pleines)` / `(heures creuses)`) | Énergie de tous vos appareils Voltalis, par heure (Wh) |
| `Voltalis coût de l'énergie` (et `(heures pleines)` / `(heures creuses)`) | Coût de cette énergie, par heure (€), aux prix actuels de votre contrat |
| `<appareil> énergie` (et `(heures pleines)` / `(heures creuses)`) | Énergie de chaque appareil, par heure (Wh) |

Pour la configurer, allez dans **Paramètres** → **Tableaux de bord** → **Énergie** :

1. Dans **Réseau électrique**, ajoutez une source de consommation et choisissez `Voltalis énergie`. Avec un contrat Heures pleines/Heures creuses, ajoutez plutôt `Voltalis énergie (heures pleines)` et `Voltalis énergie (heures creuses)`, comme deux sources.
2. Pour le coût de chaque source, choisissez l'option qui utilise une entité suivant les coûts totaux, et sélectionnez la statistique `Voltalis coût de l'énergie` correspondante.
3. Dans **Appareils individuels**, ajoutez les statistiques `<appareil> énergie`.

Voltalis publie chaque heure une fois qu'elle est terminée : l'intégration la lit à la cinquième minute de l'heure suivante. La dernière heure affichée s'est donc terminée il y a 1 h 05 à 2 h 05. Les heures manquées pendant un arrêt de Home Assistant sont ajoutées à la mise à jour suivante. Les capteurs « Énergie du jour (1 h de retard) » montrent les mêmes données pour la journée en cours, avec le même retard.

## Dépannage

### Erreurs d'authentification

Si vous rencontrez des erreurs d'authentification :

1. Vérifiez que vos identifiants sont corrects en vous connectant au [site web Voltalis](https://www.voltalis.com)
2. Home Assistant vous demande de vous reconnecter quand Voltalis refuse vos identifiants. Vous pouvez aussi [reconfigurer](#reconfiguration) l'intégration à tout moment
3. Si le problème persiste, supprimez l'intégration et ajoutez-la à nouveau

### Les appareils n'apparaissent pas

Si vos appareils n'apparaissent pas :

1. Assurez-vous que vos appareils sont correctement configurés dans l'application mobile Voltalis
2. Vérifiez que vos appareils sont en ligne et connectés dans l'application Voltalis
3. Attendez une minute : les nouveaux appareils sont ajoutés automatiquement
4. Si les problèmes persistent, consultez les journaux de Home Assistant pour les messages d'erreur : un appareil dont les données sont invalides est ignoré, avec un avertissement

### Supprimer un ancien appareil

Un appareil retiré de votre compte Voltalis reste dans Home Assistant, indisponible : Voltalis peut aussi l'omettre pendant un moment, et le supprimer ferait perdre ses réglages. Pour le supprimer, ouvrez sa page dans **Paramètres** > **Appareils et services**, puis choisissez **⋮** > **Supprimer**. Home Assistant refuse de supprimer un appareil encore utilisé.

### Le site est introuvable

À son démarrage, l'intégration crée une réparation dans **Paramètres** si votre compte Voltalis ne gère plus le site d'une entrée, par exemple après un déménagement. [Reconfigurez](#reconfiguration) l'entrée avec le compte qui gère ce site, ou supprimez-la.

### Problèmes de connexion

Si vous rencontrez des problèmes de connexion :

1. Vérifiez votre connexion Internet
2. Vérifiez que Home Assistant peut accéder aux services externes
3. Vérifiez les journaux de Home Assistant pour les messages d'erreur spécifiques liés à Voltalis

### Affichage des journaux

Pour afficher les journaux détaillés à des fins de dépannage :

1. Allez à **Paramètres** > **Système** > **Journaux**
2. Recherchez « voltalis » pour filtrer les entrées pertinentes
3. Vous pouvez également activer la journalisation de débogage en ajoutant ceci à votre `configuration.yaml` :

```yaml
logger:
  default: info
  logs:
    custom_components.voltalis: debug
```

### Télécharger les diagnostics

Pour [signaler un problème](https://github.com/ppaglier/voltalis-homeassistant/issues), joignez les diagnostics de l'intégration :

1. Allez à **Paramètres** > **Appareils et services** > **Voltalis**
2. À côté de votre entrée, choisissez **⋮** > **Télécharger les diagnostics**

Le fichier contient les options, les dernières données reçues de Voltalis et les dernières erreurs. Vos identifiants, le numéro de votre site, votre fournisseur d'énergie et les noms de vos appareils, programmes et contrat sont masqués. Il contient encore votre consommation, la puissance, les prix et les horaires de votre contrat, et les numéros internes de vos appareils, programmes et contrat : relisez-le avant de le partager.

### Nous aider à détecter le délestage

L'intégration ne sait pas encore reconnaître un délestage en cours. Si vous en remarquez un, vous pouvez nous aider :

1. Réglez l'option **Niveau de log** de l'intégration sur `debug` avant le délestage
2. Pendant le délestage, appuyez sur le bouton **Enregistrer les données de délestage**, qui apparaît avec le niveau `debug`. L'intégration lit les données brutes de Voltalis, une requête à la fois : l'appui prend donc 10 secondes ou plus. Si vous voulez aussi suspendre le délestage, faites-le **ensuite**
3. Téléchargez les journaux complets et copiez les lignes qui contiennent `Load shedding capture`
4. Relisez-les avant de les partager : elles contiennent les noms de vos appareils et des identifiants internes de Voltalis, mais ni votre mot de passe ni votre jeton d'accès
5. Publiez-les dans l'[issue 97](https://github.com/ppaglier/voltalis-homeassistant/issues/97)

## Limites connues

- **L'énergie n'est pas en temps réel** : Voltalis publie chaque heure une fois qu'elle est terminée. Seule la puissance actuelle est proche du temps réel, pour tout le site.
- **Seuls les appareils gérés par Voltalis sont mesurés** : l'intégration ne montre pas la consommation du reste du logement.
- **Une température cible ne peut pas dépasser le thermostat physique** du radiateur. Voir [Configuration du contrôle de température](#important--configuration-du-contrôle-de-température).
- **Le chauffe-eau ne peut pas être forcé à chauffer** : un relais heures pleines/heures creuses a toujours la priorité.
- **Un délestage en cours n'est pas détecté** : Voltalis ne l'indique pas.
- **Une connexion Internet est nécessaire** : les appareils ne peuvent pas être contrôlés en local.
- **Les coûts utilisent les prix actuels de votre contrat**, y compris pour l'historique importé.
- **Pendant un réglage temporaire, l'accélération rapide est limitée** à 2°C au-dessus de la température de confort par défaut : Voltalis ne distingue pas une accélération d'un autre réglage temporaire.

## Suppression

Pour supprimer l'intégration Voltalis :

1. Allez à **Paramètres** > **Appareils et services**
2. Trouvez l'intégration Voltalis
3. Cliquez sur le menu **⋮** et sélectionnez **Supprimer**
4. Confirmez la suppression

Toutes les entités et tous les appareils associés à l'intégration seront supprimés de Home Assistant.

Si vous souhaitez également supprimer les fichiers d'intégration :

1. Supprimez le dépôt depuis **Paramètres** > **Marketplace** (ou **HACS**), ou supprimez manuellement le dossier `voltalis` dans votre répertoire `custom_components`
2. Redémarrez Home Assistant

## Confidentialité des données

Cette intégration communique directement avec l'API Voltalis en utilisant vos identifiants. Vos identifiants sont stockés en clair dans le dossier `.storage` de Home Assistant. C'est une limitation de Home Assistant, qui ne propose pas de stockage chiffré aux intégrations : protégez l'accès à ce dossier et à vos sauvegardes. Aucune donnée n'est envoyée à des tiers autres que les serveurs officiels de Voltalis.

## Appareils pris en charge

Cette intégration prend en charge les radiateurs et les chauffe-eaux gérés par Voltalis. Les autres types d'appareils sont ignorés :

- **Modulateur Voltalis (Fil)** : Modulateurs de chauffage connectés pour radiateurs contrôlés par fil
  - Fournit : Entité climatique, tous les capteurs d'appareil, sélecteur de préset d'appareil, interrupteur d'appareil
- **Modulateur Voltalis (Relais)** : Modulateurs de chauffage connectés pour radiateurs contrôlés par relais
  - Fournit : Entité climatique, tous les capteurs d'appareil, sélecteur de préset d'appareil, interrupteur d'appareil
- **Chauffe-eaux** : Appareils de chauffage d'eau avec modulateurs Voltalis
  - Fournit : Entité chauffe-eau, tous les capteurs d'appareil, sélecteur de préset d'appareil, interrupteur d'appareil

Tous les appareils fournissent une surveillance de la consommation énergétique et de l'état de connexion. Les appareils de chauffage fournissent en plus un contrôle climatique complet avec fonctionnalité de thermostat. Un sélecteur de programme global est également disponible pour contrôler tous les appareils simultanément avec des programmes prédéfinis (Aucun programme, Vacances, Absence courte, Boost, ou autres programmes créés dans l'application Voltalis).

## Actions de service

L'intégration fournit des actions de service avancées pour les entités climatiques afin d'activer des automatisations sophistiquées :

### Définir le mode manuel

Service : `voltalis.set_manual_mode`

Définissez l'appareil en mode manuel avec un préset spécifique ou une température pour une durée définie ou indéfiniment.

**Paramètres :**
- `preset_mode` (optionnel) : Le mode préset à appliquer (`comfort`, `eco`, `away` pour le hors-gel, ou `none` pour éteindre l'appareil), selon les capacités de l'appareil
- `temperature` (optionnel) : Température cible en Celsius, dans les limites des [options](#paramètres-de-température). Si définie, l'appareil utilisera le mode température
- `duration_hours` (optionnel) : Combien de temps rester en mode manuel (en heures, décimales acceptées, par ex. `1.5` pour 1 h 30). Si non spécifié, reste en mode manuel jusqu'à nouvel ordre

**Exemples :**

```yaml
# Définir le mode confort pour 3 heures
service: voltalis.set_manual_mode
target:
  entity_id: climate.chambre
data:
  preset_mode: comfort
  duration_hours: 3

# Définir à 21°C indéfiniment
service: voltalis.set_manual_mode
target:
  entity_id: climate.chambre
data:
  temperature: 21

# Définir le mode économie avec température personnalisée pour 5 heures
service: voltalis.set_manual_mode
target:
  entity_id: climate.seche_serviette
data:
  preset_mode: eco
  temperature: 19.5
  duration_hours: 5
```

### Désactiver le mode manuel

Service : `voltalis.disable_manual_mode`

Retournez l'appareil au mode de programmation automatique (programme utilisateur ou par défaut).

**Exemple :**

```yaml
service: voltalis.disable_manual_mode
target:
  entity_id: climate.chambre
```

### Définir l'accélération rapide

Service : `voltalis.set_quick_boost`

Accélérez rapidement le chauffage pour une courte période. Utile pour un chauffage rapide avant votre arrivée à la maison.

**Paramètres :**
- `temperature` (optionnel) : Température cible pour le mode accélération. Dans les limites des [options](#paramètres-de-température). Si non spécifiée, utilise le mode confort (ou le mode marche), ou augmente la cible de 2°C (jusqu'à 2°C au-dessus de la température confort par défaut au minimum) si l'appareil est en mode température ou n'a aucun de ces deux modes. Pendant un réglage temporaire, par exemple une autre accélération, les augmentations ne se cumulent pas : la cible monte au plus à 2°C au-dessus de la température confort par défaut
- `duration_hours` (optionnel) : Combien de temps accélérer le chauffage (en heures, décimales acceptées, par ex. `0.5` pour 30 min). Par défaut, 2 heures

**Exemples :**

```yaml
# Accélération rapide de 2 heures
service: voltalis.set_quick_boost
target:
  entity_id: climate.chambre

# Accélération à 23°C pour 1 heure
service: voltalis.set_quick_boost
target:
  entity_id: climate.seche_serviette
data:
  temperature: 23
  duration_hours: 1
```

### Utilisation dans les automatisations

Ces actions de service sont particulièrement utiles pour créer des automatisations :

```yaml
automation:
  # Accélérer le chauffage à l'arrivée
  - alias: "Accélérer le chauffage à l'arrivée"
    trigger:
      - platform: zone
        entity_id: person.john
        zone: zone.home
        event: enter
    action:
      - service: voltalis.set_quick_boost
        target:
          entity_id: climate.chambre
        data:
          duration_hours: 2

  # Définir le mode économie la nuit
  - alias: "Mode économie la nuit"
    trigger:
      - platform: time
        at: "22:00:00"
    action:
      - service: voltalis.set_manual_mode
        target:
          entity_id: climate.chambre
        data:
          preset_mode: eco
          duration_hours: 8

  # Retour au mode automatique le matin
  - alias: "Mode automatique le matin"
    trigger:
      - platform: time
        at: "06:00:00"
    action:
      - service: voltalis.disable_manual_mode
        target:
          entity_id: climate.chambre

  # Économiser pendant les heures pleines
  - alias: "Éco pendant les heures pleines"
    trigger:
      - platform: state
        entity_id: sensor.mon_contrat_6_kva_peak_off_peak_tarif_actuel
        to: "peak"
    action:
      - service: voltalis.set_manual_mode
        target:
          entity_id: climate.chambre
        data:
          preset_mode: eco

  - alias: "Retour au planning pendant les heures creuses"
    trigger:
      - platform: state
        entity_id: sensor.mon_contrat_6_kva_peak_off_peak_tarif_actuel
        to: "off-peak"
    action:
      - service: voltalis.disable_manual_mode
        target:
          entity_id: climate.chambre

  # Sélectionner le programme « Vacances » quand l'alarme est activée pour les vacances
  - alias: "Voltalis en vacances"
    trigger:
      - platform: state
        entity_id: alarm_control_panel.maison
        to: "armed_vacation"
    action:
      - service: select.select_option
        target:
          entity_id: select.voltalis_programme
        data:
          option: "quicksettings-longleave"

  # Être averti quand un appareil est déconnecté
  - alias: "Appareil Voltalis déconnecté"
    trigger:
      - platform: state
        entity_id: sensor.chambre_etat_de_sante
        to: "nok"
        for: "00:15:00"
    action:
      - service: notify.notify
        data:
          message: "Le radiateur de la chambre n'est plus connecté à Voltalis"
```

## Options de configuration

Vous pouvez personnaliser le comportement de l'intégration via le menu des options de configuration :

1. Allez dans **Paramètres** > **Appareils et services**
2. Trouvez l'intégration **Voltalis**
3. Cliquez sur **Configurer** (ou le menu trois points > **Configurer**)

### Options disponibles

#### Paramètres de température

Personnalisez les températures par défaut pour les différents modes de fonctionnement :

- **Température minimale du climat** (par défaut : 7.0°C)
  - La température la plus basse que vous pouvez définir pour vos appareils de chauffage
  - Utile si vous souhaitez éviter des températures trop basses

- **Température maximale du climat** (par défaut : 30.0°C)
  - La température la plus élevée que vous pouvez définir pour vos appareils de chauffage
  - Utile si vous souhaitez limiter la température maximale de chauffage

- **Température par défaut** (par défaut : 18.0°C)
  - La température utilisée lorsqu'aucun mode spécifique n'est sélectionné

- **Température absence par défaut** (par défaut : 7.0°C)
  - La température utilisée en mode absence/protection antigel
  - Empêche le gel pendant votre absence

- **Température éco par défaut** (par défaut : 15.5°C)
  - La température utilisée lorsque le mode éco est activé
  - Équilibre entre confort et économies d'énergie

- **Température confort par défaut** (par défaut : 21.0°C)
  - La température utilisée lorsque le mode confort est activé
  - Votre température de confort préférée

- **Température chauffe-eau par défaut** (par défaut : 55.0°C)
  - La température cible pour les chauffe-eaux
  - ⚠️ Minimum recommandé : 55°C pour éviter la prolifération bactérienne (Légionelle)

#### Paramètres avancés

- **Niveau de log** (par défaut : warning)
  - Contrôle la verbosité des logs dans Home Assistant
  - Options : `debug`, `info`, `warning`, `error`, `critical`
  - Utile pour le dépannage ou le débogage
  - Chaque entrée (site) a son propre niveau. Un niveau fixé pour `custom_components.voltalis` dans Home Assistant (`logger` dans `configuration.yaml`, ou **Activer la journalisation de débogage**) le remplace pour toutes les entrées

### Exemples de cas d'usage

**Préréglage maison plus chaude :**
- Confort : 22°C
- Éco : 17°C
- Absence : 10°C

**Préréglage économies d'énergie :**
- Confort : 19°C
- Éco : 14°C
- Absence : 7°C

**Grande plage de température :**
- Min : 5°C
- Max : 28°C

## Inspirations

Ce projet a été inspiré par et construit sur les travaux de :

- [ha-voltalis from jdelahayes](https://github.com/jdelahayes/ha-voltalis)
- [ha-addons from zaosoula](https://github.com/zaosoula/ha-addons)
- [flashbird-homeassistant from gorfo66](https://github.com/gorfo66/flashbird-homeassistant)

## Contribution

Les contributions sont bienvenues ! Veuillez vous assurer de suivre les [directives de contribution](CONTRIBUTING.md) pour ouvrir un problème ou soumettre une demande d'extraction. Les problèmes ne respectant pas les directives peuvent être fermés immédiatement.

## Licence

Ce projet est sous [licence MIT](LICENSE).
