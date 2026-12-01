"""
- Write in the same format as this example code
- Plot all the possible routes for all planes
- Replace the aircraft values with the values in appendix D of the assignment
- Make it as compact as possible, only include the nessecary things


AE4423 - Airline Planning and Optimization - Assignment 1 (Question 1)
Hub-and-spoke fleet & network model with aircraft ROTATIONS (Equations 1-31).

Hub: Madrid (LEMF) - Southern Star - Group 4

Structure
  1. DATA            : airports/demand from DemandGroup4.xlsx, aircraft data (Appendix D)
  2. PREPROCESSING   : L, rotations R1/R2, delta, a, yield, costs, times, feasibility e
  3. MODEL           : Eq. (21)-(30)
  4. POST-PROCESSING : derived leg frequencies (31) + KPIs + Excel export
"""
import math
import pandas as pd
import gurobipy as gp
from gurobipy import GRB
from pathlib import Path



# =============================================================================
# 1. DATA
# =============================================================================
EXCEL_FILE = Path(__file__).resolve().with_name("1a_DemandGroup4.xlsx") 
SHEET      = "Group 4"
HUB_ICAO   = "LEMF"                    # Madrid

# ---- General parameters -----------------------------------------------------
LF    = 0.8        # max average load factor
ALPHA = 0.8        # revenue multiplier for transfer passengers
FUEL_PRICE = 1.42  # EUR / gallon
ELEC_PRICE = 0.07  # EUR / kWh
R_EARTH    = 6371  # km (great-circle distance)

# ---- Aircraft data (Appendix D of the assignment) ---------------------------
# !!! PLACEHOLDER VALUES - replace with the numbers from Appendix D of YOUR
# !!! assignment sheet (they were not included in the uploaded files).
# Units: speed km/h, TAT & charge in MINUTES (converted to hours below),
#        range km, runway m, lease EUR/week, CX EUR/leg, cT EUR/h,
#        cF gallon/km (conventional), battery kWh (electric), BT h/day
K  = [1, 2, 3, 4, 5]
KC = [1, 2, 3]
KE = [4, 5]
AC_DATA = {
    #      speed seats TAT  charge range  rwy   lease   CX    cT    cF   battery  BT
    1: dict(sp=550, s=45,  TAT=25, CH=0,  R=1500, RWmin=1400, LC=15000, CX=300,  cT=750,  cF=1.00, G=0,    BT=12),
    2: dict(sp=820, s=70,  TAT=35, CH=0,  R=3300, RWmin=1600, LC=34000, CX=600,  cT=775,  cF=2.00, G=0,    BT=12),
    3: dict(sp=850, s=150, TAT=45, CH=0,  R=6300, RWmin=1800, LC=80000, CX=1250, cT=1400, cF=3.75, G=0,    BT=10),
    4: dict(sp=350, s=20,  TAT=20, CH=30, R=400,  RWmin=750, LC=10000,  CX=90,  cT=750,  cF=0,    G=2130, BT=9),  # electric (placeholder)
    5: dict(sp=480, s=48,  TAT=25, CH=45, R=1000,  RWmin=950, LC=16000, CX=120,  cT=700,  cF=0,    G=8216, BT=9),  # electric (placeholder)
}

# ---- Airports & demand from Excel -------------------------------------------
raw = pd.read_excel(EXCEL_FILE, sheet_name=SHEET, header=None)

names  = raw.iloc[3, 2:].tolist()                         # city names
icao   = raw.iloc[4, 2:].tolist()
lat    = raw.iloc[5, 2:].astype(float).values
lon    = raw.iloc[6, 2:].astype(float).values
runway = raw.iloc[7, 2:].astype(float).values
slots_raw = raw.iloc[8, 2:].tolist()

N  = list(range(len(icao)))
h  = icao.index(HUB_ICAO)
# S_j only for airports with a numeric slot limit  (N_S)
S  = {j: int(slots_raw[j]) for j in N if str(slots_raw[j]).strip() not in ("-", "nan", "None")}
NS = list(S.keys())

q_mat = raw.iloc[12:12 + len(N), 2:2 + len(N)].astype(float).values
q = {(i, j): q_mat[i, j] for i in N for j in N if i != j}

# =============================================================================
# 2. PREPROCESSING
# =============================================================================
# Eq (1) directed pairs
L = [(i, j) for i in N for j in N if i != j]

# Eq (3) hub indicator
g = {i: 0 if i == h else 1 for i in N}

# Great-circle distance [km]
def gc_dist(i, j):
    p1, p2 = math.radians(lat[i]), math.radians(lat[j])
    dl = math.radians(lon[j] - lon[i])
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))

d = {(i, j): gc_dist(i, j) for (i, j) in L}

# Eq (9) yield [EUR / RPK]
Y = {(i, j): 5.9 * d[i, j] ** (-0.76) + 0.043 for (i, j) in L}

# Eq (4)-(6) rotations. A rotation is the ordered list of airports visited.
spokes = [i for i in N if i != h]
R1 = [(h, i, h) for i in spokes]
R2 = [(h, i, j, h) for i in spokes for j in spokes if i != j]
R  = R1 + R2
rot_id = {r: n for n, r in enumerate(R)}

# Eq (7) delta_ijr  (stored as list of legs per rotation) and Eq (8) a_jr
legs_of = {r: [(r[n], r[n + 1]) for n in range(len(r) - 1)] for r in R}
delta = {(i, j, r): 1 if (i, j) in legs_of[r] else 0 for (i, j) in L for r in R}   # kept for reference
a = {(j, r): sum(1 for (_, jj) in legs_of[r] if jj == j) for j in N for r in R}

# Unit conversions (min -> h)
TAT = {k: AC_DATA[k]["TAT"] / 60 for k in K}
CH  = {k: AC_DATA[k]["CH"] / 60 for k in K}
sk  = {k: AC_DATA[k]["s"] for k in K}
spk = {k: AC_DATA[k]["sp"] for k in K}
BT  = {k: AC_DATA[k]["BT"] for k in K}
LC  = {k: AC_DATA[k]["LC"] for k in K}
Rk  = {k: AC_DATA[k]["R"] for k in K}
RWmin = {k: AC_DATA[k]["RWmin"] for k in K}

# Eq (10)-(13) leg costs
CT = {(i, j, k): AC_DATA[k]["cT"] * d[i, j] / spk[k] for (i, j) in L for k in K}
CF = {(i, j, k): (AC_DATA[k]["cF"] * FUEL_PRICE / 1.5 * d[i, j] if k in KC else 0.0) for (i, j) in L for k in K}
CE = {(i, j, k): (ELEC_PRICE * AC_DATA[k]["G"] * d[i, j] / Rk[k] if k in KE else 0.0) for (i, j) in L for k in K}
C  = {(i, j, k): (1 - 0.3 * (1 - g[i] * g[j])) * (AC_DATA[k]["CX"] + CT[i, j, k] + CF[i, j, k]) + CE[i, j, k]
      for (i, j) in L for k in K}

# Eq (14) rotation cost
Crk = {(r, k): sum(C[i, j, k] for (i, j) in legs_of[r]) for r in R for k in K}

# Eq (15) turnaround time at arrival airport j
def tau(k, j):
    if j != h:
        return TAT[k]
    return 1.5 * TAT[k] if k in KC else TAT[k] + CH[k]

# Eq (16) rotation time
Trk = {(r, k): sum(d[i, j] / spk[k] + tau(k, j) for (i, j) in legs_of[r]) for r in R for k in K}

# Eq (17)-(20) rotation feasibility e_r^k
def feasible(r, k):
    if k in KC:
        if any(d[i, j] > Rk[k] for (i, j) in legs_of[r]):
            return 0
    else:
        if sum(d[i, j] for (i, j) in legs_of[r]) > Rk[k]:
            return 0
    if any(runway[j] < RWmin[k] for j in set(r)):
        return 0
    return 1

e = {(r, k): feasible(r, k) for r in R for k in K}
feas = [(r, k) for r in R for k in K if e[r, k] == 1]     # Eq (27) -> only create feasible z variables

# =============================================================================
# 3. OPTIMISATION MODEL
# =============================================================================
m = gp.Model("Hub_Rotation_Model")

x  = m.addVars(L, lb=0, vtype=GRB.CONTINUOUS, name="x")                          # Eq (28)
w  = m.addVars(L, lb=0, vtype=GRB.CONTINUOUS, name="w")                          # Eq (28)
z  = m.addVars([(rot_id[r], k) for (r, k) in feas], lb=0, vtype=GRB.INTEGER, name="z")  # Eq (29), (27)
AC = m.addVars(K, lb=0, vtype=GRB.INTEGER, name="AC")                            # Eq (30)

def zv(r, k):
    return z[rot_id[r], k]

# Eq (21) objective
revenue   = gp.quicksum(Y[i, j] * d[i, j] * (x[i, j] + ALPHA * w[i, j]) for (i, j) in L)
op_cost   = gp.quicksum(Crk[r, k] * zv(r, k) for (r, k) in feas)
lease_cost = gp.quicksum(LC[k] * AC[k] for k in K)
m.setObjective(revenue - op_cost - lease_cost, GRB.MAXIMIZE)

# Pre-build leg -> list of (r,k) using it
legs_to_rk = {l: [] for l in L}
for (r, k) in feas:
    for l in set(legs_of[r]):
        legs_to_rk[l].append((r, k))
# legs visited twice cannot occur (R1 uses (h,i) and (i,h) once each; R2 distinct legs)

for (i, j) in L:
    # Eq (22) demand
    m.addConstr(x[i, j] + w[i, j] <= q[i, j], name=f"demand_{i}_{j}")
    # Eq (23) transfers only between non-hub airports
    m.addConstr(w[i, j] <= q[i, j] * g[i] * g[j], name=f"transfer_{i}_{j}")
    # Eq (24) capacity (non-stop + transfer flow carried on leg (i,j))
    pax_on_leg = (x[i, j]
                  + (1 - g[j]) * gp.quicksum(w[i, mm] for mm in N if mm != i)
                  + (1 - g[i]) * gp.quicksum(w[mm, j] for mm in N if mm != j))
    cap = gp.quicksum(sk[k] * zv(r, k) for (r, k) in legs_to_rk[(i, j)])
    m.addConstr(pax_on_leg <= LF * cap, name=f"capacity_{i}_{j}")

# Eq (25) aircraft productivity
for k in K:
    m.addConstr(gp.quicksum(Trk[r, kk] * zv(r, kk) for (r, kk) in feas if kk == k) <= 7 * BT[k] * AC[k],
                name=f"productivity_{k}")

# Eq (26) landing slots
for j in NS:
    m.addConstr(gp.quicksum(a[j, r] * zv(r, k) for (r, k) in feas) <= S[j], name=f"slots_{j}")

m.setParam("MIPGap", 0.001)
# m.setParam("TimeLimit", 5 * 60)
m.optimize()

# =============================================================================
# 4. POST-PROCESSING
# =============================================================================
if m.SolCount == 0:
    raise SystemExit(f"No solution found, status {m.Status}")

# Eq (31) derived leg frequencies per aircraft type
zl = {(i, j, k): 0.0 for (i, j) in L for k in K}
for (r, k) in feas:
    val = zv(r, k).X
    if val > 0.5:
        for (i, j) in legs_of[r]:
            zl[i, j, k] += round(val)

tot_freq = {(i, j): sum(zl[i, j, k] for k in K) for (i, j) in L}

# ---- KPIs --------------------------------------------------------------------
rev_val   = revenue.getValue()
opc_val   = op_cost.getValue()
lease_val = lease_cost.getValue()
ASK = sum(sk[k] * d[i, j] * zl[i, j, k] for (i, j) in L for k in K)
pax_leg = {(i, j): x[i, j].X
           + (1 - g[j]) * sum(w[i, mm].X for mm in N if mm != i)
           + (1 - g[i]) * sum(w[mm, j].X for mm in N if mm != j) for (i, j) in L}
RPK = sum(pax_leg[i, j] * d[i, j] for (i, j) in L)
pax_total = sum(x[i, j].X + w[i, j].X for (i, j) in L)
pax_direct = sum(x[i, j].X for (i, j) in L)
pax_transfer = sum(w[i, j].X for (i, j) in L)
demand_total = sum(q.values())

print("\n" + "=" * 70)
print(f"Hub: {names[h]} ({icao[h]})")
print(f"Weekly profit        : {m.ObjVal:>14,.0f} EUR")
print(f"  Revenue            : {rev_val:>14,.0f} EUR")
print(f"  Operating cost     : {opc_val:>14,.0f} EUR")
print(f"  Leasing cost       : {lease_val:>14,.0f} EUR")
print(f"Passengers served    : {pax_total:>14,.0f} / {demand_total:,.0f} ({pax_total/demand_total:.1%})")
print(f"  non-stop           : {pax_direct:>14,.0f}")
print(f"  via hub (transfer) : {pax_transfer:>14,.0f}")
print(f"ASK / RPK            : {ASK:>14,.0f} / {RPK:,.0f}")
print(f"Network load factor  : {RPK/ASK:>14.1%}")
print(f"Yield (rev/RPK)      : {rev_val/RPK:>14.4f} EUR")
print(f"CASK / RASK          : {(opc_val+lease_val)/ASK:.4f} / {rev_val/ASK:.4f} EUR")
print(f"MIP gap              : {m.MIPGap:.4%}")

print("\nFleet:")
for k in K:
    hours = sum(Trk[r, kk] * zv(r, kk).X for (r, kk) in feas if kk == k)
    util = hours / (7 * BT[k] * AC[k].X) if AC[k].X > 0.5 else 0
    print(f"  Type {k} ({'electric' if k in KE else 'conv.'}): {round(AC[k].X):>3d} aircraft, "
          f"{hours:7.1f} block h/week, utilisation {util:.1%}")

print("\nAirport landing slots used:")
for j in NS:
    used = sum(a[j, r] * zv(r, k).X for (r, k) in feas)
    print(f"  {icao[j]} ({names[j]}): {used:.0f} / {S[j]}")

print("\nWeekly flight frequencies (leg, aircraft type):")
for (i, j) in L:
    for k in K:
        if zl[i, j, k] > 0:
            print(f"  {icao[i]} -> {icao[j]}  type {k}: {int(zl[i, j, k])}")

print("\nRotations flown:")
for (r, k) in feas:
    v = zv(r, k).X
    if v > 0.5:
        print(f"  {' - '.join(icao[n] for n in r)}  type {k}: {round(v)}x per week")

# ---- Excel export ------------------------------------------------------------
with pd.ExcelWriter("results_assignment1.xlsx") as xw:
    pd.DataFrame([{"from": icao[i], "to": icao[j], "type": k, "freq/week": int(zl[i, j, k]),
                   "dist_km": d[i, j], "seats/week": sk[k] * zl[i, j, k]}
                  for (i, j) in L for k in K if zl[i, j, k] > 0]).to_excel(xw, sheet_name="Frequencies", index=False)
    pd.DataFrame([{"rotation": " - ".join(icao[n] for n in r), "type": k, "per week": round(zv(r, k).X)}
                  for (r, k) in feas if zv(r, k).X > 0.5]).to_excel(xw, sheet_name="Rotations", index=False)
    pd.DataFrame([{"from": icao[i], "to": icao[j], "demand": q[i, j], "nonstop": x[i, j].X,
                   "transfer": w[i, j].X} for (i, j) in L if x[i, j].X + w[i, j].X > 1e-6]).to_excel(xw, sheet_name="Passengers", index=False)
    pd.DataFrame([{"type": k, "aircraft": round(AC[k].X)} for k in K]).to_excel(xw, sheet_name="Fleet", index=False)

