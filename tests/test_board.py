"""Headless tests: run with python -m unittest discover -s tests -v."""
import math
import unittest
from game.board import (Hex, Terrain, generate_board, hex_disk, coastal_depths,
                        BOARD_RADIUS, LAND_COUNT)

class HexTests(unittest.TestCase):
    def test_neighbors_and_distance(self):
        center=Hex(0,0)
        self.assertEqual(len(set(center.neighbors())),6)
        for n in center.neighbors():
            self.assertEqual(center.distance(n),1)
            self.assertIn(center,n.neighbors())

    def test_world_spacing(self):
        x,z=Hex(0,0).world_xz()
        for n in Hex(0,0).neighbors():
            nx,nz=n.world_xz()
            self.assertAlmostEqual(math.hypot(nx-x,nz-z),math.sqrt(3))

    def test_disk_counts(self):
        for r in range(10):
            self.assertEqual(len(hex_disk(r)),1+3*r*(r+1))

    def test_coastal_depth(self):
        depths=coastal_depths(set(hex_disk(2)))
        self.assertEqual(depths[Hex(0,0)],3)
        self.assertEqual(depths[Hex(2,0)],1)

class BoardTests(unittest.TestCase):
    def test_reproducibility(self):
        for seed in (-9,0,2026,98237521):
            self.assertEqual(generate_board(seed),generate_board(seed))

    def test_seed_variation(self):
        patterns={frozenset(t.coord for t in generate_board(seed).land) for seed in range(20)}
        self.assertGreaterEqual(len(patterns),18)

    def test_generation_invariants(self):
        for seed in range(-30,70):
            with self.subTest(seed=seed):
                board=generate_board(seed)
                land={tile.coord for tile in board.land}
                self.assertEqual(len(board.tiles),1+3*BOARD_RADIUS*(BOARD_RADIUS+1))
                self.assertEqual(len(land),LAND_COUNT)
                self.assertEqual(len(board.stations),3)
                self.assertEqual({t.terrain for t in board.land},
                    {Terrain.LOWLAND,Terrain.GRASSLAND,Terrain.HIGHLAND,Terrain.PEAK})
                self.assertTrue(all(h.distance()<=5 for h in land))
                visited=set()
                pending=[Hex(0,0)]
                while pending:
                    h=pending.pop()
                    if h in visited or h not in land:
                        continue
                    visited.add(h)
                    pending.extend(h.neighbors())
                self.assertEqual(visited,land)
                for t in board.land:
                    self.assertEqual(t.elevation,min(4,t.coastal_depth))
                    self.assertTrue(1<=t.stability<=5)
                    self.assertEqual(t.coastal_depth==1,any(n not in land for n in t.coord.neighbors()))
                for t in board.stations:
                    self.assertFalse(t.is_land)
                    self.assertIsNotNone(t.station_name)
                    self.assertTrue(all(n.terrain is Terrain.SEA for n in board.neighbors(t.coord)))

    def test_ocean_connected(self):
        for seed in range(20):
            board=generate_board(seed)
            water={h for h,t in board.tiles.items() if not t.is_land}
            visited=set()
            pending=[min(water)]
            while pending:
                h=pending.pop()
                if h in visited or h not in water:
                    continue
                visited.add(h)
                pending.extend(h.neighbors())
            self.assertEqual(visited,water)

    def test_seed_validation(self):
        for bad in ("5",3.7,True,None):
            with self.assertRaises(TypeError):
                generate_board(bad)

if __name__=="__main__":
    unittest.main()
