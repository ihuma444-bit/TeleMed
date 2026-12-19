"""AI help assistant: Claude API when ANTHROPIC_API_KEY is set, rule-based help otherwise."""
import json, os, re, urllib.request

EMERGENCY = re.compile(r"chest (pain|tight)|can'?t breathe|shortness of breath|unconscious|stroke|"
                       r"severe bleeding|seizure|suicid|kill myself|overdose", re.I)
EMERGENCY_TEXT = ("This could be urgent. Please call your local emergency number now (999 in Malaysia) "
                  "or go to the nearest emergency department. Do not wait for an online appointment. "
                  "If you are thinking of harming yourself, call now and ask someone near you to stay with you.")

GUIDE = """You are the help assistant inside TeleMed, a doctor appointment and telemedicine web app.
Help people use the app. Be brief and clear, in plain text, and reply in the user's language.
Pages: index.html (register and login for patients and doctors, booking), book-appointment.html (search doctors,
pick one, choose date/time, give reason), patient-dashboard.html (profile, appointments, reschedule, cancel,
prescriptions), doctor-dashboard.html (availability slots, confirm/complete appointments, prescribe, profile),
telemedicine.html (consultation chat; video is a placeholder).
Booking hours are 08:00-17:00. New appointments are Pending until the doctor confirms.
When pointing to a page, write its filename. You may suggest which specialty fits a concern, but never diagnose
or recommend medicines or doses. You cannot book or change anything yourself.
If someone may be in danger, tell them to contact emergency services first."""

SPECIALTIES = {"Cardiology": "heart|palpitation|blood pressure", "Neurology": "headache|migraine|numb|dizz",
    "Dermatology": "skin|rash|acne|itch|hair", "Orthopedic": "bone|joint|knee|back pain|sprain",
    "Pediatrics": "child|baby|my son|my daughter", "General Practice": "fever|cough|flu|cold|stomach|tired"}
HELP = {"reschedul|cancel": "Open patient-dashboard.html and use Reschedule or Cancel beside the appointment.",
    "book|appointment": "Log in as a patient, open book-appointment.html, pick a doctor, then choose date, time and reason.",
    "prescri": "Prescriptions are listed on patient-dashboard.html, each with a Download button.",
    "video|consult|chat": "Open telemedicine.html from your appointment to chat with your doctor.",
    "register|sign|log ?in|password": "Register or log in on index.html. Patient passwords need 8+ characters with upper, lower, number and symbol.",
    "slot|availab": "Doctors add or remove slots under Availability on doctor-dashboard.html."}

def offline(msg):
    for spec, pattern in SPECIALTIES.items():
        if re.search(pattern, msg, re.I):
            return f"A {spec} doctor may be a good fit. Search for it on book-appointment.html. This is not a diagnosis."
    for pattern, answer in HELP.items():
        if re.search(pattern, msg, re.I):
            return answer
    return "I can help you register, book, reschedule, find prescriptions or choose a specialty. What do you need?"

def reply(messages, context):
    last = messages[-1]["content"]
    if EMERGENCY.search(last):
        return EMERGENCY_TEXT
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return offline(last)
    body = {"model": os.getenv("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 1024,
            "system": GUIDE + "\n\nCurrent context:\n" + context, "messages": messages}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
        {"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        return "".join(b.get("text", "") for b in data["content"]) or offline(last)
    except Exception as e:
        print("AI request failed:", e)
        return offline(last)
