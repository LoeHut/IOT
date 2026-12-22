from collections import deque
import hashlib
import hmac
import json
import os
import threading
import time

import pandas as pd
import paho.mqtt.client as mqtt
import streamlit as st

st.set_page_config(
    page_title="Monitoring suhu dan kelembapan ESP32",
    page_icon=":material/wb_sunny:",
    layout="wide",
)

# Soft Coastal Neumorphism styling & motion (adapts to Light / Dark / System theme)
is_dark = st.context.theme.type == "dark"

if is_dark:
    css_card_bg = "linear-gradient(155deg, rgba(19, 30, 50, 0.96), rgba(14, 22, 38, 0.92))"
    css_card_border = "rgba(125, 211, 252, 0.16)"
    css_card_shadow = "10px 10px 26px rgba(0, 0, 0, 0.48), -4px -4px 14px rgba(56, 189, 248, 0.05)"
    css_card_shadow_hover = "12px 14px 32px rgba(0, 0, 0, 0.58), -4px -4px 18px rgba(56, 189, 248, 0.12)"
    css_kpi_temp_bg = "linear-gradient(155deg, #271E14, #1C1612)"
    css_kpi_hum_bg = "linear-gradient(155deg, #10243A, #0D1A2B)"
    css_kpi_avg_temp_bg = "linear-gradient(155deg, #172033, #111827)"
    css_kpi_avg_hum_bg = "linear-gradient(155deg, #102624, #0C1C1B)"
    css_btn_dl_bg = "#1E3A5F"
    css_btn_dl_color = "#E0F2FE"
    css_btn_logout_bg = "#162238"
    css_btn_logout_color = "#E2E8F0"
    css_hero_bg = (
        "radial-gradient(circle at 82% 24%, rgba(245, 185, 66, 0.34) 0%, transparent 38%),"
        "radial-gradient(circle at 22% 18%, rgba(56, 189, 248, 0.28) 0%, transparent 36%),"
        "linear-gradient(135deg, #0D253F 0%, #153E66 55%, #1E5485 100%)"
    )
    css_weather_bg = (
        "radial-gradient(circle at 80% 18%, rgba(251, 191, 36, 0.55) 0%, transparent 50%),"
        "linear-gradient(145deg, #153B61 0%, #1E588C 65%, #2B7AB8 100%)"
    )
    css_frame_border = "rgba(125, 211, 252, 0.22)"
    gauge_track = "#24344E"
    gauge_tick = "#64748B"
    gauge_text = "#F1F5F9"
    gauge_sub = "#94A3B8"
    temp_color_hex = "#F59E0B"
    hum_color_hex = "#38BDF8"
else:
    css_card_bg = "#FAF8F4"
    css_card_border = "#FFFFFF"
    css_card_shadow = "10px 10px 26px rgba(163, 152, 134, 0.22), -8px -8px 20px rgba(255, 255, 255, 0.92)"
    css_card_shadow_hover = "12px 14px 30px rgba(163, 152, 134, 0.28), -8px -8px 22px rgba(255, 255, 255, 0.98)"
    css_kpi_temp_bg = "linear-gradient(155deg, #FFFBF2, #FFF3DC)"
    css_kpi_hum_bg = "linear-gradient(155deg, #F5FAFF, #E3F0FB)"
    css_kpi_avg_temp_bg = "linear-gradient(155deg, #FFFFFF, #F5F1EA)"
    css_kpi_avg_hum_bg = "linear-gradient(155deg, #F4FBF8, #E2F4EE)"
    css_btn_dl_bg = "#E3F0FB"
    css_btn_dl_color = "#1B4D7A"
    css_btn_logout_bg = "#FFFFFF"
    css_btn_logout_color = "#1B4D7A"
    css_hero_bg = (
        "radial-gradient(circle at 82% 24%, rgba(255, 232, 163, 0.95) 0%, rgba(255, 214, 122, 0.45) 18%, transparent 40%),"
        "radial-gradient(circle at 22% 18%, rgba(255, 255, 255, 0.38) 0%, transparent 32%),"
        "radial-gradient(circle at 58% 68%, rgba(92, 154, 210, 0.45) 0%, transparent 45%),"
        "linear-gradient(135deg, #1B4D7A 0%, #2B7AB8 52%, #68A8DB 100%)"
    )
    css_weather_bg = (
        "radial-gradient(circle at 80% 18%, rgba(255, 224, 130, 0.95) 0%, rgba(255, 210, 100, 0.35) 28%, transparent 56%),"
        "linear-gradient(145deg, #3584C4 0%, #6EB1E3 65%, #A5D2F2 100%)"
    )
    css_frame_border = "#FFFFFF"
    gauge_track = "#EFE9DE"
    gauge_tick = "#B8AEA0"
    gauge_text = "#1E293B"
    gauge_sub = "#64748B"
    temp_color_hex = "#E08E26"
    hum_color_hex = "#2B7AB8"

st.html(
    f"""
    <style>
    @keyframes fadeFloatUp {{
        0%   {{ opacity: 0; transform: translate3d(0, 14px, 0); }}
        100% {{ opacity: 1; transform: translate3d(0, 0, 0); }}
    }}
    @keyframes gentleBreeze {{
        0%, 100% {{ transform: translate3d(0, 0, 0); }}
        50%      {{ transform: translate3d(0, -4px, 0); }}
    }}

    .st-key-login_card,
    .st-key-sidebar_user,
    .st-key-sidebar_mqtt,
    .st-key-card_trend,
    .st-key-card_gauge,
    .st-key-card_table,
    .st-key-upcoming_card {{
        background: {css_card_bg} !important;
        border: 3px solid {css_card_border} !important;
        border-radius: 28px !important;
        box-shadow: {css_card_shadow} !important;
        transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
                    box-shadow 0.28s ease !important;
    }}

    .st-key-login_card {{
        animation: fadeFloatUp 0.55s cubic-bezier(0.22, 1, 0.36, 1) both !important;
    }}

    .st-key-kpi_temp,
    .st-key-kpi_hum,
    .st-key-kpi_avg_temp,
    .st-key-kpi_avg_hum {{
        border: 3px solid {css_card_border} !important;
        border-radius: 24px !important;
        box-shadow: {css_card_shadow} !important;
        animation: fadeFloatUp 0.52s cubic-bezier(0.22, 1, 0.36, 1) both !important;
        transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1),
                    box-shadow 0.25s ease !important;
    }}
    .st-key-kpi_temp     {{ animation-delay: 0.05s !important; background: {css_kpi_temp_bg} !important; }}
    .st-key-kpi_hum      {{ animation-delay: 0.11s !important; background: {css_kpi_hum_bg} !important; }}
    .st-key-kpi_avg_temp {{ animation-delay: 0.17s !important; background: {css_kpi_avg_temp_bg} !important; }}
    .st-key-kpi_avg_hum  {{ animation-delay: 0.23s !important; background: {css_kpi_avg_hum_bg} !important; }}

    .st-key-kpi_temp:hover,
    .st-key-kpi_hum:hover,
    .st-key-kpi_avg_temp:hover,
    .st-key-kpi_avg_hum:hover,
    .st-key-card_trend:hover,
    .st-key-card_gauge:hover,
    .st-key-card_table:hover,
    .st-key-upcoming_card:hover {{
        transform: translateY(-4px) !important;
        box-shadow: {css_card_shadow_hover} !important;
    }}

    .st-key-card_trend {{ animation: fadeFloatUp 0.58s cubic-bezier(0.22, 1, 0.36, 1) 0.16s both !important; }}
    .st-key-card_gauge {{ animation: fadeFloatUp 0.58s cubic-bezier(0.22, 1, 0.36, 1) 0.22s both !important; }}
    .st-key-card_table {{ animation: fadeFloatUp 0.58s cubic-bezier(0.22, 1, 0.36, 1) 0.28s both !important; }}

    .hero-coastal {{
        position: relative;
        overflow: hidden;
        border-radius: 34px;
        border: 4px solid {css_frame_border};
        padding: 32px 36px;
        min-height: 245px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        color: #FFFFFF;
        background: {css_hero_bg};
        box-shadow: {css_card_shadow};
        animation: fadeFloatUp 0.5s cubic-bezier(0.22, 1, 0.36, 1) both;
    }}
    .hero-coastal::after {{
        content: "";
        position: absolute;
        left: -10%;
        right: -10%;
        bottom: -24px;
        height: 82px;
        background: rgba(255, 255, 255, 0.14);
        border-radius: 50% 50% 0 0;
        animation: gentleBreeze 6s ease-in-out infinite;
    }}
    .hero-eyebrow {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: rgba(255, 255, 255, 0.88);
    }}
    .hero-title {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.35rem;
        font-weight: 700;
        line-height: 1.1;
        margin: 8px 0 6px 0;
        color: #FFFFFF;
        text-shadow: 0 2px 12px rgba(18, 53, 85, 0.32);
    }}
    .hero-subtitle {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.96rem;
        color: rgba(255, 255, 255, 0.92);
        max-width: 440px;
        margin: 0;
    }}
    .hero-pills {{
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 20px;
        position: relative;
        z-index: 1;
    }}
    .hero-pill {{
        background: rgba(15, 23, 42, 0.45);
        border: 1.5px solid rgba(255, 255, 255, 0.55);
        color: #FFFFFF;
        padding: 7px 16px;
        border-radius: 999px;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.82rem;
        font-weight: 600;
        backdrop-filter: blur(8px);
    }}

    .weather-card {{
        border-radius: 34px;
        border: 4px solid {css_frame_border};
        padding: 20px 22px;
        min-height: 152px;
        color: #FFFFFF;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        text-align: center;
        background: {css_weather_bg};
        box-shadow: {css_card_shadow};
        animation: fadeFloatUp 0.54s cubic-bezier(0.22, 1, 0.36, 1) 0.08s both;
        transition: transform 0.25s ease;
    }}
    .weather-card:hover {{ transform: translateY(-3px); }}
    .weather-temp {{
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.6rem;
        font-weight: 700;
        line-height: 1;
        color: #FFFFFF;
        text-shadow: 0 2px 10px rgba(27, 77, 122, 0.25);
    }}
    .weather-cond {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.92rem;
        font-weight: 600;
        margin-top: 6px;
        color: #FFFFFF;
    }}
    .weather-loc {{
        margin-top: 10px;
        background: rgba(255, 255, 255, 0.9);
        color: #1B4D7A;
        padding: 4px 12px;
        border-radius: 999px;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.75rem;
        font-weight: 700;
    }}

    .st-key-btn_login button,
    .st-key-btn_download button,
    .st-key-btn_logout button {{
        border-radius: 999px !important;
        font-weight: 600 !important;
        border: 2px solid {css_card_border} !important;
        box-shadow: {css_card_shadow} !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease !important;
    }}
    .st-key-btn_login button {{
        background: linear-gradient(135deg, #1B4D7A, #2B7AB8) !important;
        color: #FFFFFF !important;
    }}
    .st-key-btn_download button {{
        background: {css_btn_dl_bg} !important;
        color: {css_btn_dl_color} !important;
    }}
    .st-key-btn_logout button {{
        background: {css_btn_logout_bg} !important;
        color: {css_btn_logout_color} !important;
    }}
    .st-key-btn_login button:hover,
    .st-key-btn_download button:hover,
    .st-key-btn_logout button:hover {{
        transform: translateY(-2px) !important;
        box-shadow: {css_card_shadow_hover} !important;
    }}

    @media (prefers-reduced-motion: reduce) {{
        .hero-coastal,
        .hero-coastal::after,
        .weather-card,
        .st-key-login_card,
        .st-key-kpi_temp,
        .st-key-kpi_hum,
        .st-key-kpi_avg_temp,
        .st-key-kpi_avg_hum,
        .st-key-card_trend,
        .st-key-card_gauge,
        .st-key-card_table {{
            animation: none !important;
            transition: none !important;
        }}
    }}
    </style>
    """
)

CSV_FILE = "data_sensor.csv"
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC = "stream"
PBKDF2_ITERATIONS = 200_000

# Inisialisasi session state di satu tempat
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_info" not in st.session_state:
    st.session_state.user_info = None
if "chart_view" not in st.session_state:
    st.session_state.chart_view = "Gabungan"
if "refresh_interval" not in st.session_state:
    st.session_state.refresh_interval = 2


def verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    ).hex()
    return hmac.compare_digest(derived, expected_hash_hex)


def authenticate_user(username: str, password: str) -> dict | None:
    try:
        users = st.secrets["users"]
    except Exception:
        return None

    clean_user = username.strip().lower()
    if clean_user not in users:
        return None

    record = users[clean_user]
    if verify_password(password, record["salt"], record["password_hash"]):
        return {
            "username": clean_user,
            "name": record.get("name", clean_user),
            "role": record.get("role", "Viewer"),
        }
    return None


def logout() -> None:
    st.session_state.authenticated = False
    st.session_state.user_info = None
    st.rerun()


@st.cache_resource
def start_mqtt_buffer() -> tuple[deque, threading.Lock, dict]:
    """Menjalankan subscriber MQTT background agar dashboard bekerja di cloud maupun lokal."""
    buffer: deque = deque(maxlen=50)
    lock = threading.Lock()
    state = {"connected": False, "last_error": ""}

    # Seed awal dari CSV lokal jika ada (berguna saat dijalankan di komputer lokal)
    if os.path.exists(CSV_FILE):
        try:
            seed_df = pd.read_csv(CSV_FILE)
            if not seed_df.empty and {"time", "temperature", "humidity"}.issubset(seed_df.columns):
                seed_df["temperature"] = pd.to_numeric(seed_df["temperature"], errors="coerce")
                seed_df["humidity"] = pd.to_numeric(seed_df["humidity"], errors="coerce")
                for row in seed_df.dropna(subset=["time", "temperature", "humidity"]).tail(50).itertuples():
                    buffer.append(
                        {
                            "time": str(row.time),
                            "temperature": round(float(row.temperature), 2),
                            "humidity": round(float(row.humidity), 2),
                        }
                    )
        except Exception:
            pass

    def on_connect(client, userdata, flags, rc, properties=None):
        state["connected"] = True
        state["last_error"] = ""
        client.subscribe(MQTT_TOPIC, qos=1)

    def on_disconnect(client, userdata, disconnect_flags, rc, properties=None):
        state["connected"] = False

    def on_message(client, userdata, msg):
        try:
            raw = msg.payload.decode("utf-8", errors="ignore").strip()
            data = json.loads(raw)
            if "temperature" not in data or "humidity" not in data:
                return
            rec = {
                "time": time.strftime("%H:%M:%S"),
                "temperature": round(float(data["temperature"]), 2),
                "humidity": round(float(data["humidity"]), 2),
            }
            with lock:
                buffer.append(rec)
        except Exception:
            pass

    def worker():
        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=f"st_cloud_{int(time.time())}_{os.getpid()}",
            )
        except AttributeError:
            client = mqtt.Client(client_id=f"st_cloud_{int(time.time())}_{os.getpid()}")

        client.reconnect_delay_set(min_delay=1, max_delay=15)
        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message

        while True:
            try:
                client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
                client.loop_forever()
            except Exception as exc:
                state["connected"] = False
                state["last_error"] = str(exc)
                time.sleep(5)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return buffer, lock, state


mqtt_buffer, mqtt_lock, mqtt_state = start_mqtt_buffer()


def load_data() -> pd.DataFrame:
    with mqtt_lock:
        rows = list(mqtt_buffer)

    if rows:
        return pd.DataFrame(rows)

    if not os.path.exists(CSV_FILE):
        return pd.DataFrame(columns=["time", "temperature", "humidity"])
    try:
        df = pd.read_csv(CSV_FILE)
        if df.empty or not {"time", "temperature", "humidity"}.issubset(df.columns):
            return pd.DataFrame(columns=["time", "temperature", "humidity"])
        df = df.copy()
        df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
        df["humidity"] = pd.to_numeric(df["humidity"], errors="coerce")
        return (
            df.dropna(subset=["time", "temperature", "humidity"])
            .tail(50)
            .reset_index(drop=True)
        )
    except Exception:
        return pd.DataFrame(columns=["time", "temperature", "humidity"])


def get_temp_status(temp: float) -> tuple[str, str, str]:
    if temp < 20:
        return "Sejuk", "blue", ":material/ac_unit:"
    if temp <= 30:
        return "Normal", "green", ":material/wb_sunny:"
    if temp <= 35:
        return "Hangat", "orange", ":material/warning:"
    return "Panas", "red", ":material/local_fire_department:"


def get_humidity_status(hum: float) -> tuple[str, str, str]:
    if hum < 40:
        return "Kering", "orange", ":material/water_drop:"
    if hum <= 70:
        return "Ideal", "green", ":material/check_circle:"
    return "Lembap tinggi", "blue", ":material/humidity_high:"


# ---------------------------------------------------------------------------
# Halaman login
# ---------------------------------------------------------------------------
if not st.session_state.authenticated:
    _, center, _ = st.columns([1.15, 1.5, 1.15])
    with center:
        st.space("large")
        with st.container(key="login_card"):
            with st.card(
                "Selamat datang kembali",
                icon=":material/wb_sunny:",
                caption="Monitoring suhu & kelembapan · ESP32 + DHT22",
                border=False,
            ):
                has_secrets = False
                try:
                    has_secrets = "users" in st.secrets and len(st.secrets["users"]) > 0
                except Exception:
                    has_secrets = False

                if not has_secrets:
                    st.error(
                        "Konfigurasi pengguna tidak ditemukan di `.streamlit/secrets.toml`.",
                        title="Secrets belum tersedia",
                        icon=":material/error:",
                    )
                    st.stop()

                with st.form("login_form", border=False):
                    username = st.text_input(
                        "Nama pengguna",
                        placeholder="Contoh: admin",
                        icon=":material/person:",
                        autocomplete="username",
                    )
                    password = st.text_input(
                        "Kata sandi",
                        type="password",
                        placeholder="Masukkan kata sandi",
                        icon=":material/key:",
                        autocomplete="current-password",
                    )
                    with st.container(key="btn_login"):
                        submitted = st.form_submit_button(
                            "Masuk ke dashboard",
                            type="primary",
                            icon=":material/arrow_forward:",
                            width="stretch",
                        )

                if submitted:
                    user = authenticate_user(username, password)
                    if user:
                        st.session_state.authenticated = True
                        st.session_state.user_info = user
                        st.rerun()
                    else:
                        st.error(
                            "Nama pengguna atau kata sandi tidak sesuai. Silakan coba lagi.",
                            icon=":material/error:",
                        )

                st.caption("Autentikasi lokal terenkripsi via `.streamlit/secrets.toml`.")
    st.stop()


# ---------------------------------------------------------------------------
# Sidebar (gaya panel pill lembut seperti referensi)
# ---------------------------------------------------------------------------
user = st.session_state.user_info
with st.sidebar:
    st.markdown("### :material/waves: Aura IoT")
    st.caption("Panel navigasi & konfigurasi sensor")

    with st.container(border=True, key="sidebar_user"):
        st.caption("Pengguna aktif")
        st.markdown(f"**{user['name']}**")
        st.caption(f"@{user['username']}")
        st.badge(user["role"], icon=":material/verified_user:", color="blue")

    st.space("small")

    with st.container(border=True, key="sidebar_mqtt"):
        st.caption("Broker MQTT")
        st.code(f"{MQTT_BROKER}:{MQTT_PORT}", language=None)
        st.caption("Topik")
        st.code(MQTT_TOPIC, language=None)
        if mqtt_state["connected"]:
            st.badge("Terhubung ke broker", icon=":material/cloud_done:", color="green")
        else:
            st.badge("Menyambungkan...", icon=":material/cloud_sync:", color="orange")

    st.space("small")

    refresh_interval = st.segmented_control(
        "Interval pembaruan (detik)",
        options=[2, 5, 10],
        default=st.session_state.refresh_interval,
        format_func=lambda s: f"{s} dtk",
        required=True,
        key="refresh_interval",
    )

    st.space("small")
    with st.container(key="btn_logout"):
        st.button(
            "Keluar",
            icon=":material/logout:",
            width="stretch",
            on_click=logout,
        )


# ---------------------------------------------------------------------------
# Header utama (mengikuti "Hello, Explorer")
# ---------------------------------------------------------------------------
with st.container(horizontal=True, vertical_alignment="center"):
    st.title(f"Halo, {user['name']}", anchor=False)
    st.badge("Live stream", icon=":material/wifi:", color="green")

st.caption("Pantau suhu dan kelembapan ruangan Anda secara real-time dengan ESP32 & DHT22.")


# ---------------------------------------------------------------------------
# Konten dashboard auto-refresh
# ---------------------------------------------------------------------------
@st.fragment(run_every=refresh_interval)
def render_dashboard():
    df = load_data()
    now_clock = time.strftime("%H:%M:%S")

    if df.empty:
        st.info(
            "Menunggu data sensor terbaru masuk ke `data_sensor.csv`. "
            "Pastikan `mqtt_subscriber.py` sedang berjalan dan ESP32 sudah publish data.",
            title="Belum ada data sensor",
            icon=":material/hourglass_empty:",
        )
        st.caption(f"Terakhir diperiksa pukul **{now_clock}**")
        return

    latest = df.iloc[-1]
    prev_temp = float(df.iloc[-2]["temperature"]) if len(df) > 1 else float(latest["temperature"])
    prev_hum = float(df.iloc[-2]["humidity"]) if len(df) > 1 else float(latest["humidity"])

    curr_temp = float(latest["temperature"])
    curr_hum = float(latest["humidity"])
    temp_delta = round(curr_temp - prev_temp, 2)
    hum_delta = round(curr_hum - prev_hum, 2)

    avg_temp = float(df["temperature"].mean())
    min_temp = float(df["temperature"].min())
    max_temp = float(df["temperature"].max())
    avg_hum = float(df["humidity"].mean())

    temp_label, temp_color, temp_icon = get_temp_status(curr_temp)
    hum_label, hum_color, hum_icon = get_humidity_status(curr_hum)

    # -----------------------------------------------------------------------
    # Hero row: Featured Banner (kiri) + Weather Card & Info Ringkas (kanan)
    # -----------------------------------------------------------------------
    hero_col, side_col = st.columns([2.25, 1], gap="medium")

    with hero_col:
        st.html(
            f"""
            <div class="hero-coastal">
                <div>
                    <div class="hero-eyebrow">TELEMETRI UNGGULAN &middot; MQTT STREAM</div>
                    <div class="hero-title">Ruangan {temp_label}</div>
                    <p class="hero-subtitle">
                        Pembacaan terkini dari sensor DHT22 menunjukkan suhu {curr_temp:.2f}&deg;C
                        dengan tingkat kelembapan {curr_hum:.2f}% ({hum_label.lower()}).
                    </p>
                </div>
                <div class="hero-pills">
                    <span class="hero-pill">Update: {latest['time']}</span>
                    <span class="hero-pill">{len(df)} sampel aktif</span>
                    <span class="hero-pill">Dicek: {now_clock}</span>
                </div>
            </div>
            """
        )

    with side_col:
        st.html(
            f"""
            <div class="weather-card">
                <div class="weather-temp">{curr_temp:.1f}&deg;</div>
                <div class="weather-cond">{temp_label} &middot; RH {curr_hum:.0f}%</div>
                <div class="weather-loc">ESP32 &middot; DHT22</div>
            </div>
            """
        )
        st.space("xsmall")
        with st.container(border=True, key="upcoming_card"):
            st.caption("Ringkasan rentang suhu")
            st.markdown(f"**{min_temp:.1f} °C – {max_temp:.1f} °C**")
            with st.container(horizontal=True):
                st.badge(temp_label, icon=temp_icon, color=temp_color)
                st.badge(hum_label, icon=hum_icon, color=hum_color)

    st.space("small")

    # -----------------------------------------------------------------------
    # 4 Kartu KPI lembut (mengikuti grid 4 kartu "Popular Destinations")
    # -----------------------------------------------------------------------
    st.subheader("Ringkasan telemetri", anchor=False)
    temp_spark = df["temperature"].tail(20).tolist()
    hum_spark = df["humidity"].tail(20).tolist()

    k1, k2, k3, k4 = st.columns(4, gap="medium")
    with k1.container(border=True, key="kpi_temp", height="stretch"):
        st.metric(
            "Suhu terkini",
            f"{curr_temp:.2f} °C",
            delta=f"{temp_delta:+.2f} °C",
            delta_color="inverse" if temp_delta > 0 else "normal",
            delta_description="vs sampel sebelumnya",
            chart_data=temp_spark,
            chart_type="area",
        )
    with k2.container(border=True, key="kpi_hum", height="stretch"):
        st.metric(
            "Kelembapan terkini",
            f"{curr_hum:.2f} %",
            delta=f"{hum_delta:+.2f} %",
            delta_description="vs sampel sebelumnya",
            chart_data=hum_spark,
            chart_type="area",
        )
    with k3.container(border=True, key="kpi_avg_temp", height="stretch"):
        st.metric(
            "Rata-rata suhu",
            f"{avg_temp:.2f} °C",
            delta=f"{curr_temp - avg_temp:+.2f} °C",
            delta_description=f"min {min_temp:.1f} / maks {max_temp:.1f}",
        )
    with k4.container(border=True, key="kpi_avg_hum", height="stretch"):
        st.metric(
            "Rata-rata kelembapan",
            f"{avg_hum:.2f} %",
            delta=f"{curr_hum - avg_hum:+.2f} %",
            delta_description=f"{len(df)} sampel aktif",
        )

    st.space("small")

    # -----------------------------------------------------------------------
    # Grafik ECharts (kiri) + Dua Gauge lembut (kanan)
    # -----------------------------------------------------------------------
    chart_col, gauge_col = st.columns([2.2, 1], gap="medium")

    temp_area_gradient = {
        "type": "linear",
        "x": 0, "y": 0, "x2": 0, "y2": 1,
        "colorStops": [
            {"offset": 0, "color": "rgba(224, 142, 38, 0.34)"},
            {"offset": 1, "color": "rgba(224, 142, 38, 0.02)"},
        ],
    }
    hum_area_gradient = {
        "type": "linear",
        "x": 0, "y": 0, "x2": 0, "y2": 1,
        "colorStops": [
            {"offset": 0, "color": "rgba(43, 122, 184, 0.32)"},
            {"offset": 1, "color": "rgba(43, 122, 184, 0.02)"},
        ],
    }

    with chart_col.container(key="card_trend", height="stretch"):
        with st.card(
            "Tren suhu dan kelembapan",
            icon=":material/monitoring:",
            caption="50 sampel terakhir dari MQTT stream",
            border=False,
        ) as trend_card:
            view = trend_card.header_extras.segmented_control(
                "Tampilan grafik",
                options=["Gabungan", "Suhu", "Kelembapan"],
                default=st.session_state.chart_view,
                required=True,
                label_visibility="collapsed",
                key="chart_view",
            )

            series = []
            y_axes = []
            if view == "Gabungan":
                y_axes = [
                    {"type": "value", "name": "°C", "position": "left"},
                    {"type": "value", "name": "%", "position": "right", "min": 0, "max": 100},
                ]
                series = [
                    {
                        "type": "line",
                        "name": "Suhu (°C)",
                        "yAxisIndex": 0,
                        "smooth": True,
                        "showSymbol": False,
                        "lineStyle": {"width": 3, "color": "#E08E26"},
                        "itemStyle": {"color": "#E08E26"},
                        "encode": {"x": "time", "y": "temperature"},
                        "areaStyle": {"color": temp_area_gradient},
                    },
                    {
                        "type": "line",
                        "name": "Kelembapan (%)",
                        "yAxisIndex": 1,
                        "smooth": True,
                        "showSymbol": False,
                        "lineStyle": {"width": 3, "color": "#2B7AB8"},
                        "itemStyle": {"color": "#2B7AB8"},
                        "encode": {"x": "time", "y": "humidity"},
                        "areaStyle": {"color": hum_area_gradient},
                    },
                ]
            elif view == "Suhu":
                y_axes = [{"type": "value", "name": "°C"}]
                series = [
                    {
                        "type": "line",
                        "name": "Suhu (°C)",
                        "smooth": True,
                        "showSymbol": True,
                        "symbolSize": 7,
                        "lineStyle": {"width": 3, "color": "#E08E26"},
                        "itemStyle": {"color": "#E08E26"},
                        "encode": {"x": "time", "y": "temperature"},
                        "areaStyle": {"color": temp_area_gradient},
                        "markLine": {"data": [{"type": "average", "name": "Rata-rata"}]},
                    }
                ]
            else:
                y_axes = [{"type": "value", "name": "%", "min": 0, "max": 100}]
                series = [
                    {
                        "type": "line",
                        "name": "Kelembapan (%)",
                        "smooth": True,
                        "showSymbol": True,
                        "symbolSize": 7,
                        "lineStyle": {"width": 3, "color": "#2B7AB8"},
                        "itemStyle": {"color": "#2B7AB8"},
                        "encode": {"x": "time", "y": "humidity"},
                        "areaStyle": {"color": hum_area_gradient},
                        "markLine": {"data": [{"type": "average", "name": "Rata-rata"}]},
                    }
                ]

            chart_df = df[["time", "temperature", "humidity"]].copy()
            chart_df["time"] = chart_df["time"].astype(str)

            st.echarts_chart(
                {
                    "animationDuration": 750,
                    "animationEasing": "cubicOut",
                    "legend": {"top": 0},
                    "tooltip": {"trigger": "axis"},
                    "grid": {"left": 48, "right": 48, "top": 40, "bottom": 64},
                    "dataset": {"source": chart_df},
                    "xAxis": {"type": "category"},
                    "yAxis": y_axes,
                    "dataZoom": [
                        {"type": "inside"},
                        {"type": "slider", "height": 20, "bottom": 8},
                    ],
                    "series": series,
                },
                height=340,
                alt=(
                    f"Tren {view.lower()} 50 sampel terakhir; terbaru suhu "
                    f"{curr_temp:.2f} derajat Celsius dan kelembapan {curr_hum:.2f} persen"
                ),
            )

    with gauge_col.container(key="card_gauge", height="stretch"):
        with st.card(
            "Indikator terkini",
            icon=":material/speed:",
            caption="Pembacaan sensor paling baru",
            border=False,
        ):
            g_temp, g_hum = st.columns(2)
            with g_temp:
                st.echarts_chart(
                    {
                        "animationDuration": 900,
                        "animationEasing": "elasticOut",
                        "series": [
                            {
                                "type": "gauge",
                                "min": 0,
                                "max": 50,
                                "splitNumber": 5,
                                "progress": {
                                    "show": True,
                                    "width": 12,
                                    "roundCap": True,
                                    "itemStyle": {"color": temp_color_hex},
                                },
                                "axisLine": {
                                    "roundCap": True,
                                    "lineStyle": {"width": 12, "color": [[1, gauge_track]]},
                                },
                                "axisTick": {"show": False},
                                "splitLine": {"length": 6, "lineStyle": {"color": gauge_tick, "width": 1.5}},
                                "axisLabel": {"distance": 14, "fontSize": 9, "color": gauge_sub},
                                "pointer": {"itemStyle": {"color": temp_color_hex}},
                                "detail": {
                                    "valueAnimation": True,
                                    "fontSize": 18,
                                    "fontWeight": "bold",
                                    "color": gauge_text,
                                    "offsetCenter": [0, "65%"],
                                    "formatter": "{value} °C",
                                },
                                "title": {"offsetCenter": [0, "92%"], "fontSize": 11, "color": gauge_sub},
                                "data": [{"value": round(curr_temp, 1), "name": "Suhu"}],
                            }
                        ],
                    },
                    height=260,
                    alt=f"Suhu terkini {curr_temp:.1f} derajat Celsius pada skala 0 sampai 50",
                )
            with g_hum:
                st.echarts_chart(
                    {
                        "animationDuration": 900,
                        "animationEasing": "elasticOut",
                        "series": [
                            {
                                "type": "gauge",
                                "min": 0,
                                "max": 100,
                                "splitNumber": 5,
                                "progress": {
                                    "show": True,
                                    "width": 12,
                                    "roundCap": True,
                                    "itemStyle": {"color": hum_color_hex},
                                },
                                "axisLine": {
                                    "roundCap": True,
                                    "lineStyle": {"width": 12, "color": [[1, gauge_track]]},
                                },
                                "axisTick": {"show": False},
                                "splitLine": {"length": 6, "lineStyle": {"color": gauge_tick, "width": 1.5}},
                                "axisLabel": {"distance": 14, "fontSize": 9, "color": gauge_sub},
                                "pointer": {"itemStyle": {"color": hum_color_hex}},
                                "detail": {
                                    "valueAnimation": True,
                                    "fontSize": 18,
                                    "fontWeight": "bold",
                                    "color": gauge_text,
                                    "offsetCenter": [0, "65%"],
                                    "formatter": "{value} %",
                                },
                                "title": {"offsetCenter": [0, "92%"], "fontSize": 11, "color": gauge_sub},
                                "data": [{"value": round(curr_hum, 1), "name": "Kelembapan"}],
                            }
                        ],
                    },
                    height=260,
                    alt=f"Kelembapan terkini {curr_hum:.1f} persen pada skala 0 sampai 100",
                )

    st.space("small")

    # -----------------------------------------------------------------------
    # Tabel riwayat terbaru + tombol pill Unduh CSV
    # -----------------------------------------------------------------------
    with st.container(key="card_table"):
        with st.card(
            "Riwayat data terbaru",
            icon=":material/table_chart:",
            caption="10 pembacaan terakhir (terbaru di atas)",
            border=False,
        ) as table_card:
            csv_bytes = df.to_csv(index=False).encode("utf-8")
            with table_card.header_extras.container(key="btn_download"):
                st.download_button(
                    "Unduh CSV",
                    data=csv_bytes,
                    file_name="data_sensor.csv",
                    mime="text/csv",
                    icon=":material/download:",
                )

            st.dataframe(
                df.tail(10).iloc[::-1],
                hide_index=True,
                column_config={
                    "time": st.column_config.TextColumn("Waktu", width="small"),
                    "temperature": st.column_config.NumberColumn(
                        "Suhu (°C)",
                        format="%.2f °C",
                    ),
                    "humidity": st.column_config.NumberColumn(
                        "Kelembapan (%)",
                        format="%.2f %%",
                    ),
                },
                alt="Sepuluh data pembacaan suhu dan kelembapan terbaru dari sensor DHT22",
            )


render_dashboard()
