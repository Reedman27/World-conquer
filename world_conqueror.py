#!/usr/bin/env python3
"""
World Conqueror
A turn-based country conquest / diplomacy game — single file, no dependencies.
This terminal version plays by the same rules as world_conqueror.html.

Features:
  - 45 countries on a land/sea adjacency map; attacks must be land-adjacent or need a navy
  - Territory-level combat, with a last stand: a nation's final territory must be beaten twice
  - Unit types (infantry / navy / air / nukes) with a rock-paper-scissors counter system
  - Continental offensives that hit every reachable territory on one continent at once
  - AI opponents that build, research, ally, sign pacts, hold grudges, and gang up on the leader
  - Non-aggression pacts, alliances, mergers, and 15 formable nations (Soviet Union, EU, ...)
  - Espionage and fog of war
  - Politics: governments, ideologies, elections, coups, civil wars, decision events
  - An 11-technology research tree, a capped nuclear stockpile, and nuclear retaliation
  - 8 objectives: conquest, economic, alliance, nation builder, tech, superpower, survival, sandbox
  - Easy / normal / hard, configurable turn limit, autosave and manual save / load
"""

import random
import sys
import time
import json
import os
from collections import defaultdict

# ----------------------------------------------------------------------------
# Color helpers (ANSI escape codes — supported by most modern terminals)
# ----------------------------------------------------------------------------

class Col:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    ORANGE = "\033[38;5;208m"
    GREY = "\033[38;5;245m"


def c(text, *codes):
    return "".join(codes) + str(text) + Col.RESET


# ----------------------------------------------------------------------------
# ASCII art — little Oregon-Trail-style "event cards" for big moments
# ----------------------------------------------------------------------------

MUSHROOM_CLOUD = [
    (r"          ___             ", Col.GREY),
    (r"       .-'   `-.          ", Col.GREY),
    (r"     .'  .-'''-. `.       ", Col.YELLOW),
    (r"    /  .'  ___  `. \      ", Col.ORANGE),
    (r"   |  /  .'   `.  \ |     ", Col.RED),
    (r"   | |  |  ☢  |  | |     ", Col.RED),
    (r"   |  \  `.___.'  / |     ", Col.ORANGE),
    (r"    \  `.       .'  /     ", Col.YELLOW),
    (r"     `.  `-----'  .'      ", Col.GREY),
    (r"       `-.     .-'        ", Col.GREY),
    (r"          |   |           ", Col.DIM),
    (r"          |   |           ", Col.DIM),
    (r"         .|   |.          ", Col.DIM),
    (r"        / |   | \         ", Col.DIM),
    (r"       '--'   '--'        ", Col.DIM),
]

TROPHY_ART = [
    (r"      ___________       ", Col.YELLOW),
    (r"      \\  ..  ..  //     ", Col.YELLOW),
    (r"       \\        //      ", Col.YELLOW),
    (r"        )      (        ", Col.YELLOW),
    (r"       /  WIN!  \       ", Col.BOLD + Col.YELLOW),
    (r"      /__________\      ", Col.YELLOW),
    (r"           ||            ", Col.GREY),
    (r"         ~~~~~~~        ", Col.GREY),
]

SKULL_ART = [
    (r"       _____        ", Col.WHITE),
    (r"      /     \       ", Col.WHITE),
    (r"     | () () |      ", Col.RED),
    (r"      \  ^  /       ", Col.WHITE),
    (r"       |||||        ", Col.WHITE),
    (r"       |||||        ", Col.GREY),
]


def print_art(art):
    for line, color in art:
        print(c(line, color))


def nuke_flash():
    """A quick colored 'flash' effect before the mushroom cloud renders."""
    frames = [Col.WHITE, Col.YELLOW, Col.ORANGE, Col.RED]
    for color in frames:
        sys.stdout.write("\r" + c("*" * 40, color))
        sys.stdout.flush()
        time.sleep(0.06)
    print()


# ----------------------------------------------------------------------------
# "Corner popup" notifications — small right-aligned boxed call-outs so
# important stuff (attacks on you, proposals, events) stands out from the
# scrolling log instead of blending into it.
# ----------------------------------------------------------------------------

TERMINAL_WIDTH = 78


def print_popup(lines, title=None, color=Col.CYAN):
    """Render a small boxed notification, right-aligned like a corner toast."""
    content = ([title] if title else []) + list(lines)
    box_inner = max((len(l) for l in content), default=10) + 2
    indent = max(0, TERMINAL_WIDTH - box_inner - 2)
    pad = " " * indent
    print(pad + c("╭" + "─" * box_inner + "╮", color))
    if title:
        print(pad + c("│ " + c(title, Col.BOLD) + " " * (box_inner - 2 - len(title)) + " │", color))
        print(pad + c("├" + "─" * box_inner + "┤", color))
    for l in lines:
        print(pad + c("│ " + l.ljust(box_inner - 2) + " │", color))
    print(pad + c("╰" + "─" * box_inner + "╯", color))


class NotificationCenter:
    """Queues up little events during a turn so they can be flushed as a
    batch of popups at a natural break point, instead of interrupting
    whatever's currently printing."""

    def __init__(self):
        self.queue = []  # list of (title, [lines], color)

    def push(self, title, lines, color=Col.CYAN):
        self.queue.append((title, lines if isinstance(lines, list) else [lines], color))

    def flush(self):
        if not self.queue:
            return
        for title, lines, color in self.queue:
            print_popup(lines, title=title, color=color)
        self.queue.clear()


# ----------------------------------------------------------------------------
# Menu helpers — numbered submenus rendered as boxes
# ----------------------------------------------------------------------------

def print_menu_box(title, options):
    """options: list of (key, label) tuples. Renders a boxed numbered menu."""
    lines = [f"[{key}] {label}" for key, label in options]
    width = max(len(title), max((len(l) for l in lines), default=10)) + 2
    print(c("╔" + "═" * width + "╗", Col.BOLD, Col.CYAN))
    print(c("║ " + title.ljust(width - 1) + "║", Col.BOLD, Col.CYAN))
    print(c("╠" + "═" * width + "╣", Col.BOLD, Col.CYAN))
    for l in lines:
        print(c("║ " + l.ljust(width - 1) + "║", Col.CYAN))
    print(c("╚" + "═" * width + "╝", Col.BOLD, Col.CYAN))


def menu_choice(title, options, allow_back=True):
    """options: list of (key, label). Returns the chosen key (str), or None
    if the user backs out / enters something invalid."""
    opts = list(options)
    if allow_back:
        opts = opts + [("0", "Back")]
    print_menu_box(title, opts)
    choice = input("> ").strip().lower()
    valid_keys = {k.lower() for k, _ in opts}
    if choice in valid_keys:
        if allow_back and choice == "0":
            return None
        return choice
    print(c("Invalid choice.", Col.YELLOW))
    return None


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------

COUNTRIES_DATA = {
    "United States":  {"short_name": "US", "flag": "🇺🇸", "population": 330_000_000, "resources": 100, "military": 70, "nukes": 10},
    "Canada":         {"short_name": "CA", "flag": "🇨🇦", "population": 38_000_000, "resources": 80, "military": 40},
    "Mexico":         {"short_name": "MX", "flag": "🇲🇽", "population": 128_000_000, "resources": 60, "military": 30},
    "France":         {"short_name": "FR", "flag": "🇫🇷", "population": 65_000_000, "resources": 75, "military": 50, "nukes": 3},
    "Germany":        {"short_name": "DE", "flag": "🇩🇪", "population": 83_000_000, "resources": 90, "military": 60},
    "Japan":          {"short_name": "JP", "flag": "🇯🇵", "population": 125_000_000, "resources": 85, "military": 55},
    "Brazil":         {"short_name": "BR", "flag": "🇧🇷", "population": 214_000_000, "resources": 70, "military": 45},
    "India":          {"short_name": "IN", "flag": "🇮🇳", "population": 1_400_000_000, "resources": 75, "military": 65},
    "China":          {"short_name": "CN", "flag": "🇨🇳", "population": 1_450_000_000, "resources": 95, "military": 80, "nukes": 3},
    "Russia":         {"short_name": "RU", "flag": "🇷🇺", "population": 148_000_000, "resources": 95, "military": 90, "nukes": 15},
    "Australia":      {"short_name": "AU", "flag": "🇦🇺", "population": 26_000_000, "resources": 80, "military": 35},
    "United Kingdom": {"short_name": "UK", "flag": "🇬🇧", "population": 67_000_000, "resources": 85, "military": 55, "nukes": 2},
    "Italy":          {"short_name": "IT", "flag": "🇮🇹", "population": 59_000_000, "resources": 70, "military": 45},
    "Spain":          {"short_name": "ES", "flag": "🇪🇸", "population": 47_000_000, "resources": 65, "military": 40},
    "South Korea":    {"short_name": "KR", "flag": "🇰🇷", "population": 52_000_000, "resources": 80, "military": 55},
    "North Korea":    {"short_name": "KP", "flag": "🇰🇵", "population": 26_000_000, "resources": 40, "military": 50},
    "Indonesia":      {"short_name": "ID", "flag": "🇮🇩", "population": 275_000_000, "resources": 65, "military": 40},
    "Saudi Arabia":   {"short_name": "SA", "flag": "🇸🇦", "population": 36_000_000, "resources": 85, "military": 50},
    "Iran":           {"short_name": "IR", "flag": "🇮🇷", "population": 88_000_000, "resources": 60, "military": 55},
    "Turkey":         {"short_name": "TR", "flag": "🇹🇷", "population": 85_000_000, "resources": 65, "military": 55},
    "Egypt":          {"short_name": "EG", "flag": "🇪🇬", "population": 105_000_000, "resources": 55, "military": 45},
    "South Africa":   {"short_name": "ZA", "flag": "🇿🇦", "population": 60_000_000, "resources": 60, "military": 35},
    "Nigeria":        {"short_name": "NG", "flag": "🇳🇬", "population": 220_000_000, "resources": 50, "military": 35},
    "Argentina":      {"short_name": "AR", "flag": "🇦🇷", "population": 46_000_000, "resources": 60, "military": 30},
    "Poland":         {"short_name": "PL", "flag": "🇵🇱", "population": 38_000_000, "resources": 60, "military": 40},
    "Ukraine":        {"short_name": "UA", "flag": "🇺🇦", "population": 52_000_000, "resources": 45, "military": 45},
    "Netherlands":    {"short_name": "NL", "flag": "🇳🇱", "population": 17_000_000, "resources": 70, "military": 30},
    "Sweden":         {"short_name": "SE", "flag": "🇸🇪", "population": 10_000_000, "resources": 80, "military": 45},
    "Israel":         {"short_name": "IL", "flag": "🇮🇱", "population": 9_000_000, "resources": 55, "military": 35, "nukes": 1},
    "Pakistan":       {"short_name": "PK", "flag": "🇵🇰", "population": 240_000_000, "resources": 50, "military": 50},
    "Vietnam":        {"short_name": "VN", "flag": "🇻🇳", "population": 98_000_000, "resources": 50, "military": 35},
    "Thailand":       {"short_name": "TH", "flag": "🇹🇭", "population": 72_000_000, "resources": 55, "military": 30},
    "Belarus":        {"short_name": "BY", "flag": "🇧🇾", "population": 10_200_000, "resources": 40, "military": 25},
    "Kazakhstan":     {"short_name": "KZ", "flag": "🇰🇿", "population": 16_800_000, "resources": 45, "military": 25},
    "Uzbekistan":     {"short_name": "UZ", "flag": "🇺🇿", "population": 20_900_000, "resources": 35, "military": 20},
    "Turkmenistan":   {"short_name": "TM", "flag": "🇹🇲", "population": 3_700_000, "resources": 30, "military": 10},
    "Tajikistan":     {"short_name": "TJ", "flag": "🇹🇯", "population": 5_300_000, "resources": 20, "military": 10},
    "Kyrgyzstan":     {"short_name": "KG", "flag": "🇰🇬", "population": 4_400_000, "resources": 20, "military": 8},
    "Georgia":        {"short_name": "GE", "flag": "🇬🇪", "population": 5_400_000, "resources": 25, "military": 12},
    "Armenia":        {"short_name": "AM", "flag": "🇦🇲", "population": 3_400_000, "resources": 22, "military": 12},
    "Azerbaijan":     {"short_name": "AZ", "flag": "🇦🇿", "population": 7_200_000, "resources": 30, "military": 15},
    "Moldova":        {"short_name": "MD", "flag": "🇲🇩", "population": 4_400_000, "resources": 18, "military": 8},
    "Lithuania":      {"short_name": "LT", "flag": "🇱🇹", "population": 3_700_000, "resources": 25, "military": 10},
    "Latvia":         {"short_name": "LV", "flag": "🇱🇻", "population": 2_700_000, "resources": 25, "military": 8},
    "Estonia":        {"short_name": "EE", "flag": "🇪🇪", "population": 1_600_000, "resources": 22, "military": 6},
}

# Land/short-sea adjacency graph (stylized, not 100% geographically literal —
# built for a fun, connected map rather than a strict atlas).
ADJACENCY_EDGES = [
    ("United States", "Canada"), ("United States", "Mexico"), ("Mexico", "Brazil"),
    ("Brazil", "Argentina"), ("France", "Germany"), ("France", "United Kingdom"),
    ("France", "Spain"), ("France", "Italy"), ("Germany", "Russia"),
    ("Germany", "Poland"), ("Germany", "Netherlands"), ("Poland", "Ukraine"),
    ("Sweden", "Germany"), ("Russia", "China"), ("Russia", "India"),
    ("Russia", "Ukraine"), ("Russia", "North Korea"), ("China", "India"),
    ("China", "Japan"), ("China", "North Korea"), ("China", "Vietnam"),
    ("China", "Pakistan"), ("India", "Pakistan"), ("North Korea", "South Korea"),
    ("South Korea", "Japan"), ("Indonesia", "Vietnam"), ("Indonesia", "Australia"),
    ("Vietnam", "Thailand"), ("Thailand", "Indonesia"), ("Pakistan", "Iran"),
    ("Iran", "Turkey"), ("Iran", "Saudi Arabia"), ("Turkey", "Ukraine"),
    ("Turkey", "Egypt"), ("Saudi Arabia", "Egypt"), ("Egypt", "Israel"),
    ("South Africa", "Nigeria"), ("Russia", "Belarus"), ("Russia", "Kazakhstan"),
    ("Russia", "Estonia"), ("Russia", "Latvia"), ("Russia", "Lithuania"),
    ("Russia", "Georgia"), ("Russia", "Azerbaijan"), ("Belarus", "Poland"),
    ("Belarus", "Ukraine"), ("Belarus", "Lithuania"), ("Belarus", "Latvia"),
    ("Lithuania", "Poland"), ("Lithuania", "Latvia"), ("Latvia", "Estonia"),
    ("Moldova", "Ukraine"), ("Georgia", "Armenia"), ("Georgia", "Azerbaijan"),
    ("Georgia", "Turkey"), ("Armenia", "Turkey"), ("Armenia", "Azerbaijan"),
    ("Armenia", "Iran"), ("Azerbaijan", "Iran"), ("Kazakhstan", "China"),
    ("Kazakhstan", "Uzbekistan"), ("Kazakhstan", "Kyrgyzstan"), ("Kazakhstan", "Turkmenistan"),
    ("Uzbekistan", "Turkmenistan"), ("Uzbekistan", "Tajikistan"), ("Uzbekistan", "Kyrgyzstan"),
    ("Tajikistan", "Kyrgyzstan"), ("Tajikistan", "China"), ("Kyrgyzstan", "China"),
    ("Turkmenistan", "Iran"),
]

# Formable nations: hold every required territory and you can proclaim the larger state.
FORMABLES = [
    {"id": "ussr", "name": "Soviet Union", "short_name": "SU", "flag": "☭",
     "needs": ["Russia", "Ukraine", "Belarus", "Kazakhstan", "Uzbekistan", "Turkmenistan", "Tajikistan", "Kyrgyzstan", "Georgia", "Armenia", "Azerbaijan", "Moldova", "Lithuania", "Latvia", "Estonia"]},
    {"id": "eu", "name": "European Union", "short_name": "EU", "flag": "🇪🇺",
     "needs": ["France", "Germany", "Italy", "Spain", "Netherlands", "Poland", "Sweden"]},
    {"id": "turkestan", "name": "Turkestan", "short_name": "TKS", "flag": "🏜️",
     "needs": ["Kazakhstan", "Uzbekistan", "Turkmenistan", "Tajikistan", "Kyrgyzstan"]},
    {"id": "eastasia", "name": "East Asian Union", "short_name": "EAU", "flag": "🏯",
     "needs": ["China", "Japan", "South Korea", "North Korea"]},
    {"id": "anglo", "name": "Anglosphere Federation", "short_name": "ANG", "flag": "🦅",
     "needs": ["United States", "United Kingdom", "Canada", "Australia"]},
    {"id": "ottoman", "name": "Ottoman Empire", "short_name": "OTT", "flag": "🌙",
     "needs": ["Turkey", "Egypt", "Saudi Arabia", "Israel"]},
    {"id": "plc", "name": "Polish–Lithuanian Commonwealth", "short_name": "PLC", "flag": "🛡️",
     "needs": ["Poland", "Lithuania", "Belarus", "Ukraine"]},
    {"id": "nau", "name": "North American Union", "short_name": "NAU", "flag": "🌎",
     "needs": ["United States", "Canada", "Mexico"]},
    {"id": "seasia", "name": "Southeast Asian Union", "short_name": "SEA", "flag": "🌴",
     "needs": ["Vietnam", "Thailand", "Indonesia"]},
    {"id": "baltic", "name": "Baltic Union", "short_name": "BAL", "flag": "⚓",
     "needs": ["Lithuania", "Latvia", "Estonia"]},
    {"id": "caucasus", "name": "Caucasus Federation", "short_name": "CAU", "flag": "⛰️",
     "needs": ["Georgia", "Armenia", "Azerbaijan"]},
    {"id": "africa", "name": "African Union", "short_name": "AFU", "flag": "🌍",
     "needs": ["Egypt", "South Africa", "Nigeria"]},
    {"id": "sam", "name": "Union of South America", "short_name": "USA-S", "flag": "🌎",
     "needs": ["Brazil", "Argentina"]},
    {"id": "southasia", "name": "South Asian Union", "short_name": "SAU", "flag": "🐘",
     "needs": ["India", "Pakistan"]},
    {"id": "korea", "name": "Korea", "short_name": "KOR", "flag": "🇰🇷",
     "needs": ["North Korea", "South Korea"]},
]

CONTINENTS = {
    "United States": "North America", "Canada": "North America", "Mexico": "North America", "Brazil": "South America",
    "Argentina": "South America", "France": "Europe", "Germany": "Europe", "United Kingdom": "Europe",
    "Italy": "Europe", "Spain": "Europe", "Poland": "Europe", "Ukraine": "Europe",
    "Netherlands": "Europe", "Sweden": "Europe", "Russia": "Asia", "China": "Asia",
    "Japan": "Asia", "India": "Asia", "South Korea": "Asia", "North Korea": "Asia",
    "Indonesia": "Asia", "Pakistan": "Asia", "Vietnam": "Asia", "Thailand": "Asia",
    "Saudi Arabia": "Middle East", "Iran": "Middle East", "Turkey": "Middle East", "Israel": "Middle East",
    "Egypt": "Africa", "South Africa": "Africa", "Nigeria": "Africa", "Australia": "Oceania",
    "Belarus": "Europe", "Moldova": "Europe", "Lithuania": "Europe", "Latvia": "Europe",
    "Estonia": "Europe", "Kazakhstan": "Asia", "Uzbekistan": "Asia", "Turkmenistan": "Asia",
    "Tajikistan": "Asia", "Kyrgyzstan": "Asia", "Georgia": "Asia", "Armenia": "Asia",
    "Azerbaijan": "Asia",
}

STARTING_IDEOLOGY = {
    "United States": "democracy", "Canada": "democracy", "Mexico": "democracy", "France": "democracy",
    "Germany": "democracy", "United Kingdom": "democracy", "Italy": "democracy", "Spain": "democracy",
    "Japan": "democracy", "South Korea": "democracy", "India": "democracy", "Brazil": "democracy",
    "Argentina": "democracy", "Poland": "democracy", "Netherlands": "democracy", "Sweden": "democracy",
    "Israel": "democracy", "Indonesia": "democracy", "Australia": "democracy", "Ukraine": "democracy",
    "South Africa": "democracy", "Nigeria": "democracy", "Thailand": "democracy", "China": "communism",
    "Russia": "neutral", "Vietnam": "communism", "North Korea": "communism", "Saudi Arabia": "monarchism",
    "Belarus": "communism", "Uzbekistan": "communism", "Turkmenistan": "communism", "Tajikistan": "communism",
    "Kazakhstan": "neutral", "Kyrgyzstan": "neutral", "Azerbaijan": "neutral", "Georgia": "democracy",
    "Armenia": "democracy", "Moldova": "democracy", "Lithuania": "democracy", "Latvia": "democracy",
    "Estonia": "democracy", "Iran": "monarchism", "Turkey": "neutral", "Egypt": "neutral",
    "Pakistan": "neutral",
}

RANDOM_EVENTS = [
    ("Bumper Harvest", "resources", 15, "Good harvests boost {name}'s resources!"),
    ("Economic Boom", "resources", 20, "An economic boom fills {name}'s coffers!"),
    ("Natural Disaster", "resources", -15, "A natural disaster strikes {name}, draining resources!"),
    ("Military Parade", "infantry", 5, "A show of force raises {name}'s infantry ranks!"),
    ("Civil Unrest", "resources", -10, "Civil unrest disrupts {name}'s economy!"),
    ("Trade Deal Signed", "resources", 10, "A lucrative trade deal boosts {name}'s resources!"),
    ("Tech Breakthrough", "air", 3, "A technological breakthrough grows {name}'s air force!"),
    ("Naval Expansion", "navy", 3, "A shipbuilding drive grows {name}'s navy!"),
]

# ----------------------------------------------------------------------------
# Ideology / politics system
# ----------------------------------------------------------------------------

IDEOLOGIES = {
    "democracy":  {"name": "Democracy",  "color": Col.CYAN},
    "communism":  {"name": "Communism",  "color": Col.RED},
    "fascism":    {"name": "Fascism",    "color": Col.GREY},
    "monarchism": {"name": "Monarchism", "color": Col.YELLOW},
    "neutral":    {"name": "Neutral",    "color": Col.WHITE},
}


FIRST_NAMES = ["Alex", "Maria", "Chen", "Ivan", "Fatima", "Kwame", "Yuki", "Omar", "Elena", "Raj",
               "Sofia", "Wei", "Amara", "Dmitri", "Leila", "Hiro", "Nadia", "Carlos", "Priya", "Anders"]
LAST_NAMES = ["Volkov", "Reyes", "Okafor", "Tanaka", "Kowalski", "Silva", "Haddad", "Nowak", "Meyer",
              "Andersson", "Kim", "Petrov", "Costa", "Rahman", "Larsson", "Fischer", "Diallo", "Rossi"]


class Leader:
    def __init__(self, name, ideology, approval=60):
        self.name = name
        self.ideology = ideology
        self.approval = approval

    def to_dict(self):
        return {"name": self.name, "ideology": self.ideology, "approval": self.approval}

    @classmethod
    def from_dict(cls, d):
        return cls(d["name"], d["ideology"], d["approval"])

    @classmethod
    def random(cls, ideology):
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        return cls(name, ideology, approval=random.randint(45, 75))


# ----------------------------------------------------------------------------
# Decision events — numbered-choice events, mostly politics/ideology flavored
# ----------------------------------------------------------------------------

def _shift(country, ideology, amount):
    country.shift_ideology(ideology, amount)


DECISION_EVENTS = [
    {
        "id": "political_crisis",
        "title": "\U0001F4F0 Political Crisis",
        "condition": lambda g, c: c.rival_ideology_gap() >= 15,
        "describe": lambda g, c: (
            f"{IDEOLOGIES[c.leading_rival_ideology()]['name']} support has reached "
            f"{c.ideology_support[c.leading_rival_ideology()]:.0f}% in {c.name}. "
            f"The government ({IDEOLOGIES[c.government]['name']}) is growing uneasy."
        ),
        "options": [
            ("Crack down on the movement", lambda g, c: (
                _shift(c, c.leading_rival_ideology(), -12), _shift(c, c.government, 6),
                setattr(c, "stability", max(0, c.stability - 8)))),
            ("Allow the movement to grow", lambda g, c: (
                _shift(c, c.leading_rival_ideology(), 8),
                setattr(c, "stability", max(0, c.stability - 2)))),
            ("Attempt political reform", lambda g, c: (
                _shift(c, c.leading_rival_ideology(), -4), _shift(c, c.government, 2),
                setattr(c, "stability", min(100, c.stability + 6)))),
        ],
    },
    {
        "id": "economic_unrest",
        "title": "\U0001F4C9 Economic Unrest",
        "condition": lambda g, c: c.resources < 30 and c.stability < 55,
        "describe": lambda g, c: f"Falling resources have left {c.name} on edge. Stability: {c.stability:.0f}%.",
        "options": [
            ("Emergency spending (costs resources, boosts stability)", lambda g, c: (
                setattr(c, "resources", max(0, c.resources - 15)),
                setattr(c, "stability", min(100, c.stability + 10)))),
            ("Do nothing", lambda g, c: setattr(c, "stability", max(0, c.stability - 5))),
        ],
    },
    {
        "id": "war_weariness",
        "title": "\U0001F3F4 War Weariness",
        "condition": lambda g, c: c.stability < 40,
        "describe": lambda g, c: f"Prolonged strife has worn down {c.name}'s people. Stability: {c.stability:.0f}%.",
        "options": [
            ("Rally the nation (propaganda campaign)", lambda g, c: (
                setattr(c, "resources", max(0, c.resources - 10)),
                setattr(c, "stability", min(100, c.stability + 15)))),
            ("Let discontent simmer", lambda g, c: setattr(c, "stability", max(0, c.stability - 5))),
        ],
    },
]

# Unit system -------------------------------------------------------------
UNIT_TYPES = ["infantry", "navy", "air"]
UNIT_ICONS = {"infantry": "\U0001F396", "navy": "⚓", "air": "✈", "nukes": "☢"}
BASE_POWER = {"infantry": 1.0, "navy": 1.4, "air": 1.8}
BUILD_COSTS = {"infantry": 2, "navy": 4, "air": 6, "nukes": 150}
# key counters value, e.g. air beats infantry
COUNTERS = {"air": "infantry", "infantry": "navy", "navy": "air"}

# Research / tech system ---------------------------------------------------
# RP = "research points". Countries passively generate a small trickle of RP
# each turn, and can invest resources for more. Nukes are gated behind the
# Nuclear Program tech, so they can never be rushed on turn one (the nations
# that start with warheads also start with that tech).
RESOURCES_PER_RP = 2          # cost to convert resources into RP via 'invest'
TECH_TREE = {
    "industrialization":   {"name": "Industrialization", "cost": 8, "prereq": [],
                            "desc": "+25% resource income every turn."},
    "motorized_infantry":  {"name": "Motorized Infantry", "cost": 6, "prereq": [],
                            "desc": "Infantry cost -1, +0.2 power each."},
    "naval_engineering":   {"name": "Naval Engineering", "cost": 6, "prereq": [],
                            "desc": "Navy cost -1, +0.2 power each."},
    "air_superiority":     {"name": "Air Superiority", "cost": 8, "prereq": [],
                            "desc": "+0.3 combat power per air unit."},
    "fortifications":      {"name": "Fortifications", "cost": 6, "prereq": [],
                            "desc": "+15% defense on home territory."},
    "cyber_warfare":       {"name": "Cyber Warfare", "cost": 10, "prereq": ["industrialization"],
                            "desc": "+15% spy/sabotage success."},
    "research_institutes": {"name": "Research Institutes", "cost": 5, "prereq": [],
                            "desc": "+1 research point every turn."},
    "advanced_research":   {"name": "Advanced Research Labs", "cost": 12, "prereq": ["research_institutes"],
                            "desc": "+2 more RP every turn (3 total from these two)."},
    "nuclear_program":     {"name": "Nuclear Program", "cost": 10,
                            "prereq": ["industrialization", "motorized_infantry"],
                            "desc": "Required to build nukes."},
    "icbm":                {"name": "ICBM Technology", "cost": 16, "prereq": ["nuclear_program"],
                            "desc": "Launch nukes anywhere, no navy needed."},
    "radar_network":       {"name": "Radar Network", "cost": 10, "prereq": ["air_superiority"],
                            "desc": "+15% chance to intercept nukes."},
}

# Balance — kept identical to the browser versions -------------------------
MAX_TURNS = 40
NUKE_CAP_BASE = 15
NUKE_CAP_PER_TURN = 0.25      # stockpile cap grows with the game length you pick
NUKE_POWER_WEIGHT = 6         # how much one warhead counts toward "military" (display / upkeep)
BREACH_WINDOW_TURNS = 4       # a breached last-territory nation falls to a second victory within this window
ECONOMIC_VICTORY_RESOURCES = 700
OFFENSIVE_POWER_K = 1.5       # continental offensive: power per front = K/sqrt(fronts), clamped
OFFENSIVE_POWER_MIN = 0.35
AI_ATTACK_CHANCE = 0.2        # chance an AI that picked a target actually attacks (x difficulty aggression)
AI_OVERSEAS_PENALTY = 80
AI_GRACE_TURNS = 3            # AIs leave the player alone for the first turns of a game
LAST_STAND_BONUS = 1.25       # defence multiplier for a nation down to its last territory
GOV_CHANGE_COST = 40
GOV_CHANGE_STABILITY = 15
INCOME_TAPER = 400            # compounding income slows as the treasury grows: rate = 8% / (1 + res/INCOME_TAPER)
ECON_STREAK_NEEDED = 3
ALLIANCE_DOMINANCE_PCT = 0.60
ALLIANCE_STREAK_NEEDED = 3
CONQUEST_SHARE = 0.5          # World Conquest: hold this share of all territory...
CONQUEST_STREAK_NEEDED = 2    # ...for this many turns running
SUPERPOWER_MARGIN = 1.3       # Superpower: power score at least this many times the runner-up...
SUPERPOWER_STREAK_NEEDED = 3  # ...for this many turns running
OBJ_STREAK = {"conquest": CONQUEST_STREAK_NEEDED, "economic": ECON_STREAK_NEEDED,
              "alliance": ALLIANCE_STREAK_NEEDED, "superpower": SUPERPOWER_STREAK_NEEDED}

# How you choose to win. Only the chosen objective (plus total conquest) ends the game in victory.
OBJECTIVES = {
    "conquest":   {"icon": "\U0001F30D", "name": "World Conquest",
                   "desc": f"Hold {CONQUEST_SHARE:.0%} of the world's territory for {CONQUEST_STREAK_NEEDED} turns."},
    "economic":   {"icon": "\U0001F4B0", "name": "Economic Power",
                   "desc": f"Sit on {ECONOMIC_VICTORY_RESOURCES}+ resources for {ECON_STREAK_NEEDED} turns."},
    "alliance":   {"icon": "\U0001F91D", "name": "Grand Alliance",
                   "desc": f"You and your allies hold {ALLIANCE_DOMINANCE_PCT:.0%} of the world for "
                           f"{ALLIANCE_STREAK_NEEDED} turns."},
    "formation":  {"icon": "\U0001F3F4", "name": "Nation Builder",
                   "desc": "Proclaim one specific formable nation (you pick which)."},
    "technology": {"icon": "\U0001F52C", "name": "Tech Supremacy",
                   "desc": "Research every technology in the tree."},
    "superpower": {"icon": "\U0001F451", "name": "Superpower",
                   "desc": f"Be the #1 power, {SUPERPOWER_MARGIN}x the runner-up, for {SUPERPOWER_STREAK_NEEDED} turns."},
    "survival":   {"icon": "\U0001F6E1", "name": "Survival",
                   "desc": "Still be standing when the clock runs out."},
    "sandbox":    {"icon": "\U0001F9ED", "name": "Sandbox",
                   "desc": "No win condition. Play your own way."},
}

DIFFICULTIES = {
    "easy":   {"ai_aggression": 0.7,  "player_start_bonus": 40,  "desc": "Cautious rivals, +40 starting resources."},
    "normal": {"ai_aggression": 1.0,  "player_start_bonus": 0,   "desc": "Balanced rivals, standard economy."},
    "hard":   {"ai_aggression": 1.35, "player_start_bonus": -20, "desc": "Aggressive rivals, -20 starting resources."},
}

DEFAULT_SAVE_FILE = "worldconqueror_save.json"
SAVE_VERSION = 2


def nuke_cap_for(turns):
    return round(NUKE_CAP_BASE + (turns or MAX_TURNS) * NUKE_CAP_PER_TURN)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def build_adjacency(edges):
    adj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    return adj


ADJACENCY = build_adjacency(ADJACENCY_EDGES)


# ----------------------------------------------------------------------------
# Core classes
# ----------------------------------------------------------------------------

class Country:
    def __init__(self, name, short_name, flag, population, resources,
                 units=None, is_player=False, territory=None, government="neutral"):
        self.name = name
        self.short_name = short_name
        self.flag = flag
        self.population = population
        self.resources = resources
        base_units = {"infantry": 0, "navy": 0, "air": 0, "nukes": 0}
        if units:
            base_units.update(units)
        self.units = base_units
        self.territory = set(territory) if territory is not None else {self.name}
        self.is_player = is_player
        self.alive = True
        self.allies = set()
        self.research_points = 0.0
        self.researched = set()
        self.breach_turn = None   # turn the last territory's defences were breached

        # politics
        self.government = government
        self.stability = random.randint(55, 80)
        self.ideology_support = self._starting_support(government)
        self.leader = Leader.random(government)

    @staticmethod
    def _starting_support(government):
        support = {ideo: 0.0 for ideo in IDEOLOGIES}
        support[government] = 55.0
        remainder = 45.0
        others = [i for i in IDEOLOGIES if i != government]
        weights = [random.random() for _ in others]
        total_w = sum(weights) or 1
        for i, w in zip(others, weights):
            support[i] = remainder * (w / total_w)
        return support

    @classmethod
    def from_military_stat(cls, name, short_name, flag, population, resources, military,
                           is_player=False, government="neutral"):
        infantry = int(military * 0.6)
        navy = int(military * 0.25)
        air = max(0, military - infantry - navy)
        units = {"infantry": infantry, "navy": navy, "air": air, "nukes": 0}
        return cls(name, short_name, flag, population, resources, units, is_player, government=government)

    # -- politics -------------------------------------------------------------
    def shift_ideology(self, ideology, amount):
        if ideology not in self.ideology_support:
            return
        self.ideology_support[ideology] = max(0.0, self.ideology_support[ideology] + amount)
        total = sum(self.ideology_support.values())
        if total > 0:
            for k in self.ideology_support:
                self.ideology_support[k] = self.ideology_support[k] / total * 100.0

    def leading_rival_ideology(self):
        rivals = {k: v for k, v in self.ideology_support.items() if k != self.government}
        return max(rivals, key=rivals.get)

    def rival_ideology_gap(self):
        rival = self.leading_rival_ideology()
        return self.ideology_support[rival] - self.ideology_support[self.government]

    def can_have_civil_war(self):
        return len(self.territory) >= 2

    # -- derived stats -----------------------------------------------------
    @property
    def military(self):
        """Aggregate combat strength for display / scoring / upkeep."""
        return int(self.units["infantry"] * BASE_POWER["infantry"]
                   + self.units["navy"] * BASE_POWER["navy"]
                   + self.units["air"] * BASE_POWER["air"]
                   + self.units["nukes"] * NUKE_POWER_WEIGHT)

    @property
    def power_score(self):
        return self.military * 1.2 + self.resources * 0.5 + len(self.territory) * 15

    def has_tech(self, tech_id):
        return tech_id in self.researched

    def unit_cost(self, unit_type):
        per = BUILD_COSTS[unit_type]
        if unit_type == "infantry" and self.has_tech("motorized_infantry"):
            per = max(1, per - 1)
        if unit_type == "navy" and self.has_tech("naval_engineering"):
            per = max(1, per - 1)
        return per

    def effective_power_against(self, defender_units):
        base = 0.0
        for u in UNIT_TYPES:
            per_unit = BASE_POWER[u]
            if u == "infantry" and self.has_tech("motorized_infantry"):
                per_unit += 0.2
            if u == "navy" and self.has_tech("naval_engineering"):
                per_unit += 0.2
            if u == "air" and self.has_tech("air_superiority"):
                per_unit += 0.3
            base += self.units[u] * per_unit
        bonus = 0.0
        for u in UNIT_TYPES:
            n = self.units[u]
            countered = COUNTERS.get(u)
            if countered and defender_units.get(countered, 0) > 0 and n > 0:
                bonus += n * BASE_POWER[u] * 0.5
        return base + bonus

    # -- economy -------------------------------------------------------------
    def collect_income(self):
        income = max(1, int(self.resources * 0.08 / (1 + self.resources / INCOME_TAPER))) + len(self.territory) * 2
        if self.has_tech("industrialization"):
            income = int(income * 1.25)
        self.resources += income
        upkeep = max(1, int(self.military * 0.03))
        self.resources = max(0, self.resources - upkeep)
        rp_gain = 2 + len(self.territory) * 0.4
        if self.has_tech("research_institutes"):
            rp_gain += 1
        if self.has_tech("advanced_research"):
            rp_gain += 2
        self.research_points += rp_gain
        return income, upkeep, rp_gain

    def build_unit(self, unit_type, amount, nuke_cap):
        """Returns (ok, cost). cost -1 = needs the Nuclear Program tech, -2 = nuke stockpile cap reached."""
        if amount <= 0:
            return False, 0
        if unit_type == "nukes" and not self.has_tech("nuclear_program"):
            return False, -1
        if unit_type == "nukes" and self.units["nukes"] + amount > nuke_cap:
            return False, -2
        cost = amount * self.unit_cost(unit_type)
        if cost > self.resources:
            return False, cost
        self.resources -= cost
        self.units[unit_type] += amount
        return True, cost

    def apply_losses(self, fraction):
        for u in UNIT_TYPES:
            self.units[u] = max(0, int(self.units[u] * (1 - fraction)))

    def available_techs(self):
        return [tid for tid, t in TECH_TREE.items()
                if tid not in self.researched and all(p in self.researched for p in t["prereq"])]

    def research_tech(self, tech_id):
        if tech_id not in TECH_TREE or tech_id in self.researched:
            return False
        tech = TECH_TREE[tech_id]
        if not all(p in self.researched for p in tech["prereq"]):
            return False
        if self.research_points < tech["cost"]:
            return False
        self.research_points -= tech["cost"]
        self.researched.add(tech_id)
        return True

    def form_nation(self, other):
        """Merge two allies into a brand-new hyphenated nation."""
        dominant = self if self.power_score >= other.power_score else other
        new_units = {u: self.units[u] + other.units[u] for u in ("infantry", "navy", "air", "nukes")}
        new_nation = Country(
            f"{self.name}-{other.name}", f"{self.short_name}-{other.short_name}", f"{self.flag}{other.flag}",
            self.population + other.population,
            self.resources + other.resources,
            new_units,
            is_player=self.is_player or other.is_player,
            territory=self.territory | other.territory,
            government=dominant.government,
        )
        new_nation.research_points = self.research_points + other.research_points
        new_nation.researched = self.researched | other.researched
        new_nation.stability = (self.stability + other.stability) // 2
        new_nation.leader = dominant.leader
        return new_nation

    def to_dict(self):
        return {
            "name": self.name, "short_name": self.short_name, "flag": self.flag,
            "population": self.population, "resources": self.resources,
            "units": self.units, "territory": sorted(self.territory),
            "is_player": self.is_player, "alive": self.alive,
            "allies": sorted(self.allies), "breach_turn": self.breach_turn,
            "research_points": self.research_points, "researched": sorted(self.researched),
            "government": self.government, "stability": self.stability,
            "ideology_support": self.ideology_support, "leader": self.leader.to_dict(),
        }

    @classmethod
    def from_dict(cls, d):
        obj = cls(d["name"], d["short_name"], d["flag"], d["population"], d["resources"],
                  dict(d["units"]), d["is_player"], set(d["territory"]),
                  government=d.get("government", "neutral"))
        obj.alive = d["alive"]
        obj.allies = set(d["allies"])
        obj.breach_turn = d.get("breach_turn")
        obj.research_points = d.get("research_points", 0.0)
        obj.researched = set(d.get("researched", []))
        obj.stability = d.get("stability", 65)
        if "ideology_support" in d:
            obj.ideology_support = dict(d["ideology_support"])
        if "leader" in d:
            obj.leader = Leader.from_dict(d["leader"])
        return obj


# ----------------------------------------------------------------------------
# Game
# ----------------------------------------------------------------------------

class Game:
    def __init__(self):
        self.countries = {}
        self.player = None
        self.turn = 1
        self.resumed = False     # True until the first turn after loading a save has started
        self.max_turns = MAX_TURNS
        self.nuke_cap = nuke_cap_for(MAX_TURNS)
        self.difficulty = "normal"
        self.pacts = {}          # frozenset({a,b}) -> expiry_turn
        self.grudges = defaultdict(lambda: defaultdict(float))  # holder -> target -> points
        self.player_intel = {}   # target name -> turn last spied
        self.objective = {"id": "conquest", "formable_id": None}
        self.obj_streak = 0      # consecutive turns the objective condition has held
        self.objective_done = False
        self.formed = set()      # ids of formable nations already proclaimed
        self.announced = set()   # formables the player has been told they can form
        self.notify = NotificationCenter()
        self.world_events_buffer = []
        self.history = []        # list of (turn, text)
        self.event_cooldowns = {}

    def log_history(self, text):
        self.history.append((self.turn, text))

    def news(self, text):
        """Something that happened away from the player — shown in the end-of-turn World News box."""
        self.world_events_buffer.append(text)

    # -- setup ----------------------------------------------------------------
    def main_menu(self):
        print_banner()
        if os.path.exists(DEFAULT_SAVE_FILE):
            choice = input("\nA saved game was found. (N)ew game or (L)oad? ").strip().lower()
            if choice.startswith("l"):
                if self.load_game(DEFAULT_SAVE_FILE):
                    return
                print("Could not load save, starting a new game instead.")
        self.setup()

    def choose_objective(self):
        keys = list(OBJECTIVES)
        print(c("\nHow do you want to win?", Col.BOLD))
        for i, key in enumerate(keys, 1):
            o = OBJECTIVES[key]
            print(f"  [{i}] {o['icon']} {o['name']:<15} {c(o['desc'], Col.DIM)}")
        raw = input("Choose an objective [1]: ").strip()
        try:
            key = keys[int(raw) - 1] if raw else keys[0]
            if int(raw or 1) < 1:
                raise ValueError
        except (ValueError, IndexError):
            print(c("Invalid choice, using World Conquest.", Col.YELLOW))
            key = keys[0]
        formable_id = None
        if key == "formation":
            print(c("\nWhich nation do you want to build?", Col.BOLD))
            for i, f in enumerate(FORMABLES, 1):
                print(f"  [{i:>2}] {f['flag']} {f['name']} ({len(f['needs'])} territories)")
            raw = input("Choose a nation [1]: ").strip()
            try:
                idx = int(raw) - 1 if raw else 0
                if idx < 0:
                    raise ValueError
                formable_id = FORMABLES[idx]["id"]
            except (ValueError, IndexError):
                print(c(f"Invalid choice, using the {FORMABLES[0]['name']}.", Col.YELLOW))
                formable_id = FORMABLES[0]["id"]
        self.objective = {"id": key, "formable_id": formable_id}

    def choose_difficulty(self):
        print("\nDifficulty:")
        for key, d in DIFFICULTIES.items():
            print(f"  ({key[0].upper()}){key[1:]:<7} {c(d['desc'], Col.DIM)}")
        d = input("Choose difficulty [N]: ").strip().lower() or "n"
        self.difficulty = "easy" if d.startswith("e") else "hard" if d.startswith("h") else "normal"

    def choose_turn_limit(self):
        print(f"\nHow many turns should the game last? (10-200, default {MAX_TURNS}). "
              f"The nuke stockpile cap is 15 + a quarter of the game length.")
        raw = input(f"Turn limit [{MAX_TURNS}]: ").strip()
        if not raw:
            self.max_turns = MAX_TURNS
        else:
            try:
                n = int(raw)
                self.max_turns = clamp(n, 10, 200)
                if self.max_turns != n:
                    print(c(f"Clamped to {self.max_turns}.", Col.YELLOW))
            except ValueError:
                print(c(f"Invalid number, using default of {MAX_TURNS}.", Col.YELLOW))
                self.max_turns = MAX_TURNS
        self.nuke_cap = nuke_cap_for(self.max_turns)

    def setup(self):
        self.choose_objective()
        self.choose_difficulty()
        self.choose_turn_limit()

        for name, data in COUNTRIES_DATA.items():
            cnt = Country.from_military_stat(
                name, data["short_name"], data["flag"],
                data["population"], data["resources"], data["military"],
                government=STARTING_IDEOLOGY.get(name, "neutral"))
            cnt.units["nukes"] = min(data.get("nukes", 0), self.nuke_cap)
            if cnt.units["nukes"] > 0:
                cnt.researched.add("nuclear_program")
            self.countries[name] = cnt

        print("\nAvailable countries:\n")
        self.print_country_table(list(self.countries.values()), fog=False)

        while self.player is None:
            choice = input("\nChoose your country: ").strip()
            if choice.lower() == "list":
                self.print_country_table(list(self.countries.values()), fog=False)
                continue
            match = self.find_country(choice)
            if match:
                self.player = match
                match.is_player = True
            else:
                print("Invalid country. Try again (type 'list' to see options).")

        bonus = DIFFICULTIES[self.difficulty]["player_start_bonus"]
        if bonus:
            self.player.resources = max(10, self.player.resources + bonus)

        print(c(f"\nYou are now leading {self.player.flag} {self.player.name}! Good luck.", Col.BOLD, Col.GREEN))
        print(c(f"Objective: {self.objective_progress()}\n", Col.CYAN))
        time.sleep(0.3)

    def find_country(self, name):
        if name in self.countries:
            return self.countries[name]
        for cnt in self.countries.values():
            if cnt.short_name.lower() == name.lower() or cnt.name.lower() == name.lower():
                return cnt
        return None

    # -- geography ------------------------------------------------------------
    def territories_adjacent(self, t1, t2):
        return t2 in ADJACENCY.get(t1, set())

    def get_attackable(self, attacker):
        """Returns list of (target_country, territory_name, overseas_bool)."""
        results = []
        for other in self.countries.values():
            if other is attacker or other.name in attacker.allies:
                continue
            for t in sorted(other.territory):
                adjacent = any(self.territories_adjacent(t, at) for at in attacker.territory)
                if adjacent:
                    results.append((other, t, False))
                elif attacker.units.get("navy", 0) > 0:
                    results.append((other, t, True))
        return results

    def get_attackable_by_continent(self, attacker):
        by_continent = defaultdict(list)
        for target, terr, overseas in self.get_attackable(attacker):
            if not self.has_pact(attacker.name, target.name):
                by_continent[CONTINENTS.get(terr, "Unknown")].append((target, terr, overseas))
        return by_continent

    # -- display ----------------------------------------------------------------
    def fuzzed(self, value):
        return int(round(value * random.uniform(0.75, 1.25)))

    def display_stats(self, target, fog=True):
        """Returns (population, resources_str, military_str, known_bool)."""
        if not fog or target is self.player:
            return target.population, str(target.resources), str(target.military), True
        known = self.player_intel.get(target.name, -999) >= self.turn - 5
        if known:
            return target.population, str(target.resources), str(target.military), True
        return target.population, f"~{self.fuzzed(target.resources)}", f"~{self.fuzzed(target.military)}", False

    def ideology_bar(self, country, width=12):
        lines = []
        for ideo, info in IDEOLOGIES.items():
            pct = country.ideology_support.get(ideo, 0.0)
            filled = int(round(pct / 100 * width))
            bar = "█" * filled + "░" * (width - filled)
            marker = " (ruling)" if ideo == country.government else ""
            lines.append(f"    {info['name']:<11} {c(bar, info['color'])} {pct:5.1f}%{marker}")
        return lines

    def print_country_table(self, country_list, fog=True):
        print(f"{'Abbr':<7}{'Country':<26}{'Flag':<6}{'Pop':>15}{'Res':>10}{'Mil':>10}")
        for cnt in sorted(country_list, key=lambda x: -x.power_score):
            pop, res, mil, known = self.display_stats(cnt, fog=fog)
            tag = "" if (known or not fog) else " ?"
            print(f"{cnt.short_name:<7}{cnt.name[:25]:<26}{cnt.flag:<6}{pop:>15,}{res:>10}{mil + tag:>10}")

    def status(self):
        p = self.player
        print(c(f"\n--- {p.flag} {p.name} | Turn {self.turn}/{self.max_turns} | Difficulty: {self.difficulty} ---",
                Col.BOLD, Col.CYAN))
        print(f"  Objective  : {self.objective_progress()}")
        print(f"  Population : {p.population:,}")
        print(f"  Resources  : {p.resources}")
        print(f"  Units      : infantry {p.units['infantry']}  navy {p.units['navy']}  "
              f"air {p.units['air']}  nukes {p.units['nukes']}/{self.nuke_cap}")
        print(f"  Territory  : {', '.join(sorted(p.territory))}")
        if len(p.territory) == 1:
            if p.breach_turn is not None and self.turn - p.breach_turn <= BREACH_WINDOW_TURNS:
                print(c(f"  ⚠ Your last territory was BREACHED on turn {p.breach_turn}. One more defeat "
                        f"before turn {p.breach_turn + BREACH_WINDOW_TURNS + 1} ends your nation.", Col.RED, Col.BOLD))
            else:
                print(c(f"  Last stand: your final territory defends at x{LAST_STAND_BONUS}.", Col.YELLOW))
        gov_color = IDEOLOGIES[p.government]["color"]
        print(f"  Government : {c(IDEOLOGIES[p.government]['name'], gov_color)}  |  Stability: {p.stability:.0f}%")
        print(f"  Leader     : {p.leader.name} ({p.leader.ideology}) — Approval {p.leader.approval:.0f}%")
        print(f"  Allies     : {', '.join(sorted(p.allies)) if p.allies else 'None'}")
        active_pacts = self.active_pacts_for(p.name)
        print(f"  NAPs       : {', '.join(active_pacts) if active_pacts else 'None'}")
        techs = ', '.join(TECH_TREE[t]['name'] for t in sorted(p.researched)) if p.researched else 'None'
        print(f"  Research   : {p.research_points:.1f} RP  |  Researched: {techs}")
        print(f"  Power score: {p.power_score:.1f}")
        shares = self.territory_shares()
        print(f"  World territory: you {shares['mine']*100:.1f}%  |  you + allies {shares['with_allies']*100:.1f}%")
        print(f"  Nations remaining in the world: {len(self.countries)}")

    def world_status(self):
        print(c("\n=== World Standings ===", Col.BOLD, Col.YELLOW))
        self.print_country_table(list(self.countries.values()), fog=True)

    def world_ranking(self):
        countries = list(self.countries.values())
        print(c("\n=== World Power Ranking ===", Col.BOLD, Col.YELLOW))
        for i, cnt in enumerate(sorted(countries, key=lambda x: -x.power_score)[:10], 1):
            tag = " (YOU)" if cnt is self.player else ""
            print(f"  {i:>2}. {cnt.flag} {cnt.name[:25]:<26} {cnt.power_score:7.1f}{tag}")

        def top(label, key):
            print(c(f"\n  Top {label}:", Col.CYAN))
            for i, cnt in enumerate(sorted(countries, key=key, reverse=True)[:5], 1):
                print(f"    {i}. {cnt.flag} {cnt.short_name}")

        top("Military", lambda x: x.military)
        top("Resources", lambda x: x.resources)
        top("Population", lambda x: x.population)
        top("Research (techs unlocked)", lambda x: len(x.researched))

    def world_history(self):
        print(c("\n=== World History ===", Col.BOLD, Col.YELLOW))
        if not self.history:
            print("  Nothing notable has happened yet.")
            return
        for turn, text in self.history[-30:]:
            print(f"  Turn {turn:>3}: {text}")

    def active_pacts_for(self, name):
        result = []
        for pair, expiry in self.pacts.items():
            if name in pair:
                other = next(iter(pair - {name}))
                result.append(f"{other} (until turn {expiry})")
        return result

    def has_pact(self, a, b):
        return frozenset({a, b}) in self.pacts

    # -- player actions -----------------------------------------------------------
    def player_attack(self):
        options = self.get_attackable(self.player)
        if not options:
            print(c("No reachable targets. Build a navy to project power overseas, "
                    "or check if everyone nearby is your ally.", Col.YELLOW))
            return False

        by_country = defaultdict(list)
        for target, terr, overseas in options:
            by_country[target.name].append((terr, overseas))

        print("\nReachable targets:")
        for name, terrs in by_country.items():
            target = self.countries[name]
            overseas_tag = c(" (navy needed)", Col.DIM) if all(o for _, o in terrs) else ""
            print(f"  {target.flag} {name} [{target.short_name}] — {', '.join(t for t, _ in terrs)}"
                  f"{overseas_tag}  pwr {target.power_score:.0f}")

        name = input("\nAttack which country? (enter to cancel): ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target.name not in by_country:
            print("Invalid or unreachable target.")
            return False

        terr_options = by_country[target.name]
        if len(terr_options) == 1:
            territory, overseas = terr_options[0]
        else:
            print(f"Which territory of {target.name}? {', '.join(t for t, _ in terr_options)}")
            tchoice = input("> ").strip()
            match = next((t for t, o in terr_options if t.lower() == tchoice.lower()), None)
            if not match:
                print("Invalid territory.")
                return False
            territory = match
            overseas = next(o for t, o in terr_options if t == territory)

        if target.name in self.player.allies:
            confirm = input(c(f"{target.name} is your ALLY! Betray them? (yes/no): ", Col.RED)).strip().lower()
            if confirm != "yes":
                print("Attack cancelled.")
                return False
        if self.has_pact(self.player.name, target.name):
            confirm = input(c(f"You have a non-aggression pact with {target.name}! "
                              f"Break it and attack? (yes/no): ", Col.RED)).strip().lower()
            if confirm != "yes":
                print("Attack cancelled.")
                return False

        self.resolve_attack(self.player, target, territory, overseas)
        return True

    @staticmethod
    def offensive_power(n):
        return clamp(OFFENSIVE_POWER_K / max(1, n) ** 0.5, OFFENSIVE_POWER_MIN, 1.0)

    @staticmethod
    def offensive_loss_scale(n):
        return 1.0 / max(1, n)

    def continental_offensive(self, attacker, continent, verbose=True):
        """Strike every reachable territory in one continent in a single sweep. Forces are split
        across fronts: each front fights at reduced power but also risks only its slice of the
        army, so the total risk stays comparable to one big battle. Returns (conquered, attempted)."""
        targets = sorted(self.get_attackable_by_continent(attacker).get(continent, []),
                         key=lambda o: o[0].power_score)   # weakest defenders first
        if not targets:
            return 0, 0
        n = len(targets)
        multiplier = self.offensive_power(n)
        loss_scale = self.offensive_loss_scale(n)
        if verbose:
            print(c(f"\n\U0001F310 Launching a continental offensive across {continent}! "
                    f"({multiplier*100:.0f}% power per front)\n", Col.BOLD, Col.RED))
        conquered = attempted = 0
        for target, terr, overseas in targets:
            current = self.countries.get(target.name)
            if not current or terr not in current.territory:
                continue  # already taken earlier this sweep, or eliminated
            if attacker.name not in self.countries:
                break
            attempted += 1
            if self.resolve_attack(attacker, current, terr, overseas, verbose=False,
                                   atk_multiplier=multiplier, loss_scale=loss_scale):
                conquered += 1
                if verbose:
                    print(c(f"   \U0001F4A5 {terr} falls.", Col.GREEN))
            elif verbose:
                print(c(f"   \U0001F6E1  {current.flag} {current.name} held {terr}.", Col.YELLOW))
        if verbose:
            print(c(f"\nContinental offensive complete: {conquered}/{attempted} territories conquered.",
                    Col.BOLD, Col.GREEN if conquered else Col.YELLOW))
        return conquered, attempted

    def player_attack_continent(self):
        by_continent = self.get_attackable_by_continent(self.player)
        if not by_continent:
            print(c("No reachable targets. Build a navy to project power overseas, "
                    "or check if everyone nearby is your ally or under pact.", Col.YELLOW))
            return False

        print("\nContinents with reachable territory:")
        for cont, items in sorted(by_continent.items()):
            print(f"  {cont:<14} {len(items):>2} territories · {self.offensive_power(len(items))*100:.0f}% power/front")

        choice = input("\nLaunch a continental offensive against which continent? (enter to cancel): ").strip()
        if not choice:
            return False
        match = next((cont for cont in by_continent if cont.lower() == choice.lower()), None)
        if not match:
            print("Invalid continent.")
            return False

        targets = by_continent[match]
        print(f"\nThis will strike {len(targets)} territories across {match} "
              f"(allies and pact partners are already excluded):")
        for target, terr, overseas in targets:
            tag = " (overseas)" if overseas else ""
            print(f"  {target.flag} {terr} (held by {target.name}){tag}")
        print(c(f"\nSpreading your forces across {len(targets)} fronts makes each attack about "
                f"{self.offensive_power(len(targets)) * 100:.0f}% as strong.", Col.YELLOW))
        confirm = input("Proceed with the continental offensive? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Offensive cancelled.")
            return False
        _, attempted = self.continental_offensive(self.player, match)
        return attempted > 0

    def resolve_attack(self, attacker, defender, territory_name, overseas=False, verbose=True,
                       atk_multiplier=1.0, loss_scale=1.0):
        if (attacker.name not in self.countries or self.countries.get(defender.name) is not defender
                or territory_name not in defender.territory):
            return False
        was_ally = defender.name in attacker.allies
        had_pact = self.has_pact(attacker.name, defender.name)

        atk_power = attacker.effective_power_against(defender.units) * random.uniform(0.85, 1.2) * atk_multiplier
        if overseas:
            atk_power *= 0.85
        def_power = defender.effective_power_against(attacker.units) * random.uniform(0.85, 1.2) * 1.1
        if defender.has_tech("fortifications"):
            def_power *= 1.15
        if len(defender.territory) == 1:
            def_power *= LAST_STAND_BONUS

        if verbose:
            print(f"\n{c('⚔️  ' + attacker.flag + ' ' + attacker.name + ' attacks ' + defender.flag + ' ' + defender.name + ' for ' + territory_name + '!', Col.BOLD, Col.RED)}")
            print(f"   {attacker.name} attack power:  {atk_power:6.1f}")
            print(f"   {defender.name} defense power: {def_power:6.1f}")

        diff_ratio = (atk_power - def_power) / max(1.0, (atk_power + def_power))
        success_chance = clamp(0.5 + diff_ratio * 0.9, 0.08, 0.92)
        won = random.random() < success_chance

        loser_losses = random.uniform(0.12, 0.28)
        winner_losses = random.uniform(0.03, 0.12)

        if won:
            attacker.apply_losses(winner_losses * loss_scale)
            defender.apply_losses(loser_losses)
            # A nation's last territory can't be taken in one blow: the first victory breaches its
            # defences, and a second victory within BREACH_WINDOW_TURNS finishes it.
            breach = len(defender.territory) == 1 and not (
                defender.breach_turn is not None and self.turn - defender.breach_turn <= BREACH_WINDOW_TURNS)
            if breach:
                defender.breach_turn = self.turn
                defender.apply_losses(random.uniform(0.10, 0.20))
                attacker.resources += int(defender.resources * 0.10)
                defender.resources = int(defender.resources * 0.85)
                defender.population = int(defender.population * 0.92)
                defender.stability = max(0, defender.stability - 15)
                msg = (f"\U0001F4A5 {attacker.flag} {attacker.name} breaches {defender.flag} {defender.name}'s "
                       f"defences at {territory_name} — one more victory will finish them.")
                if verbose:
                    print(c("   " + msg, Col.ORANGE, Col.BOLD))
                elif defender is not self.player:
                    self.news(msg)
            else:
                fraction = 1.0 / max(1, len(defender.territory))
                attacker.population += int(defender.population * fraction)
                attacker.resources += int(defender.resources * fraction * 0.5)
                defender.population = int(defender.population * (1 - fraction))
                defender.resources = int(defender.resources * (1 - fraction))
                defender.territory.discard(territory_name)
                attacker.territory.add(territory_name)
                eliminated = not defender.territory
                if verbose:
                    print(c(f"   \U0001F4A5 {attacker.flag} {attacker.name} conquers {territory_name}!", Col.GREEN, Col.BOLD))
                elif defender is not self.player:
                    self.news(f"{attacker.flag} {attacker.short_name} conquered {territory_name} "
                              f"from {defender.flag} {defender.short_name}")
                if eliminated:
                    defender.alive = False
                    if verbose:
                        print(c(f"   \U0001F480 {defender.flag} {defender.name} has been eliminated!", Col.RED, Col.BOLD))
                    else:
                        self.news(f"\U0001F480 {defender.flag} {defender.name} was eliminated by "
                                  f"{attacker.flag} {attacker.short_name}")
                    self.log_history(f"\U0001F480 {defender.flag} {defender.name} was eliminated by "
                                     f"{attacker.flag} {attacker.name}.")
        else:
            attacker.apply_losses(loser_losses * loss_scale)
            defender.apply_losses(winner_losses)
            if verbose:
                print(c(f"   \U0001F6E1️  {attacker.name}'s attack on {territory_name} fails!", Col.YELLOW))
            elif atk_multiplier == 1.0 and defender is not self.player and random.random() < 0.3:
                self.news(f"\U0001F6E1️ {defender.flag} {defender.short_name} repelled "
                          f"{attacker.flag} {attacker.short_name}")

        # relationship fallout
        self.grudges[defender.name][attacker.name] += 15
        if was_ally:
            self.grudges[defender.name][attacker.name] += 40
            attacker.allies.discard(defender.name)
            defender.allies.discard(attacker.name)
        if had_pact:
            self.grudges[defender.name][attacker.name] += 25
            self.pacts.pop(frozenset({attacker.name, defender.name}), None)

        if defender is self.player and attacker is not self.player:
            if not won:
                outcome_line = f"You held {territory_name}."
            elif defender.alive and territory_name in defender.territory:
                outcome_line = f"Your defences at {territory_name} were BREACHED!"
            else:
                outcome_line = f"You lost {territory_name}!"
            self.notify.push("⚠️  UNDER ATTACK", [f"{attacker.flag} {attacker.name} struck you.", outcome_line],
                             color=Col.RED)

        self.cleanup_after_change()
        return won

    def cleanup_after_change(self):
        dead = [name for name, cnt in self.countries.items() if not cnt.alive]
        for name in dead:
            del self.countries[name]
        valid = set(self.countries.keys())
        for cnt in self.countries.values():
            cnt.allies &= valid
        self.pacts = {pair: exp for pair, exp in self.pacts.items() if pair <= valid}

    def player_build(self):
        p = self.player
        print(f"Unit costs (resources each): infantry {p.unit_cost('infantry')}, navy {p.unit_cost('navy')}, "
              f"air {p.unit_cost('air')}, nukes {BUILD_COSTS['nukes']}  |  "
              f"Nuke stockpile {p.units['nukes']}/{self.nuke_cap}")
        if not p.has_tech("nuclear_program"):
            print(c("  (nukes require the 'Nuclear Program' tech — use the Research menu)", Col.DIM))
        utype = input("Build which unit? (infantry/navy/air/nukes, or enter to cancel): ").strip().lower()
        if not utype:
            return False
        if utype in ("nuke", "inf", "air force", "ships", "ship"):
            utype = {"nuke": "nukes", "inf": "infantry", "air force": "air", "ships": "navy", "ship": "navy"}[utype]
        if utype not in BUILD_COSTS:
            print("Invalid unit type.")
            return False
        try:
            amt = int(input(f"How many? (you have {p.resources} resources): "))
        except ValueError:
            print("Enter a number.")
            return False
        ok, cost = p.build_unit(utype, max(0, amt), self.nuke_cap)
        if ok:
            print(c(f"\U0001F3D7 Built {amt} {utype} for {cost} resources.", Col.GREEN))
            return True
        if cost == -1:
            print(c("You need the 'Nuclear Program' tech before you can build nukes. "
                    "Use the Research menu.", Col.RED))
        elif cost == -2:
            print(c(f"Nuclear stockpile cap reached ({self.nuke_cap} warheads).", Col.RED))
        elif cost == 0:
            print(c("Build at least one unit.", Col.YELLOW))
        else:
            print(c(f"Not enough resources! Needed {cost}, have {p.resources}.", Col.RED))
        return False

    def player_research(self):
        """Converting resources into RP is free; researching a tech ends the turn."""
        p = self.player
        while True:
            print(c(f"\nResearch points: {p.research_points:.1f}   Resources: {p.resources}", Col.CYAN))
            for tid, t in TECH_TREE.items():
                if tid in p.researched:
                    state = c("done", Col.GREEN)
                elif not all(x in p.researched for x in t["prereq"]):
                    state = c("locked", Col.DIM)
                elif p.research_points >= t["cost"]:
                    state = c(f"{t['cost']} RP", Col.YELLOW, Col.BOLD)
                else:
                    state = c(f"{t['cost']} RP (not enough)", Col.GREY)
                prereq = f" — needs {', '.join(TECH_TREE[x]['name'] for x in t['prereq'])}" if t["prereq"] else ""
                print(f"  {tid:<20} {t['name']:<23} {state}")
                print(c(f"  {'':<20} {t['desc']}{prereq}", Col.DIM))
            print(f"\nType a tech id to research it (ends your turn), 'invest' to convert "
                  f"{RESOURCES_PER_RP} resources -> 1 RP (free), or press enter to go back.")
            choice = input("> ").strip().lower()
            if not choice:
                return False
            if choice == "invest":
                try:
                    amt = int(input(f"Invest how many resources? (you have {p.resources}): "))
                except ValueError:
                    print("Enter a number.")
                    continue
                amt = max(0, min(amt, p.resources))
                gained = amt // RESOURCES_PER_RP
                if gained <= 0:
                    print(c("Not enough resources to convert.", Col.YELLOW))
                    continue
                p.resources -= gained * RESOURCES_PER_RP
                p.research_points += gained
                print(c(f"\U0001F52C Converted {gained * RESOURCES_PER_RP} resources into {gained} RP.", Col.GREEN))
                continue
            if p.research_tech(choice):
                print(c(f"\U0001F52C Researched {TECH_TREE[choice]['name']}!", Col.GREEN, Col.BOLD))
                return True
            print(c("Can't research that right now (unknown id, missing prereqs or not enough RP).", Col.RED))

    def alliance_accept_chance(self, proposer, target):
        chance = 0.6
        avg_power = self.average_power()
        if proposer.power_score > avg_power * 1.8:
            chance -= 0.35  # wary of the leader
        chance -= min(0.4, self.grudges[target.name][proposer.name] * 0.01)
        if target.power_score < proposer.power_score * 0.6:
            chance += 0.1  # weak nations want protection
        return clamp(chance, 0.05, 0.95)

    def average_power(self, exclude=None):
        vals = [c.power_score for c in self.countries.values() if c is not exclude]
        return sum(vals) / len(vals) if vals else 1.0

    def player_form_alliance(self):
        candidates = [c for c in self.countries.values() if c is not self.player and c.name not in self.player.allies]
        if not candidates:
            print("No candidates available.")
            return False
        print("\nPossible allies:")
        self.print_country_table(candidates)
        name = input("Propose alliance to which country? (enter to cancel): ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target is self.player or target.name in self.player.allies:
            print("Invalid target.")
            return False
        if random.random() < self.alliance_accept_chance(self.player, target):
            self.player.allies.add(target.name)
            target.allies.add(self.player.name)
            print(c(f"\U0001F91D {target.flag} {target.name} accepts your alliance offer!", Col.GREEN))
        else:
            print(c(f"❌ {target.flag} {target.name} rejects your alliance offer.", Col.RED))
        return True

    def player_pact(self):
        candidates = [c for c in self.countries.values()
                      if c is not self.player and not self.has_pact(self.player.name, c.name)]
        if not candidates:
            print("No candidates available.")
            return False
        print("\nPossible non-aggression pact partners:")
        self.print_country_table(candidates)
        name = input("Propose a non-aggression pact to which country? (enter to cancel): ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target is self.player or self.has_pact(self.player.name, target.name):
            print("Invalid target.")
            return False
        chance = clamp(self.alliance_accept_chance(self.player, target) + 0.15, 0.1, 0.97)
        if random.random() < chance:
            self.pacts[frozenset({self.player.name, target.name})] = self.turn + 8
            print(c(f"\U0001F4DC Non-aggression pact signed with {target.flag} {target.name} (8 turns).", Col.GREEN))
        else:
            print(c(f"❌ {target.flag} {target.name} declines the pact.", Col.RED))
        return True

    def player_merge(self):
        p = self.player
        if not p.allies:
            print("You have no allies to merge with.")
            return False
        print(f"Allies: {', '.join(sorted(p.allies))}")
        name = input("Merge with which ally to form a new nation? (enter to cancel): ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target.name not in p.allies:
            print("Invalid ally.")
            return False
        nn = p.form_nation(target)
        print(c(f"\n\U0001F389 {p.flag} {p.name} and {target.flag} {target.name} "
                f"unite to form {nn.flag} {nn.name}!", Col.BOLD, Col.MAGENTA))
        self.log_history(f"\U0001F389 {p.flag} {p.name} and {target.flag} {target.name} merged into {nn.name}.")
        old_names = (p.name, target.name)
        nn.allies = (p.allies | target.allies) - set(old_names)

        # carry every reference to the two old names over to the new one
        for old in old_names:
            for holder in list(self.grudges.keys()):
                if old in self.grudges[holder]:
                    v = self.grudges[holder].pop(old)
                    self.grudges[holder][nn.name] = max(self.grudges[holder].get(nn.name, 0), v)
            new_pacts = {}
            for pair, exp in self.pacts.items():
                renamed = frozenset(nn.name if n == old else n for n in pair)
                if len(renamed) == 2:
                    new_pacts[renamed] = max(exp, new_pacts.get(renamed, 0))
            self.pacts = new_pacts
            self.player_intel.pop(old, None)
        for other in self.countries.values():
            if other.allies & set(old_names):
                other.allies.add(nn.name)
        for old in old_names:
            mine = self.grudges.pop(old, {})
            for k, v in mine.items():
                self.grudges[nn.name][k] = max(self.grudges[nn.name].get(k, 0), v)

        del self.countries[p.name]
        del self.countries[target.name]
        self.countries[nn.name] = nn
        self.player = nn
        self.cleanup_after_change()
        return True

    def player_spy(self):
        candidates = [c for c in self.countries.values() if c is not self.player]
        if not candidates:
            print("No one to spy on.")
            return False
        print(c("\nIntel (15 res): reveals true stats for 5 turns. "
                "Sabotage (25 res): damages their forces, risk of blowback.", Col.DIM))
        print("Spy on which nation?")
        for cnt in candidates:
            print(f"  {cnt.flag} {cnt.name} [{cnt.short_name}]")
        name = input("> (enter to cancel) ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target is self.player:
            print("Invalid target.")
            return False
        mode = input("Gather intel or attempt sabotage? (intel/sabotage, enter to cancel): ").strip().lower()
        if not mode:
            return False
        cyber_bonus = 0.15 if self.player.has_tech("cyber_warfare") else 0.0
        if mode.startswith("s"):
            cost = 25
            if self.player.resources < cost:
                print(c(f"Not enough resources (need {cost}).", Col.RED))
                return False
            self.player.resources -= cost
            if random.random() < 0.55 + cyber_bonus:
                target.apply_losses(random.uniform(0.1, 0.2))
                target.resources = max(0, int(target.resources * 0.85))
                print(c(f"\U0001F575️  Sabotage successful! {target.name}'s forces and resources take a hit.", Col.GREEN))
            else:
                self.grudges[target.name][self.player.name] += 30
                print(c(f"❌ Sabotage failed and was traced back to you! {target.name} is furious.", Col.RED))
            return True
        if not mode.startswith("i"):
            print("Invalid choice.")
            return False
        cost = 15
        if self.player.resources < cost:
            print(c(f"Not enough resources (need {cost}).", Col.RED))
            return False
        self.player.resources -= cost
        if random.random() < 0.85 + cyber_bonus:
            self.player_intel[target.name] = self.turn
            print(c(f"\U0001F575️  Espionage successful! True stats for {target.name} revealed for 5 turns:", Col.GREEN))
            print(f"   Resources: {target.resources}  |  Military: {target.military}  "
                  f"(infantry {target.units['infantry']}, navy {target.units['navy']}, "
                  f"air {target.units['air']}, nukes {target.units['nukes']})")
        else:
            print(c("Your spies were caught and yielded nothing useful.", Col.YELLOW))
        return True

    def can_reach_with_nuke(self, attacker, defender):
        if attacker.has_tech("icbm"):
            return True
        if attacker.units.get("navy", 0) > 0:
            return True
        return any(self.territories_adjacent(t, at) for t in defender.territory for at in attacker.territory)

    def use_nuke(self, attacker, defender, verbose=True, is_retaliation=False):
        if attacker.units["nukes"] < 1:
            return False
        attacker.units["nukes"] -= 1
        show = verbose or defender is self.player or attacker is self.player
        intercept_chance = clamp(defender.units["air"] * 0.01, 0, 0.5)
        if defender.has_tech("radar_network"):
            intercept_chance = clamp(intercept_chance + 0.15, 0, 0.65)
        if random.random() < intercept_chance:
            if show:
                nuke_flash()
                print(c(f"☢ {defender.name}'s air defenses intercept the warhead from {attacker.name}!", Col.CYAN))
            else:
                self.news(f"☢ {defender.flag} {defender.short_name} intercepted a nuke from "
                          f"{attacker.flag} {attacker.short_name}")
            return True
        dmg = random.uniform(0.3, 0.45)
        defender.population = int(defender.population * (1 - dmg * 0.5))
        defender.resources = max(0, int(defender.resources * (1 - dmg)))
        defender.apply_losses(dmg)
        if show:
            nuke_flash()
            print_art(MUSHROOM_CLOUD)
            print(c(f"☢☢☢ {attacker.flag} {attacker.name} launches a NUCLEAR STRIKE on "
                    f"{defender.flag} {defender.name}! Devastating losses inflicted.", Col.BOLD, Col.RED))
        else:
            self.news(f"☢ {attacker.flag} {attacker.name} NUKED {defender.flag} {defender.name}!")
        self.grudges[defender.name][attacker.name] += 60
        for cnt in self.countries.values():
            if cnt is not attacker:
                self.grudges[cnt.name][attacker.name] += 20  # world is horrified
        self.log_history(f"☢ {attacker.flag} {attacker.name} launched a nuclear strike on "
                         f"{defender.flag} {defender.name}.")
        if not defender.territory or defender.population <= 0:
            defender.alive = False
            self.log_history(f"\U0001F480 {defender.flag} {defender.name} was destroyed in the nuclear strike.")
        # mutually assured destruction: a surviving nuclear power usually hits back
        if (not is_retaliation and defender.alive and defender.units["nukes"] > 0
                and self.can_reach_with_nuke(defender, attacker) and random.random() < 0.75):
            if show:
                print(c(f"☢ {defender.flag} {defender.name} RETALIATES against "
                        f"{attacker.flag} {attacker.name}!", Col.BOLD, Col.RED))
            self.use_nuke(defender, attacker, verbose=show, is_retaliation=True)
        self.cleanup_after_change()
        return True

    def player_nuke(self):
        if self.player.units["nukes"] < 1:
            print(c("You have no nuclear weapons. Research the Nuclear Program, then build one "
                    f"({BUILD_COSTS['nukes']} resources each).", Col.YELLOW))
            return False
        candidates = [c for c in self.countries.values() if c is not self.player]
        if not candidates:
            return False
        print(c("\nThis will devastate the target and turn the world against you. "
                "Nuclear powers usually retaliate.", Col.RED))
        print("Possible targets:")
        for cnt in candidates:
            tag = c("in range", Col.GREEN) if self.can_reach_with_nuke(self.player, cnt) else c("out of range", Col.DIM)
            print(f"  {cnt.flag} {cnt.name} [{cnt.short_name}] — {tag}"
                  f"{c('  (has nukes)', Col.RED) if cnt.units['nukes'] else ''}")
        name = input("Launch a nuke at which nation? (enter to cancel): ").strip()
        if not name:
            return False
        target = self.find_country(name)
        if not target or target is self.player:
            print("Invalid target.")
            return False
        if not self.can_reach_with_nuke(self.player, target):
            print(c(f"You have no delivery method to reach {target.name} — you need a navy, "
                    f"land adjacency, or the ICBM tech.", Col.YELLOW))
            return False
        confirm = input(c(f"Are you SURE you want to nuke {target.name}? This cannot be undone. "
                          f"(yes/no): ", Col.RED)).strip().lower()
        if confirm == "yes":
            self.use_nuke(self.player, target)
            return True
        return False

    # -- formable nations -------------------------------------------------------
    def formable_progress(self, country, f):
        have = [t for t in f["needs"] if t in country.territory]
        missing = [t for t in f["needs"] if t not in country.territory]
        return have, missing

    def can_form(self, country, f):
        return (f["id"] not in self.formed and country.name != f["name"] and f["name"] not in self.countries
                and not self.formable_progress(country, f)[1])

    def holder_of(self, territory):
        return next((cnt for cnt in self.countries.values() if territory in cnt.territory), None)

    def rename_country(self, country, new_name, new_short, new_flag):
        """Rename a nation in place and carry every reference to it along."""
        old = country.name
        del self.countries[old]
        country.name, country.short_name, country.flag = new_name, new_short, new_flag
        self.countries[new_name] = country
        for cnt in self.countries.values():
            if old in cnt.allies:
                cnt.allies.discard(old)
                cnt.allies.add(new_name)
        self.pacts = {frozenset(new_name if n == old else n for n in pair): exp for pair, exp in self.pacts.items()}
        if old in self.grudges:
            self.grudges[new_name] = self.grudges.pop(old)
        for holder in self.grudges.values():
            if old in holder:
                holder[new_name] = holder.pop(old)
        if old in self.player_intel:
            self.player_intel[new_name] = self.player_intel.pop(old)
        for key in list(self.event_cooldowns):
            if key.startswith(old + ":"):
                self.event_cooldowns[new_name + key[len(old):]] = self.event_cooldowns.pop(key)

    def form(self, country, f):
        if not self.can_form(country, f):
            return False
        old_name = country.name
        self.rename_country(country, f["name"], f["short_name"], f["flag"])
        self.formed.add(f["id"])
        if (country is self.player and self.objective["id"] == "formation"
                and f["id"] == self.objective["formable_id"]):
            self.objective_done = True
        n = len(f["needs"])
        country.stability = min(100, country.stability + 10)
        country.resources += 25 * n
        country.research_points += 3 * n
        country.population = int(country.population * (1 + 0.02 * n))
        boost = min(0.30, 0.05 * n)
        for u in UNIT_TYPES:
            country.units[u] = int(country.units[u] * (1 + boost))
        msg = f"{f['flag']} {old_name} proclaims the {f['name']}!"
        self.log_history(msg)
        if country is self.player:
            print(c(f"\n\U0001F3F4 {msg}", Col.BOLD, Col.MAGENTA))
        else:
            self.news(f"\U0001F3F4 {msg}")
        return True

    def check_formables(self):
        """AI nations proclaim formables as soon as they qualify; the player is told and chooses."""
        ordered = sorted(FORMABLES, key=lambda f: -len(f["needs"]))
        for cnt in list(self.countries.values()):
            if cnt is self.player:
                for f in ordered:
                    if self.can_form(cnt, f) and f["id"] not in self.announced:
                        self.announced.add(f["id"])
                        self.notify.push("\U0001F3F4 NEW NATION AVAILABLE",
                                         [f"You hold every territory needed to form the {f['name']}!",
                                          "Diplomacy -> Form a Nation to proclaim it."], color=Col.GREEN)
                continue
            for f in ordered:
                if self.objective["id"] == "formation" and f["id"] == self.objective["formable_id"]:
                    continue  # never snatch the player's goal
                if self.can_form(cnt, f):
                    self.form(cnt, f)
                    break

    def player_form_nation(self):
        """Proclaiming a nation is a free action — it doesn't end your turn."""
        p = self.player

        def rank(f):
            if f["id"] in self.formed:
                return -1
            if self.can_form(p, f):
                return 1000
            return len(self.formable_progress(p, f)[0]) / len(f["needs"])

        print(c("\nHold every territory a formable nation needs and you can proclaim it: your nation is "
                "renamed and gains resources, research, population, troops and stability. Each can be "
                "formed once per game, and AI nations will form them too.", Col.DIM))
        ordered = sorted(FORMABLES, key=rank, reverse=True)
        for f in ordered:
            have, missing = self.formable_progress(p, f)
            goal = "⭐ " if self.objective["id"] == "formation" and self.objective["formable_id"] == f["id"] else ""
            if f["id"] in self.formed:
                state = c("already proclaimed", Col.DIM)
            elif self.can_form(p, f):
                state = c("READY", Col.GREEN, Col.BOLD)
            else:
                held = []
                for t in missing[:4]:
                    h = self.holder_of(t)
                    held.append(f"{t}" + (f" ({h.short_name})" if h and h.name != t else ""))
                more = f" +{len(missing) - 4} more" if len(missing) > 4 else ""
                state = f"{len(have)}/{len(f['needs'])} — missing {', '.join(held)}{more}"
            print(f"  {goal}{f['id']:<10} {f['flag']} {f['name']:<31} {state}")
        choice = input("\nType an id to proclaim it (enter to go back): ").strip().lower()
        if not choice:
            return
        f = next((x for x in FORMABLES if x["id"] == choice), None)
        if not f or not self.can_form(p, f):
            print(c("You can't form that nation right now.", Col.YELLOW))
            return
        confirm = input(f"Proclaim the {f['name']}? Your nation will be renamed. (yes/no): ").strip().lower()
        if confirm == "yes":
            self.form(p, f)

    # -- AI turns -------------------------------------------------------------------
    def ai_turn(self, country):
        if country is self.player or country.name not in self.countries:
            return
        others = [c for c in self.countries.values() if c is not country]
        if not others:
            return

        aggression = DIFFICULTIES[self.difficulty]["ai_aggression"]
        avg_power = self.average_power()
        leader = max(self.countries.values(), key=lambda c: c.power_score)
        is_leader_runaway = leader.power_score > avg_power * 1.8

        # Desperation nuke
        if (leader is not country and country.units["nukes"] >= 1 and country.power_score < avg_power * 0.5
                and random.random() < 0.15 and self.can_reach_with_nuke(country, leader)):
            self.use_nuke(country, leader, verbose=False)
            return

        roll = random.random()

        # Diplomacy: alliance
        if roll < 0.12 and len(country.allies) < 2:
            pool = [c for c in others if c.name not in country.allies
                    and self.grudges[country.name][c.name] < 30]
            if pool:
                candidate = random.choice(pool)
                if candidate is self.player:
                    self.notify.flush()
                    print(c(f"\n\U0001F4DC {country.flag} {country.name} proposes a full ALLIANCE with you!", Col.CYAN))
                    if input("   Accept? (yes/no): ").strip().lower() == "yes":
                        country.allies.add(self.player.name)
                        self.player.allies.add(country.name)
                        print(c("   \U0001F91D Alliance formed!", Col.GREEN))
                    else:
                        print("   You declined.")
                elif random.random() < self.alliance_accept_chance(country, candidate):
                    country.allies.add(candidate.name)
                    candidate.allies.add(country.name)
            return

        # Diplomacy: NAP
        if roll < 0.20:
            pool = [c for c in others if not self.has_pact(country.name, c.name) and c.name not in country.allies]
            if pool:
                candidate = random.choice(pool)
                if candidate is self.player:
                    self.notify.flush()
                    print(c(f"\n\U0001F4DC {country.flag} {country.name} proposes a NON-AGGRESSION PACT with you!",
                            Col.CYAN))
                    if input("   Accept? (yes/no): ").strip().lower() == "yes":
                        self.pacts[frozenset({country.name, self.player.name})] = self.turn + 8
                        print(c("   \U0001F4DC Pact signed (8 turns)!", Col.GREEN))
                    else:
                        print("   You declined.")
                elif random.random() < 0.5:
                    self.pacts[frozenset({country.name, candidate.name})] = self.turn + 8
            return

        # Research: invest resources into RP, then unlock whatever's available/affordable
        if roll < 0.32:
            if country.resources > 40:
                invest = min(country.resources - 20, RESOURCES_PER_RP * 6)
                gained = invest // RESOURCES_PER_RP
                if gained > 0:
                    country.resources -= gained * RESOURCES_PER_RP
                    country.research_points += gained
            affordable = [t for t in country.available_techs() if TECH_TREE[t]["cost"] <= country.research_points]
            if affordable:
                priority = [t for t in affordable if t != "nuclear_program"] or affordable
                country.research_tech(random.choice(priority))
            return

        # Build up if weak
        if country.power_score < avg_power * 0.85 and country.resources > 20 and roll < 0.68:
            if (country.has_tech("nuclear_program") and country.resources > 250
                    and country.units["nukes"] == 0 and random.random() < 0.15):
                country.build_unit("nukes", 1, self.nuke_cap)
            else:
                weights = {"infantry": 0.5, "navy": 0.25, "air": 0.25}
                utype = random.choices(list(weights), weights=list(weights.values()))[0]
                amt = max(1, int(country.resources * 0.3 / BUILD_COSTS[utype]))
                country.build_unit(utype, amt, self.nuke_cap)
            return

        # Attack
        options = [o for o in self.get_attackable(country) if not self.has_pact(country.name, o[0].name)]
        if self.turn <= AI_GRACE_TURNS:
            options = [o for o in options if o[0] is not self.player]
        if not options:
            return

        def target_score(opt):
            target, _, overseas = opt
            # prefer land neighbours, so weak nations aren't dog-piled from across the world
            score = -target.power_score - (AI_OVERSEAS_PENALTY if overseas else 0)
            score += self.grudges[country.name][target.name] * 2
            if is_leader_runaway and target is leader and random.random() < 0.2 * aggression:
                score += 150
            return score

        scored = sorted(options, key=target_score, reverse=True)
        top_n = scored[:max(1, len(scored) // 2)]
        target, territory, overseas = random.choice(top_n) if random.random() < 0.4 else scored[0]

        if random.random() < AI_ATTACK_CHANCE * aggression:
            involves_player = target is self.player
            if involves_player:
                self.notify.flush()
            self.resolve_attack(country, target, territory, overseas, verbose=involves_player)

    # -- events -----------------------------------------------------------------
    def random_event(self):
        if random.random() > 0.35 or not self.countries:
            return
        country = random.choice(list(self.countries.values()))
        title, stat, amount, template = random.choice(RANDOM_EVENTS)
        if stat == "resources":
            country.resources = max(0, country.resources + amount)
        else:
            country.units[stat] = max(0, country.units[stat] + amount)
        self.notify.push(f"\U0001F4F0 {title}", [template.format(name=f"{country.flag} {country.name}")],
                         color=Col.MAGENTA)

    # -- objectives / victory -----------------------------------------------------
    def territory_shares(self):
        total = sum(len(cnt.territory) for cnt in self.countries.values()) or 1
        mine = len(self.player.territory)
        with_allies = mine + sum(len(self.countries[a].territory) for a in self.player.allies if a in self.countries)
        return {"mine": mine / total, "with_allies": with_allies / total}

    def best_rival_power(self):
        others = [cnt.power_score for cnt in self.countries.values() if cnt is not self.player]
        return max(others) if others else 0

    def update_streaks(self):
        """Advance the 'held for N turns' counter. Called exactly once per turn, at the end of it
        (check_victory is called from several places and must not change state)."""
        if self.player.name not in self.countries:
            return
        o = self.objective["id"]
        shares = self.territory_shares()
        ok = False
        if o == "conquest":
            ok = shares["mine"] >= CONQUEST_SHARE
        elif o == "economic":
            ok = self.player.resources >= ECONOMIC_VICTORY_RESOURCES
        elif o == "alliance":
            ok = shares["with_allies"] >= ALLIANCE_DOMINANCE_PCT
        elif o == "superpower":
            ok = self.player.power_score >= self.best_rival_power() * SUPERPOWER_MARGIN
        self.obj_streak = self.obj_streak + 1 if ok else 0

    def objective_progress(self):
        o = self.objective["id"]
        p = self.player
        need = OBJ_STREAK.get(o)
        shares = self.territory_shares()
        streak = f" · held {self.obj_streak}/{need} turns" if need else ""
        if o == "conquest":
            return f"\U0001F30D World Conquest: {shares['mine']:.0%} of the {CONQUEST_SHARE:.0%} needed{streak}"
        if o == "economic":
            return f"\U0001F4B0 Economic: {p.resources} / {ECONOMIC_VICTORY_RESOURCES} resources{streak}"
        if o == "alliance":
            return f"\U0001F91D Alliance: {shares['with_allies']:.0%} of the {ALLIANCE_DOMINANCE_PCT:.0%} needed{streak}"
        if o == "superpower":
            return (f"\U0001F451 Superpower: power {p.power_score:.0f} vs rival {self.best_rival_power():.0f} "
                    f"(need x{SUPERPOWER_MARGIN}){streak}")
        if o == "technology":
            return f"\U0001F52C Tech Supremacy: {len(p.researched)}/{len(TECH_TREE)} researched"
        if o == "formation":
            f = next((x for x in FORMABLES if x["id"] == self.objective["formable_id"]), None)
            if not f:
                return "\U0001F3F4 Nation Builder"
            return f"\U0001F3F4 {f['name']}: {len(self.formable_progress(p, f)[0])}/{len(f['needs'])} territories"
        if o == "survival":
            return f"\U0001F6E1 Survival: {max(0, self.max_turns - self.turn + 1)} turns left"
        return "\U0001F9ED Sandbox: no win condition"

    def check_victory(self):
        if self.player.name not in self.countries:
            return "defeat"
        if len(self.countries) == 1:
            return "conquest"
        o = self.objective["id"]
        if OBJ_STREAK.get(o) and self.obj_streak >= OBJ_STREAK[o]:
            return o
        if o == "technology" and len(self.player.researched) >= len(TECH_TREE):
            return "technology"
        if o == "formation" and self.objective_done:
            return "formation"
        if self.turn > self.max_turns:
            return "survived" if o == "survival" else "turnlimit"
        return None

    def show_ending(self, outcome):
        p = self.player
        print()
        if outcome == "defeat":
            print_art(SKULL_ART)
            print(c(f"\U0001F480 GAME OVER — {p.name} was conquered on turn {self.turn}. "
                    f"The world moves on without you.", Col.RED, Col.BOLD))
            return
        if outcome == "turnlimit":
            print(c(f"⏰ Turn limit ({self.max_turns}) reached! Final standings:", Col.YELLOW, Col.BOLD))
            self.world_status()
            ranked = sorted(self.countries.values(), key=lambda x: -x.power_score)
            if ranked[0] is p:
                print()
                print_art(TROPHY_ART)
                print(c(f"\U0001F3C6 Time's up — {p.flag} {p.name} leads the world with a power score of "
                        f"{p.power_score:.1f}!", Col.GREEN, Col.BOLD))
            else:
                print(f"\n{ranked[0].flag} {ranked[0].name} ends the game as the leading power.")
                print(f"You finished at rank {ranked.index(p) + 1} of {len(ranked)}.")
            return
        lines = {
            "conquest": (f"\U0001F3C6 VICTORY! {p.flag} {p.name} has conquered the entire world!"
                         if len(self.countries) == 1 else
                         f"\U0001F3C6 WORLD CONQUEST! {p.flag} {p.name} held {CONQUEST_SHARE:.0%}+ of the world "
                         f"for {CONQUEST_STREAK_NEEDED} turns running."),
            "economic": f"\U0001F3C6 ECONOMIC VICTORY! {p.name} sat on {ECONOMIC_VICTORY_RESOURCES}+ resources "
                        f"for {ECON_STREAK_NEEDED} turns running.",
            "alliance": f"\U0001F3C6 ALLIANCE VICTORY! {p.name} and its allies held {ALLIANCE_DOMINANCE_PCT:.0%}+ "
                        f"of the world for {ALLIANCE_STREAK_NEEDED} turns running.",
            "superpower": f"\U0001F3C6 SUPERPOWER! {p.flag} {p.name} stood {SUPERPOWER_MARGIN}x above every rival "
                          f"for {SUPERPOWER_STREAK_NEEDED} turns running.",
            "technology": f"\U0001F3C6 TECHNOLOGICAL SUPREMACY! {p.name} researched all {len(TECH_TREE)} "
                          f"technologies by turn {self.turn}.",
            "formation": f"\U0001F3C6 NATION BUILT! {p.flag} The {p.name} is proclaimed on turn {self.turn}.",
            "survived": f"\U0001F3C6 SURVIVED! Turn {self.max_turns} reached and {p.flag} {p.name} still stands.",
        }
        print_art(TROPHY_ART)
        print(c(lines.get(outcome, "\U0001F3C6 VICTORY!"), Col.GREEN, Col.BOLD))

    # -- save / load ----------------------------------------------------------------
    def save_data(self):
        return {
            "version": SAVE_VERSION,
            "turn": self.turn,
            "max_turns": self.max_turns,
            "difficulty": self.difficulty,
            "player_name": self.player.name,
            "countries": {n: c.to_dict() for n, c in self.countries.items()},
            "pacts": [[sorted(pair), exp] for pair, exp in self.pacts.items()],
            "grudges": {h: dict(t) for h, t in self.grudges.items()},
            "player_intel": self.player_intel,
            "objective": self.objective,
            "obj_streak": self.obj_streak,
            "objective_done": self.objective_done,
            "formed": sorted(self.formed),
            "announced": sorted(self.announced),
            "history": self.history,
            "event_cooldowns": self.event_cooldowns,
        }

    def save_game(self, filename=DEFAULT_SAVE_FILE, quiet=False):
        tmp = filename + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.save_data(), f, ensure_ascii=False)
            os.replace(tmp, filename)   # never leave a half-written save behind
        except OSError as e:
            print(c(f"Could not save the game: {e}", Col.RED))
            return False
        if not quiet:
            print(c(f"Game saved to {filename}.", Col.GREEN))
        return True

    def load_game(self, filename=DEFAULT_SAVE_FILE):
        try:
            with open(filename, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("version") != SAVE_VERSION:
                print(c("That save is from an older version of World Conqueror and can't be loaded.", Col.YELLOW))
                return False
            countries = {n: Country.from_dict(d) for n, d in data["countries"].items()}
            player = countries[data["player_name"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(c(f"Save file is unreadable ({e.__class__.__name__}).", Col.YELLOW))
            return False
        self.countries = countries
        self.player = player
        self.turn = data["turn"]
        self.max_turns = data.get("max_turns", MAX_TURNS)
        self.nuke_cap = nuke_cap_for(self.max_turns)
        self.difficulty = data.get("difficulty", "normal") if data.get("difficulty") in DIFFICULTIES else "normal"
        self.pacts = {frozenset(pair): exp for pair, exp in data.get("pacts", [])}
        self.grudges = defaultdict(lambda: defaultdict(float))
        for h, t in data.get("grudges", {}).items():
            self.grudges[h] = defaultdict(float, t)
        self.player_intel = data.get("player_intel", {})
        self.objective = data.get("objective") or {"id": "sandbox", "formable_id": None}
        self.obj_streak = data.get("obj_streak", 0)
        self.objective_done = bool(data.get("objective_done"))
        self.formed = set(data.get("formed", []))
        self.announced = set(data.get("announced", []))
        self.history = [tuple(x) for x in data.get("history", [])]
        self.event_cooldowns = data.get("event_cooldowns", {})
        self.resumed = True
        print(c(f"Game loaded from {filename}. Welcome back, leader of {self.player.name}.", Col.GREEN))
        return True

    def delete_save(self):
        try:
            os.remove(DEFAULT_SAVE_FILE)
        except OSError:
            pass

    # -- politics / ideology --------------------------------------------------
    def process_politics(self, country):
        for ideo in IDEOLOGIES:
            drift = random.uniform(-1.5, 1.5)
            if country.stability < 50 and ideo != country.government:
                drift += 1.0
            country.shift_ideology(ideo, drift)

        if country.stability < 60:
            country.stability = min(60, country.stability + 1)
        elif country.stability > 60:
            country.stability = max(60, country.stability - 0.5)

        # elections (democracies only, periodic)
        if country.government == "democracy" and self.turn % 6 == 0:
            rival = country.leading_rival_ideology()
            if (country.ideology_support[rival] > country.ideology_support[country.government]
                    and random.random() < 0.5):
                country.government = rival
                country.leader = Leader.random(rival)
                country.stability = min(100, country.stability + 10)
                msg = (f"{country.flag} {country.name} holds elections — {IDEOLOGIES[rival]['name']} wins! "
                       f"New leader: {country.leader.name}.")
                self.log_history(msg)
                self.notify.push("\U0001F5F3\uFE0F Election Result", [msg], color=Col.CYAN)
                return

        # coups (any government, only when unstable)
        if country.stability < 35:
            rival = country.leading_rival_ideology()
            if country.rival_ideology_gap() >= 20 and random.random() < 0.12:
                country.government = rival
                country.leader = Leader.random(rival)
                country.stability = min(100, country.stability + 15)
                msg = f"\u26A1 Coup in {country.name}! {IDEOLOGIES[rival]['name']} forces seize power."
                self.log_history(msg)
                self.notify.push("\u26A1 COUP", [msg], color=Col.RED)

    def check_civil_wars(self):
        for name in list(self.countries.keys()):
            country = self.countries.get(name)
            if not country or not country.can_have_civil_war():
                continue
            if country.stability < 30 and country.rival_ideology_gap() >= 35 and random.random() < 0.25:
                self.trigger_civil_war(country)

    def trigger_civil_war(self, country):
        rebel_ideology = country.leading_rival_ideology()
        territories = sorted(country.territory)
        rebel_territories = set(territories[::2])
        gov_territories = country.territory - rebel_territories
        if not rebel_territories or not gov_territories:
            return
        fraction = len(rebel_territories) / len(territories)

        base_name = f"{IDEOLOGIES[rebel_ideology]['name']} {country.name}"
        rebel_name = base_name
        suffix = 2
        while rebel_name in self.countries:
            rebel_name = f"{base_name} ({suffix})"
            suffix += 1

        rebel_units = {u: max(0, int(country.units[u] * fraction * 0.7)) for u in ("infantry", "navy", "air", "nukes")}
        for u in rebel_units:
            country.units[u] = max(0, country.units[u] - rebel_units[u])

        rebel = Country(
            rebel_name, country.short_name + "-R", country.flag,
            int(country.population * fraction), int(country.resources * fraction * 0.6),
            rebel_units, is_player=False, territory=rebel_territories, government=rebel_ideology,
        )
        country.population = int(country.population * (1 - fraction))
        country.resources = int(country.resources * (1 - fraction * 0.6))
        country.territory = gov_territories
        country.stability = min(100, country.stability + 20)
        country.ideology_support[rebel_ideology] = 5.0

        self.countries[rebel_name] = rebel
        self.grudges[country.name][rebel_name] = 200
        self.grudges[rebel_name][country.name] = 200

        msg = (f"\U0001F4A5 CIVIL WAR in {country.name}! {IDEOLOGIES[rebel_ideology]['name']} rebels "
               f"break away as {rebel.flag} {rebel_name}.")
        self.log_history(msg)
        self.notify.push("\U0001F4A5 CIVIL WAR", [msg], color=Col.RED)
        self.cleanup_after_change()

    def maybe_trigger_decision_event(self, country, interactive):
        for event in DECISION_EVENTS:
            key = f"{country.name}:{event['id']}"
            if self.turn - self.event_cooldowns.get(key, -999) < 5:
                continue
            if not event["condition"](self, country):
                continue
            if random.random() > 0.5:
                continue
            self.event_cooldowns[key] = self.turn
            if interactive:
                self.present_decision_event(event, country)
            else:
                label, effect = random.choice(event["options"])
                effect(self, country)
                self.log_history(f"{country.flag} {country.name}: {event['title']} \u2192 \"{label}\"")
            return

    def present_decision_event(self, event, country):
        print()
        print_popup([event["describe"](self, country)], title=event["title"], color=Col.MAGENTA)
        for i, (label, _) in enumerate(event["options"], 1):
            print(f"  [{i}] {label}")
        choice = input("> ").strip()
        try:
            idx = int(choice) - 1
            if idx < 0:
                raise ValueError
            label, effect = event["options"][idx]
        except (ValueError, IndexError):
            label, effect = event["options"][0]
            print(c("Invalid choice, defaulting to the first option.", Col.YELLOW))
        effect(self, country)
        self.log_history(f"You ({country.name}): {event['title']} \u2192 \"{label}\"")
        print(c(f"You chose: {label}", Col.GREEN))


    def player_change_government(self):
        p = self.player
        options = [i for i in IDEOLOGIES if i != p.government]
        print(f"Switching government costs {GOV_CHANGE_COST} resources and {GOV_CHANGE_STABILITY} stability, "
              f"installs a new leader, and ends your turn.")
        for i, ideo in enumerate(options, 1):
            print(f"  [{i}] {c(IDEOLOGIES[ideo]['name'], IDEOLOGIES[ideo]['color'])} "
                  f"({p.ideology_support[ideo]:.1f}% support)")
        raw = input("New government (enter to cancel): ").strip()
        if not raw:
            return False
        try:
            idx = int(raw) - 1
            if idx < 0:
                raise ValueError
            new = options[idx]
        except (ValueError, IndexError):
            print("Invalid choice.")
            return False
        if p.resources < GOV_CHANGE_COST:
            print(c(f"Not enough resources (need {GOV_CHANGE_COST}).", Col.RED))
            return False
        confirm = input(f"Change your government to {IDEOLOGIES[new]['name']}? (yes/no): ").strip().lower()
        if confirm != "yes":
            return False
        old = p.government
        p.resources -= GOV_CHANGE_COST
        p.government = new
        p.leader = Leader.random(new)
        p.stability = max(0, p.stability - GOV_CHANGE_STABILITY)
        # the new ideology becomes the leading one
        p.shift_ideology(new, max(0, p.ideology_support[old] - p.ideology_support[new] + 15))
        msg = (f"{p.flag} {p.name} changes government from {IDEOLOGIES[old]['name']} to "
               f"{IDEOLOGIES[new]['name']}. New leader: {p.leader.name}.")
        self.log_history(msg)
        print(c(f"\U0001F3DB {msg}", Col.GREEN))
        return True

    # -- turn loop ------------------------------------------------------------------
    def begin_turn(self):
        print(c(f"\n{'═' * 26} Turn {self.turn} / {self.max_turns} {'═' * 26}", Col.BOLD, Col.CYAN))
        self.status()
        if self.resumed:
            # Every save is made after this turn's income and events, so loading must not repeat them.
            self.resumed = False
            return
        income, upkeep, rp_gain = self.player.collect_income()
        self.notify.push("\U0001F4B0 Treasury Report", [
            f"Income:   +{income} resources",
            f"Upkeep:   -{upkeep} resources",
            f"Research: +{rp_gain:.1f} RP",
        ], color=Col.YELLOW)
        self.process_politics(self.player)
        self.random_event()
        self.notify.flush()
        self.save_game(quiet=True)   # autosave, like the browser versions
        self.maybe_trigger_decision_event(self.player, interactive=True)

    def run_ai_turns(self):
        ai_countries = [cnt for cnt in self.countries.values() if cnt is not self.player]
        random.shuffle(ai_countries)
        for cnt in ai_countries:
            if cnt.name not in self.countries or self.player.name not in self.countries:
                continue
            cnt.collect_income()
            self.process_politics(cnt)
            self.maybe_trigger_decision_event(cnt, interactive=False)
            if cnt.name in self.countries and self.player.name in self.countries:
                self.ai_turn(cnt)
        self.check_civil_wars()

    def finish_turn(self):
        self.pacts = {pair: exp for pair, exp in self.pacts.items() if exp > self.turn}
        for holder in self.grudges:
            for target in list(self.grudges[holder].keys()):
                self.grudges[holder][target] = max(0, self.grudges[holder][target] - 2)
        if self.player.name in self.countries:
            self.check_formables()
        if self.world_events_buffer:
            self.notify.push("\U0001F30D World News", self.world_events_buffer[-10:], color=Col.MAGENTA)
            self.world_events_buffer.clear()
        self.notify.flush()
        self.update_streaks()
        self.turn += 1

    def run(self):
        self.main_menu()
        while True:
            outcome = self.check_victory()
            if outcome:
                self.notify.flush()
                self.show_ending(outcome)
                self.delete_save()
                break
            self.begin_turn()
            if self.main_action_menu() == "exit":
                print("Thanks for playing!")
                break
            if self.objective_done:
                continue   # proclaimed the target nation this turn: the win shows straight away
            if self.player.name in self.countries:
                self.run_ai_turns()
            self.finish_turn()

    # -- menu system ----------------------------------------------------------------
    def main_action_menu(self):
        """Shows the main menu and routes into submenus. Loops internally for
        view-only / free actions; returns 'exit' or None once a turn-consuming
        action (or an explicit exit) has happened."""
        while True:
            choice = menu_choice(f"MAIN MENU — Turn {self.turn}/{self.max_turns}", [
                ("1", "Overview"),
                ("2", "Military"),
                ("3", "Diplomacy"),
                ("4", "Politics"),
                ("5", "Research & Tech"),
                ("6", "Espionage"),
                ("7", "End turn (do nothing)"),
                ("8", "System"),
            ], allow_back=False)
            if choice == "1":
                self.overview_menu()
            elif choice == "2" and self.military_menu():
                return None
            elif choice == "3" and self.diplomacy_menu():
                return None
            elif choice == "4" and self.politics_menu():
                return None
            elif choice == "5" and self.player_research():
                return None
            elif choice == "6" and self.player_spy():
                return None
            elif choice == "7":
                if input("Pass this turn? (yes/no): ").strip().lower() == "yes":
                    return None
            elif choice == "8" and self.system_menu() == "exit":
                return "exit"
            if self.player.name not in self.countries or self.objective_done:
                return None

    def overview_menu(self):
        while True:
            choice = menu_choice("OVERVIEW", [
                ("1", "My Status"),
                ("2", "World Standings"),
                ("3", "Diplomacy Overview (allies / pacts / grudges)"),
                ("4", "World Power Ranking"),
                ("5", "World History"),
                ("6", "Objective Progress"),
            ])
            if choice is None:
                return
            if choice == "1":
                self.status()
            elif choice == "2":
                self.world_status()
            elif choice == "3":
                self.diplomacy_overview()
            elif choice == "4":
                self.world_ranking()
            elif choice == "5":
                self.world_history()
            elif choice == "6":
                print(c(f"\n{self.objective_progress()}", Col.CYAN))
                print(c(f"  {OBJECTIVES[self.objective['id']]['desc']}", Col.DIM))

    def diplomacy_overview(self):
        p = self.player
        print(c("\n=== Diplomacy Overview ===", Col.BOLD, Col.CYAN))
        print(f"  Allies : {', '.join(sorted(p.allies)) if p.allies else 'None'}")
        active_pacts = self.active_pacts_for(p.name)
        print(f"  NAPs   : {', '.join(active_pacts) if active_pacts else 'None'}")
        held_against_me = {h: t[p.name] for h, t in self.grudges.items()
                           if t.get(p.name, 0) > 5 and h in self.countries}
        if held_against_me:
            print("  Nations that hold a grudge against you:")
            for name, amt in sorted(held_against_me.items(), key=lambda kv: -kv[1]):
                print(f"    {self.countries[name].flag} {name}: {amt:.0f}")
        else:
            print("  No one holds a significant grudge against you.")

    def politics_menu(self):
        """Returns True if a turn-consuming action happened."""
        while True:
            p = self.player
            rival = p.leading_rival_ideology()
            print(c(f"\n=== {p.flag} {p.name} — Politics ===", Col.BOLD, Col.CYAN))
            print(f"  Government: {c(IDEOLOGIES[p.government]['name'], IDEOLOGIES[p.government]['color'])}"
                  f"  |  Stability: {p.stability:.0f}%")
            print(f"  Leader: {p.leader.name}  |  Approval: {p.leader.approval:.0f}%")
            print("  Ideology support:")
            for line in self.ideology_bar(p):
                print(line)
            choice = menu_choice("POLITICS (every action ends your turn)", [
                ("1", f"Campaign for {IDEOLOGIES[p.government]['name']} (20 res)"),
                ("2", f"Suppress {IDEOLOGIES[rival]['name']} (25 res)"),
                ("3", f"Change government ({GOV_CHANGE_COST} res)"),
            ])
            if choice is None:
                return False
            if choice == "1" and self.player_campaign():
                return True
            if choice == "2" and self.player_suppress():
                return True
            if choice == "3" and self.player_change_government():
                return True

    def player_campaign(self):
        p = self.player
        cost = 20
        if p.resources < cost:
            print(c(f"Not enough resources (need {cost}).", Col.RED))
            return False
        confirm = input(f"Spend {cost} resources campaigning for "
                        f"{IDEOLOGIES[p.government]['name']}? (yes/no): ").strip().lower()
        if confirm != "yes":
            return False
        p.resources -= cost
        p.shift_ideology(p.government, random.uniform(6, 12))
        print(c(f"\U0001F4E3 Campaign complete. {IDEOLOGIES[p.government]['name']} support is now "
                f"{p.ideology_support[p.government]:.1f}%.", Col.GREEN))
        return True

    def player_suppress(self):
        p = self.player
        rival = p.leading_rival_ideology()
        cost = 25
        if p.resources < cost:
            print(c(f"Not enough resources (need {cost}).", Col.RED))
            return False
        confirm = input(f"Spend {cost} resources suppressing {IDEOLOGIES[rival]['name']} "
                        f"({p.ideology_support[rival]:.1f}% support)? This may cost you "
                        f"stability. (yes/no): ").strip().lower()
        if confirm != "yes":
            return False
        p.resources -= cost
        p.shift_ideology(rival, -random.uniform(8, 14))
        p.stability = max(0, p.stability - random.uniform(2, 6))
        print(c(f"\U0001F6A8 Suppression complete. {IDEOLOGIES[rival]['name']} support is now "
                f"{p.ideology_support[rival]:.1f}%. Stability: {p.stability:.0f}%.", Col.GREEN))
        return True

    def military_menu(self):
        """Returns True if a turn-consuming action happened."""
        while True:
            choice = menu_choice("MILITARY", [
                ("1", "Attack a Territory"),
                ("2", "Continental Offensive (attack all reachable in one continent)"),
                ("3", "Build Units"),
                ("4", "Launch Nuke"),
            ])
            if choice is None:
                return False
            if choice == "1" and self.player_attack():
                return True
            if choice == "2" and self.player_attack_continent():
                return True
            if choice == "3" and self.player_build():
                return True
            if choice == "4" and self.player_nuke():
                return True

    def diplomacy_menu(self):
        """Returns True if a turn-consuming action happened."""
        while True:
            choice = menu_choice("DIPLOMACY", [
                ("1", "Propose Alliance"),
                ("2", "Propose Non-Aggression Pact"),
                ("3", "Merge With Ally"),
                ("4", "Form a Nation (free action)"),
            ])
            if choice is None:
                return False
            if choice == "1" and self.player_form_alliance():
                return True
            if choice == "2" and self.player_pact():
                return True
            if choice == "3" and self.player_merge():
                return True
            if choice == "4":
                self.player_form_nation()
                if self.objective_done:
                    return False

    def system_menu(self):
        while True:
            choice = menu_choice("SYSTEM", [
                ("1", "Save Game"),
                ("2", "Help"),
                ("3", "Exit"),
            ])
            if choice is None:
                return None
            if choice == "1":
                self.save_game()
            elif choice == "2":
                self.print_help()
            elif choice == "3":
                confirm = input("Are you sure you want to exit? Your game is autosaved at the start "
                                "of each turn. (yes/no): ").strip().lower()
                if confirm == "yes":
                    return "exit"

    def print_help(self):
        print(c(f"""
World Conqueror — quick guide

  Overview  - Your stats, world standings, diplomatic relationships, the world
              power ranking, the history log, and progress toward your objective
  Military  - Attack a single territory, launch a Continental Offensive against
              every reachable territory on one continent at once, build units,
              or launch a nuke
  Diplomacy - Propose alliances / pacts, merge with an ally into one nation, or
              proclaim a formable nation (free action)
  Politics  - Campaign for your ideology, suppress a rival one, or change your
              government outright
  Research  - Spend research points on techs, or convert resources into RP (free)
  Espionage - Spy on a rival for intel, or attempt sabotage
  System    - Save your game, view this help, or exit

You pick an objective at the start: World Conquest, Economic Power, Grand
Alliance, Nation Builder, Tech Supremacy, Superpower, Survival or Sandbox. Only
your objective (or conquering literally everyone) wins the game early; otherwise
the game ends on the last turn and the strongest power wins.

Combat needs land adjacency to the target, or a navy to invade overseas. A
nation down to its LAST territory defends at x{LAST_STAND_BONUS}, and the first win against it
only breaches its defences: a second win within {BREACH_WINDOW_TURNS} turns finishes it. A
Continental Offensive hits every reachable territory on one continent in a
single turn, but each front gets only part of your strength (and risks only
part of your army).

Hold every territory a formable nation needs (the Soviet Union, the European
Union, the Ottoman Empire and 12 more) and you can proclaim it: you are renamed
and get a big boost. AI nations will form them too.

Nukes need the Nuclear Program tech, and you can only stockpile {self.nuke_cap} this game.
Nuclear powers usually retaliate, and the whole world remembers who fired first.
AIs leave you alone for the first {AI_GRACE_TURNS} turns.

Low stability lets rival ideologies grow. Democracies hold elections, unstable
nations risk coups, and a nation torn between ideologies can split in a civil
war. Decision events will ask how you respond to crises.

Type either a country's full name or its abbreviation when choosing one. The
game autosaves at the start of every turn.
""", Col.CYAN))


def print_banner():
    print(c("=" * 62, Col.CYAN))
    print(c("   \U0001F30D  W O R L D   C O N Q U E R O R  \U0001F30D", Col.BOLD, Col.CYAN))
    print("   geography · diplomacy · espionage · the bomb")
    print("   45 nations, 15 formable empires, 8 ways to win.")
    print(c("   Made by Reedman27 · github.com/Reedman27/World-conquer", Col.DIM))
    print(c("=" * 62, Col.CYAN))


def main():
    try:
        Game().run()
    except KeyboardInterrupt:
        print("\n\nGame interrupted. Goodbye!")
        sys.exit(0)
    except EOFError:
        print("\n\nInput stream ended. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
