
"""
KPIs are shared by model_1b.py and colgen_1b.py
Input of KPI equals the value of t[p,r]

Group 4 - Group members: 
 - Name: Ties Timmerman       | Student-ID: [ID 5636965]
 - Name: Tristan Roussou      | Student-ID: 4721640
 - Name: Delano van den Bosch | Student-ID: 6127444
"""

from initialization_1b import (
    L, P, CAP, D, fare,
    delta, Q, origin, destination,
    P_alt, b
)

import matplotlib.pyplot as plt


def compute_kpis(model, t):
    KPI = {}

    # Passengers
    KPI['total_demand'] = sum(D[p] for p in P)

    KPI['spilled'] = sum(
        t[p, -1].X for p in P if (p, -1) in t
    )

    KPI['reassigned'] = sum(
        t[p, r].X
        for p in P for r in P_alt[p]
        if r != -1 and (p, r) in t
    )

    KPI['recaptured'] = sum(
        b[p, r] * t[p, r].X
        for p in P for r in P_alt[p]
        if r != -1 and (p, r) in t
    )

    KPI['rejected'] = KPI['reassigned'] - KPI['recaptured']
    KPI['lost'] = KPI['spilled'] + KPI['rejected']
    KPI['travelling'] = KPI['total_demand'] - KPI['lost']

    KPI['spill_rate'] = KPI['spilled'] / KPI['total_demand'] if KPI['total_demand'] > 0 else 0
    KPI['recapture_rate'] = KPI['recaptured'] / KPI['reassigned'] if KPI['reassigned'] > 0 else 0
    KPI['lost_share'] = KPI['lost'] / KPI['total_demand'] if KPI['total_demand'] > 0 else 0


    # Load and capacities per flight (Qi - removed + recaptured)
    load = {}

    for i in L:

        removed = sum(
            delta[i, p] * t[p, r].X
            for p in P for r in P_alt[p]
            if (p, r) in t
        )

        added = sum(
            delta[i, r] * b[p, r] * t[p, r].X
            for p in P for r in P_alt[p]
            if r != -1 and (p, r) in t
        )

        load[i] = Q[i] - removed + added

    KPI['load'] = load


    # Capacities
    KPI['total_capacity'] = sum(CAP[i] for i in L)
    KPI['total_leg_demand'] = sum(Q[i] for i in L)
    KPI['seats_used'] = sum(load.values())
    KPI['unused_seats'] = KPI['total_capacity'] - KPI['seats_used']
    KPI['load_factor'] = KPI['seats_used'] / KPI['total_capacity'] if KPI['total_capacity'] > 0 else 0
    KPI['flights_full'] = sum(1 for i in L if load[i] >= CAP[i] - 1e-6)


    # Revenues
    KPI['potential_revenue'] = sum(D[p] * fare[p] for p in P)
    KPI['lost_revenue'] = model.ObjVal
    KPI['retained_revenue'] = KPI['potential_revenue'] - KPI['lost_revenue']

    KPI['revenue_recovered'] = sum(
        b[p, r] * fare[r] * t[p, r].X
        for p in P for r in P_alt[p]
        if r != -1 and (p, r) in t
    )

    return KPI

def plots(KPI):
    # Total passenger distribution
    original = KPI['travelling'] - KPI['recaptured']

    labels = ['Original itinerary', 'Recaptured', 'Rejected', 'Spilled']
    values = [original, KPI['recaptured'], KPI['rejected'], KPI['spilled']]
    colors = ['#8EBAE5', '#91D6A3', '#F6BD83', '#E99A9A']

    plt.figure(figsize=(9, 3))
    left = 0

    for label, value, color in zip(labels, values, colors):
        plt.barh('Passenger demand', value, left=left, color=color,
                label=f'{label}: {value:,.0f}')
        left += value

    plt.xlabel('Number of passengers')
    plt.title('Passenger Distribution')
    plt.legend(loc='upper center', bbox_to_anchor=(0.5, -0.5), ncol=2)
    plt.tight_layout()
    plt.savefig('plots/passenger_distribution.png', dpi=300, bbox_inches='tight')
    plt.show()


def kpis(KPI):

    print("\n--- Passengers ---")
    print(f"Total demand:       {KPI['total_demand']:,.0f} passengers")
    print(f"Directly Spilled:   {KPI['spilled']:,.0f} passengers")
    print(f"Reassigned:         {KPI['reassigned']:,.0f} passengers")
    print(f"Recaptured:         {KPI['recaptured']:,.0f} passengers")
    print(f"Rejected:           {KPI['rejected']:,.0f} passengers")
    print(f"Lost (spilled + rejected): {KPI['lost']:,.0f} passengers")
    print(f"Travelling:         {KPI['travelling']:,.0f} passengers")
    print(f"Spill rate:         {KPI['spill_rate']:.1%}")
    print(f"Recapture rate:     {KPI['recapture_rate']:.1%}")
    print(f"Lost share:         {KPI['lost_share']:.1%}")

    print("\n--- Capacities ---")
    print(f"Total capacity:     {KPI['total_capacity']:,.0f} seats")
    print(f"Total leg demand:   {KPI['total_leg_demand']:,.0f} passengers")
    print(f"Seats used:         {KPI['seats_used']:,.0f} seats")
    print(f"Unused seats:       {KPI['unused_seats']:,.0f} seats")
    print(f"Load factor:        {KPI['load_factor']:.1%}")
    print(f"Flights full:       {KPI['flights_full']}/{len(L)} ({KPI['flights_full']/len(L):.1%})")

    print("\n--- Revenues ---")
    print(f"Potential revenue:  €{KPI['potential_revenue']:,.2f}")
    print(f"Lost revenue:       €{KPI['lost_revenue']:,.2f} (MINIMIZED)")
    print(f"Retained revenue:   €{KPI['retained_revenue']:,.2f}")
    print(f"Revenue recovered by recapturing: €{KPI['revenue_recovered']:,.2f}")