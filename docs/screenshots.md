# Screenshots

Captured on a Ryzen 7 9800X3D running Pop!_OS 26.04. The app used live sensor data and an empty profile directory. No tuning changes were applied.

[Dashboard](#dashboard) · [CPU](#cpu-tuning) · [RAM](#ram-tuning) · [Telemetry](#telemetry) · [Processor](#processor) · [Stability](#stability)

## Dashboard

The CPU gauges bring together Linux sensor readings and the power and current measurements from ZenSMU.

![Dashboard with peak and average clocks, Tctl, CCD and DIMM temperatures and power gauges](screenshots/dashboard.png)

## CPU tuning

**Read CPU** refreshes the values beside each label. **Use current** copies those readings into the editors. Curve Optimizer, PBO and the integrated Radeon curve each have a separate review.

![Six PBO fields, eight Curve Optimizer offsets and the integrated Radeon curve](screenshots/cpu.png)

## RAM tuning

The memory clock here is 2400 MHz, giving a DDR transfer rate of 4800 MT/s. Scroll down for turnaround timings, Nitro and power down. **Review RAM** becomes available after an edit.

![DDR5 editor showing memory clock, primary timings and secondary timings at the observed values](screenshots/ram.png)

## Telemetry

Select a gauge to graph package power, sustained current, peak current or temperature. The recorder can keep sampling while another page is open.

![Live power chart with mean and peak watts, memory clocks, voltage readings and recording options](screenshots/telemetry.png)

## Processor

The table maps each physical core to its two Linux CPU IDs and shows the firmware preference order. The second table compares fused and active limits.

![Firmware core rankings, Linux thread pairs, curve offsets and processor limits](screenshots/processor.png)

## Stability

This configuration would cycle through eight cores for ten seconds each. **Review test** opens the confirmation dialog. No workload was running in this capture.

![Mixed workload configured for one pass across all eight cores](screenshots/stability.png)

[Controls and recovery](../app/README.md) · [Test coverage](verification.md) · [Back to the project](../README.md)
