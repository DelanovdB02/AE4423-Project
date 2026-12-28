from stagecoach.arc import Arc
from stagecoach.solution import Solution
from stagecoach.station import Station


class ShortestPathSolver:
    """Shortest Path Solver"""
    def __init__(self, stations: list[Station], arcs: list[Arc]):
        self.stations: list[Station] = stations
        self.arcs: list[Arc] = arcs
        self.start = self._get_start()
        self.end = self._get_end()
        # Dynamic Programming table, mapping a station to the solution of the corresponding subproblem
        self.table: dict[Station, Solution] = {station: Solution(station) for station in self.stations}

    def _get_start(self) -> Station:
        return [s for s in self.stations if s.stage == 1][0]

    def _get_end(self) -> Station:
        return max(self.stations, key=lambda s: s.stage)

    def _get_stations(self, stage: int) -> list[Station]:
        return [s for s in self.stations if s.stage == stage]

    def _get_arcs_from(self, station: Station) -> list[Arc]:
        return [arc for arc in self.arcs if arc.origin == station]

    def _get_optimal_route(self) -> tuple[list[Station], float]:
        route: list[Station] = []
        total_cost = self.table[self.start].total_cost
        cur_station = self.start
        while cur_station is not None:
            route.append(cur_station)
            cur_station = self.table[cur_station].next_station

        return route, total_cost

    def solve(self) -> tuple[list[Station], float]:
        # Base case, reaching `end` from `end` has a cost of 0
        self.table[self.end].total_cost = 0
        # Start at the final stage and work backwards to the start
        for stage in reversed(range(1, self.end.stage)):
            for station in self._get_stations(stage):
                optimal_cost = float('inf')
                optimal_next_station = None
                for arc in self._get_arcs_from(station):
                    cost = self.table[arc.destination].total_cost + arc.cost
                    if cost < optimal_cost:
                        optimal_cost = cost
                        optimal_next_station = arc.destination

                # Update dynamic programming table entry
                self.table[station].total_cost = optimal_cost
                self.table[station].next_station = optimal_next_station

        return self._get_optimal_route()
