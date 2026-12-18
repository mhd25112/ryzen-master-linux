# Using Ryzen Master on Linux

Open **AMD Ryzen Master** in your application menu or run `ryzen-master`. The desktop uses the system Qt libraries and a native Linux executable at `/usr/bin/ryzen-master`. It works without a Windows installation or installer. AMD does not maintain this project.

## Check the driver

The firmware backend is [ZenSMU 0.13.9](https://github.com/brauliobo/zensmu/releases/tag/v0.13.9) with the third-party ryzen_smu 0.4.2 DKMS module. Check that the driver loads after a reboot or kernel update. CPU profiles are never applied at login. RAM changes submitted to firmware may persist across reboots. No root GUI is required.

On startup, the app reads all eight core margins, PPT, TDC, EDC, Tctl, scalar and Fmax. The dashboard samples Linux sensors every second and the three SMU power and current gauges every two seconds. Use **Settings → General → Verify controls** to check the physical-to-logical core map, both CPU curve modes, the readable iGPU margin and all six PBO fields. This uses ZenSMU dry runs and compares two firmware readings. It does not write settings or prove stability. To see the same diagnostic from a terminal, run

```sh
zensmu driver status
ryzen-master --check-smu
```

The table shows measurements from one Ryzen 7 9800X3D. Check your own system before editing a profile.

| Control | Observed on the test system |
|---|---|
| Curve Optimizer | All eight physical cores at 0 |
| Package power limit (PPT) | 162 W |
| Sustained current limit (TDC) | 120 A |
| Peak current limit (EDC) | 180 A |
| Control temperature limit (Tctl) | 95 °C |
| PBO scalar | 1× |
| Boost ceiling (Fmax) | 5250 MHz |

## ZenSMU

This build uses the installed [ZenSMU 0.13.9](https://github.com/brauliobo/zensmu/tree/v0.13.9) command-line tools and a Qt adaptation of the upstream views. The ZenSMU tab has seven sections.

| Section | Controls and readings |
| --- | --- |
| Telemetry | Click PPT, TDC, EDC or Tctl to graph up to two minutes of samples. The lower grid shows memory, controller and fabric clocks, plus SoC, Misc, VDDP and VDDG voltages. The recorder runs independently at 250, 500, 1,000 or 2,000 ms, even when another tab is open. Stop recording finalizes the file. |
| Memory | Refresh reads the memory controller and each accessible SPD. Channel data shows the active configuration. Stored JEDEC and XMP profiles describe module capabilities. Unreadable modules can make the sum of displayed capacities smaller than installed memory. The firmware EXPO flag alone does not verify the active speed. |
| Stability | Choose mixed, integer, floating point, cache, memory per core or transient work. A pass tests each selected physical core in sequence. DRAM verification runs multiple workers at once. Automatic allocation uses 128 MiB per worker with one or two workers, otherwise 32 MiB each. A percentage targets currently available RAM. Tests require a separate confirmation and stop at 85 °C Tctl, on sensor loss or on timeout. A pass cannot prove stability. |
| Profiles | Save a live TOML snapshot or import an existing ZenSMU file. Compare it to live settings. Copy CO and PBO to Tuning creates a named entry under **Load profile**. Check the values and review each group there. Partial core profiles fill unspecified cores from the current reading. The iGPU and other TOML sections remain in the original file. |
| Processor | Rank 1 is the first firmware preference. The table maps each physical core to its Linux threads and current curve offset. The limit table compares factory values with the running firmware. |
| Diagnostics | Shows driver status, conflicts, boot services and firmware responses. A permissions warning may be expected for an unprivileged user. Save report writes a local Markdown file with no upload. |
| Recordings | Import a ZenSMU CSV or JSONL file or select a saved run. Analyze one run or compare two. The average weights each sample equally. The difference is B minus A. The Phoronix XML export is available for either recording. XML and reports can contain hardware identifiers. |

The **Integrated Radeon curve** in Tuning uses its own review and readback. It is available only when the firmware reports an iGPU margin. The editor uses ZenSMU's normal range of −25 to +30 steps. It does not modify a discrete graphics card. CPU profile saves and imports do not apply the iGPU curve.

Profile files, recordings, native test reports and diagnostics are in the corresponding subdirectories of `~/.local/state/ryzen-master-5621/zensmu/`. Importing a file makes a local copy. The limits are 256 KiB per TOML file and 32 MiB or 100,000 samples per recording. The file lists show up to 120 entries. Use the folder buttons to access the full history.

## Tuning RAM

Open **Tuning → RAM**. On the tested 9800X3D and MSI MPG B650I EDGE WIFI, 30 controls passed a read-only check. The set includes memory clock, primary, secondary and turnaround timings, DDR5 Nitro and power down. The OS-reported capacity is usable memory. Voltage, fabric clock and controller clock appear as readings. This build does not switch EXPO, change voltage, force fabric or controller ratios, or use raw register writes.

The editor matches firmware AOD parameter IDs, names, values and allowed steps to readings from both DDR5 channels. If either channel is unavailable, the page blocks edits. A field is omitted when its current firmware value disagrees with either channel. **Verify RAM** previews the current values. The terminal equivalent is `ryzen-master --check-ram`. Neither action writes a setting.

Edited fields turn yellow and show their previous value. The memory clock is in MHz and the DDR transfer rate is in MT/s. **Discard edits** resets the draft. **Review RAM** checks the live readings again and requires an exact ZenSMU preview of each change. Cancelling the review leaves the draft in the editor. Closing the app discards the draft. RAM changes are separate from CPU profiles and CPU rollback.

**Applying changes is experimental.** The firmware can expose values that are unstable on the installed DIMMs. A valid preview cannot establish stability. Save important work and ensure you can recover your motherboard settings before proceeding. Memory changes can corrupt data or prevent a successful boot. Review [AMD’s warning](https://docs.amd.com/r/en-US/68886-ryzen-master-user-guide/Warning).

Only **Apply to firmware** submits reviewed fields through ZenSMU’s AOD path with desktop authentication. The program checks both the firmware values and the live memory controller after the operation. Firmware can defer changes until training at the next boot, ignore them, or apply only some settings. Read RAM again and check **Last request** before retrying. The last attempt and its original values stay in `~/.local/state/ryzen-master-5621/zensmu/ram/last-request.json`. That record is for comparison. It cannot restore a failed boot. The app never restarts the machine or replays requests on startup.

## Review and apply a CPU change

**Save important work first.** Processor tuning can cause instability, data loss, equipment damage and loss of warranty coverage. Review [AMD’s warning](https://docs.amd.com/r/en-US/68886-ryzen-master-user-guide/Warning) before making changes.

1. Open **Tuning**. Use **Read CPU** for a fresh snapshot. The values beside the field names are the readings at the stated time. To copy those values into the editors, select **Use current**. This replaces your staged controls. Save any profile you want to keep first.
2. For **Curve Optimizer**, select **All cores** or **Per core**. Values are curve steps. Zero resets a margin. In per-core mode all eight margins are submitted together. **Review curve** shows the changes relative to the last reading.
3. For **PBO limits**, enter one or more limits and select **Review PBO**. Zero skips a field. Fmax is an absolute frequency in MHz. Scalar is a multiplier. The app omits unchanged PBO fields. It checks TDC against EDC, checks the Fmax change against the live ceiling and uses ZenSMU’s normal validation without its extreme override.
4. Each group has a separate **Apply** action. The app reads the CPU again, compares the request to your review, and checks ZenSMU’s dry run. The system asks for administrator authentication via Polkit when needed. Enter your password only in the operating system prompt. The app checks actual readback after the command. If it cannot confirm the result, use **Read CPU** again before taking further action.
5. **Review rollback** requests the last system-wide ZenSMU snapshot if present. This can include settings changed by another program. Review carefully. A hardware crash may prevent rollback. The app does not enable ZenSMU’s automatic apply or enforcement services.

**Save profile** saves staged values. **Load profile** restores them into the controls. Loading never applies them. Profiles created with the four-field portable build are supported. The additional scalar and Fmax fields default to zero in those profiles. **Power profile** uses System76 Power and has its own **Review profile** action.

## Stress testing

Use **Stress Test** to select CPU, RAM or both, the logical CPU range and a duration of 1 to 600 seconds. **Settings → General** also lets you label a run. Save work before starting. **Stop test** ends the run.

The native worker checks reversible integer and floating-point calculations and verifies changing memory patterns. It uses one worker per selected logical CPU in the process affinity mask. RAM and mixed runs allocate up to 32 MiB per worker and 512 MiB total. The separate ZenSMU stability tools support core cycling and larger DRAM tests.

The app stops a workload when a Tctl sample is missing, the reading reaches 85 °C, or the run times out. This cannot prevent a spike or crash. **Results** keeps the last 100 tests with their latest CPU snapshot, power profile, peak Tctl and mean sampled peak clock. A completed run cannot establish stability. The new checks differ from AMD’s previous workload, so historical results should be compared within each engine.

## Storage and maintenance

- Profiles, results and CSV exports use `~/.local/state/ryzen-master-5621/` by default. The app respects `XDG_STATE_HOME` and keeps existing profiles across upgrades.
- Check the package with `dpkg -V ryzen-master-linux zensmu`. Check the driver after kernel updates with `zensmu driver status`. The kernel headers must match the running kernel for DKMS rebuilds.
- If a menu launch works but authentication fails from a restricted terminal, start the app directly from the COSMIC app library. The GUI has no privileges, and system authorization is required for writes.
- To remove the desktop application, use `sudo apt remove ryzen-master-linux`. The driver package is separate. Removing it with `sudo apt remove zensmu` invokes its own DKMS removal hook and affects other applications using that driver.
- The installed provenance file is `/usr/lib/ryzen-master/provenance.json`. It lists SHA-256 checksums for the native binaries, interface sources and other installed assets. Component notices are in `/usr/share/doc/ryzen-master-linux/`.

Firmware on the test system rejected Curve Shaper with `UNKNOWN_CMD`. Curve Optimizer returned readings for all eight cores. This build excludes automatic undervolt sweeps, boot-time tuning, direct voltage and memory register writes, and network exporters. The ZenSMU driver supplies hardware access on Linux.
