---
description: tdc-live is a real-time browser dashboard of TimeDensityCandles for any Yahoo Finance ticker, showing POC drift, session TWAP/VWAP, value area and a time-at-price profile, with keyboard shortcuts and shareable URLs.
---

# Live dashboard (`tdc-live`)

`tdc-live` is an auto-refreshing browser dashboard of **today's trading session drawn as TimeDensityCandles**. It shows heatmap candles, the bar-to-bar POC drift, the running session TWAP (or VWAP), the session value area, and a session time-at-price profile. It works with any Yahoo Finance symbol, and detects each exchange's timezone, currency and session hours automatically.

![tdc-live dashboard for NVDA, light theme](assets/live-dashboard-light.png#only-light)
![tdc-live dashboard for NVDA, dark theme](assets/live-dashboard-dark.png#only-dark)

![Animated tour: switching views, toggling the theme and opening the reference drawer](assets/demo.gif)

## Usage

```bash
tdc-live AAPL
tdc-live SHOP.TO --tf 5min --view lines
tdc-live BTC-USD --vw --slope-deadband 0.25   # VWAP, wider flat band
tdc-live ^GSPC --snapshot spx.html --theme light   # write spx.html + spx.png and exit
```

A tab opens at `http://127.0.0.1:8789/`. If the port is busy, the next free one is used.

| Option | Default | Description |
| --- | --- | --- |
| `SYMBOL` | `SOXL.NE` | Yahoo ticker (`AAPL`, `SHOP.TO`, `VOD.L`, `7203.T`, `^GSPC`, `BTC-USD`, `EURUSD=X`, `ES=F`) |
| `--tf` | `15min` | TDC bar size: `5min`, `15min`, `30min` |
| `--view` | `clean` | `clean` (TDC + TWP), `lines` (TWP lines only), `full` (all diagnostics) |
| `--bins` | `20` | Density bins per bar |
| `--vw` | off | Volume-weight the profile (VWAP instead of TWAP) |
| `--slope-deadband` | `0.1` | TWAP slopes within ± this many bps/min count as flat |
| `--theme` | browser | `dark` or `light`; by default the page follows the OS |
| `--day` | latest | Open a past session (`YYYY-MM-DD`, about 30 days back) |
| `--refresh` | `15` | Auto-refresh seconds (`0` = paused) |
| `--port` / `--host` | `8789` / `127.0.0.1` | Server address |
| `--no-browser` | off | Don't open a browser tab |
| `--snapshot PATH` | none | Write a standalone HTML + PNG snapshot and exit |

## Reading the dashboard

- **Heatmap candles.** The darker or more saturated a band is, the more of the bar's time (or volume) traded there.
- **Gold markers and line.** Each bar's point of control (POC) and the drift between consecutive POCs.
- **Session TWAP line (blue / grey / orange).** The running session TWAP, or VWAP with `--vw`, coloured by its instant slope: blue while rising, grey while flat, orange while falling. Blue and orange are used instead of green and red so the line never blends into the teal and red candles, and the pair stays distinct for colour-blind readers.
- **Slope panel.** One bar per minute under the price chart showing the TWAP slope in basis points per minute. The grey band around zero is the flat band.
- **Right-hand profile.** The time-at-price histogram for the whole session. The highlighted band is the session value area.

## Instant TWAP slope

The slope is the one-minute change of the running average, scaled to basis points per minute so symbols of any price compare:

$$\text{slope}_t = \frac{\text{TWAP}_t - \text{TWAP}_{t-1}}{\text{TWAP}_{t-1}} \cdot \frac{10^4}{\Delta\text{minutes}}$$

A slope counts as **flat** when $|\text{slope}_t|$ is below the deadband (±0.1 bps/min by default; change it in Settings or with `--slope-deadband`). Since $\text{TWAP}_t - \text{TWAP}_{t-1} = (p_t - \text{TWAP}_{t-1})/t$, each new minute moves the average less as the day goes on. Read slopes against the minutes around them, not against the open. The first 10 minutes are excluded from the slope panel's scale so the opening swings don't flatten the rest of the day.

## Summary strip

| Tile | What it shows |
| --- | --- |
| Last price | Latest price (or the close of a past session) and the change against the previous close |
| TWAP slope | Current slope in bps/min, a rising / flat / falling badge and a 40-minute sparkline |
| Session TWAP | The running average and how far the last price sits above or below it |
| Session POC | The session's most-traded price and the distance to it |
| Range and value area | One rail from the day's low to high, with the value area (blue), POC (gold), TWAP and last price |
| Profile shape | Concentrated, Balanced or Spread out, from concentration, entropy and skew |

Every tile has an ⓘ button that opens the **reference drawer** at the matching entry. The drawer explains every chart layer, metric and control in plain English, with the formula behind it. Open it with ++g++, and search it as you type.

## In the page

- Type any ticker in the symbol box and press ++enter++. Recent symbols are suggested.
- Settings are stored in the URL, so you can bookmark or share a view.
- Auto-refresh pauses while the tab is hidden or the market is closed. Click the status pill to toggle it.

| Key | Action |
| --- | --- |
| ++slash++ | Change symbol |
| ++r++ | Refresh now |
| ++space++ | Pause or resume |
| ++1++ ++2++ ++3++ | Clean / Lines / Full view |
| ++bracket-left++ ++bracket-right++ | Smaller / larger TDC bar |
| ++arrow-left++ ++arrow-right++ ++l++ | Previous / next / latest session |
| ++t++ | Light or dark theme |
| ++g++ | Open or close the reference |
| ++f++ | Fullscreen chart |
| ++question++ | Show shortcuts |

!!! warning "Local use"
    The server has no authentication. Keep the default `--host 127.0.0.1` unless you are on a trusted network.
