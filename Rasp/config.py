# Rasp/config.py — Configuration for the Raspberry Pi wind turbine monitor

TURBINE_ID   = "RPI-001"
TURBINE_NAME = "Alpha-Pi"

TICK_SECONDS = 20           # Print + display cycle (seconds)

# ── Simulated drift base values ────────────────────────────────────────────────
BASE_RPM     = 85.0         # RPM when running, before drift
BASE_WIND_MS = 10.0         # Wind speed m/s when running, before drift

# ── Alert thresholds (mirrors parent project config.py) ───────────────────────
WARN_TEMP  = 70;  CRIT_TEMP  = 85    # bearing_temp_c  (°C)
WARN_VIBE  = 1.5; CRIT_VIBE  = 3.0   # vibration_g     (g)
WARN_RPM   = 180; CRIT_RPM   = 195   # rpm             (RPM)
WARN_WIND  = 22;  CRIT_WIND  = 25    # wind_speed_ms   (m/s)

# ── Propeller animation ────────────────────────────────────────────────────────
ANIM_FRAMES    = 12         # Rotation steps per full revolution (30° each)
ANIM_MIN_DELAY = 0.06       # Seconds per frame at maximum RPM
ANIM_MAX_DELAY = 0.45       # Seconds per frame at minimum RPM
ANIM_IDLE_DELAY = 0.80      # Seconds per frame when RPM = 0 (slow pulse)

# ── LED colours (R, G, B) ──────────────────────────────────────────────────────
COL_HUB        = (220, 220, 220)    # White  — central hub
COL_BLADE_RUN  = (  0, 200,  50)   # Green  — normal operation
COL_BLADE_WARN = (255, 140,   0)   # Orange — WARNING threshold
COL_BLADE_FAULT= (200,   0,   0)   # Red    — CRITICAL / FAULT
COL_BLADE_STOP = ( 50,  50,  50)   # Dark   — stopped / standby
COL_TEXT       = (  0, 180,  40)   # Green  — scrolling message text
