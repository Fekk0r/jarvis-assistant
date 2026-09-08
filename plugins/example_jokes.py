"""Example plugin -- shows the format new skills should follow. Drop a
.py file like this into plugins/ and Jarvis picks it up on next
restart (or call assistant.reload_plugins())."""
import random

PLUGIN_NAME = "jokes"
TRIGGERS = ["tell me a joke", "make me laugh", "say a joke"]

JOKES = [
    "I told my computer I needed a break, and it said no problem -- it froze.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I would tell you a UDP joke, but you might not get it.",
]


def handle(text, context):
    return {"success": True, "message": random.choice(JOKES)}
