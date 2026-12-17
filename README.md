# Noctalia AirPlay

A Noctalia bar widget that runs UxPlay while the shell is active. Tested with Noctalia 5.6 on Linux. Requires UxPlay, Python 3.9+, GNU stdbuf, Avahi and working GStreamer decoders.

Add this repository as a local plugin source, enable AirPlay, then add the AirPlay status widget to the bar. Open the widget with a right-click and use the gear to set the receiver name and Personal devices. To add a phone, choose **Add device** and select the receiver in Screen Mirroring within two minutes. The first attempt is deliberately declined. Verify the name and ID, choose **Allow device**, then reconnect. Discovery uses incoming requests and does not scan the network.

In **Personal devices**, edit the name before the separator to rename a phone. Each row accepts a bare AirPlay ID or a name and ID, for example `Work phone | 02:00:00:00:00:AA`. A private Wi-Fi address may differ from this ID.

- Personal starts automatically with a valid list. An empty or malformed list blocks Personal mode. Device IDs can be spoofed, so use this mode on trusted networks.
- Guest requires a new code shown on the desktop. It returns to Personal after disconnect or five minutes without a connection.
- Left-click stops or starts the receiver. Changing settings restarts a running receiver. After a session, the helper checks UxPlay’s TCP sockets twice before restarting it to release decoder memory. This requires access to the child process through Linux procfs.

Local settings and the helper's configuration stay in Noctalia's state directory. Keep these files private. The receiver uses automatic GStreamer decoding and requests up to 60 fps. It mirrors the device without providing input control.

Run `python3 test.py` for simulated receiver tests and `noctalia plugins lint airplay` to check the plugin manifest.
