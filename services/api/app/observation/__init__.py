"""
Observation layer — **disabled-by-default** scaffolding only.

This package will eventually host screen/window capture hooks. Today it exposes
status helpers so `/diagnostics` and docs can be honest about capabilities.

Privacy stance (short):
- No pixels, window titles, or keystrokes are collected in v0.1.
- Future versions must ship behind explicit consent, a visible indicator, and
  a hard killswitch (`OMNIBOARD_OBSERVATION_ENABLED=false` default).
"""
