"""Alpha 7 Update 2: secret seeded sites and persistent public discovery."""
import unittest
from game.artifacts import generate_artifact_sites
from game.board import generate_board
from game.deployment import Deployment
from game.maneuver import Match, ManeuverError, ActionKind
from test_phases import start_maneuver, finish_turn

def isolated(actor, origin, target, reserve=(), **options):
    """Keep the chosen target unoccupied and out of other Researchers' range."""
    d=Deployment(generate_board(2026),2)
    blocked={origin,target,*reserve}
    for c in d.crew:
        if c.id==actor:
            coord=origin
        else:
            coord=next(t.coord for t in d.board.land if t.coord not in blocked
                and d.valid_target(t.coord) and (c.role!="Researcher" or t.coord.distance(target)>1))
        d.deploy(coord)
    d.lock()
    return Match(d,ocean_events=False,creatures=False,**options)

class HiddenArtifactTests(unittest.TestCase):
    def test_initial_discovery_is_exact_and_deterministic_after_deployment(self):
        for n in (2,3,4):
            b=generate_board(2026)
            d=Deployment(b,n);d.auto_fill();d.lock()
            m=Match(d,ocean_events=False,creatures=False)
            all_sites=generate_artifact_sites(b)
            explored={p.coord for p in d.placements}
            for p in d.placements:
                if p.crew.role=="Researcher":
                    explored.update(p.coord.neighbors())
            self.assertEqual(dict(m.artifact_sites),{h:s for h,s in all_sites.items() if h in explored})
            self.assertEqual(dict(m._artifacts.sites),all_sites)
            self.assertEqual(Match(d).artifact_sites,m.artifact_sites)

    def test_hidden_site_not_returned_by_inspection_target_or_failed_recovery(self):
        b=generate_board(2026);h=next(iter(generate_artifact_sites(b)))
        origin=next(n for n in h.neighbors() if b.tiles[n].is_land)
        m=isolated("T1-1",origin,h)
        self.assertNotIn(h,m.artifact_sites)
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_targets("T1-1"))
        error=m.artifact_error("T1-1",h)
        self.assertEqual(error,"No recoverable artifact at that hex.")
        with self.assertRaises(ManeuverError):
            m.recover_artifact("T1-1",h)
        self.assertNotIn(h,m.artifact_sites)
        self.assertEqual(m.points,4)
        self.assertIn(h,m._artifacts.sites)

    def test_scout_enters_site_then_leaves_public_discovery_intact(self):
        b=generate_board(2026);h=next(iter(generate_artifact_sites(b)))
        origin=next(n for n in h.neighbors() if b.tiles[n].is_land)
        m=isolated("T1-1",origin,h)
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_sites)
        m.perform("T1-1",h)
        self.assertIn(h,m.artifact_sites)
        self.assertIn(h,m.artifact_targets("T1-1"))
        self.assertEqual(m.artifact_cargo("T1-1"),())
        m.perform("T1-1",origin)
        self.assertIn(h,m.artifact_sites)
        self.assertNotIn(h,m.artifact_targets("T1-1"))

    def test_researcher_reveals_adjacent_site_on_actual_move(self):
        b=generate_board(2026);h=next(iter(generate_artifact_sites(b)))
        dest,origin=next((a,c) for a in h.neighbors() if b.tiles[a].is_land
                         for c in a.neighbors() if c.distance(h)==2 and b.tiles[c].is_land)
        m=isolated("T1-4",origin,h,reserve=(dest,))
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_sites)
        m.perform("T1-4",dest)
        self.assertIn(h,m.artifact_sites)
        self.assertIn(h,m.artifact_targets("T1-4"))
        m.recover_artifact("T1-4",h)
        self.assertNotIn(h,m.artifact_sites)

    def test_normal_researcher_when_specializations_disabled(self):
        b=generate_board(2026);h=next(iter(generate_artifact_sites(b)))
        origin=next(n for n in h.neighbors() if b.tiles[n].is_land)
        m=isolated("T1-4",origin,h,specializations=False)
        start_maneuver(m)
        self.assertNotIn(h,m.artifact_sites)
        self.assertNotIn(h,m.artifact_targets("T1-4"))
        m.perform("T1-4",h)
        self.assertIn(h,m.artifact_sites)

    def test_hidden_coastal_site_surfaces_publicly_and_expires(self):
        b=generate_board(2026);h=next(h for h in generate_artifact_sites(b)
                                  if any(not b.tiles[n].is_land for n in h.neighbors()))
        origin=next(t.coord for t in b.land if t.coord.distance(h)>1)
        m=isolated("T1-1",origin,h)
        self.assertNotIn(h,m.artifact_sites)
        self.assertIn(h,m.tide.coastal_targets())
        m.tide._integrity[h]=1
        start_maneuver(m);m.advance_phase();m.collapse(h)
        self.assertTrue(m.artifact_sites[h].floating)
        self.assertEqual(m.artifact_sites[h].expires,2)
        finish_turn(m);finish_turn(m);finish_turn(m);finish_turn(m)
        self.assertNotIn(h,m.artifact_sites)
        self.assertIn(h,m.expired_artifacts)

    def test_unseen_natural_flood_is_also_public(self):
        b=generate_board(2026);h=next(h for h in generate_artifact_sites(b)
                                  if any(not b.tiles[n].is_land for n in h.neighbors()))
        origin=next(t.coord for t in b.land if t.coord.distance(h)>1)
        m=isolated("T1-1",origin,h)
        self.assertNotIn(h,m.artifact_sites)
        m.tide._integrity[h]=1;m.tide._rounds=2
        outcome=m._resolve_tide()
        self.assertIn(h,outcome.flood.submerged)
        self.assertTrue(m.artifact_sites[h].floating)

    def test_no_artifacts_mode_keeps_sites_empty(self):
        b=generate_board(2026);d=Deployment(b,2);d.auto_fill();d.lock()
        m=Match(d,artifacts=False)
        self.assertFalse(m.artifact_sites)
        self.assertFalse(m._artifacts.sites)

if __name__=="__main__":unittest.main()
