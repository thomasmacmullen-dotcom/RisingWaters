"""Seeded discoveries, pickup costs, collision safety and temporary wreckage."""
import unittest
from collections import Counter
from game.board import generate_board, Terrain
from game.deployment import Deployment
from game.discoveries import DiscoveryDeck, DiscoveryKind as Kind, DISTRIBUTION, MAX_STOCK
from game.equipment import EquipmentKind as Gear
from game.maneuver import Match, ManeuverError
from game.ocean import OceanEvent, EventKind, drift
from game.tide import Tide
from test_phases import finish_turn, complete_round, start_maneuver


def fixture(kind, *, owner=2, seed=2026, enabled=True, classic=False):
    b=generate_board(seed)
    t=Tide(b)
    deck=DiscoveryDeck(b)
    matches=[(h,deck.reveal(h)) for h in t.coastal_targets() if t.integrity[h]==1]
    target,card=next((h,c) for h,c in matches if c.kind is kind)
    dep=Deployment(b,2)
    inland=iter(t.coord for t in sorted(b.land,key=lambda t:-t.elevation) if t.coord!=target)
    for c in dep.crew:
        dep.deploy(target if c.id==f"T{owner}-1" else next(inland))
    dep.lock()
    return Match(dep, ocean_events=False, discoveries=enabled, structured_turns=not classic,creatures=False,shared_vessels=False,tactics=False,specializations=False),target,card


def collapse(m,h):
    start_maneuver(m)
    m.advance_phase()
    return m.collapse(h)


class DiscoveryTests(unittest.TestCase):
    def test_deck_repeatable_exact_distribution_and_once(self):
        b=generate_board(2026)
        a=DiscoveryDeck(b);other=DiscoveryDeck(b)
        cards=[a.reveal(t.coord) for t in b.land]
        self.assertEqual(cards,[other.reveal(t.coord) for t in b.land])
        self.assertEqual(Counter(c.kind for c in cards),dict(DISTRIBUTION))
        self.assertTrue(all(a.reveal(t.coord) is None for t in b.land))
        self.assertTrue(all((c.gear is not None)==(c.kind is Kind.CACHE) for c in cards))

    def test_reveal_only_on_actual_submergence(self):
        m,h,_=fixture(Kind.CACHE)
        self.assertFalse(m.discovery_history)
        self.assertFalse(m.pickups)
        start_maneuver(m);m.advance_phase()
        strong=next(c for c in m.collapse_targets if m.tide.integrity[c]>1)
        m.collapse(strong)
        self.assertFalse(m.discovery_history)
        m.advance_phase()
        collapse(m,h)
        self.assertEqual(set(m.discovery_history),{h})
        self.assertIn(h,m.pickups)
        self.assertEqual(m.last_discoveries[0].coord,h)
        with self.assertRaises(TypeError):m.discovery_history[h]=None

    def test_hidden_cache_recovery_ownership_phase_cost_and_single_use(self):
        m,h,card=fixture(Kind.CACHE)
        collapse(m,h)
        with self.assertRaises(ManeuverError):m.recover("T2-1",h)
        m.advance_phase()
        self.assertFalse(m.recoverable("T2-1"))
        start_maneuver(m)
        self.assertIn(h,m.recoverable("T2-1"))
        with self.assertRaises(ManeuverError):m.recover("T1-1",h)
        with self.assertRaises(ManeuverError):m.recover("T2-2",h)
        self.assertEqual(m.points,4)
        m.recover("T2-1",h)
        self.assertEqual(m.inventory()[card.gear],2)
        self.assertEqual(m.points,3)
        self.assertNotIn(h,m.pickups)
        with self.assertRaises(ManeuverError):m.recover("T2-1",h)
        self.assertEqual(m.points,3)
        self.assertIn(h,m.discovery_history)

    def test_full_stock_and_zero_ap_reject_without_consuming(self):
        m,h,card=fixture(Kind.CACHE)
        finish_turn(m,h);start_maneuver(m)
        m._inventory[m.active_team][card.gear]=MAX_STOCK
        with self.assertRaisesRegex(ManeuverError,"stock is full"):m.recover("T2-1",h)
        m._inventory[m.active_team][card.gear]=1
        m._points=0
        with self.assertRaisesRegex(ManeuverError,"1 AP"):m.recover("T2-1",h)
        self.assertIn(h,m.pickups)

    def test_equipment_salvage_refills_depleted_item_only(self):
        m,h,_=fixture(Kind.SALVAGE)
        finish_turn(m,h);start_maneuver(m)
        with self.assertRaisesRegex(ManeuverError,"depleted"):m.recover("T2-1",h)
        m.use_equipment(Gear.JACKET,"T2-1")
        m.recover("T2-1",h)
        self.assertEqual(m.inventory()[Gear.JACKET],1)
        self.assertEqual(m.points,2)

    def test_provisions_auto_help_newly_stranded_and_grace(self):
        m,h,_=fixture(Kind.PROVISIONS)
        finish_turn(m,h)
        self.assertEqual(m.crew["T2-1"].flotation,3)
        self.assertNotIn(h,m.pickups)
        finish_turn(m)
        self.assertEqual(m.crew["T2-1"].flotation,3)

    def test_provisions_on_empty_hex_can_be_recovered_by_swimmer(self):
        m,h,_=fixture(Kind.PROVISIONS)
        # Empty the target by moving the deployed crew to an unoccupied dry neighbor.
        from dataclasses import replace
        neighbor=next(n for n in h.neighbors() if m.tide.is_land(n) and m.crew_at(n) is None)
        m._crew["T2-1"]=replace(m.crew["T2-1"],land=neighbor)
        finish_turn(m,h);start_maneuver(m)
        self.assertIn(h,m.pickups)
        self.assertNotIn(h,m.recoverable("T2-1"))
        state=m.crew["T2-1"]
        m._crew["T2-1"]=replace(state,land=None,water=h,flotation=2)
        m.recover("T2-1",h)
        self.assertEqual(m.crew["T2-1"].flotation,3)

    def test_abandoned_vessel_avoids_stranded_crew(self):
        m,h,_=fixture(Kind.VESSEL)
        before=set(m.vessels)
        finish_turn(m,h)
        new=set(m.vessels)-before
        self.assertEqual(len(new),1)
        vid=new.pop(); coord=m.location(vid)
        self.assertEqual(coord.distance(h),1)
        self.assertIsNone(m.crew_at(coord))
        self.assertFalse(m.passengers(vid))
        start_maneuver(m)
        m.perform("T2-1",coord)
        self.assertEqual(m.crew["T2-1"].vessel_id,vid)

    def test_cache_can_be_recovered_from_adjacent_dry_land(self):
        from dataclasses import replace
        m,h,card=fixture(Kind.CACHE)
        neighbor=next(n for n in h.neighbors() if m.tide.is_land(n) and m.crew_at(n) is None)
        m._crew["T2-1"]=replace(m.crew["T2-1"],land=neighbor)
        finish_turn(m,h);start_maneuver(m)
        self.assertIn(h,m.recoverable("T2-1"))
        m.recover("T2-1",h)
        self.assertEqual(m.location("T2-1"),neighbor)
        self.assertEqual(m.inventory()[card.gear],2)

    def test_empty_boat_cannot_recover_but_staffed_boat_can(self):
        from dataclasses import replace
        m,h,card=fixture(Kind.CACHE)
        finish_turn(m,h);start_maneuver(m)
        vessel=next(iter(m.vessels.values()))
        neighbor=next(n for n in h.neighbors() if m.tide.is_water(n)
                      and m.vessel_at(n) is None and m.crew_at(n) is None)
        m._vessels[vessel.id]=replace(vessel,coord=neighbor)
        self.assertFalse(m.recoverable(vessel.id))
        state=m.crew["T2-1"]
        m._crew["T2-1"]=replace(state,water=None,flotation=None,vessel_id=vessel.id)
        self.assertIn(h,m.recoverable(vessel.id))
        m.recover(vessel.id,h)
        self.assertEqual(m.points,3)
        self.assertEqual(m.inventory()[card.gear],2)

    def test_vessel_spawns_on_empty_flooded_hex(self):
        from dataclasses import replace
        m,h,_=fixture(Kind.VESSEL)
        neighbor=next(n for n in h.neighbors() if m.tide.is_land(n) and m.crew_at(n) is None)
        m._crew["T2-1"]=replace(m.crew["T2-1"],land=neighbor)
        finish_turn(m,h)
        self.assertIsNotNone(m.vessel_at(h))
        self.assertEqual(m.location("T2-1"),neighbor)

    def test_wreckage_blocks_destinations_allows_departure_and_expires(self):
        m,h,_=fixture(Kind.WRECKAGE)
        finish_turn(m,h);start_maneuver(m)
        self.assertEqual(m.wreckage[h],2)
        water=next(a.destination for a in m.legal_actions("T2-1") if m.tide.is_water(a.destination) and m.vessel_at(a.destination) is None)
        m.perform("T2-1",water)
        self.assertNotIn(h,[a.destination for a in m.legal_actions("T2-1")])
        finish_turn(m)
        self.assertIn(h,m.wreckage)
        complete_round(m)
        self.assertNotIn(h,m.wreckage)

    def test_wreckage_blocks_drift_destination_not_origin(self):
        from game.board import Hex
        origin=Hex(0,0); dest=Hex(1,0)
        event=OceanEvent(1,EventKind.CURRENT,frozenset([origin,dest]),direction=(1,0))
        result=drift(event,{"V1":origin},lambda h:True,blocked_destinations={dest})
        self.assertEqual(result.blocked,("V1",))
        self.assertFalse(result.moves)
        result=drift(event,{"V1":origin},lambda h:True,blocked_destinations={origin})
        self.assertEqual(result.moves[0].destination,dest)

    def test_round_end_floods_reveal_once_and_conserve_occupancy(self):
        m,h,_=fixture(Kind.NOTHING)
        for _ in range(12):
            if m.finished:break
            complete_round(m)
            self.assertEqual(set(m.discovery_history),m.tide.flooded-set(m.last_surge.submerged if m.last_surge else ()))
            self.assertTrue(set(m.pickups)<=m.tide.flooded)
            self.assertTrue(set(m.wreckage)<=m.tide.flooded)
            self.assertTrue(all(m.round <= exp for exp in m.wreckage.values()))
            occupied=[v.coord for v in m.vessels.values()]
            occupied.extend(s.water for s in m.crew.values() if s.water is not None)
            self.assertEqual(len(occupied),len(set(occupied)))
        self.assertGreater(len(m.discovery_history),1)

    def test_disabled_and_classic_retain_previous_rules(self):
        m,h,_=fixture(Kind.CACHE,enabled=False)
        finish_turn(m,h)
        self.assertFalse(m.discovery_history)
        self.assertFalse(m.pickups)
        m,_,_=fixture(Kind.CACHE,classic=True)
        for _ in range(8):
            if not m.finished:m.end_turn()
        self.assertTrue(m.tide.flooded)
        self.assertFalse(m.discovery_history)


if __name__ == "__main__":
    unittest.main()
