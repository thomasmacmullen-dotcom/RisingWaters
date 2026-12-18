import unittest
from game.board import Hex, Terrain, generate_board
from game.deployment import Deployment, DeploymentError, CREW_PER_TEAM

class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.board = generate_board(2026)
        self.setup = Deployment(self.board, 3)

    def test_player_counts_and_roles(self):
        for n in (2,3,4):
            dep=Deployment(self.board,n)
            self.assertEqual(len(dep.teams),n)
            self.assertEqual(len(dep.crew),n*CREW_PER_TEAM)
            self.assertEqual(len(set(c.id for c in dep.crew)),len(dep.crew))
            self.assertEqual(len(dep.vessels),n+1)
            self.assertEqual([c.team.id for c in dep.crew[:n]],list(range(1,n+1)))
        for bad in (1,5,True,2.0,"2"):
            with self.assertRaises(ValueError):
                Deployment(self.board,bad)

    def test_manual_deploy_round_robin(self):
        lands=self.board.land
        for i, team in enumerate(self.setup.teams):
            p=self.setup.deploy(lands[i].coord)
            self.assertEqual(p.crew.team,team)
            self.assertEqual(p.crew.role,"Scout")
            self.assertIs(self.setup.placed_at(p.coord),p)
            self.assertEqual(self.setup.team_count(team),1)
        self.assertEqual(self.setup.active_crew.role,"Engineer")
        self.assertEqual(self.setup.active_crew.team,self.setup.teams[0])

    def test_invalid_targets_do_not_consume_slot(self):
        p=self.setup.deploy(self.board.land[0].coord)
        active=self.setup.active_crew
        targets=(p.coord,Hex(99,99),self.board.stations[0].coord,self.setup.vessels[0].coord)
        for h in targets:
            self.assertFalse(self.setup.valid_target(h))
            with self.assertRaises(DeploymentError):
                self.setup.deploy(h)
            self.assertEqual(self.setup.active_crew,active)
        self.assertEqual(len(self.setup.placements),1)

    def test_undo_restores_slot(self):
        h=self.board.land[0].coord
        with self.assertRaises(DeploymentError):
            self.setup.undo()
        expected=self.setup.active_crew
        p=self.setup.deploy(h)
        self.assertEqual(self.setup.undo(),p)
        self.assertIsNone(self.setup.placed_at(h))
        self.assertEqual(self.setup.active_crew,expected)
        self.assertTrue(self.setup.valid_target(h))

    def test_auto_fill_keeps_manual_placement(self):
        p=self.setup.deploy(self.board.land[0].coord)
        created=self.setup.auto_fill()
        self.assertEqual(len(created),len(self.setup.crew)-1)
        self.assertIs(self.setup.placements[0],p)
        self.assertTrue(self.setup.complete)
        self.assertIsNone(self.setup.active_crew)
        self.assertEqual(self.setup.auto_fill(),())

    def test_lock_requires_complete_and_prevents_editing(self):
        with self.assertRaises(DeploymentError):
            self.setup.lock()
        self.setup.auto_fill()
        self.setup.lock()
        self.assertTrue(self.setup.locked)
        for action in (self.setup.undo,self.setup.auto_fill,
                       lambda: self.setup.deploy(self.board.land[0].coord)):
            with self.assertRaises(DeploymentError):
                action()
        self.assertEqual(len(self.setup.placements),len(self.setup.crew))

    def test_seeded_fleet_and_auto_deployment(self):
        for seed in range(-10,30):
            for n in (2,3,4):
                with self.subTest(seed=seed,players=n):
                    board=generate_board(seed)
                    a,b=Deployment(board,n),Deployment(board,n)
                    self.assertEqual(a.vessels,b.vessels)
                    a.auto_fill(); b.auto_fill()
                    self.assertEqual(a.placements,b.placements)
                    positions={p.coord for p in a.placements}
                    self.assertEqual(len(positions),CREW_PER_TEAM*n)
                    self.assertTrue(all(board.tiles[h].is_land for h in positions))
                    self.assertEqual(len(set(v.coord for v in a.vessels)),n+1)
                    for v in a.vessels:
                        self.assertEqual(board.tiles[v.coord].terrain,Terrain.SEA)
                        self.assertEqual(v.coord.distance(v.facing),1)
                        self.assertTrue(board.tiles[v.facing].is_land)
                    for team in a.teams:
                        self.assertEqual(a.team_count(team),CREW_PER_TEAM)

if __name__=="__main__":
    unittest.main()
