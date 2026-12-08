"""Country reference data used for geotagging and regional navigation.

Coordinates are approximate country centroids. A story tagged to a country is
placed at that centroid and is always labelled "approximate" in the UI, because
we only know the country mentioned, not where the event happened.
"""
import re

REGIONS = {
    "north-america": "North America",
    "south-america": "South America",
    "europe": "Europe",
    "africa": "Africa",
    "asia": "Asia",
    "south-asia": "South Asia",
    "east-asia": "East Asia",
    "southeast-asia": "Southeast Asia",
    "middle-east": "Middle East",
    "oceania": "Oceania",
}

# ISO2 | name | lat | lng | regions | aliases (name variants, demonyms, capitals)
_RAW = """
US|United States|39.8|-98.6|north-america|USA,U.S.,America,American,Americans,Washington,White House,Pentagon,Congress,Trump,Biden
CA|Canada|56.1|-106.3|north-america|Canadian,Canadians,Ottawa,Toronto,Carney
MX|Mexico|23.6|-102.5|north-america|Mexican,Mexicans,Mexico City,Sheinbaum
GT|Guatemala|15.8|-90.2|north-america|Guatemalan
HN|Honduras|15.2|-86.2|north-america|Honduran
SV|El Salvador|13.8|-88.9|north-america|Salvadoran,Bukele
NI|Nicaragua|12.9|-85.2|north-america|Nicaraguan
CR|Costa Rica|9.7|-83.8|north-america|Costa Rican
PA|Panama|8.5|-80.8|north-america|Panamanian,Panama Canal
CU|Cuba|21.5|-77.8|north-america|Cuban,Havana
HT|Haiti|18.97|-72.3|north-america|Haitian,Port-au-Prince
DO|Dominican Republic|18.7|-70.2|north-america|Dominican,Santo Domingo
JM|Jamaica|18.1|-77.3|north-america|Jamaican,Kingston
PR|Puerto Rico|18.2|-66.6|north-america|Puerto Rican
BR|Brazil|-14.2|-51.9|south-america|Brazilian,Brazilians,Brasilia,Rio de Janeiro,Sao Paulo,São Paulo,Lula
AR|Argentina|-38.4|-63.6|south-america|Argentine,Argentinian,Buenos Aires,Milei
CL|Chile|-35.7|-71.5|south-america|Chilean,Santiago
CO|Colombia|4.6|-74.3|south-america|Colombian,Bogota,Bogotá,Petro
PE|Peru|-9.2|-75.0|south-america|Peruvian,Lima
VE|Venezuela|6.4|-66.6|south-america|Venezuelan,Venezuelans,Caracas,Maduro
EC|Ecuador|-1.8|-78.2|south-america|Ecuadorian,Quito
BO|Bolivia|-16.3|-63.6|south-america|Bolivian,La Paz
PY|Paraguay|-23.4|-58.4|south-america|Paraguayan
UY|Uruguay|-32.5|-55.8|south-america|Uruguayan,Montevideo
GY|Guyana|4.9|-58.9|south-america|Guyanese
GB|United Kingdom|54.0|-2.5|europe|UK,U.K.,Britain,British,England,English,Scotland,Scottish,Wales,Welsh,London,Downing Street,Starmer
IE|Ireland|53.4|-8.2|europe|Irish,Dublin
FR|France|46.6|2.2|europe|French,Paris,Macron,Elysee
DE|Germany|51.2|10.4|europe|German,Germans,Berlin,Bundestag,Merz
IT|Italy|41.9|12.6|europe|Italian,Italians,Rome,Meloni
ES|Spain|40.5|-3.7|europe|Spanish,Madrid,Barcelona,Sanchez,Sánchez
PT|Portugal|39.4|-8.2|europe|Portuguese,Lisbon
NL|Netherlands|52.1|5.3|europe|Dutch,Amsterdam,The Hague
BE|Belgium|50.5|4.5|europe|Belgian,Brussels
CH|Switzerland|46.8|8.2|europe|Swiss,Geneva,Zurich,Bern
AT|Austria|47.5|14.6|europe|Austrian,Vienna
PL|Poland|51.9|19.1|europe|Polish,Poles,Warsaw
CZ|Czech Republic|49.8|15.5|europe|Czech,Czechia,Prague
SK|Slovakia|48.7|19.7|europe|Slovak,Bratislava
HU|Hungary|47.2|19.5|europe|Hungarian,Budapest,Orban,Orbán
RO|Romania|45.9|24.97|europe|Romanian,Bucharest
BG|Bulgaria|42.7|25.5|europe|Bulgarian,Sofia
GR|Greece|39.1|21.8|europe|Greek,Athens
SE|Sweden|60.1|18.6|europe|Swedish,Stockholm
NO|Norway|60.5|8.5|europe|Norwegian,Oslo
DK|Denmark|56.3|9.5|europe|Danish,Copenhagen
FI|Finland|61.9|25.7|europe|Finnish,Helsinki
IS|Iceland|64.96|-19.0|europe|Icelandic,Reykjavik
EE|Estonia|58.6|25.0|europe|Estonian,Tallinn
LV|Latvia|56.9|24.6|europe|Latvian,Riga
LT|Lithuania|55.2|23.9|europe|Lithuanian,Vilnius
UA|Ukraine|48.4|31.2|europe|Ukrainian,Ukrainians,Kyiv,Kiev,Zelensky,Zelenskyy,Kharkiv,Odesa,Donbas
BY|Belarus|53.7|27.95|europe|Belarusian,Minsk,Lukashenko
MD|Moldova|47.4|28.4|europe|Moldovan,Chisinau
RU|Russia|61.5|105.3|europe,asia|Russian,Russians,Moscow,Kremlin,Putin
RS|Serbia|44.0|21.0|europe|Serbian,Belgrade
HR|Croatia|45.1|15.2|europe|Croatian,Zagreb
BA|Bosnia and Herzegovina|43.9|17.7|europe|Bosnia,Bosnian,Sarajevo
XK|Kosovo|42.6|20.9|europe|Kosovan,Pristina
AL|Albania|41.2|20.2|europe|Albanian,Tirana
MK|North Macedonia|41.6|21.7|europe|Macedonian,Skopje
SI|Slovenia|46.2|14.99|europe|Slovenian,Ljubljana
GE|Georgia|42.3|43.4|europe,asia|Georgian,Tbilisi
AM|Armenia|40.1|45.0|europe,asia|Armenian,Yerevan
AZ|Azerbaijan|40.1|47.6|europe,asia|Azerbaijani,Baku
CY|Cyprus|35.1|33.4|europe,middle-east|Cypriot,Nicosia
MT|Malta|35.9|14.4|europe|Maltese,Valletta
TR|Turkey|38.96|35.2|europe,middle-east|Turkish,Türkiye,Turkiye,Ankara,Istanbul,Erdogan,Erdoğan
IL|Israel|31.0|34.85|middle-east,asia|Israeli,Israelis,Jerusalem,Tel Aviv,Netanyahu,IDF
PS|Palestine|31.9|35.2|middle-east,asia|Palestinian,Palestinians,Gaza,West Bank,Hamas,Ramallah
LB|Lebanon|33.85|35.9|middle-east,asia|Lebanese,Beirut,Hezbollah
SY|Syria|34.8|38.99|middle-east,asia|Syrian,Syrians,Damascus,Aleppo
JO|Jordan|30.6|36.2|middle-east,asia|Jordanian,Amman
IQ|Iraq|33.2|43.7|middle-east,asia|Iraqi,Baghdad
IR|Iran|32.4|53.7|middle-east,asia|Iranian,Iranians,Tehran,Khamenei
SA|Saudi Arabia|23.9|45.1|middle-east,asia|Saudi,Saudis,Riyadh
AE|United Arab Emirates|23.4|53.8|middle-east,asia|UAE,Emirati,Dubai,Abu Dhabi
QA|Qatar|25.35|51.2|middle-east,asia|Qatari,Doha
KW|Kuwait|29.3|47.5|middle-east,asia|Kuwaiti
BH|Bahrain|26.07|50.55|middle-east,asia|Bahraini,Manama
OM|Oman|21.5|55.9|middle-east,asia|Omani,Muscat
YE|Yemen|15.55|48.5|middle-east,asia|Yemeni,Sanaa,Houthi,Houthis
EG|Egypt|26.8|30.8|middle-east,africa|Egyptian,Cairo,Sisi
LY|Libya|26.3|17.2|africa|Libyan,Tripoli
TN|Tunisia|33.9|9.5|africa|Tunisian,Tunis
DZ|Algeria|28.0|1.7|africa|Algerian,Algiers
MA|Morocco|31.8|-7.1|africa|Moroccan,Rabat
SD|Sudan|12.9|30.2|africa|Sudanese,Khartoum,Darfur,RSF
SS|South Sudan|6.9|31.3|africa|South Sudanese,Juba
ET|Ethiopia|9.1|40.5|africa|Ethiopian,Addis Ababa,Tigray
ER|Eritrea|15.2|39.8|africa|Eritrean,Asmara
SO|Somalia|5.2|46.2|africa|Somali,Mogadishu,al-Shabab
KE|Kenya|-0.02|37.9|africa|Kenyan,Nairobi,Ruto
UG|Uganda|1.4|32.3|africa|Ugandan,Kampala
TZ|Tanzania|-6.4|34.9|africa|Tanzanian,Dodoma,Dar es Salaam
RW|Rwanda|-1.9|29.9|africa|Rwandan,Kigali
BI|Burundi|-3.4|29.9|africa|Burundian
CD|DR Congo|-4.0|21.8|africa|Democratic Republic of Congo,Congolese,Kinshasa,Goma,M23
CG|Republic of the Congo|-0.2|15.8|africa|Brazzaville
NG|Nigeria|9.1|8.7|africa|Nigerian,Nigerians,Abuja,Lagos,Tinubu
GH|Ghana|7.9|-1.0|africa|Ghanaian,Accra
CI|Ivory Coast|7.5|-5.5|africa|Côte d'Ivoire,Cote d'Ivoire,Ivorian,Abidjan
SN|Senegal|14.5|-14.5|africa|Senegalese,Dakar
ML|Mali|17.6|-4.0|africa|Malian,Bamako
BF|Burkina Faso|12.2|-1.6|africa|Burkinabe,Ouagadougou
NE|Niger|17.6|8.1|africa|Nigerien,Niamey
TD|Chad|15.5|18.7|africa|Chadian,N'Djamena
CM|Cameroon|7.4|12.4|africa|Cameroonian,Yaounde
CF|Central African Republic|6.6|20.9|africa|Bangui
GN|Guinea|9.9|-9.7|africa|Guinean,Conakry
SL|Sierra Leone|8.5|-11.8|africa|Freetown
LR|Liberia|6.4|-9.4|africa|Liberian,Monrovia
AO|Angola|-11.2|17.9|africa|Angolan,Luanda
ZM|Zambia|-13.1|27.8|africa|Zambian,Lusaka
ZW|Zimbabwe|-19.0|29.2|africa|Zimbabwean,Harare
MW|Malawi|-13.3|34.3|africa|Malawian,Lilongwe
MZ|Mozambique|-18.7|35.5|africa|Mozambican,Maputo
MG|Madagascar|-18.8|46.9|africa|Malagasy,Antananarivo
NA|Namibia|-22.96|18.5|africa|Namibian,Windhoek
BW|Botswana|-22.3|24.7|africa|Botswanan,Gaborone
ZA|South Africa|-30.6|22.9|africa|South African,South Africans,Pretoria,Johannesburg,Cape Town,Ramaphosa
IN|India|20.6|78.96|asia,south-asia|Indian,Indians,New Delhi,Delhi,Mumbai,Bengaluru,Bangalore,Chennai,Kolkata,Hyderabad,Modi,Lok Sabha,BJP
PK|Pakistan|30.4|69.3|asia,south-asia|Pakistani,Pakistanis,Islamabad,Karachi,Lahore
BD|Bangladesh|23.7|90.4|asia,south-asia|Bangladeshi,Dhaka
LK|Sri Lanka|7.9|80.8|asia,south-asia|Sri Lankan,Colombo
NP|Nepal|28.4|84.1|asia,south-asia|Nepali,Nepalese,Kathmandu
BT|Bhutan|27.5|90.4|asia,south-asia|Bhutanese,Thimphu
MV|Maldives|3.2|73.2|asia,south-asia|Maldivian,Male
AF|Afghanistan|33.9|67.7|asia,south-asia|Afghan,Afghans,Kabul,Taliban
CN|China|35.9|104.2|asia,east-asia|Chinese,Beijing,Shanghai,Xi Jinping,Hong Kong,Shenzhen
TW|Taiwan|23.7|121.0|asia,east-asia|Taiwanese,Taipei
JP|Japan|36.2|138.3|asia,east-asia|Japanese,Tokyo,Osaka
KR|South Korea|35.9|127.8|asia,east-asia|South Korean,Korean,Seoul
KP|North Korea|40.3|127.5|asia,east-asia|North Korean,Pyongyang,Kim Jong Un
MN|Mongolia|46.9|103.8|asia,east-asia|Mongolian,Ulaanbaatar
TH|Thailand|15.9|100.99|asia,southeast-asia|Thai,Bangkok
VN|Vietnam|14.1|108.3|asia,southeast-asia|Vietnamese,Hanoi,Ho Chi Minh City
KH|Cambodia|12.6|104.99|asia,southeast-asia|Cambodian,Phnom Penh
LA|Laos|19.9|102.5|asia,southeast-asia|Laotian,Vientiane
MM|Myanmar|21.9|95.96|asia,southeast-asia|Burma,Burmese,Yangon,Naypyidaw
MY|Malaysia|4.2|101.98|asia,southeast-asia|Malaysian,Kuala Lumpur
SG|Singapore|1.35|103.8|asia,southeast-asia|Singaporean
ID|Indonesia|-0.8|113.9|asia,southeast-asia|Indonesian,Indonesians,Jakarta,Bali,Prabowo
PH|Philippines|12.9|121.8|asia,southeast-asia|Philippine,Filipino,Filipinos,Manila,Marcos
TL|Timor-Leste|-8.9|125.7|asia,southeast-asia|East Timor,Dili
BN|Brunei|4.5|114.7|asia,southeast-asia|Bruneian
KZ|Kazakhstan|48.0|66.9|asia|Kazakh,Astana,Almaty
UZ|Uzbekistan|41.4|64.6|asia|Uzbek,Tashkent
KG|Kyrgyzstan|41.2|74.8|asia|Kyrgyz,Bishkek
TJ|Tajikistan|38.9|71.3|asia|Tajik,Dushanbe
TM|Turkmenistan|38.97|59.6|asia|Turkmen,Ashgabat
AU|Australia|-25.3|133.8|oceania|Australian,Australians,Canberra,Sydney,Melbourne,Albanese
NZ|New Zealand|-40.9|174.9|oceania|New Zealander,Kiwi,Wellington,Auckland
PG|Papua New Guinea|-6.3|143.96|oceania|Port Moresby
FJ|Fiji|-17.7|178.1|oceania|Fijian,Suva
SB|Solomon Islands|-9.6|160.2|oceania|Honiara
VU|Vanuatu|-15.4|166.96|oceania|Port Vila
WS|Samoa|-13.8|-172.1|oceania|Samoan,Apia
TO|Tonga|-21.2|-175.2|oceania|Tongan
"""

COUNTRIES = {}
for line in _RAW.strip().splitlines():
    iso, name, lat, lng, regions, aliases = line.split("|")
    COUNTRIES[iso] = {
        "code": iso,
        "name": name,
        "lat": float(lat),
        "lng": float(lng),
        "regions": regions.split(","),
        "aliases": [a for a in aliases.split(",") if a],
    }

# Words that look like a country alias but are too ambiguous on their own.
_AMBIGUOUS = {"Georgia", "Jordan", "Chad", "Niger", "Guinea", "Washington", "Congress", "Male", "Kiwi", "Sofia", "America", "Kingston", "Santiago", "Lima"}
_STRONG_REQUIRED = {"GE", "JO", "TD"}

_patterns = []
for iso, c in COUNTRIES.items():
    terms = [c["name"]] + c["aliases"]
    for t in terms:
        if t in _AMBIGUOUS and iso in _STRONG_REQUIRED:
            continue
        weight = 0.6 if t in _AMBIGUOUS else 1.0
        _patterns.append((re.compile(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])"), iso, weight))
# Longest terms first so "South Sudan" beats "Sudan", "North Korea" beats "Korea".
_patterns.sort(key=lambda p: -len(p[0].pattern))


def detect_countries(title: str, summary: str = ""):
    """Return list of (iso, score) for countries mentioned. Title mentions weigh more."""
    scores = {}
    for text, mult in ((title or "", 3.0), (summary or "", 1.0)):
        consumed = text
        for pat, iso, w in _patterns:
            hits = pat.findall(consumed)
            if hits:
                scores[iso] = scores.get(iso, 0) + w * mult * len(hits)
                consumed = pat.sub(" ", consumed)  # avoid "Sudan" inside "South Sudan"
    return sorted(scores.items(), key=lambda kv: -kv[1])


def title_order(title: str):
    """ISO codes mentioned in the headline, in the order they appear (the first one is usually what the story is about)."""
    first = {}
    for pat, iso, w in _patterns:
        m = pat.search(title or "")
        if m and (iso not in first or m.start() < first[iso]):
            first[iso] = m.start()
    return [iso for iso, _ in sorted(first.items(), key=lambda kv: kv[1])]


def countries_in_region(region: str):
    return [c for c in COUNTRIES.values() if region in c["regions"]]
