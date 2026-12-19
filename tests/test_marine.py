"""Marine pathing, phase activation, damage, collisions and equipment integration."""
import unittest
from dataclasses import replace
from random import Random
from game.board import generate_board, Hex
from game.deployment import Deployment
from game.maneuver import Match, ManeuverError, ActionKind
from game.marine import CreatureKind as Kind, Marine, reachable_paths, MAX_HULL_STRAIN
from game.phases import TurnPhase as Phase
from game.equipment import EquipmentKind as Gear
from game.ocean import EventKind, OceanEvent
from test_phases import start_maneuver, finish_turn


def fixture(count=2, **options):
    d=Deployment(generate_board(2026),count)
    d.auto_fill();d.lock()
    return Match(d,**{"specializations":False,"ocean_events":False,"discoveries":False,"shared_vessels":False,**options})


def choose_next(m, kind):
    # Isolated test setup: choose the species whose normal seeded turn is due.
    m.marine._index=m.marine._order.index(kind)
    return m.next_creature


def adjacent_water(m, kind):
    creature=choose_next(m,kind)
    # Find a clear open-water pair, leaving at least one free escape hex.
    occupied={v.coord for v in m.vessels.values()} | m.marine.positions
    for h in sorted(m.board.tiles):
        if not m.tide.is_water(h) or h in occupied:
            continue
        for n in sorted(h.neighbors()):
            if not m.tide.is_water(n) or n in occupied:
                continue
            if any(m.tide.is_water(x) and x not in occupied and x.distance(h)>1
                   for x in n.neighbors()):
                m.marine._creatures[creature.id]=replace(creature,coord=h,facing=n)
                return h,n
    raise AssertionError("No water pair")


def swimmer(m, coord, cid="T2-1", reserve=2):
    state=m.crew[cid]
    m._crew[cid]=replace(state,land=None,water=coord,flotation=reserve)


def crew_aboard(m, vid, cid):
    state=m.crew[cid]
    m._crew[cid]=replace(state,land=None,vessel_id=vid)


def place_boat(m, coord, cid="T2-1", strain=0):
    vessel=next(iter(m.vessels.values()))
    m._vessels[vessel.id]=replace(vessel,coord=coord,hull_strain=strain)
    if cid:
        crew_aboard(m,vessel.id,cid)
    return vessel.id


class MarineTests(unittest.TestCase):
    def test_seeded_spawn_and_cycle(self):
        a=fixture();b=fixture()
        self.assertEqual(a.creatures,b.creatures)
        self.assertEqual(a.next_creature,b.next_creature)
        self.assertEqual(len(a.creatures),3)
        self.assertEqual({c.kind for c in a.creatures.values()},set(Kind))
        self.assertEqual(len(a.marine.positions),3)
        self.assertTrue(all(a.tide.is_water(c.coord) and a.vessel_at(c.coord) is None
                            for c in a.creatures.values()))
        kinds=[]
        for _ in range(3):
            kinds.append(a.next_creature.kind)
            finish_turn(a)
        self.assertEqual(set(kinds),set(Kind))
        self.assertEqual(a.next_creature.kind,kinds[0])
        self.assertEqual(a.marine.activations,3)

    def test_optional_modes_do_not_activate(self):
        for options in ({"creatures":False},{"rising_tide":False},{"structured_turns":False}):
            m=fixture(**options)
            self.assertFalse(m.creatures)
            self.assertIsNone(m.next_creature)
            if options.get("structured_turns") is False:m.end_turn()
            else:finish_turn(m)
            self.assertIsNone(m.last_marine)

    def test_water_path_does_not_jump_land_or_occupants(self):
        origin=Hex(0,0);end=Hex(2,0)
        water={origin,Hex(0,1),Hex(1,1),end}
        paths=reachable_paths(origin,water.__contains__,3)
        self.assertEqual(paths[end],(Hex(0,1),Hex(1,1),end))
        self.assertNotIn(end,reachable_paths(origin,water.__contains__,2))
        self.assertNotIn(end,reachable_paths(origin,lambda h:h in water and h!=Hex(1,1),3))

    def test_one_activation_only_when_ocean_resolved(self):
        m=fixture();c=m.next_creature
        start_maneuver(m)
        self.assertEqual(m.marine.activations,0)
        with self.assertRaises(ManeuverError):m.end_turn()
        m.advance_phase()
        m.collapse(max(m.collapse_targets,key=lambda h:m.tide.integrity[h]))
        self.assertEqual(m.phase,Phase.OCEAN_ACTIVITY)
        self.assertEqual(m.marine.activations,0)
        m.advance_phase()
        self.assertEqual(m.marine.activations,1)
        self.assertEqual(m.last_marine.creature_id,c.id)
        self.assertLessEqual(len(m.last_marine.path),c.speed)
        self.assertEqual(m.active_team,m.teams[1])

    def test_stalker_drains_and_can_exhaust_swimmer(self):
        for reserve in (1,3):
            m=fixture();_,dest=adjacent_water(m,Kind.STALKER)
            swimmer(m,dest,reserve=reserve)
            finish_turn(m)
            result=m.last_marine
            self.assertEqual(result.target,"T2-1")
            self.assertEqual(result.effect,"lost" if reserve==1 else "flotation")
            if reserve==1:self.assertTrue(m.crew["T2-1"].lost)
            else:self.assertEqual(m.crew["T2-1"].flotation,reserve-1)

    def test_stalker_does_not_attack_boat_passengers(self):
        m=fixture();_,dest=adjacent_water(m,Kind.STALKER)
        vid=place_boat(m,dest)
        finish_turn(m)
        self.assertEqual(m.crew["T2-1"].vessel_id,vid)
        self.assertEqual(m.vessels[vid].hull_strain,0)
        self.assertNotIn(m.last_marine.effect,("flotation","lost","hull"))

    def test_manta_pushes_swimmer_without_damage(self):
        m=fixture();origin,dest=adjacent_water(m,Kind.MANTA)
        swimmer(m,dest,reserve=3)
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"push")
        new=m.crew["T2-1"].water
        self.assertEqual(new.distance(dest),1)
        self.assertGreater(new.distance(origin),dest.distance(origin))
        self.assertEqual(m.crew["T2-1"].flotation,3)

    def test_manta_pushes_boat_passengers_follow(self):
        m=fixture();origin,dest=adjacent_water(m,Kind.MANTA)
        vid=place_boat(m,dest)
        crew_aboard(m,vid,"T1-1")
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"push")
        self.assertEqual(m.location("T1-1"),m.location(vid))
        self.assertEqual(m.location("T2-1"),m.location(vid))
        self.assertEqual(m.location(vid).distance(dest),1)
        self.assertEqual(m.vessels[vid].hull_strain,0)

    def test_anchor_protects_against_manta_without_weather_event(self):
        m=fixture();_,dest=adjacent_water(m,Kind.MANTA)
        vid=place_boat(m,dest,cid="T1-1")
        start_maneuver(m)
        m.use_equipment(Gear.ANCHOR,vid)
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"protected")
        self.assertEqual(m.location(vid),dest)

    def test_blocked_manta_push_does_not_harm_or_overlap(self):
        m=fixture();origin,dest=adjacent_water(m,Kind.MANTA)
        swimmer(m,dest)
        for h in dest.neighbors():
            if m.tide.is_water(h) and h.distance(origin)>1:
                m._wreckage[h]=99
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"blocked")
        self.assertEqual(m.location("T2-1"),dest)
        self.assertEqual(m.crew["T2-1"].flotation,2)

    def test_leviathan_damage_disables_second_hit_and_repair(self):
        m=fixture();_,dest=adjacent_water(m,Kind.LEVIATHAN)
        vid=place_boat(m,dest,strain=1)
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"hull")
        self.assertEqual(m.vessels[vid].hull_strain,MAX_HULL_STRAIN)
        start_maneuver(m)
        self.assertFalse(m.legal_actions(vid))
        m.repair(vid)
        self.assertEqual(m.points,3)
        self.assertEqual(m.vessels[vid].hull_strain,1)
        self.assertTrue(m.legal_actions(vid))
        self.assertTrue(all(a.cost==2 for a in m.legal_actions(vid)))
        m.repair(vid)
        self.assertEqual(m.points,2)
        self.assertTrue(all(a.cost==1 for a in m.legal_actions(vid)))
        with self.assertRaises(ManeuverError):m.repair(vid)
        self.assertEqual(m.points,2)

    def test_repair_checks_phase_staffing_ownership_and_ap(self):
        m=fixture();_,dest=adjacent_water(m,Kind.LEVIATHAN)
        vid=place_boat(m,dest,strain=1)
        with self.assertRaises(ManeuverError):m.repair(vid)
        start_maneuver(m)
        with self.assertRaises(ManeuverError):m.repair(vid) # rival passenger
        m._crew["T2-1"]=replace(m.crew["T2-1"],vessel_id=None,land=next(
            t.coord for t in m.board.land if m.crew_at(t.coord) is None))
        with self.assertRaises(ManeuverError):m.repair(vid) # empty boat
        crew_aboard(m,vid,"T1-1")
        m._points=0
        with self.assertRaises(ManeuverError):m.repair(vid)
        self.assertEqual(m.vessels[vid].hull_strain,1)

    def test_damaged_empty_boat_with_storm_costs_four(self):
        m=fixture(ocean_events=True)
        _,dest=adjacent_water(m,Kind.LEVIATHAN)
        vid=place_boat(m,dest,cid=None,strain=1)
        m.ocean._current=OceanEvent(1,EventKind.STORM,frozenset(dest.neighbors()))
        start_maneuver(m)
        actions=m.legal_actions(vid)
        self.assertTrue(actions)
        self.assertTrue(all(a.cost==4 for a in actions))
        m.use_equipment(Gear.STORM_KIT,vid)
        self.assertTrue(all(a.cost==3 for a in m.legal_actions(vid)))

    def test_storm_kit_can_protect_hull_from_next_leviathan(self):
        m=fixture();_,dest=adjacent_water(m,Kind.LEVIATHAN)
        vid=place_boat(m,dest,cid="T1-1")
        start_maneuver(m)
        m.use_equipment(Gear.STORM_KIT,vid)
        finish_turn(m)
        self.assertEqual(m.last_marine.effect,"protected")
        self.assertEqual(m.vessels[vid].hull_strain,0)
        self.assertNotIn(Gear.STORM_KIT,m.equipment_status(vid))

    def test_creature_occupancy_blocks_boat_and_swimmer_movement_and_drift(self):
        m=fixture(ocean_events=True)
        origin,dest=adjacent_water(m,Kind.MANTA)
        vid=place_boat(m,dest,cid="T1-1")
        start_maneuver(m)
        self.assertNotIn(origin,[a.destination for a in m.legal_actions(vid)])
        direction=(origin.q-dest.q,origin.r-dest.r)
        m.ocean._current=OceanEvent(1,EventKind.CURRENT,frozenset({dest}),direction=direction)
        outcome=m._resolve_ocean()
        self.assertIn(vid,outcome.blocked)
        self.assertEqual(m.location(vid),dest)
        # Switch the boat to another water hex, place a swimmer on its old hex.
        clear=next(h for h,t in m.board.tiles.items() if m.tide.is_water(h)
                   and m.vessel_at(h) is None and h not in m.marine.positions and h!=dest)
        m._vessels[vid]=replace(m.vessels[vid],coord=clear)
        swimmer(m,dest,cid="T1-2")
        self.assertNotIn(origin,[a.destination for a in m.legal_actions("T1-2")])

    def test_flood_attracts_creatures_without_revealing_extra_cards(self):
        m=fixture()
        creature=choose_next(m,Kind.STALKER)
        origin=creature.coord
        near=next(h for h in origin.neighbors() if m.tide.is_water(h)
                  and h not in m.marine.positions and m.vessel_at(h) is None)
        plan=m.marine.plan(m.tide.is_water,{}, {v.id:v.coord for v in m.vessels.values()},
                           set(),flood_site=near)
        self.assertEqual(plan.mode,"investigate")
        self.assertLessEqual(plan.destination.distance(near),1)
        self.assertFalse(m.discovery_history)

    def test_last_swimmer_loss_finishes_without_extra_activation(self):
        from game.maneuver import CrewState
        m=fixture();_,dest=adjacent_water(m,Kind.STALKER)
        swimmer(m,dest,cid="T1-1",reserve=1)
        for cid,state in list(m.crew.items()):
            if cid!="T1-1":
                m._crew[cid]=CrewState(state.crew,lost_at=state.land)
        finish_turn(m)
        self.assertTrue(m.finished)
        self.assertEqual(m.phase,Phase.COMPLETE)
        self.assertEqual(m.last_marine.effect,"lost")
        previous=m.marine.activations
        with self.assertRaises(ManeuverError):m.advance_phase()
        self.assertEqual(m.marine.activations,previous)

    def test_mixed_game_invariants_over_many_turns(self):
        for seed,count in ((42,2),(2026,3),(123,4)):
            dep=Deployment(generate_board(seed),count);dep.auto_fill();dep.lock()
            m=Match(dep)
            rng=Random(seed)
            for _ in range(count*12):
                if m.finished:break
                start_maneuver(m)
                for _ in range(4):
                    choices=[a for actor in (*m.crew,*m.vessels) for a in m.legal_actions(actor)]
                    fixes=[v.id for v in m.vessels.values() if not m.repair_error(v.id)]
                    if fixes and rng.random()<.5:m.repair(rng.choice(fixes))
                    elif choices:
                        a=rng.choice(choices);m.perform(a.actor_id,a.destination)
                    else:break
                    if m.finished:break
                if m.finished:break
                before=m.marine.activations
                finish_turn(m)
                self.assertEqual(m.marine.activations,before+1)
                occupied=[v.coord for v in m.vessels.values()]
                occupied.extend(s.water for s in m.crew.values() if s.water is not None)
                occupied.extend(c.coord for c in m.creatures.values())
                self.assertEqual(len(occupied),len(set(occupied)))
                self.assertTrue(all(m.tide.is_water(h) for h in occupied))
                self.assertTrue(all(0<=v.hull_strain<=2 for v in m.vessels.values()))
                self.assertEqual(set(m.discovery_history),m.tide.flooded-set(m.last_surge.submerged if m.last_surge else ()))


if __name__ == "__main__":
    unittest.main()
