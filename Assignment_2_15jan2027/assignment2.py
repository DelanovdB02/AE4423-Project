"""
AE4423 Part 2 - Aircraft routing with dynamic programming

Structure (follows 'stagecoach' example):
    Node   = (airport, t)
    Arc    = ground arc  (a,t) -> (a,t+1)
             flight arc  (a,t) -> (a+1,t+block)   hub and spoke only
    State  = best profit yet, next node, demand remaining, + info on next
             flight for transfer pax
    Solve  = backward recursion from destination to hub and maximise profit
    Fleet  = run the DP per aircraft in loop

Group members:    
 - Name: Ties Timmerman       | Student-ID: 5636965
 - Name: Tristan Roussou      | Student-ID: 4721640
 - Name: Delano van den Bosch | Student-ID: 6127444
"""

from pathlib import Path
import math
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
EXCEL_FILE = DATA_DIR / "DemandGroup4.xlsx"
SHEET = "Group 4"
COEF_FILE = DATA_DIR / "HourCoefficients.xlsx"
OUT_DIR = Path(__file__).resolve().parent.parent / "results"

HUB_ICAO = "LEMF"

LF = 0.8                            # Load factor of 0.8
FUEL_PRICE = 1.42
R_EARTH = 6371
ADD_FLIGHT_TIME = 0.5               # 15 minutes take-off + 15 minutes approach [h]

TIME_STEP = 6                       # minutes
HORIZON = 24 * 60                   # minutes
N_STEPS = HORIZON // TIME_STEP      # 240 time steps
MIN_BLOCK_TIME = 8                  # hours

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

        self.Speed = speed          # km/h
        self.Seats = seats
        self.TAT = TAT / 60         # minutes -> hours
        self.Range = range_         # km
        self.Runway = runway        # metres

        self.Lease = lease          # daily lease cost (eur)
        self.CX = CX                # fixed operating cost (eur)
        self.CT = CT                # time cost parameter (eur / hour)
        self.CF = CF                # fuel cost parameter
        self.Fleet = fleet          # available aircraft

#       speed seats TAT range runway lease  CX  CT   CF   fleet
Fleet = {
    1: Aircraft(550,  45, 25, 1500, 1400, 1070, 135, 340, 0.45, 5),
    2: Aircraft(820,  70, 35, 3300, 1600, 2430, 270, 350, 0.90, 4),
    3: Aircraft(850, 150, 45, 6300, 1800, 5710, 560, 630, 1.70, 2)
}

class State:
    """One entry of the DP table = the solution of the sub-problem at node (airport, t)."""
    __slots__ = ("profit", "next_node", "demand", "spare")

    def __init__(self, profit=-10000000, next_node=None, demand=None, spare=0.0):
        self.profit = profit          # best profit from this node until the end of the day
        self.next_node = next_node    # (airport, t) of the next node on the best path
        self.demand = demand          # remaining demand [hour, i, j] after this path\
        self.spare = spare            # spare seats on that next flight

# ----------------------
# Data loading & reading
# ----------------------

# Read airports, demand, coefficients and load the data




# ---------------
# Geometry & time
# ---------------

def gc_dist(A, i, j):
    """Great circle distance = 2 times radius times inverse sinus of sqrt(a)"""
    p1 = math.radians(A[i].Lat)
    p2 = math.radians(A[j].Lat)
    dl = math.radians(A[j].Lon - A[i].Lon)

    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2)
         * math.sin(dl / 2) ** 2)

    return 2 * R_EARTH * math.asin(math.sqrt(a))

def flight_time(A, aircraft, i, j):
    """Flight time = distance from GCD / aircraft speed plus the additional flight time"""
    distance = gc_dist(A, i, j)

    return distance / aircraft.Speed + ADD_FLIGHT_TIME


def feasible_flight():
    """
    - runway length of the airport must be sufficient for the aircraft type
    - aircraft range must be sufficient for the distance between the airports
    
    Hub-&-Spoke only / within range / runway lengths"""


# ---------
# Economics
#----------

def flight_cost():
    """Appendix C
    - de kosten van het vliegtuig per vlucht per leg vertaald
    - Deze zijn standaard per leg en moet je dus uiteindelijk aftrekken van de revenue
        van de passagiers die je hebt berekend in de functie pax_revenue
    
    """


def pax_revenue():
    """Appendix B
    - de opbrengst per passagier per vlucht
    - hier kom je op door de demand per leg per uur met de hourcoefficient te vermenigvuldinge
        en dan zie je hoeveel een vlucht opbrengt per uur op een leg
    -
    """

def demand_handling():
    """Appendix A
    - de vraag per leg per uur
    - hier ook in verwerken dat als er ruimte is op een vlucht dat je de vraag 
        van de volgende vlucht kan meenemen
    """

    """
    stap 1: bepaal mogelijke routes per vliegtuig type
    stap 2: bepaal de vraag per route per uur
    stap 3: bepaal de opbrengst per route per uur
    stap 4: bepaal de kosten per route per uur
    stap 5: bepaal de winst per route per uur
    stap 6: ga door naar dynamic programming en bepaal de optimale route per vliegtuig type
    """

# -------------------
# Dynamic programming
# -------------------
def solve_dp_one_aircraft():
    """"Lecture 7 loop
    - stap 1: neem de informatie uit de hier boven gestelde definities
    - stap 2: bepaal per vliegtuig type de optimale route d.m.v. dynamic programming, dus terugredeneren
        per luchthaven en de intermediate opbrengsten per vlucht opslaan, 
        dus negeer op dat moment nog even de andere vliegtuigen.
        Neem hierbij de gitlab van de stagecoach als voorbeeld.
    - stap 3: Verwerk dat dit vliegtuig daadwerkelijk minstens 8 uur onderweg is vandaag
    - stap 4: Optimaliseer de beste route voor 1 vliegtuig type en sla deze op in een lijst of dictionary
    - stap 4: herhaal dit voor alle vliegtuig types 
    
    """

# ----------
# Fleet loop
# ----------
def fleet_loop_dp():
    """"Lecture 7 loop
    idk yet
    """

# -------------
# Outputs & KPI
# -------------
def kpis():
    """"Determine the optimal number and type of aircraft, the routing of each aircraft, and
        corresponding departure times and block times."""

def print_solution():


def visualisation():



# ---------
# Run model
# ---------

def main():
    kpi = kpis()
    print_solution()
    visualisation()


if __name__ == "__main__":
    main()
