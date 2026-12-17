from pathlib import Path
import math
import pandas as pd

EXCEL_FILE = Path(__file__).resolve().parent.parent / "data" / "DemandGroup4.xlsx"
SHEET = "Group 4"

HUB_ICAO = "LEMF"

LF = 0.8                    
FUEL_PRICE = 1.42
R_EARTH = 6371
ADD_FLIGHT_TIME = 0.5

TIME_STEP = 6                  # minutes
HORIZON = 24 * 60              # minutes
N_STEPS = HORIZON // TIME_STEP # 240 time steps
MIN_BLOCK_TIME = 8             # hours

class Airport:
    def __init__(self, icao, name, lat, lon, runway, slots):
        self.Icao = icao
        self.Name = name
        self.Lat = lat
        self.Lon = lon
        self.Runway = runway
        self.Slots = slots

class Aircraft:
    def __init__(self, speed, seats, TAT, range_, runway,
                 lease, CX, CT, CF, fleet):

        self.Speed = speed       # km/h
        self.Seats = seats
        self.TAT = TAT / 60      # minutes -> hours
        self.Range = range_      # km
        self.Runway = runway     # metres

        self.Lease = lease       # daily lease cost (€)
        self.CX = CX             # fixed operating cost (€)
        self.CT = CT             # time cost parameter (€ / hour)
        self.CF = CF             # fuel cost parameter
        self.Fleet = fleet       # available aircraft

#       speed seats TAT range runway lease  CX  CT   CF   fleet
Fleet = {
    1: Aircraft(550,  45, 25, 1500, 1400, 1070, 135, 340, 0.45, 5),
    2: Aircraft(820,  70, 35, 3300, 1600, 2430, 270, 350, 0.90, 4),
    3: Aircraft(850, 150, 45, 6300, 1800, 5710, 560, 630, 1.70, 2)
}

def gc_dist(A, i, j):
    p1 = math.radians(A[i].Lat)
    p2 = math.radians(A[j].Lat)
    dl = math.radians(A[j].Lon - A[i].Lon)

    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2)
         * math.sin(dl / 2) ** 2)

    return 2 * R_EARTH * math.asin(math.sqrt(a))

def flight_time(A, aircraft, i, j):
    distance = gc_dist(A, i, j)

    return distance / aircraft.Speed + ADD_FLIGHT_TIME


def feasible_flight():


def flight_cost():


def pax_revenue():