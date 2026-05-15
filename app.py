from __future__ import annotations

import os
from pathlib import Path

import plivo
from flask import Flask, Response, jsonify, render_template, request
from dotenv import load_dotenv, find_dotenv

# Load .env from the project folder explicitly.
load_dotenv(dotenv_path=find_dotenv(usecwd=True) or Path(__file__).with_name(".env"), override=True)

app = Flask(__name__)

PLIVO_AUTH_ID = os.environ.get("PLIVO_AUTH_ID", "")
PLIVO_AUTH_TOKEN = os.environ.get("PLIVO_AUTH_TOKEN", "")
PLIVO_FROM_NUMBER = os.environ.get("PLIVO_FROM_NUMBER", "")
SERVER_URL = os.environ.get("SERVER_URL", "").rstrip("/")

OTP_SECRET = "1503"
ASSOCIATE_NUMBER = os.environ.get("ASSOCIATE_NUMBER", "+12025550123")
AUDIO_MESSAGE_URL = os.environ.get(
    "AUDIO_URL",
    "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3",
)


def get_client():
    if not (PLIVO_AUTH_ID and PLIVO_AUTH_TOKEN):
        raise RuntimeError("Set PLIVO_AUTH_ID and PLIVO_AUTH_TOKEN in .env")
    return plivo.RestClient(PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN)


def xml_response(response_obj):
    return Response(response_obj.to_string(), content_type="application/xml; charset=utf-8")


def base_url() -> str:
    if SERVER_URL:
        return SERVER_URL
    return request.url_root.rstrip("/")


def make_url(path: str) -> str:
    return f"{base_url()}{path}"


@app.route("/")
def index():
    return render_template(
        "index.html",
        server_url=SERVER_URL or "(set SERVER_URL in .env)",
        configured=bool(PLIVO_AUTH_ID and PLIVO_AUTH_TOKEN and PLIVO_FROM_NUMBER and SERVER_URL),
    )


@app.route("/health")
def health():
    return jsonify({"ok": True})


@app.route("/initiate-call", methods=["POST"])
def initiate_call():
    data = request.json or request.form or {}
    to_number = (data.get("phone_number") or "").strip()
    if not to_number:
        return jsonify({"error": "Phone number is required"}), 400

    try:
        client = get_client()
        response = client.calls.create(
            from_=PLIVO_FROM_NUMBER,
            to_=to_number,
            answer_url=make_url("/answer"),
            answer_method="POST",
        )
        return jsonify({"success": True, "message": "Call queued", "response": str(response), "to": to_number})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/answer", methods=["GET", "POST"])
def answer():
    r = plivo.xml.ResponseElement()
    gd = plivo.xml.GetDigitsElement(
        action=make_url("/verify-otp"),
        method="POST",
        num_digits=4,
        retries=5,
        timeout=10,
        valid_digits="0123456789",
    )
    gd.add_speak("Welcome to InspireWorks. Please enter your four digit O T P to continue.")
    r.add(gd)
    r.add_speak("We did not receive any input. Goodbye.")
    r.add_hangup()
    return xml_response(r)


@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    digit = request.values.get("Digits", "")
    attempt = int(request.values.get("attempt", 1))
    r = plivo.xml.ResponseElement()

    if digit == OTP_SECRET:
        r.add_speak("O T P verified. Welcome!")
        r.add_redirect(make_url("/language-menu"), method="POST")
    else:
        if attempt >= 5:
            r.add_speak("Too many incorrect attempts. Goodbye.")
            r.add_hangup()
        else:
            gd = plivo.xml.GetDigitsElement(
                action=make_url(f"/verify-otp?attempt={attempt + 1}"),
                method="POST",
                num_digits=4,
                retries=1,
                timeout=10,
                valid_digits="0123456789",
            )
            gd.add_speak("Incorrect O T P. Please try again. Enter your four digit O T P.")
            r.add(gd)

    return xml_response(r)


@app.route("/language-menu", methods=["GET", "POST"])
def language_menu():
    r = plivo.xml.ResponseElement()
    gd = plivo.xml.GetDigitsElement(
        action=make_url("/language-select"),
        method="POST",
        num_digits=1,
        retries=3,
        timeout=10,
        valid_digits="12",
    )
    gd.add_speak("Please select your language. Press 1 for English. Press 2 for Spanish.")
    r.add(gd)
    r.add_speak("No input received. Please call back. Goodbye.")
    r.add_hangup()
    return xml_response(r)


@app.route("/language-select", methods=["GET", "POST"])
def language_select():
    digit = request.values.get("Digits", "")
    r = plivo.xml.ResponseElement()

    if digit == "1":
        r.add_redirect(make_url("/action-menu?lang=en"), method="POST")
    elif digit == "2":
        r.add_redirect(make_url("/action-menu?lang=es"), method="POST")
    else:
        r.add_redirect(make_url("/language-menu"), method="POST")

    return xml_response(r)


@app.route("/action-menu", methods=["GET", "POST"])
def action_menu():
    lang = request.values.get("lang", "en")
    r = plivo.xml.ResponseElement()
    prompt = (
        "Menú principal. Presione 1 para escuchar un mensaje de audio. Presione 2 para hablar con un asociado."
        if lang == "es"
        else "Main menu. Press 1 to play an audio message. Press 2 to connect to a live associate."
    )
    gd = plivo.xml.GetDigitsElement(
        action=make_url(f"/action-select?lang={lang}"),
        method="POST",
        num_digits=1,
        retries=3,
        timeout=10,
        valid_digits="12",
    )
    gd.add_speak(prompt)
    r.add(gd)
    r.add_speak("No input received. Goodbye.")
    r.add_hangup()
    return xml_response(r)


@app.route("/action-select", methods=["GET", "POST"])
def action_select():
    digit = request.values.get("Digits", "")
    lang = request.values.get("lang", "en")
    r = plivo.xml.ResponseElement()

    if digit == "1":
        intro = "Reproduciendo su mensaje." if lang == "es" else "Playing your audio message."
        outro = "Gracias por llamar a InspireWorks. Adios." if lang == "es" else "Thank you for calling InspireWorks. Goodbye."
        r.add_speak(intro)
        r.add_play(AUDIO_MESSAGE_URL)
        r.add_speak(outro)
        r.add_hangup()
    elif digit == "2":
        msg = "Conectandole con un asociado. Por favor espere." if lang == "es" else "Connecting you to a live associate. Please hold."
        r.add_speak(msg)
        dial = plivo.xml.DialElement(caller_id=PLIVO_FROM_NUMBER)
        dial.add(plivo.xml.NumberElement(ASSOCIATE_NUMBER))
        r.add(dial)
    else:
        r.add_redirect(make_url(f"/action-menu?lang={lang}"), method="POST")

    return xml_response(r)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(debug=True, port=port)
