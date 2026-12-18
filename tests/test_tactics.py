"""Tactical notes: discovery integration, preparation, and reactive defense."""
import unittest
from collections import Counter
from game.board import generate_board
from game.deployment import Deployment
from game.discoveries import DiscoveryDeck, DiscoveryKind
from game.maneuver import Match, ManeuverError
from game.tactics import TacticKind as K, HAND_LIMIT
from game.tide import Tide
from game.marine import CreatureKind
from game.equipment import EquipmentKind
from test_phases import finish_turn, start_maneuver
from test_marine import adjacent_water, swimmer, place_boat, crew_aboard


def fixture(**options):
    d=Deployment(generate_board(2026),2)
    d.auto_fill();d.lock()
    return Match(d,**{"specializations":False,"ocean_events":False,"creatures":False,**options})


def award(m,kind,team=None,count=1):
    m._tactics[team or m.active_team][kind]=count


def note_fixture():
    for seed in range(2026,2100):
        b=generate_board(seed)
        t=Tide(b)
        deck=DiscoveryDeck(b,tactics=True)
        candidates=[(h,deck.reveal(h)) for h in t.coastal_targets() if t.integrity[h]==1]
        found=next(((h,c) for h,c in candidates if c.kind is DiscoveryKind.TACTIC),None)
        if found:
            h,card=found
            d=Deployment(b,2)
            inland=iter(t.coord for t in sorted(b.land,key=lambda t:-t.elevation) if t.coord!=h)
            for crew in d.crew:d.deploy(h if crew.id=="T2-1" else next(inland))
            d.lock()
            return Match(d,ocean_events=False,creatures=False,specializations=False),h,card
    raise AssertionError("No fragile note")


class TacticsTests(unittest.TestCase):
    def test_deck_counts_and_legacy_locations(self):
        b=generate_board(2026)
        old=DiscoveryDeck(b);new=DiscoveryDeck(b,tactics=True);same=DiscoveryDeck(b,tactics=True)
        kinds=Counter()
        for t in b.land:
            a,c=old.reveal(t.coord),new.reveal(t.coord)
            self.assertEqual(c,same.reveal(t.coord))
            if a.kind is not DiscoveryKind.NOTHING:self.assertEqual(a,c)
            kinds[c.kind]+=1
            if c.tactic:kinds[c.tactic]+=1
            self.assertIsNone(new.reveal(t.coord))
        self.assertEqual(kinds[DiscoveryKind.NOTHING],3)
        self.assertEqual(kinds[DiscoveryKind.TACTIC],10)
        self.assertTrue(all(kinds[k]==2 for k in K))

    def test_disabled_modes(self):
        for option in ({"tactics":False},{"discoveries":False},{"rising_tide":False},{"structured_turns":False}):
            m=fixture(**option)
            self.assertFalse(m.tactics_enabled)
            award(m,K.RALLY)
            with self.assertRaises(ManeuverError):m.play_tactic(K.RALLY)

    def test_reveal_recover_and_save(self):
        m,h,card=note_fixture()
        self.assertFalse(m.pickups)
        finish_turn(m,h)
        self.assertEqual(m.pickups[h],card)
        self.assertEqual(sum(m.tactics_hand().values()),0)
        with self.assertRaises(ManeuverError):m.recover("T2-1",h)
        start_maneuver(m)
        with self.assertRaises(ManeuverError):m.recover("T1-1",h)
        self.assertIn(h,m.recoverable("T2-1"))
        m.recover("T2-1",h)
        self.assertEqual(m.points,3)
        self.assertEqual(m.tactics_hand()[card.tactic],1)
        self.assertNotIn(h,m.pickups)
        with self.assertRaises(ManeuverError):m.recover("T2-1",h)
        with self.assertRaises(ManeuverError):m.play_tactic(card.tactic)

    def test_hand_limit_and_no_ap(self):
        m,h,card=note_fixture()
        finish_turn(m,h);start_maneuver(m)
        award(m,K.RALLY,count=HAND_LIMIT)
        with self.assertRaisesRegex(ManeuverError,"hand is full"):m.recover("T2-1",h)
        award(m,K.RALLY,count=0)
        m._points=0
        with self.assertRaises(ManeuverError):m.recover("T2-1",h)
        self.assertIn(h,m.pickups)

    def test_rally_one_per_turn_and_reset(self):
        m=fixture()
        with self.assertRaises(ManeuverError):m.play_tactic(K.RALLY)
        award(m,K.RALLY,count=2)
        award(m,K.ROUTE)
        m.play_tactic(K.RALLY)
        self.assertEqual((m.points,m.turn_budget,m.tactics_hand()[K.RALLY]),(5,5,1))
        with self.assertRaises(ManeuverError):m.play_tactic(K.RALLY)
        with self.assertRaises(ManeuverError):m.play_tactic(K.ROUTE,m.location("T1-1"))
        start_maneuver(m)
        self.assertEqual(m.points,5)
        finish_turn(m)
        self.assertEqual((m.points,m.turn_budget,m.tactic_played),(4,4,False))
        self.assertEqual(m.tactics_hand(m.teams[0])[K.RALLY],1)

    def test_route_discount_once(self):
        m=fixture(creatures=True)
        _,h=adjacent_water(m,CreatureKind.STALKER)
        swimmer(m,h,"T1-1",3)
        award(m,K.ROUTE)
        with self.assertRaises(ManeuverError):m.play_tactic(K.ROUTE,m.location("T2-1"))
        self.assertEqual(m.tactics_hand()[K.ROUTE],1)
        m.play_tactic(K.ROUTE,h)
        start_maneuver(m)
        a=next(a for a in m.legal_actions("T1-1") if a.discount)
        self.assertEqual(a.cost,1)
        self.assertTrue(m.perform("T1-1",a.destination).discount)
        self.assertEqual(m.points,3)
        self.assertIsNone(m.route_target)
        self.assertFalse(any(a.discount for a in m.legal_actions("T1-1")))

    def test_route_cheap_action_does_not_consume_and_expires(self):
        m=fixture()
        cid="T1-1"
        award(m,K.ROUTE);m.play_tactic(K.ROUTE,m.location(cid));start_maneuver(m)
        a=next(a for a in m.legal_actions(cid) if not a.discount and a.cost==1)
        m.perform(cid,a.destination)
        self.assertEqual(m.route_target,cid)
        finish_turn(m)
        self.assertIsNone(m.route_target)

    def test_clearance_range_and_no_ap(self):
        m=fixture()
        own=m.location("T1-1")
        near=next(h for h in m.board.tiles if h.distance(own)<=2 and all(m.location(c)!=h for c in m.crew))
        far=next(h for h in m.board.tiles if all(h.distance(m.location(c))>2 for c in m.crew if m.owns_crew(c)))
        m._wreckage.update({near:2,far:2})
        award(m,K.CLEARANCE)
        with self.assertRaises(ManeuverError):m.play_tactic(K.CLEARANCE,far)
        self.assertEqual(m.tactic_targets(K.CLEARANCE),(near,))
        integrity=dict(m.tide.integrity)
        m.play_tactic(K.CLEARANCE,near)
        self.assertNotIn(near,m.wreckage)
        self.assertIn(far,m.wreckage)
        self.assertEqual(m.points,4)
        self.assertEqual(m.tide.integrity,integrity)

    def test_beacon_protects_other_turn(self):
        m=fixture(creatures=True)
        _,h=adjacent_water(m,CreatureKind.STALKER)
        swimmer(m,h,reserve=1)
        award(m,K.BEACON,m.teams[1])
        finish_turn(m)
        self.assertEqual(m.crew["T2-1"].flotation,1)
        self.assertEqual(m.last_marine.effect,"protected")
        self.assertEqual(m.last_defense.team,m.teams[1])
        self.assertEqual(m.tactics_hand()[K.BEACON],0)

    def test_held_defense_does_not_fire(self):
        m=fixture(creatures=True)
        _,h=adjacent_water(m,CreatureKind.STALKER)
        swimmer(m,h,reserve=1)
        award(m,K.BEACON,m.teams[1])
        m._armed[m.teams[1]].remove(K.BEACON)
        finish_turn(m)
        self.assertTrue(m.crew["T2-1"].lost)
        self.assertEqual(m.tactics_hand()[K.BEACON],1)

    def test_arm_hold_separate_from_preparation(self):
        m=fixture()
        award(m,K.BEACON);award(m,K.RALLY)
        m.play_tactic(K.RALLY)
        m.toggle_defense(K.BEACON)
        self.assertFalse(m.defense_armed(K.BEACON))
        m.toggle_defense(K.BEACON)
        self.assertTrue(m.defense_armed(K.BEACON))
        self.assertEqual(m.points,5)
        start_maneuver(m)
        with self.assertRaises(ManeuverError):m.toggle_defense(K.BEACON)

    def test_brace_helm_priority_then_passenger(self):
        for helm_has_note in (True,False):
            m=fixture(creatures=True)
            _,h=adjacent_water(m,CreatureKind.LEVIATHAN)
            vid=place_boat(m,h,cid="T2-1")
            crew_aboard(m,vid,"T2-2");crew_aboard(m,vid,"T1-1")
            award(m,K.BRACE,m.teams[0])
            if helm_has_note:award(m,K.BRACE,m.teams[1])
            finish_turn(m)
            self.assertEqual(m.vessels[vid].hull_strain,0)
            self.assertEqual(m.last_defense.team,m.teams[1 if helm_has_note else 0])

    def test_storm_kit_before_brace(self):
        m=fixture(creatures=True)
        _,h=adjacent_water(m,CreatureKind.LEVIATHAN)
        vid=place_boat(m,h,cid="T1-1")
        award(m,K.BRACE)
        start_maneuver(m);m.use_equipment(EquipmentKind.STORM_KIT,vid)
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"protected")
        self.assertIsNone(m.last_defense)
        self.assertEqual(m.tactics_hand(m.teams[0])[K.BRACE],1)

    def test_disabled_hull_does_not_spend_brace(self):
        m=fixture(creatures=True)
        _,h=adjacent_water(m,CreatureKind.LEVIATHAN)
        vid=place_boat(m,h,strain=2)
        award(m,K.BRACE,m.teams[1])
        finish_turn(m)
        self.assertEqual(m.vessels[vid].hull_strain,2)
        self.assertEqual(m.tactics_hand()[K.BRACE],1)

if __name__=="__main__":unittest.main()
