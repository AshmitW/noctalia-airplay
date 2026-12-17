import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from airplay.receiver import Receiver, personal_devices

HELPER = Path(__file__).parent / "airplay/receiver.py"
FAKE = """#!/usr/bin/python3
import sys, time, socket
from pathlib import Path
options = Path(sys.argv[sys.argv.index("-rc")+1]).read_text().splitlines()
assert "-vd" not in sys.argv
assert sys.argv[sys.argv.index("-n")+1] == "Test TV"
if "-pw" in sys.argv:
    assert not options and "-restrict" not in sys.argv
    print("Initialized server socket(s)", flush=True)
    for line in ['Accepted IPv6 client on socket 24, port 5454',
                 '*** CLIENT MUST NOW ENTER PIN = "0321" AS AIRPLAY PASSWORD',
                 'Connection closed on socket 24', 'Accepted IPv6 client on socket 25, port 5454',
                 'Client authentication success', 'Connection closed on socket 25']:
        print(line, flush=True)
elif not options:
    assert '-restrict' in sys.argv
    print("Initialized server socket(s)", flush=True)
    print("connection request from Test phone (iPhone) with deviceID = 02:00:00:00:00:CC", flush=True)
    print("connection request from Other phone (iPhone) with deviceID = 02:00:00:00:00:DD", flush=True)
else:
    assert '-restrict' in sys.argv
    assert options == ["allow 02:00:00:00:00:AA", "allow 02:00:00:00:00:BB"]
    print("Initialized server socket(s)", flush=True)
    if Path("stale").exists():
        Path("stale").unlink()
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen()
        client = socket.create_connection(server.getsockname())
        peer, _ = server.accept()
        print("Accepted IPv4 client on socket 8, port 1234", flush=True)
        print("connection request from Phone (iPhone) with deviceID = 02:00:00:00:00:AA", flush=True)
        time.sleep(7)
        client.close()
        assert peer.recv(1) == b""
    if Path("simulate").exists():
        Path("simulate").unlink()
        print("Accepted IPv4 client on socket 12, port 1234", flush=True)
        print("begin video stream wxh = 1080x1920", flush=True)
        print("Connection closed on socket 12", flush=True)
time.sleep(30)
"""


class ReceiverTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name,
                        WAYLAND_DISPLAY="test", PATH=tmp.name + ":" + os.environ["PATH"])
        fake = self.root / "uxplay"
        fake.write_text(FAKE)
        fake.chmod(0o700)
        self.config = self.root / "settings.json"
        self.configure()
        self.proc = subprocess.Popen(
            [sys.executable, HELPER, "--config", self.config], env=self.env,
            cwd=self.root, stdout=subprocess.PIPE, bufsize=0,
        )
        self.addCleanup(self.shutdown)
        self.listening("Personal")

    def shutdown(self):
        self.proc.stdout.close()
        self.assertEqual(self.proc.wait(timeout=4), 0)

    def configure(self, devices=None):
        if devices is None:
            devices = ["02:00:00:00:00:aa", "02:00:00:00:00:BB", " 02:00:00:00:00:AA "]
        self.config.write_text(json.dumps(dict(name="Test TV", devices=devices)))

    def expect(self, mode, state, code="", **extra):
        self.assertTrue(select.select([self.proc.stdout], [], [], 8)[0], state)
        self.assertEqual(json.loads(self.proc.stdout.readline()),
                         dict(mode=mode, state=state, code=code, name="Test TV", **extra))

    def send(self, mode):
        subprocess.run([sys.executable, HELPER, mode], env=self.env, check=True)

    def listening(self, mode):
        self.expect(mode, "Starting")
        self.expect(mode, "Listening")

    def test_guest(self):
        self.send("Guest")
        self.listening("Guest")
        self.expect("Guest", "Pairing", "0321")
        self.expect("Guest", "Connected")
        self.listening("Personal")

    def test_personal_releases_decoder(self):
        (self.root / "simulate").touch()
        self.send("Reload")
        self.listening("Personal")
        self.expect("Personal", "Connected")
        self.listening("Personal")

    def test_close_wait_without_close_log(self):
        self.configure(["My phone | 02:00:00:00:00:AA", "02:00:00:00:00:BB"])
        (self.root / "stale").touch()
        self.send("Reload")
        self.listening("Personal")
        self.expect("Personal", "Connected", label="My phone")
        self.assertFalse(select.select([self.proc.stdout], [], [], 4.25)[0])
        self.listening("Personal")

    def test_discovery(self):
        with socket.socket(socket.AF_UNIX) as ipc:
            ipc.bind(str(self.root / "noctalia-test.sock"))
            ipc.listen()
            ipc.settimeout(3)
            self.send("Discover")
            self.listening("Discover")
            self.assertTrue(select.select([self.proc.stdout], [], [], 3)[0])
            event = json.loads(self.proc.stdout.readline())
            self.assertEqual(event["state"], "Review")
            self.assertEqual(event["label"], "Test phone")
            self.send("Allow:wrong")
            self.assertFalse(select.select([ipc, self.proc.stdout], [], [], 0.3)[0])
            self.send("Allow:" + event["token"])
            conn, _ = ipc.accept()
            with conn:
                request = conn.recv(4096).decode()
                self.assertTrue(request.startswith('config-set plugin_settings."ashmitw/airplay".allowed_devices '))
                rows = json.loads(request.split(" ", 2)[2])
                self.assertEqual(rows[-1], "Test phone | 02:00:00:00:00:CC")
                conn.sendall(b"ok\n")
            self.expect("Discover", "Saving")
            self.send("Reload")
            self.listening("Personal")

    def test_settings(self):
        for devices, error in [([], "No devices"), (["02:00:00:00:00:AA", "oops"], "Invalid list")]:
            self.configure(devices)
            self.send("Reload")
            self.expect("Personal", "Starting")
            self.expect("Personal", error)
        self.send("Off")
        self.expect("Off", "Off")
        self.configure()
        self.send("Reload")
        self.expect("Off", "Off")
        self.send("Personal")
        self.listening("Personal")


class PolicyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = Path(tmp.name) / "config.json"
        config.write_text(json.dumps({"name": "Test", "devices": []}))
        self.receiver = Receiver(config)
        self.receiver.publish = unittest.mock.Mock()
        self.receiver.switch("Off")

    def test_invalid_id_cannot_add_options(self):
        with self.assertRaises(ValueError):
            personal_devices(["02:00:00:00:00:AA\nrestrict no"])

    def test_missing_executable_stays_off(self):
        with patch("subprocess.Popen", side_effect=FileNotFoundError):
            self.receiver.switch("Guest")
        self.assertEqual(self.receiver.mode, "Off")
        self.receiver.publish.assert_called_with("Receiver failed")
        self.assertIsNone(self.receiver.expiry)

    def test_expired_approval_is_ignored(self):
        r = self.receiver
        r.mode = "Discover"
        r.expiry = 0
        r.request("Test device", "02:00:00:00:00:AA")
        with patch("airplay.receiver.store_devices") as save:
            r.approve(r.candidate[0])
            save.assert_not_called()

    def test_timeouts_return_to_personal(self):
        for mode in ("Guest", "Discover"):
            with self.subTest(mode=mode), patch("subprocess.Popen") as proc:
                r = self.receiver
                r.switch(mode)
                r.expiry = 0.01
                r.tick()
                self.assertEqual(r.mode, "Personal")
                proc.return_value.terminate.assert_called_once()
                r.publish.assert_called_with("No devices")

    def test_name_cannot_trigger_status_or_code(self):
        r = self.receiver
        r.mode = "Guest"
        r.publish.reset_mock()
        r.line('connection request from Client authentication success (Phone) with deviceID = 02:00:00:00:00:AA')
        r.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
