"""Make the caller's lines once, with feeling (Gemini TTS), as WAV files the scenario plays with `audio:`.
Run:  .venv-voice/bin/python voice/make_dave.py [voice]      needs GEMINI_API_KEY in .env
The lines and their styles live here; scenarios/dave.yaml names the same text for the log and the judge."""
import base64, os, sys
from pathlib import Path
from dotenv import load_dotenv
from google import genai

HERE = Path(__file__).parent; load_dotenv(HERE.parent / '.env')
VOICE = sys.argv[1] if len(sys.argv) > 1 else 'Algenib'
MODEL = os.environ.get('DAVE_TTS_MODEL', 'gemini-3.8-flash-tts')
LINES = [
    ('1-complaint', "angry and fed up, a builder on a noisy day, talking fast, British working-class manner",
     "Yeah, hi. Dave Marlowe, Marlowe Building. Look, you lot have been overcharging me on timber for months, <sigh> and I'm fed up with it."),
    ('2-which-one', "impatient, a bit sharp, as if it should be obvious", "Marlowe Building Co. Spokane Valley."),
    ('3-why-not-all', "suspicious and still irritated, interrupting", "Hang on. Why not all six?"),
    ('4-fine', "calming down, grudgingly satisfied, a short breath out first", "<sigh> Fine. That's fair enough. Thanks."),
]
client = genai.Client(api_key=os.environ['GEMINI_API_KEY'], http_options={'api_version': 'v1beta'})
for name, style, text in LINES:
    r = client.interactions.create(
        model=MODEL,
        input=[{'type': 'user_input', 'content': [{'type': 'text', 'text': text, 'annotations': [{'type': 'speech_metadata', 'style': style}]}]}],
        response_format={'type': 'audio'}, generation_config={'speech_config': [{'voice': VOICE}]})
    out = HERE / 'dave' / f'{name}.wav'; out.write_bytes(base64.b64decode(r.output_audio.data)); print(out.name, out.stat().st_size)
