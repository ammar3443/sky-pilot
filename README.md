# Sky Pilot

A flight game for Windows, made for a young pilot. Fly 88 different planes round an island: airliners, fighter jets, bombers, giants, old warplanes, the Space Shuttle and more.

**To play:** download the newest exe from [Releases](https://github.com/ammar3443/sky-pilot/releases) and double-click it. Nothing to install.

![Pick a plane](pictures/14-pick-a-plane.jpg)

Speeds are in km/h, as fast as the real planes. One of the planes has a secret: it does not stop where the sky ends...

Park at Gate 1 of the airport: follow the yellow arrows and the plane is guided in, then the walkway comes. Fly into another plane and both break where they were hit.

Land softly on water and the plane floats: press U to get out, and a boat comes. After a crash the fire trucks and ambulances come. Roll a broken plane into a repair hangar and the mechanics fix it. A plane that is shot down breaks up for real, and the crash camera shows it.

![Hangars and rescue](pictures/17-hangars-and-rescue.jpg)

![Crash camera](pictures/18-crash-camera.jpg)

![The game's own letters](pictures/19-own-letters.jpg)

![Cargo](pictures/15-cargo.jpg)

![Crash](pictures/16-crash.jpg)

![Enemy raid](pictures/11-enemy-raid.jpg)

![Bases](pictures/13-military-bases.jpg)

## Keys

| Key | What it does |
|---|---|
| Arrow keys | Steer (up climbs, down dives) |
| W or SPACE | Faster |
| S | Slower and brakes. Standing still, let go and hold S again to back up |
| A, D, V | Guns, missile, bomb (warplanes only) |
| Q | Enemy raid: five waves of enemy fighters attack (planes with guns or missiles) |
| J | War: your base and three team mates against three enemy bases (warplanes only) |
| U | Get up: walk through the cabin while the autopilot flies, or get out when you have stopped. U again: back to your seat |
| F, G, K | Flaps, wheels, air brakes |
| L, E, B, P | Lights, engine, parking brake, autopilot |
| C, or 1 to 9 and 0 | Cameras: behind, cockpit, wing, nose, tail, wheels, front, spin, fly-by, passenger |
| T | Morning, day, evening, night |
| Esc or O | Settings: weather, crashes on or off, repair all buildings and more |
| R, H, M, F11 | Start again, the screen with all planes (from settings), sound, full screen |
| I | Cargo planes: choose what to load and what to take out |
| N | Cargo planes: opens the nose or the ramp. In the air: drops cargo with a parachute |
| Y | In a repair hangar: repair the plane, or store it |

"Start at" in the settings picks the airport: Sky Island, the army base, Coral Island or West Beach.

When picking a plane: left and right change the plane, TAB jumps to the next kind, up and down change the airline or colour.

In the cockpit you can click the switches and levers.

## For programmers

Python 3.11 with Panda3D and numpy. `python main.py` starts it, `python playtest.py rules` lets it play by itself (see the top of that file for the other tests).

Airline and aircraft names belong to their owners. This is a free fan-made game and is not connected to them.
