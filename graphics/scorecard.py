"""Modal live scorecard and final expedition results."""
from ursina import Entity, Text, Button, color, camera, window
from game.scoring import RESCUE_VALUES, OBJECTIVES, max_rescue_score
from game.deployment import CREW_ROLES, CREW_PER_TEAM

INK = color.rgb32(233, 247, 245)
MUTED = color.rgb32(161, 190, 199)
ACCENT = color.rgb32(116, 216, 210)
GOLD = color.rgb32(255, 210, 120)


class Scorecard(Entity):
    def __init__(self, close, replay, parent=None):
        super().__init__(parent=camera.ui if parent is None else parent, z=-.12, enabled=False)
        self.shade = Entity(parent=self, model='quad', scale=(2, 1.1),
                            color=color.rgba32(4, 16, 25, 210), z=.06)
        Entity(parent=self, model='quad', scale=(1.24,.82), color=color.rgb32(13,32,44), z=.03)
        Entity(parent=self, model='quad', position=(0,.407,.02), scale=(1.24,.006), color=ACCENT)
        self.heading=Text(parent=self,origin=(0,0),y=.363,scale=.98,color=ACCENT)
        self.outcome=Text(parent=self,origin=(0,0),y=.302,scale=1.54,color=INK)
        self.subtitle=Text(parent=self,origin=(0,0),y=.245,scale=.86,color=MUTED)
        Entity(parent=self,model='quad',position=(0,.183,.025),scale=(1.13,.037),
               color=color.rgb32(30,59,71))
        self.columns=(-.535,-.442,-.17,-.065,.055,.175,.335,.493)
        for x,label in zip(self.columns,("RANK","EXPEDITION","SAFE","LOST","CREW","BONUS","ARTIFACT","TOTAL")):
            Text(parent=self,text=label,x=x,y=.183,scale=.72,
                 origin=(-.5,0) if label=="EXPEDITION" else (0,0),color=MUTED)
        self.rows=[]
        for i in range(4):
            root=Entity(parent=self,position=(0,.121-i*.087,0))
            Entity(parent=root,model='quad',position=(0,-.023,.025),
                   scale=(1.13,.077),color=color.rgb32(24,45,57))
            rank=Text(parent=root,x=self.columns[0],origin=(0,0),scale=.86,color=MUTED)
            dot=Entity(parent=root,model='quad',position=(-.472,0,0),scale=.018)
            name=Text(parent=root,x=self.columns[1],origin=(-.5,0),scale=1.02,color=INK)
            safe,lost,base,bonus,artifact,total=(Text(parent=root,x=x,origin=(0,0),scale=.91,
                                             color=INK) for x in self.columns[2:])
            total.scale=1.15
            progress=Text(parent=root,x=-.47,y=-.036,origin=(-.5,0),scale=.78,color=MUTED)
            self.rows.append((root,rank,dot,name,safe,lost,base,bonus,total,progress,artifact))
        Entity(parent=self,model='quad',position=(0,-.244,.025),scale=(1.13,.003),color=ACCENT)
        self.rules_title=Text(parent=self,x=-.565,y=-.261,origin=(-.5,0),scale=.78,color=ACCENT,
                             text="RESCUE VALUES")
        values="   |   ".join(f"{role} {pts}"+(f" x{CREW_ROLES.count(role)}" if CREW_ROLES.count(role)>1 else "") for role,pts in RESCUE_VALUES.items())
        self.rescue_values=Text(parent=self, x=.565,y=-.261,origin=(.5,0),scale=.77,color=INK,text=values)
        Text(parent=self,x=-.565,y=-.290,origin=(-.5,0),scale=.76,color=MUTED,
             text=f"Survey +{OBJECTIVES[0].reward}: Scout + Researcher   |   Response +{OBJECTIVES[1].reward}: Engineer + Medic")
        Text(parent=self,x=-.565,y=-.317,origin=(-.5,0),scale=.76,color=MUTED,
             text=f"Network +{OBJECTIVES[2].reward}: 2 rescue stations   |   Full crew +{OBJECTIVES[3].reward}: all {CREW_PER_TEAM} rescued")
        self.close_button=Button(parent=self,text="Back to game",position=(0,-.378,-.025),
                                 scale=(.28,.045),text_size=.88,color=color.rgb32(35,86,94),
                                 highlight_color=color.rgb32(53,119,126),radius=.08)
        self.close_button.on_click=close
        self.replay_button=Button(parent=self,text="New expedition",position=(.18,-.378,-.025),
                                  scale=(.29,.045),text_size=.88,color=color.rgb32(35,86,94),
                                  highlight_color=color.rgb32(53,119,126),radius=.08,enabled=False)
        self.replay_button.on_click=replay
        self.hint=Text(parent=self,x=-.565,y=-.345,origin=(-.5,0),scale=.68,color=MUTED)

    def resize(self):
        scale=min(1,(window.aspect_ratio-.035)/1.24)
        self.scale=scale
        self.shade.scale=(window.aspect_ratio/scale+.02,1/scale+.02)

    def show(self, match):
        final=match.results
        self.rescue_values.text="   |   ".join(f"{role} {pts}"+(f" x{CREW_ROLES.count(role)}" if CREW_ROLES.count(role)>1 else "") for role,pts in match.crew_balance.rescue_values.items())
        self.rules_title.text=f"RESCUE MAX {max_rescue_score(match.crew_balance)} PTS"+(" + ARTIFACTS" if match.artifacts_enabled else "")
        self.heading.text=("THE GREAT SURGE | EXPEDITION RESULTS" if match.last_surge else
                           "EXPEDITION RESULTS" if final else "EXPEDITION SCORECARD")
        self.outcome.color=INK
        scores=match.standings if final is None else final.standings
        if final:
            if len(final.winners)==1:
                winner=final.winners[0]
                self.outcome.text=f"{winner.name.upper()} WINS"
                self.outcome.color=color.rgb32(*winner.rgb)
            elif final.winners:
                self.outcome.text="SHARED VICTORY"
                self.outcome.color=GOLD
            else:
                self.outcome.text="NO SUCCESSFUL RESCUES"
                self.outcome.color=GOLD
            names=", ".join(t.name for t in final.winners)
            lead=f"{names}  |  {scores[0].score.total} pts  |  " if final.winners else ""
            self.subtitle.text=f"{lead}{match.rescued_count()} of {len(match.crew)} safe  |  {match.lost_count()} lost"
        else:
            self.outcome.text=f"{match.active_team.name} expedition | Round {match.round}"
            self.outcome.color=color.rgb32(*match.active_team.rgb)
            self.subtitle.text=f"Live standings  |  {match.rescued_count()} of {len(match.crew)} safe  |  {match.lost_count()} lost"
        for i,row in enumerate(self.rows):
            root,rank,dot,name,safe,lost,base,bonus,total,progress,artifact=row
            root.enabled=i<len(scores)
            if not root.enabled:
                continue
            standing=scores[i]
            score=standing.score
            rank.text=str(standing.rank)
            dot.color=color.rgb32(*score.team.rgb)
            name.text=score.team.name
            name.color=dot.color
            safe.text=str(score.rescued)
            lost.text=str(score.lost)
            base.text=str(score.base)
            bonus.text=f"+{score.bonus}"
            artifact.text=f"+{score.artifact_points}"
            artifact.color=GOLD if score.artifact_points else MUTED
            total.text=str(score.total)
            total.color=GOLD if standing.rank==1 and score.total else INK
            progress.text="   |   ".join(
                f"{p.objective.short} +{p.awarded}" if p.complete
                else f"{p.objective.short} {p.progress}/{p.objective.target}"
                for p in score.objectives)+ (f"   |   Cargo {score.carried_artifacts}" if score.carried_artifacts else "")
        self.close_button.text="Review board" if final else "Back to game"
        self.close_button.x=-.145 if final else .245
        self.replay_button.enabled=final is not None
        self.hint.text="Ties: more crew rescued first; otherwise shared victory.   |   O / Esc to close"
        self.resize()
        self.enabled=True
