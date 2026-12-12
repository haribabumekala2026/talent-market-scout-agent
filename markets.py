"""Country, Adzuna code, local currency and suggested search areas."""
MARKETS = {
    "India": ("in","INR","Bangalore|Hyderabad|Chennai|Mumbai|Pune|Delhi|Nellore|Noida|Gurugram|Kolkata|Kochi|Visakhapatnam"),
    "United States": ("us","USD","Texas|Austin|Dallas|Houston|New York|Seattle|San Francisco"),
    "United Kingdom": ("gb","GBP","London|Manchester|Leeds|Birmingham|Edinburgh"),
    "Australia": ("au","AUD","Sydney|Melbourne|Brisbane|Perth"),
    "Austria": ("at","EUR","Wien|Graz|Salzburg"),
    "Belgium": ("be","EUR","Brussels|Antwerp|Ghent"),
    "Brazil": ("br","BRL","São Paulo|Rio de Janeiro|Brasília"),
    "Canada": ("ca","CAD","Toronto|Vancouver|Montréal|Ottawa|Calgary"),
    "France": ("fr","EUR","Paris|Lyon|Marseille"),
    "Germany": ("de","EUR","Berlin|München|Hamburg|Frankfurt"),
    "Italy": ("it","EUR","Milano|Roma|Torino"),
    "Mexico": ("mx","MXN","Ciudad de México|Monterrey|Guadalajara"),
    "Netherlands": ("nl","EUR","Amsterdam|Rotterdam|Utrecht"),
    "New Zealand": ("nz","NZD","Auckland|Wellington|Christchurch"),
    "Poland": ("pl","PLN","Warszawa|Kraków|Wrocław"),
    "Singapore": ("sg","SGD","Singapore"),
    "South Africa": ("za","ZAR","Johannesburg|Cape Town|Durban"),
    "Spain": ("es","EUR","Madrid|Barcelona|Valencia"),
    "Switzerland": ("ch","CHF","Zürich|Geneva|Basel"),
}
CURRENCIES = {code: money for code, money, _ in MARKETS.values()}


def flag(name):
    return ''.join(chr(127397 + ord(c)) for c in MARKETS[name][0].upper())


def lock_market(plan, location):
    city, _, country = location.rpartition(", ")
    if country in MARKETS and city.strip():
        plan.update(country=MARKETS[country][0], location=city.strip())
    return plan
