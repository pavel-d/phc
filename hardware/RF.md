# PHC–01 Rev C RF and line review

## What was checked

The board uses three internal coax leads. J1 goes to the dual-band Wi-Fi and Bluetooth antenna, J2 to the 868 MHz antenna and J3 to the passive GNSS antenna. The [assembly notes](../README.md) identify the flex parts. No socket needs access from outside the case.

[The saved-copper audit](../checks/rf.json) reads the KiCad track segments, vias and filled L2 ground polygons. All 13 RF signal nets stay on L1 at 0.154 mm width with no signal vias. At intervals of at most 25 µm the script tests the midpoint of each interval for ground directly beneath the trace centre. All 1,402 points had L2 ground. This test covers centre lines, excluding pad area outside the traces. The [routing report](../checks/routing.csv) includes branches in its planar sums.

| Path     | Copper geometry                                                                                | Review                                                                                                                 |
| -------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| U4 to U5 | Each C5 band uses 1.750 mm + 1.790 mm separated by a series inductor                           | Inline shunt pads. No free trace corners above 45°.                                                                    |
| U5 to J1 | 3.294 mm                                                                                       | Two 45° turns in the main feed.                                                                                        |
| U6 to J2 | Discrete transmit, receive and shared filter nodes. ANT868 totals 5.907 mm including branches. | The seven two-segment turns above 45° fall within 0.020 mm of pad centres at U6.27, L11.1, L13.1/2, C84.1/2 and L14.2. |
| U7 to J3 | 2.000 mm                                                                                       | Straight passive L1 feed. No active antenna bias.                                                                      |

All three U.FL footprints have 1.5 mm square centre keepouts on all copper layers. The router reserves space below the main RF corridors and uses a wider routing envelope before setting the final width. The output records distance to the nearest ground via. The largest sample distance is 2.925 mm on LF2. Distance alone cannot certify a low-inductance return. Review the launch pad fields and adjacent copper in the [top](../site/layer1.svg) and [reference](../site/layer2.svg) plots. The design uses [Espressif’s layout guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c5/pcb-layout-design.html) and the [u-blox integration manual](https://content.u-blox.com/sites/default/files/documents/MIA-M10Q_IntegrationManual_UBX-21028173.pdf).

## Impedance

[The cross-section solver](../tools/impedance.py) computes electrostatic capacitance per metre with and without dielectrics using flux balance on a nonuniform grid. For an isolated quasi-TEM line, Z₀ = 1 / (c √(C Cvac)). For a symmetric differential pair it solves odd mode with a virtual ground between the two lines and doubles the odd-mode impedance. Inputs are the nominal 35 µm copper, 99.4 µm 3313 prepreg with relative permittivity 4.1 and a solder mask with relative permittivity 3.8. The model uses [JLCPCB’s published parameters](https://jlcpcb.com/impedance) with 30.48 µm above substrate and 15.24 µm above and beside traces. The [calculator](https://jlcpcb.com/pcb-impedance-calculator) identifies JLC06101H-3313 under six layers, 1 mm, 1 oz outer and 0.5 oz inner copper. Rectangular conductors, an unbroken reference plane and no adjacent copper are assumed.

| RF width | Mesh spacing | Calculated impedance |
| -------- | ------------ | -------------------- |
| 130 µm   | 5 µm         | 53.761 Ω             |
| 154 µm   | 5 µm         | 49.823 Ω             |
| 154 µm   | 2.5 µm       | 49.910 Ω             |
| 154 µm   | 1.25 µm      | 49.949 Ω             |

[Eight sensitivity cases](../checks/impedance.json) combine 144/164 µm widths, 89.4/109.4 µm dielectric height and relative permittivity of 3.9/4.3. They span 44.689 to 55.296 Ω. These are trial corners. The board shop must confirm actual pressed thickness, etch profile, plating, resin, frequency-dependent permittivity, mask and process tolerance. Request a 50 Ω coupon and time-domain reflectometry with the same reference layers. A two-dimensional field solution omits pad discontinuities, coax, component parasitics, coupling, loss and the enclosure.

The same model gives 90.70 Ω for two outer 120 µm lines separated by 125 µm and 99.73 Ω for a 200 µm gap. These examples only apply to uniform coupled sections. The routed USB legs use different layers and the DSI data legs use different via counts. DSI planar length differences are 0.943 mm on clock and 0.041 mm on data. Continuous 90 Ω USB and 100 Ω DSI control and skew remain unverified.

## Matching

The [C5 schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c5/schematic-checklist.html) gives chip-side targets of 40–45 Ω and 50–65 Ω with near-zero reactance. The design uses 0201 series inductors and 0402 shunt capacitors. The layout guide exempts 0402 capacitors from the short ground stub. U5 follows the [reference diplexer connection](https://www.espressif.com/sites/default/files/documentation/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf#page=47).

[The matching sweep](../checks/wifi.json) takes a matched 50 Ω load at U5. It propagates back through 1.09 mm of line, the output shunt, 0.70 mm of line, series L, 0.70 mm of line, input shunt and 1.05 mm of line. The search minimizes worst reflection relative to the midpoint target at 25 frequencies per band. Values are ideal C/L/C in pF, nH, pF.

| Band            | As drawn                     | Calculated centre impedance | Trial for bench comparison | Trial centre impedance |
| --------------- | ---------------------------- | --------------------------- | -------------------------- | ---------------------- |
| 2.412–2.484 GHz | C62/L5/C63 = 1.5 / 2.4 / 1.5 | 37.77 + j2.70 Ω             | 1.2 / 2.5 / 1.2            | 40.70 + j0.68 Ω        |
| 5.15–5.85 GHz   | C65/L4/C66 = 0.5 / 1 / 0.5   | 46.79 + j1.36 Ω             | 0.2 / 0.9 / 0.2            | 56.75 + j1.11 Ω        |

The nominal centres fall below the targets in this simplified model. Keep the trial values separate from the assembly BOM until a fixture includes the real diplexer and pad parasitics, especially at 0.2 pF. Verify reflection at the chip reference plane with the transmitter removed and measure transmission through the network. Check the manufacturer’s −35 dB second- and third-harmonic transmission goal. Obtain actual component and diplexer S-parameters before treating the simulation as predictive.

For U6 use the [Semtech 868/915 MHz reference topology](https://files.seeedstudio.com/wiki/Semtech_LR2021_EVK/res/LR2021WIO1XDCS_Wio-LR2021_e769v02a_868_915_sch_layout.pdf). C95 starts unpopulated. To evaluate an antenna-side capacitive trim, isolate the filter and receive branches and de-embed the passive antenna measurement to C95, including the intended coax and closed housing. Export complex 50 Ω S11 as CSV with header `Hz,real,imag`, ascending frequency, no dB or phase conversion left to do.

```sh
python tools/tune.py --j2 /path/to/j2.csv
```

The tool converts reflection to admittance, adds jωC, then selects the lowest peak reflection among discrete values including zero. Synthetic checks recover open trim, 1.5 pF and 4.7 pF cases. A single shunt can only change susceptance. Confirm the full switchless network in both directions, including output power, harmonics and receive sensitivity. Never connect a transmitting output directly to an analyzer input.

For all three antenna assemblies measure open and closed case, cell in place, representative grip and operation of the other radios. Record the fixture reference plane, sweep, antenna orientation and matching population. Check GNSS carrier-to-noise and acquisition separately. The project contains no measured antenna sweeps, radiated results or fabricated coupons.
