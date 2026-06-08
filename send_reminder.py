#!/usr/bin/env python3
import os
import json
import sys
from datetime import datetime, timedelta
import pytz
from twilio.rest import Client

def load_or_fetch_events():
    events_file = 'events.json'
    current_year = datetime.now(pytz.timezone('Europe/Dublin')).year
    
    # Check if events.json exists and contains events for the current year
    should_fetch = True
    if os.path.exists(events_file):
        try:
            with open(events_file, 'r', encoding='utf-8') as f:
                events = json.load(f)
                if events and len(events) > 0:
                    # Check the year of the first event
                    first_event_date = events[0].get('date', '')
                    if first_event_date.startswith(str(current_year)):
                        # Double-check if we have any Chandrashtama events in the cached file
                        has_chandrashtama = any(e.get('category') == 'Chandrashtama' for e in events)
                        if has_chandrashtama:
                            should_fetch = False
                            return events
        except Exception as e:
            print(f"Error reading {events_file}: {e}", file=sys.stderr)
            
    if should_fetch:
        print(f"Regenerating events cache for year {current_year}...", flush=True)
        # Import fetch_all_events from fetch_panchangam dynamically
        try:
            from fetch_panchangam import fetch_all_events
            events = fetch_all_events(current_year)
            with open(events_file, 'w', encoding='utf-8') as f:
                json.dump(events, f, ensure_ascii=False, indent=2)
            return events
        except Exception as e:
            print(f"Error fetching new events: {e}", file=sys.stderr)
            # Return cached events as fallback if they exist
            if os.path.exists(events_file):
                with open(events_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return []

def format_message(event, alert_type, alert_days_str):
    name = event['name']
    category = event['category']
    date_formatted = event['date']
    significance = event.get('significance', '')
    timings = event.get('timings', {})
    
    # Parse date to pretty format
    dt = datetime.strptime(date_formatted, "%Y-%m-%d")
    weekday = dt.strftime("%A")
    pretty_date = dt.strftime("%B %d, %Y")
    
    # Emoji selection based on category
    category_emoji = "🕉️"
    closing = "Have a blessed day!"
    
    if category == "Ekadashi":
        category_emoji = "🥬"
    elif category == "Amavasya":
        category_emoji = "🌑"
    elif category == "Purnima":
        category_emoji = "🌕"
    elif category == "Tamil Festival":
        category_emoji = "🎉"
    elif category == "Chandrashtama":
        category_emoji = "⚠️"
        closing = "Take care and stay positive!"
        
    timings_str = ""
    if timings and ('begins' in timings or 'ends' in timings or 'details' in timings):
        timings_str = "\n⏰ *Dublin Timings:*"
        if 'begins' in timings:
            timings_str += f"\n• Begins: {timings['begins']}"
        if 'ends' in timings:
            timings_str += f"\n• Ends: {timings['ends']}"
        if 'details' in timings:
            timings_str += f"\n• Info: {timings['details']}"
        timings_str += "\n"
        
    significance_str = ""
    if significance:
        significance_str = f"✨ *Significance:* {significance}\n"
        
    message = (
        f"🔔 *TAMIL PANCHANGAM ALERT (DUBLIN)* 🔔\n\n"
        f"{category_emoji} *Occasion:* {name} ({category})\n"
        f"🚨 *Alert:* {alert_type}\n\n"
        f"🗓️ *Observance Date:* {pretty_date} ({weekday})\n"
        f"{significance_str}"
        f"{timings_str}\n"
        f"🕉️ *{closing}*"
    )
    
    return message

def send_whatsapp(message_body):
    twilio_sid = os.getenv('TWILIO_ACCOUNT_SID')
    twilio_token = os.getenv('TWILIO_AUTH_TOKEN')
    from_num = os.getenv('TWILIO_FROM_NUMBER', '+14155238886')
    to_num = os.getenv('TWILIO_TO_NUMBER')
    
    print("\n--- MESSAGE PREVIEW ---")
    print(message_body)
    print("-----------------------\n")
    
    if not twilio_sid or not twilio_token or not to_num:
        print("Warning: Twilio credentials or recipient number not set. Skipping WhatsApp transmission.", file=sys.stderr)
        return False
        
    # Ensure phone numbers are properly prefixed
    if not from_num.startswith('+'):
        from_num = '+' + from_num
    if not to_num.startswith('+'):
        to_num = '+' + to_num
        
    client = Client(twilio_sid, twilio_token)
    try:
        msg = client.messages.create(
            from_=f"whatsapp:{from_num}",
            body=message_body,
            to=f"whatsapp:{to_num}"
        )
        print(f"Message successfully sent! SID: {msg.sid}")
        return True
    except Exception as e:
        print(f"Error sending WhatsApp message via Twilio: {e}", file=sys.stderr)
        return False

def check_and_send_reminders():
    events = load_or_fetch_events()
    if not events:
        print("No events found in calendar.", file=sys.stderr)
        return
        
    # Get current date in Dublin Time
    dublin_tz = pytz.timezone('Europe/Dublin')
    now_dublin = datetime.now(dublin_tz)
    today = now_dublin.date()
    
    print(f"Current Date in Dublin: {today.strftime('%Y-%m-%d')} ({now_dublin.strftime('%H:%M %Z')})", flush=True)
    
    # Calculate target dates
    tomorrow = today + timedelta(days=1)
    three_days_hence = today + timedelta(days=3)
    
    today_str = today.strftime("%Y-%m-%d")
    tomorrow_str = tomorrow.strftime("%Y-%m-%d")
    three_days_str = three_days_hence.strftime("%Y-%m-%d")
    
    alerts_sent = 0
    
    for ev in events:
        ev_date = ev['date']
        
        # 1. 3 Days Before
        if ev_date == three_days_str:
            alert_type = "🔴 *Fasting/Festival in 3 Days (Preparation Alert)*"
            # For Chandrashtama, we can modify the alert text to be warning-focused
            if ev['category'] == 'Chandrashtama':
                alert_type = "🔴 *Chandrashtama in 3 Days (Caution)*"
            msg = format_message(ev, alert_type, "3 days")
            if send_whatsapp(msg):
                alerts_sent += 1
                
        # 2. Tomorrow (1 Day Before)
        elif ev_date == tomorrow_str:
            alert_type = "🟡 *Fasting/Festival Tomorrow (Reminder)*"
            if ev['category'] == 'Chandrashtama':
                alert_type = "🟡 *Chandrashtama Tomorrow (Caution)*"
            msg = format_message(ev, alert_type, "tomorrow")
            if send_whatsapp(msg):
                alerts_sent += 1
                
        # 3. Today (Day of)
        elif ev_date == today_str:
            alert_type = "🟢 *Fasting/Festival TODAY (Observance)*"
            if ev['category'] == 'Chandrashtama':
                alert_type = "🟢 *Chandrashtama TODAY (Caution)*"
            msg = format_message(ev, alert_type, "today")
            if send_whatsapp(msg):
                alerts_sent += 1
                
    if alerts_sent == 0:
        print("No alerts scheduled for today.")
    else:
        print(f"Sent {alerts_sent} alerts successfully.")

if __name__ == "__main__":
    check_and_send_reminders()
