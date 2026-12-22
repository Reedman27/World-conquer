# World Conqueror

> **If you are reading this on Forgejo, you cannot commit or do anything here, as these repositories are mirrors. Go to [https://github.com/Reedman27/World-conquer](https://github.com/Reedman27/World-conquer) instead.**

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-browser%20version-E34F26?logo=html5&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2E8B57)

**World Conqueror is a country conquest and diplomacy game.** Build an army,
sign pacts, spy on your rivals, gang up on the leader (or get ganged up on),
and take the world one province at a time.

It comes in three single-file versions with no dependencies: a terminal game in
Python, and two browser versions you open straight from disk. The terminal game
and the turn-based browser game play by the same rules.

| | |
|---|---|
| **Play in a terminal** | `python3 world_conqueror.py` |
| **Play in a browser** | Open [`world_conqueror.html`](world_conqueror.html) (turn-based) or [`world_conqueror_non_turn_based.html`](world_conqueror_non_turn_based.html) (real-time) |
| **Know the rules** | [Features](#features) · [Versions](#versions) |

---

## Features

**Conquest**
- 45 countries, including the post-Soviet states, on a land and sea
  adjacency map
- Geography matters: attacks must be land-adjacent, or you need a navy for an
  overseas invasion
- Territory-level combat: conquer one province at a time, not whole nations in
  one hit
- Last stands: a nation's final territory defends at ×1.25, and the first win
  against it only breaches its defences. A second win within 4 turns finishes it
- Continental offensives: strike every reachable territory on one continent at
  once, with your army split across the fronts
- Unit types (infantry, navy, air, nukes) with a rock-paper-scissors counter
  system

**Diplomacy and intrigue**
- AI opponents that build, ally, sign pacts, hold grudges, and gang up on the
  leader
- Non-aggression pacts, alliances, and mergers into new nations
- 15 formable nations: hold every territory the Soviet Union, the European
  Union, the Ottoman Empire, the Baltic Union and the rest need, and proclaim
  them for a big boost. AI nations race you for them
- Espionage: spy on rivals to see their true stats, or sabotage them
- Fog of war: rivals you haven't spied on show only fuzzy estimates of their
  strength

**Politics and research**
- 32 countries, each with a leader, an approval rating and a government:
  democracy, communism, fascism, monarchism or neutral
- Ideology support shifts over time, and decision events (political crises and
  more) make you pick how to respond
- Campaign for your ideology, suppress a rival one, or change your government
  outright
- Civil wars: an unstable country torn between ideologies can split, with
  rebels taking half its provinces and part of its army
- An 11-technology research tree: research institutes, industrialization,
  better infantry, navy and air units, fortifications, cyber warfare, radar,
  and a nuclear program leading to ICBMs
- The nuclear powers start with warheads. Stockpiles are capped by game length,
  and nuclear powers usually retaliate

**Game setup**
- Easy, normal and hard difficulty
- A configurable turn limit
- Eight objectives to choose from: World Conquest, Economic Power, Grand
  Alliance, Nation Builder (form a nation you pick), Tech Supremacy,
  Superpower, Survival or Sandbox. If nobody wins first, the strongest power
  at the turn limit takes it
- Autosave every turn, plus manual save

## Versions

| File | How you play | Saves |
|---|---|---|
| `world_conqueror.py` | Turn-based, in the terminal, with colour output and ASCII-art event cards | `worldconqueror_save.json` in the current folder (autosaved each turn) |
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

Pick an objective, a difficulty and a turn limit, then choose your country by
name or abbreviation (`list` shows them again). If a save file is found, you're
asked whether to load it or start a new game. A loaded game carries on in the
same turn, without paying its income twice. Saves from before the December
2026 update can't be loaded.

**Browser versions.** Download or clone the repository and open either `.html`
file in a modern browser. They work offline, except for the web fonts, which
load from Google Fonts when you're online.

---

## Development & AI Assistance

World Conqueror was developed with substantial assistance from Anthropic's
Claude AI models, Claude Opus (including Opus 5.6) and Claude Sonnet 5.5.

These models assisted with software architecture, implementation, debugging,
code reviews, testing, documentation, and ongoing development.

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
the others. As of December 2026 the terminal game was brought back in line
with the turn-based browser game. The real-time version keeps its own timings
(days and months instead of turns).

## License and credits

World Conqueror is released under the GNU Affero General Public License v3.0.
See [LICENSE](LICENSE). Made by Reedman27, © 2026.

The older, much jankier prototype lives on in
[uno-conquer](https://github.com/Reedman27/uno-conquer).
