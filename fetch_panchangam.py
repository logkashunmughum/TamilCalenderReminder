#!/usr/bin/env python3
import urllib.request
import re
import json
import sys
from datetime import datetime

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

def fetch_html(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req) as response:
        return response.read().decode('utf-8')

def parse_vrat_page(html, category):
    # Clean title attributes which contain nested HTML to prevent broken link text matching
    html_clean = re.sub(r'\stitle="[^"]*"', '', html)
    
    # Split using negative lookahead to prevent splitting on dpEventCardLink
    cards_html = re.split(r'class="dpEventCard(?![a-zA-Z])', html_clean)
    events = []
    
    for segment in cards_html[1:]:
        # Extract date
        date_match = re.search(r'class="dpEventDateTitle"[^>]*>([^<]+)</div>', segment)
        if not date_match:
            continue
        date_str = date_match.group(1).strip()
        
        # Extract names using robust slice method
        names = []
        card_link_pos = segment.find('dpEventCardLink')
        if card_link_pos != -1:
            half_card_pos = segment.find('dpHalfCardsHolder', card_link_pos)
            if half_card_pos == -1:
                half_card_pos = segment.find('dpEventCardInfo', card_link_pos)
            if half_card_pos == -1:
                half_card_pos = card_link_pos + 1000
            sub_segment = segment[card_link_pos:half_card_pos]
            names = re.findall(r'<a[^>]*>([^<]+)</a>', sub_segment)
            names = [name.strip() for name in names if name.strip()]
            
        # Extract timings using robust substring method
        timings = {}
        title_pos = segment.find('dpEventCardInfoTitle')
        if title_pos != -1:
            start_tag = segment.find('>', title_pos)
            end_div = segment.find('</div>', start_tag)
            if start_tag != -1 and end_div != -1:
                timings['tithi'] = segment[start_tag + 1 : end_div].strip()
                
        begins_pos = segment.find('Begins -')
        if begins_pos != -1:
            end_div = segment.find('</div>', begins_pos)
            if end_div != -1:
                raw_text = segment[begins_pos + 8 : end_div]
                clean_text = re.sub(r'<[^>]+>', ' ', raw_text)
                timings['begins'] = ' '.join(clean_text.split()).strip()
                
        ends_pos = segment.find('Ends -')
        if ends_pos != -1:
            end_div = segment.find('</div>', ends_pos)
            if end_div != -1:
                raw_text = segment[ends_pos + 6 : end_div]
                clean_text = re.sub(r'<[^>]+>', ' ', raw_text)
                timings['ends'] = ' '.join(clean_text.split()).strip()
        
        # Parse date (Format: January 14, 2026, Wednesday)
        try:
            parts = date_str.split(',')
            date_part = parts[0].strip() + ", " + parts[1].strip()
            parsed_date = datetime.strptime(date_part, "%B %d, %Y").date()
            date_formatted = parsed_date.strftime("%Y-%m-%d")
        except Exception as e:
            print(f"Error parsing date {date_str}: {e}", file=sys.stderr)
            continue
            
        for name in names:
            events.append({
                'date': date_formatted,
                'name': name,
                'category': category,
                'timings': timings,
                'significance': timings.get('tithi', '')
            })
            
    return events

def parse_tamil_calendar_page(html):
    events = []
    # Find all <a class="dpEvent">...</a> elements
    dp_events = re.findall(r'<a[^>]*class="dpEvent"[^>]*>(.*?)</a>', html, re.DOTALL)
    
    # Matches: [Event Name] [Month] [Day], [Year], [Weekday] [Significance/Context]
    pattern = r'^(.*?)\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4}),\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)(.*?)$'
    
    for ev in dp_events:
        # Clean tags from the event block
        text = re.sub(r'<[^>]+>', ' ', ev)
        text = ' '.join(text.split()).strip()
        
        match = re.match(pattern, text)
        if match:
            name = match.group(1).strip()
            month = match.group(2)
            day = match.group(3)
            year = match.group(4)
            weekday = match.group(5)
            significance = match.group(6).strip()
            
            date_str = f"{month} {day}, {year}"
            try:
                parsed_date = datetime.strptime(date_str, "%B %d, %Y").date()
                date_formatted = parsed_date.strftime("%Y-%m-%d")
            except Exception as e:
                print(f"Error parsing Tamil festival date {date_str}: {e}", file=sys.stderr)
                continue
                
            events.append({
                'date': date_formatted,
                'name': name,
                'category': 'Tamil Festival',
                'timings': {},
                'significance': significance
            })
            
    return events

def fetch_all_events(year, geoname_id="2964574"):
    """
    Fetches and parses all Amavasai, Pournami, Ekadasi, and major Tamil festivals
    for the specified year and geoname_id (Dublin by default).
    """
    all_events = []
    
    # 1. Ekadashi dates
    print(f"Fetching Ekadashi dates for year {year}...", flush=True)
    try:
        url = f"https://www.drikpanchang.com/vrats/ekadashidates.html?geoname-id={geoname_id}&year={year}"
        html = fetch_html(url)
        ekadashi_events = parse_vrat_page(html, "Ekadashi")
        all_events.extend(ekadashi_events)
        print(f"Loaded {len(ekadashi_events)} Ekadashi events.", flush=True)
    except Exception as e:
        print(f"Error loading Ekadashi: {e}", file=sys.stderr)

    # 2. Amavasya dates
    print(f"Fetching Amavasya dates for year {year}...", flush=True)
    try:
        url = f"https://www.drikpanchang.com/vrats/amavasyadates.html?geoname-id={geoname_id}&year={year}"
        html = fetch_html(url)
        amavasya_events = parse_vrat_page(html, "Amavasya")
        all_events.extend(amavasya_events)
        print(f"Loaded {len(amavasya_events)} Amavasya events.", flush=True)
    except Exception as e:
        print(f"Error loading Amavasya: {e}", file=sys.stderr)

    # 3. Purnima dates
    print(f"Fetching Purnima dates for year {year}...", flush=True)
    try:
        url = f"https://www.drikpanchang.com/vrats/purnimasidates.html?geoname-id={geoname_id}&year={year}"
        html = fetch_html(url)
        purnima_events = parse_vrat_page(html, "Purnima")
        all_events.extend(purnima_events)
        print(f"Loaded {len(purnima_events)} Purnima events.", flush=True)
    except Exception as e:
        print(f"Error loading Purnima: {e}", file=sys.stderr)

    # 4. Tamil calendar (for major festivals)
    print(f"Fetching Tamil festivals for year {year}...", flush=True)
    try:
        url = f"https://www.drikpanchang.com/tamil/tamil-calendar.html?geoname-id={geoname_id}&year={year}"
        html = fetch_html(url)
        tamil_events = parse_tamil_calendar_page(html)
        all_events.extend(tamil_events)
        print(f"Loaded {len(tamil_events)} Tamil festival events.", flush=True)
    except Exception as e:
        print(f"Error loading Tamil calendar: {e}", file=sys.stderr)
        
    # De-duplicate events by (date, name)
    unique_events = {}
    for ev in all_events:
        key = (ev['date'], ev['name'])
        # If we have timings (e.g. from Ekadashi/Amavasya pages) and the existing one does not, replace it
        if key not in unique_events or (ev.get('timings') and not unique_events[key].get('timings')):
            unique_events[key] = ev
            
    # Sort chronologically by date, then name
    sorted_events = sorted(unique_events.values(), key=lambda x: (x['date'], x['name']))
    
    return sorted_events

if __name__ == "__main__":
    current_year = datetime.now().year
    # Allow overriding year via command line arguments
    if len(sys.argv) > 1:
        current_year = int(sys.argv[1])
        
    # Default is Dublin, Ireland (geoname-id=2964574)
    geoname_id = "2964574"
    if len(sys.argv) > 2:
        geoname_id = sys.argv[2]
        
    events = fetch_all_events(current_year, geoname_id)
    
    output_file = "events.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(events, f, ensure_ascii=False, indent=2)
        
    print(f"\nSuccessfully wrote {len(events)} events to {output_file}!", flush=True)
