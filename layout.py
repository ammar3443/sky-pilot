"""Where things are on the island (metres). Shared by bake.py and world.py."""
SIZE = 7680.0           # the map is a square this wide
HALF = SIZE / 2
CELLS = 384             # ground squares along each side (20 m each)
CELL = SIZE / CELLS
GROUND = 14.0           # height of the flat land round the airports and the city
SUN = (-.60, -.38, .58)

# centre x, centre y, half width, half length
RUNWAYS = [(0, 0, 23, 750), (-1300, -1400, 20, 600)]
CITY = (1650, 550, 620)         # x, y, radius
TOWNS = [(1450, -950, 430), (-1500, -250, 300), (500, 1750, 260)]
CITY_BLOCK, CITY_STREET = 120, 20
TOWN_BLOCK, TOWN_STREET = 84, 10
RIVER = [(-900, 1050), (-350, 1180), (150, 1330), (700, 1280), (1150, 1390), (1750, 1420), (2300, 1600), (3500, 1900)]
ROADS = [
    [(140, -380), (420, -420), (800, -300), (1100, 200), (1300, 420), (1650, 550)],
    [(1650, 550), (1700, -200), (1520, -600), (1450, -950)],
    [(140, -380), (260, -900), (100, -1300), (-500, -1500), (-1130, -1450)],
    [(-1130, -1450), (-1050, -900), (-1300, -500), (-1500, -250)],
    [(-1500, -250), (-900, 150), (-420, 500), (-250, 900), (100, 1150), (500, 1750)],
    [(500, 1750), (1000, 1650), (1500, 1100), (1650, 550)],
    [(1450, -950), (900, -1500), (300, -1750), (100, -1300)],
]
FLOODS = [(152, y) for y in (-420, -275, -185, -95, -5, 110, 260, 440)] + [(-1180, y) for y in (-1560, -1400, -1240)]     # light poles
HANGARS = [(176, 320), (176, 400)]     # these two can be opened: planes are stored and repaired there
# more airports: name, middle of the runway
PORTS = [("Coral Island", 2450, -2300), ("West Beach", -3000, -200)]
ALL_RUNWAYS = RUNWAYS + [(x, y, 20, 450) for _, x, y in PORTS]
STARTS = [("Sky Island", 0, -690), ("Army base", -1300, -1940)] + [(n, x, y - 400) for n, x, y in PORTS]
