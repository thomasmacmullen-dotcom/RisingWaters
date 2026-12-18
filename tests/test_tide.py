import unittest
from collections import deque
from game.board import Terrain, generate_board
from game.deployment import Deployment
from game.maneuver import ActionKind, CrewState, Match, FLOTATION_ROUNDS, TURN_POINTS
from game.tide import Tide, TIDE_INTERVAL


def fixture(*, near_boat=False, enabled=True):
    """Deploy Coral Scout on a one-integrity coastal hex, others high inland."""
    for seed in range(2026,2050):
        dep=Deployment(generate_board(seed),2)
        b=dep.board
        for tile in b.land:
            if tile.terrain is not Terrain.LOWLAND or tile.stability!=1:
                continue
            if not any(n.is_land and n.elevation>=2 for n in b.neighbors(tile.coord)):
                continue
            boats=[v for v in dep.vessels if v.coord.distance(tile.coord)==1]
            if near_boat and not boats:
                continue
            if not near_boat and not any(n.terrain is Terrain.SEA and n.coord not in
                                         {v.coord for v in dep.vessels} for n in b.neighbors(tile.coord)):
                continue
            reserved={n.coord for n in b.neighbors(tile.coord)}
            inland=iter(t.coord for t in sorted(b.land,key=lambda t:-t.elevation)
                        if t.coord not in reserved and t.coord!=tile.coord)
            dep.deploy(tile.coord)
            for _ in dep.crew[1:]:
                dep.deploy(next(inland))
            dep.lock()
            return Match(dep, structured_turns=False,rising_tide=enabled,ocean_events=False), tile.coord, boats[0].id if boats else None
    raise AssertionError("No suitable coastal fixture")


def rounds(m, target):
    for _ in range(target*len(m.teams)+4):
        if m.tide.completed_rounds>=target or m.finished:
            return
        m.end_turn()
    raise AssertionError("Round did not advance")


class TideTests(unittest.TestCase):
    def test_tide_interval_and_forecast(self):
        board=generate_board(2026)
        tide=Tide(board)
        initial=dict(tide.integrity)
        for r in range(1,TIDE_INTERVAL):
            report=tide.advance()
            self.assertEqual(report.level,0)
            self.assertFalse(report.eroded)
        forecast={h:tide.next_pressure(h) for h in initial}
        report=tide.advance()
        self.assertEqual(report.level,1)
        self.assertTrue(report.increased)
        self.assertTrue(report.eroded)
        self.assertTrue(report.submerged)
        for h,pressure in forecast.items():
            self.assertEqual(tide.integrity[h],max(0,initial[h]-pressure))
        self.assertEqual(set(report.submerged),set(tide.flooded))

    def test_no_cascade_and_protection_of_stations(self):
        for seed in range(12):
            board=generate_board(seed)
            tide=Tide(board)
            for _ in range(30):
                before=set(tide.flooded)
                exposed={t.coord for t in board.land if tide.exposed(t.coord)}
                old=dict(tide.integrity)
                report=tide.advance()
                self.assertTrue(set(report.eroded)<=exposed)
                self.assertTrue(set(report.submerged)<=set(report.eroded))
                self.assertFalse(before.intersection(report.submerged))
                self.assertTrue(before<=tide.flooded)
                for h in tide.integrity:
                    self.assertLessEqual(tide.integrity[h],old[h])
                    self.assertEqual(tide.integrity[h]==0,h in tide.flooded)
                for station in board.stations:
                    self.assertFalse(tide.is_land(station.coord))
                    self.assertFalse(tide.is_water(station.coord))
            self.assertEqual(len(tide.flooded),len(board.land))
            self.assertEqual({t.coord:t.stability for t in board.land},
                             {t.coord:t.stability for t in generate_board(seed).land})

    def test_round_wrap_not_per_player(self):
        m,h,_=fixture()
        self.assertEqual(m.tide.completed_rounds,0)
        m.end_turn()
        self.assertEqual(m.tide.completed_rounds,0)
        self.assertIsNone(m.last_tide)
        m.end_turn()
        self.assertEqual(m.tide.completed_rounds,1)
        self.assertEqual(m.last_tide.flood.completed_round,1)
        self.assertEqual(m.round,2)
        self.assertEqual(m.points,TURN_POINTS)

    def test_submerged_crew_stranded_then_lost(self):
        m,h,_=fixture()
        rounds(m,TIDE_INTERVAL)
        c=m.crew["T1-1"]
        self.assertEqual(c.water,h)
        self.assertEqual(c.flotation,FLOTATION_ROUNDS)
        self.assertTrue(m.tide.is_water(h))
        self.assertFalse(m.tide.is_land(h))
        self.assertEqual(m.location("T1-1"),h)
        self.assertEqual(m.last_tide.stranded,("T1-1",))
        rounds(m,TIDE_INTERVAL+1)
        self.assertEqual(m.crew["T1-1"].flotation,1)
        rounds(m,TIDE_INTERVAL+2)
        self.assertTrue(m.crew["T1-1"].lost)
        self.assertIsNone(m.location("T1-1"))
        self.assertFalse(m.legal_actions("T1-1"))
        self.assertEqual(m.lost_count(m.teams[0]),1)

    def test_swim_cost_and_flotation_reserve(self):
        m,h,_=fixture()
        rounds(m,TIDE_INTERVAL)
        a=next(a for a in m.legal_actions("T1-1") if a.kind is ActionKind.SWIM)
        self.assertEqual(a.cost,2)
        m.perform("T1-1",a.destination)
        self.assertEqual(m.crew["T1-1"].water,a.destination)
        self.assertEqual(m.crew["T1-1"].flotation,FLOTATION_ROUNDS)
        self.assertEqual(m.points,2)
        self.assertIsNone(m.crew_at(h))

    def test_clamber_ashore_clears_reserve(self):
        m,h,_=fixture()
        rounds(m,TIDE_INTERVAL)
        a=next(a for a in m.legal_actions("T1-1") if a.kind is ActionKind.CLAMBER)
        self.assertEqual(a.cost,2)
        m.perform("T1-1",a.destination)
        self.assertEqual(m.crew["T1-1"].land,a.destination)
        self.assertIsNone(m.crew["T1-1"].flotation)
        rounds(m,TIDE_INTERVAL+2)
        self.assertFalse(m.crew["T1-1"].lost)

    def test_board_from_water_stops_flotation_and_opens_flood_hex(self):
        m,h,vid=fixture(near_boat=True)
        rounds(m,TIDE_INTERVAL)
        self.assertNotIn(h,[a.destination for a in m.legal_actions(vid)])
        dest=m.vessels[vid].coord
        a=m.perform("T1-1",dest)
        self.assertEqual(a.kind,ActionKind.BOARD)
        self.assertIsNone(m.crew["T1-1"].flotation)
        self.assertEqual(m.crew["T1-1"].vessel_id,vid)
        self.assertIsNone(m.crew_at(h))
        self.assertIn(h,[a.destination for a in m.legal_actions(vid)])
        m.perform(vid,h)
        self.assertEqual(m.location("T1-1"),h)
        rounds(m,TIDE_INTERVAL+5)
        self.assertFalse(m.crew["T1-1"].resolved)
        self.assertEqual(m.crew["T1-1"].vessel_id,vid)

    def test_flooded_tile_unwalkable_and_calm_mode(self):
        m,h,_=fixture()
        rounds(m,TIDE_INTERVAL+2)
        for state in m.crew.values():
            if state.land is not None:
                self.assertFalse(any(a.destination==h for a in m.legal_actions(state.crew.id)))
        m,h,_=fixture(enabled=False)
        rounds(m,30)
        self.assertFalse(m.tide.flooded)
        self.assertEqual(m.tide.level,0)
        self.assertEqual(m.crew["T1-1"].land,h)

    def test_terminal_loss_and_skip_teams(self):
        m,_,_=fixture()
        rounds(m,40)
        self.assertTrue(m.finished)
        self.assertEqual(m.rescued_count(),0)
        self.assertEqual(m.lost_count(),len(m.crew))
        self.assertIsNone(m.active_team)
        self.assertEqual(m.points,0)
        self.assertIsNone(m.end_turn())
        self.assertFalse(m.legal_actions(next(iter(m.vessels))))

    def test_mixed_rescue_and_loss_terminal_state(self):
        m,_,vid=fixture(near_boat=True)
        rounds(m,TIDE_INTERVAL)
        cid="T1-1"
        m.perform(cid,m.vessels[vid].coord)
        stations={s.coord for s in m.board.stations}
        origin=m.vessels[vid].coord
        queue=deque([(origin,[])])
        seen={origin}
        route=None
        while queue:
            h,p=queue.popleft()
            if any(n in stations for n in h.neighbors()):
                route=p
                break
            for n in h.neighbors():
                if n not in seen and m.tide.is_water(n) and m.crew_at(n) is None and m.vessel_at(n) is None:
                    seen.add(n);queue.append((n,p+[n]))
        self.assertIsNotNone(route)
        def refill():
            if m.points==0:
                m.end_turn()
                while m.active_team!=m.teams[0]:
                    m.end_turn()
        for dest in route:
            refill()
            m.perform(vid,dest)
        refill()
        station=next(n for n in m.vessels[vid].coord.neighbors() if n in stations)
        m.perform(cid,station)
        self.assertEqual(m.rescued_count(),1)
        rounds(m,40)
        self.assertTrue(m.finished)
        self.assertEqual((m.rescued_count(),m.lost_count()),(1,len(m.crew)-1))

    def test_stranded_state_invariants(self):
        m,h,_=fixture()
        crew=m.crew["T1-1"].crew
        for kwargs in ({"water":h},{"water":h,"flotation":0},{"land":h,"water":h,"flotation":1},
                       {"land":h,"flotation":1},{}):
            with self.assertRaises(ValueError):
                CrewState(crew,**kwargs)


if __name__=="__main__":
    unittest.main()
