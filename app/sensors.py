"""Read Linux metrics. No device access or elevated privileges needed."""

from pathlib import Path
from collections import defaultdict
import re, subprocess

CPU = Path("/sys/devices/system/cpu")
POLICY = CPU / "cpufreq/policy0"
HW = Path("/sys/class/hwmon")
POWER = "/usr/bin/system76-power"
MODES = ("battery", "balanced", "performance")


def read(p, default=""):
    try:
        return Path(p).read_text().strip()
    except (OSError, UnicodeError):
        return default


def number(p, default=None, scale=1):
    try:
        return int(read(p)) / scale
    except ValueError:
        return default


def system_profile():
    try:
        txt = subprocess.check_output(
            [POWER, "profile"], timeout=2, stderr=subprocess.DEVNULL, text=True
        )
        name = txt.split(":", 1)[-1].strip().lower()
        return name.title() if name in MODES else "Unavailable"
    except (OSError, subprocess.SubprocessError):
        return "Unavailable"


def cpu_ticks():
    out = {}
    for line in read("/proc/stat").splitlines():
        if not line.startswith("cpu"):
            break
        name, *fields = line.split()
        values = list(map(int, fields[:8]))
        out[name] = (sum(values), sum(values[3:5]))
    return out


def busy(old, new, key):
    if key not in old or key not in new:
        return 0.0
    total = new[key][0] - old[key][0]
    idle = new[key][1] - old[key][1]
    return max(0.0, min(100.0, 100 * (total - idle) / total)) if total > 0 else 0.0


def ram():
    f = {
        line.split(":")[0]: int(line.split()[1])
        for line in read("/proc/meminfo").splitlines()
        if ":" in line
    }
    return f["MemTotal"] / 1048576, f["MemAvailable"] / 1048576


def device(name):
    return next((p for p in sorted(HW.glob("hwmon*")) if read(p / "name") == name), None)


class Sensors:
    def __init__(self):
        info = dict(
            tuple(s.strip() for s in l.split(":", 1))
            for l in read("/proc/cpuinfo").split("\n\n")[0].splitlines()
            if ":" in l
        )
        self.cpu = re.sub(r" \d+-Core Processor$", "", info.get("model name", "Processor"))
        self.board = read("/sys/class/dmi/id/board_name", "Unavailable")
        self.threads = sorted(
            int(p.name[3:])
            for p in CPU.glob("cpu[0-9]*")
            if p.name[3:].isdigit() and read(p / "online", "1") == "1"
        )
        cores = defaultdict(list)
        for i in self.threads:
            p = CPU / f"cpu{i}"
            chip = read(p / "cache/index3/shared_cpu_list", read(p / "topology/die_id", "0"))
            core = int(read(p / "topology/core_id", str(i)))
            cores[(chip, core)].append(i)
        self.cores = sorted(cores.values(), key=min)
        self.chips = [
            read(CPU / f"cpu{g[0]}/cache/index3/shared_cpu_list", "0") for g in self.cores
        ]
        self.rank = [
            int(number(CPU / f"cpu{g[0]}/cpufreq/amd_pstate_prefcore_ranking", 0))
            for g in self.cores
        ]
        self.top = round(
            number(
                POLICY / "amd_pstate_max_freq", number(POLICY / "cpuinfo_max_freq", 0, 1000), 1000
            )
        )
        self.supported = (
            info.get("vendor_id") == "AuthenticAMD"
            and info.get("cpu family") == "26"
            and info.get("model") == "68"
            and "9800X3D" in self.cpu
            and len(cores) == 8
            and len(set(self.chips)) == 1
        )
        self.k10 = device("k10temp")
        self.ramchip = device("spd5118")
        self.gpu = device("amdgpu")
        self.temps = {}
        if self.k10:
            for p in self.k10.glob("temp*_input"):
                label = read(p.with_name(p.name.replace("input", "label")))
                if label:
                    self.temps[label] = p
        self.old = cpu_ticks()
        self.power = system_profile()
        self.frame = 0

    def temp(self, key="Tctl"):
        v = number(self.temps[key], scale=1000) if key in self.temps else None
        return v if v is not None and 0 < v < 130 else None

    def snapshot(self):
        totals = cpu_ticks()
        util = busy(self.old, totals, "cpu")
        speeds = []
        load = []
        for threads in self.cores:
            freq = 0
            for t in threads:
                d = CPU / f"cpu{t}/cpufreq"
                f = number(d / "cpuinfo_avg_freq") or number(d / "scaling_cur_freq", 0)
                freq = max(f, freq)
            speeds.append(round(freq / 1000))
            load.append(sum(busy(self.old, totals, "cpu" + str(i)) for i in threads) / len(threads))
        self.old = totals
        total, avail = ram()
        t = self.temp()
        chip = self.temp("Tccd1")
        memt = number(self.ramchip / "temp1_input", scale=1000) if self.ramchip else None
        gfx = number(self.gpu / "freq1_input", scale=1000000) if self.gpu else None
        volt = (
            number(self.gpu / "in0_input", scale=1000)
            if self.gpu and read(self.gpu / "in0_label") == "vddgfx"
            else None
        )
        boost = read(CPU / "cpufreq/boost")
        epp = read(
            POLICY / "energy_performance_preference", read(POLICY / "scaling_governor", "Unknown")
        )
        self.frame += 1
        return dict(
            peak=max(speeds, default=0),
            clock=speeds,
            load=load,
            util=round(util, 1),
            avg=round(sum(speeds) / max(1, len(speeds))),
            temp=t,
            tempText=f"{t:.1f} °C" if t is not None else "Tctl unavailable",
            ccd=chip,
            mem=round(100 * (total - avail) / total, 1),
            total=f"{total:.1f}",
            avail=f"{avail:.1f}",
            used=f"{total - avail:.1f}",
            ramtemp=memt,
            gputemp=number(self.gpu / "temp1_input", scale=1000) if self.gpu else None,
            gpu=self.gpu is not None,
            gfxclk=str(round(gfx)) if gfx else "",
            gfxv=f"{volt:.3f}" if volt else "",
            boost={"1": "Enabled", "0": "Disabled"}.get(boost, "Unavailable"),
            power=self.power,
            driver=read(POLICY / "scaling_driver", "Unavailable"),
            epp=epp.replace("_", " ").title(),
            cap=round(number(POLICY / "scaling_max_freq", 0, 1000)),
        )
