"""AdvisoryController: the T1 default. The human pilot flies; we only coach.

It deliberately ignores intents — guidance reaches the pilot through the io
layer (speech + overlay), not through control. Having it satisfy the Controller
interface keeps the pipeline uniform across advisory and autonomous modes.
"""

from __future__ import annotations

from dronemind.control.base import Controller
from dronemind.types import Intent, WorldState


class AdvisoryController(Controller):
    name = "advisory"

    def execute(self, intent: Intent, world: WorldState) -> None:
        pass  # no control by design
