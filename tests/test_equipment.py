"""Inventory, equipment lifetime and integration tests."""
import unittest
from game.board import generate_board, Hex
from random import Random
from game.deployment import Deployment
from game.equipment import EquipmentKind as Gear, MAX_FLOTATION, STARTING_STOCK
from game.maneuver import Match, ManeuverError, ActionKind, TURN_POINTS, FLOTATION_ROUNDS
from game.ocean import EventKind, Ocean, OceanEvent, drift
from test_tide import fixture, rounds
from test_ocean import event_fixture, next_round

CID = "T1-1"


class EquipmentTests(unittest.TestCase):
    def reject(self, m, kind, actor):
        points=m.points
        stock=dict(m.inventory())
        crew=dict(m.crew)
        vessels=dict(m.vessels)
        effects={aid:m.equipment_status(aid) for aid in (*m.crew,*m.vessels)}
        with self.assertRaises(ManeuverError):
            m.use_equipment(kind,actor)
        self.assertEqual(m.points,points)
        self.assertEqual(dict(m.inventory()),stock)
        self.assertEqual(dict(m.crew),crew)
        self.assertEqual(dict(m.vessels),vessels)
        self.assertEqual({aid:m.equipment_status(aid) for aid in effects},effects)

    def test_inventory_independent_read_only_and_reset(self):
        m,_,_=fixture()
        self.assertEqual(dict(m.inventory()),dict(STARTING_STOCK))
        with self.assertRaises(TypeError):
            m.inventory()[Gear.JACKET]=4
        m.use_equipment(Gear.JACKET,CID)
        self.assertEqual(m.inventory()[Gear.JACKET],0)
        self.assertEqual(m.points,TURN_POINTS-1)
        m.end_turn()
        self.assertEqual(m.inventory()[Gear.JACKET],1)
        self.assertEqual(m.inventory(m.teams[0])[Gear.JACKET],0)
        fresh,_,_=fixture()
        self.assertEqual(dict(fresh.inventory()),dict(STARTING_STOCK))

    def test_reject_invalid_targets_and_inactive_conditions(self):
        m,_,_=fixture()
        for kind,target in ((Gear.JACKET,None),(Gear.JACKET,"T2-1"),
                            (Gear.JACKET,"V1"),(Gear.FINS,CID),(Gear.RAFT,CID),
                            (Gear.ANCHOR,"V1"),(Gear.STORM_KIT,"V1"),("unknown",CID)):
            self.reject(m,kind,target)

    def test_jacket_preparation_and_flooding(self):
        m,h,_=fixture()
        m.use_equipment(Gear.JACKET,CID)
        self.assertIn(Gear.JACKET,m.equipment_status(CID))
        self.reject(m,Gear.JACKET,CID)
        rounds(m,3)
        self.assertEqual(m.crew[CID].water,h)
        self.assertEqual(m.crew[CID].flotation,FLOTATION_ROUNDS+1)
        self.assertNotIn(Gear.JACKET,m.equipment_status(CID))
        rounds(m,5)
        self.assertEqual(m.crew[CID].flotation,1)
        rounds(m,6)
        self.assertTrue(m.crew[CID].lost)

    def test_jacket_follows_crew_through_walk_and_board(self):
        m,_,vid=fixture(near_boat=True)
        m.use_equipment(Gear.JACKET,CID)
        m.perform(CID,m.vessels[vid].coord)
        self.assertIn(Gear.JACKET,m.equipment_status(CID))
        a=next(a for a in m.legal_actions(CID) if a.kind is ActionKind.DISEMBARK)
        m.perform(CID,a.destination)
        self.assertIn(Gear.JACKET,m.equipment_status(CID))
        walk=next((a for a in m.legal_actions(CID) if a.kind is ActionKind.WALK),None)
        if walk:
            m.perform(CID,walk.destination)
        self.assertIn(Gear.JACKET,m.equipment_status(CID))

    def test_jacket_can_extend_existing_swimmer(self):
        m,_,_=fixture()
        rounds(m,3)
        m.use_equipment(Gear.JACKET,CID)
        self.assertEqual(m.crew[CID].flotation,3)
        self.assertNotIn(Gear.JACKET,m.equipment_status(CID))
        rounds(m,4)
        self.assertEqual(m.crew[CID].flotation,2)

    def test_raft_cap_countdown_and_no_waste(self):
        m,_,_=fixture()
        rounds(m,3)
        m.use_equipment(Gear.RAFT,CID)
        self.assertEqual(m.crew[CID].flotation,MAX_FLOTATION)
        self.reject(m,Gear.JACKET,CID)
        self.assertEqual(m.inventory()[Gear.JACKET],1)
        rounds(m,4)
        self.assertEqual(m.crew[CID].flotation,3)
        m.use_equipment(Gear.JACKET,CID)
        self.assertEqual(m.crew[CID].flotation,MAX_FLOTATION)

    def test_raft_on_low_reserve_and_boarding_clears_it(self):
        m,_,vid=fixture(near_boat=True)
        rounds(m,4)
        self.assertEqual(m.crew[CID].flotation,1)
        m.use_equipment(Gear.RAFT,CID)
        self.assertEqual(m.crew[CID].flotation,3)
        m.perform(CID,m.vessels[vid].coord)
        self.assertIsNone(m.crew[CID].flotation)
        self.assertEqual(m.inventory()[Gear.RAFT],0)

    def test_fins_reduce_only_swimming_and_expire_at_turn_end(self):
        m,_,_=fixture()
        rounds(m,3)
        m.use_equipment(Gear.FINS,CID)
        self.assertIn(Gear.FINS,m.equipment_status(CID))
        actions=m.legal_actions(CID)
        swims=[a for a in actions if a.kind is ActionKind.SWIM]
        self.assertTrue(swims)
        self.assertTrue(all(a.cost==1 for a in swims))
        self.assertTrue(all(a.cost==2 for a in actions if a.kind is ActionKind.CLAMBER))
        m.perform(CID,swims[0].destination)
        self.assertEqual(m.points,2)
        self.assertEqual(m.crew[CID].flotation,FLOTATION_ROUNDS)
        m.end_turn()
        self.assertNotIn(Gear.FINS,m.equipment_status(CID))
        m.end_turn()
        self.assertTrue(all(a.cost==2 for a in m.legal_actions(CID) if a.kind is ActionKind.SWIM))

    def test_fins_clear_when_boarding(self):
        m,_,vid=fixture(near_boat=True)
        rounds(m,3)
        m.use_equipment(Gear.FINS,CID)
        m.perform(CID,m.vessels[vid].coord)
        self.assertNotIn(Gear.FINS,m.equipment_status(CID))
        self.assertIsNone(m.crew[CID].flotation)

    def test_storm_kit_empty_and_staffed_expires_next_turn(self):
        m,vid,dest=event_fixture(EventKind.STORM,"entry")
        self.reject(m,Gear.STORM_KIT,vid)
        m.perform(CID,m.vessels[vid].coord)
        next_round(m)
        self.assertEqual(next(a.cost for a in m.legal_actions(vid) if a.destination==dest),2)
        m.use_equipment(Gear.STORM_KIT,vid)
        self.assertIn(Gear.STORM_KIT,m.equipment_status(vid))
        self.assertEqual(next(a.cost for a in m.legal_actions(vid) if a.destination==dest),1)
        m.perform(vid,dest)
        self.assertEqual(m.points,2)
        m.end_turn()
        self.assertNotIn(Gear.STORM_KIT,m.equipment_status(vid))
        self.reject(m,Gear.STORM_KIT,vid)  # no own passenger
        m,vid,dest=event_fixture(EventKind.STORM,"entry")
        next_round(m)
        m.use_equipment(Gear.STORM_KIT,vid)
        self.assertEqual(next(a.cost for a in m.legal_actions(vid) if a.destination==dest),2)

    def test_anchor_protects_boat_and_passengers_then_expires(self):
        for kind in (EventKind.CURRENT,EventKind.WHIRLPOOL):
            m,vid,_=event_fixture(kind,"drift")
            m.perform(CID,m.vessels[vid].coord)
            next_round(m)
            origin=m.location(vid)
            m.use_equipment(Gear.ANCHOR,vid)
            m.end_turn()
            self.assertIn(Gear.ANCHOR,m.equipment_status(vid))
            self.reject(m,Gear.ANCHOR,vid)  # opponent cannot command
            m.end_turn()
            self.assertIn(vid,m.last_ocean.anchored)
            self.assertEqual(m.location(vid),origin)
            self.assertEqual(m.location(CID),origin)
            self.assertNotIn(Gear.ANCHOR,m.equipment_status(vid))

    def test_anchor_stays_occupied_in_collision_snapshot(self):
        a,b,c=Hex(0,0),Hex(1,0),Hex(2,0)
        e=OceanEvent(2,EventKind.CURRENT,frozenset((a,b,c)),a,(1,0))
        result=drift(e,{"swimmer":a,"boat":b},lambda h:h in {a,b,c},protected={"boat"})
        self.assertEqual(result.moves,())
        self.assertEqual(result.blocked,("swimmer",))
        self.assertEqual(result.anchored,("boat",))

    def test_anchor_cannot_stack_on_neutral_boat(self):
        m,vid,_=event_fixture(EventKind.CURRENT,"drift")
        next_round(m)
        m.use_equipment(Gear.ANCHOR,vid)
        m.end_turn()
        self.reject(m,Gear.ANCHOR,vid)
        self.assertEqual(m.inventory()[Gear.ANCHOR],1)

    def test_shared_boat_anchor_protects_both_teams(self):
        for seed in range(250):
            dep=Deployment(generate_board(seed),2)
            event=Ocean(dep.board).forecast
            if event.kind not in (EventKind.CURRENT,EventKind.WHIRLPOOL):
                continue
            from game.board import Terrain
            result=drift(event,{v.id:v.coord for v in dep.vessels},
                         lambda h:h in dep.board.tiles and dep.board.tiles[h].terrain is Terrain.SEA)
            for move in result.moves:
                shores=[t.coord for t in dep.board.neighbors(move.origin) if t.is_land]
                if len(shores)>=2:
                    dep.deploy(shores[0]);dep.deploy(shores[1]);dep.auto_fill();dep.lock()
                    m=Match(dep, structured_turns=False,rising_tide=False)
                    vid=move.actor_id
                    m.perform(CID,move.origin)
                    m.end_turn();m.perform("T2-1",move.origin);m.end_turn()
                    m.use_equipment(Gear.ANCHOR,vid)
                    m.end_turn()
                    self.assertTrue(m.can_command(vid))
                    self.reject(m,Gear.ANCHOR,vid)
                    m.end_turn()
                    self.assertIn(vid,m.last_ocean.anchored)
                    self.assertEqual(m.location(CID),move.origin)
                    self.assertEqual(m.location("T2-1"),move.origin)
                    return
        self.fail("No shared anchored vessel fixture")

    def test_mixed_equipment_playthrough_invariants(self):
        for seed in range(5):
            rng=Random(seed)
            dep=Deployment(generate_board(seed),3)
            dep.auto_fill();dep.lock();m=Match(dep, structured_turns=False)
            for _ in range(36):
                if m.finished:break
                for _ in range(4):
                    if m.finished or m.points==0:break
                    ids=(*m.crew,*m.vessels)
                    gear=[(kind,aid) for kind in Gear for aid in ids
                          if m.equipment_error(kind,aid) is None]
                    actions=[a for aid in ids for a in m.legal_actions(aid)]
                    if gear and (not actions or rng.random()<.35):
                        kind,aid=rng.choice(gear)
                        old=m.points
                        stock=m.inventory()[kind]
                        m.use_equipment(kind,aid)
                        self.assertEqual(m.points,old-1)
                        self.assertEqual(m.inventory()[kind],stock-1)
                    elif actions:
                        a=rng.choice(actions)
                        m.perform(a.actor_id,a.destination)
                    else:break
                m.end_turn()
                for team in m.teams:
                    self.assertTrue(all(n in (0,1) for n in m.inventory(team).values()))
                self.assertTrue(all(1<=c.flotation<=MAX_FLOTATION
                                    for c in m.crew.values() if c.water is not None))
                pos=[v.coord for v in m.vessels.values()]
                pos.extend(c.water for c in m.crew.values() if c.water is not None)
                self.assertEqual(len(pos),len(set(pos)))
                self.assertTrue(all(m.tide.is_water(h) for h in pos))

    def test_equipment_rejects_zero_ap_and_completed_match(self):
        m,_,_=fixture()
        # Two normal empty-vessel moves exhaust the four AP.
        vid=next(iter(m.vessels))
        for _ in range(2):
            action=next(a for a in m.legal_actions(vid) if a.kind is ActionKind.DISPATCH)
            m.perform(vid,action.destination)
        self.assertEqual(m.points,0)
        self.reject(m,Gear.JACKET,CID)
        rounds(m,40)
        self.assertTrue(m.finished)
        self.reject(m,Gear.JACKET,CID)

    def test_calm_and_forecast_do_not_authorize_gear(self):
        m,_,_=fixture(enabled=False)
        self.reject(m,Gear.JACKET,CID)
        m,vid,_=event_fixture(EventKind.CURRENT,"drift")
        self.assertIs(m.ocean.forecast.kind,EventKind.CURRENT)
        self.reject(m,Gear.ANCHOR,vid)

if __name__=="__main__":
    unittest.main()
