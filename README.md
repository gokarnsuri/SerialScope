# SerialScope

**See beyond the serial monitor.**

SerialScope turns newline-delimited streams from Arduino, ESP32, Raspberry Pi and other serial devices into live dashboards. No chart configuration or cloud account required.

![SerialScope running in simulated mode](assets/dashboard.png)

## What you can do

- Connect multiple serial ports, each with its own baud rate.
- Automatically discover numeric fields in JSON, key-value, lists and scalar readings.
- Plot signals in separate real-time charts; select visible signals, adjust the time window, freeze plots or inspect their values.
- Inspect incoming and outgoing messages in a searchable terminal.
- Transmit text commands with adjustable line endings.
- Record JSONL sessions and replay them at 0.25×–10× speed.
- Export a CSV buffer with timestamps, source, direction, values and raw data.
- Test without hardware using the explicitly labelled simulator.
- Switch light/dark themes and load trusted Python parser extensions.

Every stream carries its origin: **LIVE** (physical serial transport), **SIMULATED** (built-in generated data), or **REPLAY** (recorded event). A LIVE label indicates where bytes arrived from, not whether they are verified measurements.

## Quick start

Use Python 3.10–3.13 (3.12 recommended). Download or clone this repository and open its folder in a terminal.

On Windows, double-click `start_windows.bat` for automatic first-run setup (Python must already be installed). On macOS / Linux, run `sh start_unix.sh`. Both launchers accept `--demo` when run from a terminal.

**Windows (PowerShell):**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --demo
```

**macOS / Linux:**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --demo
```

The `--demo` option starts the simulated environmental data stream. Leave it off to start with an empty dashboard. You can also install locally with `pip install .` and run `serialscope`.

### Connect your first device

1. Connect the board via its USB serial interface, and close any other serial monitor using that port.
2. Open SerialScope and plug in your device if it is not connected yet. The port selector refreshes automatically every second; choose the port and matching baud rate, then click **Connect**. Use **Scan** to refresh manually.
3. Send a supported payload terminated by a newline (LF or CRLF). A graph appears as soon as a numeric field is found.
4. Open **Serial terminal** for raw traffic. Select a connected port before sending commands.

On Linux you may need permission to access serial devices; follow your distribution's serial-port access instructions instead of running the application as root. If no port is listed, verify the cable supports data and that the correct board driver is installed.

## Supported formats

| Stream format | Example | Detected fields |
| --- | --- | --- |
| JSON object | `{"temp":24.5,"humidity":52}` | temp, humidity |
| Nested JSON | `{"sensor":{"x":1.2,"y":-0.3}}` | sensor.x, sensor.y |
| JSON array | `[12,34,56]` | ch1, ch2, ch3 |
| Key/value | `temp:24.5,humidity=52` | temp, humidity |
| Numeric CSV | `24.5,52,1013` | ch1, ch2, ch3 |
| Scalar | `42.8` | value |
| Arbitrary text | `Device booted` | terminal only |

JSON strings, nulls, booleans, NaN and infinity are not charted. Numeric fields should retain stable names and consistent units. SerialScope does not infer units or convert measurements automatically. Physical ports are opened as standard 8N1 serial.

See [examples/arduino_demo](examples/arduino_demo/) and [examples/esp32_demo](examples/esp32_demo/) for synthetic example firmware. Both use 115200 baud. Their `demo_*` names explicitly identify the generated data.

## Record and replay

Open **Session studio**, choose **Start recording**, and select a JSONL destination. Incoming and outgoing traffic is written as it arrives. Stop recording before opening that same capture. Open an existing session, choose a speed, and press Play. Restart rewinds the selected replay while leaving live and simulator data alone.

Try the included [sample session](examples/sample-session.jsonl) without connecting anything. All replay events are labelled separately from physical traffic.

The live CSV export contains up to the latest 10,000 events. A full-length capture is preserved in the JSONL file instead; recording is not limited by the memory buffer.

## Extend the parser

Create a Python module containing a function:

```python
def parse(line):
    parts = line.split("|")
    if len(parts) == 3 and parts[0] == "SENSOR":
        return {parts[1]: float(parts[2])}
    return None
```

Load it in Settings or run `python main.py --parser plugins/pipe_format.py`. Return a mapping of finite numbers, or `None` to let the next parser handle the line. Built-in parsing is the fallback. **Only load Python plugins you trust**; they execute locally with your account's permissions.

## Development

```text
SerialScope/
├── serialscope/
│   ├── core/      # parser, serial transport, bounded data store, sessions
│   ├── ui/        # PySide6 views, theme, PyQtGraph charts
│   └── app.py
├── examples/      # Arduino, ESP32, recorded demo
├── plugins/       # example extension
├── tests/         # core, loopback, desktop smoke tests
├── .github/       # CI and desktop distribution workflows
└── main.py
```

Run the test suite after installing the requirements:

```bash
python -m unittest discover -s tests -v
```

For headless Linux testing, set `QT_QPA_PLATFORM=offscreen`. Qt still needs its graphics libraries to load. On a minimal Ubuntu or Debian system, install them before running the tests.

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends libegl1 libgl1 libxkbcommon0
```

Linux also has a pseudo-terminal integration test when PTYs are available.

### Build a standalone distribution

```bash
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --windowed --onedir --name SerialScope main.py
```

The output is in `dist/`. Build separately on each target operating system. The included GitHub Actions workflow generates Windows, macOS and Linux build artifacts when manually run or when a version tag is pushed. Builds are unsigned; artifacts are not installer packages. The workflow is supplied for future execution on GitHub.

## Technical limits

- Up to 128 unique mode/source/field combinations, 64 numeric fields per packet, and 12 visible charts.
- Retains 10,000 points per signal and 10,000 events; the terminal renders up to 5,000 lines.
- Expects UTF-8 newline-delimited serial messages, not arbitrary binary protocols.
- For everyday prototyping and debugging, not certified test instrumentation or safety-critical monitoring.
- High-throughput streams may require a dedicated threaded acquisition backend in a future release.

## Milestones

- **v1:** Serial port acquisition, parsing, live visualization and simulation.
- **v2:** Terminal transmission, filtering, history and recording.
- **v3:** Multiple devices, configurable dashboard, session replay, parser extensions, themes and build automation.

The current v3.0.1 source tree includes automatic hot-plug detection plus all v3 features. See [CHANGELOG.md](CHANGELOG.md).

## License

MIT — see [LICENSE](LICENSE). Third-party dependencies retain their own licenses.
