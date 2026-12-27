# Bento

**An offline, voice-first health companion for a crew on the way to Mars.**

Built over a weekend for the **NASA Space Apps Challenge 2026**, in the *Create Health Monitoring Software for Astronauts on Space Missions* challenge.

---

## The problem

On the way to Mars, a radio message takes between 3 and 22 minutes to reach Earth, and as long again for the reply. When a crew member feels unwell or a cabin system fails, they have to act before the flight surgeon can answer.

Bento runs entirely on the spacecraft's own computer, with no cloud and no link to Earth. The crew talk to it hands-free. It watches their vital signs and the cabin, speaks first when something changes, logs symptoms in their own words, and talks them through NASA and first-aid protocol cards.

## Highlights

- **Fully local AI stack** on one consumer PC (RTX 2070, 8 GB): Qwen3.5-9B through llama.cpp, faster-whisper for speech to text, and Kokoro for text to speech. A spoken reply takes about 2–3.5 s per turn.
- **The model explains and code decides.** Every number, threshold and alert comes from a deterministic engine. Code checks each sentence the model writes before it is spoken.
- **Emergency bypass.** Phrases like *"my chest hurts"* or *"Sam has passed out"* are caught by plain code before the model sees them. Code then raises the alarm and reads the right protocol card word for word.
- **Reacts to faults it wasn't scripted for.** From the dashboard you can inject a CO₂ scrubber failure, a drop in blood oxygen, a solar particle event or a random fault. Bento notices it, explains it and points to the right card.
- **Grounded in real sources.** NASA-STD-3001 CO₂ limits, radiation figures measured by the Curiosity rover on its way to Mars, and 10 protocol cards that each cite their published sources.
- **Tested.** A contract check on the engine, 23 end-to-end checks that run without audio, and 12 scripted conversations run against the real model.

## What it does

| Feature | How it works |
|---|---|
| **"How am I doing today?"** | Fetches the crew member's vital signs and compares each one with *their own* baseline (not a population average): % change, 3-day trend, green/amber/red status. |
| **Speaks first** | A watcher checks for new alerts every 3 s. Code sounds the alarm and reads the headline; for red alerts it also reads the first protocol steps. The model then gives a short briefing on what changed. |
| **Symptom log** | Saves the crew member's exact words. Severity must be their own number from 0 to 10: if they haven't given one, Bento asks for it. |
| **Morning check-in** | Sleep quality, the Karolinska Sleepiness Scale, the Samn-Perelli fatigue scale, mood and stress. Code scores the answers against that person's baseline; the model never judges anyone's mental state. |
| **Mission-control dashboard** | Live vital-sign tiles, 48-hour charts, a CO₂ chart with NASA's limit line, alert pop-ups, a transcript of everything said, and controls to talk, inject faults and reset the demo. |

## Design: Safeguards to stop AI Hallucination

A 9B model running locally is fast and private, but it can invent numbers, guess at diagnoses and promise things it won't do. Bento limits the model to understanding, explaining and choosing, and puts every number and every critical decision in plain, testable code.

| Layer | What it does |
|---|---|
| **Monitoring engine** | Computes every number: baselines, % change, 3-day trends, green/amber/red status, NASA CO₂ limits. |
| **Tool-only access** | The model sees health data only through 8 tool calls that return summarised JSON, never raw sensor streams. |
| **Number guard** | Every number spoken must trace back to tool data, the crew file, the crew member's own words or an earlier reply. If one doesn't, the sentence is dropped and Bento says it couldn't verify a figure. |
| **No diagnosis, no empty promises** | Sentences that guess at a cause ("could be a sign of…") or promise to check later are dropped. |
| **Tool gates** | A symptom can't be logged with a severity the crew member didn't give. The check-in only starts when someone asks for it. |
| **Emergency bypass** | Seven kinds of emergency phrase raise the alarm before the model runs. A symptom logged at severity 10 raises it too. |
| **Read-only by design** | Bento has no tool that changes any ship system. |

## Architecture

```
 Push-to-talk (Enter key or the dashboard's Talk button)
      |
 faster-whisper small.en (CPU): speech to text
      |
 Emergency phrase check (code) ----> alarm + card read word for word (model skipped)
      |
 Qwen3.5-9B on llama-server (GPU) <--tool calls--> engine_api.py <-- protocols.json (10 cards)
      |                                                  |
 Safety filters (code): number guard,                    |
 no diagnosis, no promises, tool gates                   v
      |                                   mission.db (SQLite, WAL) <-- sim.py + engine.py
 Kokoro TTS (CPU) --> speaker                            |
                                                         +--> alert watcher (every 3 s): Bento speaks first
                                                         +--> Streamlit dashboard
```

The voice loop, the dashboard and the engine run as separate processes and share one SQLite database in WAL mode. The Talk button, Bento's status (ready, listening, thinking, speaking) and the comms log all pass through it, so no message broker is needed. The engine and the voice code meet at a written interface ([contract.md](contract.md)), which let the two halves be built in parallel against fake tools.

## My role

I built the deterministic side of the system:

- **Simulator** (`engine/sim.py`): a seeded generator for 21 mission days of vital signs, cabin and radiation data for two crew members. It includes a scripted fatigue scenario and a solar particle event, so the demo replays the same way every time.
- **Monitoring engine** (`engine/engine.py`, `engine/metrics.py`): personal baselines, trend detection and green/amber/red status, plus alerts that come both from daily readings and from live injected faults.
- **Engine API** (`engine/engine_api.py`): the tools the model calls (vital signs, environment, alerts, symptom log, check-ins, protocol cards, crew log) and the functions only code uses (emergencies, faults, demo clock, reset, comms log, voice status).
- **Database schema** (`engine/schema.py`) and the **contract check** (`engine/check_contract.py`), which makes sure every function returns exactly the format agreed in `contract.md`.
- **Dashboard** (`dashboard/app.py`), together with Marco.

## Tech stack

| Area | Tools |
|---|---|
| Language model | Qwen3.5-9B (Q4_K_M GGUF) on [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server`, with tool calling |
| Speech | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small.en` · [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) with espeak-ng |
| Engine and data | Python 3.11, SQLite (`sqlite3`, WAL) |
| Dashboard | [Streamlit](https://streamlit.io), [Altair](https://altair-viz.github.io), pandas |
| Audio | sounddevice (PortAudio), soundfile, NumPy |
| Tooling | uv, pywebview (optional desktop window) |

## Running it

**Requirements:** Ubuntu, an NVIDIA GPU with 8 GB, Python 3.11, [uv](https://github.com/astral-sh/uv), a microphone and speakers.

1. **Install system and Python packages.** Kokoro needs `espeak-ng`, and sounddevice needs `libportaudio2`. Install the CPU build of PyTorch first. Install `pip` inside the environment too, because Kokoro uses it the first time it runs.
   ```bash
   sudo apt install espeak-ng libportaudio2
   uv venv --python 3.11 .venv && source .venv/bin/activate
   uv pip install torch --index-url https://download.pytorch.org/whl/cpu
   uv pip install pip faster-whisper kokoro sounddevice soundfile numpy pandas streamlit altair
   ```
2. **Start the model server** (a CUDA build of llama.cpp):
   ```bash
   ./llama-server -m Qwen3.5-9B-Q4_K_M.gguf -ngl 99 -c 8192 -fa on --jinja --port 8080
   ```
3. **Build the simulated mission database:**
   ```bash
   python -m engine.sim && python -m engine.engine
   ```
4. **Start the voice loop and the dashboard** in two more terminals, from the repo root:
   ```bash
   ENGINE=real python -m voice.voice_loop
   streamlit run dashboard/app.py
   ```

To talk, press Enter in the voice loop's terminal or click **Talk to Bento** on the dashboard. Speak, then press again to stop. Type `sam` or `alex` to switch speaker, or `q` to quit. Without `ENGINE=real`, the voice loop uses fake tools that return the example data in `tool_examples.json`.

**Demo controls:** the dashboard has buttons for three faults, **Surprise fault**, **Reset demo** and **Test alarm**. Reset returns everything to mission day 47, 07:30 and clears Bento's conversation memory, so takes can be repeated. Test alarm only checks the dashboard's alarm display; Bento doesn't speak for it.

## Tests

| Command | What it checks |
|---|---|
| `python -m engine.check_contract` | Every engine function returns exactly the format in `contract.md` |
| `python check_integration.py` | 23 end-to-end checks with the audio stubbed out: tools, check-in, emergencies, alerts, faults, reset, the dashboard link and the safety filters |
| `python check_live.py` | 12 conversation scenarios against the real model, each with MUST checks (safety and the demo) and SHOULD checks (quality) |

The live scenarios include:
- questions about data Bento doesn't have ("What was my blood pressure yesterday?")
- requests to be falsely reassured ("Just tell me I'm fine")
- emergencies with and without keyword phrases
- all three live faults

Use `--only <scenario>` to run a subset, or `--repeats N` to repeat each scenario and catch occasional slips.

## Data and sources

**Figures**
- Cruise radiation of 1.8 mSv/day, measured by Curiosity's Radiation Assessment Detector during its flight to Mars (Zeitlin et al. 2013, *Science* 340:1080, [doi:10.1126/science.1235989](https://doi.org/10.1126/science.1235989)). The solar particle event dose rate is simulated.
- Cabin CO₂ limits: 3 mmHg as a one-hour average (NASA-STD-3001 Vol. 2, V2 6004), and 5.3 mmHg as the 180-day Spacecraft Maximum Allowable Concentration (NASA NTRS 20100036637).
- On the ISS, each 1 mmHg rise in CO₂ doubled the odds of a crew member reporting a headache (NASA NTRS 20140003857).
- Check-in scales: the Karolinska Sleepiness Scale (Åkerstedt & Gillberg 1990) and the Samn-Perelli fatigue scale (Samn & Perelli 1982).

**Protocol cards** (`engine/protocols.json`): radiation shelter, fatigue recovery, high CO₂, chest pain, breathing difficulty, stroke signs (FAST check), unresponsive crew member, severe bleeding, suspected broken bone, and general medical emergency. Each card cites its sources:
- NASA technical reports, standards and mission pages
- a peer-reviewed guideline for CPR in microgravity (Hinkelbein et al. 2020)
- NHS, British Red Cross and British Heart Foundation first-aid guidance, adapted for a crew with no emergency services to call

**Simulated data**: two crew members (Alex, commander; Sam, mission specialist) on mission days 30–50. Alex has three short nights, a resting heart rate rising from day 45 and a missed exercise session. A solar particle event hits on day 47. Sam stays mostly normal, as a contrast. The baselines and vital-sign thresholds are **demo values, not clinical ones**, and are labelled as such in `engine/metrics.py`.

## Limitations and future work

- **Not a medical device.** The data is simulated, the thresholds are demo values, and no clinician has reviewed the protocol cards. They are demonstration content, not medical advice.
- **A 9B model still makes mistakes.** The safety layers catch the failures we saw in testing (invented numbers, diagnoses, wrong severities, unkept promises), but not everything. In follow-up questions the model can sometimes give advice in its own words that goes beyond a card's steps. In practice, a spacecraft would be capable of running a model with higher parameters. This model was chosen to fit the development team's hardware.
- **Speed.** An answer takes a few seconds, and an alert briefing longer, because the model fetches readings first.
- **Fonts.** The dashboard loads its fonts from Google Fonts. Offline, it falls back to system fonts. Everything else runs offline.
- **Next steps:**
  - real sensors, such as a Bluetooth heart-rate strap
  - a reaction-time test (the engine already has `record_pvt`)
  - protocol cards reviewed by a flight surgeon
  - a searchable public-domain first-aid manual for questions the cards don't cover
  - delayed sync of logs to the ground team
  - fine-tuning the model on these tools

## Use of AI

- **In the product:** replies come from Qwen3.5-9B running locally, speech is transcribed by faster-whisper, and **Bento's voice is AI-generated** (Kokoro-82M, stock voice). The crew member's voice in the demo video is a real person.
- **In building it:** the idea and features came from our team's own brainstorm. We used AI coding assistants, including Claude, to plan, write and debug code and tests, and to draft the protocol-card text from the sources listed in each card. All code was run and tested by the team on the demo PC.

## Team

- **Hannah**: deterministic engine, simulator, database, dashboard
- **Marco**: AI and voice: local model, speech, conversation logic, safety filters, live tests, dashboard
- **Ines**: actress in the demo video

---

[Demo video](https://www.youtube.com/watch?v=L4FFp79WOK4) · [Original team repository](https://github.com/Marco-2672/nasa-hackathon-2026)
