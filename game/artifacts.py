"""Seeded hidden artifacts, public discoveries, floating salvage and exclusive cargo."""
from dataclasses import dataclass, replace
from enum import Enum
from random import Random
from types import MappingProxyType
from game.board import Board, Hex

ARTIFACT_COST=1
DEPOSIT_COST=1
FLOATING_ROUNDS=1
RESEARCHER_BONUS=1
DEFAULT_CAPACITY=1
RESEARCHER_CAPACITY=2

class ArtifactKind(Enum):
    BRONZE_SEAL=("Bronze Seal",2,(225,163,73))
    TIDEGLASS_MAP=("Tideglass Map",3,(91,223,209))
    OBSERVATORY_RELIC=("Observatory Relic",4,(188,157,255))

    def __init__(self,label,points,rgb):
        self.label=label
        self.points=points
        self.rgb=rgb

@dataclass(frozen=True)
class Artifact:
    id: str
    kind: ArtifactKind
    origin: Hex

@dataclass(frozen=True)
class ArtifactSite:
    artifact: Artifact
    expires: int | None = None

    @property
    def floating(self):
        return self.expires is not None

def generate_artifact_sites(board: Board):
    """Four of each type, seeded independently of terrain and supplies."""
    rng=Random(f"rising-waters-artifacts:{board.seed}")
    remaining=sorted(t.coord for t in board.land)
    sites={}
    for kind,preferred in ((ArtifactKind.BRONZE_SEAL,(1,)),
                           (ArtifactKind.TIDEGLASS_MAP,(2,)),
                           (ArtifactKind.OBSERVATORY_RELIC,(3,4))):
        eligible=[h for h in remaining if board.tiles[h].elevation in preferred]
        rng.shuffle(eligible)
        fallback=[h for h in remaining if h not in eligible]
        rng.shuffle(fallback)
        for h in (eligible+fallback)[:4]:
            item=Artifact(f"A{len(sites)+1}",kind,h)
            sites[h]=ArtifactSite(item)
            remaining.remove(h)
    return sites

class ArtifactLedger:
    """Exclusive site, cargo, and permanent deposit ledger."""
    def __init__(self,board,enabled=True):
        self._sites=generate_artifact_sites(board) if enabled else {}
        self._revealed=set()
        self._cargo={}
        self._deposited={}
        self._expired={}

    @property
    def sites(self):
        return MappingProxyType(self._sites)

    @property
    def visible_sites(self):
        """Only public, unclaimed sites are exposed to the player-facing model."""
        return MappingProxyType({h:s for h,s in self._sites.items() if h in self._revealed})

    def reveal(self,coords):
        """Discover sites at explored coordinates; discovery survives departure."""
        self._revealed.update(h for h in coords if h in self._sites)

    @property
    def cargo(self):
        return MappingProxyType(self._cargo)

    @property
    def deposited(self):
        """Permanent banked artifacts, indexed by original carrier."""
        return MappingProxyType(self._deposited)

    def deposit(self,actor_id):
        items=self._cargo.pop(actor_id,())
        if not items:
            raise ValueError("No artifact cargo to deposit.")
        self._deposited[actor_id]=self._deposited.get(actor_id,())+items
        return items

    @property
    def expired(self):
        return MappingProxyType(self._expired)

    def flood(self,coords,round_number):
        for h in sorted(coords):
            site=self._sites.get(h)
            if site is not None and not site.floating:
                self._sites[h]=replace(site,expires=round_number+FLOATING_ROUNDS)
                self._revealed.add(h)

    def expire(self,round_number):
        expired=[]
        for h,site in list(self._sites.items()):
            if site.floating and site.expires<=round_number:
                expired.append(site.artifact)
                self._expired[h]=site.artifact
                del self._sites[h]
                self._revealed.discard(h)
        return tuple(expired)

    def collect(self,actor_id,coord):
        if coord not in self._revealed:
            raise ValueError("Artifact has not been discovered.")
        artifact=self._sites.pop(coord).artifact
        self._revealed.discard(coord)
        self._cargo[actor_id]=self._cargo.get(actor_id,())+(artifact,)
        return artifact


    def sink_remaining(self):
        """Terminal surge destroys every unclaimed site, never banked cargo."""
        items=tuple(s.artifact for s in self._sites.values())
        self._expired.update({h:s.artifact for h,s in self._sites.items()})
        self._sites.clear()
        self._revealed.clear()
        return items
