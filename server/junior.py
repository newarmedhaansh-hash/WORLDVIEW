"""Static, hand-checked content for WORLDVIEW Junior: knowledge cards, weekly challenge, glossary.
Everything here is evergreen general knowledge, so it never depends on the news cycle or on AI."""
import re
import time

JUNIOR_CATEGORIES = [
    {"slug": "world-around-us", "label": "World Around Us", "emoji": "🌍", "color": "#2F80ED"},
    {"slug": "science", "label": "Science for Kids", "emoji": "🔬", "color": "#9B51E0"},
    {"slug": "animals-nature", "label": "Animals & Nature", "emoji": "🐘", "color": "#27AE60"},
    {"slug": "space", "label": "Space Exploration", "emoji": "🚀", "color": "#1F3A93"},
    {"slug": "technology", "label": "Technology", "emoji": "🤖", "color": "#00A8B5"},
    {"slug": "history", "label": "History", "emoji": "🏺", "color": "#C9822B"},
    {"slug": "sports", "label": "Sports", "emoji": "⚽", "color": "#EB5757"},
    {"slug": "discoveries", "label": "Amazing Discoveries", "emoji": "✨", "color": "#F2994A"},
    {"slug": "environment", "label": "Environment", "emoji": "🌱", "color": "#219653"},
    {"slug": "good-news", "label": "Good News", "emoji": "🌈", "color": "#E0559B"},
]

CARDS = [
    ("🐙", "Octopuses have three hearts", "Two pump blood to the gills and one pumps it to the rest of the body.", "science"),
    ("🌕", "The Moon is moving away", "It drifts about 3.8 centimetres farther from Earth every year, roughly how fast your fingernails grow.", "space"),
    ("🌳", "Trees can share food", "Underground fungus networks help some trees pass sugars and nutrients to each other.", "nature"),
    ("⚡", "Lightning is hot", "A lightning bolt is several times hotter than the surface of the Sun.", "science"),
    ("🐝", "Honey bees dance", "A bee can tell the others where flowers are by doing a 'waggle dance'.", "nature"),
    ("🪐", "A day on Venus is very long", "Venus spins so slowly that one day there lasts longer than its year.", "space"),
    ("🦒", "Giraffes have the same neck bones as you", "A giraffe has seven neck bones, just like a human. Theirs are just much longer.", "nature"),
    ("💧", "Water is everywhere", "About 71 percent of Earth's surface is covered by water, and most of it is salty ocean.", "earth"),
    ("🧠", "Your brain uses lots of energy", "Your brain is only about 2 percent of your body weight but uses around 20 percent of its energy.", "body"),
    ("🏔️", "Mount Everest is growing", "The tectonic plates pushing the Himalayas up make Everest rise a few millimetres each year.", "earth"),
    ("🐧", "Penguins can't fly, but they swim fast", "Their wings work like flippers and some penguins can swim faster than you can run.", "nature"),
    ("🌈", "A rainbow is a circle", "From a plane or a high place you can sometimes see the whole circle. On the ground the horizon hides the bottom half.", "science"),
    ("📡", "Voyager 1 is very far", "Launched in 1977, this space probe is now the farthest human-made object from Earth.", "space"),
    ("🦷", "Sharks lose lots of teeth", "A shark can grow and lose thousands of teeth in its lifetime.", "nature"),
    ("🌋", "Volcanoes make new land", "The Hawaiian Islands were built by volcanoes erupting from the sea floor over millions of years.", "earth"),
    ("🕰️", "Ancient Egyptians had paper-like writing", "They made papyrus from a river plant and wrote on it more than 4,000 years ago.", "history"),
    ("🎵", "Sound needs something to travel through", "Sound moves through air, water and solids, but not through empty space.", "science"),
    ("🐘", "Elephants hear with their feet", "They can feel low rumbles through the ground that other elephants make from far away.", "nature"),
]

# (question, options, answer index, explanation)
CHALLENGES = [
    ("Which planet is closest to the Sun?", ["Venus", "Mercury", "Mars"], 1, "Mercury is the closest planet to the Sun."),
    ("What do plants take in from the air to make food?", ["Oxygen", "Carbon dioxide", "Nitrogen"], 1, "Plants use carbon dioxide, water and sunlight to make food. This is called photosynthesis."),
    ("How many continents are there on Earth?", ["5", "7", "9"], 1, "There are seven: Africa, Antarctica, Asia, Australia/Oceania, Europe, North America and South America."),
    ("What is the largest ocean?", ["Atlantic", "Indian", "Pacific"], 2, "The Pacific Ocean is the biggest and deepest."),
    ("Which animal is the largest on Earth?", ["African elephant", "Blue whale", "Giraffe"], 1, "Blue whales are the biggest animals known to have ever lived."),
    ("What gas do we need to breathe to live?", ["Oxygen", "Helium", "Carbon dioxide"], 0, "Our bodies use oxygen from the air."),
    ("What is the Earth's natural satellite called?", ["Sun", "Moon", "Star"], 1, "The Moon goes around the Earth."),
    ("Which of these is a renewable energy source?", ["Coal", "Wind", "Oil"], 1, "Wind keeps blowing, so we can use it again and again."),
    ("What is frozen water called?", ["Steam", "Ice", "Vapour"], 1, "Water becomes ice when it gets cold enough."),
    ("Which country is both a country and a continent?", ["Australia", "Brazil", "Egypt"], 0, "Australia is often called a country and a continent."),
    ("How many legs does an insect have?", ["4", "6", "8"], 1, "All insects have six legs."),
    ("What force pulls things toward the ground?", ["Gravity", "Magnetism", "Friction"], 0, "Gravity pulls objects toward the centre of the Earth."),
]

GLOSSARY = {
    "inflation": "when prices of things go up over time",
    "economy": "all the buying, selling and making of things in a country",
    "election": "when people vote to choose a leader",
    "parliament": "a group of people who make a country's laws",
    "climate": "the usual weather in a place over many years",
    "emissions": "gases that go into the air, often from cars and factories",
    "renewable": "something that doesn't run out, like wind or sunlight",
    "satellite": "an object that circles a planet or moon",
    "telescope": "a tool that makes faraway things look closer",
    "astronomer": "a scientist who studies space",
    "species": "a kind of living thing, like a tiger or an oak tree",
    "endangered": "in danger of dying out forever",
    "fossil": "the old remains of a plant or animal turned into stone",
    "archaeologist": "a scientist who studies the past by digging up old things",
    "ancient": "from a very, very long time ago",
    "vaccine": "a medicine that helps your body fight a germ",
    "ecosystem": "all the living things and the place they live, working together",
    "habitat": "the natural home of an animal or plant",
    "conservation": "looking after nature so it stays healthy",
    "artificial intelligence": "computer programs that can learn and do smart things",
    "algorithm": "a set of steps a computer follows",
    "tournament": "a series of games to find the winner",
    "champion": "the winner of a competition",
    "astronaut": "a person who travels into space",
    "orbit": "the path something takes as it goes around a planet or star",
    "diplomat": "a person who talks with other countries to keep the peace",
    "refugee": "a person who had to leave their home to stay safe",
    "volcano": "a mountain that can shoot out hot melted rock",
    "earthquake": "when the ground shakes",
    "glacier": "a huge, slow-moving river of ice",
    "rainforest": "a thick, warm forest where lots of rain falls",
    "coral": "tiny sea animals that build colourful reefs",
    "biodiversity": "all the different kinds of life in a place",
    "census": "when a country counts all the people who live there",
    "treaty": "a written agreement between countries",
    "scientist": "a person who studies how things work by testing ideas",
}
_GLOSS_RX = re.compile(r"\b(" + "|".join(sorted((re.escape(k) for k in GLOSSARY), key=len, reverse=True)) + r")\b", re.I)


def vocab_for(text, limit=3):
    out, seen = [], set()
    for m in _GLOSS_RX.finditer(text or ""):
        w = m.group(1).lower()
        if w not in seen:
            seen.add(w)
            out.append({"word": w, "meaning": GLOSSARY[w]})
        if len(out) >= limit:
            break
    return out


def daily_cards(n=3):
    day = int(time.time() // 86400)
    return [{"emoji": e, "title": t, "text": x, "topic": k} for e, t, x, k in (CARDS[(day * n + i) % len(CARDS)] for i in range(n))]


def fun_fact_for(article):
    cats = set(article.get("categories") or [])
    pool = [c for c in CARDS if (c[3] == "space" and "space" in cats) or (c[3] in ("nature", "earth") and "climate" in cats)
            or (c[3] == "science" and "science" in cats) or (c[3] == "history" and "history" in cats)]
    if not pool:
        return None
    c = pool[article["id"] % len(pool)]
    return {"emoji": c[0], "title": c[1], "text": c[2]}


def weekly_challenge():
    week = int(time.time() // (86400 * 7))
    qs = [CHALLENGES[(week * 5 + i) % len(CHALLENGES)] for i in range(5)]
    return {"week": week, "title": "This week's knowledge challenge",
            "questions": [{"q": q, "options": o, "answer": a, "why": w} for q, o, a, w in qs]}
