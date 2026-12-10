# World Conqueror

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-browser%20version-E34F26?logo=html5&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2E8B57)

**World Conqueror is a country conquest and diplomacy game.** Build an army,
sign pacts, spy on your rivals, gang up on the leader (or get ganged up on),
and take the world one province at a time.

It comes in three single-file versions with no dependencies: a terminal game in
Python, and two browser versions you open straight from disk.

| | |
|---|---|
| **Play in a terminal** | `python3 world_conqueror.py` |
| **Play in a browser** | Open [`world_conqueror.html`](world_conqueror.html) (turn-based) or [`world_conqueror_non_turn_based.html`](world_conqueror_non_turn_based.html) (real-time) |
| **Know the rules** | [Features](#features) · [Versions](#versions) |

---

## Features

**Conquest**
- Geography matters: attacks must be land-adjacent, or you need a navy for an
  overseas invasion
- Territory-level combat: conquer one province at a time, not whole nations in
  one hit
- Unit types (infantry, navy, air, nukes) with a rock-paper-scissors counter
  system

**Diplomacy and intrigue**
- AI opponents that build, ally, sign pacts, hold grudges, and gang up on the
  leader
- Non-aggression pacts, alliances, and mergers into new nations
- Espionage: spy on rivals to see their true stats, or sabotage them
- Fog of war: rivals you haven't spied on show only fuzzy estimates of their
  strength

**Politics and research**
- 32 countries, each with a leader, an approval rating and a government:
  democracy, communism, fascism, monarchism or neutral
- Ideology support shifts over time, and decision events (political crises and
  more) make you pick how to respond
- Civil wars: an unstable country torn between ideologies can split, with
  rebels taking half its provinces and part of its army
- An 11-technology research tree: research institutes, industrialization,
  better infantry, navy and air units, fortifications, cyber warfare, radar,
  and a nuclear program leading to ICBMs

**Game setup**
- Easy, normal and hard difficulty
- A configurable turn limit
- Multiple victory conditions: conquest, economic, alliance dominance, or
  turn-limit score
- Save and load your game

## Versions

| File | How you play | Saves |
|---|---|---|
| `world_conqueror.py` | Turn-based, in the terminal, with colour output and ASCII-art event cards | `worldconqueror_save.json` in the current folder |
| `world_conqueror.html` | Turn-based, in the browser | Your browser's local storage |
| `world_conqueror_non_turn_based.html` | Real-time with a game clock: pause, 1×, 2×, 5× or 15× speed; economy, politics and diplomacy tick monthly | Your browser's local storage |

---

## Getting started

**Terminal version.** You need Python 3. Nothing to install.

```bash
git clone https://github.com/Reedman27/World-conquer.git
cd World-conquer
python3 world_conqueror.py
```

Pick a difficulty and a turn limit, then choose your country. If a save file is
found, you're asked whether to load it or start a new game.

**Browser versions.** Download or clone the repository and open either `.html`
file in a modern browser. They work offline, except for the web fonts, which
load from Google Fonts when you're online.

---

## Contributing

Bug reports, balance feedback, ideas and pull requests are welcome. Keep each
version a single file with no dependencies.

## Bugs and support

- **Found a bug or have an idea?** [Open an issue](https://github.com/Reedman27/World-conquer/issues).
- World Conqueror is a personal project maintained in spare time. Help is
  best-effort and there's no support SLA.

## Project status

World Conqueror is playable in all three versions. The three versions are
separate files, so a feature or balance change in one isn't automatically in
the others.

## License and credits

World Conqueror is released under the GNU Affero General Public License v3.0.
See [LICENSE](LICENSE). Made by Reedman27, © 2026.

The older, much jankier prototype lives on in
[uno-conquer](https://github.com/Reedman27/uno-conquer).
