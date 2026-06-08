#!/usr/bin/env python3
import json
from datetime import datetime, timedelta
from send_reminder import format_message

def test_dry_run():
    # Load the generated events.json
    try:
        with open('events.json', 'r', encoding='utf-8') as f:
            events = json.load(f)
    except FileNotFoundError:
        print("Error: events.json not found. Run fetch_panchangam.py first.")
        return

    print(f"Loaded {len(events)} events for dry-run testing.")
    
    # We will choose test dates:
    # 1. 2026-01-14 (Pongal & Shattila Ekadashi)
    # 2. 2026-06-27 (Chandrashtama - Moon in Scorpio)
    # 3. 2026-06-24 (3 days before Chandrashtama starts on 2026-06-27)
    
    test_dates = [
        ("2026-01-11", "3 Days Before Pongal / Shattila Ekadashi"),
        ("2026-06-24", "3 Days Before Scorpio Moon transit (Chandrashtama warning)"),
        ("2026-06-26", "1 Day Before Scorpio Moon transit / Entering Scorpio today"),
        ("2026-06-27", "Day of Scorpio Moon transit (Chandrashtama)")
    ]
    
    for date_str, desc in test_dates:
        print(f"\n==================================================")
        print(f" MOCK TODAY: {date_str} ({desc})")
        print(f"==================================================")
        
        today = datetime.strptime(date_str, "%Y-%m-%d").date()
        tomorrow = today + timedelta(days=1)
        three_days_hence = today + timedelta(days=3)
        
        today_str = today.strftime("%Y-%m-%d")
        tomorrow_str = tomorrow.strftime("%Y-%m-%d")
        three_days_str = three_days_hence.strftime("%Y-%m-%d")
        
        alerts_triggered = 0
        
        for ev in events:
            ev_date = ev['date']
            
            # 3 days before
            if ev_date == three_days_str:
                alert_type = "🔴 *Fasting/Festival in 3 Days (Preparation Alert)*"
                if ev['category'] == 'Chandrashtama':
                    alert_type = "🔴 *Chandrashtama in 3 Days (Caution)*"
                msg = format_message(ev, alert_type, "3 days")
                print(f"🔔 ALERT TRIGGERED FOR EVENT IN 3 DAYS: {ev['name']}")
                print(msg)
                print("-" * 40)
                alerts_triggered += 1
                
            # Tomorrow
            elif ev_date == tomorrow_str:
                alert_type = "🟡 *Fasting/Festival Tomorrow (Reminder)*"
                if ev['category'] == 'Chandrashtama':
                    alert_type = "🟡 *Chandrashtama Tomorrow (Caution)*"
                msg = format_message(ev, alert_type, "tomorrow")
                print(f"🔔 ALERT TRIGGERED FOR EVENT TOMORROW: {ev['name']}")
                print(msg)
                print("-" * 40)
                alerts_triggered += 1
                
            # Today
            elif ev_date == today_str:
                alert_type = "🟢 *Fasting/Festival TODAY (Observance)*"
                if ev['category'] == 'Chandrashtama':
                    alert_type = "🟢 *Chandrashtama TODAY (Caution)*"
                msg = format_message(ev, alert_type, "today")
                print(f"🔔 ALERT TRIGGERED FOR EVENT TODAY: {ev['name']}")
                print(msg)
                print("-" * 40)
                alerts_triggered += 1
                
        if alerts_triggered == 0:
            print("No events matched this mock date.")

if __name__ == "__main__":
    test_dry_run()
