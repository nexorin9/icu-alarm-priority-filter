# ICU Alarm Priority Filter

## Project Overview

The ICU Alarm Priority Filter helps ICU nurses quickly identify high-risk alarms from massive monitor alarm streams, reducing missed alarm risk and improving response efficiency.

## Core Modules

1. **Data Collector Module (collector)**: Collects alarm data from simulated/real monitors, supports WebSocket reception; includes protocol adapter layer (HL7/IEEE 11073)
2. **Alarm Rule Engine (engine)**: Multi-parameter weighted priority algorithm (level×0.4 + duration×0.3 + vital sign deviation×0.3); supports hot rule updates
3. **Priority Router & Deduplication Module (router)**: Merges similar alarms (same patient, same type within 5 minutes), filters low-risk alarms, TOP3 sorting
4. **Web Dashboard Module (web)**: WebSocket real-time push, TOP3 list rendering, mobile alert cards

## Target Users

- **ICU Nurses**: 24-hour shifts, need to quickly identify high-risk alarms
- **Head Nurse**: Daily rounds, view alarm statistics
- **Duty Physician**: Receives high-risk alarm notifications anytime

## Tech Stack

- **Backend**: Node.js (real-time data stream processing, WebSocket) + Python (alarm rule engine)
- **Frontend**: Lightweight web page
- **Real-time Queue**: In-memory simulation (optional Redis)

## Installation

```bash
# Install Node.js dependencies
npm install

# Install Python dependencies
pip install -r requirements.txt
```

## Usage

### CLI Mode

```bash
# Import alarm data
node src/cli/alarm_cli.js load-file data/mock_alarms.json

# Process alarms and output TOP3
node src/cli/alarm_cli.js process

# Start WebSocket server
node src/cli/alarm_cli.js serve

# View statistics
node src/cli/alarm-cli.js stats
```

### Web Dashboard

After starting the service, access `src/web/index.html` to view the real-time TOP3 alarm list.

## Data Format

Alarm data uses JSON format with the following fields:

| Field | Type | Description |
|-------|------|-------------|
| id | string | Unique alarm identifier |
| bedId | string | Bed number |
| alarmType | string | Alarm type |
| alarmLevel | string | Alarm level (high/medium/low) |
| duration | number | Duration (minutes) |
| vitals | object | Vital sign parameters |
| timestamp | string | Timestamp (ISO 8601) |

## Priority Calculation Formula

```
Priority Score = level weight×0.4 + duration weight×0.3 + vital sign deviation×0.3
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
