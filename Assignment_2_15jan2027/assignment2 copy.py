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

from pathlib import Path           # File and directory management
import math                        # Distances and time discretisation
import numpy as np                 # Hourly demand arrays
import pandas as pd                # Reading the Excel input files
import matplotlib.pyplot as plt    # Plotting the network maps
import cartopy.crs as ccrs          # Geographical coordinate systems
import cartopy.feature as cfeature  # Land, ocean and country boundaries

# Locate the project folder for both a Python script and a Jupyter notebook.
# The data and results folders are located at the root of AE4423-Project.
BASE = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
PROJECT_DIR = BASE

if not (PROJECT_DIR / "data" / "DemandGroup4_part2.xlsx").is_file():
    PROJECT_DIR = BASE.parent  # Script or notebook is in the Assignment 2 folder

DATA_DIR = PROJECT_DIR / "data"
OUT_DIR = PROJECT_DIR / "results"

EXCEL_FILE = DATA_DIR / "DemandGroup4_part2.xlsx"  # Airport data and daily OD demand
COEF_FILE = DATA_DIR / "HourCoefficients.xlsx"     # Hourly demand coefficients
SHEET = "Group 4"                                 # Demand workbook sheet

HUB_ICAO = "LEMF"          # Madrid hub, as specified in the input data
LF = 0.8                  # Assumed effective load factor (Appendix B)
FUEL_PRICE = 1.42          # Fuel price (Appendix C)
R_EARTH = 6371             # Earth radius [km]

ADD_FLIGHT_TIME = 30       # Extra take-off/climb and approach/landing time [min]
TIME_STEP = 6              # Duration of one DP time interval [min]
HORIZON = 24 * 60          # Daily planning horizon [min]
N_STEPS = HORIZON // TIME_STEP  # 240 intervals, nodes 0 through 240
MIN_BLOCK_TIME = 8 * 60    # Minimum block time per deployed aircraft [min]


# ------------------------------------------------------------
# Airport class
# ------------------------------------------------------------

class Airport:
    """Stores the physical characteristics of an airport."""

    def __init__(self, icao, name, lat, lon, runway):
        self.Icao = icao                        # ICAO airport code
        self.Name = name                        # Airport or city name
        self.Lat = lat                          # Latitude [degrees]
        self.Lon = lon                          # Longitude [degrees]
        self.Runway = runway                    # Available runway length [m]


# ------------------------------------------------------------
# Aircraft class
# ------------------------------------------------------------

class Aircraft:
    """Stores the characteristics and costs of an aircraft type."""

    def __init__(self, speed, seats, TAT, range_, runway,
                 lease, CX, CT, CF, fleet):

        # Physical aircraft characteristics
        self.Speed = speed                      # Cruise speed [km/h]
        self.Seats = seats                      # Physical seating capacity [pax]
        self.Capacity = math.floor(LF * seats)  # Effective passenger capacity [pax]
        self.TAT = TAT                          # Average turnaround time [min]
        self.Range = range_                     # Maximum flight range [km]
        self.Runway = runway                    # Minimum required runway length [m]

        # Aircraft operating and leasing costs
        self.Lease = lease                      # Daily leasing cost [EUR/day]
        self.CX = CX                            # Fixed operating cost [EUR/leg]
        self.CT = CT                            # Time-based cost parameter [EUR/h]
        self.CF = CF                            # Fuel cost parameter (Appendix C)

        # Fleet availability
        self.Fleet = fleet                      # Maximum available aircraft of this type

# Aircraft data from Appendix D
#                 speed seats TAT range runway lease  CX  CT   CF   fleet

Fleet = {
    1: Aircraft(550,  45, 25, 1500, 1400, 1070, 135, 340, 0.45, 5),
    2: Aircraft(820,  70, 35, 3300, 1600, 2430, 270, 350, 0.90, 4),
    3: Aircraft(850, 150, 45, 6300, 1800, 5710, 560, 630, 1.70, 2)
}

# ------------------------------------------------------------
# FlightLeg class
# ------------------------------------------------------------

class FlightLeg:
    """Stores the fixed characteristics of a feasible flight leg."""

    def __init__(self, i, j, k, distance, block_time,
                 turnaround, cost):

        # Flight identification
        self.Origin = i                         # Index of departure airport
        self.Destination = j                    # Index of arrival airport
        self.AircraftType = k                   # Aircraft type operating the leg

        # Physical flight characteristics
        self.Distance = distance                # Great-circle distance [km]
        self.BlockTime = block_time             # Flight time incl. additional 30 min [min]
        self.TAT = turnaround                   # Turnaround time at destination [min]

        # Time required within the DP network
        self.TotalTime = block_time + turnaround# Flight and turnaround time [min]

        self.TimeSteps = math.ceil(self.TotalTime / TIME_STEP)# Round up to DP grid

        # Economic characteristics
        self.Cost = cost                        # Total operating cost of the leg [EUR]

# ------------------------------------------------------------
# DP State class
# ------------------------------------------------------------

class State:
    """Stores a candidate solution at a node in the DP network."""

    def __init__(self, profit=-math.inf, next_node=None,
                 demand=None, spare=0, block_time=0,
                 first_flight=None, path=None):

        self.profit = profit                    # Total remaining operating profit [EUR]
        self.next_node = next_node              # Next (airport, time step) on the path
        self.demand = demand                    # Remaining hourly OD demand after serving this path
        self.spare = spare                      # Available seats on the first actual flight
        self.block_time = block_time            # Accumulated block time of the remaining path [min]
        self.first_flight = first_flight        # Next actual flight, required for transfer passengers
        self.path = path                        # Sequence of remaining flight and ground arcs


# ------------------------------------------------------------
# Data loading & reading
# ------------------------------------------------------------

def construct_graph():
    """Load airport characteristics, daily OD demand and the hub index."""

    # Read the worksheet using the original Excel row and column positions.
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET, header=None)
    airport_cols = df.columns[2:][df.iloc[4, 2:].notna()]  # Columns with ICAO codes
    Airports = []  # List of Airport objects in the order of the input file

    # Read airport properties from Excel rows 4-8 (Python indices 3-7).
    for j in airport_cols:
        Airports.append(Airport(
            icao=str(df.iloc[4, j]).strip(),  # ICAO code
            name=str(df.iloc[3, j]).strip(),  # Airport name
            lat=float(df.iloc[5, j]),         # Latitude [degrees]
            lon=float(df.iloc[6, j]),         # Longitude [degrees]
            runway=float(df.iloc[7, j])       # Runway length [m]
        ))

    # Find the hub index and determine the number of airports.
    airport_codes = [a.Icao for a in Airports]
    if len(set(airport_codes)) != len(airport_codes):
        raise ValueError("Duplicate ICAO codes in airport data.")
    h = airport_codes.index(HUB_ICAO)
    nA = len(Airports)

    # Extract the daily OD matrix, beginning at Excel row 12.
    demand = df.iloc[11:11 + nA, airport_cols].copy()
    demand.index = df.iloc[11:11 + nA, 1].astype(str).str.strip().tolist()  # Origins
    demand.columns = df.iloc[10, airport_cols].astype(str).str.strip().tolist()  # Destinations

    # Match both matrix axes to the airport list to avoid incorrect OD assignments.
    demand = demand.loc[airport_codes, airport_codes].to_numpy(dtype=float)
    if not np.isfinite(demand).all() or (demand < 0).any():
        raise ValueError("Daily demand contains missing, infinite or negative values.")

    # Retain all directional OD pairs, including spoke-to-spoke transfer demand.
    q = {(i, j): float(demand[i, j])
         for i in range(nA) for j in range(nA) if i != j}  # [pax/day]

    return Airports, q, h


def hourly_demand(A, q):
    """Read hourly coefficients and distribute the daily OD demand (Appendix A)."""

    # Excel rows 3-22 contain airports; columns D-AA contain hours 0-23.
    df = pd.read_excel(COEF_FILE, sheet_name="Hour Coefficients", header=None)
    coef = df.iloc[2:, 3:27].copy()
    coef.index = df.iloc[2:, 2].astype(str).str.strip().tolist()  # Origin ICAO codes
    coef.columns = df.iloc[1, 3:27].astype(int).tolist()          # Hours 0-23

    # Match the airport order in construct_graph(); transpose to [hour, origin].
    C = coef.loc[[a.Icao for a in A], list(range(24))].to_numpy(dtype=float).T

    # Create one OD matrix for every hour; keep fractional demand estimates.
    D = np.zeros((24, len(A), len(A)), dtype=float)  # [hour, origin, destination]

    for (i, j), demand in q.items():
        D[:, i, j] = demand * C[:, i]  # Appendix A: use the ORIGIN airport's coefficients

    return C, D  # Hourly coefficients and initial hourly OD demand


# ------------------------------------------------------------
# Geometry & time
# ------------------------------------------------------------

def gc_dist(A, i, j):
    """Calculate the great-circle distance between two airports [km]."""

    # Convert latitudes and longitude difference to radians
    p1 = math.radians(A[i].Lat)
    p2 = math.radians(A[j].Lat)
    dl = math.radians(A[j].Lon - A[i].Lon)

    # Apply the Haversine formula to obtain the angular distance
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2)
         * math.sin(dl / 2) ** 2)

    # Convert angular distance into great-circle distance [km]
    distance = 2 * R_EARTH * math.asin(math.sqrt(min(1.0, max(0.0, a))))

    return distance


def flight_time(aircraft, distance):
    """Calculate the block time of a flight leg [min]."""

    cruise_time = distance / aircraft.Speed * 60  # Cruise time [min]
    return cruise_time + ADD_FLIGHT_TIME           # Block time without TAT [min]


def feasible_flight(A, aircraft, i, j, h, distance):
    """Check the physical feasibility of a flight leg."""

    leg_ok = i != j                       # Origin and destination must differ
    hub_ok = i == h or j == h              # Flight must start or end at the hub
    rng_ok = distance <= aircraft.Range   # Maximum aircraft range [km]
    rwy_ok = all(A[a].Runway >= aircraft.Runway for a in (i, j))  # Both runways [m]

    return leg_ok and hub_ok and rng_ok and rwy_ok  # All constraints must hold


# ------------------------------------------------------------
# Economics (Appendices B & C)
# ------------------------------------------------------------

def flight_cost(aircraft, distance):
    """Calculate the operating cost of one flight leg (Appendix C)."""

    CX = aircraft.CX                            # Fixed operating cost [EUR/leg]
    CT = aircraft.CT * distance / aircraft.Speed# Time-based cost [EUR/leg]
    CF = aircraft.CF * FUEL_PRICE / 1.5 * distance# Fuel cost [EUR/leg]

    # Leasing is charged once per aircraft per day in the fleet optimisation.
    return CX + CT + CF                            # Total operating cost [EUR/leg]


def pax_revenue(distance, passengers):
    """Calculate passenger revenue using the OD distance (Appendix B)."""

    Y = 5.9 * distance ** (-0.76) + 0.043       # Distance-dependent yield [EUR/RPK]
    fare = Y * distance                         # Revenue per passenger [EUR/pax]

    return fare * passengers               # Total passenger revenue [EUR]


# ------------------------------------------------------------
# Network preprocessing
# ------------------------------------------------------------

def preprocess(A, h):
    """Build feasible flight networks and calculate fixed OD fares."""

    N = range(len(A))  # Airport indices

    # Calculate distances for all OD pairs, including spoke-to-spoke pairs.
    # These are also required for the revenue of connecting passengers.
    d = {(i, j): gc_dist(A, i, j)
         for i in N for j in N if i != j}  # Directional OD distances [km]

    # Precompute the revenue of one passenger for each OD pair.
    Fare = {(i, j): pax_revenue(dist, 1) for (i, j), dist in d.items()}  # [EUR/pax]

    # Store only physically feasible flight legs, separately for each type.
    Network = {k: {} for k in Fleet}

    for k, F in Fleet.items():
        for (i, j), dist in d.items():

            if not feasible_flight(A, F, i, j, h, dist):
                continue  # Exclude infeasible legs before running the DP

            bt = flight_time(F, dist)  # Block time without turnaround [min]
            cost = flight_cost(F, dist)  # Operating cost [EUR/leg]

            # Store all fixed properties used when generating a flight arc.
            Network[k][i, j] = FlightLeg(i, j, k, dist, bt, F.TAT, cost)

    return d, Network, Fare


# ------------------------------------------------------------
# Demand handling (Appendix A)
# ------------------------------------------------------------

def demand_handling(D, i, j, t, capacity=math.inf, update=False):
    """Query or allocate OD demand in the three-hour departure window (Appendix A).

    With update=False, the input array is unchanged. With update=True, allocated
    passengers are deducted from D in place. The DP must use a separate demand
    copy for each candidate path that it modifies.
    """

    if not isinstance(t, (int, np.integer)) or not 0 <= t < N_STEPS or capacity < 0:
        raise ValueError("Invalid departure time or capacity.")

    hour = t * TIME_STEP // 60  # Convert a six-minute DP step to an hour (0-23)
    pax = 0.0                   # Total passengers available or allocated

    # Use the current hour first, then the previous two, as specified in Appendix A.
    # Do not access negative hour indices (no carry-over from the previous day).
    for u in range(hour, max(-1, hour - 3), -1):

        take = min(D[u, i, j], capacity - pax)  # Limit demand by remaining capacity

        if update:
            D[u, i, j] -= take  # Deduct passengers only when allocation is requested

        pax += take             # Update the total for this OD pair
        if pax >= capacity:
            break              # No more effective seats are available

    return pax  # Passengers available or allocated [pax]



# ------------------------------------------------------------
# Network visualisation
# ------------------------------------------------------------

def plot_routes(A, h, Network):
    """Plot the physically feasible flight connections for each aircraft type."""

    # Create one geographical map per aircraft type.
    proj = ccrs.PlateCarree()   # Map projection for longitude and latitude
    geo = ccrs.Geodetic()      # Draw flight legs as great-circle connections
    fig, axs = plt.subplots(1, len(Fleet), figsize=(18, 7),
                            subplot_kw={"projection": proj})

    # Use the same geographical boundaries for all three maps.
    lons = [a.Lon for a in A]
    lats = [a.Lat for a in A]
    extent = [min(lons) - 7, max(lons) + 7,
              min(lats) - 5, max(lats) + 5]

    for ax, k in zip(axs, Fleet):
        # Add the geographical background.
        ax.set_extent(extent, crs=proj)
        ax.add_feature(cfeature.LAND, facecolor="0.95")
        ax.add_feature(cfeature.OCEAN, facecolor="#dceaf5")
        ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
        ax.add_feature(cfeature.BORDERS, linewidth=0.4)

        # Combine inbound and outbound legs so each connection is drawn once.
        lines = {tuple(sorted((i, j))) for i, j in Network[k]}
        for i, j in lines:
            ax.plot([A[i].Lon, A[j].Lon], [A[i].Lat, A[j].Lat],
                    color="tab:blue", linewidth=0.8, transform=geo, zorder=2)

        # Show all airports as black dots and the hub as a red star.
        ax.scatter(lons, lats, color="black", s=15, transform=proj, zorder=3)
        ax.scatter(A[h].Lon, A[h].Lat, color="red", marker="*",
                   s=150, transform=proj, zorder=4)

        # Add ICAO labels and the number of feasible undirected connections.
        for a in A:
            ax.text(a.Lon + 0.15, a.Lat + 0.15, a.Icao,
                    fontsize=7, transform=proj)
        ax.set_title(f"Aircraft Type {k}\n{len(lines)} feasible connections")

    # Save the figure to the results folder and display it.
    OUT_DIR.mkdir(parents=True, exist_ok=True)  # Create folder if necessary
    plot_path = OUT_DIR / "feasible_networks.png"
    fig.savefig(plot_path, dpi=300, bbox_inches="tight")
    print(f"Network map saved to: {plot_path}")
    plt.show()      # Display the map (inline when using Jupyter)
    plt.close(fig)  # Release figure memory


# ------------------------------------------------------------
# Network summary
# ------------------------------------------------------------

def print_network(A, h, d, Network):
    """Print a summary of the preprocessed aircraft networks."""

    print("\n" + "=" * 65)
    print("NETWORK PREPROCESSING RESULTS")
    print("=" * 65)

    # Print general network characteristics
    print(f"Hub airport: {A[h].Name} ({A[h].Icao})")
    print(f"Number of airports: {len(A)}")
    print(f"Number of OD pairs: {len(d)}")
    print(f"Planning horizon: {HORIZON} minutes")
    print(f"Number of time steps: {N_STEPS}")

    # Print the network characteristics for each aircraft type
    for k, aircraft in Fleet.items():

        # Identify all destinations reachable from the hub
        destinations = {
            j for i, j in Network[k]
            if i == h
        }

        print(f"\nAircraft Type {k}")
        print(f"Available aircraft: {aircraft.Fleet}")
        print(f"Effective capacity: {aircraft.Capacity} passengers")
        print(f"Feasible destinations: {len(destinations)}")
        print(f"Feasible flight legs: {len(Network[k])}")


# ------------------------------------------------------------
# Preprocessing validation
# ------------------------------------------------------------

def validate_preprocessing(A, q, h, C, D, d, Network):
    """Check the prepared input before running the dynamic programming model."""

    nA = len(A)  # Number of airports

    # Check hub identification and the completeness of the OD dictionaries.
    assert A[h].Icao == HUB_ICAO, "Incorrect hub."
    expected_od = {(i, j) for i in range(nA) for j in range(nA) if i != j}
    assert set(q) == set(d) == expected_od, "Missing or unexpected OD pairs."
    assert all(math.isfinite(v) and v > 0 for v in d.values()), "Invalid distances."

    # Check that all hourly demand estimates are finite and non-negative.
    assert C.shape == (24, nA), "Incorrect coefficient dimensions."
    assert D.shape == (24, nA, nA), "Incorrect demand dimensions."
    assert np.isfinite(C).all() and (C >= 0).all(), "Invalid coefficients."
    assert np.isfinite(D).all() and (D >= 0).all(), "Invalid hourly demand."
    assert np.allclose(D[:, range(nA), range(nA)], 0), "Nonzero self-demand."

    # Ensure no demand is created or lost when distributing the daily demand.
    assert np.allclose(C.sum(axis=0), 1.0), "Coefficients must sum to 1 per airport."
    for (i, j), demand in q.items():
        assert np.isclose(D[:, i, j].sum(), demand), f"Demand mismatch: {(i, j)}"

    # Check network completeness and physical feasibility for each aircraft type.
    for k, F in Fleet.items():
        expected = {(i, j) for (i, j), dist in d.items()
                    if feasible_flight(A, F, i, j, h, dist)}
        assert set(Network[k]) == expected, f"Incomplete or invalid network: type {k}"

        for (i, j), leg in Network[k].items():
            assert leg.TimeSteps * TIME_STEP >= leg.TotalTime, "Insufficient DP time."
            assert math.isfinite(leg.Cost) and leg.Cost > 0, "Invalid operating cost."

    print("Preprocessing validation successful.")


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

# ------------------------------------------------------------
# Fleet loop
# ------------------------------------------------------------

def fleet_loop_dp():
    """Determine the optimal aircraft fleet using dynamic programming."""

    pass  # To be implemented


# ------------------------------------------------------------
# Outputs & KPI
# ------------------------------------------------------------

def kpis():
    """Calculate the KPIs of the optimised airline network."""

    pass  # To be implemented

# ------------------------------------------------------------
# Run model
# ------------------------------------------------------------

def main():

    # Step 1: Load airport characteristics and daily OD demand
    A, q, h = construct_graph()

    # Step 2: Load hourly coefficients and calculate hourly OD demand
    C, D = hourly_demand(A, q)

    # Step 3: Construct feasible networks, distances and passenger fares
    d, Network, Fare = preprocess(A, h)

    # Step 4: Validate the preprocessed network and passenger demand
    validate_preprocessing(A, q, h, C, D, d, Network)

    # Step 5: Print network and demand characteristics
    print_network(A, h, d, Network)

    print("\nHOURLY DEMAND RESULTS")
    print(f"Total daily demand: {sum(q.values()):,.2f}")
    print(f"Total hourly demand: {D.sum():,.2f}")
    print(f"Demand array dimensions: {D.shape}")

    # Step 6: Visualise the feasible aircraft networks
    # plot_routes(A, h, Network)

    # Step 7: Dynamic programming (to be implemented)

    # Step 8: Fleet optimisation (to be implemented)

    # Step 9: Results and KPIs (to be implemented)


if __name__ == "__main__":
    main()  # Execute the model when running the Python script