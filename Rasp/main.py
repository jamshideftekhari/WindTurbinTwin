# Rasp/main.py — WindCore IIoT · Raspberry Pi Edition
#
# Reads real sensors from the SenseHAT, blends with simulated turbine values,
# and every TICK_SECONDS:
#   1. Prints a formatted reading to the console
#   2. Scrolls key metrics on the 8×8 LED matrix
#   3. Updates the rotating propeller animation speed + colour
#
# Usage
# ─────
#   cd Rasp
#   python main.py
#
# Hardware
# ────────
#   Raspberry Pi (any model) + Sense HAT
#
# Dependency
# ──────────
#   pip install sense-hat        (usually pre-installed on Raspberry Pi OS)

import sys
import time
import signal

from sense_hat import SenseHat

import config
import sensor
import turbine
from propeller import PropellerAnimation


# ── Console output ────────────────────────────────────────────────────────────

_SEP = '─' * 62

_ALERT_BADGE = {
    'OK':       '  ok  ',
    'WARNING':  ' WARN ',
    'CRITICAL': ' CRIT!',
}


def _badge(level):
    return _ALERT_BADGE.get(level, '      ')


def print_reading(reading, tick):
    """Print a formatted turbine reading to stdout."""
    ts = reading['timestamp'][:19].replace('T', ' ')
    a  = reading['alerts']

    print()
    print(_SEP)
    print(f"  TICK #{tick:04d}  |  {ts} UTC")
    print(_SEP)
    print(f"  Turbine  : {reading['turbine_id']}  |  State: {reading['state']}")
    print(f"  LOTO     : {reading['loto_state']}")
    print()
    print(f"  {'Sensor':<18}  {'Value':>10}   {'Status'}")
    print(f"  {'─'*18}  {'─'*10}   {'─'*8}")
    print(f"  {'RPM':<18}  {reading['rpm']:>9.1f}    [{_badge(a['rpm'])}]")
    print(f"  {'Vibration':<18}  {reading['vibration_g']:>8.3f} g   [{_badge(a['vibration_g'])}]")
    print(f"  {'Bearing temp':<18}  {reading['bearing_temp_c']:>8.1f} °C  [{_badge(a['bearing_temp_c'])}]")
    print(f"  {'Wind speed':<18}  {reading['wind_speed_ms']:>8.1f} m/s [{_badge(a['wind_speed_ms'])}]")
    print(f"  {'Wind direction':<18}  {reading['wind_direction']:>9d} °")
    print()
    print(f"  ── SenseHAT physical readings ──────────────────────")
    print(f"  {'Ambient temp':<18}  {reading['ambient_temp_c']:>8.1f} °C  (CPU-corrected)")
    print(f"  {'Humidity':<18}  {reading['humidity_pct']:>9.1f} %")
    print(f"  {'Pressure':<18}  {reading['pressure_hpa']:>8.1f} hPa")
    print(_SEP)

    # Highlight any alerts
    for sensor_name, level in reading['alerts'].items():
        if level != 'OK':
            print(f"  ! {level}  {sensor_name} = {reading[sensor_name]}")
    print()


# ── LED display ───────────────────────────────────────────────────────────────

def _worst_level(alerts):
    rank = {'OK': 0, 'WARNING': 1, 'CRITICAL': 2}
    return max(alerts.values(), key=lambda lvl: rank[lvl])


def display_reading(sense, reading, propeller):
    """
    Pause the propeller animation and scroll a summary on the LED matrix.
    Text colour reflects the worst active alert level.
    """
    worst = _worst_level(reading['alerts'])
    if worst == 'CRITICAL':
        text_col = (220, 30, 30)
    elif worst == 'WARNING':
        text_col = (255, 140, 0)
    else:
        text_col = config.COL_TEXT

    r = reading
    msg = (
        f"  RPM:{r['rpm']:.0f}"
        f"  T:{r['bearing_temp_c']:.0f}C"
        f"  V:{r['vibration_g']:.2f}g"
        f"  W:{r['wind_speed_ms']:.0f}m/s"
        f"  Dir:{r['wind_direction']}\u00b0"   # °
        f"  "   # trailing space so last char isn't clipped
    )

    propeller.pause()
    sense.show_message(msg, scroll_speed=0.04, text_colour=text_col)
    propeller.resume()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    sense = SenseHat()
    sense.clear()

    # Enable compass + accelerometer; disable gyroscope (not needed here)
    sense.set_imu_config(
        compass_enabled=True,
        gyro_enabled=False,
        accel_enabled=True,
    )

    prop = PropellerAnimation(sense)
    prop.start()

    # Graceful shutdown
    def _shutdown(sig, frame):
        print('\n  Shutting down...')
        prop.stop()
        sense.clear()
        sys.exit(0)

    signal.signal(signal.SIGINT,  _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    print(_SEP)
    print(f"  WindCore IIoT — Raspberry Pi Edition")
    print(f"  Turbine  : {config.TURBINE_ID}  ({config.TURBINE_NAME})")
    print(f"  Interval : every {config.TICK_SECONDS} s")
    print(f"  Ctrl-C to exit")
    print(_SEP)
    print()

    tick = 0

    while True:
        tick += 1

        sensor_data = sensor.read(sense)
        reading     = turbine.generate(sensor_data, state='RUNNING')

        prop.set_rpm(reading['rpm'])        # update speed + colour immediately

        print_reading(reading, tick)
        display_reading(sense, reading, prop)

        time.sleep(config.TICK_SECONDS)


if __name__ == '__main__':
    main()
