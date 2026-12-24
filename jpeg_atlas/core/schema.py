"""Frame geometry helpers shared by the encoder, decoder and transforms."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

#: Sampling factors (h_i, v_i) for the three colour components, in the order
#: Y, Cb, Cr.  The first entry is always the luma component.
SUBSAMPLING_PRESETS: dict[str, tuple[tuple[int, int], ...]] = {
    "444": ((1, 1), (1, 1), (1, 1)),
    "422": ((2, 1), (1, 1), (1, 1)),
    "420": ((2, 2), (1, 1), (1, 1)),
    "440": ((1, 2), (1, 1), (1, 1)),
    "411": ((4, 1), (1, 1), (1, 1)),
}


@dataclass
class Component:
    """One component of a frame as described by the SOF segment."""

    comp_id: int
    h: int = 1
    v: int = 1
    tq: int = 0
    td: int = 0  # DC Huffman table selector (SOS)
    ta: int = 0  # AC Huffman table selector (SOS)

    def __post_init__(self) -> None:
        if not (1 <= self.h <= 4 and 1 <= self.v <= 4):
            raise ValueError(f"sampling factors out of range: h={self.h}, v={self.v}")


@dataclass
class FrameInfo:
    """Geometry and component layout of a JPEG frame."""

    width: int
    height: int
    components: list[Component]
    precision: int = 8
    progressive: bool = False
    restart_interval: int = 0
    sof_marker: int = 0xC0
    #: Extra segments carried verbatim (APP1..APP15, COM) in source order.
    extra_segments: list[tuple[int, bytes]] = field(default_factory=list)

    # -- maxima ----------------------------------------------------------
    @property
    def h_max(self) -> int:
        return max(c.h for c in self.components)

    @property
    def v_max(self) -> int:
        return max(c.v for c in self.components)

    # -- MCU geometry ----------------------------------------------------
    def mcu_pixels(self) -> tuple[int, int]:
        """MCU size in pixels as ``(width, height)``."""
        return 8 * self.h_max, 8 * self.v_max

    def mcu_grid(self) -> tuple[int, int]:
        """Number of MCUs per row and per column as ``(mcus_x, mcus_y)``."""
        mw, mh = self.mcu_pixels()
        return math.ceil(self.width / mw), math.ceil(self.height / mh)

    def block_grid(self, comp: Component) -> tuple[int, int]:
        """Padded block grid of a component: ``(nx, ny)`` blocks.

        This is the grid used by interleaved scans; the padded area beyond the
        component's real extent is coded so that every MCU is complete.
        """
        mcus_x, mcus_y = self.mcu_grid()
        return mcus_x * comp.h, mcus_y * comp.v

    def component_size(self, comp: Component) -> tuple[int, int]:
        """Real (non-padded) size of a component in samples: ``(cw, ch)``."""
        cw = math.ceil(self.width * comp.h / self.h_max)
        ch = math.ceil(self.height * comp.v / self.v_max)
        return cw, ch

    def real_block_grid(self, comp: Component) -> tuple[int, int]:
        """Block grid covering only the real (non-padded) component extent."""
        cw, ch = self.component_size(comp)
        return math.ceil(cw / 8), math.ceil(ch / 8)

    def sampling_string(self) -> str:
        """Compact label such as ``420`` when the layout matches a preset."""
        key = tuple((c.h, c.v) for c in self.components[:3])
        for name, preset in SUBSAMPLING_PRESETS.items():
            if tuple(preset[: len(key)]) == key and (len(self.components) == len(preset) or len(key) == 3):
                return name
        return "x".join(f"{c.h}{c.v}" for c in self.components)

    def subsampling_name(self) -> str:
        return self.sampling_string()

    def summary(self) -> dict:
        mcus_x, mcus_y = self.mcu_grid()
        return {
            "width": self.width,
            "height": self.height,
            "components": len(self.components),
            "sampling": self.sampling_string(),
            "mcus": [mcus_x, mcus_y],
            "mcu_pixels": list(self.mcu_pixels()),
            "progressive": self.progressive,
            "restart_interval": self.restart_interval,
        }
