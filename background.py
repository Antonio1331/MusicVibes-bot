from flask import Flask
from threading import Thread
import time
import requests

app = Flask('')

@app.route('/')
def home():
    return "Bot is alive!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()
    while True:
        time.sleep(300)
        try:
            requests.get('https://your-replit-project-name.your-username.repl.co')
        except:
            pass