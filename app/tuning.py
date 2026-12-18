"""Constrained adapter for the optional ZenSMU CLI. No raw firmware access."""

import json, math, os, subprocess
from pathlib import Path

ZEN = "/usr/bin/zensmu"
PK = "/usr/bin/pkexec"
SYS = Path("/sys/kernel/ryzen_smu_drv")
# Limits of this port's editor. Actual values are checked against the running
# machine before the individual PBO operation, zero means leave unchanged.
FIELDS = [
    ("PPT", "W", 45, 230, "ppt_limit_w", "Package power limit"),
    ("TDC", "A", 30, 180, "tdc_limit_a", "Sustained CPU current limit"),
    ("EDC", "A", 30, 240, "edc_limit_a", "Peak CPU current limit"),
    ("Tctl", "C", 60, 95, "tctl_limit_c", "Temperature limit"),
    ("Scalar", "×", 1, 4, "scalar", "PBO voltage duration multiplier"),
    ("Fmax", "MHz", 2000, 5450, "fmax_mhz", "Absolute CPU boost ceiling"),
]


def detection(supported):
    if not supported:
        return False, "SMU writes are limited to the 8-core Ryzen 7 9800X3D on this build."
    if not os.access(ZEN, os.X_OK):
        return False, "ZenSMU is missing. You can edit and save PBO and curve settings offline."
    if not SYS.is_dir():
        return False, "The ryzen_smu driver is not loaded. PBO and curve settings are offline."
    if not os.access(PK, os.X_OK):
        return False, "Install pkexec for authorized tuning."
    return True, "ZenSMU detected. Read CPU to check the live firmware values."


def checked(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"Expected a whole number from {lo} to {hi}.")
    return x


def validate(p, n):
    if not isinstance(p, dict) or set(p) != {"mode", "linux", "curve", "per", "all", "limits"}:
        raise ValueError("Invalid profile fields.")
    for key, hi in [("mode", 1), ("linux", 2), ("curve", 2)]:
        checked(p[key], 0, hi)
    if not isinstance(p["per"], list) or len(p["per"]) != n:
        raise ValueError("Core count does not match.")
    if not isinstance(p["limits"], list) or len(p["limits"]) not in (4, len(FIELDS)):
        raise ValueError("Invalid PBO profile.")
    for v in p["per"] + [p["all"]]:
        checked(v, -35, 30)
    for v, f in zip(p["limits"], FIELDS):
        checked(v, 0, f[3])
    if len(p["limits"]) == 4:
        p = {**p, "limits": [*p["limits"], 0, 0]}
    return p


def plan(what, p, n, active=None):
    p = validate(p, n)
    if what == "co":
        if p["curve"] == 1:
            return ["co", "set", "--all", str(p["all"])]
        if p["curve"] == 2:
            return ["co", "set", "--core", ",".join(f"{i}={v}" for i, v in enumerate(p["per"]))]
        raise ValueError("Choose All cores or Per core before applying a curve.")
    if what == "pbo":
        args = ["pbo", "set"]
        for v, (key, unit, lo, hi, tag, _) in zip(p["limits"], FIELDS):
            if v == 0:
                continue
            if v < lo:
                raise ValueError(f"{key} accepts zero to skip, or {lo} to {hi} {unit}.")
            if active is not None:
                limit = active.get(tag)
                if type(limit) not in (float, int) or not math.isfinite(limit) or limit <= 0:
                    raise ValueError(f"No reliable {key} readback. Skipping this operation.")
                if key == "Fmax" and v > limit + 200:
                    raise ValueError("Fmax may increase at most 200 MHz from the current ceiling.")
            suffix = "" if key == "Scalar" else unit
            args += ["--" + key.lower(), f"{v}{suffix}"]
        if len(args) == 2:
            raise ValueError("Enter at least one nonzero PBO limit.")
        tdc, edc = p["limits"][1:3]
        if active is not None and (tdc or edc):
            tdc = tdc or active.get("tdc_limit_a")
            edc = edc or active.get("edc_limit_a")
            if any(
                type(v) not in (float, int) or not math.isfinite(v) or v <= 0 for v in (tdc, edc)
            ):
                raise ValueError("Need readable TDC and EDC values before changing current limits.")
        if tdc and edc and tdc > edc:
            raise ValueError("TDC cannot exceed EDC.")
        return args
    if what == "rollback":
        return ["rollback"]
    raise ValueError("Unknown operation.")


def call(argv, timeout=20):
    result = subprocess.run(
        argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL
    )
    if result.returncode:
        msg = (
            result.stderr.strip()
            or result.stdout.strip()
            or f"Process exited with code {result.returncode}"
        )
        try:
            msg = json.loads(msg).get("error", msg)
        except (AttributeError, ValueError):
            pass
        raise RuntimeError(msg[:520])
    return result.stdout


def status(groups):
    data = json.loads(call([ZEN, "status", "--json"]))
    if data.get("codename") != "granite-ridge" or data.get("guard_tripped") is not False:
        raise ValueError(
            "Unrecognized SMU platform or ZenSMU crash guard active. Changes are disabled."
        )
    rows = sorted((data.get("co") or {}).get("cores", []), key=lambda r: r["core_index"])
    co = []
    if len(rows) == len(groups):
        for i, (row, threads) in enumerate(zip(rows, groups)):
            if row["core_index"] != i or sorted(row["linux_cpus"]) != sorted(threads):
                raise ValueError("CPU mapping mismatch.")
            co.append(checked(row["margin"], -60, 50))
    tele = dict(data.get("telemetry") or {})
    if type((data.get("co") or {}).get("igpu")) is int:
        tele["igpu"] = checked(data["co"]["igpu"], -30, 30)
    pbo = data.get("pbo") or {}
    for name in ("fmax_mhz", "scalar"):
        if pbo.get(name) is not None:
            tele[name] = pbo[name]
    if (pbo.get("flags") or {}).get("overclockable") is False:
        tele["locked"] = True
    return co, tele


def preview(what, args):
    # Rollback reads a root-owned snapshot. Other dry runs only need the driver.
    cmd = [PK, ZEN] if what == "rollback" else [ZEN]
    preview = json.loads(
        call([*cmd, *args, "--dry-run", "--json"], timeout=None if what == "rollback" else 20)
    )
    if (
        preview.get("dry_run") is not True
        or preview.get("applied") is not False
        or not preview.get("operations")
    ):
        raise ValueError("No validated changes were returned by the dry run.")
    return preview["operations"]


def diagnostic(groups):
    """Exercise both curve modes and every readable PBO field. No writes."""
    co, tele = status(groups)
    if not co or len(co) != 8 or tele.get("locked"):
        raise ValueError("Curve offsets unavailable or firmware locked.")
    limits = [
        round(tele[tag]) if type(tele.get(tag)) in (int, float) else 0
        for _, _, _, _, tag, _ in FIELDS
    ]
    if not all(limits):
        raise ValueError("One or more PBO controls cannot be read on this firmware.")
    p = dict(mode=1, linux=1, curve=2, per=co, all=co[0], limits=limits)
    counts = {}
    for label, mode in (("per_core", 2), ("all_cores", 1), ("pbo", 0)):
        what = "co" if mode else "pbo"
        args = plan(what, {**p, "curve": mode}, len(groups), tele)
        counts[label] = len(preview(what, args))
    if type(tele.get("igpu")) is int and -25 <= tele["igpu"] <= 30:
        counts["igpu"] = len(preview("igpu", ["co", "set", "--igpu", str(tele["igpu"])]))
    after, latest = status(groups)
    if (
        after != co
        or latest.get("igpu") != tele.get("igpu")
        or any(latest.get(f[4]) != tele.get(f[4]) for f in FIELDS)
    ):
        raise ValueError(
            "The CPU settings changed externally during the check. Refresh the live values."
        )
    return {
        "curve": co,
        "igpu_curve": tele.get("igpu"),
        "pbo": {f[0]: tele[f[4]] for f in FIELDS},
        "dry_run_operations": counts,
        "writes": 0,
    }


def proposed(what, profile, groups, co, tele):
    """Compare with a fresh snapshot so the review matches the submitted settings."""
    p = validate(profile, len(groups))
    if what != "rollback" and tele.get("locked"):
        raise ValueError("Firmware reports that overclocking is disabled.")
    if what == "co" and len(co) != len(groups):
        raise ValueError("Cannot verify every physical core. Changes cancelled.")
    # Validate prior to omitting unchanged fields. Unavailable fields are never written.
    plan(what, p, len(groups), tele)
    lines = []
    if what == "co":
        target = p["per"] if p["curve"] == 2 else [p["all"]] * len(groups)
        lines = [
            f"Core {i}   {old} → {new}"
            for i, (old, new) in enumerate(zip(co, target))
            if old != new
        ]
    if what == "pbo":
        limits = list(p["limits"])
        for i, (v, f) in enumerate(zip(limits, FIELDS)):
            if not v:
                continue
            live = tele[f[4]]
            if abs(live - v) < 0.001:
                limits[i] = 0
            else:
                lines.append(f"{f[0]}   {live:g} → {v} {f[1]}")
        p = {**p, "limits": limits}
    if what != "rollback" and not lines:
        raise ValueError("The selected settings already match the CPU. No write is needed.")
    return p, lines


def execute(what, profile, groups, reviewed=None):
    co, tele = status(groups)
    profile, differences = proposed(what, profile, groups, co, tele)
    if reviewed is not None and differences != reviewed:
        raise ValueError("Live settings changed after review. Review them again.")
    args = plan(what, profile, len(groups), tele)
    preview(what, args)
    # Fixed, system-installed executable. No arbitrary flags, files or shell input.
    done = json.loads(call([PK, ZEN, *args, "--yes", "--json"], timeout=None))
    if done.get("applied") is not True or done.get("rolled_back") is not False:
        raise RuntimeError("ZenSMU could not confirm this operation. Read the live settings again.")
    try:
        new, observed = status(groups)
        if what == "co":
            wanted = [profile["all"]] * len(groups) if profile["curve"] == 1 else profile["per"]
            if new != wanted:
                raise ValueError("Curve readback differs from the requested offsets.")
        if what == "pbo":
            for v, field in zip(profile["limits"], FIELDS):
                if not v:
                    continue
                seen = observed.get(field[4])
                if (
                    type(seen) not in (float, int)
                    or not math.isfinite(seen)
                    or abs(seen - v) > (0.05 if field[0] == "Scalar" else 0.51)
                ):
                    raise ValueError(field[0] + " readback differs.")
    except Exception as e:
        raise RuntimeError(
            f"ZenSMU reported success but verification failed. Inspect live settings or use rollback. {e}"
        ) from e
    return new, observed


def telemetry():
    data = json.loads(call([ZEN, "telemetry", "--json"], timeout=3))
    if not isinstance(data, dict) or data.get("codename") != "granite-ridge":
        raise ValueError("Unrecognized telemetry platform")
    return data


def apply_igpu(target, groups, reviewed):
    checked(target, -25, 30)
    before, live = status(groups)
    if (
        not before
        or live.get("locked")
        or type(reviewed) is not int
        or live.get("igpu") != reviewed
    ):
        raise ValueError("Integrated GPU readback changed or unavailable. Review again.")
    if target == reviewed:
        raise ValueError("Margin already active.")
    args = ["co", "set", "--igpu", str(target)]
    preview("igpu", args)
    done = json.loads(call([PK, ZEN, *args, "--yes", "--json"], timeout=None))
    if done.get("applied") is not True or done.get("rolled_back") is not False:
        raise RuntimeError("Integrated GPU update was not confirmed.")
    new, t = status(groups)
    if t.get("igpu") != target or new != before:
        raise RuntimeError("Curve readback differs after the update. Inspect the live settings.")
    return new, t
