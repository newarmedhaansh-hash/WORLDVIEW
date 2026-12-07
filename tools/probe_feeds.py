"""Probe candidate RSS/Atom feeds; print the ones that respond, parse, and have recent items.
Usage: .venv/bin/python tools/probe_feeds.py > tools/good_feeds.json"""
import asyncio, json, sys, time
import feedparser, httpx

# (publisher, url, default_cats, region_hint, kind)
C = []
def add(pub, cats, region, *urls):
    for u in urls:
        C.append((pub, u, cats, region, "article"))

# --- BBC (many sections)
for slug, cats, reg in [
    ("world/africa", ["world"], None), ("world/asia", ["world"], None), ("world/europe", ["world"], None),
    ("world/latin_america", ["world"], None), ("world/middle_east", ["world"], None), ("world/us_and_canada", ["world"], "US"),
    ("world/australia", ["world"], "AU"), ("world/asia/india", ["world"], "IN"), ("world/asia/china", ["world"], "CN"),
    ("uk", ["world"], "GB"), ("politics", ["politics"], "GB"), ("business", ["business"], None), ("technology", ["technology"], None),
    ("science_and_environment", ["science", "climate"], None), ("health", ["health"], None), ("education", ["education"], None),
    ("entertainment_and_arts", ["entertainment", "culture"], None)]:
    add("BBC News", cats, reg, f"https://feeds.bbci.co.uk/news/{slug}/rss.xml")
for slug, cats in [("football", ["sports"]), ("cricket", ["sports"]), ("formula1", ["sports"]), ("tennis", ["sports"]), ("rugby-union", ["sports"]), ("golf", ["sports"])]:
    add("BBC Sport", cats, None, f"https://feeds.bbci.co.uk/sport/{slug}/rss.xml")

# --- The Guardian
for slug, cats, reg in [
    ("world", ["world"], None), ("uk-news", ["world"], "GB"), ("us-news", ["world"], "US"), ("australia-news", ["world"], "AU"),
    ("world/africa", ["world"], None), ("world/europe-news", ["world"], None), ("world/asia-pacific", ["world"], None),
    ("world/middleeast", ["world"], None), ("world/americas", ["world"], None), ("world/india", ["world"], "IN"), ("world/china", ["world"], "CN"),
    ("politics", ["politics"], None), ("business", ["business"], None), ("technology", ["technology"], None), ("science", ["science"], None),
    ("environment", ["climate"], None), ("environment/climate-crisis", ["climate"], None), ("global-development", ["world"], None),
    ("culture", ["culture"], None), ("film", ["film-tv", "entertainment"], None), ("tv-and-radio", ["film-tv"], None), ("music", ["entertainment"], None),
    ("books", ["culture"], None), ("artanddesign", ["culture"], None), ("sport", ["sports"], None), ("football", ["sports"], None),
    ("lifeandstyle", ["lifestyle"], None), ("food", ["lifestyle"], None), ("travel", ["travel"], None), ("education", ["education"], None),
    ("commentisfree", ["opinion"], None), ("society", ["health"], None), ("money", ["business"], None), ("games", ["technology", "entertainment"], None)]:
    add("The Guardian", cats, reg, f"https://www.theguardian.com/{slug}/rss")

# --- NPR
for n, cats in [(1001, ["world"]), (1014, ["politics"]), (1006, ["business"]), (1019, ["technology"]), (1007, ["science"]), (1128, ["health"]),
                (1008, ["culture"]), (1045, ["culture"]), (1039, ["entertainment"]), (1055, ["sports"]), (1025, ["lifestyle"]), (1013, ["opinion"]), (1057, ["education"])]:
    add("NPR", cats, "US", f"https://feeds.npr.org/{n}/rss.xml")

# --- NYT sections
for slug, cats, reg in [
    ("World", ["world"], None), ("Americas", ["world"], None), ("AsiaPacific", ["world"], None), ("Europe", ["world"], None),
    ("MiddleEast", ["world"], None), ("Africa", ["world"], None), ("Politics", ["politics"], "US"), ("Business", ["business"], None),
    ("Economy", ["economics"], None), ("Technology", ["technology"], None), ("Science", ["science"], None), ("Space", ["space"], None),
    ("Health", ["health"], None), ("Climate", ["climate"], None), ("Education", ["education"], None), ("Arts", ["culture"], None),
    ("Movies", ["film-tv"], None), ("Television", ["film-tv"], None), ("Music", ["entertainment"], None), ("Books", ["culture"], None),
    ("Sports", ["sports"], None), ("Travel", ["travel"], None), ("Style", ["lifestyle"], None), ("Food", ["lifestyle"], None),
    ("Opinion", ["opinion"], None), ("Well", ["health", "lifestyle"], None), ("US", ["world"], "US"), ("Soccer", ["sports"], None), ("Tennis", ["sports"], None)]:
    add("The New York Times", cats, reg, f"https://rss.nytimes.com/services/xml/rss/nyt/{slug}.xml")

# --- Other international wire-style / broadcasters
add("Al Jazeera", ["world"], None, "https://www.aljazeera.com/xml/rss/all.xml")
add("DW", ["world"], None, "https://rss.dw.com/rdf/rss-en-all", "https://rss.dw.com/rdf/rss-en-world", "https://rss.dw.com/rdf/rss-en-bus", "https://rss.dw.com/rdf/rss-en-sci", "https://rss.dw.com/rdf/rss-en-eu", "https://rss.dw.com/rdf/rss-en-asia", "https://rss.dw.com/rdf/rss-en-africa", "https://rss.dw.com/rdf/rss-en-lat")
add("France 24", ["world"], "FR", "https://www.france24.com/en/rss", "https://www.france24.com/en/europe/rss", "https://www.france24.com/en/middle-east/rss", "https://www.france24.com/en/africa/rss", "https://www.france24.com/en/asia-pacific/rss", "https://www.france24.com/en/americas/rss", "https://www.france24.com/en/business/rss", "https://www.france24.com/en/sport/rss", "https://www.france24.com/en/culture/rss", "https://www.france24.com/en/tech/rss", "https://www.france24.com/en/ecology/rss")
add("Euronews", ["world"], None, "https://www.euronews.com/rss?format=mrss", "https://www.euronews.com/rss?level=theme&name=news", "https://www.euronews.com/rss?level=theme&name=business", "https://www.euronews.com/rss?level=theme&name=travel", "https://www.euronews.com/rss?level=theme&name=culture", "https://www.euronews.com/rss?level=theme&name=sport")
add("Sky News", ["world"], "GB", "https://feeds.skynews.com/feeds/rss/world.xml", "https://feeds.skynews.com/feeds/rss/uk.xml", "https://feeds.skynews.com/feeds/rss/politics.xml", "https://feeds.skynews.com/feeds/rss/business.xml", "https://feeds.skynews.com/feeds/rss/technology.xml", "https://feeds.skynews.com/feeds/rss/entertainment.xml", "https://feeds.skynews.com/feeds/rss/us.xml")
add("The Independent", ["world"], "GB", "https://www.independent.co.uk/news/world/rss", "https://www.independent.co.uk/news/uk/rss", "https://www.independent.co.uk/news/business/rss", "https://www.independent.co.uk/life-style/rss", "https://www.independent.co.uk/sport/rss", "https://www.independent.co.uk/arts-entertainment/rss", "https://www.independent.co.uk/climate-change/rss", "https://www.independent.co.uk/tech/rss", "https://www.independent.co.uk/news/science/rss", "https://www.independent.co.uk/travel/rss", "https://www.independent.co.uk/voices/rss")
add("The Telegraph", ["world"], "GB", "https://www.telegraph.co.uk/rss.xml", "https://www.telegraph.co.uk/news/world/rss.xml", "https://www.telegraph.co.uk/business/rss.xml", "https://www.telegraph.co.uk/technology/rss.xml")
add("CNN", ["world"], "US", "http://rss.cnn.com/rss/edition.rss", "http://rss.cnn.com/rss/edition_world.rss", "http://rss.cnn.com/rss/edition_africa.rss", "http://rss.cnn.com/rss/edition_americas.rss", "http://rss.cnn.com/rss/edition_asia.rss", "http://rss.cnn.com/rss/edition_europe.rss", "http://rss.cnn.com/rss/edition_meast.rss", "http://rss.cnn.com/rss/money_news_international.rss", "http://rss.cnn.com/rss/edition_technology.rss", "http://rss.cnn.com/rss/edition_space.rss", "http://rss.cnn.com/rss/edition_entertainment.rss", "http://rss.cnn.com/rss/edition_sport.rss", "http://rss.cnn.com/rss/edition_travel.rss")
add("ABC News (US)", ["world"], "US", "https://abcnews.go.com/abcnews/internationalheadlines", "https://abcnews.go.com/abcnews/topstories", "https://abcnews.go.com/abcnews/usheadlines", "https://abcnews.go.com/abcnews/politicsheadlines", "https://abcnews.go.com/abcnews/technologyheadlines", "https://abcnews.go.com/abcnews/healthheadlines", "https://abcnews.go.com/abcnews/entertainmentheadlines", "https://abcnews.go.com/abcnews/sportsheadlines")
add("CBS News", ["world"], "US", "https://www.cbsnews.com/latest/rss/world", "https://www.cbsnews.com/latest/rss/main", "https://www.cbsnews.com/latest/rss/politics", "https://www.cbsnews.com/latest/rss/technology", "https://www.cbsnews.com/latest/rss/science", "https://www.cbsnews.com/latest/rss/health", "https://www.cbsnews.com/latest/rss/entertainment", "https://www.cbsnews.com/latest/rss/moneywatch")
add("NBC News", ["world"], "US", "https://feeds.nbcnews.com/nbcnews/public/world", "https://feeds.nbcnews.com/nbcnews/public/news", "https://feeds.nbcnews.com/nbcnews/public/politics", "https://feeds.nbcnews.com/nbcnews/public/business", "https://feeds.nbcnews.com/nbcnews/public/tech", "https://feeds.nbcnews.com/nbcnews/public/science", "https://feeds.nbcnews.com/nbcnews/public/health")
add("The Washington Post", ["world"], "US", "https://feeds.washingtonpost.com/rss/world", "https://feeds.washingtonpost.com/rss/politics", "https://feeds.washingtonpost.com/rss/business", "https://feeds.washingtonpost.com/rss/business/technology", "https://feeds.washingtonpost.com/rss/national", "https://feeds.washingtonpost.com/rss/sports", "https://feeds.washingtonpost.com/rss/entertainment", "https://feeds.washingtonpost.com/rss/lifestyle", "https://feeds.washingtonpost.com/rss/opinions")
add("Politico", ["politics"], "US", "https://www.politico.com/rss/politicopicks.xml", "https://www.politico.com/rss/congress.xml", "https://www.politico.eu/feed/")
add("The Hill", ["politics"], "US", "https://thehill.com/news/feed/", "https://thehill.com/policy/technology/feed/", "https://thehill.com/policy/healthcare/feed/", "https://thehill.com/policy/energy-environment/feed/", "https://thehill.com/policy/international/feed/")
add("Fox News", ["world"], "US", "https://moxie.foxnews.com/google-publisher/world.xml", "https://moxie.foxnews.com/google-publisher/politics.xml", "https://moxie.foxnews.com/google-publisher/tech.xml", "https://moxie.foxnews.com/google-publisher/science.xml", "https://moxie.foxnews.com/google-publisher/health.xml")
add("USA Today", ["world"], "US", "https://rssfeeds.usatoday.com/UsatodaycomWorld-TopStories", "https://rssfeeds.usatoday.com/usatoday-NewsTopStories", "https://rssfeeds.usatoday.com/UsatodaycomTech-TopStories", "https://rssfeeds.usatoday.com/usatodaycommoney-topstories", "https://rssfeeds.usatoday.com/UsatodaycomSports-TopStories")
add("CBC", ["world"], "CA", "https://www.cbc.ca/webfeed/rss/rss-topstories", "https://www.cbc.ca/webfeed/rss/rss-world", "https://www.cbc.ca/webfeed/rss/rss-canada", "https://www.cbc.ca/webfeed/rss/rss-politics", "https://www.cbc.ca/webfeed/rss/rss-business", "https://www.cbc.ca/webfeed/rss/rss-technology", "https://www.cbc.ca/webfeed/rss/rss-health", "https://www.cbc.ca/webfeed/rss/rss-sports", "https://www.cbc.ca/webfeed/rss/rss-arts")
add("The Globe and Mail", ["world"], "CA", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/world/", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/canada/", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/")
add("ABC News Australia", ["world"], "AU", "https://www.abc.net.au/news/feed/51120/rss.xml", "https://www.abc.net.au/news/feed/2942460/rss.xml", "https://www.abc.net.au/news/feed/45910/rss.xml", "https://www.abc.net.au/news/feed/52278/rss.xml")
add("Sydney Morning Herald", ["world"], "AU", "https://www.smh.com.au/rss/feed.xml", "https://www.smh.com.au/rss/world.xml", "https://www.smh.com.au/rss/business.xml", "https://www.smh.com.au/rss/technology.xml")
add("The Age", ["world"], "AU", "https://www.theage.com.au/rss/feed.xml")
add("NZ Herald", ["world"], "NZ", "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/world/?outputType=xml", "https://www.nzherald.co.nz/arc/outboundfeeds/rss/section/nz/?outputType=xml")
add("RNZ", ["world"], "NZ", "https://www.rnz.co.nz/rss/world.xml", "https://www.rnz.co.nz/rss/national.xml", "https://www.rnz.co.nz/rss/political.xml", "https://www.rnz.co.nz/rss/business.xml")
add("Stuff", ["world"], "NZ", "https://www.stuff.co.nz/rss")

# --- India
add("The Hindu", ["world"], "IN", "https://www.thehindu.com/news/international/feeder/default.rss", "https://www.thehindu.com/news/national/feeder/default.rss", "https://www.thehindu.com/business/feeder/default.rss", "https://www.thehindu.com/sport/feeder/default.rss", "https://www.thehindu.com/sci-tech/feeder/default.rss", "https://www.thehindu.com/entertainment/feeder/default.rss", "https://www.thehindu.com/opinion/editorial/feeder/default.rss", "https://www.thehindu.com/education/feeder/default.rss", "https://www.thehindu.com/life-and-style/feeder/default.rss", "https://www.thehindu.com/news/cities/feeder/default.rss", "https://www.thehindu.com/sci-tech/health/feeder/default.rss", "https://www.thehindu.com/sci-tech/energy-and-environment/feeder/default.rss")
add("Times of India", ["world"], "IN", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms", "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms", "https://timesofindia.indiatimes.com/rssfeeds/1898055.cms", "https://timesofindia.indiatimes.com/rssfeeds/66949542.cms", "https://timesofindia.indiatimes.com/rssfeeds/4719161.cms", "https://timesofindia.indiatimes.com/rssfeeds/-2128672765.cms", "https://timesofindia.indiatimes.com/rssfeeds/1081479906.cms", "https://timesofindia.indiatimes.com/rssfeeds/2647163.cms")
add("NDTV", ["world"], "IN", "https://feeds.feedburner.com/ndtvnews-top-stories", "https://feeds.feedburner.com/ndtvnews-world-news", "https://feeds.feedburner.com/ndtvnews-india-news", "https://feeds.feedburner.com/ndtvnews-business", "https://feeds.feedburner.com/ndtvnews-tech-news", "https://feeds.feedburner.com/ndtvsports-latest", "https://feeds.feedburner.com/ndtvmovies-latest")
add("Hindustan Times", ["world"], "IN", "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/world-news/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/business/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/technology/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/cricket/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/entertainment/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/lifestyle/rssfeed.xml", "https://www.hindustantimes.com/feeds/rss/education/rssfeed.xml")
add("The Indian Express", ["world"], "IN", "https://indianexpress.com/feed/", "https://indianexpress.com/section/india/feed/", "https://indianexpress.com/section/world/feed/", "https://indianexpress.com/section/business/feed/", "https://indianexpress.com/section/technology/feed/", "https://indianexpress.com/section/sports/feed/", "https://indianexpress.com/section/entertainment/feed/", "https://indianexpress.com/section/opinion/feed/", "https://indianexpress.com/section/explained/feed/", "https://indianexpress.com/section/education/feed/", "https://indianexpress.com/section/lifestyle/feed/")
add("Mint", ["business"], "IN", "https://www.livemint.com/rss/news", "https://www.livemint.com/rss/companies", "https://www.livemint.com/rss/markets", "https://www.livemint.com/rss/technology")
add("Scroll.in", ["world"], "IN", "https://feeds.feedburner.com/ScrollinArticles.rss")
add("The Wire", ["world"], "IN", "https://thewire.in/rss")
add("News18", ["world"], "IN", "https://www.news18.com/commonfeeds/v1/eng/rss/india.xml", "https://www.news18.com/commonfeeds/v1/eng/rss/world.xml")
add("Firstpost", ["world"], "IN", "https://www.firstpost.com/commonfeeds/v1/mfp/rss/india.xml", "https://www.firstpost.com/commonfeeds/v1/mfp/rss/world.xml")
add("Deccan Herald", ["world"], "IN", "https://www.deccanherald.com/rss-feeds/national", "https://www.deccanherald.com/rss-feeds/international")

# --- Asia / Middle East / Africa / LatAm
add("South China Morning Post", ["world"], "CN", "https://www.scmp.com/rss/91/feed", "https://www.scmp.com/rss/4/feed", "https://www.scmp.com/rss/2/feed", "https://www.scmp.com/rss/5/feed", "https://www.scmp.com/rss/92/feed")
add("The Straits Times", ["world"], "SG", "https://www.straitstimes.com/news/world/rss.xml", "https://www.straitstimes.com/news/asia/rss.xml", "https://www.straitstimes.com/news/singapore/rss.xml", "https://www.straitstimes.com/news/business/rss.xml", "https://www.straitstimes.com/news/tech/rss.xml", "https://www.straitstimes.com/news/sport/rss.xml", "https://www.straitstimes.com/news/lifestyle/rss.xml")
add("Channel NewsAsia", ["world"], "SG", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936")
add("The Japan Times", ["world"], "JP", "https://www.japantimes.co.jp/feed/", "https://www.japantimes.co.jp/news/feed/", "https://www.japantimes.co.jp/business/feed/")
add("NHK World", ["world"], "JP", "https://www3.nhk.or.jp/rss/news/cat0.xml")
add("Korea Herald", ["world"], "KR", "https://www.koreaherald.com/rss/020000000000.xml")
add("The Korea Times", ["world"], "KR", "https://www.koreatimes.co.kr/www/rss/world.xml", "https://www.koreatimes.co.kr/www/rss/nation.xml")
add("Taipei Times", ["world"], "TW", "https://www.taipeitimes.com/xml/index.rss")
add("Bangkok Post", ["world"], "TH", "https://www.bangkokpost.com/rss/data/topstories.xml", "https://www.bangkokpost.com/rss/data/world.xml", "https://www.bangkokpost.com/rss/data/business.xml")
add("Jakarta Post", ["world"], "ID", "https://www.thejakartapost.com/rss")
add("Rappler", ["world"], "PH", "https://www.rappler.com/feed/")
add("Dawn", ["world"], "PK", "https://www.dawn.com/feeds/home", "https://www.dawn.com/feeds/business", "https://www.dawn.com/feeds/world")
add("The Express Tribune", ["world"], "PK", "https://tribune.com.pk/feed/home", "https://tribune.com.pk/feed/world", "https://tribune.com.pk/feed/business")
add("Daily Star (Bangladesh)", ["world"], "BD", "https://www.thedailystar.net/frontpage/rss.xml", "https://www.thedailystar.net/world/rss.xml", "https://www.thedailystar.net/business/rss.xml")
add("Kathmandu Post", ["world"], "NP", "https://kathmandupost.com/rss")
add("Haaretz", ["world"], "IL", "https://www.haaretz.com/srv/haaretz-latest-headlines")
add("The Times of Israel", ["world"], "IL", "https://www.timesofisrael.com/feed/")
add("The Jerusalem Post", ["world"], "IL", "https://www.jpost.com/rss/rssfeedsheadlines.aspx", "https://www.jpost.com/rss/rssfeedsmiddleeastnews.aspx")
add("Middle East Eye", ["world"], None, "https://www.middleeasteye.net/rss")
add("Al-Monitor", ["world"], None, "https://www.al-monitor.com/rss")
add("Arab News", ["world"], "SA", "https://www.arabnews.com/rss.xml", "https://www.arabnews.com/taxonomy/term/1/feed")
add("Gulf News", ["world"], "AE", "https://gulfnews.com/rss?path=/world", "https://gulfnews.com/rss?path=/uae", "https://gulfnews.com/rss?path=/business")
add("The National (UAE)", ["world"], "AE", "https://www.thenationalnews.com/arc/outboundfeeds/rss/?outputType=xml")
add("Daily Sabah", ["world"], "TR", "https://www.dailysabah.com/rssFeed/10", "https://www.dailysabah.com/rssFeed/world")
add("Hürriyet Daily News", ["world"], "TR", "https://www.hurriyetdailynews.com/rss")
add("Tehran Times", ["world"], "IR", "https://www.tehrantimes.com/rss")
add("Africanews", ["world"], None, "https://www.africanews.com/feed/rss")
add("AllAfrica", ["world"], None, "https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf")
add("News24", ["world"], "ZA", "https://feeds.news24.com/articles/news24/TopStories/rss", "https://feeds.news24.com/articles/news24/World/rss", "https://feeds.news24.com/articles/news24/SouthAfrica/rss", "https://feeds.news24.com/articles/news24/Tech/rss", "https://feeds.news24.com/articles/news24/Sport/rss")
add("Mail & Guardian", ["world"], "ZA", "https://mg.co.za/feed/")
add("IOL", ["world"], "ZA", "https://iol.co.za/rss/iol/news")
add("Daily Maverick", ["world"], "ZA", "https://www.dailymaverick.co.za/dmrss/")
add("Daily Nation", ["world"], "KE", "https://nation.africa/kenya/rss.xml")
add("The Citizen (Tanzania)", ["world"], "TZ", "https://www.thecitizen.co.tz/tanzania/rss.xml")
add("Premium Times", ["world"], "NG", "https://www.premiumtimesng.com/feed")
add("Punch", ["world"], "NG", "https://punchng.com/feed/")
add("Vanguard", ["world"], "NG", "https://www.vanguardngr.com/feed/")
add("The Guardian Nigeria", ["world"], "NG", "https://guardian.ng/feed/")
add("GhanaWeb", ["world"], "GH", "https://www.ghanaweb.com/GhanaHomePage/rss/news.xml")
add("Egypt Independent", ["world"], "EG", "https://www.egyptindependent.com/feed/")
add("Ahram Online", ["world"], "EG", "https://english.ahram.org.eg/UI/Front/Rss.aspx")
add("Morocco World News", ["world"], "MA", "https://www.moroccoworldnews.com/feed")
add("Buenos Aires Times", ["world"], "AR", "https://www.batimes.com.ar/feed")
add("MercoPress", ["world"], None, "https://en.mercopress.com/rss")
add("Rio Times", ["world"], "BR", "https://www.riotimesonline.com/feed/")
add("Mexico News Daily", ["world"], "MX", "https://mexiconewsdaily.com/feed/")
add("Latin America Reports", ["world"], None, "https://latinamericareports.com/feed/")
add("The Moscow Times", ["world"], "RU", "https://www.themoscowtimes.com/rss/news")
add("Kyiv Independent", ["world"], "UA", "https://kyivindependent.com/feed/")
add("Kyiv Post", ["world"], "UA", "https://www.kyivpost.com/feed")
add("Notes from Poland", ["world"], "PL", "https://notesfrompoland.com/feed/")
add("The Irish Times", ["world"], "IE", "https://www.irishtimes.com/arc/outboundfeeds/feed-irish-times-news/?outputType=xml", "https://www.irishtimes.com/arc/outboundfeeds/feed-irish-times-world/?outputType=xml")
add("RTÉ", ["world"], "IE", "https://www.rte.ie/feeds/rss/?index=/news/", "https://www.rte.ie/feeds/rss/?index=/news/world/", "https://www.rte.ie/feeds/rss/?index=/sport/")
add("The Local (Germany)", ["world"], "DE", "https://www.thelocal.de/feed")
add("The Local (France)", ["world"], "FR", "https://www.thelocal.fr/feed")
add("The Local (Italy)", ["world"], "IT", "https://www.thelocal.it/feed")
add("The Local (Spain)", ["world"], "ES", "https://www.thelocal.es/feed")
add("The Local (Sweden)", ["world"], "SE", "https://www.thelocal.se/feed")
add("Swissinfo", ["world"], "CH", "https://www.swissinfo.ch/eng/rss/latest-news", "https://www.swissinfo.ch/eng/rss/top-news")
add("ANSA English", ["world"], "IT", "https://www.ansa.it/sito/notizie/topnews/topnews_rss.xml")
add("Le Monde (English)", ["world"], "FR", "https://www.lemonde.fr/en/rss/une.xml")
add("El País English", ["world"], "ES", "https://feeds.elpais.com/mrss-s/pages/ep/site/english.elpais.com/portada")
add("Yle News", ["world"], "FI", "https://feeds.yle.fi/uutiset/v1/majorHeadlines/YLE_NEWS.rss")
add("NRK", ["world"], "NO", "https://www.nrk.no/toppsaker.rss")
add("Radio Prague", ["world"], "CZ", "https://english.radio.cz/rss")
add("Balkan Insight", ["world"], None, "https://balkaninsight.com/feed/")
add("EUobserver", ["politics"], None, "https://euobserver.com/rss.xml")
add("Euractiv", ["politics"], None, "https://www.euractiv.com/feed/")
add("UN News", ["world"], None, "https://news.un.org/feed/subscribe/en/news/all/rss.xml", "https://news.un.org/feed/subscribe/en/news/topic/health/feed/rss.xml", "https://news.un.org/feed/subscribe/en/news/topic/climate-and-environment/feed/rss.xml", "https://news.un.org/feed/subscribe/en/news/topic/economic-development/feed/rss.xml", "https://news.un.org/feed/subscribe/en/news/topic/peace-and-security/feed/rss.xml")
add("WHO", ["health"], None, "https://www.who.int/rss-feeds/news-english.xml")
add("Foreign Policy", ["politics"], None, "https://foreignpolicy.com/feed/")
add("The Diplomat", ["politics"], None, "https://thediplomat.com/feed/")
add("Council on Foreign Relations", ["politics"], None, "https://www.cfr.org/rss.xml")
add("Bellingcat", ["investigations"], None, "https://www.bellingcat.com/feed/")
add("ProPublica", ["investigations"], "US", "https://feeds.propublica.org/propublica/main")
add("The Intercept", ["investigations"], "US", "https://theintercept.com/feed/?rss")
add("Vox", ["explainers"], "US", "https://www.vox.com/rss/index.xml")
add("Axios", ["politics"], "US", "https://api.axios.com/feed/")
add("The Atlantic", ["opinion"], "US", "https://www.theatlantic.com/feed/all/")
add("The New Yorker", ["culture"], "US", "https://www.newyorker.com/feed/everything")
add("Slate", ["opinion"], "US", "https://slate.com/feeds/all.rss")
add("Salon", ["opinion"], "US", "https://www.salon.com/feed/")
add("Time", ["world"], "US", "https://time.com/feed/")
add("Newsweek", ["world"], "US", "https://www.newsweek.com/rss")
add("HuffPost", ["world"], "US", "https://www.huffpost.com/section/world-news/feed", "https://www.huffpost.com/section/front-page/feed")
add("The Daily Beast", ["world"], "US", "https://www.thedailybeast.com/arc/outboundfeeds/rss/articles/?outputType=xml")
add("PBS NewsHour", ["world"], "US", "https://www.pbs.org/newshour/feeds/rss/headlines", "https://www.pbs.org/newshour/feeds/rss/world", "https://www.pbs.org/newshour/feeds/rss/politics", "https://www.pbs.org/newshour/feeds/rss/science", "https://www.pbs.org/newshour/feeds/rss/health", "https://www.pbs.org/newshour/feeds/rss/economy")
add("Associated Press (via Google News)", ["world"], None, "https://news.google.com/rss/search?q=when:24h+source:Associated_Press&hl=en-US&gl=US&ceid=US:en")
add("Reuters (via Google News)", ["world"], None, "https://news.google.com/rss/search?q=when:24h+source:Reuters&hl=en-US&gl=US&ceid=US:en")

# --- Business / markets
add("CNBC", ["business"], None, "https://www.cnbc.com/id/100727362/device/rss/rss.html", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "https://www.cnbc.com/id/19854910/device/rss/rss.html", "https://www.cnbc.com/id/10001147/device/rss/rss.html", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "https://www.cnbc.com/id/15839135/device/rss/rss.html", "https://www.cnbc.com/id/10000108/device/rss/rss.html", "https://www.cnbc.com/id/15837362/device/rss/rss.html")
add("MarketWatch", ["markets"], "US", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse", "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines")
add("Wall Street Journal", ["business"], "US", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews", "https://feeds.content.dowjones.io/public/rss/WSJcomUSBusiness", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "https://feeds.content.dowjones.io/public/rss/RSSWSJD", "https://feeds.content.dowjones.io/public/rss/RSSOpinion")
add("Financial Times", ["business"], "GB", "https://www.ft.com/rss/home", "https://www.ft.com/world?format=rss")
add("Bloomberg", ["markets"], "US", "https://feeds.bloomberg.com/markets/news.rss", "https://feeds.bloomberg.com/technology/news.rss", "https://feeds.bloomberg.com/politics/news.rss", "https://feeds.bloomberg.com/wealth/news.rss")
add("Forbes", ["business"], "US", "https://www.forbes.com/business/feed/", "https://www.forbes.com/innovation/feed/", "https://www.forbes.com/money/feed/")
add("Fortune", ["business"], "US", "https://fortune.com/feed/")
add("Business Insider", ["business"], "US", "https://feeds.businessinsider.com/custom/all")
add("Yahoo Finance", ["markets"], "US", "https://finance.yahoo.com/news/rssindex")
add("Investing.com", ["markets"], None, "https://www.investing.com/rss/news.rss")
add("Seeking Alpha", ["markets"], "US", "https://seekingalpha.com/market_currents.xml")
add("Economic Times", ["business"], "IN", "https://economictimes.indiatimes.com/rssfeedstopstories.cms", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms", "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms")
add("Business Standard", ["business"], "IN", "https://www.business-standard.com/rss/home_page_top_stories.rss", "https://www.business-standard.com/rss/markets-106.rss", "https://www.business-standard.com/rss/economy-102.rss")
add("Moneycontrol", ["markets"], "IN", "https://www.moneycontrol.com/rss/latestnews.xml", "https://www.moneycontrol.com/rss/business.xml", "https://www.moneycontrol.com/rss/marketreports.xml")
add("Nikkei Asia", ["business"], None, "https://asia.nikkei.com/rss/feed/nar")
add("CoinDesk", ["markets"], None, "https://www.coindesk.com/arc/outboundfeeds/rss/")
add("Cointelegraph", ["markets"], None, "https://cointelegraph.com/rss")
add("Harvard Business Review", ["business"], None, "https://hbr.org/resources/images/article_assets/rss/hbr_rss.xml")

# --- Tech / AI
add("TechCrunch", ["technology"], "US", "https://techcrunch.com/feed/", "https://techcrunch.com/category/artificial-intelligence/feed/", "https://techcrunch.com/category/startups/feed/")
add("The Verge", ["technology"], "US", "https://www.theverge.com/rss/index.xml")
add("Wired", ["technology"], "US", "https://www.wired.com/feed/rss", "https://www.wired.com/feed/category/science/latest/rss", "https://www.wired.com/feed/category/business/latest/rss", "https://www.wired.com/feed/tag/ai/latest/rss")
add("Ars Technica", ["technology"], "US", "https://feeds.arstechnica.com/arstechnica/index", "https://feeds.arstechnica.com/arstechnica/science", "https://feeds.arstechnica.com/arstechnica/gadgets", "https://feeds.arstechnica.com/arstechnica/technology-lab")
add("Engadget", ["technology"], "US", "https://www.engadget.com/rss.xml")
add("Gizmodo", ["technology"], "US", "https://gizmodo.com/rss")
add("Mashable", ["technology"], "US", "https://mashable.com/feeds/rss/all")
add("CNET", ["technology"], "US", "https://www.cnet.com/rss/news/")
add("ZDNet", ["technology"], "US", "https://www.zdnet.com/news/rss.xml")
add("TechRadar", ["technology"], "GB", "https://www.techradar.com/feeds/articletype/news")
add("9to5Mac", ["technology"], "US", "https://9to5mac.com/feed/")
add("9to5Google", ["technology"], "US", "https://9to5google.com/feed/")
add("Android Authority", ["technology"], None, "https://www.androidauthority.com/feed/")
add("Tom's Hardware", ["technology"], None, "https://www.tomshardware.com/feeds/all")
add("Hacker News (front page)", ["technology"], None, "https://hnrss.org/frontpage")
add("MIT Technology Review", ["technology", "ai"], None, "https://www.technologyreview.com/feed/")
add("VentureBeat", ["ai"], None, "https://venturebeat.com/feed/")
add("The Register", ["technology"], "GB", "https://www.theregister.com/headlines.atom")
add("Rest of World", ["technology"], None, "https://restofworld.org/feed/latest")
add("Anthropic News", ["ai"], None, "https://www.anthropic.com/rss.xml")
add("OpenAI News", ["ai"], None, "https://openai.com/news/rss.xml")
add("Google AI Blog", ["ai"], None, "https://blog.google/technology/ai/rss/")
add("IEEE Spectrum", ["technology"], None, "https://spectrum.ieee.org/feeds/feed.rss")
add("Nikkei Tech", ["technology"], None, "https://asia.nikkei.com/rss/feed/nar")

# --- Science / space / health / climate
add("Nature", ["science"], None, "https://www.nature.com/nature.rss", "https://www.nature.com/news.rss")
add("Science News", ["science"], None, "https://www.sciencenews.org/feed")
add("New Scientist", ["science"], "GB", "https://www.newscientist.com/feed/home/")
add("Scientific American", ["science"], "US", "https://www.scientificamerican.com/platform/syndication/rss/")
add("Live Science", ["science"], None, "https://www.livescience.com/feeds/all")
add("ScienceAlert", ["science"], None, "https://www.sciencealert.com/feed")
add("Phys.org", ["science"], None, "https://phys.org/rss-feed/", "https://phys.org/rss-feed/space-news/", "https://phys.org/rss-feed/technology-news/", "https://phys.org/rss-feed/biology-news/")
add("EurekAlert", ["science"], None, "https://www.eurekalert.org/rss.xml")
add("Quanta Magazine", ["science"], None, "https://api.quantamagazine.org/feed/")
add("Smithsonian", ["history", "science"], "US", "https://www.smithsonianmag.com/rss/latest_articles/")
add("National Geographic", ["science", "travel"], None, "https://www.nationalgeographic.com/pages/feed")
add("Space.com", ["space"], None, "https://www.space.com/feeds/all")
add("SpaceNews", ["space"], None, "https://spacenews.com/feed/")
add("Universe Today", ["space"], None, "https://www.universetoday.com/feed")
add("NASA", ["space"], "US", "https://www.nasa.gov/news-release/feed/", "https://www.nasa.gov/feed/")
add("ESA", ["space"], None, "https://www.esa.int/rssfeed/Our_Activities/Space_News")
add("STAT News", ["health"], "US", "https://www.statnews.com/feed/")
add("Medical News Today", ["health"], None, "https://www.medicalnewstoday.com/rss/medicalnewstoday.xml")
add("Healthline", ["health"], None, "https://www.healthline.com/rss/health-news")
add("Everyday Health", ["health"], None, "https://www.everydayhealth.com/rss/all-the-feeds.xml")
add("CDC", ["health"], "US", "https://tools.cdc.gov/api/v2/resources/media/132608.rss")
add("Carbon Brief", ["climate"], "GB", "https://www.carbonbrief.org/feed/")
add("Inside Climate News", ["climate"], "US", "https://insideclimatenews.org/feed/")
add("Grist", ["climate"], "US", "https://grist.org/feed/")
add("Climate Home News", ["climate"], None, "https://www.climatechangenews.com/feed/")
add("Yale E360", ["climate"], None, "https://e360.yale.edu/feed.xml")
add("Mongabay", ["climate"], None, "https://news.mongabay.com/feed/")
add("Treehugger", ["climate", "lifestyle"], None, "https://www.treehugger.com/feeds/rss")
add("Earth.com", ["climate", "science"], None, "https://www.earth.com/feed/")
add("Down To Earth", ["climate"], "IN", "https://www.downtoearth.org.in/rss/all")
add("Good News Network", ["good-news"], None, "https://www.goodnewsnetwork.org/feed/")
add("Positive News", ["good-news"], "GB", "https://www.positive.news/feed/")
add("Reasons to be Cheerful", ["good-news"], None, "https://reasonstobecheerful.world/feed/")
add("Future Crunch", ["good-news"], None, "https://futurecrun.ch/feed/")

# --- Sport
add("ESPN", ["sports"], "US", "https://www.espn.com/espn/rss/news", "https://www.espn.com/espn/rss/nba/news", "https://www.espn.com/espn/rss/nfl/news", "https://www.espn.com/espn/rss/soccer/news", "https://www.espn.com/espn/rss/mlb/news", "https://www.espn.com/espn/rss/nhl/news", "https://www.espn.com/espn/rss/tennis/news", "https://www.espn.com/espn/rss/rpm/news")
add("ESPNcricinfo", ["sports"], None, "https://www.espncricinfo.com/rss/content/story/feeds/0.xml")
add("Sky Sports", ["sports"], "GB", "https://www.skysports.com/rss/12040", "https://www.skysports.com/rss/11095", "https://www.skysports.com/rss/12098", "https://www.skysports.com/rss/12433", "https://www.skysports.com/rss/12040")
add("CBS Sports", ["sports"], "US", "https://www.cbssports.com/rss/headlines/", "https://www.cbssports.com/rss/headlines/nba/", "https://www.cbssports.com/rss/headlines/nfl/", "https://www.cbssports.com/rss/headlines/soccer/")
add("Yahoo Sports", ["sports"], "US", "https://sports.yahoo.com/rss/")
add("Sporting News", ["sports"], None, "https://www.sportingnews.com/us/rss")
add("Bleacher Report", ["sports"], "US", "https://bleacherreport.com/articles/feed")
add("Goal", ["sports"], None, "https://www.goal.com/feeds/en/news")
add("FourFourTwo", ["sports"], "GB", "https://www.fourfourtwo.com/feeds/all")
add("Formula1.com", ["sports"], None, "https://www.formula1.com/content/fom-website/en/latest/all.xml")
add("Autosport", ["sports"], None, "https://www.autosport.com/rss/feed/all")
add("Tennis.com", ["sports"], None, "https://www.tennis.com/rss/news")
add("Olympics.com", ["sports"], None, "https://olympics.com/en/rss/news")
add("Sportstar", ["sports"], "IN", "https://sportstar.thehindu.com/feeder/default.rss")
add("Cricbuzz", ["sports"], "IN", "https://www.cricbuzz.com/rss-feed/cricket-news")

# --- Entertainment / culture / film / lifestyle / travel
add("Variety", ["film-tv", "entertainment"], "US", "https://variety.com/feed/")
add("The Hollywood Reporter", ["film-tv", "entertainment"], "US", "https://www.hollywoodreporter.com/feed/")
add("Deadline", ["film-tv"], "US", "https://deadline.com/feed/")
add("IndieWire", ["film-tv"], "US", "https://www.indiewire.com/feed/")
add("Collider", ["film-tv"], None, "https://collider.com/feed/")
add("Screen Rant", ["film-tv"], None, "https://screenrant.com/feed/")
add("Rolling Stone", ["entertainment"], "US", "https://www.rollingstone.com/feed/")
add("Billboard", ["entertainment"], "US", "https://www.billboard.com/feed/")
add("Pitchfork", ["entertainment"], "US", "https://pitchfork.com/feed/feed-news/rss")
add("NME", ["entertainment"], "GB", "https://www.nme.com/feed")
add("Entertainment Weekly", ["entertainment"], "US", "https://ew.com/feed/")
add("People", ["entertainment"], "US", "https://people.com/feed/")
add("E! News", ["entertainment"], "US", "https://www.eonline.com/syndication/feeds/rssfeeds/topstories.xml")
add("IGN", ["entertainment", "technology"], None, "https://feeds.ign.com/ign/all")
add("Kotaku", ["entertainment"], None, "https://kotaku.com/rss")
add("Polygon", ["entertainment"], None, "https://www.polygon.com/rss/index.xml")
add("GameSpot", ["entertainment"], None, "https://www.gamespot.com/feeds/mashup/")
add("Bollywood Hungama", ["film-tv", "entertainment"], "IN", "https://www.bollywoodhungama.com/rss/news.xml")
add("Pinkvilla", ["entertainment"], "IN", "https://www.pinkvilla.com/rss.xml")
add("Hyperallergic", ["culture"], None, "https://hyperallergic.com/feed/")
add("Artnet", ["culture"], None, "https://news.artnet.com/feed")
add("Literary Hub", ["culture"], None, "https://lithub.com/feed/")
add("The Conversation", ["explainers"], None, "https://theconversation.com/global/articles.atom")
add("Aeon", ["culture", "opinion"], None, "https://aeon.co/feed.rss")
add("Big Think", ["explainers"], None, "https://bigthink.com/feed/")
add("History.com", ["history"], "US", "https://www.history.com/.rss/full/this-day-in-history")
add("History Today", ["history"], "GB", "https://www.historytoday.com/feed/rss.xml")
add("Ancient Origins", ["history"], None, "https://www.ancient-origins.net/rss.xml")
add("Smithsonian History", ["history"], "US", "https://www.smithsonianmag.com/rss/history/")
add("Lonely Planet", ["travel"], None, "https://www.lonelyplanet.com/news/feed")
add("Condé Nast Traveler", ["travel"], None, "https://www.cntraveler.com/feed/rss")
add("Travel + Leisure", ["travel"], "US", "https://www.travelandleisure.com/feeds/all/rss")
add("Skift", ["travel"], None, "https://skift.com/feed/")
add("Nomadic Matt", ["travel"], None, "https://www.nomadicmatt.com/travel-blog/feed/")
add("Bon Appétit", ["lifestyle"], "US", "https://www.bonappetit.com/feed/rss")
add("Serious Eats", ["lifestyle"], "US", "https://www.seriouseats.com/atom.xml")
add("Eater", ["lifestyle"], "US", "https://www.eater.com/rss/index.xml")
add("Vogue", ["lifestyle"], None, "https://www.vogue.com/feed/rss")
add("GQ", ["lifestyle"], None, "https://www.gq.com/feed/rss")
add("Lifehacker", ["lifestyle"], "US", "https://lifehacker.com/rss")
add("Apartment Therapy", ["lifestyle"], "US", "https://www.apartmenttherapy.com/main.rss")
add("Psychology Today", ["health", "lifestyle"], None, "https://www.psychologytoday.com/us/rss.xml")
add("Mind Body Green", ["lifestyle", "health"], None, "https://www.mindbodygreen.com/rss/feed.xml")

# --- Education
add("Inside Higher Ed", ["education"], "US", "https://www.insidehighered.com/rss.xml")
add("EdSurge", ["education"], "US", "https://www.edsurge.com/articles_rss")
add("Times Higher Education", ["education"], "GB", "https://www.timeshighereducation.com/rss.xml")
add("Chronicle of Higher Education", ["education"], "US", "https://www.chronicle.com/feed")
add("The PIE News", ["education"], None, "https://thepienews.com/feed/")
add("THE Campus", ["education"], None, "https://www.timeshighereducation.com/campus/rss.xml")
add("Education Week", ["education"], "US", "https://www.edweek.org/feed")
add("Hechinger Report", ["education"], "US", "https://hechingerreport.org/feed/")


UA = "Mozilla/5.0 (compatible; WorldviewBot/1.0; +https://example.invalid/bot)"
SEM = None


async def check(client, item):
    pub, url, cats, region, kind = item
    async with SEM:
        try:
            r = await client.get(url, timeout=18)
        except Exception as e:
            return None
    if r.status_code != 200 or len(r.content) < 400:
        return None
    f = feedparser.parse(r.content)
    ts = []
    for e in f.entries[:30]:
        p = e.get("published_parsed") or e.get("updated_parsed")
        if p:
            ts.append(time.mktime(p))
    if len(f.entries) < 3 or not ts:
        return None
    newest_h = (time.time() - max(ts)) / 3600
    if newest_h > 24 * 4:                  # must have something from the last 4 days
        return None
    return {"pub": pub, "url": url, "cats": cats, "region": region, "kind": kind, "entries": len(f.entries), "newest_h": round(newest_h, 1)}


async def main():
    global SEM
    SEM = asyncio.Semaphore(24)
    seen, items = set(), []
    for it in C:
        if it[1] not in seen:
            seen.add(it[1]); items.append(it)
    async with httpx.AsyncClient(headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}, follow_redirects=True) as client:
        res = await asyncio.gather(*(check(client, it) for it in items))
    good = [r for r in res if r]
    print(f"probed {len(items)} feeds, {len(good)} usable", file=sys.stderr)
    print(json.dumps(good, indent=1))

asyncio.run(main())
