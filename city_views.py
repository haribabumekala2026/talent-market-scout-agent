"""Optional local guide, independent of Gemini and Adzuna."""
from html import escape
from urllib.parse import quote, urlencode, urlsplit
import unicodedata
import requests
import streamlit as st
from markets import MARKETS

GUIDES = """Bangalore|Bangalore Palace|Cubbon Park|Lal Bagh
Hyderabad|Charminar|Golconda Fort|Hussain Sagar
Chennai|Marina Beach|Kapaleeshwarar Temple|Fort St. George, India
Mumbai|Gateway of India|Marine Drive, Mumbai|Bandra–Worli Sea Link
Pune|Shaniwar Wada|Aga Khan Palace
Delhi|India Gate|Red Fort|Qutb Minar
Nellore|Ranganathaswamy Temple, Nellore|Barashahid Dargah
Noida|Okhla Bird Sanctuary|Worlds of Wonder (amusement park)
Gurugram|Sultanpur National Park|Aravali Biodiversity Park, Gurgaon
Kolkata|Victoria Memorial, Kolkata|Howrah Bridge
Kochi|Fort Kochi|Mattancherry Palace
Visakhapatnam|Kailasagiri|Ramkrishna Beach
Texas|Big Bend National Park|Texas State Capitol|Alamo Mission
Austin|Mount Bonnell|Texas State Capitol
Dallas|Reunion Tower|Dallas Arboretum and Botanical Garden
Houston|Space Center Houston|Hermann Park
New York|Statue of Liberty|Empire State Building|Brooklyn Bridge
Seattle|Space Needle|Kerry Park
San Francisco|Golden Gate Bridge|Twin Peaks (San Francisco)
London|Tower Bridge|London Eye|Big Ben
Manchester|Manchester Cathedral|Manchester Town Hall
Leeds|Kirkstall Abbey|Roundhay Park
Birmingham|Library of Birmingham|Birmingham Museum and Art Gallery
Edinburgh|Edinburgh Castle|Arthur's Seat
Sydney|Sydney Opera House|Sydney Harbour Bridge
Melbourne|Eureka Tower|Flinders Street railway station
Brisbane|Story Bridge|South Bank Parklands
Perth|Kings Park, Western Australia|Elizabeth Quay
Wien|Schönbrunn Palace|St. Stephen's Cathedral, Vienna
Graz|Schlossberg (Graz)|Kunsthaus Graz
Salzburg|Hohensalzburg Fortress|Mirabell Palace
Brussels|Atomium|Grand-Place
Antwerp|Cathedral of Our Lady (Antwerp)|Antwerpen-Centraal railway station
Ghent|Gravensteen|Belfry of Ghent
São Paulo|São Paulo Museum of Art|Ibirapuera Park
Rio de Janeiro|Christ the Redeemer (statue)|Sugarloaf Mountain
Brasília|Cathedral of Brasília|Juscelino Kubitschek Bridge
Toronto|CN Tower|Casa Loma
Vancouver|Stanley Park|Granville Island
Montréal|Mount Royal|Notre-Dame Basilica (Montreal)
Ottawa|Parliament Hill|Rideau Canal
Calgary|Calgary Tower|Peace Bridge (Calgary)
Paris|Eiffel Tower|Arc de Triomphe|Louvre
Lyon|Basilica of Notre-Dame de Fourvière|Place Bellecour
Marseille|Notre-Dame de la Garde|Old Port of Marseille
Berlin|Brandenburg Gate|Berliner Fernsehturm
München|Marienplatz|Nymphenburg Palace
Hamburg|Elbphilharmonie|Speicherstadt
Frankfurt|Main Tower|Römer
Milano|Milan Cathedral|Galleria Vittorio Emanuele II
Roma|Colosseum|Trevi Fountain
Torino|Mole Antonelliana|Royal Palace of Turin
Ciudad de México|Palacio de Bellas Artes|Chapultepec Castle
Monterrey|Cerro de la Silla|Fundidora Park
Guadalajara|Guadalajara Cathedral|Hospicio Cabañas
Amsterdam|Rijksmuseum|Canals of Amsterdam
Rotterdam|Erasmusbrug|Euromast
Utrecht|Dom Tower of Utrecht|Oudegracht
Auckland|Sky Tower (Auckland)|Mount Eden
Wellington|Wellington Cable Car|Mount Victoria, Wellington
Christchurch|Hagley Park, Christchurch|Christchurch Botanic Gardens
Warszawa|Palace of Culture and Science|Royal Castle, Warsaw
Kraków|Wawel Castle|Main Square, Kraków
Wrocław|Market Square, Wrocław|Centennial Hall
Singapore|Gardens by the Bay|Marina Bay Sands|Merlion
Johannesburg|Constitution Hill, Johannesburg|Gold Reef City
Cape Town|Table Mountain|Lion's Head (Cape Town)
Durban|Golden Mile (Durban)|Moses Mabhida Stadium
Madrid|Royal Palace of Madrid|El Retiro Park
Barcelona|Sagrada Família|Park Güell
Valencia|City of Arts and Sciences|Valencia Cathedral
Zürich|Lake Zurich|Grossmünster
Geneva|Jet d'Eau|St. Pierre Cathedral
Basel|Basel Minster|Middle Bridge, Basel"""


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.strip().casefold()) if not unicodedata.combining(c))


catalog = {norm(name): titles for name, *titles in (line.split('|') for line in GUIDES.splitlines())}
aliases = dict(bengaluru='bangalore', vizag='visakhapatnam', gurgaon='gurugram', vienna='wien',
               munich='munchen', milan='milano', rome='roma', turin='torino', warsaw='warszawa',
               nyc='new york', **{'new york city':'new york', 'mexico city':'ciudad de mexico'})


def landmarks(city, country):
    key = aliases.get(norm(city), norm(city))
    if key in map(norm, MARKETS[country][2].split('|')):
        return catalog.get(key, [])
    return []


@st.cache_data(ttl=86400, max_entries=160, show_spinner=False)
def pictures(titles):
    response = requests.get('https://en.wikipedia.org/w/api.php', params=dict(
        action='query', format='json', formatversion=2, redirects=1,
        prop='pageimages', piprop='thumbnail|name', pithumbsize=640, pilicense='free',
        titles='|'.join(titles)), timeout=(2,4),
        headers={'User-Agent':'TalentMarketScout/1.0 (local educational Streamlit city guide; Python requests)'})
    response.raise_for_status()
    data = response.json()['query']
    links = {x['from']:x['to'] for group in ('normalized','redirects') for x in data.get(group, [])}
    pages = {x['title']:x for x in data['pages']}
    result = {}
    for title in titles:
        dest = title
        for _ in range(3):
            dest = links.get(dest,dest)
        page = pages.get(dest,{})
        src = page.get('thumbnail',{}).get('source','')
        if src.startswith('https://upload.wikimedia.org/') and page.get('pageimage'):
            result[title] = (src, 'https://en.wikipedia.org/wiki/File:' + quote(page['pageimage'],safe=''))
    return result


def maplink(text):
    return 'https://www.google.com/maps/search/?' + urlencode({'api':1,'query':text})


def show_views(cities, country):
    if not cities:
        return
    st.markdown("#### Places to explore")
    city = cities[0] if len(cities)==1 else st.radio("Preview a location",cities,horizontal=True)
    titles = landmarks(city,country)
    area = city + ', ' + country
    if not titles:
        st.caption("Nearby suggestions use Open-Meteo geocoding and Wikipedia. Check the location on the map.")
        try:
            titles = nearby(city,country)
        except (requests.RequestException, KeyError, ValueError, TypeError, AttributeError):
            titles = []
    if not titles:
        st.link_button("Find landmarks and viewpoints in " + city, maplink('landmarks and viewpoints in ' + area))
        return
    try:
        photos = pictures(tuple(titles))
    except (requests.RequestException, KeyError, ValueError, TypeError, AttributeError):
        photos = {}
    cards = []
    for idx,title in enumerate(titles,1):
        src, credit = photos.get(title,('',''))
        image = f'<img referrerpolicy="no-referrer" alt="{escape(title)}" src="{escape(src)}" style="width:100%;height:100%;object-fit:cover">' if src else f'<span style="font-size:32px;color:#fff">0{idx}</span>'
        attribution = f'<a target="_blank" rel="noopener noreferrer" href="{escape(credit)}">Photo credits</a>' if credit else ''
        url = maplink(title + ', ' + area)
        cards.append(f'<div style="border-radius:16px;overflow:hidden;border:1px solid #8979cb44"><div style="height:145px;background:linear-gradient(135deg,#343160,#8566cd);display:grid;place-items:center">{image}</div><div style="padding:14px"><small>{escape(city.upper())}</small><br><strong>{escape(title)}</strong><div style="display:flex;justify-content:space-between;margin-top:12px;font-size:13px"><a href="{escape(url)}" target="_blank" rel="noopener noreferrer">Open map ↗</a>{attribution}</div></div></div>')
    st.markdown('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:14px">' + ''.join(cards) + '</div>',unsafe_allow_html=True)
    if not photos:
        st.caption("Photos unavailable. Use Open map to view each place.")


@st.cache_data(ttl=86400, max_entries=150, show_spinner=False)
def nearby(city, country):
    response = requests.get('https://geocoding-api.open-meteo.com/v1/search',
        params={'name':city.strip()[:100], 'countryCode':MARKETS[country][0].upper(), 'count':5},timeout=4)
    response.raise_for_status()
    matches = [p for p in response.json().get('results',[]) if norm(p['name'])==norm(city)
               and p['country_code'].lower()==MARKETS[country][0]]
    if not matches:
        return []
    location = matches[0]
    result = requests.get('https://en.wikipedia.org/w/api.php',params=dict(
        action='query',format='json',formatversion=2,list='geosearch',gsradius=10000,gslimit=100,
        gscoord=f"{location['latitude']}|{location['longitude']}"),timeout=4,
        headers={'User-Agent':'TalentMarketScout/1.0 (local educational Streamlit city guide; Python requests)'})
    result.raise_for_status()
    keywords = ('viewpoint','lookout','tower','palace','lake','castle','falls','temple','beach',
                'fort ','museum','park','cathedral','monument','gardens','bridge','mosque','shrine','basilica')
    return [x['title'] for x in result.json()['query']['geosearch']
            if any(w in x['title'].casefold() for w in keywords)][:3]
