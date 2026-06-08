#!/usr/bin/env python3
import json
from datetime import datetime, timedelta

def mock_push_events():
    events_file = 'events.json'
    try:
        with open(events_file, 'r', encoding='utf-8') as f:
            panchang_events = json.load(f)
    except FileNotFoundError:
        print("Error: events.json not found. Run fetch_panchangam.py first.")
        return
        
    print(f"Loaded {len(panchang_events)} events for mock calendar test.")
    
    # Let's inspect a few formatted events
    # We will print the JSON body that would be sent to Google Calendar API
    test_indices = [0, 40, 100]  # sample of different categories
    
    for idx in test_indices:
        if idx >= len(panchang_events):
            continue
            
        ev = panchang_events[idx]
        date_str = ev['date']
        name = ev['name']
        category = ev['category']
        significance = ev.get('significance', '')
        timings = ev.get('timings', {})
        
        # Build description
        desc_parts = [
            f"Category: {category}",
        ]
        if significance:
            desc_parts.append(f"Significance: {significance}")
            
        if timings and ('begins' in timings or 'ends' in timings or 'details' in timings):
            desc_parts.append("\nDublin Timings:")
            if 'begins' in timings:
                desc_parts.append(f"• Begins: {timings['begins']}")
            if 'ends' in timings:
                desc_parts.append(f"• Ends: {timings['ends']}")
            if 'details' in timings:
                desc_parts.append(f"• Info: {timings['details']}")
                
        description = "\n".join(desc_parts)
        
        event_body = {
            'summary': name,
            'description': description,
            'start': {
                'date': date_str,
            },
            'end': {
                'date': date_str,
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 4320},  # 3 days before
                    {'method': 'popup', 'minutes': 1440},  # 1 day before
                    {'method': 'email', 'minutes': 4320},  # 3 days email
                    {'method': 'email', 'minutes': 1440},  # 1 day email
                ],
            }
        }
        
        # Calculate next day for exclusive all-day end date
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            next_day = dt + timedelta(days=1)
            event_body['end']['date'] = next_day.strftime("%Y-%m-%d")
        except Exception:
            pass
            
        print(f"\n--------------------------------------------------")
        print(f" MOCK EVENT PAYLOAD FOR: {name}")
        print(f"--------------------------------------------------")
        print(json.dumps(event_body, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    mock_push_events()
