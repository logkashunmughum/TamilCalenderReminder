#!/usr/bin/env python3
import os
import json
import sys
import time
from datetime import datetime
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/calendar']

def get_calendar_service():
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first time.
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                print("Error: 'credentials.json' not found. Please follow the instructions to download it", file=sys.stderr)
                print("from the Google Cloud Console and place it in this directory.", file=sys.stderr)
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    try:
        service = build('calendar', 'v3', credentials=creds)
        return service
    except Exception as e:
        print(f"Error building calendar service: {e}", file=sys.stderr)
        sys.exit(1)

def get_existing_events(service, year):
    """
    Fetches all events from the primary calendar for the specified year
    to allow de-duplication.
    """
    print(f"Fetching existing events for {year} from Google Calendar to prevent duplicates...", flush=True)
    time_min = f"{year}-01-01T00:00:00Z"
    time_max = f"{year}-12-31T23:59:59Z"
    
    existing = set()
    page_token = None
    
    while True:
        try:
            events_result = service.events().list(
                calendarId='primary',
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                pageToken=page_token
            ).execute()
            
            events = events_result.get('items', [])
            for event in events:
                summary = event.get('summary', '').strip()
                # All-day events specify date in 'date' field
                start_date = event.get('start', {}).get('date') or event.get('start', {}).get('dateTime', '')[:10]
                if start_date and summary:
                    existing.add((start_date, summary))
                    
            page_token = events_result.get('nextPageToken')
            if not page_token:
                break
        except HttpError as e:
            print(f"Error fetching existing events: {e}", file=sys.stderr)
            break
            
    print(f"Found {len(existing)} existing events in Google Calendar for {year}.", flush=True)
    return existing

def push_events(dry_run=False):
    # 1. Load events from events.json
    events_file = 'events.json'
    if not os.path.exists(events_file):
        print(f"Error: {events_file} not found. Run fetch_panchangam.py first.", file=sys.stderr)
        sys.exit(1)
        
    with open(events_file, 'r', encoding='utf-8') as f:
        panchang_events = json.load(f)
        
    if not panchang_events:
        print("No events found in events.json to push.", file=sys.stderr)
        return
        
    # Get the year of the events (default to 2026 based on first event)
    first_event_date = panchang_events[0].get('date', '2026-01-01')
    year = first_event_date[:4]
    
    # 2. Authenticate and get Calendar service
    service = get_calendar_service()
    
    # 3. Get existing calendar events for de-duplication
    existing_events = get_existing_events(service, year)
    
    print(f"\nProcessing {len(panchang_events)} panchangam events...", flush=True)
    inserted_count = 0
    skipped_count = 0
    
    for idx, ev in enumerate(panchang_events, 1):
        date_str = ev['date']
        name = ev['name']
        category = ev['category']
        significance = ev.get('significance', '')
        timings = ev.get('timings', {})
        
        # Unique identifier check
        if (date_str, name) in existing_events:
            print(f"[{idx}/{len(panchang_events)}] Skipping (Already Exists): {name} on {date_str}", flush=True)
            skipped_count += 1
            continue
            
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
        
        # Build Google Calendar event resource
        # 3 days before: 3 * 24 * 60 = 4320 minutes
        # 1 day before: 1 * 24 * 60 = 1440 minutes
        event_body = {
            'summary': name,
            'description': description,
            'start': {
                'date': date_str,
            },
            'end': {
                'date': date_str,  # All-day events start and end on the same date in calendar (ends at start of next day, or same day depending on definition. In v3 API, start date and end date are exclusive for multi-day, but for single all-day event, start date and end date are same or next day. To make it single day, end date is next day).
                # Actually, in Calendar API, for a single all-day event on 2026-01-14:
                # start.date = '2026-01-14'
                # end.date = '2026-01-15' (exclusive end date)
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
            # Fallback to same day if parsing fails
            event_body['end']['date'] = date_str
            
        if dry_run:
            print(f"[{idx}/{len(panchang_events)}] [DRY-RUN] Would insert: '{name}' on {date_str}", flush=True)
            inserted_count += 1
        else:
            print(f"[{idx}/{len(panchang_events)}] Inserting: '{name}' on {date_str}...", end="", flush=True)
            try:
                service.events().insert(calendarId='primary', body=event_body).execute()
                print(" Done.", flush=True)
                inserted_count += 1
                # Sleep briefly to avoid Google API rate limits
                time.sleep(0.2)
            except HttpError as e:
                print(f" Failed!\nError inserting event: {e}", file=sys.stderr, flush=True)
                
    print(f"\nCompleted! Pushed: {inserted_count}, Skipped (Duplicates): {skipped_count}", flush=True)

if __name__ == '__main__':
    from datetime import timedelta
    
    dry_run = '--dry-run' in sys.argv
    if dry_run:
        print("=== DRY RUN MODE ===")
        
    push_events(dry_run=dry_run)
