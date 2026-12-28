# Game Specification

Status: accepted decisions and explicitly open decisions. This document is authoritative for implementation.

## 1. Product and platform
- Genre: real-time/strategy game inspired by large-scale World War II strategy games.
- Platform: Android.
- Mode: fully offline, single-player, against countries controlled by game AI.
- No online multiplayer or mandatory network service.
- The project starts from zero; previous game implementation/data are not part of this repository.

## 2. Initial map
- Version one contains one continent-sized map.
- The choice between Europe and Asia is still open and must not be assumed by implementation agents.
- Terrain types currently defined: plains, highlands, and mountains.

## 3. Population and economy
- Population consists of soldiers and workers.
- Workers produce gold and reproduce approximately 30% faster than soldiers.
- Population growth follows a logistic-growth model.
- Workers cannot be converted into soldiers.
- Maximum population capacity increases through city construction and captured regions.
- Each city level adds 25,000 population capacity; a city can reach at most level 4.
- Retreating forces lose 25% of their retreating force.

## 4. Military units and territory
- Ground units include infantry, tanks, and artillery.
- Naval units include battleships, aircraft carriers, and submarines.
- Aircraft include combat/support aircraft.
- Aircraft may support ground forces and engage enemy aircraft, naval fleets, and ground military structures.
- Aircraft cannot capture territory or change territorial ownership.
- Only ground forces can capture territory and change ownership.

## 5. Buildings and defenses
- Building categories include cities, ports, factories, defensive posts, missile silos, and surface-to-air missile (SAM) systems.
- Construction cost increases with each additional building of the same type, except missile silos.
- Missile silo reload interval: 10 seconds.
- SAM engagement range: 70–150 (the unit of distance must be defined by the game simulation).
- SAM reload interval: 7.5 seconds.

## 6. Strategic weapons
- Atom bomb base cost: 750,000.
- Hydrogen bomb base cost: 5,000,000.
- MIRV base cost: 25,000,000; its cost increases with each launch.
- Construction and launch require sufficient money for both the weapon and the launcher firing cost.
- SAM interception probabilities:
  - Atom bomb: 100%.
  - Hydrogen bomb: 80%.
  - MIRV: 50% per warhead.
- The exact launcher firing cost, damage model, blast radius, and unit of range remain open until specified.

## 7. Diplomacy
- Alliances have a default duration of five minutes.
- The game warns both parties 30 seconds before expiration so they can renew.
- If renewal is declined or not completed before expiration, the alliance expires.
- A new alliance request may be sent after expiration.

## 8. Open product/technical decisions
The following must be resolved before the affected systems are implemented:
- Europe or Asia for the first map.
- Game engine and programming language.
- Exact simulation clock/speed and whether battles are fully real-time or use discrete ticks.
- Distance unit for SAM range and movement.
- Exact building costs, except values explicitly fixed above.
- Exact nuclear launcher firing cost and damage/effects.
- Detailed aircraft roster and combat statistics.
- Detailed AI difficulty levels and decision architecture.

Agents must preserve all accepted decisions and mark unresolved items as open questions rather than inventing values.
