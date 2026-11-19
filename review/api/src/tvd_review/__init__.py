"""The review app's API: camera segments in, review of candidate violations, register lookup and penalty decisions.

Design: docs/superpowers/specs/2026-11-19-review-app-design.md. Contract: review/contract/openapi.yaml.
It talks to the detection service only over HTTP, and never imports ``tvd``.
"""
