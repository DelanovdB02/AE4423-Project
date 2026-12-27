# #=============================================================================================================================
# # Code for the Hub-and-spoke fleet & network problem with aircraft ROTATIONS (AE4423 Assignment 1, Question 1A)
# # Hub: Madrid (LEMF) - Southern Star - Group 4
# # Group members: 
# # - Name: Ties Timmerman       | Student-ID: [ID 5636965]
# # - Name: Tristan Roussou      | Student-ID: 4721640
# # - Name: Delano van den Bosch | Student-ID: 6127444
# #=============================================================================================================================
from gurobipy import *
from openpyxl import *
from time import *
import math
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature


EXCEL_FILE = "DemandGroup4.xlsx"
SHEET      = "Group 4"
HUB_ICAO   = "LEMF"
ALPHA  = 0.8           #revenue multiplier for transfer pax
LF     = 0.8           # max load factor
FUEL_PRICE = 1.42 
ELEC_PRICE = 0.07
R_EARTH = 6371


#=============================================================================================================================
#  Create the model which represent the airports and the aircraft types
#=============================================================================================================================
class Airport:
    def __init__(self, icao, name, lat, lon, runway, slots):
        self.Icao   = icao
        self.Name   = name
        self.Lat    = lat
        self.Lon    = lon
        self.Runway = runway    # In meters
        self.Slots  = slots     

class Aircraft:
    def __init__(self, speed, seats, TAT, charge, range_, runway, lease, CX, cT, cF, G, BT, electric):
        self.Speed    = speed            # km/h
        self.Seats    = seats            # -
        self.Range    = range_           # km
        self.Runway   = runway           # m
        self.TAT      = TAT / 60         # min -> h
        self.Charge   = charge / 60      # min -> h
        self.Lease    = lease
        self.CX       = CX
        self.cT       = cT
        self.cF       = cF
        self.G        = G
        self.BT       = BT
        self.Electric = electric


#                 speed seats TAT chg range rwy   lease  CX   cT   cF   G    BT  electric
Fleet = {1: Aircraft(550,  45, 25,  0, 1500, 1400, 15000,  300,  750, 1.00,    0, 12, False),
         2: Aircraft(820,  70, 35,  0, 3300, 1600, 34000,  600,  775, 2.00,    0, 12, False),
         3: Aircraft(850, 150, 45,  0, 6300, 1800, 80000, 1250, 1400, 3.75,    0, 10, False),
         4: Aircraft(350,  20, 20, 20,  400,  750, 10000,   90,  750, 0,   2130,  9, True),
         5: Aircraft(480,  48, 25, 45, 1000,  950, 16000,  120,  750, 0,   8216,  9, True)}


#=============================================================================================================================
#  Begin Auxiliar Functions
#=============================================================================================================================

#read airports and demand from the excel file
def construct_graph():
    ws   = load_workbook(EXCEL_FILE, read_only=True, data_only=True)[SHEET]
    rows = tuple(ws.iter_rows(values_only=True))
    nA   = len(rows[4][2:])
    Airports = []
    for j in range(2, 2 + nA):
        sl = rows[8][j]
        Airports.append(Airport(rows[4][j], rows[3][j], float(rows[5][j]), float(rows[6][j]), float(rows[7][j]),
                                None if str(sl).strip() in ("-", "nan", "None") else int(sl)))
    h = [a.Icao for a in Airports].index(HUB_ICAO)
    q = {(i, j): float(rows[12 + i][2 + j]) for i in range(nA) for j in range(nA) if i != j}
    return Airports, q, h


#great-circle distance [km]
def gc_dist(A, i, j):
    p1 = math.radians(A[i].Lat) 
    p2 = math.radians(A[j].Lat)
    dl = math.radians(A[j].Lon - A[i].Lon)
    a  = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))


#distances, rotations (h-i-h and h-i-j-h) and feasibility e[r,k]
def preprocess(A, h):
    N  = range(len(A))
    d  = {(i, j): gc_dist(A, i, j) for i in N for j in N if i != j}
    sp = [i for i in N if i != h]
    R  = [(h, i, h) for i in sp] + [(h, i, j, h) for i in sp for j in sp if i != j]
    legs_of = [[(r[n], r[n + 1]) for n in range(len(r) - 1)] for r in R]
    e = {}
    for n, r in enumerate(R):
        for k, F in Fleet.items():
            dist = [d[l] for l in legs_of[n]]
            rng_ok = (sum(dist) if F.Electric else max(dist)) <= F.Range
            e[n, k] = int(rng_ok and all(A[j].Runway >= F.Runway for j in set(r)))
    return d, R, legs_of, e


#leg cost (Eq. 10-13) and turnaround time at arrival airport j (Eq. 15)
def leg_cost(i, j, k, dist, h):
    F  = Fleet[k]
    CF = 0 if F.Electric else F.cF * FUEL_PRICE / 1.5 * dist
    CE = ELEC_PRICE * F.G * dist / F.Range if F.Electric else 0
    return (1 - 0.3 * (i == h or j == h)) * (F.CX + F.cT * dist / F.Speed + CF) + CE

def tau(k, j, h):
    F = Fleet[k]
    return F.TAT if j != h else (F.TAT + F.Charge if F.Electric else 1.5 * F.TAT)


#plot all feasible routes (union of the legs of all feasible rotations) for every aircraft type, on a map
def plot_routes(A, h, R, legs_of, e):
    proj, geo = ccrs.PlateCarree(), ccrs.Geodetic()          # map projection / great-circle line transform
    fig, axs = plt.subplots(2, 3, figsize=(18, 10), subplot_kw={"projection": proj})
    axs = axs.ravel()

    # common map extent, with a margin around the airports
    lons, lats = [a.Lon for a in A], [a.Lat for a in A]
    pad = 2
    extent = [min(lons) - pad, max(lons) + pad, min(lats) - pad, max(lats) + pad]

    for ax, k in zip(axs, Fleet):
        rots = [n for n in range(len(R)) if e[n, k]]
        legs = {tuple(sorted(l)) for n in rots for l in legs_of[n]}

        ax.set_extent(extent, crs=proj)
        ax.add_feature(cfeature.LAND, facecolor="0.95", zorder=0)
        ax.add_feature(cfeature.OCEAN, facecolor="#dceaf5", zorder=0)
        ax.add_feature(cfeature.COASTLINE, linewidth=0.5, zorder=1)
        ax.add_feature(cfeature.BORDERS, linewidth=0.4, linestyle=":", zorder=1)
        gl = ax.gridlines(draw_labels=True, linewidth=0.3, color="gray", alpha=0.5, linestyle="--")
        gl.top_labels = gl.right_labels = False
        gl.xlabel_style = gl.ylabel_style = {"size": 7}

        for (i, j) in legs:
            ax.plot([A[i].Lon, A[j].Lon], [A[i].Lat, A[j].Lat], color="tab:blue", lw=0.6, alpha=0.6,
                    transform=geo, zorder=2)
        ax.scatter(lons, lats, c="k", s=15, transform=proj, zorder=3)
        ax.scatter(A[h].Lon, A[h].Lat, c="r", marker="*", s=200, transform=proj, zorder=4)
        for a in A:
            ax.annotate(a.Icao, (a.Lon, a.Lat), fontsize=7, xytext=(3, 3), textcoords="offset points",
                        xycoords=proj._as_mpl_transform(ax), zorder=5)
        ax.set_title(f"Type {k} ({'electric' if Fleet[k].Electric else 'conv.'}): {len(rots)} rotations, {len(legs)} legs")
    axs[5].axis("off")
    plt.tight_layout()
    plt.savefig("routes_all_aircraft.png", dpi=150)
    plt.show()


#check if optimization was successful
def check_model_status(model):
    status = model.status
    if status != GRB.Status.OPTIMAL:
        if status == GRB.Status.UNBOUNDED:
            print('The model cannot be solved because it is unbounded')
        elif status == GRB.Status.INFEASIBLE:
            print('The model is infeasible; computing IIS')
            model.computeIIS()
            print('The following constraint(s) cannot be satisfied:')
            for c in model.getConstrs():
                if c.IISConstr:
                    print(c.constrName)
        elif status != GRB.Status.INF_OR_UNBD:
            print('Optimization was stopped with status', status)
        exit(0)


#print the result of the optimization into a readable text format
def print_model_result(model, A, q, h, R, legs_of, feas, x, w, z, AC, Trk, revenue, op_cost, lease_cost):
    pax = sum(x[l].X + w[l].X for l in x)
    print('Hub:', A[h].Name, '| Weekly profit =', round(model.ObjVal))
    print('Revenue =', round(revenue.getValue()), '| Operating cost =', round(op_cost.getValue()),
          '| Leasing cost =', round(lease_cost.getValue()))
    print('Passengers =', round(pax), '/', round(sum(q.values())), '| via hub =', round(sum(w[l].X for l in w)))
    for k in Fleet:
        hrs = sum(Trk[n, kk] * z[n, kk].X for (n, kk) in feas if kk == k)
        print(f'Type {k}: {round(AC[k].X)} aircraft, {hrs:.1f} block h/week')
    for (n, k) in feas:
        if z[n, k].X > 0.5:
            print(' - '.join(A[i].Icao for i in R[n]), f'type {k}:', round(z[n, k].X), 'x per week')


#=============================================================================================================================
#  Optimization of the Model through Gurobi
#=============================================================================================================================
def Hub_Problem(A, q, h, d, R, legs_of, e):
    "Solve the hub-and-spoke rotation problem (Eq. 21-30) using integer programming."
    N  = range(len(A))
    L  = list(d.keys())
    K  = list(Fleet)
    g  = {i: int(i != h) for i in N}
    Y  = {l: 5.9 * d[l] ** (-0.76) + 0.043 for l in L}                                    # yield [EUR/RPK]
    feas = [(n, k) for n in range(len(R)) for k in K if e[n, k]]                           # only feasible z
    Crk = {(n, k): sum(leg_cost(i, j, k, d[i, j], h) for (i, j) in legs_of[n]) for (n, k) in feas}
    Trk = {(n, k): sum(d[i, j] / Fleet[k].Speed + tau(k, j, h) for (i, j) in legs_of[n]) for (n, k) in feas}

    model = Model("Hub_Rotation")

    # Decision Variables
    x  = model.addVars(L, lb=0, vtype=GRB.CONTINUOUS, name="x")      # non-stop pax
    w  = model.addVars(L, lb=0, vtype=GRB.CONTINUOUS, name="w")      # transfer pax
    z  = model.addVars(feas, lb=0, vtype=GRB.INTEGER, name="z")      # rotations per week
    AC = model.addVars(K, lb=0, vtype=GRB.INTEGER, name="AC")        # fleet size

    # Objective (Eq. 21)
    revenue    = quicksum(Y[l] * d[l] * (x[l] + ALPHA * w[l]) for l in L)
    op_cost    = quicksum(Crk[n, k] * z[n, k] for (n, k) in feas)
    lease_cost = quicksum(Fleet[k].Lease * AC[k] for k in K)
    model.setObjective(revenue - op_cost - lease_cost, GRB.MAXIMIZE)

    legs_to_rk = {l: [] for l in L}
    for (n, k) in feas:
        for l in set(legs_of[n]):
            legs_to_rk[l].append((n, k))

    for (i, j) in L:
        model.addConstr(x[i, j] + w[i, j] <= q[i, j], name=f'Demand({i},{j})')                        # Eq. 22
        model.addConstr(w[i, j] <= q[i, j] * g[i] * g[j], name=f'Transfer({i},{j})')                  # Eq. 23
        pax = (x[i, j] + (1 - g[j]) * quicksum(w[i, m] for m in N if m != i)
                       + (1 - g[i]) * quicksum(w[m, j] for m in N if m != j))
        model.addConstr(pax <= LF * quicksum(Fleet[k].Seats * z[n, k] for (n, k) in legs_to_rk[i, j]),
                        name=f'Capacity({i},{j})')                                                    # Eq. 24

    for k in K:                                                                                       # Eq. 25
        model.addConstr(quicksum(Trk[n, kk] * z[n, kk] for (n, kk) in feas if kk == k) <= 7 * Fleet[k].BT * AC[k],
                        name=f'Productivity({k})')

    for j in N:                                                                                       # Eq. 26
        if A[j].Slots is not None:
            model.addConstr(quicksum(sum(1 for (_, jj) in legs_of[n] if jj == j) * z[n, k] for (n, k) in feas)
                            <= A[j].Slots, name=f'Slots({j})')

    model.setParam("MIPGap", 0.001)
    model.setParam("LogFile", 'log_file')
    model.optimize()

    check_model_status(model)
    print_model_result(model, A, q, h, R, legs_of, feas, x, w, z, AC, Trk, revenue, op_cost, lease_cost)


#=============================================================================================================================
#  Run the Program
#=============================================================================================================================
if __name__ == '__main__':
    Airports, q, h = construct_graph()
    d, R, legs_of, e = preprocess(Airports, h)

    # PLOT ALL POSSIBLE ROUTES PER AIRCRAFT TYPE
    #plot_routes(Airports, h, R, legs_of, e)    # This generates the maps when the cartopy package is installed 

    # RUN HUB PROBLEM
    start_time = time()
    Hub_Problem(Airports, q, h, d, R, legs_of, e)
    print('Run Time =', time() - start_time)

if __name__ == '__main__':

    print("Starting program...", flush=True)

    # Load data
    Airports, q, h = construct_graph()
    print("Data loaded successfully.", flush=True)

    # Generate rotations
    d, R, legs_of, e = preprocess(Airports, h)
    print("Preprocessing completed.", flush=True)
    print(f"Number of airports: {len(Airports)}")
    print(f"Number of rotations: {len(R)}")

    # RUN HUB PROBLEM
    print("Starting Gurobi optimization...", flush=True)
    start_time = time()

    Hub_Problem(Airports, q, h, d, R, legs_of, e)

    print('Run Time =', time() - start_time)

    # PLOT ALL POSSIBLE ROUTES PER AIRCRAFT TYPE
    # plot_routes(Airports, h, R, legs_of, e)

    print("Program completed successfully.")
