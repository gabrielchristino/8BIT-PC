# National sourcing checkpoint — 2026-12-18

Reference 64 ICs unchanged. Initial HEAD aa6d855bd1bd63800f6cd2beba545e3242c6a27f. #387 and topology screen passed (50362587914, 50362588413). Static 3V3 removal only; schematic/ERC pending.

Candidate A: three AT29C512-12PC, HM62256ALP-70, discrete raster, 5V, CPU target 2 MHz conditional. Candidate B: discrete ALU and HM628128ALP-7. User supplied national listings; stock not verified. HC283 not required for candidate A. Preserve ABTH245 and supervisor functions until replacements qualified.

4c3bf229b0bd3fd7c9814c1fcc36502fed91851f adds explicit raster gate network against all 262144 address combinations and eight outputs, four fault injections. Pending CI, package packing (including decomposition of OR3), ROM binary equivalence, timing/hazards and ERC. Next: check run, map gates to available DIP packages, verify SRAM70 blanking arbitration and ROM pin/address mapping; no physical release. HANDOFF unchanged.
