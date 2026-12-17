import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import time

RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"]) / "noctalia-airplay"
CONTROL = str(RUNTIME / "control")
BASE = ["stdbuf", "-oL", "-eL", "uxplay", "-nh", "-fps", "60", "-vsync", "no"]
DEVICE_ID = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}")


def personal_ids(devices):
    if not devices:
        raise ValueError("No devices")
    if not isinstance(devices, list) or not all(isinstance(d, str) for d in devices):
        raise ValueError("Invalid list")
    ids = list(dict.fromkeys(d.strip().upper() for d in devices))
    if not all(DEVICE_ID.fullmatch(d) for d in ids):
        raise ValueError("Invalid list")
    return ids


class Receiver:
    def __init__(self, config):
        self.config = config
        self.name = 'AirPlay'
        self.child = None
        self.mode = "Off"
        self.state = "Off"
        self.retry = None

    def publish(self, state, code=""):
        self.state = state
        print(json.dumps(dict(mode=self.mode, state=state, code=code, name=self.name)), flush=True)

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
        self.clients = set()
        self.buffer = b""
        try:
            settings = json.loads(self.config.read_text())
            name = settings["name"].strip()
            self.name = name if name and not name.startswith("-") and name.isprintable() else "AirPlay"
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            self.publish("Config error")
            return
        if mode == "Off":
            self.publish("Off")
            return
        self.publish("Starting")
        args = BASE + ["-n", self.name]
        # Keep device IDs out of process listings. Enforce restriction even if the file fails to load.
        fd = os.memfd_create("airplay-options")
        try:
            if mode == "Personal":
                try:
                    ids = personal_ids(settings.get("devices"))
                except ValueError as error:
                    self.publish(str(error))
                    return
                os.write(fd, "".join(f"allow {device}\n" for device in ids).encode())
                os.lseek(fd, 0, os.SEEK_SET)
                args.append("-restrict")
            else:
                args.append("-pw")
                self.expiry = time.monotonic() + 300
            self.child = subprocess.Popen(
                args + ["-rc", f"/proc/self/fd/{fd}"], pass_fds=(fd,),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        finally:
            os.close(fd)

    def line(self, line):
        if "Initialized server socket(s)" in line and self.state == "Starting":
            self.publish("Listening")
        if match := re.search(r"Accepted \S+ client on socket (\d+)", line):
            self.clients.add(match[1])
        if match := re.search(r"Connection closed on socket (\d+)", line):
            self.clients.discard(match[1])
            if not self.clients and self.state == "Connected":
                self.disconnect = time.monotonic() + 1
        if self.mode == "Guest" and self.state != "Connected":
            if match := re.search(r'ENTER PIN = "(\d{4})" AS AIRPLAY PASSWORD', line):
                self.clear = time.monotonic() + 60
                self.publish("Pairing", match[1])
        if any(s in line for s in ("begin video stream wxh", "start audio connection", "Client authentication success")):
            self.clear = self.expiry = self.disconnect = None
            self.publish("Connected")
        if "lost connection with client" in line and self.state == "Connected":
            self.disconnect = time.monotonic() + 1

    def tick(self):
        now = time.monotonic()
        if self.retry and now >= self.retry or self.expiry and now >= self.expiry:
            self.switch("Personal")
        elif self.disconnect and now >= self.disconnect:
            # Drop the decoder context after each session, including Personal sessions.
            self.switch("Personal")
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
            deadlines = [d for d in (self.retry, self.expiry, self.disconnect, self.clear) if d]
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
                if cmd == "Reload":
                    self.switch(self.mode)
                elif cmd == "Off" or (self.state != "Connected" and cmd in ("Personal", "Guest")):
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
        with (RUNTIME / "lock").open("w") as lock:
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
