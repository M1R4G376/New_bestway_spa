# Projet Bestway Hydrojet Pro — récapitulatif technique

Dernière mise à jour : 29 novembre 2026  
Dépôt de travail : [Estcool9/New_bestway_spa](https://github.com/Estcool9/New_bestway_spa)  
Branche : `feat/hydrojet-pro-local-gizwits`  
PR vers le projet d’origine : [M1R4G376/New_bestway_spa#38](https://github.com/M1R4G376/New_bestway_spa/pull/38)

## Objectif

Conserver l'intégration Bestway existante (compte Bestway Connect et ancienne méthode visitor-ID), tout en ajoutant une communication locale pour le Bestway Hydrojet Pro. L'objectif est de ne pas dépendre du cloud Bestway lorsque le contrôleur est joignable sur le réseau local.

## Ce qui a été ajouté ou modifié

- Client local Gizwits GAgent : découverte UDP sur le port 12414 et commandes/états TCP sur le port 12416.
- Décodage du datapoint Hydrojet Pro observé en packet version 4.
- Sélection automatique du transport local pour les entrées Bestway Connect disposant de l'adresse MAC du spa ; repli sur le cloud si la découverte et la lecture initiales échouent.
- Commandes locales pour alimentation, chauffage, filtration, hydrojet, bulles/vague et température cible.
- Confirmation des commandes par ACK GAgent puis lecture réelle de l'état. Une commande non confirmée déclenche une erreur Home Assistant au lieu d'être présentée comme réussie.
- Retour du snapshot complet qui a confirmé l'écriture et publication directe dans le DataUpdateCoordinator. Cela évite de relancer immédiatement une deuxième lecture qui pouvait brièvement réintroduire l'ancien état dans l'interface (clignotement ON → OFF → ON).
- Conservation des entités et du domaine d'intégration existants : `new_bestway_spa`.
- Température locale réglée par pas d'un degré sur les deux entités `number` et `climate`. Le chemin cloud conserve son pas historique de 0,5 °C.
- API Climate mise à jour vers `native_current_temperature`, `native_target_temperature` et `native_temperature_unit`, avec retrait des avertissements de dépréciation Home Assistant.
- Notes de protocole, plan de validation matérielle, tests automatisés et workflow CI.

## Fichiers principaux

| Fichier | Rôle |
|---|---|
| `custom_components/new_bestway_spa/local_api.py` | Découverte, session GAgent, lecture, écriture et confirmation des états Hydrojet Pro |
| `custom_components/new_bestway_spa/__init__.py` | Choix du transport local puis repli cloud |
| `custom_components/new_bestway_spa/switch.py` | Commandes marche/arrêt et synchronisation sans seconde lecture immédiate |
| `custom_components/new_bestway_spa/select.py` | Niveaux de bulles Off/L1/L2 |
| `custom_components/new_bestway_spa/number.py` | Consigne de température en degrés entiers sur LAN |
| `custom_components/new_bestway_spa/climate.py` | Thermostat, pas de 1 °C sur LAN et API native récente de Home Assistant |
| `custom_components/new_bestway_spa/manifest.json` | Version expérimentale `1.6.0-beta.3` |
| `tests/test_local_api.py` | Tests du protocole et de l'encodage |
| `docs/PROTOCOL.md` | Notes sur les trames et datapoints observés |
| `docs/HYDROJET_PRO_LAN.md` | Installation et fonctionnement du backend local |
| `docs/TEST_PLAN.md` | Vérifications automatisées et matérielles |
| `docs/PROJECT_RECAP.md` | Ce récapitulatif |

## Matériel observé et limites

La compatibilité a été observée sur un seul Bestway Hydrojet Pro :
- Wi-Fi firmware : `04X3000B`
- MCU : `D3071011`
- TRD : `P3A30005`
- protocole : Gizwits GAgent, packet version 4

Le propriétaire a confirmé que les commandes physiques du spa fonctionnent. Le symptôme restant était visuel dans Home Assistant. Le correctif de synchronisation a été déployé ; il reste à confirmer sur l'interface qu'il a supprimé le bref retour à OFF après une activation.

Aucune compatibilité n'est garantie pour d'autres versions matérielles Hydrojet Pro ni pour les autres modèles Bestway. Le protocole est déduit des échanges observés, pas d'une spécification publique Bestway.

## Vérification logicielle connue

Au 29 novembre 2026 :
- 9 tests unitaires du protocole passent.
- `compileall` passe.
- Hassfest passe.
- Le contrôle HACS de la PR échoue uniquement parce que le dépôt fork n'a pas les Issues activées et n'a aucun topic valide.
- Home Assistant Container 2026.11.3 charge l'intégration `new_bestway_spa`.
- Version déployée sur l'instance du propriétaire : `1.6.0-beta.3`.

## Déploiement actuel

Le composant expérimental est déployé manuellement dans `custom_components/new_bestway_spa` sur Home Assistant. Une sauvegarde antérieure au correctif de synchronisation est conservée sur la machine Home Assistant.

Le tableau de bord Jardin a été restauré à sa disposition d'origine (Ampoules, Portail, Bassin, Spa). Seules les références aux entités factices du bloc Spa ont été remplacées par les véritables entités. Aucun bloc de diagnostic, historique ou entretien supplémentaire n'est laissé dans le tableau de bord.

## Fork personnel et Marketplace Home Assistant

Le fork public `Estcool9/New_bestway_spa` existe déjà et le backend Hydrojet Pro se trouve sur la branche de développement ci-dessus. Il est suffisamment différent pour être distribué comme dépôt communautaire personnalisé : le changement principal est un nouveau transport LAN pour un modèle précis, en plus du support cloud existant.

Le Marketplace Home Assistant accepte les dépôts GitHub publics contenant un `hacs.json` valide et la structure d'intégration attendue. Le fork possède déjà ce fichier et la structure attendue. La branche de développement n'est toutefois pas encore intégrée à `main` ni publiée dans une release : ajouter maintenant l'URL du fork au Marketplace ne doit donc pas être considéré comme un moyen d'installer automatiquement cette branche. Après validation, fusionner la branche dans `main`, publier une pré-release, puis ajouter `Estcool9/New_bestway_spa` dans **Settings → Marketplace → Add from link**. Le Marketplace crée ensuite une entité de mise à jour. Ne pas installer simultanément deux copies du domaine `new_bestway_spa`.

Le Marketplace communautaire n'est pas une validation officielle par Home Assistant. Le code est exécuté au sein de Home Assistant et doit être considéré comme du code communautaire.

## Prochaines étapes

1. Vérifier sur l'interface que le thermostat propose uniquement des pas de 1 °C et non 0,5 °C.
2. Confirmer que le switch ne clignote plus après une activation.
3. Vérifier dans les journaux que les avertissements Climate dépréciés ont disparu.
4. Si les tests sont concluants, fusionner la branche expérimentale dans le `main` du fork personnel et créer une pré-release installable via le Marketplace.
5. Conserver la PR #38 ouverte vers le dépôt d'origine et attendre sa revue avant toute intégration upstream.

## Confidentialité

Ne jamais publier le MAC du spa, l'adresse IP privée, les identifiants Bestway, les jetons ou les données réseau personnelles dans les issues, les PR ou les journaux publics.
