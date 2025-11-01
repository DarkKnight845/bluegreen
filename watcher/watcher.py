import os
import time
import json
import sys
import requests
from collections import deque
from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.env")
load_dotenv(env_path)


SLACK_WEBHOOK_URL = os.getenv('SLACK_WEBHOOK_URL')
ERROR_RATE_THRESHOLD = float(os.getenv('ERROR_RATE_THRESHOLD', 2.0))
WINDOW_SIZE = int(os.getenv('WINDOW_SIZE', 200))
ALERT_COOLDOWN_SEC = int(os.getenv('ALERT_COOLDOWN_SEC', 300))
MAINTENANCE_MODE = os.getenv('MAINTENANCE_MODE', 'false').lower() == 'true'

LOG_FILE = "/var/log/nginx/metrics.log"

last_pool = None
requests_window = deque(maxlen=WINDOW_SIZE)
alert_cooldowns = {
    'failover': 0.0,
    'error_rate': 0.0
}


def print_log(message):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)

def send_slack_alert(title, message, color):
    if not SLACK_WEBHOOK_URL:
        print_log(f"WARNING: SLACK_WEBHOOK_URL not set. Alert: {title} - {message}")
        return

    payload = {
        "attachments": [
            {
                "color": color,
                "title": title,
                "text": message,
                "ts": int(time.time())
            }
        ]
    }
    try:
        response = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=5)
        response.raise_for_status()
        print_log(f"Successfully sent Slack alert: {title}")
    except requests.exceptions.RequestException as e:
        print_log(f"ERROR: Failed to send Slack alert: {e}")

def check_cooldown(alert_type):
    now = time.time()
    last_alert_time = alert_cooldowns.get(alert_type, 0.0)
    if (now - last_alert_time) > ALERT_COOLDOWN_SEC:
        return True
    return False

def update_cooldown(alert_type):
    alert_cooldowns[alert_type] = time.time()

def process_log_line(line):
    global last_pool
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        print_log(f"Skipping unparseable log line: {line.strip()}")
        return

    pool = data.get('pool')
    if pool and pool != last_pool:
        if last_pool is not None:
            print_log(f"Pool change detected: {last_pool} -> {pool}")
            if not MAINTENANCE_MODE and check_cooldown('failover'):
                send_slack_alert(
                    "🚨 FAILOVER DETECTED 🚨",
                    f"Traffic has automatically failed over from **{last_pool}** to **{pool}**.\n"
                    f"The `{last_pool}` pool is likely unhealthy or down.",
                    "#danger"
                )
                update_cooldown('failover')
            elif MAINTENANCE_MODE:
                print_log("Maintenance mode enabled, suppressing failover alert.")
        else:
            print_log(f"Initial pool detected: {pool}")
        last_pool = pool


    upstream_status = data.get('upstream_status', "0")


    final_status_str = upstream_status.split(',')[-1].strip()

    try:
        status_code = int(final_status_str)
    except ValueError:
        status_code = 0

    is_error = 1 if (status_code >= 500 or (status_code == 0 and data.get('status', 0) >= 502)) else 0
    requests_window.append(is_error)

    if len(requests_window) == WINDOW_SIZE:
        error_count = sum(requests_window)
        error_rate = (error_count / WINDOW_SIZE) * 100

        if error_rate > ERROR_RATE_THRESHOLD:
            print_log(f"High error rate detected: {error_rate:.2f}%")
            if check_cooldown('error_rate'):
                send_slack_alert(
                    "🔥 HIGH ERROR RATE 🔥",
                    f"Upstream error rate is **{error_rate:.2f}%** over the last {WINDOW_SIZE} requests (threshold: {ERROR_RATE_THRESHOLD}%).\n"
                    f"Currently serving from: **{last_pool or 'unknown'}** pool.",
                    "#warning"
                )
                update_cooldown('error_rate')
        elif error_rate == 0 and not check_cooldown('error_rate'):
             print_log("Error rate has recovered.")
             send_slack_alert(
                 "✅ RECOVERY ✅",
                 f"Upstream error rate has returned to 0%.",
                 "#good"
             )
             alert_cooldowns['error_rate'] = 0.0


def main():
    print_log(f"Log watcher starting...")
    print_log(f"CONFIG: Window={WINDOW_SIZE}, Threshold={ERROR_RATE_THRESHOLD}%, Cooldown={ALERT_COOLDOWN_SEC}s, Maintenance={MAINTENANCE_MODE}")

    while not os.path.exists(LOG_FILE):
        print_log(f"Log file not found at {LOG_FILE}, waiting...")
        time.sleep(2)

    print_log("Log file found. Tailing...")
    try:
        with open(LOG_FILE, 'r') as f:
            f.seek(0, 2)
            while True:
                line = f.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                process_log_line(line)
    except KeyboardInterrupt:
        print_log("Watcher shutting down.")
    except Exception as e:
        print_log(f"CRITICAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()