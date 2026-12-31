"""Real speeds in km/h.  The island is small, so the planes move slower than in real life, but fast ones are faster than
slow ones, and the speed on the screen is the real one: right at take-off and landing, and right at full power."""

# name: (slowest it can fly and land, top speed)
REAL = {
    "Cessna style light plane": (90, 230), "Piper Cub": (61, 140), "Spirit of St. Louis": (80, 214), "Douglas DC-3": (110, 370), "Wright Flyer": (40, 48), "Stunt biplane": (100, 300),
    "Boeing 737": (240, 876), "Airbus A320": (235, 871), "Boeing 787": (250, 954), "Boeing 777": (260, 950), "Airbus A350": (255, 950), "Boeing 747 Jumbo": (270, 978),
    "Airbus A380": (255, 1020), "Concorde": (300, 2179), "Boeing 707": (250, 1010), "Boeing 717": (230, 811), "Boeing 727": (230, 953), "Boeing 757": (245, 918), "Boeing 767": (250, 913),
    "Boeing 777X": (260, 950), "Airbus A220": (225, 871), "Airbus A300": (245, 890), "Airbus A319": (230, 871), "Airbus A321": (250, 871), "Airbus A330": (250, 913), "Airbus A340": (255, 913),
    "Boeing 747-8": (270, 988), "Embraer E190": (225, 871), "Bombardier CRJ900": (240, 882), "McDonnell Douglas MD-80": (240, 873), "McDonnell Douglas DC-10": (260, 982),
    "McDonnell Douglas MD-11": (275, 945), "Lockheed TriStar": (255, 973), "ATR 72": (190, 510), "Dash 8": (205, 667),
    "Embraer Legacy": (210, 834), "Gulfstream G650": (200, 982), "Learjet": (215, 860), "Bombardier Global": (200, 982), "Beechcraft King Air": (170, 578),
    "F-22": (230, 2414), "F-16": (250, 2120), "F-15": (240, 2665), "F-14": (230, 2485), "F-18": (230, 1915), "F-35": (250, 1930), "F-4 Phantom": (260, 2370), "F-5 Tiger": (250, 1700),
    "F-86": (205, 1106), "F-104": (315, 2137), "Eurofighter": (220, 2495), "Dassault Rafale": (215, 1912), "Mirage 2000": (230, 2336), "Saab Gripen": (215, 2204), "MiG-21": (280, 2175),
    "MiG-29": (240, 2400), "Sukhoi Su-27": (230, 2500), "Sukhoi Su-57": (230, 2135), "Harrier": (180, 1083), "U-2": (150, 805), "F-117": (260, 993), "A-10": (220, 706),
    "SR-71": (290, 3540), "MQ-9": (130, 482), "B-2": (240, 1010), "B-52": (260, 1047), "B-17": (150, 462), "Avro Lancaster": (155, 454), "B-1 Lancer": (270, 1335),
    "C-5 Galaxy": (220, 856), "Airbus Beluga": (240, 777), "Antonov An-225": (240, 850), "Antonov An-124": (230, 865), "C-130": (185, 592), "C-17": (215, 830), "Airbus A400M": (200, 781),
    "E-3 AWACS": (240, 855), "KC-135": (240, 933), "E-4 flying": (270, 969),
    "Spitfire": (130, 595), "P-51": (160, 703), "F4U": (145, 717), "Mitsubishi Zero": (115, 533), "Messerschmitt 109": (150, 640), "P-47": (165, 697), "Red triplane": (72, 185),
    "Space Shuttle": (346, 1600), "X-15": (320, 7274)}
ORBIT = 28000                   # the Space Shuttle in space
SLOW = 27                       # metres a second in the game at which every plane can just fly
CURVE = [(48, 58), (140, 66), (230, 72), (370, 80), (600, 92), (900, 102), (1100, 114), (1400, 130), (2200, 150), (2700, 160), (3540, 185), (7274, 200)]


def curve(real):
    """How fast a plane with this top speed moves in the game."""
    for (a, u), (b, v) in zip(CURVE, CURVE[1:]):
        if real <= b:
            return u + (v - u) * max(0, real - a) / (b - a)
    return CURVE[-1][1]


def fit(planes):
    for c in planes:
        names = [n for n in REAL if c.name.startswith(n)]
        c.low, c.fast = REAL[max(names, key=len)]
        if c.name != "Space Shuttle":
            c.top = round(curve(c.fast), 1)


def kmh(plane, v):
    """The real speed that belongs to a speed in the game."""
    if v < SLOW:
        return v / SLOW * plane.low
    return plane.low + (v - SLOW) / (plane.top - SLOW) * (plane.fast - plane.low)
