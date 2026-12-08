"""Source registry and the category taxonomy.

Every source here is a publisher's own public RSS/Atom feed (or YouTube channel
feed for video). WORLDVIEW only stores the headline, the publisher-supplied
summary, the publisher-supplied image URL and a link back. Full articles are
never copied; readers are sent to the original publisher.
"""
import re

CATEGORIES = [
    # slug, label, short description
    ("world", "World", "International affairs and global developments"),
    ("politics", "Politics", "Governments, elections and power"),
    ("business", "Business", "Companies, industry and trade"),
    ("economics", "Economics", "Growth, inflation, jobs and policy"),
    ("markets", "Finance & Markets", "Stocks, bonds, currencies and commodities"),
    ("technology", "Technology", "Devices, software, platforms and the internet"),
    ("ai", "Artificial Intelligence", "Models, research, regulation and impact"),
    ("science", "Science", "Discoveries and research"),
    ("space", "Space & Astronomy", "Missions, launches and the cosmos"),
    ("climate", "Environment & Climate", "Planet, nature and the energy transition"),
    ("health", "Health", "Medicine, public health and wellbeing"),
    ("education", "Education", "Schools, universities and learning"),
    ("sports", "Sports", "Results, tournaments and athletes"),
    ("entertainment", "Entertainment", "Music, celebrities and the arts"),
    ("film-tv", "Cinema & Television", "Film, series and streaming"),
    ("culture", "Culture", "Arts, books, ideas and society"),
    ("travel", "Travel", "Destinations and the travel industry"),
    ("lifestyle", "Lifestyle", "Food, style, home and living"),
    ("history", "History", "The past and how it shapes today"),
    ("opinion", "Opinion & Editorials", "Commentary and analysis"),
    ("investigations", "Investigations", "Accountability and in-depth reporting"),
    ("good-news", "Good News", "Progress, solutions and uplifting stories"),
    ("explainers", "Explainers", "Context to understand the news"),
    ("live", "Live Coverage", "Developing stories as they unfold"),
]
CATEGORY_SLUGS = [c[0] for c in CATEGORIES]

# Publishers whose full text we may show in full, and under what terms.
OPEN_LICENSE = {
    "The Conversation": ("CC BY-ND 4.0", "https://creativecommons.org/licenses/by-nd/4.0/"),
    "Global Voices": ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/"),
    "NASA": ("Public domain (NASA)", "https://www.nasa.gov/nasa-brand-center/images-and-media/"),
}

# (publisher, url, default categories, region hint or None, kind)
FEEDS = [
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml", ["business"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml", ["technology"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", ["science"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/health/rss.xml", ["health"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/education/rss.xml", ["education"], "GB", "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml", ["entertainment", "culture"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/politics/rss.xml", ["politics"], "GB", "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/asia/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/africa/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/europe/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/latin_america/rss.xml", ["world"], None, "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml", ["world"], "IN", "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/asia/china/rss.xml", ["world"], "CN", "article"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/australia/rss.xml", ["world"], "AU", "article"),
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", ["sports"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", ["world"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml", ["politics"], "US", "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml", ["business"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml", ["economics"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/YourMoney.xml", ["markets"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", ["technology"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml", ["science"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Space.xml", ["space"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Climate.xml", ["climate"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Health.xml", ["health"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Education.xml", ["education"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Arts.xml", ["culture"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Movies.xml", ["film-tv"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Television.xml", ["film-tv"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Travel.xml", ["travel"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Style.xml", ["lifestyle"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Opinion.xml", ["opinion"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/MiddleEast.xml", ["world"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Africa.xml", ["world"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Americas.xml", ["world"], None, "article"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Europe.xml", ["world"], None, "article"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", ["world"], None, "article"),
    ("France 24", "https://www.france24.com/en/rss", ["world"], None, "article"),
    ("DW", "https://rss.dw.com/rdf/rss-en-all", ["world"], None, "article"),
    ("NPR", "https://feeds.npr.org/1001/rss.xml", ["world"], None, "article"),
    ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss", ["world"], "IN", "article"),
    ("The Japan Times", "https://www.japantimes.co.jp/feed/", ["world"], "JP", "article"),
    ("Africanews", "https://www.africanews.com/feed/rss", ["world"], None, "article"),
    ("ABC News (Australia)", "https://www.abc.net.au/news/feed/51120/rss.xml", ["world"], "AU", "article"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", ["business"], None, "article"),
    ("CNBC", "https://www.cnbc.com/id/15839069/device/rss/rss.html", ["markets"], None, "article"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", ["technology"], None, "article"),
    ("MIT Technology Review", "https://www.technologyreview.com/feed/", ["technology", "ai"], None, "article"),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", ["ai"], None, "article"),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", ["science"], None, "article"),
    ("Science News", "https://www.sciencenews.org/feed", ["science"], None, "article"),
    ("NASA", "https://www.nasa.gov/news-release/feed/", ["space"], "US", "article"),
    ("Space.com", "https://www.space.com/feeds/all", ["space"], None, "article"),
    ("Smithsonian Magazine", "https://www.smithsonianmag.com/rss/history/", ["history"], None, "article"),
    ("ProPublica", "https://feeds.propublica.org/propublica/main", ["investigations"], "US", "article"),
    ("Vox", "https://www.vox.com/rss/index.xml", ["explainers"], None, "article"),
    # Openly licensed: full text may be republished with credit and a link back.
    ("The Conversation", "https://theconversation.com/global/articles.atom", ["explainers"], None, "article"),
    ("The Conversation", "https://theconversation.com/uk/articles.atom", ["explainers"], "GB", "article"),
    ("The Conversation", "https://theconversation.com/africa/articles.atom", ["explainers"], None, "article"),
    ("The Conversation", "https://theconversation.com/au/articles.atom", ["explainers"], "AU", "article"),
    ("Global Voices", "https://globalvoices.org/feed/", ["world", "culture"], None, "article"),
    ("Mongabay", "https://news.mongabay.com/feed/", ["climate", "science"], None, "article"),
    ("YES! Magazine", "https://www.yesmagazine.org/feed", ["good-news", "lifestyle"], None, "article"),
    ("Democracy Now!", "https://www.democracynow.org/democracynow.rss", ["politics", "world"], None, "article"),
    ("Good News Network", "https://www.goodnewsnetwork.org/feed/", ["good-news"], None, "article"),
    # Video: publishers' official YouTube channel feeds, embedded with YouTube's player.
    ("Al Jazeera English", "https://www.youtube.com/feeds/videos.xml?channel_id=UCNye-wNBqNL5ZzHSJj3l8Bg", ["world"], None, "video"),
    ("BBC News", "https://www.youtube.com/feeds/videos.xml?channel_id=UC16niRr50-MSBwiO3YDb3RA", ["world"], None, "video"),
    ("DW News", "https://www.youtube.com/feeds/videos.xml?channel_id=UCknLrEdhRCp1aegoMqRaCZg", ["world"], None, "video"),
    ("France 24 English", "https://www.youtube.com/feeds/videos.xml?channel_id=UCQfwfsi5VrQ8yKZ-UWmAEFg", ["world"], None, "video"),
    ("PBS NewsHour", "https://www.youtube.com/feeds/videos.xml?channel_id=UC6ZFN9Tx6xh-skXCuRHCDpQ", ["politics"], "US", "video"),
    ("Associated Press", "https://www.youtube.com/feeds/videos.xml?channel_id=UC52X5wxOL_s5yw0dQk7NtgA", ["world"], None, "video"),
    ("NASA", "https://www.youtube.com/feeds/videos.xml?channel_id=UCLA_DiR1FfKNvjuUpBHmylQ", ["space", "science"], None, "video"),
    ("SciShow Kids", "https://www.youtube.com/feeds/videos.xml?channel_id=UCRFIPG2u1DxKLNuE3y2SjHA", ["junior"], None, "video"),
]

# Keyword rules add categories beyond a feed's default.
_KW = {
    "ai": r"\b(AI|A\.I\.|artificial intelligence|machine learning|chatbot|ChatGPT|OpenAI|Anthropic|Claude|Gemini|LLM|large language model|neural network|deepfake|generative)\b",
    "space": r"\b(NASA|SpaceX|ESA|ISRO|rocket|astronaut|orbit|satellite|Mars|moon|lunar|asteroid|comet|galaxy|telescope|Artemis|Starship|exoplanet|black hole|cosmic)\b",
    "climate": r"\b(climate|emissions|carbon|net zero|heatwave|wildfire|flood(?:s|ing)?|drought|hurricane|cyclone|typhoon|renewable|solar power|wind power|deforestation|biodiversity|COP\d+|glacier|pollution|environment(?:al)?)\b",
    "health": r"\b(health|hospital|vaccine|virus|outbreak|cancer|disease|NHS|(?-i:WHO)|pandemic|medical|doctors?|nurses?|mental health|obesity|malaria|measles|cholera|mpox)\b",
    "markets": r"\b(stocks?|shares|Dow|S&P|Nasdaq|FTSE|Nikkei|Sensex|bond yields?|Wall Street|investors|oil prices?|gold price|bitcoin|crypto|currency|dollar|euro|rupee|yen|market rally|sell-?off)\b",
    "economics": r"\b(inflation|GDP|recession|interest rates?|central bank|Federal Reserve|the Fed|ECB|Bank of England|RBI|unemployment|tariffs?|trade deficit|economy|economic|budget deficit|IMF|World Bank)\b",
    "politics": r"\b(election|elections|vote|voters|parliament|senate|congress|president|prime minister|minister|campaign|referendum|coalition|opposition|lawmakers|legislation|impeach)\b",
    "sports": r"\b(football|soccer|cricket|tennis|Olympics?|World Cup|Premier League|NBA|NFL|F1|Formula 1|rugby|golf|match|tournament|championship|goal|striker|coach|boxing|boxer|heavyweight|fight night|UFC|MMA|Grand Prix|Champions League|La Liga|Bundesliga|Serie A|NHL|MLB|IPL|Test match|innings|wicket|playoffs?)\b",
    "film-tv": r"\b(film|movie|box office|Oscars?|Netflix|TV series|streaming|Hollywood|Bollywood|film director|actor|actress|TV show|Emmy)\b",
    "education": r"\b(school|schools|students?|teachers?|university|universities|exam|exams|curriculum|tuition|campus)\b",
    "travel": r"\b(tourism|tourists?|airline|airport|flights?|visa|holiday|travel)\b",
    "history": r"\b(ancient|archaeolog\w+|centuries-old|historic|anniversary|World War|medieval|fossil)\b",
    "explainers": r"(^(What|Why|How|Who) (is|are|was|does|do|did|happened|will|could)\b|\bexplained\b|\bexplainer\b|\bwhat we know\b|\bwhat to know\b|\bQ&A\b)",
    "investigations": r"\b(investigation|investigates|leaked documents|whistleblower|probe reveals|exclusive:)\b",
    "good-news": r"\b(breakthrough|rescued|record high for conservation|celebrates|volunteers|cured|saved|restored|returns to the wild|first ever)\b",
    "opinion": r"^(Opinion|Comment|Analysis|Editorial)\s*[:|]",
    "business": r"\b(company|companies|CEO|merger|acquisition|earnings|profit|revenue|startup|layoffs|IPO|shareholders?|demerger|restructuring|quarterly|CFO|stake|takeover)\b",
    "technology": r"\b(tech|smartphone|iPhone|Apple|Google|Microsoft|Meta|Amazon|software|chip|chips|semiconductor|cyber ?attack|hackers?|app|social media|TikTok)\b",
}
_KW = {k: re.compile(v, re.I if k not in ("ai",) else 0) for k, v in _KW.items()}
_LIVE = re.compile(r"(/live/|/live-|live updates|live:|\blive blog\b|as it happened)", re.I)
# Words that make a story inappropriate as "good news" even if a keyword matched.
_GRIM = re.compile(r"\b(killed|dead|death|dies|died|war|attack|shooting|murder|bomb|crash|abuse|rape|terror|missile|massacre|injured)\b", re.I)


def classify(title, summary, url, default_cats):
    cats = list(default_cats)
    text = f"{title}. {summary}"
    for slug, rx in _KW.items():
        if slug in cats:
            continue
        target = title if slug in ("explainers", "opinion") else text
        if rx.search(target or ""):
            if slug == "good-news" and _GRIM.search(text):
                continue
            # Avoid tagging everything with a weak signal: require title hit for broad ones.
            if slug in ("politics", "business", "technology", "sports", "education", "travel") and not rx.search(title or ""):
                continue
            cats.append(slug)
    if _LIVE.search(f"{url} {title}"):
        cats.append("live")
    return cats


def is_grim(text):
    return bool(_GRIM.search(text or ""))


# Broader coverage: merge in the probed extra feeds (skipping URLs already listed above).
from .feeds_extra import EXTRA as _EXTRA
_have = {f[1] for f in FEEDS}
FEEDS = FEEDS + [f for f in _EXTRA if f[1] not in _have]
