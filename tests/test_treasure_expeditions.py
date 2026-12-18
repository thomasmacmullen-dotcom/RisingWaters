"""Deposit treasure without resolving the carrier, then return or evacuate."""
import unittest
from collections import deque
from dataclasses import replace

from game.maneuver import ManeuverError, ActionKind, CrewState
from test_artifacts import fixture, site, on_land
from test_marine import swimmer, crew_aboard
from test_phases import start_maneuver


def collect(m,cid="T1-4"):
    h=site(m)
    on_land(m,cid,h)
    m.recover_artifact(cid,h)
    return m.artifact_cargo(cid)[-1]


def berth(m,cid="T1-4",aboard=True):
    station,water=next((s.coord,n) for s in m.board.stations
                       for n in s.coord.neighbors() if m.tide.is_water(n)
                       and not m.vessel_at(n) and not m.crew_at(n)
                       and not m._water_entry_blocked(n))
    if aboard:
        v=next(iter(m.vessels.values()))
        m._vessels[v.id]=replace(v,coord=water)
        crew_aboard(m,v.id,cid)
        return station,v.id
    swimmer(m,water,cid,reserve=2)
    return station,water


class TreasureExpeditionTests(unittest.TestCase):
    def test_deposit_two_artifacts_preserves_passenger_and_helm(self):
        m=fixture();start_maneuver(m)
        cid="T1-4"
        first=collect(m,cid);second=collect(m,cid)
        station,vid=berth(m,cid)
        before=m.crew[cid];helm=m.helm_teams(vid);value=m.artifact_value(cid)
        self.assertEqual(m.deposit_targets(cid),(station,))
        m.deposit_artifacts(cid,station)
        self.assertEqual(m.points,1)
        self.assertEqual(m.crew[cid],before)
        self.assertEqual(m.helm_teams(vid),helm)
        self.assertEqual(m._artifacts.deposited[cid],(first,second))
        self.assertFalse(m.artifact_cargo(cid))
        score=m.score(m.teams[0])
        self.assertEqual((score.base,score.bonus,score.rescued,score.secured_artifacts,
                          score.carried_artifacts,score.artifact_points),(0,0,0,2,0,value))
        self.assertEqual(m.artifact_capacity(cid),2)
        with self.assertRaises(ManeuverError):m.deposit_artifacts(cid,station)
        self.assertEqual(m.points,1)

    def test_swimmer_deposit_does_not_restore_flotation_or_rescue(self):
        m=fixture();start_maneuver(m);cid="T1-1";collect(m,cid)
        station,_=berth(m,cid,False)
        before=m.crew[cid]
        m.deposit_artifacts(cid,station)
        self.assertEqual(m.crew[cid],before)
        self.assertEqual(m.rescued_count(),0)
        self.assertEqual(m.score(m.teams[0]).artifact_points,2)

    def test_deposit_then_return_via_actual_sailing_and_disembark(self):
        m=fixture(rising_tide=False);start_maneuver(m);cid="T1-1";collect(m,cid)
        station,vid=berth(m,cid)
        m.deposit_artifacts(cid,station)
        # Search the actual water network for a clear adjacent landing.
        origin=m.location(vid)
        queue=deque([(origin,[])])
        visited={origin};path=landing=None
        while queue:
            h,route=queue.popleft()
            goal=next((n for n in h.neighbors() if m.tide.is_land(n)
                       and m.crew_at(n) is None),None)
            if goal is not None:
                path,landing=route,goal;break
            for n in h.neighbors():
                if n not in visited and m.tide.is_water(n) and not m.vessel_at(n) and not m.crew_at(n):
                    visited.add(n);queue.append((n,route+[n]))
        self.assertIsNotNone(path)
        for dest in path:
            # Replenish budget when beginning a fresh maneuver in the fixture.
            if m.points==0:m._points=4
            self.assertEqual(m.perform(vid,dest).kind,ActionKind.SAIL)
        if m.points==0:m._points=4
        self.assertEqual(m.perform(cid,landing).kind,ActionKind.DISEMBARK)
        self.assertEqual(m.location(cid),landing)
        self.assertFalse(m.crew[cid].resolved)
        self.assertEqual(m.score(m.teams[0]).artifact_points,2)
        self.assertEqual(len(m.artifact_cargo(cid)),0)

    def test_repeated_deposit_then_evacuation_no_double_count(self):
        m=fixture();start_maneuver(m);cid="T1-4"
        for _ in range(2):
            collect(m,cid);station,_=berth(m,cid)
            m.deposit_artifacts(cid,station)
        self.assertEqual(m.score(m.teams[0]).artifact_points,6)
        m._points=4
        collect(m,cid);station,_=berth(m,cid)
        m.perform(cid,station)
        score=m.score(m.teams[0])
        self.assertEqual((score.base,score.artifact_points,score.secured_artifacts,score.total),(6,9,3,15))
        self.assertEqual(m.score(m.teams[0]),score)

    def test_deposits_survive_loss_and_can_win_without_rescues(self):
        m=fixture();start_maneuver(m);cid="T1-1"
        collect(m,cid);station,_=berth(m,cid)
        m.deposit_artifacts(cid,station)
        collect(m,cid)
        for actor,state in list(m.crew.items()):
            m._crew[actor]=CrewState(state.crew,lost_at=m.location(actor))
        self.assertTrue(m.finished)
        self.assertEqual(m.score(m.teams[0]).artifact_points,2)
        self.assertEqual(m.score(m.teams[0]).secured_artifacts,1)
        self.assertEqual(m.results.winners,(m.teams[0],))

    def test_invalid_deposit_is_atomic(self):
        m=fixture();start_maneuver(m);cid="T1-1";item=collect(m,cid)
        station=m.board.stations[0].coord
        with self.assertRaises(ManeuverError):m.deposit_artifacts(cid,station)
        station,vid=berth(m,cid)
        for actor,target in ((vid,station),("T2-1",station),(cid,None),
                             (cid,next(s.coord for s in m.board.stations if s.coord!=station))):
            with self.assertRaises(ManeuverError):m.deposit_artifacts(actor,target)
        self.assertEqual(m.artifact_cargo(cid),(item,))
        self.assertEqual(m.points,3);self.assertFalse(m._artifacts.deposited)
        m._points=0
        with self.assertRaises(ManeuverError):m.deposit_artifacts(cid,station)
        m._points=4;m.advance_phase()
        with self.assertRaises(ManeuverError):m.deposit_artifacts(cid,station)
        self.assertEqual(m.artifact_cargo(cid),(item,))

    def test_minority_passenger_can_deposit_and_stays_aboard(self):
        m=fixture();start_maneuver(m);cid="T1-1";collect(m,cid)
        station,vid=berth(m,cid)
        crew_aboard(m,vid,"T2-1");crew_aboard(m,vid,"T2-2")
        self.assertFalse(m.can_command(vid))
        m.deposit_artifacts(cid,station)
        self.assertFalse(m.can_command(vid))
        self.assertEqual(m.crew[cid].vessel_id,vid)

    def test_disabled_legacy_and_fresh_match(self):
        for opts in ({"artifacts":False},{"structured_turns":False}):
            m=fixture(**opts)
            self.assertFalse(m.deposit_targets("T1-1"))
            with self.assertRaises(ManeuverError):m.deposit_artifacts("T1-1",m.board.stations[0].coord)
        m=fixture(specializations=False);start_maneuver(m)
        item=collect(m);station,_=berth(m)
        m.deposit_artifacts("T1-4",station)
        self.assertEqual(m.score(m.teams[0]).artifact_points,item.kind.points)
        self.assertFalse(fixture()._artifacts.deposited)


if __name__=="__main__":unittest.main()
