# Noctalia AirPlay

A Noctalia bar widget that runs UxPlay while the shell is active. Tested with Noctalia 5.6 on Linux. Requires UxPlay, Python 3.9+, GNU stdbuf, Avahi and working GStreamer decoders.

Add this repository as a local plugin source, enable AirPlay, then add the AirPlay status widget to the bar. Open the widget with a right-click and use the gear to set the receiver name and Personal devices. Enter one AirPlay device ID per row, for example `02:00:00:00:00:AA`. UxPlay prints the device ID when a client requests a connection. A private Wi-Fi address may differ from this ID.

- Personal starts automatically with a valid list. An empty or malformed list blocks Personal mode. Device IDs can be spoofed, so use this mode on trusted networks.
- Guest requires a new code shown on the desktop. It returns to Personal after disconnect or five minutes without a connection.
- Left-click stops or starts the receiver. Changing settings restarts a running receiver. A disconnect also restarts UxPlay to release decoder resources.

Local settings and the helper's configuration stay in Noctalia's state directory. Keep these files private. The receiver uses automatic GStreamer decoding and requests up to 60 fps. It mirrors the device without providing input control.

Run `python3 test.py` for simulated receiver tests and `noctalia plugins lint airplay` to check the plugin manifest.
