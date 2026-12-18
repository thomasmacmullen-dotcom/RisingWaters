import unittest
from random import Random
from game.board import Hex, Terrain, generate_board, hex_disk
from game.deployment import Deployment
from game.maneuver import ActionKind, Match, ManeuverError, TURN_POINTS, FLOTATION_ROUNDS
from game.ocean import EventKind, Ocean, OceanEvent, drift


def event_fixture(kind, mode):
    """Find a real seeded round-two event with the requested interaction."""
    for seed in range(250):
        board=generate_board(seed)
        dep=Deployment(board,2)
        event=Ocean(board).forecast
        if event.kind is not kind:
            continue
        positions={v.id:v.coord for v in dep.vessels}
        water=lambda h: h in board.tiles and board.tiles[h].terrain is Terrain.SEA
        if mode=="drift":
            result=drift(event,positions,water)
            if not result.moves:
                continue
            vid=result.moves[0].actor_id
            vessel=next(v for v in dep.vessels if v.id==vid)
            destination=result.moves[0].destination
        elif mode=="leave":
            candidate=next(((v,h) for v in dep.vessels if v.coord in event.zone
                            for h in v.coord.neighbors() if water(h) and
                            h not in positions.values() and h not in event.zone),None)
            if candidate is None:
                continue
            vessel,destination=candidate
        else:
            candidate=next(((v,h) for v in dep.vessels for h in v.coord.neighbors()
                            if water(h) and h not in positions.values() and h in event.zone),None)
            if candidate is None:
                continue
            vessel,destination=candidate
        shore=next(t.coord for t in board.neighbors(vessel.coord) if t.is_land)
        dep.deploy(shore)
        dep.auto_fill();dep.lock()
        match=Match(dep, structured_turns=False,rising_tide=False)
        return match,vessel.id,destination
    raise AssertionError(f"No fixture found for {kind}")


def next_round(m):
    target=m.round+1
    for _ in m.teams:
        m.end_turn()
        if m.round==target or m.finished:
            return
    raise AssertionError("Round did not advance")


class OceanTests(unittest.TestCase):
    def test_seeded_forecast_and_complete_cycles(self):
        for seed in range(12):
            b=generate_board(seed)
            a,c=Ocean(b),Ocean(b)
            self.assertIs(a.current.kind,EventKind.CALM)
            for r in range(2,17):
                forecast=a.forecast
                self.assertEqual(a.advance(),forecast)
                self.assertEqual(c.advance(),forecast)
                self.assertEqual(forecast.round,r)
                self.assertTrue(all(b.tiles[h].terrain is not Terrain.STATION for h in forecast.zone))
                if forecast.center is not None:
                    self.assertIn(forecast.center,forecast.zone)
                    self.assertIs(b.tiles[forecast.center].terrain,Terrain.SEA)
            for start in (2,7,12):
                self.assertEqual({a.event_for_round(r).kind for r in range(start,start+5)},set(EventKind))

    def test_disabled_ocean_and_validation(self):
        o=Ocean(generate_board(),enabled=False)
        for _ in range(12):
            self.assertIs(o.current.kind,EventKind.CALM)
            self.assertIs(o.forecast.kind,EventKind.CALM)
            o.advance()
        for bad in (0,-1,True,3.5):
            with self.assertRaises(ValueError):
                o.event_for_round(bad)

    def test_current_snapshot_no_chain_or_sailing_onto_land(self):
        a,b,c=Hex(0,0),Hex(1,0),Hex(2,0)
        event=OceanEvent(3,EventKind.CURRENT,frozenset((a,b,c)),a,(1,0))
        result=drift(event,{"A":a,"B":b,"C":Hex(0,1)},lambda h:h in {a,b,c})
        self.assertEqual([(m.actor_id,m.origin,m.destination) for m in result.moves],[("B",b,c)])
        self.assertEqual(result.blocked,("A",))

    def test_whirlpool_collision_and_center(self):
        h=Hex(0,0)
        left,top=Hex(-1,0),Hex(0,-1)
        zone=frozenset(hex_disk(2))
        e=OceanEvent(2,EventKind.WHIRLPOOL,zone,h)
        result=drift(e,{"A":left,"B":top},lambda x:x in zone)
        self.assertFalse(result.moves)
        self.assertEqual(result.blocked,("A","B"))
        result=drift(e,{"A":left},lambda x:x in zone)
        self.assertEqual(result.moves[0].destination,h)
        self.assertFalse(drift(e,{"A":h},lambda x:x in zone).moves)

    def test_storm_surcharge_empty_and_staffed(self):
        m,vid,dest=event_fixture(EventKind.STORM,"entry")
        next_round(m)
        self.assertIs(m.ocean.current.kind,EventKind.STORM)
        action=next(a for a in m.legal_actions(vid) if a.destination==dest)
        self.assertEqual((action.kind,action.cost),(ActionKind.DISPATCH,3))
        m.perform("T1-1",m.vessels[vid].coord)
        action=next(a for a in m.legal_actions(vid) if a.destination==dest)
        self.assertEqual((action.kind,action.cost),(ActionKind.SAIL,2))
        m.perform(vid,dest)
        self.assertEqual(m.points,1)
        self.assertEqual(m.location("T1-1"),dest)

    def test_debris_rejects_entry_without_charging_ap(self):
        m,vid,dest=event_fixture(EventKind.DEBRIS,"entry")
        next_round(m)
        self.assertTrue(m.ocean.current.blocks(dest))
        self.assertNotIn(dest,[a.destination for a in m.legal_actions(vid)])
        with self.assertRaises(ManeuverError):
            m.perform(vid,dest)
        self.assertEqual(m.points,TURN_POINTS)

    def test_debris_does_not_trap_boat_at_origin(self):
        m,vid,dest=event_fixture(EventKind.DEBRIS,"leave")
        next_round(m)
        self.assertTrue(m.ocean.current.blocks(m.vessels[vid].coord))
        self.assertFalse(m.ocean.current.blocks(dest))
        self.assertEqual(m.perform(vid,dest).kind,ActionKind.DISPATCH)

    def test_round_wrap_resolves_drift_and_carries_passengers(self):
        for kind in (EventKind.CURRENT,EventKind.WHIRLPOOL):
            m,vid,dest=event_fixture(kind,"drift")
            m.perform("T1-1",m.vessels[vid].coord)
            next_round(m)
            origin=m.vessels[vid].coord
            forecast=m.ocean.forecast
            m.end_turn()
            self.assertIsNone(m.last_ocean)
            self.assertEqual(m.vessels[vid].coord,origin)
            m.end_turn()
            self.assertEqual(m.last_ocean.event.kind,kind)
            self.assertIn(vid,[v.actor_id for v in m.last_ocean.moves])
            self.assertEqual(m.vessels[vid].coord,dest)
            self.assertEqual(m.location("T1-1"),dest)
            self.assertEqual(m.ocean.current,forecast)
            self.assertEqual(m.points,TURN_POINTS)

    def test_newly_stranded_can_drift_after_flood(self):
        # Find a seeded third-round event with a newly stranded swimmer in its zone.
        found=False
        for seed in range(80):
            board=generate_board(seed)
            ocean=Ocean(board)
            if ocean.event_for_round(3).kind not in (EventKind.CURRENT,EventKind.WHIRLPOOL):
                continue
            dep=Deployment(board,4);dep.auto_fill();dep.lock()
            m=Match(dep, structured_turns=False)
            for _ in range(3):
                next_round(m)
            stranded=set(m.last_tide.stranded)
            shifted=[move for move in m.last_ocean.moves if move.actor_id in stranded]
            if shifted:
                for move in shifted:
                    state=m.crew[move.actor_id]
                    self.assertEqual(state.water,move.destination)
                    self.assertEqual(state.flotation,FLOTATION_ROUNDS)
                    self.assertTrue(m.tide.is_water(state.water))
                found=True
                break
        self.assertTrue(found)

    def test_debris_blocks_swimming_and_expires(self):
        found=False
        for seed in range(100):
            board=generate_board(seed)
            if Ocean(board).event_for_round(4).kind is not EventKind.DEBRIS:
                continue
            dep=Deployment(board,4);dep.auto_fill();dep.lock()
            m=Match(dep, structured_turns=False)
            for _ in range(3):
                next_round(m)
            for _ in range(4):
                for state in m.crew.values():
                    if state.water is None or not m.owns_crew(state.crew.id):continue
                    targets=[h for h in state.water.neighbors() if m.tide.is_water(h)
                             and m.ocean.current.blocks(h) and not m.crew_at(h) and not m.vessel_at(h)]
                    if targets:
                        self.assertNotIn(targets[0],[a.destination for a in m.legal_actions(state.crew.id)])
                        with self.assertRaises(ManeuverError):
                            m.perform(state.crew.id,targets[0])
                        old_event=m.ocean.current
                        next_round(m)
                        self.assertNotEqual(m.ocean.current,old_event)
                        self.assertFalse(m.ocean.current.blocks(targets[0]))
                        found=True
                        break
                if found:break
                m.end_turn()
            if found:break
        self.assertTrue(found)

    def test_playout_invariants_with_combined_tide_and_events(self):
        for seed in range(6):
            for count in (2,4):
                rng=Random(seed*10+count)
                d=Deployment(generate_board(seed),count);d.auto_fill();d.lock()
                m=Match(d, structured_turns=False)
                for _ in range(count*10):
                    if m.finished:break
                    for _ in range(3):
                        legal=[a for aid in (*m.crew,*m.vessels) for a in m.legal_actions(aid)]
                        if not legal:break
                        a=rng.choice(legal)
                        previous=m.points
                        m.perform(a.actor_id,a.destination)
                        if not m.finished:
                            self.assertEqual(m.points,previous-a.cost)
                    m.end_turn()
                    positions=[v.coord for v in m.vessels.values()]
                    self.assertTrue(all(m.tide.is_water(h) for h in positions))
                    for c in m.crew.values():
                        if c.water is not None:
                            self.assertTrue(m.tide.is_water(c.water));positions.append(c.water)
                        elif c.land is not None:
                            self.assertTrue(m.tide.is_land(c.land));positions.append(c.land)
                    self.assertEqual(len(positions),len(set(positions)))
                    self.assertEqual(m.ocean.current.round,m.round)
                    self.assertEqual(m.tide.completed_rounds,m.round-1)

if __name__=="__main__":
    unittest.main()
