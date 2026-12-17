import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import stat
import subprocess
import sys
import time

RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"]) / "noctalia-airplay"
CONTROL = str(RUNTIME / "control")
BASE = ["stdbuf", "-oL", "-eL", "uxplay", "-nh", "-fps", "60", "-vsync", "no"]
DEVICE_ID = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}")
REQUEST = re.compile(r"^connection request from (.*?) \([^\n]*\) with deviceID = ([0-9a-fA-F:]{17})$")


def personal_devices(devices):
    if not devices:
        raise ValueError("No devices")
    if not isinstance(devices, list) or not all(isinstance(d, str) for d in devices):
        raise ValueError("Invalid list")
    result = {}
    for row in devices:
        label, _, raw = row.rpartition("|")
        device = raw.strip().upper()
        if not DEVICE_ID.fullmatch(device) or "|" in label:
            raise ValueError("Invalid list")
        result.setdefault(device, label.strip())
    return result


def tcp_state(pid):
    # /proc/net is network-namespace wide. Match only sockets owned by this child.
    root = Path("/proc") / str(pid)
    inodes = set()
    for fd in (root / "fd").iterdir():
        try:
            link = os.readlink(fd)
        except FileNotFoundError:
            continue
        if link.startswith("socket:["):
            inodes.add(link[8:-1])
    states = set()
    for proto in ("tcp", "tcp6"):
        table = root / "net" / proto
        if table.exists():
            for row in table.read_text().splitlines()[1:]:
                fields = row.split()
                if fields[9] in inodes:
                    states.add(fields[3])
    return "01" in states, "08" in states  # ESTABLISHED, CLOSE_WAIT


def store_devices(rows):
    # Use the local Noctalia IPC socket so names and IDs never appear in process arguments.
    display = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
    address = RUNTIME.parent / f"noctalia-{display}.sock"
    key = 'plugin_settings."ashmitw/airplay".allowed_devices'
    value = json.dumps(rows, ensure_ascii=False)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as ipc:
        ipc.settimeout(2)
        ipc.connect(str(address))
        ipc.sendall(f"config-set {key} {value}".encode())
        ipc.shutdown(socket.SHUT_WR)
        with ipc.makefile("rb") as reply:
            return reply.readline().strip() == b"ok"


class Receiver:
    def __init__(self, config):
        self.config = config
        self.name = "AirPlay"
        self.child = None
        self.mode = "Off"
        self.state = "Off"
        self.retry = None

    def publish(self, state, code="", **extra):
        self.state = state
        print(json.dumps(dict(mode=self.mode, state=state, code=code, name=self.name, **extra)), flush=True)

    def stop(self):
        if self.child:
            self.child.terminate()
            try:
                self.child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
            self.child.stdout.close()
            self.child = None

    def switch(self, mode):
        self.stop()
        self.mode = mode
        self.retry = self.expiry = self.disconnect = self.clear = None
        self.probe = self.candidate = self.peer = None
        self.devices = {}
        self.used = False
        self.buffer = b""
        try:
            settings = json.loads(self.config.read_text())
            self.rows = settings.get("devices") or []
            name = settings["name"].strip()
            self.name = name if name and not name.startswith("-") and name.isprintable() else "AirPlay"
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            self.publish("Config error")
            return
        if mode == "Off":
            self.publish("Off")
            return
        self.publish("Starting")
        try:
            self.launch()
        except OSError:
            self.mode = "Off"
            self.expiry = None
            self.publish("Receiver failed")

    def launch(self):
        mode = self.mode
        args = BASE + ["-n", self.name]
        # Keep device IDs out of process listings. Enforce restriction even if the file fails to load.
        fd = os.memfd_create("airplay-options")
        try:
            if mode == "Personal":
                try:
                    self.devices = personal_devices(self.rows)
                except ValueError as error:
                    self.publish(str(error))
                    return
                os.write(fd, "".join(f"allow {device}\n" for device in self.devices).encode())
                os.lseek(fd, 0, os.SEEK_SET)
                args.append("-restrict")
            elif mode == "Discover":
                # Reject every request until the user explicitly adds a device.
                args.append("-restrict")
                self.expiry = time.monotonic() + 120
            elif mode == "Guest":
                args.append("-pw")
                self.expiry = time.monotonic() + 300
            else:
                raise ValueError("Unknown receiver mode")
            self.child = subprocess.Popen(
                args + ["-rc", f"/proc/self/fd/{fd}"], pass_fds=(fd,),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        finally:
            os.close(fd)

    def request(self, raw_name, device):
        if not DEVICE_ID.fullmatch(device):
            return
        name = "".join(c for c in raw_name if c.isprintable() and c != "|").strip()[:48] or "Phone"
        if self.mode == "Discover":
            if not self.candidate:
                self.candidate = (secrets.token_hex(8), device, name)
                self.publish("Review", token=self.candidate[0], device=device, label=name)
        elif self.mode == "Guest" or device in self.devices:
            self.peer = self.devices.get(device) or name
            self.used = True
            if self.state == "Connected":
                self.publish("Connected", label=self.peer)

    def approve(self, token):
        if not self.candidate or self.candidate[0] != token or time.monotonic() >= self.expiry:
            return
        _, device, name = self.candidate
        try:
            stored = personal_devices(self.rows) if self.rows else {}
            if device in stored:
                self.switch("Personal")
                return
            if store_devices(self.rows + [f"{name} | {device}"]):
                self.candidate = None
                self.expiry = time.monotonic() + 5
                self.publish("Saving")
                return
        except (ValueError, OSError):
            pass
        self.candidate = None
        self.publish("Save failed")

    def line(self, line):
        line = line.strip()
        if "Initialized server socket(s)" in line and self.state == "Starting":
            self.publish("Listening")
        if match := REQUEST.fullmatch(line):
            self.request(match[1], match[2].upper())
            if self.mode != "Discover":
                self.probe = time.monotonic() + 2
            return
        if self.mode == "Discover":
            return
        if line.startswith(("Accepted ", "Connection closed on socket", "connection request from ")):
            self.probe = time.monotonic() + 2
        if self.mode == "Guest" and self.state != "Connected":
            if match := re.search(r'ENTER PIN = "(\d{4})" AS AIRPLAY PASSWORD', line):
                self.clear = time.monotonic() + 60
                self.publish("Pairing", match[1])
        if line.startswith(("begin video stream wxh", "start audio connection",
                            "Client authentication success", "Mirroring initialized successfully")):
            self.clear = self.expiry = self.disconnect = None
            self.used = True
            self.probe = time.monotonic() + 2
            self.publish("Connected", **({"label": self.peer} if self.peer else {}))
        if "lost connection with client" in line:
            self.probe = time.monotonic() + 1

    def check_idle(self, now):
        try:
            active, stale = tcp_state(self.child.pid)
        except OSError:
            self.probe = now + 3
            return
        if active:
            if self.mode == "Personal" and self.peer and self.state == "Listening":
                self.publish("Connected", label=self.peer)
            self.disconnect = None
            self.probe = now + 3
        elif self.used or stale:
            # A session can open a new socket between requests. Recheck after a grace period.
            if self.disconnect is None:
                self.disconnect = now + 2
                self.probe = None
            else:
                self.switch("Personal")
        else:
            self.probe = self.disconnect = None

    def tick(self):
        now = time.monotonic()
        if (self.retry and now >= self.retry) or (self.expiry and now >= self.expiry):
            self.switch("Personal")
        elif (self.disconnect and now >= self.disconnect) or (self.probe and now >= self.probe):
            self.check_idle(now)
        elif self.clear and now >= self.clear:
            self.clear = None
            self.publish("Listening")

    def run(self, control):
        poll = select.poll()
        # A closed stream means Noctalia unloaded the plugin, even on a shell crash.
        poll.register(sys.stdout, 0)
        poll.register(control, select.POLLIN)
        self.switch("Personal")
        while True:
            pipe = self.child.stdout if self.child else None
            if pipe:
                poll.register(pipe, select.POLLIN)
            deadlines = [d for d in (self.retry, self.expiry, self.disconnect, self.clear, self.probe) if d]
            timeout = max(0, int((min(deadlines) - time.monotonic()) * 1000) + 1) if deadlines else None
            events = dict(poll.poll(timeout))
            if pipe:
                poll.unregister(pipe)
            if sys.stdout.fileno() in events:
                return
            if pipe and pipe.fileno() in events:
                data = os.read(pipe.fileno(), 65536)
                if data:
                    *lines, self.buffer = (self.buffer + data).split(b"\n")
                    for line in lines:
                        self.line(line.decode(errors="replace"))
                else:
                    self.switch("Off")
                    self.publish("Receiver failed")
                    self.retry = time.monotonic() + 10
            if control.fileno() in events:
                cmd = control.recv(32).decode(errors="ignore")
                if cmd.startswith("Allow:"):
                    self.approve(cmd[6:])
                elif cmd == "Reload":
                    self.switch("Personal" if self.mode == "Discover" else self.mode)
                elif cmd == "Off" or (self.state != "Connected" and cmd in ("Personal", "Guest", "Discover")):
                    self.switch(cmd)
            self.tick()


def main():
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as control:
        if len(sys.argv) == 2:
            control.sendto(sys.argv[1].encode(), CONTROL)
            return
        if len(sys.argv) != 3 or sys.argv[1] != "--config":
            raise SystemExit("Expected --config PATH or a receiver command")
        RUNTIME.mkdir(mode=0o700, exist_ok=True)
        info = RUNTIME.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SystemExit("Unsafe AirPlay runtime directory")
        with (RUNTIME / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            Path(CONTROL).unlink(missing_ok=True)
            control.bind(CONTROL)
            receiver = Receiver(Path(sys.argv[2]))
            signal.signal(signal.SIGTERM, lambda *_: sys.exit())
            try:
                receiver.run(control)
            finally:
                receiver.stop()
                Path(CONTROL).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
