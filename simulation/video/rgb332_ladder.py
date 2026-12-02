"""Values and DC transfer of the Rev10 RGB332 resistor network."""

RED_GREEN = (1210, 604, 309)  # least significant bit first
BLUE = (442, 301)
RG_SHUNT = 133
BLUE_SHUNT = 143
LOAD = 75
LOAD_TOLERANCE = .02
BLEED = 3010

# TI LP5907, SNVS798Q sec. 5.5, and TMUX1134, SCDS412B sec. 6.6.
REFERENCE = (3.3 * .98, 3.3 * 1.02)
SWITCH_RESISTANCE = (0.0, 9.8)


def parallel(resistors):
    return 1 / sum(1 / resistor for resistor in resistors)


def voltage(code, weights, shunt, load, reference):
    """Solve KCL with each branch independently tied to reference or ground."""
    active_conductance = sum(1 / weight for index, weight in enumerate(weights) if code & (1 << index))
    return reference * active_conductance * parallel((*weights, shunt, load))
