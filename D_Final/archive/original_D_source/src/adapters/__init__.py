"""Adapters: translate a teammate's delivery format into module D's own record type.

An adapter may rename fields, derive missing metadata and reject what it cannot map. It may
NEVER touch the geometry: coordinates are passed through exactly as stored, so every
out-of-bounds / overshoot / self-intersection finding stays visible to D's reliability
module (`src/curve_validation.py`) instead of being smoothed away here.
"""
