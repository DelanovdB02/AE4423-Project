
"""
Passenger Mix Flow using Keypath Formulation with Column Generation Algorithm

Structure:
1. Data loading
2. Parameters
3. Restricted Master Problem & Column Generation
4. Model Output & Results
5. Model Validation


Start with only spilled columns:
- t[p, -1] being the initial RMP
- Add columns with negative reduced costs

Group 4 - Group members: 
 - Name: Ties Timmerman       | Student-ID: [ID 5636965]
 - Name: Tristan Roussou      | Student-ID: 4721640
 - Name: Delano van den Bosch | Student-ID: 6127444
"""

# Import packages
import gurobipy as gp
from gurobipy import GRB

# --------------- #
# 1. Data loading
# --------------- #
from initialization_1b import (
    L, P, CAP, D, fare,
    delta, Q, origin, destination,
    P_alt, b
)

from kpis_1b import compute_kpis, kpis, plots
from validation import validate_pax, validate_cap, sensitivity_analysis


# ------------- #
# 2. Parameters
# ------------- #
max_iter = 10
tol = 1e-6


# ------------------------------------------------ #
# 3. Restricted Master Problem & Column Generation
# ------------------------------------------------ #
def column_generation(verbose=True):

    # RMP: initially only include the spill columns (Equation 42)
    master = gp.Model("Passenger_reallocation_cg")
    master.Params.OutputFlag = int(verbose)

    # Initial columns: fictitious spill itinerary (Equation 42)
    C = [(p, -1) for p in P]
    initial_columns = len(C)

    # ---- Define constraints ---- #

    # C1: Flight capacity constraints (Equation 44)
    cap_con = {}
    for i in L:
        cap_con[i] = master.addConstr(
            gp.LinExpr() >= Q[i] - CAP[i],
            name=f"Capacity_{i}"
        )

    # C2: Itinerary demand constraints (Equation 45)
    dem_con = {}
    for p in P:
        dem_con[p] = master.addConstr(
            gp.LinExpr() <= D[p],
            name=f"Demand_{p}"
        )

    master.update()

    # Decision variables: initial spill columns
    t = {}

    for p in P:
        r = -1

        # Capacity coefficient (Equation 41)
        # Demand coefficient (Equation 45)
        coeffs = [
            delta[i, p] - b[p, r] * delta[i, r]
            for i in L
        ] + [1]

        constrs = [cap_con[i] for i in L] + [dem_con[p]]

        column = gp.Column(coeffs, constrs)

        # Decision variable t[p,r] (Equation 46)
        t[p, r] = master.addVar(
            lb=0,
            obj=fare[p] - b[p, r] * fare[r],
            vtype=GRB.CONTINUOUS,
            column=column,
            name=f"t_{p}_{r}"
        )

    master.update()

    # --- Column generation ---

    iteration = 0
    converged = False

    while True:

        # Solve RMP
        master.optimize()

        if master.Status != GRB.OPTIMAL:
            if verbose:
                print("RMP did not find optimal")
            break

        # Get dual variables
        # Flight capacity dual variables: pi[i] >= 0 (Equation 47)        
        pi = {}
        for i in L:
            pi[i] = cap_con[i].Pi

        # Itinerary demand dual variables: sigma[p] <= 0 (Equation 48)
        sigma = {}
        for p in P:
            sigma[p] = dem_con[p].Pi

        # Pricing problem: calculate reduced costs
        new_columns = []

        for p in P:
            for r in P_alt[p]:

                if (p, r) in C:
                    continue

                # Objective coefficient c[p,r] (Equation 40)
                c = fare[p] - b[p, r] * fare[r]

                # Capacity coefficient a[i,p,r] (Equation 41)
                a = {}
                for i in L:
                    a[i] = delta[i, p] - b[p, r] * delta[i, r]

                # Reduced cost calculation (Equation 49)
                # Equivalent substitution and expanded formulations (Equations 50-51)
                reduced_cost = (
                    c
                    - sum(a[i] * pi[i] for i in L)
                    - sigma[p]
                )
                # Add column if reduced cost is negative (Equation 52)
                if reduced_cost < -tol:
                    new_columns.append((p, r))

        iteration += 1

        # Check convergence
        if not new_columns:
            converged = True
            if verbose:
                print(f"Column generation converged after {iteration} iterations")
            break

        if iteration >= max_iter:
            if verbose:
                print("Maximum number of iterations reached")
            break

        # Add new columns (in iteration x); same loop as above.
        for p, r in new_columns:

            coeffs = [
                delta[i, p] - b[p, r] * delta[i, r]
                for i in L
            ] + [1]

            constrs = [cap_con[i] for i in L] + [dem_con[p]]

            column = gp.Column(coeffs, constrs)

            t[p, r] = master.addVar(
                lb=0,
                obj=fare[p] - b[p, r] * fare[r],
                vtype=GRB.CONTINUOUS,
                column=column,
                name=f"t_{p}_{r}"
            )

            C.append((p, r))

        master.update()

        if verbose:
            print(f"Iteration {iteration}: Added {len(new_columns)} columns")

    # ------------------------- #
    # 4. Model output & results
    # ------------------------- #

    if master.Status == GRB.OPTIMAL:

        KPI = compute_kpis(master, t)

        # Summary
        if verbose:
            print("\nFinal RMP solution")

            if converged:
                print(f"Column Generation converged after {iteration} iterations")
            else:
                print("Column Generation did not converge")

            print(f"Objective value: €{master.ObjVal:,.2f}")
            print(f"Total spilled passengers: {KPI['spilled']:.0f}")
            print(f"Initial columns: {initial_columns}")
            print(f"Final columns: {len(C)}")
            print(f"Iterations: {iteration}")
            
            # Decision variables: first 5 itineraries
            print("\nDecision Variables: First 5 Itineraries")

            for p in list(P)[:5]:

                reassigned = sum(
                    t[p, r].X for r in P_alt[p]
                    if r != -1 and (p, r) in t
                )

                spilled = t[p, -1].X
                remaining = D[p] - reassigned - spilled

                print(f"\nOriginal itinerary {p} (Demand: {D[p]:.0f})")
                print(f"  Remaining on original: {remaining:.2f}")

                for r in P_alt[p]:
                    if (p, r) in t:
                        print(f"  Reassigned to {r}: {t[p, r].X:.2f}")

                print(f"  Spilled: {spilled:.2f}")

            # Dual variables: first 5 flights
            print("\nCapacity Dual Variables: First 5 Flights")
            for i in list(L)[:5]:
                print(f"pi[{i}] = {cap_con[i].Pi:.2f}")

            # KPIs
            kpis(KPI)
            plots(KPI)

            # Model validation
            validate_pax(KPI)
            validate_cap(KPI, L)

    return master, t


# Run model
column_generation()


# ------------------- #
# 5. Model validation
# ------------------- #

run_sensitivity = False

if run_sensitivity:
    sensitivity_results = sensitivity_analysis(column_generation)