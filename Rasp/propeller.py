# Rasp/propeller.py — Rotating 3-blade propeller on the SenseHAT 8×8 LED matrix
#
# The animation runs in a background daemon thread so the main loop is free
# to sleep, print, and scroll text without pausing the propeller.
#
# Public API:
#   PropellerAnimation(sense)  — create (does not start the thread)
#   .start()                   — launch the background thread
#   .set_rpm(rpm)              — update speed + blade colour in real time
#   .pause()                   — freeze display before sense.show_message()
#   .resume()                  — restart animation after message finishes
#   .stop()                    — shut down the thread cleanly
#
# Frame geometry
# ──────────────
# The 8×8 grid has a fractional centre at (row=3.5, col=3.5).
# Hub pixels occupy the 2×2 core: rows 3–4, cols 3–4.
# Each blade is _BLADE_LEN pixels long, computed with:
#
#   row = int(3.5 − dist × sin(angle) + 0.5)
#   col = int(3.5 + dist × cos(angle) + 0.5)
#
# 12 frames give 30° steps → smooth animation.
# Because of 3-fold symmetry the propeller visually completes one revolution
# every 4 frames, giving three apparent rotations per animation cycle.

import math
import time
import threading

from config import (
    COL_HUB, COL_BLADE_RUN, COL_BLADE_WARN, COL_BLADE_FAULT, COL_BLADE_STOP,
    ANIM_FRAMES, ANIM_MIN_DELAY, ANIM_MAX_DELAY, ANIM_IDLE_DELAY,
    WARN_RPM, CRIT_RPM,
)

_CX        = 3.5    # fractional column centre
_CY        = 3.5    # fractional row centre
_N_BLADES  = 3
_BLADE_LEN = 3      # pixels per blade (not counting hub)


# ── Frame pre-computation ─────────────────────────────────────────────────────

def _build_frames(n_frames=ANIM_FRAMES):
    """
    Return a list of n_frames frame descriptors.
    Each descriptor is a list of 64 strings: 'hub', 'blade', or 'bg'.
    Blade colour is substituted at render time so set_rpm() changes
    colour instantly without rebuilding the frames.
    """
    frames = []
    for f in range(n_frames):
        base_angle = (2 * math.pi * f) / n_frames
        types = ['bg'] * 64

        # Hub — 2×2 centre block always lit
        for r in (3, 4):
            for c in (3, 4):
                types[r * 8 + c] = 'hub'

        # Three blades
        for b in range(_N_BLADES):
            angle = base_angle + (2 * math.pi * b) / _N_BLADES
            for dist in range(1, _BLADE_LEN + 1):
                row = int(_CY - dist * math.sin(angle) + 0.5)
                col = int(_CX + dist * math.cos(angle) + 0.5)
                if 0 <= row < 8 and 0 <= col < 8:
                    idx = row * 8 + col
                    if types[idx] != 'hub':     # hub always wins
                        types[idx] = 'blade'

        frames.append(types)
    return frames


_FRAMES = _build_frames()   # computed once at import time


def _to_pixels(frame_types, blade_colour):
    """Materialise a frame descriptor into a 64-item RGB list."""
    result = []
    for pt in frame_types:
        if   pt == 'hub':   result.append(COL_HUB)
        elif pt == 'blade': result.append(blade_colour)
        else:               result.append((0, 0, 0))
    return result


def _blade_colour(rpm):
    if rpm <= 0:          return COL_BLADE_STOP
    if rpm >= CRIT_RPM:   return COL_BLADE_FAULT
    if rpm >= WARN_RPM:   return COL_BLADE_WARN
    return COL_BLADE_RUN


def _frame_delay(rpm):
    """Map RPM to seconds-per-frame (linear interpolation)."""
    if rpm <= 0:
        return ANIM_IDLE_DELAY
    t = min(rpm / 150.0, 1.0)
    return ANIM_MAX_DELAY - t * (ANIM_MAX_DELAY - ANIM_MIN_DELAY)


# ── Animation thread ──────────────────────────────────────────────────────────

class PropellerAnimation:
    """Background daemon thread that drives the propeller on the SenseHAT."""

    def __init__(self, sense):
        self._sense     = sense
        self._rpm       = 0.0
        self._frame     = 0
        self._rendering = False
        self._paused    = threading.Event()
        self._stopped   = threading.Event()
        self._thread    = threading.Thread(
            target=self._run, daemon=True, name='propeller-anim'
        )

    def start(self):
        """Launch the animation thread."""
        self._thread.start()

    def set_rpm(self, rpm):
        """Update rotation speed and blade colour without interrupting animation."""
        self._rpm = max(0.0, float(rpm))

    def pause(self):
        """
        Freeze the animation so sense.show_message() can use the display.
        Waits until any in-progress set_pixels() call has finished.
        """
        self._paused.set()
        deadline = time.monotonic() + 0.5
        while self._rendering and time.monotonic() < deadline:
            time.sleep(0.01)

    def resume(self):
        """Restart the animation after the message has finished scrolling."""
        self._paused.clear()

    def stop(self):
        """Shut down the animation thread."""
        self._stopped.set()

    def _run(self):
        while not self._stopped.is_set():
            if self._paused.is_set():
                time.sleep(0.05)
                continue

            rpm    = self._rpm
            colour = _blade_colour(rpm)
            pixels = _to_pixels(_FRAMES[self._frame], colour)

            self._rendering = True
            try:
                self._sense.set_pixels(pixels)
            except Exception:
                pass    # never crash the animation thread
            finally:
                self._rendering = False

            self._frame = (self._frame + 1) % len(_FRAMES)
            time.sleep(_frame_delay(rpm))
