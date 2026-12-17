# AirPlay

Mirror an iPhone or iPad on Linux, with audio, using [UxPlay](https://github.com/FDH2/UxPlay). Keep a list of personal devices or let a guest connect with a temporary code. The sender controls playback and input.

## Plugin

| Field | Value |
| --- | --- |
| ID | `ashmitw/airplay` |
| Entries | Bar widget `status`, panel `AirPlay`, service `receiver` |

## Requirements

- Install `uxplay` (tested with 1.73.7), `python3` (3.9+ with Linux memfd support) and GNU `stdbuf` from coreutils on your PATH.
- UxPlay needs working local network discovery (usually Avahi), GStreamer video and audio decoders, and a network that allows AirPlay traffic between the devices. Check that plain UxPlay works before enabling the plugin. Stop any standalone receiver first.
- The helper reads its child process's socket information through Linux procfs. Hardware decoding is optional.

## Usage

1. Enable the plugin and add the AirPlay status widget to your bar. The receiver service starts in Personal mode. With no allowed devices it waits for you to add one.
2. Right-click the widget and select **Add device**. On your phone, open **Screen Mirroring** and choose the receiver within two minutes. The first attempt is intentionally refused.
3. Check the name and ID on the computer. Select **Allow device** only for a request you recognize, then connect again from the phone. Cancel to discard the request.
4. To share temporarily, choose **Guest** and have the guest select the receiver. Enter the code shown on the computer. The panel keeps the code visible for up to a minute. Guest mode returns to Personal after disconnect or five minutes without a connection.

Left-click to stop the receiver or start Personal mode. Right-click to see the connection state and open settings. To toggle the panel from a terminal, run

```sh
noctalia msg panel-toggle ashmitw/airplay:AirPlay
```

## Settings

| Setting | Default | Effect |
| --- | --- | --- |
| Receiver name (`receiver_name`) | AirPlay | Name shown in Screen Mirroring. |
| Personal devices (`allowed_devices`) | Empty | One AirPlay ID per row. Use a bare ID or `Tablet \| 02:00:00:00:00:AA`. Edit the name before the separator to rename a device. Remove its row to revoke access. |

An empty or malformed list blocks Personal mode. The AirPlay ID can differ from the private Wi-Fi address. Changing receiver settings restarts an active receiver and interrupts mirroring.

## Notes

- Use a trusted network. Personal mode checks self-reported IDs, which can be imitated. Discovery listens for incoming requests. Guest codes appear on screen, so take care when sharing your desktop.
- Noctalia saves names and IDs locally. The helper reads a copy in the plugin data directory (`receiver.json`). It uses a lock and a control socket under `$XDG_RUNTIME_DIR/noctalia-airplay/` and writes approved IDs through local Noctalia IPC.
- The service runs a Python helper and a single UxPlay child with line-buffered output. UxPlay advertises the receiver on the LAN, opens the video window and handles audio. It requests up to 60 fps with automatic decoding. Disabling timestamp synchronization favors responsiveness and may cause audio drift.
- After the last connection closes, the helper checks twice before restarting UxPlay to release decoder resources. The receiver may disappear from the device list briefly.

## Credits

[UxPlay](https://github.com/FDH2/UxPlay) powers AirPlay mirroring and audio. Thanks to [antimof](https://github.com/antimof) for creating UxPlay and to [FDH2](https://github.com/FDH2) and the other contributors for continuing its development. UxPlay is licensed under [GPL-3.0](https://github.com/FDH2/UxPlay/blob/master/LICENSE).
