"""Reference consumer for native row-history and event bytes."""

from key_translation import KeyTranslation
from mechanical_layout import load_layout
from mechanical_sram import (
    COMPLETED_SWEEP_PHASE, EVENT_START, HISTORY_SAMPLES, HISTORY_START,
    PERIOD_CYCLES, PHASE_ADDR, ROW_COUNT, STABLE_START,
)


class MechanicalEvents(KeyTranslation):
    def __init__(self):
        self.layout = load_layout()
        self.reset()

    def reset(self):
        super().__init__()
        self.blocked = False
        self.last_cycle = None

    def consume(self, memory, cycle):
        """Consume the snapshot immediately after row 7's completed block."""
        if len(memory) <= PHASE_ADDR or memory[PHASE_ADDR] != COMPLETED_SWEEP_PHASE:
            raise ValueError("snapshot is not at the complete sweep boundary")
        if cycle < 0 or (self.last_cycle is not None and cycle <= self.last_cycle):
            raise ValueError("nonmonotonic sweep timestamp")

        if self.last_cycle is not None and cycle - self.last_cycle != PERIOD_CYCLES:
            self.blocked = True
            self.mods.clear()
        self.last_cycle = cycle

        history = memory[HISTORY_START:STABLE_START]
        raw = int.from_bytes(history[::HISTORY_SAMPLES], "little")
        stable = int.from_bytes(memory[STABLE_START:EVENT_START], "little")
        changes = int.from_bytes(memory[EVENT_START:EVENT_START + ROW_COUNT], "little")
        if raw.bit_count() > 1 or stable.bit_count() > 1:
            self.blocked = True
        if self.blocked:
            if not stable and not any(history):
                self.blocked = False
            return None

        if stable and stable == raw and stable & changes:
            return self.key(self.layout[stable.bit_length() - 1].key)
        return None
