# Sky Pilot

A flight game for Windows, made for a young pilot. Fly 88 different planes round an island: airliners, fighter jets, bombers, giants, old warplanes, the Space Shuttle and more.

**To play:** download the newest exe from [Releases](https://github.com/ammar3443/sky-pilot/releases) and double-click it. Nothing to install.

![Planes](pictures/8-all-88-planes.jpg)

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
| F, G, K | Flaps, wheels, air brakes |
| L, E, B, P | Lights, engine, parking brake, autopilot |
| C, or 1 to 9 and 0 | Cameras: behind, cockpit, wing, nose, tail, wheels, front, spin, fly-by, passenger |
| T | Morning, day, evening, night |
| Esc or O | Settings: weather, crashes on or off, repair all buildings and more |
| R, H, M, F11 | Start again, pick a plane (from settings), sound, full screen |
| N | Opens the nose of the C-5 Galaxy on the ground |

When picking a plane: left and right change the plane, TAB jumps to the next kind, up and down change the airline or colour.

In the cockpit you can click the switches and levers.

## For programmers

Python 3.11 with Panda3D and numpy. `python main.py` starts it, `python playtest.py rules` lets it play by itself (see the top of that file for the other tests).

Airline and aircraft names belong to their owners. This is a free fan-made game and is not connected to them.
