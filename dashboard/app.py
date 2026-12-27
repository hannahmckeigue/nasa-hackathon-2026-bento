# Bento mission-control dashboard. Run from the repo root:  streamlit run dashboard/app.py
# Reads everything through engine_api. Refreshes every 1.5 s. New alerts pop up and red alerts flash.
# The control panel injects live faults, resets the demo and holds the Talk button for the voice loop.

from __future__ import annotations

import html
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import altair as alt
import pandas as pd
import streamlit as st

from engine import engine_api as api

st.set_page_config(page_title="Bento · Crew health", page_icon="🛰", layout="wide", initial_sidebar_state="collapsed")

CYAN, GREEN, AMBER, RED, DIM = "#62b0d9", "#3fb68b", "#e3a63b", "#e5534b", "#8b96a5"
VIOLET = "#b48ead"  # second chart series
LEVEL_COLOR = {"green": GREEN, "amber": AMBER, "red": RED}
METRIC_NAMES = {"resting_heart_rate": "Resting HR", "sleep": "Sleep", "spo2": "SpO₂",
                "o2_consumption_rest": "O₂ use at rest", "exercise": "Exercise"}
UNITS = {"bpm": "bpm", "hours": "h", "%": "%", "mL/min": "mL/min", "minutes/day": "min"}
POPUP_SECONDS = 9

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root {{ --cyan:{CYAN}; --green:{GREEN}; --amber:{AMBER}; --red:{RED}; --dim:{DIM};
         --panel:#161c24; --line:#252e3a; --text:#d5dce5;
         --sans:'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
         --mono:'IBM Plex Mono', ui-monospace, 'SFMono-Regular', Menlo, monospace; }}
.stApp {{ background: linear-gradient(180deg, #121821 0%, #0e1218 320px); color: var(--text); }}
header[data-testid="stHeader"], #MainMenu, footer {{ visibility: hidden; height: 0; }}
.block-container {{ padding-top: 0.8rem; padding-bottom: 0.5rem; max-width: 100%; }}
* {{ font-family: var(--sans); }}
.panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; }}
.ptitle {{ font-size: 12px; font-weight: 600; letter-spacing: .06em; color: var(--text); text-transform: uppercase;
           margin-bottom: 8px; display:flex; justify-content:space-between; }}
.ptitle span:last-child {{ color: var(--dim); font-weight: 400; text-transform: none; letter-spacing: 0; }}
.topbar {{ display:flex; align-items:center; justify-content:space-between; padding: 10px 4px 14px; margin-bottom: 10px;
           border-bottom: 1px solid var(--line); }}
.brand {{ font-size: 24px; font-weight: 600; color:#fff; letter-spacing: -.01em; }}
.brand span {{ color: var(--dim); font-weight: 400; }}
.sub {{ font-size: 12px; color: var(--dim); }}
.clock {{ font-family: var(--mono); font-size: 20px; color:#fff; text-align:center; }}
.clock small {{ display:block; font-family: var(--sans); font-size: 11px; color: var(--dim); letter-spacing: .06em; text-transform: uppercase; }}
.pill {{ display:inline-flex; align-items:center; gap:9px; padding: 6px 14px; border-radius: 999px;
         border: 1px solid currentColor; font-size: 13px; font-weight: 500; }}
.pill b {{ color: var(--text); font-weight: 500; }}
.dot {{ width:9px; height:9px; border-radius:50%; background: currentColor; }}
.pulse {{ animation: pulse 1.2s ease-in-out infinite; }}
@keyframes pulse {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.3; }} }}
.bars {{ display:inline-flex; gap:2px; align-items:flex-end; height:12px; }}
.bars i {{ width:3px; background: currentColor; border-radius: 1px; animation: eq .8s ease-in-out infinite; }}
.bars i:nth-child(2) {{ animation-delay:.15s }} .bars i:nth-child(3) {{ animation-delay:.3s }} .bars i:nth-child(4) {{ animation-delay:.45s }}
@keyframes eq {{ 0%,100% {{ height:3px }} 50% {{ height:12px }} }}
.banner {{ border-radius: 8px; padding: 12px 16px; margin-bottom: 10px; font-size: 14px; font-weight: 600;
           display:flex; gap:12px; align-items:center; }}
.banner .msg {{ font-weight: 400; font-size: 15px; color:#fff; }}
.b-red {{ background: rgba(229,83,75,.16); border: 1px solid var(--red); color: var(--red); animation: alarm 1.4s ease-in-out infinite; }}
.b-amber {{ background: rgba(227,166,59,.10); border: 1px solid rgba(227,166,59,.6); color: var(--amber); }}
.b-green {{ background: rgba(63,182,139,.07); border: 1px solid rgba(63,182,139,.35); color: var(--green); }}
@keyframes alarm {{ 0%,100% {{ background: rgba(229,83,75,.30); }} 50% {{ background: rgba(229,83,75,.08); }} }}
.red-edge {{ position: fixed; inset: 0; pointer-events: none; z-index: 9990; box-shadow: inset 0 0 0 3px rgba(229,83,75,.8);
             animation: edge 1.4s ease-in-out infinite alternate; }}
@keyframes edge {{ from {{ opacity:.2 }} to {{ opacity:1 }} }}
.popups {{ position: fixed; top: 86px; right: 22px; z-index: 9995; display:flex; flex-direction:column; gap:10px; width: 400px; }}
.popup {{ background: #1b222c; border: 1px solid var(--line); border-left: 4px solid; border-radius: 6px; padding: 12px 14px;
          box-shadow: 0 8px 28px rgba(0,0,0,.45); animation: slidein .3s ease-out; }}
.popup .k {{ font-size: 12px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; }}
.popup .t {{ color:#fff; font-size: 14px; margin-top: 5px; }}
.popup.red {{ border-left-color: var(--red); }}
.popup.amber {{ border-left-color: var(--amber); }}
@keyframes slidein {{ from {{ transform: translateX(24px); opacity:0 }} to {{ transform:none; opacity:1 }} }}
.crewhead {{ display:flex; justify-content:space-between; align-items:baseline; margin-bottom: 10px; }}
.crewname {{ font-size: 17px; font-weight: 600; color:#fff; }}
.role {{ color: var(--dim); font-size: 13px; }}
.chip {{ font-size: 11px; font-weight: 600; letter-spacing: .06em; padding: 2px 9px; border-radius: 4px; border:1px solid currentColor; }}
.tiles {{ display:grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }}
.tile {{ background: #1a212b; border:1px solid var(--line); border-top: 2px solid; border-radius: 6px; padding: 8px 10px; }}
.tile .n {{ font-size: 11px; color: var(--dim); }}
.tile .v {{ font-family: var(--mono); font-size: 22px; font-weight: 500; color:#fff; margin: 3px 0 1px; }}
.tile .v small {{ font-family: var(--sans); font-size: 11px; font-weight: 400; color: var(--dim); margin-left: 3px; }}
.tile .d {{ font-family: var(--mono); font-size: 11px; }}
.tile.red {{ background: rgba(229,83,75,.10); animation: alarm 1.4s ease-in-out infinite; }}
.env {{ display:grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
.comms {{ font-size: 13px; line-height: 1.55; max-height: 300px; overflow-y: auto; }}
.comms .row {{ display:flex; gap:10px; padding: 4px 0; border-bottom: 1px solid rgba(139,150,165,.10); }}
.comms .ts {{ font-family: var(--mono); font-size: 12px; color: var(--dim); min-width: 70px; padding-top: 1px; }}
.comms .who {{ min-width: 84px; font-size: 12px; font-weight: 600; padding-top: 1px; }}
.c-crew {{ color: var(--cyan); }} .c-bento {{ color: var(--text); }} .c-alert {{ color: var(--amber); }}
.c-emergency {{ color: var(--red); }} .c-briefing {{ color: #9fd3bd; }}
div[data-testid="stButton"] > button {{ width: 100%; background: #1a212b; color: var(--text);
   border: 1px solid #2f3946; border-radius: 6px; font-size: 13px; font-weight: 500; padding: 9px 6px; transition: background .15s, border-color .15s; }}
div[data-testid="stButton"] > button:hover {{ background: #222b37; border-color: #45515f; color:#fff; }}
div[data-testid="stButton"] > button:disabled {{ background: transparent; color: var(--dim); border-color: var(--line); opacity: .7; }}
.stButton button p {{ font-weight: inherit; font-size: inherit; }}
.st-key-talk button {{ font-size: 16px !important; font-weight: 600 !important; padding: 16px 6px !important;
   background: rgba(63,182,139,.14) !important; color: #e8f6f0 !important; border: 1px solid var(--green) !important; }}
.st-key-talk button:hover {{ background: rgba(63,182,139,.24) !important; }}
.st-key-talk button:disabled {{ opacity: .4 !important; }}
.st-key-stop button {{ font-size: 16px !important; font-weight: 600 !important; padding: 16px 6px !important;
   background: rgba(229,83,75,.22) !important; color: #fff !important; border: 1px solid var(--red) !important;
   animation: alarm 1.4s ease-in-out infinite; }}
.st-key-f_surprise button {{ border-style: dashed !important; }}
.st-key-reset button, .st-key-test_em button {{ color: var(--dim) !important; background: transparent !important; }}
</style>
""", unsafe_allow_html=True)


def ok(res, default=None):
    return default if (res is None or (isinstance(res, dict) and "error" in res)) else res


def worst(levels):
    return "red" if "red" in levels else "amber" if "amber" in levels else "green"


def chart_vitals(crew_id: str):
    hr = ok(api.get_series(crew_id, "resting_heart_rate", 48), {"points": []})["points"]
    sp = ok(api.get_series(crew_id, "spo2", 48), {"points": []})["points"]
    df = pd.DataFrame([{"h": p["hours"], "v": p["value"], "s": "Resting HR (bpm)"} for p in hr] +
                      [{"h": p["hours"], "v": p["value"], "s": "SpO₂ (%)"} for p in sp])
    if df.empty:
        return None
    base = alt.Chart(df).encode(x=alt.X("h:Q", title="hours before now", scale=alt.Scale(domain=[-48, 0])))
    hr_line = base.transform_filter(alt.datum.s == "Resting HR (bpm)").mark_line(color=CYAN, strokeWidth=1.75, interpolate="step-after").encode(
        y=alt.Y("v:Q", title="HR bpm", scale=alt.Scale(zero=False)))
    sp_line = base.transform_filter(alt.datum.s == "SpO₂ (%)").mark_line(color=VIOLET, strokeWidth=1.75, interpolate="step-after").encode(
        y=alt.Y("v:Q", title="SpO₂ %", scale=alt.Scale(domain=[85, 100])))
    return style(alt.layer(hr_line, sp_line).resolve_scale(y="independent").properties(height=120))


def chart_co2():
    co2 = ok(api.get_co2_series(24), {"points": [], "limit_mmhg": 3.0})
    df = pd.DataFrame([{"h": p["hours"], "v": p["value"]} for p in co2["points"]])
    if df.empty:
        return None
    line = alt.Chart(df).mark_area(line={"color": AMBER}, color=alt.Gradient(
        gradient="linear", stops=[alt.GradientStop(color="rgba(227,166,59,.25)", offset=0),
                                  alt.GradientStop(color="rgba(227,166,59,0)", offset=1)], x1=1, x2=1, y1=0, y2=1),
        interpolate="step-after").encode(x=alt.X("h:Q", title="hours before now", scale=alt.Scale(domain=[-24, 0])),
                                         y=alt.Y("v:Q", title="CO₂ mmHg", scale=alt.Scale(domain=[0, 6])))
    rule = alt.Chart(pd.DataFrame({"y": [co2["limit_mmhg"]]})).mark_rule(color=RED, strokeDash=[6, 4]).encode(y="y:Q")
    label = alt.Chart(pd.DataFrame({"y": [co2["limit_mmhg"]], "t": ["NASA limit 3 mmHg"]})).mark_text(
        color=RED, align="left", dx=4, dy=-7, fontSize=10).encode(y="y:Q", x=alt.value(4), text="t:N")
    return style(alt.layer(line, rule, label).properties(height=140))


def show_chart(chart):
    # width="stretch" on newer Streamlit, use_container_width on older versions
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


def style(chart):
    return chart.configure(background="transparent").configure_view(stroke=None).configure_axis(
        labelColor=DIM, titleColor=DIM, gridColor="rgba(139,150,165,.10)", domainColor="rgba(139,150,165,.25)",
        labelFont="IBM Plex Mono", titleFont="IBM Plex Sans", titleFontSize=10, labelFontSize=10)


# ---------------------------------------------------------------- control actions (run before the refresh)
def act_talk():
    api.request_talk("start")


def act_stop():
    api.request_talk("stop")


def act_fault(kind):
    api.inject_fault(kind)


def act_reset():
    api.reset_demo()
    st.session_state.pop("seen_alerts", None)


def act_test_emergency():
    api.raise_emergency("alex", "test alarm from the control panel", "test", "general")


@st.fragment(run_every=1.5)
def live():
    env = ok(api.get_environment(), {})
    alerts = ok(api.get_alerts(), {"alerts": []})["alerts"]
    status = ok(api.get_status(), {"state": "offline", "online": False})
    day, clock = env.get("mission_day", 0), env.get("time", "--:--")

    # pop-ups for alerts seen for the first time (existing ones at page load are not popped)
    now = time.time()
    keys = {(a["crew_id"], a["code"], a["alert_id"].split("-")[0]): a for a in alerts}
    seen = st.session_state.setdefault("seen_alerts", {k: 0.0 for k in keys})
    for k in keys:
        seen.setdefault(k, now)
    for k in [k for k in seen if k not in keys]:
        del seen[k]
    fresh, grouped = [], set()
    for k, first in seen.items():
        a = keys[k]
        if now - first < POPUP_SECONDS and (a["code"], a["message"]) not in grouped:
            grouped.add((a["code"], a["message"]))
            crews = sorted({x["crew_id"] for x in alerts if x["code"] == a["code"] and x["message"] == a["message"]})
            fresh.append((a, "all crew" if len(crews) > 1 else a["crew_id"].capitalize()))
    red_active = any(a["level"] == "red" for a in alerts)

    # top bar
    state = status["state"] if status.get("online") else "offline"
    s_color = {"ready": GREEN, "listening": RED, "thinking": AMBER, "speaking": CYAN}.get(state, DIM)
    s_icon = ("<span class='bars'><i></i><i></i><i></i><i></i></span>" if state == "speaking"
              else f"<span class='dot {'pulse' if state in ('listening', 'thinking') else ''}'></span>")
    st.markdown(f"""
    <div class='topbar'>
      <div><div class='brand'>Bento <span>· Crew health</span></div>
           <div class='sub'>On-board assistant · runs locally, no link to Earth needed · Mars transit</div></div>
      <div class='clock'><small>Mission day</small>{day:03d} · {clock}</div>
      <div style='text-align:right'><span class='pill' style='color:{s_color}'>{s_icon} <b>Bento {state}</b></span>
           <div class='sub' style='margin-top:6px'>One-way delay to Earth: 3–22 min</div></div>
    </div>""", unsafe_allow_html=True)

    # alert banner + flashing edge + pop-ups
    top = sorted(alerts, key=lambda a: {"red": 0, "amber": 1}.get(a["level"], 2))
    if top and top[0]["level"] == "red":
        a = top[0]
        st.markdown(f"<div class='banner b-red'>Priority alert <span class='msg'>{html.escape(a['message'])}</span></div>",
                    unsafe_allow_html=True)
    elif top:
        n = len({a['code'] for a in top})
        st.markdown(f"<div class='banner b-amber'>{n} active alert{'s' if n != 1 else ''} "
                    f"<span class='msg'>{html.escape(' · '.join(sorted({a['message'] for a in top})[:3]))}</span></div>",
                    unsafe_allow_html=True)
    else:
        st.markdown("<div class='banner b-green'>All clear: no active alerts</div>", unsafe_allow_html=True)
    if red_active:
        st.markdown("<div class='red-edge'></div>", unsafe_allow_html=True)
    if fresh:
        cards = "".join(f"<div class='popup {a['level']}'><div class='k' style='color:{LEVEL_COLOR.get(a['level'], CYAN)}'>"
                        f"{'Priority alert' if a['level'] == 'red' else 'New alert'} · {who}</div>"
                        f"<div class='t'>{html.escape(a['message'])}</div></div>" for a, who in fresh)
        st.markdown(f"<div class='popups'>{cards}</div>", unsafe_allow_html=True)

    # crew + environment
    left, right = st.columns([2.3, 1])
    with left:
        cols = st.columns(2)
        for col, crew_id in zip(cols, ("alex", "sam")):
            vit = ok(api.get_vitals(crew_id), {"metrics": []})
            prof = ok(api.get_crew_profile(crew_id), {})
            crew_alerts = [a for a in alerts if a["crew_id"] == crew_id]
            lvl = worst([m["status"] for m in vit["metrics"]] + [a["level"] for a in crew_alerts])
            tiles = ""
            for m in vit["metrics"]:
                c = LEVEL_COLOR.get(m["status"], DIM)
                arrow = "▲" if m["change"] > 0 else "▼" if m["change"] < 0 else "■"
                tiles += (f"<div class='tile {m['status'] if m['status'] == 'red' else ''}' style='border-top-color:{c}'>"
                          f"<div class='n'>{METRIC_NAMES.get(m['metric'], m['metric'])}</div>"
                          f"<div class='v'>{m['latest']:g}<small>{UNITS.get(m['unit'], m['unit'])}</small></div>"
                          f"<div class='d' style='color:{c}'>{arrow} {m['change_pct']:+d}% · base {m['baseline']:g}</div></div>")
            with col:
                st.markdown(f"""<div class='panel'><div class='crewhead'>
                    <div><span class='crewname'>{html.escape(prof.get('name', crew_id))}</span>
                    <span class='role'> · {html.escape(prof.get('role', '')).capitalize()}</span></div>
                    <span class='chip' style='color:{LEVEL_COLOR[lvl]}'>{lvl.upper()}</span></div>
                    <div class='tiles'>{tiles}</div></div>""", unsafe_allow_html=True)
                ch = chart_vitals(crew_id)
                if ch is not None:
                    show_chart(ch)
    with right:
        rad, cab = env.get("radiation", {}), env.get("cabin", {})
        rc, cc = LEVEL_COLOR.get(rad.get("status"), DIM), LEVEL_COLOR.get(cab.get("status"), DIM)
        st.markdown(f"""<div class='panel'><div class='ptitle'><span>Environment</span><span>Cabin and space weather</span></div>
          <div class='env'>
            <div class='tile {'red' if rad.get('status') == 'red' else ''}' style='border-top-color:{rc}'><div class='n'>Dose rate</div>
                 <div class='v'>{rad.get('dose_rate_msv_per_day', 0):g}<small>mSv/day</small></div></div>
            <div class='tile' style='border-top-color:{CYAN}'><div class='n'>Mission dose</div>
                 <div class='v'>{rad.get('mission_dose_msv', 0):g}<small>mSv</small></div></div>
            <div class='tile {'red' if cab.get('status') == 'red' else ''}' style='border-top-color:{cc}'><div class='n'>Cabin CO₂</div>
                 <div class='v'>{cab.get('co2_mmhg', 0):g}<small>mmHg</small></div></div>
            <div class='tile' style='border-top-color:{GREEN}'><div class='n'>Cabin O₂ · temp</div>
                 <div class='v'>{cab.get('o2_pct', 0)}<small>%</small> {cab.get('temp_c', 0)}<small>°C</small></div></div>
          </div></div>""", unsafe_allow_html=True)
        ch = chart_co2()
        if ch is not None:
            show_chart(ch)

    # comms log + control panel
    lc, rc_ = st.columns([1.7, 1])
    with lc:
        lines = ok(api.get_conversation(14), {"lines": []})["lines"]
        rows = ""
        for l in lines:
            kind = l["kind"] if l["speaker"] == "bento" and l["kind"] in ("alert", "emergency", "briefing") else l["speaker"]
            who = (l["crew_id"] or "crew").capitalize() if l["speaker"] == "crew" else {
                "alert": "Bento · alert", "emergency": "Bento · SOS", "briefing": "Bento · brief"}.get(kind, "Bento")
            rows += (f"<div class='row'><span class='ts'>{l['mission_day'] or ''}·{l['time'] or ''}</span>"
                     f"<span class='who c-{kind}'>{who}</span><span class='c-{kind}'>{html.escape(l['text'])}</span></div>")
        st.markdown(f"<div class='panel'><div class='ptitle'><span>Comms log</span><span>Transcribed on board</span></div>"
                    f"<div class='comms'>{rows or '<span style=color:#8b96a5>Waiting for the crew…</span>'}</div></div>",
                    unsafe_allow_html=True)
    with rc_:
        st.markdown("<div class='ptitle' style='margin-top:4px'><span>Control panel</span><span>Demo controls</span></div>",
                    unsafe_allow_html=True)
        if state == "listening":
            st.button("Stop and send to Bento", key="stop", on_click=act_stop)
        else:
            st.button("Talk to Bento", key="talk", on_click=act_talk, disabled=not status.get("online"))
        active = set(ok(api.active_faults(), []) or [])
        st.markdown("<div class='sub' style='margin:10px 0 4px'>Inject a live fault</div>", unsafe_allow_html=True)
        f1, f2 = st.columns(2)
        faults = ok(api.list_faults(), []) or []
        for i, f in enumerate(faults):
            with (f1 if i % 2 == 0 else f2):
                st.button(f["label"], key=f"f_{f['fault']}", on_click=act_fault, args=(f["fault"],),
                          disabled=f["fault"] in active)
        with (f1 if len(faults) % 2 == 0 else f2):
            st.button("Surprise fault", key="f_surprise", on_click=act_fault, args=("surprise",),
                      disabled=len(active) >= len(faults))
        r1, r2 = st.columns(2)
        with r1:
            st.button("Reset demo", key="reset", on_click=act_reset)
        with r2:
            st.button("Test alarm", key="test_em", on_click=act_test_emergency)


live()
