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
import matplotlib.pyplot as plt     
import cartopy.crs as ccrs           
import cartopy.feature as cfeature  

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

EXCEL_FILE = DATA_DIR / "DemandGroup4_part2.xlsx"  # Daily OD demand and airport data
COEF_FILE = DATA_DIR / "HourCoefficients.xlsx"     # Hourly demand coefficients
SHEET = "Group 4"                                 # Excel worksheet

OUT_DIR = Path(__file__).resolve().parent.parent / "results"

HUB_ICAO = "LEMF"

LF = 0.8
FUEL_PRICE = 1.42
R_EARTH = 6371

ADD_FLIGHT_TIME = 30      # minutes
TIME_STEP = 6             # minutes
HORIZON = 24 * 60         # minutes
N_STEPS = HORIZON // TIME_STEP
MIN_BLOCK_TIME = 8 * 60   # minutes

class Airport:
    def __init__(self, icao, name, lat, lon, runway):
        self.Icao = icao
        self.Name = name
        self.Lat = lat
        self.Lon = lon
        self.Runway = runway     # metres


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
        self.Capacity = math.floor(LF * seats)   # Effective passenger capacity [pax]
        self.TAT = TAT                          # Average turnaround time [min]
        self.Range = range_                     # Maximum flight range [km]
        self.Runway = runway                    # Minimum required runway length [m]

        # Aircraft operating and leasing costs
        self.Lease = lease                      # Daily leasing cost [EUR/day]
        self.CX = CX                            # Fixed operating cost [EUR/leg]
        self.CT = CT                            # Time-based cost parameter [EUR/h]
        self.CF = CF                            # Fuel cost parameter [gallon/km]

        # Fleet availability
        self.Fleet = fleet                      # Maximum available aircraft of this type

#       speed seats TAT range runway lease  CX  CT   CF   fleet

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
        self.Origin = i                     # Index of departure airport
        self.Destination = j                # Index of arrival airport
        self.AircraftType = k               # Aircraft type operating the leg

        # Physical flight characteristics
        self.Distance = distance            # Great-circle distance [km]
        self.BlockTime = block_time          # Flight time incl. additional 30 min [min]
        self.TAT = turnaround                # Turnaround time at destination [min]

        # Time required within the DP network
        self.TotalTime = block_time + turnaround    # Flight and turnaround time [min]

        self.TimeSteps = math.ceil(
            self.TotalTime / TIME_STEP              # Round up to feasible DP time step
        )

        # Economic characteristics
        self.Cost = cost                    # Total operating cost of the leg [EUR]

class State:
    """Stores a candidate solution at a node in the DP network."""

    def __init__(self, profit=-math.inf, next_node=None,
                 demand=None, spare=0, block_time=0,
                 first_flight=None, path=None):

        self.profit = profit              # Total remaining operating profit [EUR]
        self.next_node = next_node        # Next (airport, time step) on the path
        self.demand = demand              # Remaining OD demand after serving this path
        self.spare = spare                # Available seats on the next flight
        self.block_time = block_time      # Accumulated block time of the remaining path [min]
        self.first_flight = first_flight  # Next actual flight, required for transfer passengers
        self.path = path                  # Sequence of remaining flight and ground arcs



def construct_graph():
    """Load airport characteristics, daily OD demand and the hub index."""

    # Read the Excel worksheet without automatically assigning headers
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET, header=None)

    # Identify the columns containing airport information
    airport_cols = df.columns[2:][df.iloc[4, 2:].notna()]

    # Create an empty list to store Airport objects
    Airports = []

    # Read the characteristics of each airport
    for j in airport_cols:

        Airports.append(
            Airport(
                icao=str(df.iloc[4, j]).strip(),  # ICAO code
                name=str(df.iloc[3, j]).strip(),  # Airport name
                lat=float(df.iloc[5, j]),         # Latitude [degrees]
                lon=float(df.iloc[6, j]),         # Longitude [degrees]
                runway=float(df.iloc[7, j])       # Runway length [m]
            )
        )

    # Find the index of the hub airport
    airport_codes = [a.Icao for a in Airports]
    h = airport_codes.index(HUB_ICAO)

    # Determine the number of airports
    nA = len(Airports)

    # Extract the daily origin-destination demand matrix
    demand = df.iloc[11:11 + nA, airport_cols].copy()

    # Assign the origin and destination ICAO codes to the matrix
    demand.index = df.iloc[11:11 + nA, 1].astype(str).str.strip().tolist()
    demand.columns = df.iloc[10, airport_cols].astype(str).str.strip().tolist()

    # Ensure that the demand matrix follows the same airport order
    demand = demand.loc[airport_codes, airport_codes]

    # Convert all demand values to numerical values
    demand = demand.apply(pd.to_numeric, errors="raise")

    # Check for missing or invalid demand values
    if demand.isna().any().any() or (demand < 0).any().any():
        raise ValueError("The demand matrix contains missing or negative values.")

    # Store daily demand in a dictionary for every OD pair
    q = {
        (i, j): float(demand.iloc[i, j])
        for i in range(nA)
        for j in range(nA)
        if i != j                         # Exclude demand from an airport to itself
    }

    return Airports, q, h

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

    # Convert angular distance into great-circle distance [km]
    distance = 2 * R_EARTH * math.asin(math.sqrt(a))

    return distance

def flight_time(aircraft, distance):
    """Calculate the block time of a flight leg [min]."""

    # Calculate the cruise flight time
    cruise_time = (distance / aircraft.Speed) * 60  # Convert hours to minutes

    # Include the additional take-off and approach time
    bt = cruise_time + ADD_FLIGHT_TIME              # Total block time [min]

    return bt


def feasible_flight(A, aircraft, i, j, h, distance):
    """Check whether an aircraft can physically operate a flight leg."""

    # C1: Departure and arrival airport must be different
    if i == j:
        return False

    # C2: Every flight must depart from or arrive at the hub
    if i != h and j != h:
        return False

    # C3: Flight distance must not exceed the aircraft range
    if distance > aircraft.Range:
        return False

    # C4: Departure airport must have a sufficiently long runway
    if A[i].Runway < aircraft.Runway:
        return False

    # C5: Arrival airport must have a sufficiently long runway
    if A[j].Runway < aircraft.Runway:
        return False

    # The flight is feasible if all physical constraints are satisfied
    return True


# ---------
# Economics
#----------

def flight_cost(aircraft, distance):
    """Calculate operating costs per flight leg (Appendix C)."""

    CX = aircraft.CX                                  # Fixed operating costs [EUR/leg]
    CT = aircraft.CT * distance / aircraft.Speed       # Time-based costs [EUR/leg]
    CF = aircraft.CF * FUEL_PRICE / 1.5 * distance      # Fuel costs [EUR/leg]

    TotalCost = CX + CT + CF                           # Total operating costs [EUR/leg]

    return TotalCost                               # Total operating costs [EUR/leg]

def pax_revenue(distance, passengers):
    """Calculate total passenger revenue according to Appendix B."""

    Y = 5.9 * distance ** (-0.76) + 0.043   # Distance-dependent yield [EUR/RPK]
    fare = Y * distance                    # Revenue per passenger [EUR/pax]

    revenue = fare * passengers             # Total passenger revenue [EUR]

    return revenue                          # Total passenger revenue [EUR]

# ------------------------------------------------------------
# Network preprocessing
# ------------------------------------------------------------

def preprocess(A, h):
    """Construct the physically feasible flight network per aircraft type."""

    # Define the indices of all airports
    N = range(len(A))

    # Calculate great-circle distances for all OD pairs
    d = {
        (i, j): gc_dist(A, i, j)
        for i in N
        for j in N
        if i != j                         # Exclude self-connections
    }

    # Create a separate network dictionary for each aircraft type
    Network = {k: {} for k in Fleet}

    # Evaluate all possible flight legs for each aircraft type
    for k, aircraft in Fleet.items():

        # Loop over all origin-destination combinations
        for (i, j), distance in d.items():

            # Exclude flights violating physical network constraints
            if not feasible_flight(A, aircraft, i, j, h, distance):
                continue

            # Calculate the block time of the feasible flight
            bt = flight_time(aircraft, distance)      # [min]

            # Calculate the operating costs of the feasible flight
            cost = flight_cost(aircraft, distance)   # [EUR/leg]

            # Create and store a FlightLeg object for this connection
            Network[k][i, j] = FlightLeg(
                i=i,                                # Origin airport index
                j=j,                                # Destination airport index
                k=k,                                # Aircraft type
                distance=distance,                   # Flight distance [km]
                block_time=bt,                       # Block time [min]
                turnaround=aircraft.TAT,             # Turnaround time [min]
                cost=cost                            # Operating cost [EUR]
            )

    return d, Network



# ------------------------------------------------------------
# Network visualisation
# ------------------------------------------------------------

def plot_routes(A, h, Network):
    #Plot all physically feasible flight connections per aircraft type in a nice graph.

    # Define geographic projections
    proj = ccrs.PlateCarree()          # Projection used for the map
    geo = ccrs.Geodetic()              # Projection for great-circle routes

    # Create one subplot for each aircraft type
    fig, axs = plt.subplots(
        1, len(Fleet),
        figsize=(18, 7),
        subplot_kw={"projection": proj}
    )

    # Extract airport coordinates
    lons = [a.Lon for a in A]
    lats = [a.Lat for a in A]

    # Define a common geographical extent for all maps
    extent = [
        min(lons) - 2, max(lons) + 2,
        min(lats) - 2, max(lats) + 2
    ]

    # Create a separate network map for each aircraft type
    for ax, k in zip(axs, Fleet):

        # Set the geographical extent
        ax.set_extent(extent, crs=proj)

        # Add geographical background features
        ax.add_feature(cfeature.LAND, facecolor="0.95")
        ax.add_feature(cfeature.OCEAN, facecolor="#dceaf5")
        ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
        ax.add_feature(cfeature.BORDERS, linewidth=0.4, linestyle=":")

        # Add geographical gridlines
        gl = ax.gridlines(
            draw_labels=True,
            linewidth=0.3,
            color="gray",
            alpha=0.5,
            linestyle="--"
        )

        gl.top_labels = False       # Remove labels from the top
        gl.right_labels = False     # Remove labels from the right

        # Combine inbound and outbound legs into single map connections
        lines = {
            tuple(sorted((i, j)))
            for i, j in Network[k]
        }

        # Plot all feasible flight connections
        for i, j in lines:

            ax.plot(
                [A[i].Lon, A[j].Lon],
                [A[i].Lat, A[j].Lat],
                color="tab:blue",
                linewidth=0.8,
                alpha=0.7,
                transform=geo,
                zorder=2
            )

        # Plot all airports
        ax.scatter(
            lons, lats,
            color="black",
            s=15,
            transform=proj,
            zorder=3
        )

        # Highlight the hub airport
        ax.scatter(
            A[h].Lon, A[h].Lat,
            color="red",
            marker="*",
            s=150,
            transform=proj,
            zorder=4
        )

        # Add ICAO labels to all airports
        for a in A:

            ax.text(
                a.Lon + 0.15,
                a.Lat + 0.15,
                a.Icao,
                fontsize=7,
                transform=proj,
                zorder=5
            )

        # Add the aircraft type and number of feasible connections
        ax.set_title(
            f"Aircraft Type {k}\n"
            f"{len(lines)} feasible connections"
        )

    # Create the output directory if it does not exist
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save the figure
    plt.tight_layout()

    plt.savefig(
        OUT_DIR / "feasible_networks.png",
        dpi=300,
        bbox_inches="tight"
    )

    # Display the network maps
    plt.show()
    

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
#def fleet_loop_dp():
    """"Lecture 7 loop
    idk yet
    """

# -------------
# Outputs & KPI
# -------------
#def kpis():
    """"Determine the optimal number and type of aircraft, the routing of each aircraft, and
        corresponding departure times and block times."""

#def print_solution():


#def visualisation():



# ------------------------------------------------------------
# Run model
# ------------------------------------------------------------

def main():

    # Load airport characteristics and daily OD demand
    Airports, q, h = construct_graph()

    # Calculate distances and feasible flight legs per aircraft type
    d, Network = preprocess(Airports, h)

    # Print the number of feasible flight legs per aircraft type
    for k in Fleet:
        print(f"Aircraft Type {k}: {len(Network[k])} feasible flight legs")

    # Plot all physically feasible flight connections
    plot_routes(Airports, h, Network)


if __name__ == "__main__":
    main()    # Execute the main function when running the script