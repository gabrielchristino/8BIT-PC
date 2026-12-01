# Rev10 timing status — 2026-12-01

## Verified simulation results
- Run 46634340356: eight hold scenarios, 210000 cycles each, 56777 writes each; 1/5/10/20 ns hold checks passed in medium/high illustrative profiles. Negative 1000 ns detected violations.
- Run 46638119037: four asymmetric driver profiles, 2000 cycles and 539 writes each, zero overlap events; negative profile 718 overlap events.
- Run 46640581061: seven of eight skew profiles passed independent CPU trace. Profile 0:3:6 failed at sample 18 ns.
- Run 46646854053: same profile passed at samples 20/22/26/30 ns; 18 ns reproduced failure. Evidence of observation-window issue, not physical signoff.
- Run 46659382702: nine delayed reset profiles, five phases each, passed. Single test ROM and stored location; external POR, no power loss model.

## Remaining gates
- Reconcile exact component datasheet limits, loading, voltage and temperature. LVTH244 electrical behavior is not modeled.
- Verify reset timing across asynchronous request offsets and different data/address patterns.
- Combine asymmetric driver timing with clock skew and full trace comparison.
- Physical clock distribution, decoupling, DQ loading and breadboard measurements.
- Keyboard 4x16 and VGA RGB332 are not yet integrated in this revision.
- Do not release fabrication on these simulations alone. Retain 6.25 MHz as target, not guaranteed operating frequency.
