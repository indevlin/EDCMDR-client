# EDCMDR client CHANGELOG

Last updated: 20261231

---

## Released in 20261231

### Removed: Closest to Sol
- No longer worked out or shared: Frontier does not record how close a commander gets to the star itself. Furthest from Sol stays.

### Added: journal reads
- The commanders table and Squad Goals say when your journal was last read from Frontier and when it is read next, or why the last read failed; a failed read also shows in the tray.
- Your journal is read once more five minutes after you close the game, so a contest run counts soon after.
- Needs EDCMDR-core 20261231.

### Changed: Sharing
- New switches Exobiology, Exploration, Mining, Trade and Social. Each starts as your Statistics switch was, with its delay; Social starts off. Deaths now need CMDR PII; bank account figures are split, ships and their upkeep under Fleet, suits and weapons (upgraded ones from Pioneer Supplies included) under Armory, wealth and MercCoins under Statistics; fleet carrier, squadron, crafting and material trader figures need their own switches. The Sharing wiki page says what each covers.
- Social shares counts of your play with other commanders: time in wings and multicrew with something done, friends kept two weeks or more, and commanders destroyed or interdicted. No one else is named.

### Changed: when the client publishes
- A section goes out when it changes, within about two minutes, and at once just after you log in and when you log out. Since-login figures for each loop go with it.
- For a verified commander, ED Commanders checks your figures against your journal from Frontier a few minutes after login, every fifteen minutes while you play if your since-login figures changed, and after logout; while you play and share CMDR PII or your fleet carrier, it also reads your rank levels and fleet carrier from Frontier when your journal shows them changed (at most every ten minutes) and every thirty minutes.
- EDCMDR-core with these changes.

---

## Released in 20261230

### Changed: Sharing
- **Sharing** lists switches in alphabetical order, Financial last: Armory, CMDR PII (location, ranks and Powerplay), Codex portrait, Combat, Crime, Engineering, Fleet, Fleet carrier, Squadron, Squadron carrier, Statistics, and Show when I am in game. Each row's tooltip says what it shares.
- **Financial** replaces the net worth box: it includes credit amounts and values for every section you share; off, those sections show counts only. Carriers are shared whole, banks included, either way.
- Your earlier choices carry over without sharing more than before: Statistics also turns on Combat, Carriers turns on both carriers, and CMDR PII is on only where you shared location, ranks and Powerplay. **Crime and Financial start off**: check your choices.
- What you don't share is taken out on this computer before anything is sent (EDCMDR-core).

---

### Added: figures confirmed by Frontier
- With a Frontier sign-in, a verified commander's statistics, ranks and Powerplay are checked against Frontier's own copy of the journal, and the site marks them **Confirmed by Frontier** (EDCMDR-core). A problem with it (no sign-in, a refused one, another commander's) shows in the commander's status in Settings.

### Added: more figures on the site
- Missions, discoveries, deaths, crimes committed by kind and kills by ship type, counted from the commander's journals, are published with their statistics (EDCMDR-core).

---

### Added: interdictions on the site
- The commander's interdictions (succeeded, failed, evaded, lost, submitted to), counted from their journals, are published with their statistics (EDCMDR-core).

---

## Released in 20261227

### Changed: EDCMDR Competition
- **Sharing**: **Take part in my squadron's events** is now **EDCMDR Competition**, required for EDCMDR Contests and Squad Goals, with a note on what each is. The same setting, still on unless switched off. The wording comes from EDCMDR-core, pinned to its new release. Contests are at https://edcmdr.com/contests; every verified commander with it on is entered, and one that counts from the journal is read with the Frontier CAPI sign-in, as Squad Goals is.

### Changed: EDCMDR-core 20261224
- Publishes with EDCMDR-core 20261224, as EDLD does. A statistics push from the 20261209 core carried no Travel section, and the server keeps only what each push carries, so publishing from this client took the commander's Furthest from Sol and Closest to Sol off the leaderboards until EDLD published again.

### Fixed: the same journals as EDLD
- Legacy-galaxy journals (a 3.x client after Update 14's split, 29 November 2022) are no longer read. EDLD reads none, and the two publish as one installation, so a commander who also played Legacy had a different history, and different statistics, depending on which of them published last.
- Early Odyssey journals named `Journal.20220315T145101.01.log` are read, in time order with the other naming styles.
- A new journal is read once its first line is whole, so its galaxy is known.

## Released in 20261209

### Added: scripts/pre_release.sh
- Run by grel before the release commit: moves `requirements.txt`'s EDCMDR-core pin to the newest release tag on GitHub, or to `EDCMDR_CORE_PIN=YYYYMMDD`, and stops the release when that tag is not there.

### Changed: EDCMDR-core 20261209
- Built on EDCMDR-core 20261209, which names the Copperhead (`mediumsmuggler01`) instead of "Mediumsmuggler01".

### Added: Squad Goals window
- **Squad Goals…** in the tray menu, and in Settings › Commanders, opens a window for the commander picked at its top. **Events** shows each event that commander counts in, with its filters, days, time left, squadron total, prize pool and standings, the top ten with your own row; **Use invitation…** and **Update standings** are there too.
- **Run an event**, for a squadron's verified leader: make or change an event (measure, star system and station, commodities, factions or power, days, prize pool, tiers, shares and floor, with an example payout), end, finalize or cancel it, make invitations, remove or restore a member, and the squadron's Discord webhook.
- `--squad` starts the client with the window open.
- Field help in the form is in each field's tooltip; the wiki's Squad Goals page has the rest.
- Built on EDCMDR-core 20261208 (was 20261205), which keeps `webhook` in the events reply so the form can say a webhook is saved.

### Changed: the version file is the build's version
- `scripts/build.py` takes the version from `$EDCMDR_VERSION`, else the `version` file, and stops when neither is a `YYYYMMDD` date; a tag on `HEAD` and the build date are no longer used.
- `.gitignore` covers more key material, logs and editor files.

## Released in 20261207

### Removed: macOS
- The EDCMDR client is no longer built or supported on macOS, where the game does not run. Releases carry the Linux and Windows files only, and the release no longer waits on a macOS build.

### Fixed: the Linux binary needed a very new glibc, and bundled its own font library
- The Linux file is now built on Ubuntu 22.04 and runs on any Linux with glibc 2.35 or later; built on GitHub's newest Ubuntu image, it needed glibc 2.43 and would not start on Ubuntu 24.04, Debian 13, Linux Mint or Pop!_OS.
- It uses the system's fontconfig, freetype and expat instead of bundled copies, which could not read a newer system's font configuration and printed "Fontconfig warning" lines on every start.
- The release build fails if the Linux file needs a newer glibc than 2.35 or bundles any of the three libraries.

### Changed: release build
- Node 24 versions of the GitHub actions, and artifacts kept for the repository's own retention.

## Released in 20261205

### Added: Armory
- A new **Armory** section on Sharing ("Suits, weapons and loadouts", off until you switch it on): your suits, weapons and suit loadouts, with classes and mods, on your page's new Armory tab. From EDCMDR-core 20261205.

## Released in 20261128

### Added: Squad Goals (beta)
- **Beta:** new and still being tested, and labelled so in the client. Feedback and bug reports are welcome on the Indevlin Discord (https://discord.indevlin.com).
- Your squadron's events on ED Commanders, run by its leader from EDLD: the tray tooltip and **Settings → Commanders → Squad Goals** show each event you count in, your place, amount and payout. **Use invitation code…** joins an event you were invited to; **Update standings** reads them now.
- One sign-in: with Frontier CAPI on under Integrations, a commander who is not verified yet is verified with that sign-in by itself, with no browser step. Verify with Frontier is still there for a computer without it.
- **Take part in my squadron's events** (Sharing), on unless switched off. Taking part, ED Commanders reads your journal from Frontier for each event's days with the client's Frontier CAPI sign-in, and counts only what Frontier confirms.

### Added: Frontier sign-in reminders
- With Frontier CAPI on, the tray warns a few days before Frontier's sign-in runs out and once it has ended. The reminder stays in the tray menu until you verify with Frontier again; **Frontier sign-in reminders** in the tray menu turns it off for good. Squadron access on ED Commanders depends on that sign-in.

### Changed: shared core
- Publishing to ED Commanders (keys, signed pushes, sharing settings, verification, and turning your journals into what is shared) now comes from EDCMDR-core, the library EDLD also publishes through. Same keys, same settings file, same pushes.
- A change made in EDLD's ED Commanders settings while the client runs is picked up within a second, and the other way round.

## Released in 20261126

### Added: carriers
- New **Carriers** section on Sharing: your fleet carrier and the squadron carrier you can manage, with name, callsign, location, docking, services, space and packs, kept current from your journal (carrier management, jumps, bank transfers, services, fuel, renames and decommissioning). A squadron carrier leaves when you leave the squadron; a decommissioned carrier leaves once its time is up.
- With net worth on, each carrier's bank balance goes too; ED Commanders shows a squadron carrier's bank only from the squadron's leader. Your page adds your fleet carrier's bank to Frontier's net worth, which leaves it out.
- Needs ED Commanders from the same release or later.

### Fixed
- Squadrons that never renamed their ranks show titles (Leader, Senior Officer, Officer, Agent, Rookie) instead of the game's placeholder. After a promotion or demotion the journal doesn't name, the default title for the new rank is used rather than the old title.

## Released in 20261125

### Changed: renamed squadrons follow by themselves
- Squadron names go to ED Commanders with the time your journal gave them, so after a rename the new name sticks even while other members still show the old one.
- When ED Commanders asks, a verified commander with a Frontier sign-in kept here (Frontier CAPI on) confirms the squadron with Frontier by itself, so a new name and tag appear without anyone verifying again. At most every six hours.
- The Squadron tab says when that can't happen from this computer.

### Changed: integrations fill gaps
- Each service keeps its place in your journals: the last event it accepted. Everything after it is sent, so play while the client was closed, offline or paused reaches EDDN, EDSM, EDAstro and Inara on the next run. Switching a service off forgets its place.
- Switching a service on catches up once, whatever app you used before: EDSM from the last position EDSM holds for you, EDDN and EDAstro from a session begun within the last day, Inara with your commander's current state from the last 30 days.
- An upload waiting for an API key, or refused for its key, is held and sent once the key is fixed.
- Inara: every commander event in Inara's API documentation, and only those: adds statistics, minor faction reputation, permits, landings, combat, friends, ships bought, sold and transferred, stored modules, cargo, the ship locker, suit loadouts, community goals, and fuller missions. Commander data goes only under your own Inara API key.
- Frontier CAPI: with EDDN on, each station you dock at shares its market, outfitting and shipyard.

### Added: Inara and Frontier CAPI
- Inara: your commander, ranks, credits, ships and fittings, travel, missions, engineers and materials, under your Inara account with your Inara API key. The client identifies to Inara as EDCMDR-client.
- Frontier CAPI: switch it on and verify with Frontier once, and the sign-in stays on your computer (never on edcmdr.com). With EDDN on, your fleet carrier's bartender orders are shared from CAPI when you dock there.

### Fixed
- In game: shown while the game is running and you are in a session, not at the main menu, however quietly you play; the game is found the way EDLD finds it. The client repeats it every 2 minutes, and the site shows you offline a few minutes after it stops.
- Journal continuation files (part 2 and up of a long session) are read as the commander's, like the file before them.
- The Squadron tab names the squadron each commander leads and saves only to that squadron; it shows as soon as verification finishes, and goes away when the journal shows the commander no longer leads it.
- The Sharing tab no longer shows unused columns for other services; those live on the Integrations tab.
- Ship values are the game's own hull and module values; stored ships aboard a fleet carrier are shown at the carrier and move with it; the current ship is no longer listed with a stale location.
- Time pledged to your power is sent with Powerplay.

### Changed: simpler download names
- `EDCMDR-<version>-linux`, `EDCMDR-<version>-windows.exe` and `EDCMDR-<version>-macos.zip`.

### Added: EDDN, EDSM and EDAstro uploads
- New Integrations tab: per commander, share markets, outfitting, shipyards and exploration with EDDN, send your journal to EDSM (with your EDSM API key), and send exploration and travel events to EDAstro (no account; fleet carrier events optional).
- Off by default. Uploads go from your computer straight to each service.
- Not active when EDLD hosts the client: EDLD's own uploaders handle these there.

## Released in 20261123

### Added: the EDCMDR client

The first release. The client reads the Elite Dangerous journal folders you
point it at, finds every commander in them, and publishes to edcmdr.com only
the sections you switch on in Sharing, each with its own delay. It sits in the
tray, where you can pause, resume or push at any time, and opens its settings
window when there is no tray. Every push is signed with a key made for each
commander on this computer, and every reply from the server is checked against
the server key built into the client.

### Added: Verify with Frontier

Verify with Frontier proves a commander is yours with a one-time sign-in on
Frontier's own site. The client makes the sign-in's secret and keeps it in
memory, exchanges Frontier's code for a token from your own connection, hands
the token to edcmdr.com once and forgets it. The server reads the commander's
account id from Frontier's copy of your journal and the name and squadron from
Frontier's profile service, then keeps neither token nor account id. A
verified commander can be published by this installation only, appears on the
leaderboards, and a verified squadron leader gets the Squadron tab. Verifying
needs a session played in the last two weeks. The Commanders tab shows each
stage of a verification, and the full text of any status on hover.

### Added: Codex portraits

Portrait… takes a screenshot of the Codex hub with your commander tile
highlighted and publishes the portrait above the label. The tile is found
whatever your HUD colours, in a full-screen capture or a capture of several
monitors.
