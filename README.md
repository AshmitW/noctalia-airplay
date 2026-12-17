# Noctalia AirPlay

A Noctalia bar widget for mirroring personal and guest devices through [UxPlay](https://github.com/FDH2/UxPlay). See the [plugin guide](airplay/README.md) for setup, controls, dependencies and privacy considerations.

For local development, add this checkout as a path source in Noctalia, enable `ashmitw/airplay`, then add its status widget. Keep the root catalog metadata in sync with the plugin manifest.

Run `python3 test.py -v` for isolated tests using simulated UxPlay, Unix sockets and loopback TCP. Run `noctalia plugins lint airplay` for manifest validation. Only the `airplay/` directory is distributed through a community store submission.

## Credits

[UxPlay](https://github.com/FDH2/UxPlay) powers AirPlay mirroring and audio. Thanks to [antimof](https://github.com/antimof) for creating UxPlay and to [FDH2](https://github.com/FDH2) and the other contributors for continuing its development. UxPlay is licensed under [GPL-3.0](https://github.com/FDH2/UxPlay/blob/master/LICENSE).
