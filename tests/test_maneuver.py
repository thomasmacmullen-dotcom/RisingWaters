from collections import deque
import unittest
from game.board import Hex, Terrain, generate_board
from game.deployment import Deployment, CREW_PER_TEAM
from game.maneuver import ActionKind, CrewState, ManeuverError, Match, TURN_POINTS, VESSEL_CAPACITY


def make_match(seed=2026, players=2, fixed=None, reserve=()):
    d=Deployment(generate_board(seed),players)
    fixed=fixed or {}
    blocked=set(fixed.values()) | set(reserve)
    available=iter(t.coord for t in d.board.land if t.coord not in blocked)
    for crew in d.crew:
        d.deploy(fixed[crew.id] if crew.id in fixed else next(available))
    d.lock()
    return Match(d, structured_turns=False, rising_tide=False, ocean_events=False),d


def coastal_fixture(players=2):
    seed=2026 if players==2 else 2027
    d=Deployment(generate_board(seed),players)
    v=next(v for v in d.vessels if sum(t.is_land for t in d.board.neighbors(v.coord))>=2)
    shores=[t.coord for t in d.board.neighbors(v.coord) if t.is_land]
    m,_=make_match(seed=seed,players=players,fixed={"T1-1":shores[0],"T2-1":shores[1]},
                   reserve=shores[2:])
    return m,v.id,shores


def path(start, goal, neighbors):
    pending=deque([(start,[])])
    seen={start}
    while pending:
        h,p=pending.popleft()
        if goal(h):
            return p
        for n in neighbors(h):
            if n not in seen:
                seen.add(n);pending.append((n,p+[n]))
    return None


def turn_for(m, crew_id):
    team=m.crew[crew_id].crew.team
    for _ in range(len(m.teams)+1):
        if m.active_team==team:
            return
        m.end_turn()
    raise AssertionError("Team is not active")


def act(m, actor_id, dest, crew_id):
    action=next(a for a in m.legal_actions(actor_id,affordable_only=False) if a.destination==dest)
    if m.points<action.cost:
        m.end_turn();turn_for(m,crew_id)
    return m.perform(actor_id,dest)


def sail_to_station(m,vid,crew_id):
    def neighbors(h):
        return [t.coord for t in m.board.neighbors(h)
                if t.terrain is Terrain.SEA and m.vessel_at(t.coord) is None]
    stations={s.coord for s in m.board.stations}
    route=path(m.vessels[vid].coord,lambda h:any(n in stations for n in h.neighbors()),neighbors)
    assert route is not None
    for dest in route:
        act(m,vid,dest,crew_id)
    station=next(n for n in m.vessels[vid].coord.neighbors() if n in stations)
    return station


class ManeuverTests(unittest.TestCase):
    def test_requires_locked_deployment(self):
        d=Deployment(generate_board())
        with self.assertRaises(ManeuverError):
            Match(d, structured_turns=False)
        d.auto_fill()
        with self.assertRaises(ManeuverError):
            Match(d, structured_turns=False)
        d.lock()
        self.assertEqual(len(Match(d, structured_turns=False).crew),2*CREW_PER_TEAM)

    def test_rounds_reset_budget_and_cycle_teams(self):
        for n in (2,3,4):
            m,_=make_match(players=n)
            self.assertEqual(m.points,TURN_POINTS)
            for team in m.teams[1:]:
                self.assertEqual(m.end_turn(),team)
                self.assertEqual(m.points,TURN_POINTS)
                self.assertEqual(m.round,1)
            self.assertEqual(m.end_turn(),m.teams[0])
            self.assertEqual(m.round,2)

    def test_walk_climb_cost_and_reject_overbudget(self):
        b=generate_board()
        origin,high=next((t.coord,n.coord) for t in b.land for n in b.neighbors(t.coord)
                         if n.is_land and n.elevation>t.elevation)
        m,d=make_match(fixed={"T1-1":origin},reserve=[high])
        self.assertEqual(m.perform("T1-1",high).cost,2)
        self.assertEqual(m.perform("T1-1",origin).cost,1)
        self.assertEqual(m.points,1)
        self.assertNotIn(high,[a.destination for a in m.legal_actions("T1-1")])
        with self.assertRaises(ManeuverError):
            m.perform("T1-1",high)
        self.assertEqual(m.points,1)
        self.assertEqual(m.location("T1-1"),origin)
        self.assertEqual(d.placements[0].coord,origin)

    def test_reject_other_team_occupied_and_nonadjacent(self):
        b=generate_board()
        origin,occupied=next((t.coord,n.coord) for t in b.land for n in b.neighbors(t.coord)
                             if n.is_land)
        m,_=make_match(fixed={"T1-1":origin,"T2-1":occupied})
        self.assertFalse(m.legal_actions("T2-1"))
        self.assertNotIn(occupied,[a.destination for a in m.legal_actions("T1-1")])
        for target in (occupied,Hex(99,99),origin):
            with self.assertRaises(ManeuverError):
                m.perform("T1-1",target)
        self.assertEqual(m.points,TURN_POINTS)

    def test_board_disembark_and_select_passenger(self):
        m,vid,shores=coastal_fixture()
        v=m.vessels[vid]
        self.assertEqual(m.perform("T1-1",v.coord).kind,ActionKind.BOARD)
        self.assertIsNone(m.crew_at(shores[0]))
        self.assertEqual(m.crew["T1-1"].vessel_id,vid)
        self.assertEqual(m.actors_at(v.coord),(vid,"T1-1"))
        self.assertNotIn(shores[1],[a.destination for a in m.legal_actions("T1-1")])
        self.assertEqual(m.perform("T1-1",shores[0]).kind,ActionKind.DISEMBARK)
        self.assertEqual(m.location("T1-1"),shores[0])
        self.assertEqual(m.passengers(vid),())
        self.assertEqual(m.points,2)

    def test_empty_dispatch_cost_and_terrain_restrictions(self):
        m,vid,_=coastal_fixture()
        old=m.vessels[vid].coord
        actions=m.legal_actions(vid)
        self.assertTrue(actions)
        for a in actions:
            self.assertEqual((a.kind,a.cost),(ActionKind.DISPATCH,2))
            self.assertIs(m.board.tiles[a.destination].terrain,Terrain.SEA)
            self.assertIsNone(m.vessel_at(a.destination))
        dest=actions[0].destination
        m.perform(vid,dest)
        self.assertEqual(m.points,2)
        m.perform(vid,old)
        self.assertEqual(m.points,0)
        self.assertFalse(m.legal_actions(vid))
        with self.assertRaises(ManeuverError):
            m.perform(vid,dest)
        self.assertEqual(m.vessels[vid].coord,old)

    def test_shared_passengers_can_sail_but_other_team_cannot(self):
        m,vid,_=coastal_fixture()
        dock=m.vessels[vid].coord
        m.perform("T1-1",dock)
        m.end_turn()
        self.assertFalse(m.can_command(vid))
        self.assertFalse(m.legal_actions(vid))
        m.perform("T2-1",dock)
        self.assertTrue(m.can_command(vid))
        self.assertEqual(len(m.passengers(vid)),2)
        a=m.legal_actions(vid)[0]
        self.assertEqual((a.kind,a.cost),(ActionKind.SAIL,1))
        m.perform(vid,a.destination)
        self.assertEqual(m.location("T1-1"),a.destination)
        self.assertEqual(m.location("T2-1"),a.destination)
        m.end_turn()
        self.assertTrue(m.can_command(vid))

    def test_capacity_through_actual_boarding(self):
        d=Deployment(generate_board(2038),4)
        boat=next(v for v in d.vessels if sum(t.is_land for t in d.board.neighbors(v.coord))>=4)
        shores=[t.coord for t in d.board.neighbors(boat.coord) if t.is_land]
        fifth=next(t.coord for h in shores for t in d.board.neighbors(h)
                   if t.is_land and t.coord not in shores)
        fixed={f"T{i+1}-1":h for i,h in enumerate(shores[:4])}
        fixed["T1-2"]=fifth
        m,_=make_match(seed=2038,players=4,fixed=fixed)
        vid=boat.id
        dock=m.vessels[vid].coord
        # Bring 5 crew to the same boat via unoccupied adjacent land.
        ids=["T1-1","T2-1","T3-1","T4-1","T1-2"]
        for i,cid in enumerate(ids):
            turn_for(m,cid)
            if m.location(cid) not in shores:
                route=path(m.location(cid),lambda h:h in shores,
                    lambda h:[t.coord for t in m.board.neighbors(h)
                              if t.is_land and m.crew_at(t.coord) is None])
                self.assertIsNotNone(route)
                for dest in route:
                    act(m,cid,dest,cid)
            if i<VESSEL_CAPACITY:
                act(m,cid,dock,cid)
            else:
                before=m.points
                self.assertNotIn(dock,[a.destination for a in m.legal_actions(cid,affordable_only=False)])
                with self.assertRaises(ManeuverError):
                    m.perform(cid,dock)
                self.assertEqual(m.points,before)
        self.assertEqual(len(m.passengers(vid)),VESSEL_CAPACITY)

    def test_evacuation_at_adjacent_station(self):
        m,vid,_=coastal_fixture()
        m.perform("T1-1",m.vessels[vid].coord)
        station=sail_to_station(m,vid,"T1-1")
        self.assertNotIn(station,[a.destination for a in m.legal_actions(vid,affordable_only=False)])
        self.assertEqual(act(m,"T1-1",station,"T1-1").kind,ActionKind.EVACUATE)
        self.assertTrue(m.crew["T1-1"].rescued)
        self.assertIsNone(m.location("T1-1"))
        self.assertFalse(m.legal_actions("T1-1"))
        self.assertEqual(m.rescued_count(m.teams[0]),1)
        self.assertEqual(m.passengers(vid),())

    def test_all_crew_evacuated_and_turn_skips_rescued_team(self):
        m,_=make_match()
        # Rescue each member through public actions, including remote dispatch of
        # an empty vessel back to the island between trips.
        for cid in [c.crew.id for team in m.teams for c in m.crew.values() if c.crew.team==team]:
            turn_for(m,cid)
            def open_seas(h):
                return [t.coord for t in m.board.neighbors(h) if t.terrain is Terrain.SEA
                        and m.vessel_at(t.coord) is None]
            route=path(m.location(cid),
                       lambda h:any(t.terrain is Terrain.SEA for t in m.board.neighbors(h)),
                       lambda h:[t.coord for t in m.board.neighbors(h) if t.is_land and m.crew_at(t.coord) is None])
            self.assertIsNotNone(route)
            for h in route:
                act(m,cid,h,cid)
            coast=m.location(cid)
            goals={t.coord for t in m.board.neighbors(coast) if t.terrain is Terrain.SEA}
            for v in sorted(m.vessels.values(),key=lambda v:v.coord.distance(coast)):
                route=path(v.coord,lambda h:h in goals,open_seas)
                if route is not None:
                    break
            self.assertIsNotNone(route)
            for dest in route:
                act(m,v.id,dest,cid)
            act(m,cid,m.vessels[v.id].coord,cid)
            station=sail_to_station(m,v.id,cid)
            act(m,cid,station,cid)
            if m.rescued_count(m.teams[0])==CREW_PER_TEAM and not m.finished:
                m.end_turn()
                self.assertEqual(m.active_team,m.teams[1])
                m.end_turn()
                self.assertEqual(m.active_team,m.teams[1])
        self.assertTrue(m.finished)
        self.assertEqual(m.points,0)
        self.assertEqual(m.rescued_count(),2*CREW_PER_TEAM)
        self.assertIsNone(m.active_team)
        self.assertIsNone(m.end_turn())
        self.assertFalse(m.legal_actions(next(iter(m.vessels))))

    def test_generated_matches_across_seeds(self):
        for seed in range(20):
            for n in (2,3,4):
                d=Deployment(generate_board(seed),n);d.auto_fill();d.lock()
                m=Match(d, structured_turns=False, rising_tide=False, ocean_events=False)
                for turn in range(n):
                    for actor_id in (*m.crew,*m.vessels):
                        for a in m.legal_actions(actor_id):
                            self.assertEqual(m.location(actor_id).distance(a.destination),1)
                            self.assertGreaterEqual(a.cost,1)
                            self.assertLessEqual(a.cost,m.points)
                    m.end_turn()


if __name__=="__main__":
    unittest.main()
