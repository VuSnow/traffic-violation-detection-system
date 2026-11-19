"""The camera body, as the contract names it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class CameraOut(BaseModel):
    camera_id: str
    name: str
    location: str
    active: bool
    in_detection: bool  # whether the detection service has the camera now
    rules: list[Literal["red_light", "wrong_way"]]  # empty when the service does not have it
    motion: Literal["fixed", "orb"] | None
    frame_size: list[int] | None  # [width, height]
