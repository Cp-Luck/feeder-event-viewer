# Relay concepts behind the screen

The app shows facts only. This page explains them, using the sample event, so you can talk through it.

## The event in five sentences

1. A tree limb caused a B phase to ground fault on a lateral past fuse F-118.
2. The feeder relay saw the current and sent a trip about 4 ms after its first element picked up.
3. The breaker opened and the current stopped about 55 ms after the trip.
4. The breaker closed again about 5 seconds later (EMS: open 14:32:08, closed 14:32:13).
5. It stayed closed. The crew found the fuse blown, which had separated the faulted lateral.

The cause in sentence 1 comes from the crew's SOC entry. The relay cannot know it.

## Device numbers

| Bit | Meaning | In the sample |
|---|---|---|
| 51P | Phase time-overcurrent **pickup**: current is above the setting and the timer is running | 5.00 A x 120 = 600 A |
| 51G | Ground time-overcurrent pickup | 2.00 A x 120 = 240 A |
| 50P1 | Phase instantaneous: no intentional delay | 20 A x 120 = 2,400 A |
| 50G1 | Ground instantaneous | 15 A x 120 = 1,800 A |
| TRIP | The relay is telling the breaker to open | On at 0 ms |
| 52A | Breaker auxiliary contact. On means the breaker is closed | Off at 62.5 ms |

**Pickup is not trip.** 51P only starts a timer. The time-overcurrent *trip* bits are 51PT and 51GT.

## Primary and secondary amps

The relay never sees line current. A current transformer (CT) scales it down. With a CT ratio of 120, 5 A at the relay means 600 A on the line. Settings are in secondary amps and the event file is in primary amps.

## Why ground pickups can be lower than phase pickups

IG is the sum of the three phase currents. With balanced load they nearly cancel, so IG is about 7 A before the fault even though each phase carries about 185 A. The ground elements can therefore be set lower without tripping on load.

## Which element tripped?

The trip equation is `TR = 51PT + 51GT + 50P1 + 50G1`, where `+` means OR. At the moment of trip, 51P, 51G and 50G1 were on. Of those, only 50G1 is in the equation, so 50G1 made it true. 50P1 followed 4 ms later. In this file 51PT and 51GT never turn on.

As a comparison, the curve setting U3 is the U.S. very inverse curve: `time = dial x (0.0963 + 3.88 / (M² - 1))`, where M is current divided by pickup. For the ground element at about 3,254 A, M is 13.6 and the time is about 0.47 s. So the instantaneous element tripped roughly 0.47 s before the time element would have.

## Fuse saving and reclosing

Most overhead faults are temporary, so the breaker trips fast and closes again to restore service. Tripping fast enough to beat the fuse is called a **fuse-saving** scheme. Letting the fuse blow first is **fuse blowing**. Here the breaker tripped quickly and the fuse also blew. That can happen when the current is high enough to melt the fuse before the breaker clears. The app does not check this; it would need the fuse curve.

`E79 = 1` allows one reclose. `79OI1 = 300` cycles is 5 seconds, which matches the EMS times.

## DC offset, and why there are two RMS values

Fault current cannot jump instantly through the inductance of the line, so the first cycles are shifted to one side of zero. That shift is the DC offset and it dies away. In the sample the first peak is 7,412 A, but later peaks are near 5,000 A.

- **1-cycle RMS** includes the offset: highest 4,454 A.
- **Fundamental RMS** mostly removes it: highest 3,749 A, then settling around 3,200 to 3,400 A.

The one-cycle filter cancels a *constant* offset exactly but lets part of a *decaying* one through. So 3,749 A is a short overshoot. The relay's own figure in line 6 is 3,361 A, taken later in the fault.

## Why the clocks disagree

The relay trip is at 14:32:06.420, but EMS shows the breaker open at 14:32:08. The relay stamps its own record to the millisecond. EMS often stamps a change when it polls the station or receives the message, and its clock may differ. Use relay times for the order of fast events.

## Likely interview questions

- *What does 52A do in your chart?* It confirms the breaker opened. It drops at 62.5 ms, about 7 ms after the current stops, because it is a separate auxiliary contact and not the main contacts.
- *How do you know your calculation is right?* It matches known test signals and the currents the relay reported itself, within 1 A.
- *How do you know the file is not damaged?* Every line has a checksum, and the app checks each one.
- *What would you add next?* Relay and fuse curves, to compare operating times.
