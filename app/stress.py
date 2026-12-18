"""Run only the AMD CPU Stress Test package in a disposable mount/network namespace."""

from pathlib import Path
import hashlib, os, re, sys

HERE = (
    Path(sys.executable).resolve().parent.parent / "lib/ryzen-master"
    if __spec__ is not None and __spec__.origin == "frozen"
    else Path(__file__).resolve().parent
)
ROOT = HERE / "stress"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ryzen-master-5621"
EXPECTED = {
    "Stress.exe": "7d8c118a35b580deff556dbd8876517fc2ce16731411a56cfa767378bedb0223",
    "libomp.dll": "c05d9b67333e90f7041c960906eb96382f0368283f5293811569406f99bcfa47",
    "rm-cst.dll": "a834e49677b93c5c1a4cd42b14ff6bb0e4cb44c4095ce856b27d661269092307",
    "rm-libblis.dll": "0d66c6e413eefac02ab58fcebc8e120985c0a1836fed502ca2582bf6bd91d478",
    "rm-libflame.dll": "f6f3388434f5585c68a0bd92dc5e4217b6883b123fd61965d267f1135e810146",
    "rm-libutils.dll": "9828f361f37d336d1632650a5ea5a464a264178b279c4b3dac882945d920d280",
}


def proton():
    for base in (Path.home() / ".steam/steam", Path.home() / ".local/share/Steam"):
        wine = base / "steamapps/common/Proton - Experimental/files/bin/wine"
        if wine.is_file():
            return wine.parent.parent.resolve()
    return None


def available():
    if not Path("/usr/bin/bwrap").is_file():
        return ""
    if proton():
        return "AMD CST via Proton"
    if os.path.isfile("/usr/bin/wine"):
        return "AMD CST via Wine"
    return ""


def command(choice, duration, thread, cpus, cache=CACHE):
    if not available():
        raise ValueError("Stress.exe needs Bubblewrap and Wine or Steam Proton Experimental.")
    if (
        type(choice) != int
        or choice not in (0, 1, 2)
        or type(duration) != int
        or not 1 <= duration <= 600
    ):
        raise ValueError("Invalid test parameters")
    if thread is not None and thread not in cpus:
        raise ValueError("Logical CPU unavailable")
    for name, expected in EXPECTED.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(
                "The extracted AMD stress package has changed. Rebuild from the original installer."
            )
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    p = proton()
    mount = ["--ro-bind", str(p), "/proton"] if p else []
    env = {
        "HOME": "/home/runner",
        "PATH": "/proton/bin:/usr/bin",
        "WINEPREFIX": "/home/runner/prefix",
        "WINEDLLOVERRIDES": "winemenubuilder.exe,mscoree,mshtml=",
        "WINEDEBUG": "-all,err+module",
        "LD_LIBRARY_PATH": "/proton/lib64" if p else "",
        "LC_ALL": "C",
    }
    if thread is not None:
        env.update(OMP_NUM_THREADS="1", BLIS_NUM_THREADS="1")
    mode = [2, 0, 1][choice]
    span = f"{thread}-{thread}" if thread is not None else f"{min(cpus)}-{max(cpus)}"
    if thread is None and sorted(cpus) != list(range(len(cpus))):
        raise ValueError("Choose an individual online logical CPU with this topology.")
    restrict = ["/usr/bin/taskset", "-c", str(thread)] if thread is not None else []
    return [
        *restrict,
        "/usr/bin/bwrap",
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/sbin",
        "/sbin",
        "--ro-bind",
        "/etc",
        "/etc",
        "--ro-bind",
        "/sys/devices/system/cpu",
        "/sys/devices/system/cpu",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        *mount,
        "--ro-bind",
        str(ROOT),
        "/app",
        "--bind",
        str(cache),
        "/home/runner",
        "--clearenv",
        *[v for k, data in env.items() for v in ("--setenv", k, data)],
        "--chdir",
        "/app",
        "/proton/bin/wine" if p else "/usr/bin/wine",
        "/app/Stress.exe",
        "--num-cores",
        span,
        "--time-limit",
        str(duration),
        "--stress-mode",
        str(mode),
        "--log-level",
        "2",
    ]


def passed(rc, output):
    return (
        rc == 0
        and bool(re.search(r"CPU Stress Test return code:\s*0\s*$", output, re.M))
        and "Stress testing error" not in output
    )
