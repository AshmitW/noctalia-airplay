import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import unittest

HELPER = Path(__file__).parent / "airplay/receiver.py"
FAKE = """#!/usr/bin/python3
import sys, time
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
else:
    assert '-restrict' in sys.argv
    assert options == ["allow 02:00:00:00:00:AA", "allow 02:00:00:00:00:BB"]
    print("Initialized server socket(s)", flush=True)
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
                        PATH=tmp.name + ":" + os.environ["PATH"])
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

    def expect(self, mode, state, code=""):
        self.assertTrue(select.select([self.proc.stdout], [], [], 4)[0], state)
        self.assertEqual(json.loads(self.proc.stdout.readline()),
                         dict(mode=mode, state=state, code=code, name="Test TV"))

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


if __name__ == "__main__":
    unittest.main()
