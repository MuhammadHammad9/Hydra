# 11. UI and UX specification

## 11.1 Design principles

1. **One screen, one job.** Each phone state has exactly one primary action.
2. **Big and bright.** The phone is used with one thumb, in a dim room, while looking at the projector. The projector is read from the back of a classroom.
3. **Show the cloud working.** Every number on the board must move when the system moves.
4. **Honest labels.** Bots say BOT. Estimates say "model". Errors say what failed.
5. **No build step.** Each page is one HTML file with inline CSS and vanilla JavaScript (D-008).

## 11.2 Design tokens

Both pages share the same dark theme. Colours are CSS custom properties on `:root`.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0b1020` | Page background |
| `--surface` | `#141b33` | Cards, header |
| `--surface-2` | `#0f1630` | Node columns, nested panels |
| `--line` | `#2a3556` | Borders |
| `--text` | `#e8ecf5` | Primary text (contrast 16:1 on `--bg`) |
| `--muted` | `#8fa0c6` | Secondary text (contrast 7:1) |
| `--blue` | `#4dabff` | Primary action, ready pods |
| `--red` | `#ff4d4d` | Battle, breach, Pending pods |
| `--green` | `#4dff88` | Players win, healthy |
| `--yellow` | `#ffd24d` | Warmup, starting pods |
| `--purple` | `#c84dff` | Power-up |
| Player palette | `#ff4d4d #4dabff #ffd24d #4dff88 #c84dff #ff8c4d #4dfff0 #ff4dc4 #b6ff4d #f5f5f5` | One per player, repeating after 10 |

| Token group | Phone | Board (1920 px wide) |
|---|---|---|
| Font family | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` | same |
| Monospace | `ui-monospace, "SF Mono", Menlo, Consolas, monospace` for timers | same |
| Base size | 16 px | `clamp(16px, 1vw, 22px)` so the layout scales with width |
| Headline metric | 28 px, weight 800 | `2.2vw`, weight 800 |
| Body | 16 px | `1.05vw`, never below 18 px at 1920 |
| Label | 12 px, muted, uppercase letter spacing 0.04em | `0.8vw` |
| Radius | 12 px cards, 999 px chips, 50 percent for the fire button | 10 px cards |
| Spacing scale | 4, 8, 12, 16, 24, 32 | same, times 1.25 |
| Motion | 150 ms ease-out for state changes; 600 ms for dot flights | same |

## 11.3 Screen inventory

| ID | Screen | Route and state | Trigger into it | Primary action | Test |
|---|---|---|---|---|---|
| P1 | Join | `/play`, no stored player | First visit, 403, reset | Join the fight | TC-U-01 |
| P2 | Waiting room | `/play`, player stored, phase `lobby` or `over` before next round | After join, after reset round | none (wait) | TC-U-03 |
| P3 | Play | `/play`, phase `warmup` or `battle` | Host starts | Hold to fire | TC-U-04 |
| P4 | Result | `/play`, phase `over` | Round ends | none (read) | TC-U-09 |
| P5 | Rejoin / offline | `/play`, 403 or offline over 10 s | Error | Join again | TC-U-07, TC-U-08 |
| B1 | Lobby | `/board`, phase `lobby` | Page load, reset | none (QR visible) | TC-U-11 |
| B2 | Warmup | `/board`, phase `warmup` | Start | none | TC-U-12 |
| B3 | Battle (and finale variant) | `/board`, phase `battle` | t = 45 s | none | TC-U-12, TC-U-13 |
| B4 | Over | `/board`, phase `over` | Win or clock | Save results (host) | TC-U-09 |
| B5 | Degraded banner | any board state | Redis or Kubernetes read fails | none | TC-B-12 |
| H1 | Host bar | `/board?key=...` | URL | Start, Reset, Save | TC-U-19 |

## 11.4 UI flow map

![Figure 11.1: UI flow map](img/fig_uiflow.svg)

Transitions the phone page makes are driven only by `/lite` polling and API errors. The page never trusts local state beyond the stored player and the round id used to enable the power-up.

## 11.5 Phone screens

![Figure 11.2: Phone wireframes 1/2 (P1, P2, P3 warmup)](img/wf_phone_a.svg)

![Figure 11.3: Phone wireframes 2/2 (P3 battle with power-up, P4, P5)](img/wf_phone_b.svg)

### P1 Join

| Element | Spec | Behaviour |
|---|---|---|
| Title | "TAP STORM" 28 px, subtitle "You 5 vs the cloud" | `GAME_TITLE` from `/info` replaces the title text |
| Name field | `input type=text maxlength=16 autocomplete=off autocapitalize=words enterkeyhint=go`, 48 px high | Prefilled from the last stored name |
| Helper | "Letters, numbers, space, - and _ (max 16)" | Muted 12 px |
| Join button | Full width, 56 px, blue | Disabled while the request is in flight; Enter submits |
| Notice | "Bots are always labeled BOT-... Your taps send real requests to AWS." | Always visible |
| Error line | Red text under the button | 400: "Use letters or numbers in your name"; 503: "The game is full"; network: "Cannot reach the game. Check your connection." |

### P2 Waiting room

| Element | Spec |
|---|---|
| Phase chip | LOBBY (grey) |
| Identity | Colour dot and name, top right |
| Message | "Waiting for the host to start the round" |
| Player count | "5 players joined" with up to 10 coloured dots |
| How to win | Card: "Keep the cloud slow for 20 s. Use your power-up once. Stagger it!" |
| Practice | The fire button is disabled and labelled "FIRE (practice) disabled" in this version; practice is a COULD (it would burn real CPU in the lobby) |

### P3 Play

| Element | Spec | States |
|---|---|---|
| Phase chip | WARMUP (yellow) or BATTLE (red, white text) | Updated from `/lite` |
| Timer | `m:ss`, monospace, 16 px, right aligned | Counts down locally between polls, corrected on each poll |
| Breach bar | 6 px, red fill = `breach` | Text under it: "Breach 11 / 20 s  p95 640 ms"; in WARMUP "(not counted yet)" |
| Fire button | Circle, diameter `min(70vw, 300px)`, player colour, label HOLD / TO FIRE | See state machine below |
| Power-up button | Full width, 48 px, purple | "POWER-UP x5 (1 left)"; when used "POWER-UP ACTIVE 7 s" then "POWER-UP USED" |
| Stat tiles | Two tiles: Your score and rank, Cloud p95 | Update on poll and on fire responses |
| Haptics | `navigator.vibrate(8)` on press if supported | Off in reduced-motion mode |
| Wake lock | `navigator.wakeLock.request("screen")` on first press, released on `over` | Ignore failure |

**Fire button state machine**

| State | Visual | Enters when | Leaves when |
|---|---|---|---|
| DISABLED | Grey, label "WAIT" | Phase not warmup or battle, or offline | Phase becomes active and online |
| IDLE | Player colour, label HOLD TO FIRE | Active phase | Pointer down |
| HOLDING | Colour, inner ring pulsing, ripple per request | Pointer down | Pointer up, cancel, leave, tab hidden |
| POWER | Purple glow around the button, label POWER x5 | Power-up active, whether or not held | After 10 s |

### P4 Result

| Element | Spec |
|---|---|
| Phase chip | OVER (green) |
| Banner | Full-width card: "PLAYERS WIN" (green) or "CLOUD WINS" (blue) plus one explanation line |
| Leaderboard | Top 3 and the player's own row, with colour dots and BOT labels |
| Footer | "Next round starts when the host presses Start. Stay on this screen." |
| Behaviour | Returns to P3 automatically when `/lite` reports `warmup` with a new round id |

### P5 Rejoin / offline

| Case | Trigger | UI |
|---|---|---|
| Removed | HTTP 403 on fire or power | "You were removed. The host reset the players." with Join again |
| Offline | Three consecutive network errors over at least 10 s | Red banner "Connection lost, retrying..." on top of the current screen; firing pauses; recovery is automatic |

## 11.6 Board screens

![Figure 11.4: B1 Lobby](img/wf_board_lobby.svg)

![Figure 11.5: B3 Battle](img/wf_board_battle.svg)

![Figure 11.6: B3 Battle, finale variant (Pending pods, new node starting)](img/wf_board_finale.svg)

![Figure 11.7: B4 Over](img/wf_board_over.svg)

![Figure 11.8: B5 Degraded banner and host panel states](img/wf_board_degraded.svg)

### Layout grid (1920 x 1080 reference)

| Region | Position | Contents |
|---|---|---|
| Header | Top 8 percent | Title and subtitle, phase chip, big timer, four metrics: P95 (10 s), REQ/S, PODS ready/want, COST |
| Breach bar | Under the header, 14 px high at 1080p | Fill and text "BREACH p95 >= 500 ms for 20 s in a row" |
| Internet strip | Left, 7 percent wide | Origin for dots, coloured by player |
| Node columns | Centre, 60 percent | One column per node, ordered server first then workers by creation time; pod boxes in a grid of 4 columns |
| Right rail | 30 percent | QR/join card (lobby), top-5 leaderboard, p95 sparkline, HPA line and finale card |
| Host bar | Bottom 6 percent | H1, only with `?key=` |

### Pod box states

| State | Fill and border | Label | Condition |
|---|---|---|---|
| Ready | Dark blue fill, solid blue border | `pN` and "busy" or rps | `ready` |
| Starting | Dark yellow fill, dashed yellow border | "starting" | scheduled, not ready |
| Pending | Dark red fill, dashed red border | "Pending" (tooltip shows the reason) | not scheduled |
| Terminating | Grey fill, dashed grey border, 60 percent opacity | "gone" | deletion timestamp |

Pod box content shows a short name (`p` plus the last 4 characters of the suffix), so a name like `storm-api-7d9c-xk2lp` becomes `k2lp`. Node column titles use the node name; worker names `agent-i-0123456789abcdef0` are shortened to `agent-...def0` (last 4 characters).

### Animations

| Animation | Spec | Reduced motion |
|---|---|---|
| Dot flight | Element 8 px, player colour, `animate()` from the Internet strip to the pod box centre in 600 ms with `ease-in`; 12 px ring if `h` | Replaced by a 150 ms pulse on the pod box border |
| Pod appear | Scale 0.6 to 1 and fade in over 250 ms | No scaling |
| Pod terminate | Fade to 60 percent opacity, then remove after 4 s | Same |
| Breach bar | Width transitions 250 ms linear | Same |
| Winner banner | Slide down 400 ms, show 8 s, fade out | Fade only |
| Counters | No tween; numbers change at snapshot rate | Same |

## 11.7 Host panel (H1)

| Button | Enabled in | Action | Feedback |
|---|---|---|---|
| Start round | `lobby`, `over` | `POST /host/start?key=` | Toast "Round N started" |
| Reset round | `warmup`, `battle`, `over` | `POST /host/reset?key=` | Toast "Back to lobby" |
| Reset players | any | Confirm dialog, then `POST /host/reset-players?key=` | Toast "Players cleared" |
| Save results to S3 | `over` only | `POST /host/save?key=` | Toast with the S3 path; red toast with the AWS error code on failure |

A wrong key yields a red toast "Wrong host key (403)". The bar stores nothing; the key lives only in the URL.

## 11.8 Copy deck

| Where | Text |
|---|---|
| Title | TAP STORM |
| Tagline | You 5 vs the cloud |
| Join CTA | JOIN THE FIGHT |
| Waiting | Waiting for the host to start the round |
| How to win | Keep the cloud slow for 20 s. Use your power-up once. Stagger it! |
| Fire hint | HOLD TO FIRE |
| Power-up ready | POWER-UP x5 (1 left) |
| Power-up active | POWER-UP ACTIVE {n} s |
| Power-up used | POWER-UP USED |
| Win (players) | PLAYERS WIN. p95 stayed over {threshold} ms for {breach} s |
| Win (cloud) | CLOUD WINS. The autoscaler kept up |
| Offline | Connection lost, retrying... |
| Removed | You were removed. The host reset the players. |
| Degraded (k8s) | Cannot read Kubernetes: pods are guessed from events |
| Degraded (redis) | Redis unreachable: events paused, retrying |
| Finale card | FINALE: {n} labeled bots. HPA max {m}. {k} pods are Pending. |
| Bot label | BOT |

## 11.9 Accessibility and responsive rules

| Rule | Detail |
|---|---|
| Contrast | All text pairs at least 4.5:1; large metrics at least 7:1 |
| Non-colour cues | Phase chips carry text; pod states carry text; breach is a number as well as a bar |
| Focus | Visible 3 px focus ring on every control; all host buttons reachable by Tab |
| Screen reader | `aria-live="polite"` on the phase chip, `role="status"` on toasts; the fire button has `aria-label="Hold to fire"` and `aria-pressed` while held |
| Touch | `touch-action: none` and `user-select: none` on the fire button; `contextmenu` prevented; 44 px minimum targets |
| Orientation | Phone supports portrait (primary) and landscape (button left, stats right) |
| Small phones | Layout holds at 320 x 568; the fire button shrinks to 60 vw |
| Notches | `padding: env(safe-area-inset-*)` |
| Projector | Layout holds at 1280 x 720 and 1920 x 1080; at narrower widths the right rail moves below the nodes |
| Zoom | Pinch and double-tap zoom disabled only on the fire button, not on the page |
| Hidden attribute | `[hidden] { display: none !important; }` (a bug found in the prototype: elements with a `display` rule ignored `hidden`) |

## 11.10 UI quality checklist

| # | Check | How |
|---|---|---|
| 1 | No console errors on either page in a full round | Playwright or manual |
| 2 | Phone page usable at 360 x 640 and 390 x 844 | Device emulation |
| 3 | Board legible at 1280 x 720 and 1920 x 1080 | Screenshots reviewed |
| 4 | Join form and winner banner actually hide and show | Test with the `hidden` attribute rule |
| 5 | Names with HTML characters render as text | Join as `<b>x</b>`; sanitised to `bxb` server-side and escaped client-side |
| 6 | Reduced motion works | Emulate `prefers-reduced-motion: reduce` |
| 7 | Offline banner appears and clears | Toggle network in dev tools |
| 8 | No scroll bars on the board | Visual check |
